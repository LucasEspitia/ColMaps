# RQ2 final tables

Times are milliseconds. SD is sample standard deviation. p95 uses nearest rank.

## Original SQL benchmark

| Region | Workload | Dataset | n | Rows or count | Median | Mean | SD | p95 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Bogotá | viewport_200 | RAW | 30 | 200 | 20.594 | 20.530 | 0.899 | 21.975 |
| Bogotá | viewport_200 | FILTERED | 30 | 200 | 19.877 | 20.018 | 0.787 | 21.389 |
| Bogotá | viewport_count | RAW | 30 | 19,581 | 11.372 | 11.509 | 0.734 | 12.130 |
| Bogotá | viewport_count | FILTERED | 30 | 19,581 | 11.468 | 11.590 | 0.484 | 12.631 |
| Bogotá | detail_join | RAW | 30 | 1 | 454.353 | 431.755 | 105.590 | 579.443 |
| Bogotá | detail_join | FILTERED | 30 | 1 | 41.454 | 43.368 | 6.947 | 64.444 |
| Medellín | viewport_200 | RAW | 30 | 200 | 8.351 | 8.419 | 0.354 | 9.188 |
| Medellín | viewport_200 | FILTERED | 30 | 200 | 8.261 | 8.320 | 0.489 | 8.693 |
| Medellín | viewport_count | RAW | 30 | 7,242 | 4.986 | 5.425 | 0.943 | 7.697 |
| Medellín | viewport_count | FILTERED | 30 | 7,242 | 5.212 | 5.396 | 0.846 | 7.151 |
| Medellín | detail_join | RAW | 30 | 1 | 341.832 | 344.342 | 36.484 | 418.154 |
| Medellín | detail_join | FILTERED | 30 | 1 | 33.390 | 33.573 | 2.796 | 37.031 |
| Cartagena | viewport_200 | RAW | 30 | 200 | 4.533 | 4.558 | 0.195 | 4.959 |
| Cartagena | viewport_200 | FILTERED | 30 | 200 | 4.075 | 4.095 | 0.177 | 4.496 |
| Cartagena | viewport_count | RAW | 30 | 3,141 | 2.443 | 2.431 | 0.189 | 2.723 |
| Cartagena | viewport_count | FILTERED | 30 | 3,141 | 2.298 | 2.348 | 0.235 | 2.882 |
| Cartagena | detail_join | RAW | 30 | 1 | 370.924 | 391.505 | 98.826 | 521.460 |
| Cartagena | detail_join | FILTERED | 30 | 1 | 34.712 | 36.345 | 5.310 | 46.872 |
| Villa de Leyva | viewport_200 | RAW | 30 | 200 | 1.103 | 1.183 | 0.230 | 1.790 |
| Villa de Leyva | viewport_200 | FILTERED | 30 | 200 | 1.086 | 1.175 | 0.195 | 1.544 |
| Villa de Leyva | viewport_count | RAW | 30 | 373 | 0.407 | 0.434 | 0.075 | 0.599 |
| Villa de Leyva | viewport_count | FILTERED | 30 | 373 | 0.378 | 0.391 | 0.043 | 0.489 |
| Villa de Leyva | detail_join | RAW | 30 | 1 | 441.919 | 453.191 | 100.660 | 650.821 |
| Villa de Leyva | detail_join | FILTERED | 30 | 1 | 44.409 | 47.975 | 9.269 | 63.818 |
| Leticia | viewport_200 | RAW | 30 | 200 | 0.932 | 0.970 | 0.131 | 1.256 |
| Leticia | viewport_200 | FILTERED | 30 | 200 | 0.883 | 0.947 | 0.138 | 1.240 |
| Leticia | viewport_count | RAW | 30 | 300 | 0.292 | 0.300 | 0.037 | 0.405 |
| Leticia | viewport_count | FILTERED | 30 | 300 | 0.287 | 0.309 | 0.050 | 0.449 |
| Leticia | detail_join | RAW | 30 | 1 | 541.080 | 540.792 | 66.852 | 655.189 |
| Leticia | detail_join | FILTERED | 30 | 1 | 53.169 | 53.240 | 7.068 | 65.485 |

## Original HTTP benchmark

All 300 pairs matched byte for byte. In the separate header probes, both endpoints returned application/json; charset=utf-8 and omitted Content-Encoding.

