# RQ2 geospatial database preparation

The experiment runs in the dedicated Compose project `colmaps-rq2`.
Its PostGIS service uses a dedicated volume and internal network with no
published port. Both databases use the same server, template, PostGIS
extension, import image, Lua file, POI builder, and SQL migrations. The
root Compose project, production volume, and production data are separate.

## Folder layout

- `scripts/` contains the single-run and repeated-run scripts.
- `sql/` contains the storage and POI equivalence queries.
- `results/single/<UTC stamp>/` contains one preparation, including its measurements, logs, and filtered PBF.
- `results/repetitions/` contains each repeated benchmark series and its report.
- `compose.yml` defines the shared experimental Docker services.
- `scripts/single/` contains the preparation and single-run report command.
- `scripts/repetitions/` contains the repeated import, summary, and Windows event commands.
- `Dockerfile.importer` installs the pinned importer. The small synthetic OSM file in `fixtures/` exercises point, polygon, and multipolygon imports before the timed rounds.

## Reproduce

Run from the repository root with Python 3.11 or newer and Docker Desktop
using Linux containers. Place the Colombia snapshot at
`data-pipeline/raw/colombia-260901.osm.pbf`. Use the same snapshot for both
variants. The experiment expects the project images
`colmaps-data-import:latest` and `colmaps-data-pipeline:latest`, plus
`postgis/postgis:18-3.6`. If they are missing, build or fetch them first.

```powershell
docker compose build data-import data-pipeline
docker pull postgis/postgis:18-3.6
docker compose -p colmaps-rq2-osm231 -f experiments/rq2-geospatial/compose.yml build importer
python -u experiments/rq2-geospatial/scripts/single/prepare.py
```

The script checks host disk space, Docker CPUs and memory, and free space in
the experimental volume before any import. The preflight requires two Docker CPUs,
4 GiB of Docker RAM, and 20 GiB free on both the host and the experimental volume.
Every preparation creates two isolated databases named `rq2_prep_<UTC stamp>_raw`
and `rq2_prep_<UTC stamp>_filtered`. They remain available after setup.
Each run directory uses `YYYYMMDDHHMMSS` in UTC.

The timed filter replays the final notebook's Osmium command over the
114 active mappings in the validated CSV. It writes a fresh PBF under
`results/single/<UTC stamp>/` and imports that file. The initial exploratory and candidate
notebooks are outside this timing because the primary pass uses the already
validated rules. Source files and any existing production PBF remain unchanged.
Fingerprints record whether the regenerated PBF matches the existing artifact.

`prepare.py` invokes `osm2pgsql --create -O flex` with the production Lua
configuration for each input. It then applies the production POI migrations
and runs `build_pois.py --direct` with the existing validated CSV and JSON.
The experiment retains and counts null geometries in `osm_features`. The
production POI builder excludes null or empty geometries from `pois`.
The timer runs inside the tools container and excludes Docker startup, input
download, database creation, migrations, validation, and metrics collection.
Filtered total is the sum of Osmium, osm2pgsql, and POI build times. Raw total
is the sum of osm2pgsql and POI build times. These are single sequential
preparation runs, with raw first and no cache reset.

## Preparation results

- `report.md` summarizes the run, including stage timings, storage, and POI equivalence.

- `resources.json` records the resource preflight.
- `configuration.json` records image IDs, versions, and input fingerprints.
- `timings.json` records elapsed seconds by stage.
- `sizes.json` records row counts, table bytes including TOAST,
  aggregate index bytes, individual index bytes, total relation bytes, and
  null-geometry counts.
- `poi-equivalence.json` compares both datasets by OSM type and ID.
  It counts missing IDs and differences in names, category arrays, primary
  categories, subcategories, JSONB tags, marker EWKB, and source geometry EWKB.
  Binary geometry equality includes SRID and vertex ordering.
- `filtered-artifact.json` records the SHA-256 values of the decoded
  OSM object streams for the repository and regenerated filtered artifacts,
  when the repository artifact is available. It excludes PBF header differences.
- Stage logs and the regenerated PBF are local artifacts in the dated preparation directory.

Use the latest completed preparation with the command below. Pass its UTC timestamp after --verify to check a specific preparation.

```powershell
docker compose -p colmaps-rq2 -f experiments/rq2-geospatial/compose.yml ps
python -u experiments/rq2-geospatial/scripts/single/prepare.py --verify
```

