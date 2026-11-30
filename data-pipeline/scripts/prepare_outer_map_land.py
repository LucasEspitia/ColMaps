"""Extract the outer ColMaps land mask from OSM split land polygons.

The detailed inner region is generated separately; this extract only covers the
additional navigation area and keeps ocean transparent. See the map README.
"""
import argparse
import gzip
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

import shapefile
from shapely import make_valid
from shapely.geometry import box, mapping, shape

REGION = (-91.0, -14.0, -55.0, 22.0)
INNER_REGION = (-83.0, -9.0, -61.0, 17.0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--land-zip', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    outer_region = box(*REGION).difference(box(*INNER_REGION))
    features = []
    with tempfile.TemporaryDirectory(prefix='colmaps-outer-') as temp, zipfile.ZipFile(args.land_zip) as archive:
        shp_files = [name for name in archive.namelist() if name.endswith('.shp')]
        if len(shp_files) != 1:
            raise ValueError('Expected exactly one shapefile in the land archive')
        base = shp_files[0][:-4]
        local = Path(temp) / 'land'
        for ext in ('.shp', '.shx', '.dbf'):
            with archive.open(base + ext) as source, local.with_suffix(ext).open('wb') as dest:
                shutil.copyfileobj(source, dest)
        with shapefile.Reader(str(local)) as reader:
            for item in reader.iterShapes(bbox=REGION):
                geometry = shape(item.__geo_interface__)
                if not geometry.intersects(outer_region):
                    continue
                # Outside Colombia, ~11m simplification keeps the additional
                # download small while the detailed Colombian coast stays intact.
                geometry = make_valid(geometry).simplify(0.0001, preserve_topology=True)
                geometry = make_valid(geometry.intersection(outer_region))
                if not geometry.is_empty:
                    features.append({'type': 'Feature', 'properties': {'colombia': False}, 'geometry': mapping(geometry)})
    if not features:
        raise ValueError('No OSM land found in the outer region')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps({'type': 'FeatureCollection', 'features': features}, separators=(',', ':')).encode('utf8')
    with args.output.open('wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0, compresslevel=9) as target:
            target.write(data)
    print(f'Prepared {len(features)} land features')


if __name__ == '__main__':
    main()
