# ColMaps geographic layer

The `colombia-region.geojson` mask and outline are derived from OpenStreetMap
and are licensed under the ODbL: https://www.openstreetmap.org/copyright.
The source land polygons are assembled from OSM `natural=coastline` ways by
https://osmdata.openstreetmap.de/data/land-polygons.html. Colombia's OSM
administrative relation 120027 includes maritime boundaries; the preparation
script intersects it with OSM land before drawing its outline. The complementary
land polygons form the neighboring-country mask, so neither layer fills oceans.

Reproduce the checked-in dataset from the archived regional inputs (run from the
repository root; Python 3.12 or newer):

    python -m pip install -r data-pipeline/requirements-map-boundaries.txt
    python data-pipeline/scripts/prepare_map_boundaries.py --regional-land data-pipeline/reference/map-land.geojson.gz --colombia-json data-pipeline/reference/colombia-relation.json.gz --outer-land data-pipeline/reference/map-outer-land.geojson.gz --output frontend/public/map/colombia-region.geojson --label-output frontend/src/app/features/map/config/colombia-label-area.ts

The input land is the OSM land-polygons-split-4326 shapefile snapshot published
29 November 2026, clipped to [-83, -9, -61, 17] and topology-simplified by
0.00002 degrees (approximately 2 metres). It retains Colombian islands. Its
source ZIP had SHA-256
`1d2f8cee4f7f6b1d9064c8999f242a75be7c1a754e99f73403fcfb2bd89669d3`.
The administrative relation was obtained on 30 November 2026 using
https://nominatim.openstreetmap.org/lookup?osm_ids=R120027&format=jsonv2&polygon_geojson=1
and had SHA-256 `90c899df97e77d2fa7ca3ae4dc13c0e093cc561c384dcc3dd8cc4c7fb5a557bf`.
Both archived extracts are in data-pipeline/reference under the ODbL.

To update to newer OSM data, download the WGS84 split land ZIP from the source
page above and a fresh Nominatim lookup, then run the same script with
`--land-zip <archive> --colombia-json <lookup> --output <output>` instead of
`--regional-land`. These public downloads are rolling snapshots; retain them
and record their hashes when updating. The script validates representative land,
ocean, island and neighboring-country locations and checks for polygon overlap.
OSM and OpenFreeMap may use different update dates or tile simplifications.

The optional --label-output generates the simplified administrative area used to
filter place labels. It uses 0.002 degree topology-preserving simplification;
the displayed coastal outline continues to use the more detailed land geometry.

The original detailed land extract covers [-83, -9, -61, 17]. The supplementary
`map-outer-land.geojson.gz` covers the rest of the navigation bounds
[-91, -14, -55, 22] without overlapping that interior. It uses the same OSM
land source, simplified outside the detailed region by 0.0001 degrees (roughly
11 metres). Its SHA-256 is
`cd533dcaa120705e5937c01a2aa19419a26e0bdc3ab7456e4af06826cd0d940f`.
To regenerate this supplementary archive from the same source ZIP:

    python data-pipeline/scripts/prepare_outer_map_land.py --land-zip <archive> --output data-pipeline/reference/map-outer-land.geojson.gz

Pass the resulting archive with `--outer-land` when generating the map GeoJSON.
