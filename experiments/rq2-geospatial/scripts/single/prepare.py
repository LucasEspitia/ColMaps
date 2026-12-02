"""Prepare the two RQ2 databases in a dedicated Docker Compose project."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
import shutil
import subprocess


HERE = Path(__file__).resolve().parents[2]
ROOT = HERE.parents[1]
RESULTS = HERE / "results"
RAW = ROOT / "data-pipeline/raw/colombia-260901.osm.pbf"
CANONICAL = ROOT / "data-pipeline/processed/colombia-colmaps.osm.pbf"
FILTERED_NAME = "colombia-colmaps.osm.pbf"
SCOPE = ROOT / "data-pipeline/filters/02_validated_feature_scope.csv"
RULES = SCOPE.with_name("03_preparation_rules.json")
COMPOSE = ["docker", "compose", "-p", "colmaps-rq2", "-f", str(HERE / "compose.yml")]
SINGLE_RUNS = RESULTS / "single"
HISTORICAL_SINGLE_RUN = SINGLE_RUNS / "20261130063333"
GIB = 1024**3
EXPECTED_OSM2PGSQL = "2.3.1"
IMPORTER_IMAGE = "colmaps-rq2:latest"
OSM2PGSQL = "/opt/rq2-osm2pgsql/bin/osm2pgsql"
TIMED = (
    "import subprocess,sys,time; start=time.perf_counter(); "
    "subprocess.run(sys.argv[1:],check=True); print('elapsed_seconds=' + "
    "str(time.perf_counter()-start), flush=True)"
)


def run(command, *, log=None):
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", cwd=HERE)
    if log:
        (RESULTS / log).write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{command[:12]} failed\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def docker_compose(*args, **kwargs):
    return run([*COMPOSE, *args], **kwargs)


def psql(database, sql):
    return docker_compose("exec", "-T", "db", "psql", "-XqAt", "-v", "ON_ERROR_STOP=1",
                          "-U", "rq2", "-d", database, "-c", sql)


def tool(service, *args, **kwargs):
    return docker_compose("run", "--rm", "--no-deps", "-T", service, *args, **kwargs)


def verify_importer():
    output = tool("importer", "sh", "-ec",
                  'test "$(readlink -f "$(command -v osm2pgsql)")" = "$1"; printf "RQ2_IMPORTER_METADATA\n"; readlink -f "$1"; sha256sum "$1"; "$1" --version 2>&1',
                  "verify-osm2pgsql", OSM2PGSQL)
    _, marker, metadata = output.rpartition("RQ2_IMPORTER_METADATA\n")
    if not marker:
        raise RuntimeError(f"Could not read the RQ2 importer metadata\n{output}")
    executable, digest, version_output = metadata.split("\n", 2)
    matches = re.findall(r"\bosm2pgsql version (\S+)", version_output)
    if executable != OSM2PGSQL or matches != [EXPECTED_OSM2PGSQL]:
        raise RuntimeError(f"Expected osm2pgsql {EXPECTED_OSM2PGSQL}\n{output}")
    return {"version": matches[0], "path": executable, "sha256": digest.split()[0],
            "version_output": version_output}


def timed(service, *args, log):
    output = tool(service, "python", "-c", TIMED, *args, log=log)
    return float(output.rsplit("elapsed_seconds=", 1)[1])


def fingerprint(path):
    with path.open("rb") as source:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(source, "sha256").hexdigest()}


def preparation_directory(stamp=None):
    if stamp is not None:
        if not re.fullmatch(r"[0-9]{14}", stamp):
            raise ValueError("Expected a UTC timestamp in YYYYMMDDHHMMSS format")
        candidates = [SINGLE_RUNS / stamp]
    else:
        candidates = sorted(
            (path for path in SINGLE_RUNS.glob("[0-9]*") if re.fullmatch(r"[0-9]{14}", path.name)),
            reverse=True,
        )
    for directory in candidates:
        if all((directory / name).is_file() for name in (
            "configuration.json", "timings.json", "poi-equivalence.json", FILTERED_NAME
        )):
            return directory
    raise RuntimeError("No completed RQ2 preparation found")


def container_pbf(path):
    return f"/raw/{path.name}" if path == RAW else "/results/" + path.relative_to(RESULTS).as_posix()


def database_names(directory):
    prefix = "colmaps_rq2" if directory == HISTORICAL_SINGLE_RUN else f"rq2_prep_{directory.name}"
    return {variant: f"{prefix}_{variant}" for variant in ("raw", "filtered")}


def compare_filtered_artifact(filtered):
    return docker_compose(
        "run", "--rm", "--no-deps", "-T", "-v", f"{CANONICAL}:/canonical.pbf:ro",
        "osmium", "bash", "-eo", "pipefail", "-c",
        'for pbf in /canonical.pbf "$1"; do osmium cat "$pbf" -f opl | sha256sum; done',
        "compare", container_pbf(filtered),
    ).splitlines()


def save(directory, name, data):
    (directory / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def prepare():
    directory = SINGLE_RUNS / datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    directory.mkdir(parents=True)
    filtered = directory / FILTERED_NAME
    print(f"Preparation results: {directory}", flush=True)
    info = json.loads(run(["docker", "info", "--format", "{{json .}}"]))
    host_free = shutil.disk_usage(ROOT).free
    resources = {"host_free_bytes": host_free, "docker_cpus": info["NCPU"],
                 "docker_memory_bytes": info["MemTotal"], "docker_server": info["ServerVersion"]}
    if host_free < 20 * GIB or info["MemTotal"] < 4 * GIB or info["NCPU"] < 2:
        raise RuntimeError(f"Insufficient resources for the RQ2 imports: {resources}")
    inputs = {path.name: fingerprint(path) for path in (RAW, SCOPE, RULES)}
    images = {
        name: run(["docker", "image", "inspect", "--format", "{{.Id}}", name])
        for name in ("postgis/postgis:18-3.6", IMPORTER_IMAGE, "colmaps-data-pipeline:latest")
    }

    docker_compose("up", "-d", "--wait", "db")
    disk = docker_compose("exec", "-T", "db", "df", "-Pk", "/var/lib/postgresql")
    resources["docker_volume_free_bytes"] = int(disk.splitlines()[-1].split()[3]) * 1024
    save(directory, "resources", resources)
    if resources["docker_volume_free_bytes"] < 20 * GIB:
        raise RuntimeError("Docker database volume has less than 20 GiB free")
    importer = verify_importer()
    versions = {"postgres": psql("postgres", "SHOW server_version;"),
                "postgis": psql("postgres", "SELECT default_version FROM pg_available_extensions WHERE name='postgis';"),
                "osm2pgsql": importer["version"],
                "osmium": tool("osmium", "osmium", "--version")}
    save(directory, "configuration", {"images": images, "versions": versions, "inputs": inputs, "importer": importer})
    with SCOPE.open(encoding="utf-8-sig", newline="") as source:
        expressions = [f"{row['osm_key']}={row['osm_value']}" for row in csv.DictReader(source)
                       if row["decision"] in {"RETAIN", "REFINE"}]
    print("Timing Osmium primary filtering", flush=True)
    filtering = timed("osmium", "osmium", "tags-filter", f"/raw/{RAW.name}",
                      *expressions, "-o", container_pbf(filtered), "--overwrite",
                      log=directory / "osmium.log")
    inputs["regenerated_filtered"] = fingerprint(filtered)
    if CANONICAL.is_file():
        inputs["existing_filtered"] = fingerprint(CANONICAL)
    timings = {"osmium_filter_seconds": filtering, "datasets": {}}
    save(directory, "configuration", {"images": images, "versions": versions, "inputs": inputs, "importer": importer})
    save(directory, "timings", timings)

    build_databases(directory, timings)


def build_databases(directory, timings):
    filtering = timings["osmium_filter_seconds"]
    sizes = {}
    datasets = {"raw": RAW, "filtered": directory / FILTERED_NAME}
    for variant, database in database_names(directory).items():
        container_path = container_pbf(datasets[variant])
        psql("postgres", f"CREATE DATABASE {database} TEMPLATE template0;")
        psql(database, "CREATE EXTENSION postgis;")
        print(f"Importing {database}", flush=True)
        import_seconds = timed("importer", OSM2PGSQL, "--create", "-O", "flex",
                               "-S", "/app/database/osm2pgsql/colmaps.lua", "-d", database,
                               container_path, log=directory / f"{variant}-import.log")
        if psql(database, "SELECT EXISTS (SELECT 1 FROM public.osm_features);") != "t":
            raise RuntimeError(f"Empty import in {database}")
        for migration in sorted((ROOT / "database/migrations").glob("*.sql")):
            psql(database, migration.read_text(encoding="utf-8"))
        print(f"Building POIs in {database}", flush=True)
        poi_seconds = timed("importer", "env", f"PGDATABASE={database}", "python",
                            "/app/database/scripts/build_pois.py", "--direct",
                            log=directory / f"{variant}-pois.log")
        timings["datasets"][variant] = {
            "osm2pgsql_seconds": import_seconds,
            "poi_generation_seconds": poi_seconds,
            "measured_total_seconds": import_seconds + poi_seconds + (filtering if variant == "filtered" else 0),
        }
        sizes[variant] = json.loads(psql(database, (HERE / "sql" / "sizes.sql").read_text()))
        save(directory, "timings", timings)
        save(directory, "sizes", sizes)

    verify(directory)
    write_report(directory)


def verify(directory):
    print("Comparing POI records", flush=True)
    names = database_names(directory)
    compare = (HERE / "sql" / "compare.sql").read_text().replace(
        "dbname=colmaps_rq2_filtered ", f"dbname={names['filtered']} ", 1)
    filtered = directory / FILTERED_NAME
    if CANONICAL.is_file():
        existing, regenerated = (line.split()[0] for line in compare_filtered_artifact(filtered))
        save(directory, "filtered-artifact", {"existing_opl_sha256": existing,
                                              "regenerated_opl_sha256": regenerated,
                                              "object_stream_equal": existing == regenerated})
    save(directory, "poi-equivalence", json.loads(psql(names["raw"], compare)))


def write_report(directory):
    timings, sizes, comparison, config = (
        json.loads((directory / name).read_text(encoding="utf-8"))
        for name in ("timings.json", "sizes.json", "poi-equivalence.json", "configuration.json")
    )
    versions = config["versions"]
    lines = [
        "# RQ2 single import report",
        "",
        f"Run {directory.name} (UTC). One import per input using osm2pgsql "
        f"{versions['osm2pgsql']}, PostgreSQL {versions['postgres']}, "
        f"and PostGIS {versions['postgis']}.",
        "",
        "[Timings](timings.json) | [Storage](sizes.json) | "
        "[POI comparison](poi-equivalence.json) | [Configuration](configuration.json) | "
        "[Reproduction instructions](../../../README.md)",
        "",
        "## Timings",
        "",
        "| Input | Osmium (s) | osm2pgsql (s) | POI build (s) | Import + POI (s) | Measured total (s) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for variant in ("raw", "filtered"):
        time = timings["datasets"][variant]
        osmium = f"{timings['osmium_filter_seconds']:.2f}" if variant == "filtered" else "-"
        importing = time["osm2pgsql_seconds"]
        pois = time["poi_generation_seconds"]
        lines.append(
            f"| {variant} | {osmium} | {importing:.2f} | {pois:.2f} | "
            f"{importing + pois:.2f} | {time['measured_total_seconds']:.2f} |"
        )
    lines += [
        "",
        "The filtered total includes the Osmium pass. Timings describe a single run "
        "with no cache reset or estimate of timing variability.",
        "",
        "## Storage and row counts",
        "",
        "| Input | Table | Rows | Null geometries | Table (MiB) | Indexes (MiB) |",
        "|---|---|---:|---:|---:|---:|",
    ]
    poi_counts = []
    for variant in ("raw", "filtered"):
        for table in sizes[variant]:
            if table["table_name"] == "pois":
                poi_counts.append(table["row_count"])
            lines.append(
                f"| {variant} | {table['table_name']} | {table['row_count']:,} | "
                f"{table['null_geometry_rows']:,} | {table['table_bytes'] / 1024**2:.2f} | "
                f"{table['index_bytes'] / 1024**2:.2f} |"
            )
    fields = {
        "raw_only": "Raw only", "filtered_only": "Filtered only", "name_changed": "Name",
        "categories_changed": "Classification", "tags_changed": "Tags",
        "marker_changed": "Marker geometry", "source_geometry_changed": "Source geometry",
    }
    matched = comparison["matched_ids"]
    equivalent = poi_counts == [matched, matched] and all(comparison[key] == 0 for key in fields)
    lines += [
        "",
        "## POI equivalence",
        "",
        f"**{'Exact match' if equivalent else 'Differences found'}** across the two inputs. "
        f"Matched OSM identities by type and ID: {matched:,}.",
        "",
        "| Comparison | Differences |",
        "|---|---:|",
    ]
    lines.extend(f"| {label} | {comparison[key]:,} |" for key, label in fields.items())
    (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", nargs="?", const="", metavar="UTC_STAMP",
                        help="Compare POIs for the latest preparation or a specified timestamp")
    mode.add_argument("--report", nargs="?", const="", metavar="UTC_STAMP",
                      help="Generate the report from saved JSON without importing")
    args = parser.parse_args()
    if args.verify is not None:
        directory = preparation_directory(args.verify or None)
        verify(directory)
        write_report(directory)
    elif args.report is not None:
        write_report(preparation_directory(args.report or None))
    else:
        prepare()
