"""Regression checks for the archived supplementary OSM land mask."""
import gzip
import json
import unittest
from pathlib import Path

from shapely.geometry import Point, box, shape
from shapely.strtree import STRtree


class OuterMapLandTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / 'reference' / 'map-outer-land.geojson.gz'
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            data = json.load(stream)
        cls.geometries = [shape(feature['geometry']) for feature in data['features']]
        cls.tree = STRtree(cls.geometries)

    def test_nearby_countries_and_ocean(self):
        for name, x, y, expected in (
            ('San Jose', -84.09, 9.93, True),
            ('Managua', -86.25, 12.12, True),
            ('Georgetown', -58.16, 6.81, True),
            ('Lima', -77.04, -12.05, True),
            ('Bogota', -74.08, 4.65, False),
            ('Pacific Ocean', -89.0, 3.0, False),
        ):
            with self.subTest(name=name):
                self.assertEqual(bool(len(self.tree.query(Point(x, y), predicate='intersects'))), expected)

    def test_detailed_region_is_not_covered(self):
        inner = box(-83, -9, -61, 17)
        for index in self.tree.query(inner, predicate='intersects'):
            self.assertLess(self.geometries[index].intersection(inner).area, 1e-12)


if __name__ == '__main__':
    unittest.main()