This setup collects import and build metrics and checks record equivalence.
Final SQL and API benchmark runs are a separate experiment phase.

To regenerate only the single-run report from saved JSON, run the command
below with the UTC timestamp. Omit the timestamp to use the latest completed
single run.

```powershell
python experiments/rq2-geospatial/scripts/single/prepare.py --report 20261130063333
```

## Repeated import benchmark

Run the four balanced raw/filtered rounds from the repository root. The command
verifies the SHA-256 checksums of both validated PBFs, the two rule files, and the
PostGIS image ID against the preliminary setup. It checks the actual importer executable version, path, and SHA-256 before any import. By default the runner uses the latest completed preparation, under `results/single/`. Pass `--preparation UTC_STAMP`
to select a specific dated preparation. The runner records that selection and
reuses the PBF and Osmium timing from that run.

```powershell
python -u experiments/rq2-geospatial/scripts/repetitions/repeat_imports.py
```

The series uses the Compose project `colmaps-rq21` and a separate volume.
The importer is `colmaps-rq2`, built from `Dockerfile.importer`.
The Dockerfile installs osm2pgsql 2.3.1 from conda-forge in a separate prefix.
The runner calls that binary by absolute path and aborts if runtime inspection
does not return 2.3.1. A small fixture tests the existing Lua code, migrations,
POI build, and PostGIS geometry handling before the benchmark begins.

For this Windows benchmark, the runner holds a temporary system and display
idle-sleep prevention request and releases it on exit. Leave the lid open and
the host powered throughout. Use the Windows event collection below to check
for sleep and Modern Standby transitions.
It creates eight fresh databases from `template0` with the same PostGIS
extension, Lua configuration, migrations, and POI builder. The preliminary
measurements, preliminary databases, and production setup are preserved.
The series retains its eight databases, so allow space for all imports and
PostgreSQL temporary files. Budget at least 20 GiB free before starting.
Run one series at a time to avoid overlapping timed imports.

The designated order is raw/filtered, filtered/raw, filtered/raw, raw/filtered.
Import and POI build stopwatches exclude Docker startup, database setup,
migrations, post-build sizing queries, and equivalence checks. Total time is
the sum of the two stopwatches. Each round ends with an exact comparison by
OSM type and ID, category fields, name, JSONB tags, marker EWKB, and source
geometry EWKB. OS caches are left in their normal state.

The runner prints the series directory under `results/repetitions/`. Its
`measurements.json` contains individual timings, UTC timestamps, execution
order, settings, input fingerprints, resource snapshots, storage, row counts,
failures, and equivalence results. Stage logs are local artifacts. Generate
the report and structured statistics using the printed series directory.

```powershell
python experiments/rq2-geospatial/scripts/repetitions/summarize_imports.py "experiments/rq2-geospatial/results/repetitions/<series>/measurements.json"
```

The output includes `report.md` and `summary.json`. Statistics use the
sample standard deviation and retain all completed runs. The outlier screen
and first-versus-second comparisons are descriptive. The work ends with
import measurement and data verification.

On Windows, optionally capture host Modern Standby events before generating
the report. The report marks any overlaps with timed stages and displays the
UTC start-to-finish window alongside the in-container stopwatch duration.

```powershell
.\experiments\rq2-geospatial\scripts\repetitions\record_windows_events.ps1 -Measurements "experiments/rq2-geospatial/results/repetitions/<series>/measurements.json"
```

## Completed osm2pgsql 2.3.1 benchmark

See the [2.3.1 report](results/repetitions/20261130092345/report.md) for the
eight measured imports, exact raw-versus-filtered POI comparisons, and host
power-event and retry notes. This is the series for the intended version.

## Historical osm2pgsql 1.8.0 results

The [first single run](results/single/20261130063333/report.md) records osm2pgsql 1.8.0.
Its folder timestamp comes from the start of the raw import in the recorded log (UTC). The earlier Compose service reused `colmaps-data-import:latest`.
The production Dockerfile installed Debian 12's unpinned `osm2pgsql` APT package,
`1.8.0+ds-1`, which resolved to `/usr/bin/osm2pgsql` inside that image.
The version intended for native Windows was outside that image.
The historical artifacts remain separate from the 2.3.1 statistics.
New repeated series use directories named `YYYYMMDDHHMMSS (UTC)`.
