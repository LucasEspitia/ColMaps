# RQ2 · Geospatial Performance of ColMaps

For the offline import table, POI checks and isolated cache sensitivity protocol,
see [Reproduction and cache checks](REPRODUCTION.md). The historical SQL
baseline uses migrations 001 and 002 only. The current general import path
also applies 003 and cannot recreate the unindexed detail baseline as-is.

Run the commands from this folder in PowerShell, using Python 3.11+ and Docker Compose. Spin up PostGIS and verify the experimental dataset before measuring SQL, HTTP, or map performance.

```powershell
docker compose up -d --wait db
python -m rq2 validate pois
```

The verified dataset contains **187,787 equivalent POIs** per database. Each new execution saves its configuration, samples, and report in `results/runs/<UTC ID>/`.

## 1. Single Import

```powershell
docker compose build importer
python -m rq2 run import --repetitions 1
```

The PBF file is filtered once, creating both a RAW database and a FILTERED database. The filtering process is measured separately.

**Historical Result.** Using osm2pgsql 1.8.0, the import and POI generation took **660.11 s (RAW)** and **18.42 s (FILTERED)**. Osmium took an additional **49.76 s**. [Single import report](results/single/20261130063333/report.md)

## 2. Repeated Import

```powershell
python -m rq2 run import --repetitions 4
```

This reuses the most recently available filtered PBF file. To select a different preparation, add the flag `--preparation runs/<ID>`.

**Result.** Using osm2pgsql 2.3.1, the import and POI generation averaged **466.65 s (RAW)** and **27.01 s (FILTERED)**—an improvement of **17.28×**. The POIs were consistent across all four rounds. [Report on the four rounds](results/repetitions/20261130092345/report.md)

## 3. Spatial SQL

```powershell
python -m rq2 run sql --smoke
python -m rq2 run sql --repetitions 30
```

Measures the viewport (with a limit of 200), the POI count, and the detail query (using a join), across the five [geographic windows](windows.json). Captures PostgreSQL execution times and query plans (including buffer usage).

**Results.** Viewport execution times were similar. The detail query—without an identity index—was **9.95–10.96×** faster in the FILTERED setup. With the temporal index, the median execution time for the detail query dropped below **0.12 ms** in both databases. [SQL Results](results/query/final-report.md#a-spatial-query-latency) · [Tables](results/query/final-tables.md)

## 4. HTTP

```powershell
docker compose build api-raw
docker compose up -d --no-build api-raw api-filtered
python -m rq2 run http --smoke
python -m rq2 run http --repetitions 30
```

Both experimental APIs share the same image and listen on `localhost`, ports 3101 and 3102. Following the smoke test, there is a 60-second idle period (with no requests) before measurements are taken.

**Results.** All **300 pairs** returned an HTTP 200 status code, with response bodies that were identical byte-for-byte. The detail query was **8.23–8.89×** faster in the FILTERED setup; median execution times for the viewport were comparable. [HTTP Results](results/query/final-report.md#c-http-latency-payloads-and-equivalence) · [Tables](results/query/final-tables.md#original-http-benchmark)

## 5. Map Rendering

With the experimental APIs enabled, Chrome installed, and the Angular dependencies set up, prepare Playwright from this folder:

```powershell
python -m pip install --target .map-deps -r config/requirements-map.txt
$env:PYTHONPATH = (Resolve-Path .map-deps).Path
$env:NODE_OPTIONS = '--use-system-ca'
```

In a separate terminal, from the `frontend/` directory, start Angular:

```powershell
node node_modules/@angular/cli/bin/ng.js serve --configuration development --host 127.0.0.1 --port 4310 --live-reload=false
```

Back in the RQ2 terminal:

```powershell
python -m rq2 run map --smoke
python -m rq2 run map --repetitions 30
```

**Result.** A total of **750 updates** were verified. From the `setData()` call to the frame containing the expected POIs, the largest median difference between RAW and FILTERED was **0.60 ms**. In the isolated test, increasing the number of POIs from 50 to 200 added **1.40–3.10 ms**, depending on the region. [Rendering report and methodology](results/runs/20261203050815_6aeeeb32/report.md)

## Other useful commands

```powershell
docker compose stop api-raw api-filtered
python -m unittest discover -s tests
```

[config/experiment.json](config/experiment.json) defines the verified pair for SQL, HTTP, and rendering. New imports create their own pair while preserving the history.
