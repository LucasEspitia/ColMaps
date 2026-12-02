"""Run the four balanced RQ2 import rounds with fresh databases."""

import argparse
import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import time

# Make the single-run helpers available when launched directly as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from single import prepare as rq2


ORDER = (("raw", "filtered"), ("filtered", "raw"),
         ("filtered", "raw"), ("raw", "filtered"))
PROJECT = "colmaps-rq2-osm231"
LOGS = rq2.RESULTS / "repetitions"
SETTINGS = (
    "SELECT jsonb_object_agg(name, setting || coalesce(' ' || unit, '')) "
    "FROM pg_settings WHERE name IN ('shared_buffers','work_mem','maintenance_work_mem',"
    "'max_parallel_workers','max_parallel_maintenance_workers','max_wal_size',"
    "'effective_cache_size','fsync','synchronous_commit','full_page_writes','jit',"
    "'autovacuum','server_encoding','temp_tablespaces','checkpoint_timeout');"
)


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def snapshot():
    host = shutil.disk_usage(rq2.ROOT).free
    disk = rq2.docker_compose("exec", "-T", "db", "df", "-Pk", "/var/lib/postgresql")
    mem = rq2.docker_compose("exec", "-T", "db", "head", "-n", "4", "/proc/meminfo")
    containers = rq2.run(["docker", "ps", "--format", "{{.Names}} {{.Status}}"])
    return {
        "timestamp_utc": timestamp(),
        "host_disk_free_bytes": host,
        "docker_disk_free_bytes": int(disk.splitlines()[-1].split()[3]) * 1024,
        "docker_meminfo": dict(line.split(":", 1) for line in mem.splitlines()),
        "running_containers": containers.splitlines(),
    }


def save(directory, result):
    destination = directory / "measurements.json"
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for attempt in range(10):
        try:
            temporary.replace(destination)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.25 * (attempt + 1))


def verify_import_log(log):
    versions = re.findall(r"\bosm2pgsql version (\S+)", log.read_text(encoding="utf-8"))
    if versions != [rq2.EXPECTED_OSM2PGSQL]:
        raise RuntimeError(f"Unexpected runtime version in {log.name}: {versions}")
    return versions[0]


def measure(database, entry, directory, migrations, pbf):
    rq2.psql("postgres", f"CREATE DATABASE {database} TEMPLATE template0;")
    rq2.psql(database, "CREATE EXTENSION postgis;")
    import_log = directory / f"{database}-import.log"
    entry["import_started_utc"] = timestamp()
    entry["osm2pgsql_seconds"] = rq2.timed(
        "importer", rq2.OSM2PGSQL, "--create", "-O", "flex",
        "-S", "/app/database/osm2pgsql/colmaps.lua", "-d", database, rq2.container_pbf(pbf),
        log=import_log,
    )
    entry["import_finished_utc"] = timestamp()
    entry["osm2pgsql_version"] = verify_import_log(import_log)
    for migration in migrations:
        rq2.psql(database, migration.read_text(encoding="utf-8"))
    entry["poi_started_utc"] = timestamp()
    entry["poi_generation_seconds"] = rq2.timed(
        "importer", "env", f"PGDATABASE={database}", "python",
        "/app/database/scripts/build_pois.py", "--direct",
        log=directory / f"{database}-pois.log",
    )
    entry["poi_finished_utc"] = timestamp()
    entry["total_seconds"] = entry["osm2pgsql_seconds"] + entry["poi_generation_seconds"]
    entry["database_bytes"] = int(rq2.psql(database, "SELECT pg_database_size(current_database());"))
    entry["tables"] = json.loads(rq2.psql(database, (rq2.HERE / "sql" / "sizes.sql").read_text()))


