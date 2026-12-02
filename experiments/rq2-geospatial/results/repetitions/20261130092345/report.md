# RQ2 repeated import benchmark with osm2pgsql 2.3.1

Series started 2026-11-30T09:23:59.727+00:00 and ended 2026-11-30T10:10:22.456+00:00 (UTC).
Status: **complete**. Docker project: `colmaps-rq2`.

[Measurements](measurements.json) | [Statistics](summary.json) | [Reproduction instructions](../../../README.md)

## Individual results

| Round | Position | Input    | osm2pgsql (s) | POI build (s) | Total (s) |  OSM rows | OSM table / indexes (MiB) | POI rows | POI table / indexes (MiB) | Database (MiB) |
| ----: | -------: | -------- | ------------: | ------------: | --------: | --------: | ------------------------: | -------: | ------------------------: | -------------: |
|     1 |        1 | raw      |        421.54 |         23.60 |    445.14 | 5,812,685 |          1799.09 / 238.90 |  187,787 |             25.80 / 17.63 |        2096.89 |
|     1 |        2 | filtered |         15.98 |          4.43 |     20.41 |   209,195 |             106.07 / 8.42 |  187,787 |             25.80 / 17.51 |         173.22 |
|     2 |        1 | filtered |         18.10 |         12.35 |     30.45 |   209,195 |             106.07 / 8.42 |  187,787 |             25.80 / 17.59 |         173.34 |
|     2 |        2 | raw      |        380.93 |         25.83 |    406.75 | 5,812,685 |          1799.09 / 238.90 |  187,787 |             25.80 / 17.52 |        2096.76 |
|     3 |        1 | filtered |         16.25 |         10.67 |     26.92 |   209,195 |             106.07 / 8.42 |  187,787 |             25.80 / 17.67 |         173.43 |
|     3 |        2 | raw      |        445.63 |         49.85 |    495.47 | 5,812,685 |          1799.10 / 238.90 |  187,787 |             25.80 / 17.63 |        2096.90 |
|     4 |        1 | raw      |        465.05 |         54.19 |    519.24 | 5,812,685 |          1799.10 / 238.90 |  187,787 |             25.80 / 17.60 |        2096.86 |
|     4 |        2 | filtered |         16.14 |         14.11 |     30.25 |   209,195 |             106.07 / 8.42 |  187,787 |             25.80 / 17.60 |         173.36 |

The prior Osmium filter pass took **49.76 s**. Both PBFs were reused, so the repeated totals cover import and POI build only.

## Summary statistics

| Stage                   | Input    |   n | Mean (s) | Median (s) | Min (s) | Max (s) | Sample SD (s) |
| ----------------------- | -------- | --: | -------: | ---------: | ------: | ------: | ------------: |
| osm2pgsql               | raw      |   4 |   428.29 |     433.58 |  380.93 |  465.05 |         36.24 |
| osm2pgsql               | filtered |   4 |    16.62 |      16.20 |   15.98 |   18.10 |          0.99 |
| POI generation          | raw      |   4 |    38.37 |      37.84 |   23.60 |   54.19 |         15.89 |
| POI generation          | filtered |   4 |    10.39 |      11.51 |    4.43 |   14.11 |          4.22 |
| Import + POI generation | raw      |   4 |   466.65 |     470.31 |  406.75 |  519.24 |         50.49 |
| Import + POI generation | filtered |   4 |    27.01 |      28.59 |   20.41 |   30.45 |          4.69 |

Reductions and speedups use arithmetic means. The percentage is (raw mean minus filtered mean) divided by raw mean. Speedup is raw mean divided by filtered mean.

- osm2pgsql averaged 96.12% less time with the filtered PBF, a 25.77x speedup.
- POI generation averaged 72.92% less time with the filtered PBF, a 3.69x speedup.
- Import + POI generation averaged 94.21% less time with the filtered PBF, a 17.28x speedup.

## Pairwise POI verification

| Round | Matching IDs | Raw only | Filtered only | Name | Classification | Tags | Marker | Source geometry |
| ----: | -----------: | -------: | ------------: | ---: | -------------: | ---: | -----: | --------------: |
|     1 |      187,787 |        0 |             0 |    0 |              0 |    0 |      0 |               0 |
|     2 |      187,787 |        0 |             0 |    0 |              0 |    0 |      0 |               0 |
|     3 |      187,787 |        0 |             0 |    0 |              0 |    0 |      0 |               0 |
|     4 |      187,787 |        0 |             0 |    0 |              0 |    0 |      0 |               0 |

## Execution order and variability

| Stage                   | Input    | Mean first (s) | Mean second (s) | Second vs. first | Candidate outlier rounds |
| ----------------------- | -------- | -------------: | --------------: | ---------------: | ------------------------ |
| osm2pgsql               | raw      |         443.30 |          413.28 |           -6.77% | None                     |
| osm2pgsql               | filtered |          17.18 |           16.06 |           -6.50% | 2                        |
| POI generation          | raw      |          38.90 |           37.84 |           -2.72% | None                     |
| POI generation          | filtered |          11.51 |            9.27 |          -19.47% | None                     |
| Import + POI generation | raw      |         482.19 |          451.11 |           -6.44% | None                     |
| Import + POI generation | filtered |          28.69 |           25.33 |          -11.70% | None                     |

The outlier screen uses the inclusive quartiles and 1.5 IQR fences with four observations per dataset. Candidate observations remain in the summaries. Position means use two observations each in a completed series. They can reveal an imbalance, and time trends or other workloads can also explain it.

## Environment and limitations

Docker 29.9.2 allocated 6 CPUs and 7.76 GiB of RAM. PostgreSQL 18.6 (Debian 18.6-1.pgdg13+2) used PostGIS 3.6.4 and osm2pgsql 2.3.1. Host disk free at preflight was 77.52 GiB.

Every import used a new database in the same benchmark PostgreSQL service. OS and Docker filesystem caches were neither reset nor measured directly. Preflight hashing can warm both input files. Other workloads were uncontrolled. The schedule gives each input two first and two second positions but cannot establish a cache effect or isolate a round from earlier work. The stopwatch excludes container startup, database creation, migrations, sizing queries, and POI equivalence checks. The results apply to this host, snapshot, and software configuration.

Container preflight verified /opt/rq2-osm2pgsql/bin/osm2pgsql before the compatibility import.
Executable SHA-256 is 3b189ba70943be7f5fad08363ff6ef2aaab5316acaa011c71046ca58514feabd. The existing Flex Lua and POI pipeline passed a PostgreSQL/PostGIS fixture with a node, a polygon way, and a multipolygon relation.

The historical 1.8.0 series used the unpinned Debian APT binary. Its measurements are preserved separately. The two series also differ in host power conditions and importer dependencies, so their timing difference cannot be attributed solely to the osm2pgsql version.

The benchmark held a Windows system and display idle-sleep prevention request during every measured stage.

The [Windows System log collection](environment-events.json) recorded zero sleep or Modern Standby transitions in the benchmark interval.

The runner resumed after measurement-file errors. Before each resume it reverified the binary, images, database settings, and input hashes. The measurement JSON records the failures and resume timestamps.

- Round 2 raw created a database before a log-path error prevented recording the duration. That database was preserved. The measured retry used a fresh database. The extra attempt may have warmed host and database caches.

## Recommendation

Proceed to the spatial SQL and HTTP benchmark phase with the verified POI cohorts. Use the observed range when reporting this host's import performance.
Add repetitions across independent sessions if the study needs a precise speedup estimate, a cold-cache comparison, or an execution-order comparison.
