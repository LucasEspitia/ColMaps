# RQ2 repeated imports

Four paired rounds with osm2pgsql 2.3.1. Times in seconds. SD is the sample standard deviation. Flags identify rounds. Inclusive quartiles, flags outside [Q1 - 1.5 IQR, Q3 + 1.5 IQR] for n >= 4. All flagged observations are retained.

|Stage|Input|n|Mean|Median|SD|IQR|Min|Max|Flags|
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
|osm2pgsql|RAW|4|428.286|433.584|36.242|39.094|380.927|465.049|--|
|osm2pgsql|FILTERED|4|16.618|16.197|0.994|0.615|15.978|18.099|2|
|POI build|RAW|4|38.366|37.837|15.889|25.662|23.603|54.189|--|
|POI build|FILTERED|4|10.389|11.509|4.215|3.683|4.427|14.110|--|
|Import + POIs|RAW|4|466.652|470.309|50.485|65.868|406.754|519.238|--|
|Import + POIs|FILTERED|4|27.007|28.586|4.689|5.008|20.406|30.450|--|

osm2pgsql mean reduction 96.12%.
POI build mean reduction 72.92%.
Import + POIs mean reduction 94.21%.
Osmium filtering took 49.76 s once, outside these totals. The single import with osm2pgsql 1.8.0 is excluded.
