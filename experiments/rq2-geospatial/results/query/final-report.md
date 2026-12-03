# RQ2 final SQL and HTTP benchmark audit

PostgreSQL 18.6 and PostGIS 3.6.4 hosted the verified RAW and FILTERED databases imported with osm2pgsql 2.3.1. They contained 5,812,685 and 209,195 OSM features, respectively, and 187,787 equivalent POIs each.

[Final tables](final-tables.md) | [Consolidated JSON](final-summary.json) | [Region bounds](../../windows.json)

- Baseline SQL: [CSV](sql/20261202033556/samples.csv), [statistics](sql/20261202033556/summary.json), [plans](sql/20261202033556/plans.json), [metadata and exact SQL](sql/20261202033556/metadata.json).
- Baseline HTTP: [CSV](http/20261202033748/samples.csv), [statistics](http/20261202033748/summary.json), [metadata and identities](http/20261202033748/metadata.json).
- December 3 follow-ups: [SQL samples, plans and catalogs](audit/sql-2026-12-03T044155.696_0000.json), [HTTP header probes](audit/headers-2026-12-03T044326.976_0000.json).

The audit matched all 900 original SQL samples to their EXPLAIN execution times and recomputed the statistics from both original CSVs. Every configuration had 30 measured pairs after five warm-up pairs, with each dataset running first 15 times.

## A. Spatial query latency

| Operation | RAW median range (ms) | FILTERED median range (ms) |
|---|---:|---:|
| Viewport, capped | 0.932–20.594 | 0.883–19.877 |
| Viewport count | 0.292–11.372 | 0.287–11.468 |
| Detail with tag join | 341.832–541.080 | 33.390–53.169 |

Viewport retrieval projects POI attributes and marker GeoJSON with `ST_AsGeoJSON(marker_geom, 6)`. It applies `&&` and `ST_Intersects` against a 4326 envelope, orders by `(osm_type, osm_id)`, and uses `LIMIT 200`. Its median latency was close for both datasets in every window. The count uses the same spatial predicates and returns one aggregate. The direction of its timing difference varied.

Detail looks up one POI by `(osm_type, osm_id)`, returns attributes and marker coordinates, and left joins `osm_features` by the same identity to fetch `tags` before applying `LIMIT 1`. The original SQL median speedup from filtering was **9.95–10.96×** across the five windows.

## B. Viewport versus global retrieval

The original SQL measured capped viewport retrieval and a bounded count. The follow-up added global retrieval with the same projection, eligible table, default category settings, deterministic ordering, and 200-row limit. It removed the spatial conditions and envelope join. It also measured global and bounded counts separately. Each follow-up used one warm-up and five measured pairs, alternating which dataset ran first.

| Window | Eligible POIs with bbox | Eligible POIs globally |
|---|---:|---:|
| Bogotá | 19,581 | 187,787 |
| Medellín | 7,242 | 187,787 |
| Cartagena | 3,141 | 187,787 |
| Villa de Leyva | 373 | 187,787 |
| Leticia | 300 | 187,787 |

Both capped queries returned **200 rows**. Global retrieval used `pois_pkey` to read rows in order and stop at the limit, taking **0.331–0.388 ms** across datasets and blocks. Bbox retrieval used the marker GiST index, and the Bogotá plans show a bitmap scan followed by a top-N sort. The bounded query must identify geographically eligible rows before applying the identity limit. The global query is the same workload repeated in each city block, and its 200 rows do not represent the same geographic selection.

Bounded counts took **0.325–11.661 ms** versus **19.032–20.738 ms** globally. The global count used parallel sequential scans and aggregation. The bbox reduced the eligible population and the measured count cost. The globally ordered capped query could stop early and was faster for the tested retrieval. Counts are cardinalities, not measurements of uncapped retrieval or transfer.

## C. HTTP latency, payloads and equivalence

