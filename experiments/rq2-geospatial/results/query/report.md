# RQ2 spatial SQL and HTTP results

December 2, 2026. Verified round 1 databases, PostgreSQL 18.6 and PostGIS 3.6.4. Five warm-up pairs and 30 measured pairs per case. Both datasets used the same application image.

- SQL: [samples](sql/20261202033556/samples.csv) | [statistics](sql/20261202033556/summary.json) | [plans](sql/20261202033556/plans.json) | [configuration](sql/20261202033556/metadata.json)
- HTTP: [samples](http/20261202033748/samples.csv) | [statistics](http/20261202033748/summary.json) | [configuration](http/20261202033748/metadata.json)

Each latency cell shows the raw and filtered medians, in milliseconds.

| Window | POIs before cap | SQL viewport | SQL count | SQL detail | HTTP viewport | HTTP detail |
|---|---:|---:|---:|---:|---:|---:|
| Bogotá | 19,581 | 20.594 / 19.877 | 11.372 / 11.468 | 454.353 / 41.454 | 27.660 / 28.227 | 479.131 / 57.005 |
| Medellí | 7,242 | 8.351 / 8.261 | 4.986 / 5.212 | 341.832 / 33.390 | 15.333 / 15.795 | 356.792 / 40.120 |
| Cartagena | 3,141 | 4.533 / 4.075 | 2.443 / 2.298 | 370.924 / 34.712 | 11.150 / 10.748 | 346.577 / 42.105 |
| Villa de Leyva | 373 | 1.103 / 1.086 | 0.407 / 0.378 | 441.919 / 44.409 | 7.616 / 7.498 | 419.150 / 48.998 |
| Leticia | 300 | 0.932 / 0.883 | 0.292 / 0.287 | 541.080 / 53.169 | 7.097 / 6.984 | 418.714 / 50.619 |

Filtering sped up the median detail lookup by 9.95-10.96x in SQL and 8.23-8.89x over HTTP across these windows. The detail plans scan osm_features in both datasets. The viewport queries use the equivalent pois tables, and the uncapped counts are a separate workload.

All 300 HTTP pairs matched byte for byte and returned HTTP 200. The viewport returned 200 records in each window, and the detail endpoint returned one.

The [window definitions](../../windows.json) are the configured city bounds. The tests used normal caches, sequential requests in Docker Desktop, and one detail identity per window. SQL times include plan instrumentation. HTTP times include local networking and response serialization.
