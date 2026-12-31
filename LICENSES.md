# ColMaps licences and attribution

## Software

ColMaps application code and analysis scripts are covered by the [MIT licence](LICENSE).
Third-party dependencies retain their respective licences.

## Geographic databases

© OpenStreetMap contributors. Geofabrik GmbH supplied the
[Colombia extract](https://download.geofabrik.de/south-america/colombia.html).
ColMaps prepared the filtered derivative. Both PBFs in the
[research deposit](https://doi.org/10.5281/zenodo.25731342) are distributed
under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Preserve [OpenStreetMap attribution](https://www.openstreetmap.org/copyright)
and follow the applicable share-alike requirements for derivative databases.

The [Colombia outline and neighbouring land mask](frontend/public/map/README.txt)
are also derived from OpenStreetMap. The [map component](frontend/src/app/features/map/components/map-canvas/map-canvas.ts)
supplies this attribution for the geographic layer:

> Land and boundaries: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)

## Hosted maps

Keep the map attribution control enabled. The [basemap configuration](frontend/src/app/features/map/config/basemaps.ts)
uses OpenFreeMap for Liberty, Bright, Positron and Fiord. Follow the
[provider's attribution guidance](https://openfreemap.org/quick_start/):

> [OpenFreeMap](https://openfreemap.org/) © [OpenMapTiles](https://openmaptiles.org/) Data from [OpenStreetMap](https://www.openstreetmap.org/copyright)

The RQ2 [cartography log](experiments/rq2-geospatial/results/runs/20261203050815_6aeeeb32/cartography.json)
records Natural Earth raster tiles served through OpenFreeMap. The underlying
[Natural Earth data](https://www.naturalearthdata.com/about/terms-of-use/) are public domain.
The Dark option uses a separate [Actionbound-hosted style](https://map.actionbound.com/styles/high-contrast-pattern/style.json).
Retain source-specific credits and check provider terms before redistributing
third-party styles or tiles. Hosted basemaps are excluded from the deposit.

## Research outputs

The original experimental measurements, statistical results and accompanying
research documentation published on [Zenodo](https://doi.org/10.5281/zenodo.25731342)
are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Credit the creators, cite the record, link to the licence and indicate changes.
The software and geographic databases retain the licences described above.