The baseline returns in [the HTTP table](final-tables.md#original-http-benchmark) give median, mean, sample SD, nearest-rank p95, bytes, and record counts for each endpoint, region and dataset.

All **600** responses returned HTTP 200 with **zero recorded HTTP errors**. All **300** RAW/FILTERED pairs had identical body hashes. Every viewport returned 200 records and **44,205–45,190 bytes** depending on the window. Every detail response returned one record and **529–579 bytes**. Paired records and body sizes were equal. The 200 cap hid differences in the eligible populations. Viewport HTTP median differences were small and varied in direction. Filtered detail was **8.23–8.89×** faster by paired window medians.

The baseline CSV did not archive header values. All **20 follow-up requests** with `Accept-Encoding: identity` returned `application/json; charset=utf-8`, omitted `Content-Encoding` and reproduced their archived body hashes. The viewport response body is a GeoJSON `FeatureCollection` carried as JSON. The detail body is a JSON object. Body byte counts exclude HTTP headers. The observed header values come from these separate probes.

## D. Execution plans and indexing

Both catalogs contained `pois_pkey` (unique B-tree on identity), `pois_marker_geom_idx` (GiST on marker geometry), `pois_categories_idx` (GIN on categories), and `osm_features_geom_idx` (GiST on feature geometry). The latter cannot serve the identity equality join. The original plans used `pois_pkey` for the outer POI lookup and a **parallel sequential scan of `osm_features` in all 300 detail plans**. There was no B-tree index on the joined table's identity.

Ranges below are across the five per-window medians of the scan node. Rows examined are estimated as `(Actual Rows + Rows Removed by Filter) × Actual Loops`. The values are approximate because PostgreSQL reports rounded per-loop averages and `LIMIT` may stop an execution early. Shared reads count blocks loaded into PostgreSQL shared buffers and do not establish physical disk I/O.

| Dataset | Approx. rows examined | Rows returned | Shared hits (blocks) | Shared reads (blocks) |
|---|---:|---:|---:|---:|
| RAW | 5,809,717–5,812,684 | 1 | 5,360–9,389 | 192,305–196,298 |
| FILTERED | 208,879–209,194 | 1 | 5,040–6,833 | 3,279–5,075 |

The plan evidence explains the slowdown: RAW examines many more tuples and reads many more shared blocks to return the same detail record. A suitable index is a B-tree on `osm_features (osm_type, osm_id)`.

The separate index test measured the same five identities before and after creating that non-unique index in both databases. Each phase used one warm-up and five measured pairs per identity. The index build and indexed queries ran inside uncommitted transactions, with rollback and an absence check from fresh connections. Every indexed plan used `rq2_audit_identity` to access `osm_features`. Indexed SQL medians were **0.052–0.082 ms RAW** and **0.047–0.115 ms FILTERED**, with no consistent faster dataset across identities. The phases ran in fixed order with normal caches, so the precise speedup is descriptive. The access-path change establishes the join's sensitivity to indexing. HTTP was measured only without the temporary index.

## E. Validity and conclusions

The runs shared a local Docker Desktop PostgreSQL instance and used normal caches with sequential requests. SQL timings include EXPLAIN ANALYZE instrumentation. HTTP includes NestJS execution, serialization and local networking, with the same application image for both original APIs. The measurements do not estimate cold-cache, WAN, concurrent-load, browser-rendering or uncapped HTTP costs.

One identity per window is enough to show the observed join mechanism and its sensitivity to indexing. It is insufficient to estimate a general speedup distribution across POIs. All five viewports hit the cap, so below-cap performance also remains unmeasured. The current evidence supports the scoped thesis comparison. Broader claims would require additional samples.

**Conclusion.** Filtering measurably reduced the cost of the unindexed tag join in this dataset. Viewport queries over the equivalent POI tables showed small cross-dataset differences, and equivalent HTTP bodies had identical sizes. The tested identity index removed the large SQL detail gap. Bbox restrictions reduced eligible cardinality, with different latency effects for counting and capped retrieval. These results are descriptive and provide no evidence of statistical significance.

The targeted tests are reproducible with `python -m rq2.audit sql` in the Compose SQL runner and `python -m rq2.audit headers` with the experimental APIs running. `python -m rq2.audit_tables <sql-json> <headers-json>` rebuilds the consolidation. The audit preserved the original measurements and production configuration.
