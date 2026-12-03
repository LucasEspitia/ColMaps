# ColMaps RQ2 map rendering

Full run on December 3, 2026. Five regions, five warm-up iterations and 30 measured iterations per configuration. There are 300 live-API updates and 450 isolated count updates.

[Manifest](manifest.json) | [Full samples](render-samples.json) | [CSV](samples.csv) | [Statistics](summary.json) | [Cartographic asset fingerprints](cartography.json) | [Windows power events](environment-events.json)

## Primary result

Medians in milliseconds from calling MapLibre GeoJSONSource.setData to a corresponding render event after worker acknowledgement, source readiness and verification of the complete visible identity set.

| Region | Fixed zoom | API RAW | API FILTERED | Fixture 50 | Fixture 100 | Fixture 200 |
|---|---:|---:|---:|---:|---:|---:|
| Bogotá | 11.538 | 12.25 | 12.15 | 10.40 | 11.60 | 11.80 |
| Medellín | 11.897 | 11.50 | 11.20 | 8.70 | 9.15 | 11.40 |
| Cartagena | 12.367 | 10.80 | 11.00 | 9.20 | 11.55 | 11.75 |
| Villa de Leyva | 13.706 | 11.50 | 12.10 | 8.80 | 7.85 | 11.75 |
| Leticia | 12.902 | 12.25 | 12.30 | 8.75 | 11.75 | 11.85 |

Live-API rendering medians ranged from 10.80 to 12.30 ms, with a largest RAW/FILTERED median difference of 0.60 ms within a city. The 200-POI fixture had a higher median than the 50-POI fixture in each city, with differences of 1.40 to 3.10 ms. Intermediate counts were not uniformly monotonic. These results describe the tested workloads and do not establish a rendering bottleneck or statistical significance.

### Live API timing breakdown

Ranges across city medians, in milliseconds.

| Boundary | RAW | FILTERED |
|---|---:|---:|
| Real API acquisition | 13.66 to 36.49 | 13.80 to 36.96 |
| Browser request to response | 16.50 to 40.55 | 16.75 to 40.45 |
| Response to source submission | 1.90 to 2.50 | 1.80 to 2.70 |
| Source acknowledgement | 2.85 to 4.30 | 2.75 to 4.55 |
| Camera jump to verified frame | 32.75 to 57.55 | 32.90 to 56.65 |

## Measurement boundaries and controls

- The actual Angular development route and MapLibre circle layer ran in headed Chrome 157.0.8103.79 on the recorded AMD renderer. One browser page was reused. The viewport was 1440 by 900 CSS pixels at scale factor 1, with a 1440 by 828 map canvas. No category filter or clustering was applied.
- A real camera jump triggered the existing moveend and Angular request. Experimental transport pinned the request to the exact canonical bbox because fitting it to a fixed canvas leaves margins. Each measurement started with an independently verified empty POI frame. The clearing step and startup were excluded.
- API time is the intercepted real API acquisition time. Browser request time additionally includes forwarding. The browser response-to-source gap includes parsing, scheduling and Angular preparation; it does not isolate those parts. The full API end-to-end interval begins before the camera jump and ends at the verified frame.
- For the count workload, the interceptor supplied deterministic prefixes of the verified 200-POI response to the same Angular request path. No live API latency is attributed to these fixture samples. Submitted properties and geometries were checked against the expected features, and all submitted identities were verified in the rendered layer. The frame check does not establish the physical display scan-out time.
- The OpenFreeMap Liberty style and its required resources were prefetched per region and replayed in memory during measurement. All 64 recorded external responses were 200. The 23 MB local OSM boundary and mask remained enabled. Browser request interception disables its normal HTTP cache; MapLibre and OS caches were not cleared. Resource hashes document this run; upstream cartography can change.
- Windows idle-sleep prevention was active. The event log contained no matching sleep or Modern Standby transitions. Browser memory was not measured because no comparable total of renderer, workers and GPU allocations was captured.

## Full statistics

