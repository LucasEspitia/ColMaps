"""Prepare the ColMaps country mask from OSM land polygons and relation 120027.

Inputs are local files so a particular source snapshot can be archived and reused.
See frontend/public/map/README.txt for acquisition and invocation instructions.
"""

import argparse
import gzip
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

import shapefile
from shapely import make_valid, union_all
from shapely.geometry import Point, box, mapping, shape

REGION = (-83.0, -9.0, -61.0, 17.0)


def read_json(path: Path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            return json.load(stream)
    return json.loads(path.read_text(encoding="utf-8"))


def prepare(land_archive: Path | None, regional_land: Path | None, country_file: Path, output: Path, label_output: Path | None = None, outer_land: Path | None = None) -> None:
    country_data = read_json(country_file)
    if not isinstance(country_data, list) or len(country_data) != 1:
        raise ValueError("Expected the Nominatim lookup result for one OSM relation")
    if country_data[0].get("osm_type") != "relation" or country_data[0].get("osm_id") != 120027:
        raise ValueError("Country input must be Colombia OSM relation 120027")
    colombia = make_valid(shape(country_data[0]["geojson"]))
    region = box(*REGION)
    if regional_land:
        land = shape(read_json(regional_land)["geometry"])
    else:
        assert land_archive is not None
        with tempfile.TemporaryDirectory(prefix="colmaps-land-") as temp, zipfile.ZipFile(land_archive) as archive:
            # Copy only the shapefile components. Never extract archive paths directly.
            shp_files = [name for name in archive.namelist() if name.endswith(".shp")]
            if len(shp_files) != 1:
                raise ValueError("Expected exactly one shapefile in the land archive")
            base = shp_files[0][:-4]
            local = Path(temp) / "land"
            for ext in (".shp", ".shx", ".dbf"):
                with archive.open(base + ext) as source, local.with_suffix(ext).open("wb") as dest:
                    shutil.copyfileobj(source, dest)
            with shapefile.Reader(str(local)) as reader:
                parts = [
                    make_valid(shape(item.__geo_interface__)).intersection(region)
                    for item in reader.iterShapes(bbox=REGION)
                ]
        # About two metres at the equator; simplify once before splitting so both
        # output polygons continue to share precisely the same edge.
        land = make_valid(union_all(parts)).simplify(0.00002, preserve_topology=True)
    if land.is_empty or not land.is_valid:
        raise ValueError("Invalid or empty regional land geometry")
    # One split of the same land surface prevents overlaps between the mask and Colombia.
    colombian_land = make_valid(land.intersection(colombia))
    other_land = make_valid(land.difference(colombia))
    if colombian_land.intersection(other_land).area > 1e-12:
        raise ValueError("Colombian and neighboring land overlap")
    for label, point, expected in (
        ("Bogota", Point(-74.08, 4.65), True),
        ("La Guajira", Point(-72.13, 12.23), True),
        ("San Andres land", Point(-81.7, 12.58), True),
        ("Providencia land", Point(-81.37, 13.35), True),
        ("Quito", Point(-78.47, -0.18), False),
        ("Caracas", Point(-66.91, 10.49), False),
    ):
        if colombian_land.covers(point) != expected or other_land.covers(point) == expected:
            raise ValueError(f"Unexpected land classification at {label}")
    # A town coordinate may fall just offshore at coastline resolution; verify
    # each island has Colombian land nearby and lies in the OSM country relation.
    for label, point in (
        ("San Andres", Point(-81.7, 12.56)),
        ("Providencia", Point(-81.37, 13.35)),
    ):
        if not colombia.covers(point) or colombian_land.distance(point) > 0.03:
            raise ValueError(f"Missing Colombian island land near {label}")
    # These locations are offshore in the OSM coastline snapshot. No land
    # mask or Colombian outline should extend across them.
    for label, point in (
        ("Cabo de la Vela offshore", Point(-72.17, 12.25)),
        ("San Andres offshore", Point(-81.7, 12.56)),
    ):
        if land.covers(point):
            raise ValueError(f"Expected OSM ocean at {label}")
    features = [
        {"type": "Feature", "properties": {"colombia": flag}, "geometry": mapping(geom)}
        for flag, geom in ((False, other_land), (True, colombian_land))
    ]
    if outer_land:
        outer = read_json(outer_land)
        if outer.get("type") != "FeatureCollection" or not outer.get("features"):
            raise ValueError("Invalid outer land feature collection")
        for feature in outer["features"]:
            if feature.get("properties", {}).get("colombia") is not False:
                raise ValueError("The outer land mask must not contain Colombian features")
        features.extend(outer["features"])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")), encoding="utf-8")
    if label_output:
        # A simplified OSM administrative area keeps place labels (including
        # coastal and island labels) while excluding neighboring countries.
        label_area = colombia.simplify(0.002, preserve_topology=True)
        if label_area.geom_type != "MultiPolygon":
            raise ValueError("Expected a multipolygon for the Colombia label filter")
        label_output.parent.mkdir(parents=True, exist_ok=True)
        label_output.write_text(
            "// Generated by data-pipeline/scripts/prepare_map_boundaries.py; do not edit by hand.\n"
            "import type { MultiPolygon } from 'geojson';\n\n"
            "export const COLOMBIA_LABEL_AREA: MultiPolygon = "
            + json.dumps(mapping(label_area), separators=(",", ":")) + ";\n",
            encoding="utf-8",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    land_input = parser.add_mutually_exclusive_group(required=True)
    land_input.add_argument("--land-zip", type=Path)
    land_input.add_argument("--regional-land", type=Path)
    parser.add_argument("--colombia-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--label-output", type=Path, help="Optional generated TypeScript place-label area")
    parser.add_argument("--outer-land", type=Path, help="Archived additional land surrounding the detailed region")
    args = parser.parse_args()
    prepare(args.land_zip, args.regional_land, args.colombia_json, args.output, args.label_output, args.outer_land)


if __name__ == "__main__":
    main()
