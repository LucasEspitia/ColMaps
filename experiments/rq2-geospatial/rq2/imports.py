"""Repeatable raw/filtered imports with recorded filtering and POI validation."""

import csv
import json
import re
import shutil

from .config import EXPECTED_OSM2PGSQL, HERE, OSM2PGSQL, ROOT, RAW, SCOPE, RULES, FILTERED_NAME
from .infrastructure import container_pbf, docker_compose, fingerprint, psql, timed, tool, verify_importer, run
from .runner import pair_order, timestamp
from .validation import compare_filtered_artifact, compare_pois

def verify_import_log(log):
    versions = re.findall(r"\bosm2pgsql version (\S+)", log.read_text(encoding="utf-8"))
    if versions != [EXPECTED_OSM2PGSQL]:
        raise RuntimeError(f"Unexpected runtime version in {log.name}: {versions}")
    return versions[0]


def measure(database, entry, directory, migrations, pbf):
    psql("postgres", f"CREATE DATABASE {database} TEMPLATE template0;")
    psql(database, "CREATE EXTENSION postgis;")
    import_log = directory / f"{database}-import.log"
    entry["import_started_utc"] = timestamp()
    entry["osm2pgsql_seconds"] = timed(
        "importer", OSM2PGSQL, "--create", "-O", "flex",
        "-S", "/app/database/osm2pgsql/colmaps.lua", "-d", database, container_pbf(pbf),
        log=import_log,
    )
    entry["import_finished_utc"] = timestamp()
    entry["osm2pgsql_version"] = verify_import_log(import_log)
    for migration in migrations:
        psql(database, migration.read_text(encoding="utf-8"))
    entry["poi_started_utc"] = timestamp()
    entry["poi_generation_seconds"] = timed(
        "importer", "env", f"PGDATABASE={database}", "python",
        "/app/database/scripts/build_pois.py", "--direct",
        log=directory / f"{database}-pois.log",
    )
    entry["poi_finished_utc"] = timestamp()
    entry["total_seconds"] = entry["osm2pgsql_seconds"] + entry["poi_generation_seconds"]
    entry["database_bytes"] = int(psql(database, "SELECT pg_database_size(current_database());"))
    entry["tables"] = json.loads(psql(database, (HERE / "sql" / "sizes.sql").read_text()))


def smoke_test(stamp):
    database = f"rq2_{stamp}_smoke"
    fixture = HERE / "fixtures" / "osm2pgsql-compatibility.osm"
    psql("postgres", f"CREATE DATABASE {database} TEMPLATE template0;")
    psql(database, "CREATE EXTENSION postgis;")
    docker_compose(
        "run", "--rm", "--no-deps", "-T", "-v", f"{fixture}:/rq2-smoke.osm:ro",
        "importer", OSM2PGSQL, "--create", "-O", "flex",
        "-S", "/app/database/osm2pgsql/colmaps.lua", "-d", database, "/rq2-smoke.osm",
    )
    for migration in sorted((ROOT / "database/migrations").glob("*.sql")):
        psql(database, migration.read_text(encoding="utf-8"))
    tool("importer", "env", f"PGDATABASE={database}", "python",
             "/app/database/scripts/build_pois.py", "--direct")
    result = json.loads(psql(database, """
        SELECT jsonb_build_object(
            'feature_geometries', (SELECT jsonb_agg(GeometryType(geom) ORDER BY osm_id) FROM osm_features),
            'pois', (SELECT count(*) FROM pois),
            'marker_srid', (SELECT min(ST_SRID(marker_geom)) FROM pois)
        );
    """))
    if result != {"feature_geometries": ["POINT", "POLYGON", "MULTIPOLYGON"],
                  "pois": 3, "marker_srid": 4326}:
        raise RuntimeError(f"osm2pgsql compatibility smoke test failed: {result}")
    print("Compatibility fixture passed against PostgreSQL/PostGIS", flush=True)
    return {"database": database, "fixture": fingerprint(fixture), **result}



