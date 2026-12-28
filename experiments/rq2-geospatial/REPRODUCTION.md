# Reproduction and cache checks

Run from `experiments/rq2-geospatial` with Python 3.11+.
No command here runs the import benchmark or applies migrations.

## Offline table

```powershell
python -B -m rq2.reproduce_import_table results/repetitions/20261130092345/measurements.json
python -B -m unittest discover -s tests
```

No database or Docker dependency. Each run creates a fresh
`results/reproduced-import/<id>/` with report.md, summary.json and table.tex.
Include the entire table with `\input{path/to/table.tex}` (label
`tab:rq2-import-results`). No extra LaTeX packages are needed.
The reader rejects missing, extra, repeated, incomplete or mixed-version rounds.
Only the eight recorded observations enter the summary. The unmeasured RAW
attempt in round 2 has no elapsed time. The retry remains the measured row.
The prior Osmium pass is separate. See f6c473b,
`scripts/repetitions/{repeat_imports,summarize_imports}.py`, for the original
timer boundaries and quartiles. The combined duration sums osm2pgsql and the POI
builder, excluding setup, filtering, migrations and validation.

## Database-dependent POI check

When the dedicated RQ2 service is already running with the archived round 1
databases, use:

```powershell
python -B -m rq2 validate pois
```

If that service is stopped, prefer the private preflight below. Do not start it
during a physical copy. The standalone validation requires the existing Compose
service and dblink support. It runs `sql/compare.sql` inside BEGIN/ROLLBACK,
including conditional dblink extension creation, with no persistent DDL.
The command saves a fresh `results/runs/<id>/validation.json`. Require 187787
matched (type, id) pairs, no unmatched records, identical names, ordered categories,
primary category, subcategory, JSONB tags and byte-equal EWKB for both geometries.
Both invalid counters must be zero. They test the joined POI set for missing,
null or empty source geometries and markers. They do not reject unrelated null
geometries in the source table. The private preflight also records both table
counts independently. It runs the same check in the disposable copy.

## Cache feasibility and execution

Requires Docker Desktop, the local historical PostGIS image by ID, and an
offline, cleanly shut down `colmaps-rq2-osm231_rq2_postgres` volume.
Allow 20 GiB free in Docker and on the host. A physical copy can be I/O intensive.
Check free space on the Docker virtual disk's host drive as well.
No database ports, local psycopg, SQL runner, APIs or frontend are needed.

```powershell
docker ps -a --filter volume=colmaps-rq2-osm231_rq2_postgres
python -B -m rq2.cache
python -B -m rq2.cache --measure
```

The first Python command is optional preflight only. The second repeats the
preflight before measuring Bogotá and Leticia. To deliberately extend a future
run to the five windows use `python -B -m rq2.cache --measure --all-regions`.
Do not run multiple copies concurrently. If a service is active, stop here.
Arrange an approved maintenance window with its owner, check for other clients,
and have the owner gracefully shut down just the dedicated RQ2 database before
copying. Keep it offline until completion and have the owner restore its prior
state. No command here stops that service. Do not use volume removal, system-wide
cache eviction, WSL shutdown or Docker Desktop restart.

The helper mounts the source read-only, checks pg_controldata before and after
copying, and operates only on a separate anonymous volume in a network-disabled
container. No existing server is restarted. The copy uses a UNIX socket and
the original data files and statistics. A new observer database on the copy
contains pg_buffercache. The helper checks both database names, PostgreSQL and
PostGIS versions, counts, validity and exact index definitions against the
archived catalogs. It rejects a changed index set, including migration 003.
If rejected, provide a separately restored historical cluster through a dedicated
Docker environment. Do not drop indexes or change the current databases.

Each private PostgreSQL process is started after the previous private process
has exited. Before any workload, the observer checks database OID and relation
file numbers for both tables, their indexes, TOAST heaps and TOAST indexes.
Catalog pages and other relations are outside this test. A unique postmaster
start timestamp and zero target pages are required. A failed check stops the
series. No engine or OS cache eviction functions are invoked.

* Buffer-cold means the first target query in a new private process, five
  separate processes per database, region and workload. These are separate
  buffer initializations on one host, not independent hardware replications.
* Repeat-warm means five identical instrumented executions followed by 30
  measurements in the same private process. A positive target page count is
  required after warming. The five warm-ups and the measured batch use separate
  psql sessions. This removes session-local plan reuse across the boundary.
  No full-residency guarantee is possible for large sequential scans.
* Six passes per case rotate the warm block among cold blocks. RAW/FILTERED
  order alternates. Case order follows the archived SQL metadata. Input
  identities and bbox parameters are frozen there and cross-checked against
  windows.json. Use the provided instrumented execution times, not shell timing.
* The host, Docker Desktop/WSL2, Linux page cache and device caches are
  uncontrolled. Copying and preflight can warm them. Shared reads only count
  blocks loaded into PostgreSQL shared buffers. They do not establish physical
  disk misses. The contrast also includes other backend startup effects.

Each invocation creates `results/cache/<id>/`. Inspect metadata.json first.
Only status complete supports a measured comparison. A verified run is
preflight only. A failed run records the cause and leaves prior blocks intact.
Block JSON stores each server timestamp, iteration, configuration, full
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) and root totals. Planning is separate.
Metadata links the block number to its observed reset, warm-ups and page counts.
Failures invalidate the whole affected batch. Unattempted blocks are separate.
Summary JSON contains per-group statistics, flags and median differences.
Report Markdown and table.tex use milliseconds. Table output requires completion.
Outlier fences use inclusive quartiles and 1.5 IQR, retaining every observation.
Do not pool these observations with the original SQL benchmark.