def smoke_test(stamp):
    database = f"rq2_{stamp}_smoke"
    fixture = rq2.HERE / "fixtures" / "osm2pgsql-compatibility.osm"
    rq2.psql("postgres", f"CREATE DATABASE {database} TEMPLATE template0;")
    rq2.psql(database, "CREATE EXTENSION postgis;")
    rq2.docker_compose(
        "run", "--rm", "--no-deps", "-T", "-v", f"{fixture}:/rq2-smoke.osm:ro",
        "importer", rq2.OSM2PGSQL, "--create", "-O", "flex",
        "-S", "/app/database/osm2pgsql/colmaps.lua", "-d", database, "/rq2-smoke.osm",
    )
    for migration in sorted((rq2.ROOT / "database/migrations").glob("*.sql")):
        rq2.psql(database, migration.read_text(encoding="utf-8"))
    rq2.tool("importer", "env", f"PGDATABASE={database}", "python",
             "/app/database/scripts/build_pois.py", "--direct")
    result = json.loads(rq2.psql(database, """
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
    return {"database": database, "fixture": rq2.fingerprint(fixture), **result}


def benchmark(preparation):
    baseline = rq2.preparation_directory(preparation)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    directory = LOGS / stamp
    directory.mkdir(parents=True)
    print(f"Benchmark results: {directory}", flush=True)
    rq2.COMPOSE[rq2.COMPOSE.index("-p") + 1] = PROJECT
    preliminary = json.loads((baseline / "configuration.json").read_text())
    migrations = sorted((rq2.ROOT / "database/migrations").glob("*.sql"))
    datasets = {"raw": rq2.RAW, "filtered": baseline / rq2.FILTERED_NAME}
    inputs = {variant: rq2.fingerprint(path) for variant, path in datasets.items()}
    expected = preliminary["inputs"]
    if inputs != {"raw": expected[rq2.RAW.name], "filtered": expected["regenerated_filtered"]}:
        raise RuntimeError("The input PBFs do not match the validated preliminary artifacts")
    for rules in (rq2.SCOPE, rq2.RULES):
        if rq2.fingerprint(rules) != expected[rules.name]:
            raise RuntimeError(f"The validated rule file changed: {rules.name}")
    info = json.loads(rq2.run(["docker", "info", "--format", "{{json .}}"]))
    images = {image: rq2.run(["docker", "image", "inspect", "--format", "{{.Id}}", image])
              for image in ("postgis/postgis:18-3.6", rq2.IMPORTER_IMAGE)}
    if images["postgis/postgis:18-3.6"] != preliminary["images"]["postgis/postgis:18-3.6"]:
        raise RuntimeError("The PostGIS image differs from the preliminary run")
    if info["MemTotal"] < 4 * rq2.GIB or info["NCPU"] < 2 or shutil.disk_usage(rq2.ROOT).free < 20 * rq2.GIB:
        raise RuntimeError("Insufficient resources before starting the benchmark")
    rq2.docker_compose("up", "-d", "--wait", "db")
    preflight = snapshot()
    if preflight["docker_disk_free_bytes"] < 20 * rq2.GIB:
        raise RuntimeError("Less than 20 GiB free in Docker volume filesystem before imports")

    importer = rq2.verify_importer()
    print(f"Verified osm2pgsql {importer['version']} at {importer['path']}", flush=True)
    versions = {
        "postgres": rq2.psql("postgres", "SHOW server_version;"),
        "postgis": rq2.psql("postgres", "SELECT postgis_lib_version();"),
        "osm2pgsql": importer["version"],
        "osmium": rq2.tool("osmium", "osmium", "--version"),
    }
    compatibility = smoke_test(stamp)
    settings = json.loads(rq2.psql("postgres", SETTINGS))
    result = {
        "status": "running", "started_utc": timestamp(), "project": PROJECT,
        "execution_order": ORDER, "preparation_directory": baseline.relative_to(rq2.RESULTS).as_posix(), "inputs": inputs, "images": images,
        "versions": versions, "importer": importer, "compatibility": compatibility,
        "postgres_settings": settings,
        "config_fingerprints": {
            str(path.relative_to(rq2.ROOT)): rq2.fingerprint(path)
            for path in [rq2.HERE / "compose.yml", rq2.HERE / "Dockerfile.importer", rq2.SCOPE, rq2.RULES,
                         rq2.ROOT / "database/osm2pgsql/colmaps.lua",
                         rq2.ROOT / "database/scripts/build_pois.py", *migrations]
        },
        "preflight": preflight,
        "docker": {key: info[key] for key in ("NCPU", "MemTotal", "ServerVersion", "Architecture",
                                               "OperatingSystem", "KernelVersion", "Driver")},
        "host": {"platform": platform.platform(), "logical_cpus": os.cpu_count()},
        "environment": {"windows_keep_awake": True, "caches_reset": False, "fresh_database_per_import": True,
                        "postgres_server_reused": True, "other_workloads_controlled": False},
        "prior_osmium_filter_seconds": json.loads((baseline / "timings.json").read_text())[
            "osmium_filter_seconds"],
        "runs": [], "round_verifications": [], "failures": [],
    }
    run_rounds(directory, result, stamp, migrations, datasets)


def run_rounds(directory, result, stamp, migrations, datasets):
    save(directory, result)
    try:
        for round_number, order in enumerate(ORDER, 1):
            names = {variant: f"rq2_{stamp}_r{round_number}_{variant}" for variant in order}
            for abandoned in result.get("unmeasured_attempts", []):
                if abandoned["round"] == round_number:
                    variant = abandoned["dataset"]
                    names[variant] += "_retry"
            for completed in result["runs"]:
                if completed["round"] == round_number:
                    names[completed["dataset"]] = completed["database"]
            for position, variant in enumerate(order, 1):
                database = names[variant]
                if any(run["database"] == database for run in result["runs"]):
                    continue
                entry = {"round": round_number, "position": position, "dataset": variant,
                         "database": database, "status": "running", "before": snapshot()}
                if entry["before"]["host_disk_free_bytes"] < 10 * rq2.GIB or entry["before"]["docker_disk_free_bytes"] < 10 * rq2.GIB:
                    raise RuntimeError("Less than 10 GiB free before the next import")
                result["runs"].append(entry)
                save(directory, result)
                print(f"Round {round_number}, position {position}: {variant}", flush=True)
                measure(database, entry, directory, migrations, datasets[variant])
                entry["status"] = "complete"
                save(directory, result)
                print(f"  import {entry['osm2pgsql_seconds']:.2f}s, "
                      f"POIs {entry['poi_generation_seconds']:.2f}s", flush=True)
            if any(check["round"] == round_number for check in result["round_verifications"]):
                continue
            print(f"Round {round_number}: verifying POI equivalence", flush=True)
            compare = (rq2.HERE / "sql" / "compare.sql").read_text().replace(
                "dbname=colmaps_rq2_filtered ", f"dbname={names['filtered']} ", 1)
            started = timestamp()
            comparison = json.loads(rq2.psql(names["raw"], compare))
            counts = [table["row_count"] for run in result["runs"][-2:]
                      for table in run["tables"] if table["table_name"] == "pois"]
            equivalent = (counts == [comparison["matched_ids"]] * 2 and all(
                value == 0 for key, value in comparison.items()
                if key not in {"matched_ids", "difference_examples"}))
            result["round_verifications"].append({
                "round": round_number, "started_utc": started, "finished_utc": timestamp(),
                "equivalent": equivalent, **comparison,
            })
            save(directory, result)
    except BaseException as error:
        result["status"] = "failed"
        result["failures"].append({"timestamp_utc": timestamp(), "message": str(error)})
        raise
    else:
        result["status"] = "complete"
    finally:
        result["finished_utc"] = timestamp()
        save(directory, result)


def resume(checkpoint):
    checkpoint = checkpoint.resolve()
    result = json.loads(checkpoint.read_text(encoding="utf-8"))
    directory = checkpoint.parent
    stamp = directory.name
    if (directory.parent.resolve() != LOGS.resolve()
            or len(stamp) != 14 or not stamp.isascii() or not stamp.isdigit()
            or result["project"] != PROJECT or result["status"] == "complete"):
        raise RuntimeError("Checkpoint is not an unfinished 2.3.1 RQ2 series")
    rq2.COMPOSE[rq2.COMPOSE.index("-p") + 1] = PROJECT
    if rq2.verify_importer() != result["importer"]:
        raise RuntimeError("The running importer differs from the checkpoint")
    for image, expected in result["images"].items():
        if rq2.run(["docker", "image", "inspect", "--format", "{{.Id}}", image]) != expected:
            raise RuntimeError(f"The image changed: {image}")
    if json.loads(rq2.psql("postgres", SETTINGS)) != result["postgres_settings"]:
        raise RuntimeError("PostgreSQL settings changed")
    for name, expected in result["config_fingerprints"].items():
        if rq2.fingerprint(rq2.ROOT / name) != expected:
            raise RuntimeError(f"The configuration changed: {name}")
    recorded = result.get("preparation_directory", ".")
    baseline = (rq2.HISTORICAL_SINGLE_RUN if recorded == "." else (rq2.RESULTS / recorded).resolve())
    if baseline.parent != rq2.SINGLE_RUNS or not re.fullmatch(r"[0-9]{14}", baseline.name):
        raise RuntimeError("Invalid preparation directory in checkpoint")
    datasets = {"raw": rq2.RAW, "filtered": baseline / rq2.FILTERED_NAME}
    for variant, path in datasets.items():
        if rq2.fingerprint(path) != result["inputs"][variant]:
            raise RuntimeError(f"The input changed: {variant}")
    expected_order = [(number, position, variant) for number, order in enumerate(ORDER, 1)
                      for position, variant in enumerate(order, 1)]
    actual_order = [(run["round"], run["position"], run["dataset"]) for run in result["runs"]]
    if actual_order != expected_order[:len(actual_order)]:
        raise RuntimeError("Checkpoint order does not match the benchmark schedule")
    for run in result["runs"]:
        if run["status"] != "complete":
            name = f"rq2_{stamp}_r{run['round']}_{run['dataset']}"
            attempts = result.get("unmeasured_attempts", [])
            name += "_retry" * sum(a["round"] == run["round"] and a["dataset"] == run["dataset"]
                                   for a in attempts)
            if rq2.psql("postgres", f"SELECT datname FROM pg_database WHERE datname='{name}';"):
                result.setdefault("unmeasured_attempts", []).append({
                    "database": name, "round": run["round"], "dataset": run["dataset"],
                    "import_started_utc": run.get("import_started_utc"),
                })
                print(f"Preserving unmeasured database {name}; retrying in a fresh database", flush=True)
    result["runs"] = [run for run in result["runs"] if run["status"] == "complete"]
    result.setdefault("resumes", []).append({"timestamp_utc": timestamp(), "checkpoint": checkpoint.name})
    result.pop("finished_utc", None)
    result["status"] = "running"
    migrations = sorted((rq2.ROOT / "database/migrations").glob("*.sql"))
    run_rounds(directory, result, stamp, migrations, datasets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", type=Path, help="Resume an unfinished 2.3.1 series using clean databases")
    parser.add_argument("--preparation", metavar="UTC_STAMP", help="Select a completed preparation by timestamp")
    args = parser.parse_args()
    if args.resume and args.preparation:
        parser.error("--resume uses the preparation recorded in the checkpoint")
    if os.name != "nt":
        raise RuntimeError("This benchmark uses the Windows keep-awake API")
    set_execution_state = ctypes.windll.kernel32.SetThreadExecutionState
    set_execution_state.argtypes = [ctypes.c_uint32]
    set_execution_state.restype = ctypes.c_uint32
    continuous, system_required, display_required = 0x80000000, 0x1, 0x2
    if not set_execution_state(continuous | system_required | display_required):
        raise RuntimeError("Windows declined the keep-awake request")
    try:
        if args.resume:
            resume(args.resume)
        else:
            benchmark(args.preparation)
    finally:
        set_execution_state(continuous)