def experiment(args, directory, manifest, rows):
    from .config import IMPORTER_IMAGE, RESULTS, latest_preparation, load
    from .runner import save

    gib = 1024**3
    info = json.loads(run(["docker", "info", "--format", "{{json .}}"]))
    if info["NCPU"] < 2 or info["MemTotal"] < 4 * gib or shutil.disk_usage(ROOT).free < 20 * gib:
        raise RuntimeError("RQ2 import requires 2 Docker CPUs, 4 GiB RAM and 20 GiB free")
    docker_compose("up", "-d", "--wait", "db")
    disk = docker_compose("exec", "-T", "db", "df", "-Pk", "/var/lib/postgresql")
    free = int(disk.splitlines()[-1].split()[3]) * 1024
    if free < 20 * gib:
        raise RuntimeError("RQ2 import requires 20 GiB free on the Docker volume")
    manifest["environment"].update(docker_cpus=info["NCPU"], docker_memory_bytes=info["MemTotal"],
                                   docker_volume_free_bytes=free, docker_version=info["ServerVersion"])
    importer = verify_importer()
    manifest["software"].update(
        postgres=psql("postgres", "SHOW server_version;"),
        postgis=psql("postgres", "SELECT default_version FROM pg_available_extensions WHERE name='postgis';"),
        osm2pgsql=importer["version"], osmium=tool("osmium", "osmium", "--version"),
    )
    manifest["importer"] = importer
    manifest["images"] = {image: run(["docker", "image", "inspect", "--format", "{{.Id}}", image])
                          for image in (IMPORTER_IMAGE, "postgis/postgis:18-3.6", "colmaps-data-pipeline:latest")}
    migrations = sorted((ROOT / "database/migrations").glob("*.sql"))
    paths = [SCOPE, RULES, HERE / "compose.yml", HERE / "Dockerfile.importer",
             ROOT / "database/osm2pgsql/colmaps.lua", ROOT / "database/scripts/build_pois.py", *migrations]
    manifest["configuration_files"] = {path.relative_to(ROOT).as_posix(): fingerprint(path) for path in paths}
    ident = manifest["run_id"].lower()
    if args.smoke:
        manifest["validation"] = smoke_test(ident)
        save(directory, "validation", manifest["validation"])
        return
    manifest["inputs"] = {"raw": fingerprint(RAW)}
    if args.preparation or args.repetitions > 1:
        baseline = (RESULTS / (args.preparation or latest_preparation())).resolve()
        baseline.relative_to(RESULTS)
        filtered = baseline / FILTERED_NAME
        if (baseline / "manifest.json").exists():
            record = load(baseline / "manifest.json")
            if record["experiment"] != "import" or record["status"] != "complete":
                raise RuntimeError("Select a completed import")
            filtered = (RESULTS / record["filtered_pbf"]).resolve()
            filtered.relative_to(RESULTS)
            manifest["prior_filtering_seconds"] = record.get("filtering_seconds", record.get("prior_filtering_seconds"))
            expected_raw, expected_filtered = (record["inputs"][key] for key in ("raw", "filtered"))
            for rule in (SCOPE, RULES):
                if record["configuration_files"][rule.relative_to(ROOT).as_posix()] != fingerprint(rule):
                    raise RuntimeError(f"Preparation rules changed: {rule.name}")
        else:
            manifest["prior_filtering_seconds"] = load(baseline / "timings.json")["osmium_filter_seconds"]
            inputs = load(baseline / "configuration.json")["inputs"]
            expected_raw, expected_filtered = inputs[RAW.name], inputs["regenerated_filtered"]
            for rule in (SCOPE, RULES):
                if inputs[rule.name] != fingerprint(rule):
                    raise RuntimeError(f"Preparation rules changed: {rule.name}")
        if manifest["inputs"]["raw"] != expected_raw or fingerprint(filtered) != expected_filtered:
            raise RuntimeError("Preparation PBF fingerprints changed")
        manifest["preparation"] = baseline.relative_to(RESULTS).as_posix()
    else:
        filtered = directory / FILTERED_NAME
        with SCOPE.open(encoding="utf-8-sig", newline="") as stream:
            expressions = [f"{row['osm_key']}={row['osm_value']}" for row in csv.DictReader(stream)
                           if row["decision"] in {"RETAIN", "REFINE"}]
        manifest["filtering_seconds"] = timed("osmium", "osmium", "tags-filter", container_pbf(RAW),
                                             *expressions, "-o", container_pbf(filtered),
                                             log=directory / "osmium.log")
        canonical = ROOT / "data-pipeline/processed" / FILTERED_NAME
        if canonical.is_file():
            manifest["filtered_artifact"] = compare_filtered_artifact(canonical, filtered)
    manifest["inputs"]["filtered"] = fingerprint(filtered)
    manifest["filtered_pbf"] = filtered.relative_to(RESULTS).as_posix()
    validations, storage = [], []
    for index in range(args.repetitions):
        names = {variant: f"rq2_{ident}_{index+1}_{variant}" for variant in ("raw", "filtered")}
        manifest["databases"].append(names)
        save(directory, "manifest", manifest)
        for position, variant in enumerate(pair_order(index, imports=True), 1):
            print(f"Import pair {index + 1}: {variant}", flush=True)
            entry = {"database": names[variant], "sample": index + 1, "dataset": variant}
            measure(names[variant], entry, directory, migrations, RAW if variant == "raw" else filtered)
            storage.append(entry)
            save(directory, "storage", storage)
            for stage in ("osm2pgsql", "poi_generation", "total"):
                rows.append({"window": "", "workload": stage, "sample": index + 1, "position": position,
                             "dataset": variant, "unit": "s", "value": entry[f"{stage}_seconds"]})
        comparison = compare_pois(names)
        validations.append({"sample": index + 1, **comparison})
        save(directory, "validation", validations)
        if not comparison["equivalent"]:
            raise RuntimeError(f"POI mismatch in import pair {index + 1}")
