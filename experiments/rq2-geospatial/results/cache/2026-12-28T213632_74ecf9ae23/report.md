# RQ2 shared-buffer sensitivity

Status complete. Successful 280, failed 0, unattempted 0. A failed block invalidates its scheduled samples.

Buffer-cold requires a new isolated PostgreSQL process and zero observed target heap, TOAST and index pages before execution. Repeat-warm follows five executions and a positive target page count. Pages can still be evicted during sequential scans. OS, WSL2 and storage caches were uncontrolled. Shared reads do not prove physical I/O.

Instrumented EXPLAIN execution times in ms exclude planning and client time. Warm observations share a process per case. Differences are descriptive. Inclusive quartiles, flags outside [Q1 - 1.5 IQR, Q3 + 1.5 IQR] for n >= 4. All flagged observations are retained.

|Region|Query|Dataset|Condition|n|Mean|Median|SD|IQR|Flagged iterations|
|---|---|---|---|---:|---:|---:|---:|---:|---|
|Bogota|Detail|FILTERED|cold|5|60.466|55.128|11.491|12.989|[]|
|Bogota|Detail|FILTERED|warm|30|51.049|49.459|7.224|10.791|[]|
|Bogota|Detail|RAW|cold|5|500.666|393.922|270.270|76.729|[5]|
|Bogota|Detail|RAW|warm|30|400.930|401.758|95.489|121.096|[8]|
|Bogota|Viewport|FILTERED|cold|5|63.681|35.898|63.594|2.263|[1]|
|Bogota|Viewport|FILTERED|warm|30|20.096|19.670|1.277|0.943|[1, 4, 28]|
|Bogota|Viewport|RAW|cold|5|52.182|35.787|34.947|6.154|[1]|
|Bogota|Viewport|RAW|warm|30|20.258|20.217|0.708|0.792|[1]|
|Leticia|Detail|FILTERED|cold|5|72.706|72.846|11.218|7.700|[1]|
|Leticia|Detail|FILTERED|warm|30|40.750|39.073|4.570|4.136|[1, 2, 7, 19]|
|Leticia|Detail|RAW|cold|5|473.876|475.247|34.825|28.771|[]|
|Leticia|Detail|RAW|warm|30|476.604|430.336|120.996|75.899|[25, 26, 27, 28]|
|Leticia|Viewport|FILTERED|cold|5|3.784|2.381|3.258|0.405|[1]|
|Leticia|Viewport|FILTERED|warm|30|0.946|0.903|0.099|0.123|[2]|
|Leticia|Viewport|RAW|cold|5|3.491|2.254|2.760|0.320|[1]|
|Leticia|Viewport|RAW|warm|30|0.939|0.910|0.099|0.067|[1, 6, 8, 11]|

## Cold minus warm median (ms)

- bogota detail_join filtered +5.669
- bogota detail_join raw -7.836
- bogota viewport_200 filtered +16.228
- bogota viewport_200 raw +15.570
- leticia detail_join filtered +33.773
- leticia detail_join raw +44.911
- leticia viewport_200 filtered +1.477
- leticia viewport_200 raw +1.344
