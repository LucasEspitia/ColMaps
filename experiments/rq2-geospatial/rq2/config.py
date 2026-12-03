"""Paths and configuration shared by the RQ2 commands."""

import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1] if not os.environ.get("RQ2_CONTAINER") else HERE
RESULTS = HERE / "results"
RAW = ROOT / "data-pipeline/raw/colombia-260901.osm.pbf"
SCOPE = ROOT / "data-pipeline/filters/02_validated_feature_scope.csv"
RULES = SCOPE.with_name("03_preparation_rules.json")
OSM2PGSQL = "/opt/rq2-osm2pgsql/bin/osm2pgsql"
FILTERED_NAME = "colombia-colmaps.osm.pbf"
REPOSITORY = "poi/repositories/pois.repository.ts"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


CONFIG = load(HERE / "config/experiment.json")
REGIONS = load(HERE / "windows.json")
PROJECT = CONFIG["project"]
DATABASES = CONFIG["databases"]
PORTS = CONFIG["ports"]
EXPECTED_OSM2PGSQL = CONFIG["osm2pgsql"]
IMPORTER_IMAGE = CONFIG["importer_image"]
COMPOSE = ["docker", "compose", "-p", PROJECT, "-f", str(HERE / "compose.yml")]


def latest_preparation():
    candidates = []
    for path in (RESULTS / "runs").glob("*/manifest.json"):
        record = load(path)
        if record.get("experiment") == "import" and record.get("status") == "complete" and record.get("filtered_pbf"):
            candidates.append(path.parent)
    for path in (RESULTS / "single").glob("*/configuration.json"):
        if all((path.parent / name).is_file() for name in ("poi-equivalence.json", FILTERED_NAME)):
            candidates.append(path.parent)
    return max(candidates, key=lambda path: path.name).relative_to(RESULTS).as_posix() if candidates else CONFIG["historical_preparation"]
