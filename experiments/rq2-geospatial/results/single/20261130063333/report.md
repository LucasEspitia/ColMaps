# RQ2 single import report

Run 20261130063333 (UTC). One import per input using osm2pgsql 1.8.0, PostgreSQL 18.6 (Debian 18.6-1.pgdg13+2), and PostGIS 3.6.4.

[Timings](timings.json) | [Storage](sizes.json) | [POI comparison](poi-equivalence.json) | [Configuration](configuration.json) | [Reproduction instructions](../../../README.md)

## Timings

| Input | Osmium (s) | osm2pgsql (s) | POI build (s) | Import + POI (s) | Measured total (s) |
|---|---:|---:|---:|---:|---:|
| raw | - | 622.33 | 37.78 | 660.11 | 660.11 |
| filtered | 49.76 | 13.35 | 5.06 | 18.42 | 68.17 |

The filtered total includes the Osmium pass. Timings describe a single run with no cache reset or estimate of timing variability.

## Storage and row counts

| Input | Table | Rows | Null geometries | Table (MiB) | Indexes (MiB) |
|---|---|---:|---:|---:|---:|
| raw | osm_features | 5,812,685 | 2 | 1799.10 | 238.90 |
| raw | pois | 187,787 | 0 | 25.80 | 17.57 |
| filtered | osm_features | 209,195 | 0 | 106.07 | 8.42 |
| filtered | pois | 187,787 | 0 | 25.80 | 17.58 |

## POI equivalence

**Exact match** across the two inputs. Matched OSM identities by type and ID: 187,787.

| Comparison | Differences |
|---|---:|
| Raw only | 0 |
| Filtered only | 0 |
| Name | 0 |
| Classification | 0 |
| Tags | 0 |
| Marker geometry | 0 |
| Source geometry | 0 |
