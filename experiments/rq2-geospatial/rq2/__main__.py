"""Unified entry point for RQ2 imports, query measurements, and POI comparisons."""

import argparse
import hashlib
import os
from pathlib import Path
import sys

from .config import CONFIG, DATABASES, HERE, REGIONS, REPOSITORY, ROOT
from .infrastructure import docker_compose, keep_awake, psql
from .metrics import report, summarize
from .runner import execution, git_metadata, paired_series, save, write_samples
from .validation import compare_pois, verified_cohort


def query(args, directory, manifest, rows):
    from contextlib import ExitStack

    manifest["cohort"] = verified_cohort()
    manifest["software"]["osm2pgsql"] = CONFIG["osm2pgsql"]
    source = Path("/backend-src" if os.environ.get("RQ2_CONTAINER") else ROOT / "backend/src") / REPOSITORY
    manifest["repository_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    regions = dict(list(REGIONS.items())[:1]) if args.smoke else REGIONS
    manifest["regions"] = regions
    plans = []
    try:
        with ExitStack() as stack:
            if args.experiment == "sql":
                from .spatial import sql_cases

                cases = sql_cases(stack, regions, source, manifest)
            else:
                from .http import api_instances, http_cases

                manifest["api_instances"] = api_instances()
                cases = http_cases(stack, regions)
            paired_series(args.experiment, cases, args.repetitions, args.warmups, rows, plans, manifest)
    finally:
        if args.experiment == "sql":
            save(directory, "plans", plans)
        if "sql_server" in manifest:
            manifest["software"].update(manifest["sql_server"]["raw"])


def main():
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("experiment", choices=("import", "sql", "http", "map"))
    run.add_argument("--repetitions", type=int)
    run.add_argument("--warmups", type=int)
    run.add_argument("--smoke", action="store_true")
    run.add_argument("--preparation", help="Import input directory relative to results/")
    validate = commands.add_parser("validate")
    validate.add_argument("target", choices=("pois",))
    args = parser.parse_args()

    if args.command == "validate":
        with keep_awake() as awake, execution("validation", 1, 0) as (directory, manifest):
            manifest["environment"]["windows_keep_awake"] = awake
            manifest["cohort"] = verified_cohort()
            manifest["software"].update(
                postgres=psql("postgres", "SHOW server_version;"),
                postgis=psql(DATABASES["raw"], "SELECT postgis_lib_version();"),
                osm2pgsql=CONFIG["osm2pgsql"],
            )
            result = compare_pois(DATABASES)
            save(directory, "validation", result)
            if not result["equivalent"] or result["matched_ids"] != CONFIG["poi_count"]:
                raise RuntimeError(f"POI validation failed: {result}")
            print(f"Matched {result['matched_ids']:,} POIs")
        return

    importing = args.experiment == "import"
    args.repetitions = args.repetitions if args.repetitions is not None else (1 if importing or args.smoke else 30)
    args.warmups = args.warmups if args.warmups is not None else (0 if importing else 1 if args.smoke else 5)
    if args.repetitions < 1 or args.warmups < 0 or (importing and args.warmups):
        parser.error("Use positive repetitions and nonnegative warmups (zero warmups for imports)")
    if args.smoke and (args.repetitions != 1 or args.warmups > 1):
        parser.error("Smoke runs use one repetition and at most one warm-up")
    if args.preparation and not importing:
        parser.error("--preparation is only available for imports")

    if args.experiment == "sql" and not os.environ.get("RQ2_CONTAINER"):
        with keep_awake() as awake:
            output = docker_compose(
                "run", "--rm", "-T", "-e", "RQ2_GIT=" + json.dumps(git_metadata()),
                "-e", f"RQ2_KEEP_AWAKE={int(awake)}",
                "sql-runner", "python", "-m", "rq2", *sys.argv[1:],
            )
            print(output, flush=True)
        return

    with keep_awake() as awake, execution(args.experiment, args.repetitions, args.warmups, args.smoke) as (directory, manifest):
        manifest["environment"]["windows_keep_awake"] = awake or os.environ.get("RQ2_KEEP_AWAKE") == "1"
        rows = []
        try:
            if importing:
                from .imports import experiment

                experiment(args, directory, manifest, rows)
            else:
                if args.experiment == "map":
                    from .rendering import experiment as render

                    manifest["cohort"] = verified_cohort()
                    manifest["software"]["osm2pgsql"] = CONFIG["osm2pgsql"]
                    render(args, directory, manifest, rows)
                else:
                    query(args, directory, manifest, rows)
        finally:
            for row in rows:
                if "latency_ms" in row:
                    row["value"] = row["latency_ms"]
            write_samples(directory, rows)
            statistics = summarize(rows)
            save(directory, "summary", statistics)
            if rows:
                report(directory, manifest, statistics)


if __name__ == "__main__":
    main()
