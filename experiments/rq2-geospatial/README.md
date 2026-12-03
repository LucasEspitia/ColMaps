# RQ2 geospatial

Compare RAW and FILTERED imports, spatial SQL, and the existing ColMaps API.
Run commands from this directory with Python 3.11+ and Docker Compose.

```powershell
docker compose up -d --wait db
python -m rq2 validate pois
python -m rq2 run sql --smoke

docker compose build api-raw
docker compose up -d --no-build api-raw api-filtered
python -m rq2 run http --smoke
docker compose stop api-raw api-filtered
```

PostGIS reuses the verified experimental volume. Both APIs use the same image
and are bound to localhost on ports 3101 and 3102. Production runs separately.

## Measuring

- `python -m rq2 run sql --repetitions 30` uses the PostgreSQL execution time
  and buffers. Run `python -m rq2 run http --repetitions 30` with both APIs
  running to measure end-to-end latency, bytes, and response equivalence.
- `python -m rq2 run import --repetitions 1` filters once and imports each
  variant into a fresh database. Use `--repetitions 4` for the balanced series
  with a previously filtered PBF. Use `--preparation runs/<id>` to select an
  explicit preparation. Reused PBFs and mapping rules are checked by hash.
  Rebuild the pinned importer with `docker compose build importer` when needed.
- SQL and HTTP share [windows.json](windows.json), five warm-up pairs by
  default, and an alternating RAW/FILTERED order. The viewport uses the
  existing 200-result limit. The uncapped count and POI detail join are
  separate workloads. Tests use normal system caches; run modes sequentially.
- [config/experiment.json](config/experiment.json) selects the archived
  verified pair. To change the pair, update the database names in the two
  Compose API services as well. Import runs create new pairs without changing
  the SQL/HTTP selection.

## Results

New runs write a manifest, samples, statistics, and applicable plans,
validations and logs to `results/runs/<UTC-id>/`. The manifest records
failures and the Git state. A failed import keeps its databases and recorded
output. A fresh run uses a new ID.

Earlier results stay at their original paths and are never rewritten by the
CLI. See the [osm2pgsql 1.8.0 single run](results/single/20261130063333/report.md),
[2.3.1 repeated imports](results/repetitions/20261130092345/report.md), and
[SQL/HTTP comparison](results/query/report.md).

`rq2/` contains the shared runner, Docker and database helpers, statistics,
and three workload modules. Run `python -m unittest discover -s tests` for
offline checks. The optional `rq2/record_windows_events.ps1` accepts a run
manifest with `-Measurements` and records Windows sleep events.
