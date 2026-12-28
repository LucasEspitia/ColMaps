"""Filter the fixed Colombia extract using the versioned RQ2 rules."""

import argparse
import csv
import hashlib
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from download_osm import OUTPUT_PATH as RAW, calculate_sha256, verify_dataset

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "filters/02_validated_feature_scope.csv"
RULES = ROOT / "filters/03_preparation_rules.json"
OUTPUT = ROOT / "processed/colombia-colmaps.osm.pbf"


ARCHIVE = ROOT / "reference" / OUTPUT.name
ARCHIVE_SHA = "5da216f4f94e2d99df1665ced3000315315280f7a523b153c59b3cbb76c9e312"
SCOPE_SHA = "c030e2627b8f7890429a079eeb026adf3e2f54fb04c40c4dc7147367ee35c857"


def run_pipeline(force: bool = False) -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent) as directory:
        temporary = Path(directory) / OUTPUT.name
        if RAW.is_file():
            if not verify_dataset(RAW):
                raise ValueError("Unexpected Colombia extract")
            with SCOPE.open(encoding="utf-8-sig", newline="") as stream:
                expressions = [
                    f"{row['osm_key']}={row['osm_value']}"
                    for row in csv.DictReader(stream)
                    if row["decision"] in {"RETAIN", "REFINE"}
                ]
            if not expressions:
                raise ValueError("No validated OSM filters found")
            print(f"Filtering with {len(expressions)} validated OSM expressions.")
            subprocess.run(
                ["osmium", "tags-filter", RAW, *expressions, "-o", temporary],
                check=True,
            )
        else:
            if force:
                raise FileNotFoundError(f"Filtering from scratch requires {RAW}")
            # Git checkouts may use CRLF on Windows. Compare canonical LF bytes.
            scope = SCOPE.read_bytes().replace(b"\r\n", b"\n")
            if hashlib.sha256(scope).hexdigest() != SCOPE_SHA:
                raise ValueError("Changed filtering scope requires the original PBF")
            print("Using the archived RQ2 filtered extract (no raw PBF present).")
            shutil.copyfile(ARCHIVE, temporary)
            if calculate_sha256(temporary) != ARCHIVE_SHA:
                raise ValueError("Archived RQ2 PBF failed SHA-256 verification")
        temporary.replace(OUTPUT)

    for source in (SCOPE, RULES):
        shutil.copyfile(source, OUTPUT.parent / source.name)
    print(f"Prepared {OUTPUT} and published POI rules.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Require the raw PBF")
    run_pipeline(force=parser.parse_args().force)