| Region | Endpoint | Dataset | n | Records | Body (bytes) | HTTP 200 | Median | Mean | SD | p95 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bogotá | viewport_200 | RAW | 30 | 200 | 44,205 | 30 | 27.660 | 28.975 | 3.607 | 37.576 |
| Bogotá | viewport_200 | FILTERED | 30 | 200 | 44,205 | 30 | 28.227 | 29.142 | 3.750 | 36.215 |
| Bogotá | detail_join | RAW | 30 | 1 | 529 | 30 | 479.131 | 489.969 | 103.158 | 665.697 |
| Bogotá | detail_join | FILTERED | 30 | 1 | 529 | 30 | 57.005 | 60.045 | 10.062 | 83.810 |
| Medellín | viewport_200 | RAW | 30 | 200 | 44,892 | 30 | 15.333 | 16.177 | 2.135 | 19.870 |
| Medellín | viewport_200 | FILTERED | 30 | 200 | 44,892 | 30 | 15.795 | 16.129 | 1.941 | 19.095 |
| Medellín | detail_join | RAW | 30 | 1 | 579 | 30 | 356.792 | 358.552 | 49.455 | 462.273 |
| Medellín | detail_join | FILTERED | 30 | 1 | 579 | 30 | 40.120 | 42.312 | 9.566 | 51.411 |
| Cartagena | viewport_200 | RAW | 30 | 200 | 45,190 | 30 | 11.150 | 11.476 | 1.447 | 13.650 |
| Cartagena | viewport_200 | FILTERED | 30 | 200 | 45,190 | 30 | 10.748 | 11.021 | 1.289 | 14.660 |
| Cartagena | detail_join | RAW | 30 | 1 | 544 | 30 | 346.577 | 391.887 | 180.534 | 683.221 |
| Cartagena | detail_join | FILTERED | 30 | 1 | 544 | 30 | 42.105 | 58.143 | 45.645 | 176.586 |
| Villa de Leyva | viewport_200 | RAW | 30 | 200 | 44,703 | 30 | 7.616 | 10.255 | 11.922 | 13.856 |
| Villa de Leyva | viewport_200 | FILTERED | 30 | 200 | 44,703 | 30 | 7.498 | 7.753 | 0.910 | 9.403 |
| Villa de Leyva | detail_join | RAW | 30 | 1 | 538 | 30 | 419.150 | 418.602 | 74.343 | 541.695 |
| Villa de Leyva | detail_join | FILTERED | 30 | 1 | 538 | 30 | 48.998 | 51.840 | 6.819 | 63.292 |
| Leticia | viewport_200 | RAW | 30 | 200 | 44,614 | 30 | 7.097 | 7.061 | 0.706 | 8.303 |
| Leticia | viewport_200 | FILTERED | 30 | 200 | 44,614 | 30 | 6.984 | 7.128 | 0.479 | 7.972 |
| Leticia | detail_join | RAW | 30 | 1 | 542 | 30 | 418.714 | 425.886 | 27.087 | 497.437 |
| Leticia | detail_join | FILTERED | 30 | 1 | 542 | 30 | 50.619 | 51.259 | 3.857 | 59.262 |

## Follow-up SQL

Each dataset contributes five samples per cell. Counts are aggregate values for count-only cases.

| Region | Phase | Workload | Rows or count | RAW median | FILTERED median |
|---|---|---|---:|---:|---:|
| Bogotá | viewport | bbox | 200 | 20.580 | 20.411 |
| Bogotá | viewport | global | 200 | 0.379 | 0.335 |
| Bogotá | viewport | bbox_count | 19,581 | 11.465 | 11.661 |
| Bogotá | viewport | global_count | 187,787 | 19.032 | 19.661 |
| Medellín | viewport | bbox | 200 | 8.377 | 8.271 |
| Medellín | viewport | global | 200 | 0.356 | 0.338 |
| Medellín | viewport | bbox_count | 7,242 | 5.027 | 4.977 |
| Medellín | viewport | global_count | 187,787 | 20.095 | 19.205 |
| Cartagena | viewport | bbox | 200 | 5.153 | 4.179 |
| Cartagena | viewport | global | 200 | 0.345 | 0.360 |
| Cartagena | viewport | bbox_count | 3,141 | 2.561 | 2.480 |
| Cartagena | viewport | global_count | 187,787 | 19.414 | 19.365 |
| Villa de Leyva | viewport | bbox | 200 | 1.108 | 1.070 |
| Villa de Leyva | viewport | global | 200 | 0.331 | 0.348 |
| Villa de Leyva | viewport | bbox_count | 373 | 0.379 | 0.401 |
| Villa de Leyva | viewport | global_count | 187,787 | 20.145 | 19.884 |
| Leticia | viewport | bbox | 200 | 0.908 | 0.884 |
| Leticia | viewport | global | 200 | 0.352 | 0.388 |
| Leticia | viewport | bbox_count | 300 | 0.349 | 0.325 |
| Leticia | viewport | global_count | 187,787 | 20.738 | 19.718 |
| Bogotá | unindexed | detail | 1 | 564.112 | 97.454 |
| Medellín | unindexed | detail | 1 | 364.952 | 70.135 |
| Cartagena | unindexed | detail | 1 | 361.016 | 55.812 |
| Villa de Leyva | unindexed | detail | 1 | 388.792 | 42.742 |
| Leticia | unindexed | detail | 1 | 457.460 | 54.821 |
| Bogotá | indexed | detail | 1 | 0.082 | 0.115 |
| Medellín | indexed | detail | 1 | 0.052 | 0.047 |
| Cartagena | indexed | detail | 1 | 0.065 | 0.090 |
| Villa de Leyva | indexed | detail | 1 | 0.062 | 0.063 |
| Leticia | indexed | detail | 1 | 0.068 | 0.072 |
