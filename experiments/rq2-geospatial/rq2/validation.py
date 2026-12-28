"""Verify the archived cohort and compare live POI records."""

import json
import re

from .config import CONFIG, DATABASES, EXPECTED_OSM2PGSQL, HERE, RESULTS, load
from .infrastructure import container_pbf, docker_compose, fingerprint, psql


def verified_cohort():
    path = RESULTS / "repetitions" / CONFIG["series"] / "measurements.json"
    record = load(path)
    round_number = CONFIG["round"]
    databases = {row["dataset"]: row["database"] for row in record["runs"] if row["round"] == round_number}
    if (databases != DATABASES or record["versions"]["osm2pgsql"] != EXPECTED_OSM2PGSQL or not any(
        row["round"] == round_number and row["equivalent"] and row["matched_ids"] == CONFIG["poi_count"]
        for row in record["round_verifications"]
    )):
        raise RuntimeError("The configured databases do not match the archived verified cohort")
    return {"record": path.relative_to(HERE).as_posix(), **fingerprint(path)}


def compare_pois(databases, *, execute=None, private_socket=False):
    if any(not re.fullmatch(r"[a-z0-9_]+", name) for name in databases.values()):
        raise ValueError("Invalid PostgreSQL database name")
    query = (HERE / "sql/compare.sql").read_text(encoding="utf-8")
    query = query.replace("dbname=colmaps_rq2_filtered ", f"dbname={databases['filtered']} ", 1)
    if private_socket:
        query = query.replace(" user=rq2'", " user=rq2 host=/tmp'")
    result = json.loads((execute or psql)(databases["raw"], query))
    result["equivalent"] = bool(result["matched_ids"]) and all(
        value == 0 for key, value in result.items() if key not in {"matched_ids", "difference_examples"}
    )
    return result


def compare_filtered_artifact(canonical, filtered):
    output = docker_compose(
        "run", "--rm", "--no-deps", "-T", "-v", f"{canonical}:/canonical.pbf:ro",
        "osmium", "bash", "-eo", "pipefail", "-c",
        'for pbf in /canonical.pbf "$1"; do osmium cat "$pbf" -f opl | sha256sum; done',
        "compare", container_pbf(filtered),
    )
    existing, regenerated = (line.split()[0] for line in output.splitlines())
    return {"existing_opl_sha256": existing, "regenerated_opl_sha256": regenerated,
            "object_stream_equal": existing == regenerated}