| Window | Workload | Dataset | Unit | n | Median | Mean | SD | p95 |
|---|---|---|---|---:|---:|---:|---:|---:|
| bogota | api_200/api_ms | filtered | ms | 30 | 36.965 | 37.712 | 3.855 | 45.027 |
| bogota | api_200/api_ms | raw | ms | 30 | 36.487 | 38.130 | 5.829 | 47.580 |
| bogota | api_200/browser_http_ms | filtered | ms | 30 | 40.450 | 41.373 | 4.305 | 49.800 |
| bogota | api_200/browser_http_ms | raw | ms | 30 | 40.550 | 42.123 | 6.684 | 53.700 |
| bogota | api_200/end_to_end_ms | filtered | ms | 30 | 56.650 | 58.133 | 6.319 | 73.600 |
| bogota | api_200/end_to_end_ms | raw | ms | 30 | 57.550 | 59.437 | 9.396 | 77.300 |
| bogota | api_200/post_response_to_source_ms | filtered | ms | 30 | 2.350 | 2.880 | 1.151 | 5.100 |
| bogota | api_200/post_response_to_source_ms | raw | ms | 30 | 2.500 | 2.780 | 0.944 | 4.900 |
| bogota | api_200/render_ms | filtered | ms | 30 | 12.150 | 12.983 | 2.646 | 17.900 |
| bogota | api_200/render_ms | raw | ms | 30 | 12.250 | 13.643 | 3.849 | 20.500 |
| bogota | api_200/source_ack_ms | filtered | ms | 30 | 4.550 | 4.267 | 1.215 | 6.200 |
| bogota | api_200/source_ack_ms | raw | ms | 30 | 4.300 | 4.217 | 1.355 | 6.800 |
| bogota | count_100/post_response_to_source_ms | fixture | ms | 30 | 2.700 | 2.897 | 1.122 | 4.700 |
| bogota | count_100/render_ms | fixture | ms | 30 | 11.600 | 10.930 | 2.125 | 12.400 |
| bogota | count_100/source_ack_ms | fixture | ms | 30 | 2.000 | 2.247 | 0.879 | 4.600 |
| bogota | count_200/post_response_to_source_ms | fixture | ms | 30 | 2.400 | 2.710 | 1.142 | 5.900 |
| bogota | count_200/render_ms | fixture | ms | 30 | 11.800 | 13.410 | 3.378 | 17.900 |
| bogota | count_200/source_ack_ms | fixture | ms | 30 | 4.800 | 4.687 | 1.143 | 6.500 |
| bogota | count_50/post_response_to_source_ms | fixture | ms | 30 | 2.950 | 2.870 | 1.211 | 4.400 |
| bogota | count_50/render_ms | fixture | ms | 30 | 10.400 | 8.897 | 2.950 | 11.900 |
| bogota | count_50/source_ack_ms | fixture | ms | 30 | 1.550 | 1.943 | 1.165 | 4.900 |
| cartagena | api_200/api_ms | filtered | ms | 30 | 17.111 | 17.639 | 1.845 | 22.097 |
| cartagena | api_200/api_ms | raw | ms | 30 | 17.545 | 17.707 | 1.518 | 21.047 |
| cartagena | api_200/browser_http_ms | filtered | ms | 30 | 20.500 | 21.143 | 2.196 | 27.600 |
| cartagena | api_200/browser_http_ms | raw | ms | 30 | 21.050 | 21.267 | 1.638 | 24.900 |
| cartagena | api_200/end_to_end_ms | filtered | ms | 30 | 33.700 | 36.107 | 4.559 | 45.900 |
| cartagena | api_200/end_to_end_ms | raw | ms | 30 | 34.050 | 36.250 | 3.840 | 40.900 |
| cartagena | api_200/post_response_to_source_ms | filtered | ms | 30 | 1.800 | 2.090 | 0.846 | 4.700 |
| cartagena | api_200/post_response_to_source_ms | raw | ms | 30 | 1.900 | 2.093 | 0.712 | 4.100 |
| cartagena | api_200/render_ms | filtered | ms | 30 | 11.000 | 12.107 | 3.197 | 18.800 |
| cartagena | api_200/render_ms | raw | ms | 30 | 10.800 | 12.127 | 3.098 | 17.600 |
| cartagena | api_200/source_ack_ms | filtered | ms | 30 | 4.250 | 4.150 | 1.098 | 6.200 |
| cartagena | api_200/source_ack_ms | raw | ms | 30 | 4.000 | 3.807 | 0.790 | 5.000 |
| cartagena | count_100/post_response_to_source_ms | fixture | ms | 30 | 3.400 | 3.003 | 1.202 | 4.900 |
| cartagena | count_100/render_ms | fixture | ms | 30 | 11.550 | 10.480 | 3.510 | 15.700 |
| cartagena | count_100/source_ack_ms | fixture | ms | 30 | 1.900 | 2.457 | 1.076 | 4.400 |
| cartagena | count_200/post_response_to_source_ms | fixture | ms | 30 | 2.350 | 2.460 | 0.546 | 3.300 |
| cartagena | count_200/render_ms | fixture | ms | 30 | 11.750 | 12.607 | 2.671 | 18.200 |
| cartagena | count_200/source_ack_ms | fixture | ms | 30 | 2.750 | 3.410 | 1.340 | 5.300 |
| cartagena | count_50/post_response_to_source_ms | fixture | ms | 30 | 1.300 | 2.207 | 2.006 | 4.500 |
| cartagena | count_50/render_ms | fixture | ms | 30 | 9.200 | 9.453 | 2.532 | 15.800 |
| cartagena | count_50/source_ack_ms | fixture | ms | 30 | 3.600 | 3.057 | 1.144 | 4.300 |
| leticia | api_200/api_ms | filtered | ms | 30 | 13.902 | 16.667 | 11.994 | 23.227 |
| leticia | api_200/api_ms | raw | ms | 30 | 13.664 | 15.484 | 7.536 | 20.375 |
| leticia | api_200/browser_http_ms | filtered | ms | 30 | 17.150 | 20.140 | 12.140 | 27.500 |
| leticia | api_200/browser_http_ms | raw | ms | 30 | 16.500 | 18.693 | 7.626 | 25.300 |
| leticia | api_200/end_to_end_ms | filtered | ms | 30 | 33.100 | 36.550 | 13.174 | 52.000 |
| leticia | api_200/end_to_end_ms | raw | ms | 30 | 33.150 | 34.817 | 8.136 | 47.500 |
| leticia | api_200/post_response_to_source_ms | filtered | ms | 30 | 2.700 | 2.837 | 1.090 | 4.600 |
| leticia | api_200/post_response_to_source_ms | raw | ms | 30 | 2.350 | 2.633 | 0.912 | 4.400 |
| leticia | api_200/render_ms | filtered | ms | 30 | 12.300 | 12.800 | 2.197 | 17.500 |
| leticia | api_200/render_ms | raw | ms | 30 | 12.250 | 12.687 | 1.984 | 15.100 |
| leticia | api_200/source_ack_ms | filtered | ms | 30 | 3.150 | 3.380 | 1.045 | 5.700 |
| leticia | api_200/source_ack_ms | raw | ms | 30 | 2.950 | 3.263 | 0.854 | 4.900 |
| leticia | count_100/post_response_to_source_ms | fixture | ms | 30 | 1.500 | 2.397 | 1.266 | 4.400 |
| leticia | count_100/render_ms | fixture | ms | 30 | 11.750 | 11.230 | 2.906 | 15.900 |
| leticia | count_100/source_ack_ms | fixture | ms | 30 | 3.000 | 2.847 | 1.000 | 4.100 |
| leticia | count_200/post_response_to_source_ms | fixture | ms | 30 | 2.600 | 2.800 | 0.809 | 4.400 |
| leticia | count_200/render_ms | fixture | ms | 30 | 11.850 | 12.587 | 3.054 | 18.900 |
| leticia | count_200/source_ack_ms | fixture | ms | 30 | 2.500 | 2.957 | 0.821 | 4.700 |
| leticia | count_50/post_response_to_source_ms | fixture | ms | 30 | 1.200 | 1.980 | 2.180 | 5.400 |
| leticia | count_50/render_ms | fixture | ms | 30 | 8.750 | 8.663 | 2.236 | 12.000 |
| leticia | count_50/source_ack_ms | fixture | ms | 30 | 3.450 | 3.203 | 1.206 | 4.400 |
| medellin | api_200/api_ms | filtered | ms | 30 | 22.808 | 23.428 | 3.189 | 29.531 |
| medellin | api_200/api_ms | raw | ms | 30 | 22.472 | 22.762 | 1.986 | 25.941 |
| medellin | api_200/browser_http_ms | filtered | ms | 30 | 26.450 | 26.927 | 3.441 | 34.400 |
| medellin | api_200/browser_http_ms | raw | ms | 30 | 26.100 | 26.417 | 2.213 | 30.600 |
| medellin | api_200/end_to_end_ms | filtered | ms | 30 | 39.900 | 41.810 | 4.367 | 52.100 |
| medellin | api_200/end_to_end_ms | raw | ms | 30 | 40.250 | 42.500 | 4.877 | 53.700 |
| medellin | api_200/post_response_to_source_ms | filtered | ms | 30 | 2.600 | 2.807 | 0.940 | 4.400 |
| medellin | api_200/post_response_to_source_ms | raw | ms | 30 | 2.100 | 2.560 | 0.915 | 4.500 |
| medellin | api_200/render_ms | filtered | ms | 30 | 11.200 | 11.287 | 2.182 | 17.400 |
| medellin | api_200/render_ms | raw | ms | 30 | 11.500 | 12.727 | 3.855 | 18.700 |
| medellin | api_200/source_ack_ms | filtered | ms | 30 | 3.350 | 3.497 | 1.078 | 5.600 |
| medellin | api_200/source_ack_ms | raw | ms | 30 | 3.800 | 3.643 | 0.946 | 5.100 |
| medellin | count_100/post_response_to_source_ms | fixture | ms | 30 | 1.900 | 2.367 | 1.058 | 4.100 |
| medellin | count_100/render_ms | fixture | ms | 30 | 9.150 | 9.750 | 2.691 | 16.100 |
| medellin | count_100/source_ack_ms | fixture | ms | 30 | 2.400 | 2.643 | 0.959 | 4.300 |
| medellin | count_200/post_response_to_source_ms | fixture | ms | 30 | 2.200 | 2.347 | 0.541 | 3.400 |
| medellin | count_200/render_ms | fixture | ms | 30 | 11.400 | 11.763 | 2.802 | 15.100 |
| medellin | count_200/source_ack_ms | fixture | ms | 30 | 2.700 | 3.187 | 0.907 | 5.000 |
| medellin | count_50/post_response_to_source_ms | fixture | ms | 30 | 1.200 | 2.260 | 1.415 | 4.700 |
| medellin | count_50/render_ms | fixture | ms | 30 | 8.700 | 8.217 | 2.055 | 11.400 |
| medellin | count_50/source_ack_ms | fixture | ms | 30 | 3.050 | 2.693 | 1.120 | 4.100 |
| villa_de_leyva | api_200/api_ms | filtered | ms | 30 | 13.796 | 13.911 | 0.913 | 15.272 |
| villa_de_leyva | api_200/api_ms | raw | ms | 30 | 13.959 | 16.530 | 12.359 | 19.804 |
| villa_de_leyva | api_200/browser_http_ms | filtered | ms | 30 | 16.750 | 16.973 | 1.017 | 18.300 |
| villa_de_leyva | api_200/browser_http_ms | raw | ms | 30 | 17.100 | 19.940 | 12.353 | 25.300 |
| villa_de_leyva | api_200/end_to_end_ms | filtered | ms | 30 | 32.900 | 32.230 | 2.098 | 33.900 |
| villa_de_leyva | api_200/end_to_end_ms | raw | ms | 30 | 32.750 | 34.713 | 12.143 | 44.600 |
| villa_de_leyva | api_200/post_response_to_source_ms | filtered | ms | 30 | 2.600 | 2.900 | 0.942 | 4.500 |
| villa_de_leyva | api_200/post_response_to_source_ms | raw | ms | 30 | 2.400 | 2.710 | 1.027 | 4.900 |
| villa_de_leyva | api_200/render_ms | filtered | ms | 30 | 12.100 | 11.550 | 1.825 | 13.000 |
| villa_de_leyva | api_200/render_ms | raw | ms | 30 | 11.500 | 11.213 | 2.271 | 15.600 |
| villa_de_leyva | api_200/source_ack_ms | filtered | ms | 30 | 2.750 | 2.787 | 0.564 | 4.100 |
| villa_de_leyva | api_200/source_ack_ms | raw | ms | 30 | 2.850 | 3.090 | 0.799 | 4.700 |
| villa_de_leyva | count_100/post_response_to_source_ms | fixture | ms | 30 | 1.900 | 2.360 | 1.083 | 4.000 |
| villa_de_leyva | count_100/render_ms | fixture | ms | 30 | 7.850 | 8.517 | 3.053 | 15.200 |
| villa_de_leyva | count_100/source_ack_ms | fixture | ms | 30 | 2.900 | 2.820 | 1.028 | 4.000 |
| villa_de_leyva | count_200/post_response_to_source_ms | fixture | ms | 30 | 2.600 | 2.817 | 0.949 | 4.900 |
| villa_de_leyva | count_200/render_ms | fixture | ms | 30 | 11.750 | 12.160 | 3.874 | 16.100 |
| villa_de_leyva | count_200/source_ack_ms | fixture | ms | 30 | 2.700 | 3.180 | 1.031 | 5.400 |
| villa_de_leyva | count_50/post_response_to_source_ms | fixture | ms | 30 | 1.100 | 1.510 | 0.957 | 4.100 |
| villa_de_leyva | count_50/render_ms | fixture | ms | 30 | 8.800 | 8.563 | 1.385 | 9.900 |
| villa_de_leyva | count_50/source_ack_ms | fixture | ms | 30 | 3.050 | 2.700 | 0.997 | 3.900 |
