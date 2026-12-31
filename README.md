# ColMaps

> A high-performance and accessible Web GIS prototype for exploring tourist routes and points of interest in Colombia.

ColMaps is a bachelor's thesis project focused on the design and development of a **high-performance, accessible, modular, and reproducible Web GIS application**.

The project uses Colombia as a case study, providing an interactive platform for exploring geographic information, tourist points of interest, and routes based on OpenStreetMap data.

Rather than developing new routing or geospatial algorithms, the project focuses on **software engineering practices for modern Web GIS systems**, including performance optimization, modular architecture, accessibility, automated testing, and continuous validation.

## Reproduce the published measurements

[![CI](https://github.com/LucasEspitia/ColMaps/actions/workflows/ci.yml/badge.svg)](https://github.com/LucasEspitia/ColMaps/actions/workflows/ci.yml)
[![Advanced CI](https://github.com/LucasEspitia/ColMaps/actions/workflows/ci-advanced.yml/badge.svg)](https://github.com/LucasEspitia/ColMaps/actions/workflows/ci-advanced.yml)

Use a full Git clone, Python 3.11+ and GNU Make. RQ1 also needs Git and
PowerShell (`pwsh` or Windows PowerShell). RQ3 uses Node.js 24.
Run from the repository root. On Windows with MinGW, replace `make` with
`mingw32-make`. Set `PYTHON=python3` on the Make command line if needed.

```sh
make reproduce-rq1
make reproduce-rq2
make reproduce-rq3
```

The commands print results using existing evidence. They leave the recorded
measurements and publication archives unchanged. They require no database,
Docker, deployment credentials or new CI executions. Without Make, run
`python -IB zenodo/scripts/sanitize-artifacts.py --reproduce rq1` and
substitute `rq2` or `rq3` as appropriate. The separate `make data` target
starts the Docker data import.

| Check | Inputs and expected results |
|---|---|
| RQ1 | [Pinned Git revisions](experiments/rq1/scripts/line-reuse.ps1) checked against the [inventory](experiments/rq1/results/inventory.json). W to B shares 5,368 of 5,734 target lines (93.62%). |
| RQ2 | [Four paired imports](experiments/rq2-geospatial/results/repetitions/20261130092345/measurements.json). Recalculated import means of 428.29 and 16.62 seconds, 187,787 matched POIs per round. Reads archived SQL, HTTP, rendering and cache evidence and checks rendering fixture hashes. |
| RQ3 | Recomputes [S0–S4 statistics](experiments/rq3-ci/results/statistics.json) and checks four [tables](experiments/rq3-ci/results/tables) in a temporary directory. 30 valid pairs, 312 s median S0 paired overhead. Both pipelines detected S1, only advanced detected S2 and S4, neither detected S3. |

The badges show current workflow status. For historical CI inputs see the
[database fixture](experiments/rq3-ci/fixture.sql), [map audit data](experiments/rq3-ci/map-audit-fixture.sql)
and [basemap fixture](experiments/rq3-ci/basemap-fixture.mjs).
For S5–S7, extract `ColMaps-RQ3-Heldout.zip` from the
[Zenodo deposit](https://doi.org/10.5281/zenodo.25731342) and run
`python -IB analyze.py` inside it. This separate analysis covers 36 official
observations and excludes six preparation runs. See the [archive guide](zenodo/README.md).

Dependency records include [frontend](frontend/package-lock.json),
[backend](backend/package-lock.json) and [RQ3](experiments/rq3-ci/package-lock.json)
npm lockfiles. Consult the revisions recorded for each experiment.
The RQ2 measurements record Docker image IDs from `docker image inspect`
and the importer [build recipe](experiments/rq2-geospatial/Dockerfile.importer)
is versioned. Local image IDs alone cannot pin a registry pull.

## Technical documentation

- [Licences and map attribution](LICENSES.md)

- [Implemented architecture and decisions](docs/architecture/README.md)
- [Database decisions](docs/architecture/database-decisions.md)
- [Reproducibility workflow](docs/reproducibility/README.md)
- [Data preparation and import](docs/reproducibility/data-pipeline.md)
- [Application setup and validation](docs/reproducibility/application-setup.md)

The architecture and technology sections below include project goals and planned capabilities; the implemented architecture guide distinguishes their current status.

## Prepare the data from a fresh clone

From the repository root, run `make data` with Docker Compose v2 and GNU Make
(`mingw32-make data` on Windows). Without Make, run
`docker compose up --build data-import`. Docker downloads the required images
and packages. The data target uses Compose defaults without a local .env file.
Allow port 5432 or set DB_PORT to an unused host port.

A fresh clone includes the [filtered Colombia extract](data-pipeline/reference/colombia-colmaps.osm.pbf)
used in RQ2. Expect 209,195 OSM features and 187,787 POIs on an empty database.
See [data preparation](docs/reproducibility/data-pipeline.md) for source
provenance, optional raw filtering and database reuse.

## Local Docker builds

Copy `.env.example` to `.env` when configuring a fresh checkout. The example sets
`COMPOSE_PARALLEL_LIMIT=1` and `COMPOSE_BAKE=false` so Compose builds one service
at a time with its standard builder.

For an explicit sequential build, independent of the builder selected in your shell:

```bash
npm run docker:build
npm run docker:up
```

`docker:build` builds `data-pipeline`, `data-import`, `backend`, then `frontend`,
stopping on the first failure. `docker:up` runs that build and starts the stack
with `--no-build`; existing `depends_on` conditions control startup readiness.
The `db` service uses a published PostGIS image and has no local build.

Dependency layers are cached because the Dockerfiles copy dependency manifests
before application source. Frontend and backend also retain npm downloads with
BuildKit cache mounts. Changing a manifest invalidates its dependency layer;
changing only source files preserves it. Cache requires the same builder and
retained cache data; avoid `--no-cache` and cache pruning when checking reuse.

To inspect reuse, run `docker compose --parallel 1 --progress plain build` twice
without edits and look for `CACHED` on dependency installation steps in the second
run. Named runtime volumes are separate from the Docker build cache.

## Project Goals

The main goals of ColMaps are to:

- Build a modular Web GIS architecture with clearly separated responsibilities.
- Provide interactive visualization of geographic data and tourist points of interest.
- Support route calculation using OpenStreetMap-based routing.
- Optimize frontend performance according to **Core Web Vitals**.
- Improve accessibility according to **WCAG** recommendations.
- Integrate automated testing and quality validation into the CI/CD pipeline.
- Create a reproducible workflow for preparing and importing geospatial data.
- Evaluate the resulting prototype using measurable performance and quality metrics.

## Planned Architecture

```text
                     CI/CD
                       │
              ┌────────┴────────┐
              │                 │
         Lighthouse         Automated Tests
              │
              ▼
        ┌─────────────┐
        │   Angular   │
        │  MapLibre   │
        └──────┬──────┘
               │
               │ REST API
               ▼
        ┌─────────────┐
        │   NestJS    │
        │   Backend   │
        └──────┬──────┘
               │
          ┌────┴─────┐
          │          │
          ▼          ▼
     PostgreSQL     OSRM
       PostGIS      Routing
          │          │
          └────┬─────┘
               │
               ▼
        OpenStreetMap Data
          GeoFabrik PBF
```

The architecture separates visualization, business logic, spatial storage, routing, and data preparation into independent components.

## Technology Stack

### Frontend

- Angular
- TypeScript
- MapLibre GL
- Progressive Web App technologies

### Backend

- NestJS
- Node.js
- REST API
- GeoJSON / JSON

### Geospatial Infrastructure

- PostgreSQL
- PostGIS
- OpenStreetMap
- GeoFabrik
- osm2pgsql
- OSRM

### Quality & Testing

Planned quality assurance includes:

- Unit testing
- End-to-end testing
- Lighthouse
- Core Web Vitals
- Accessibility validation
- Automated CI/CD checks

## Geospatial Data

ColMaps uses geographic data from **OpenStreetMap**, with Colombia extracts obtained through GeoFabrik.

The planned data pipeline is:

```text
GeoFabrik (.osm.pbf)
        │
        ▼
   Data preparation
        │
        ├── Filtering
        │
        └── osm2pgsql
        │
        ▼
 PostgreSQL + PostGIS
        │
        ▼
     NestJS API
        │
        ▼
     Angular Client
```

Only data relevant to the case study will be processed where appropriate, reducing unnecessary storage and computational overhead while keeping the import process reproducible.

## Routing

Route calculation is planned to be handled by **OSRM (Open Source Routing Machine)** using OpenStreetMap data.

Routing is intentionally treated as a separate service because the objective of the project is not to develop a new pathfinding algorithm, but to study the architecture, performance, accessibility, maintainability, and validation of a Web GIS application.

## Performance

Performance is one of the main evaluation areas of the project.

The application will be evaluated using metrics such as:

| Metric                          | Target   |
| ------------------------------- | -------- |
| Largest Contentful Paint (LCP)  | < 2.5 s  |
| Interaction to Next Paint (INP) | < 200 ms |
| Cumulative Layout Shift (CLS)   | < 0.1    |

Performance measurements and thresholds are intended to become part of the automated validation process.

## Accessibility

ColMaps aims to explore accessibility challenges specific to interactive Web GIS applications.

The project will consider areas such as:

- Keyboard navigation
- Semantic interface structure
- Accessible controls
- Alternative representation of relevant geographic information
- Color and contrast
- Screen-reader compatibility

Accessibility will be evaluated according to applicable **WCAG guidelines**.

## Reproducibility

A major goal of the project is to make the development and data preparation process reproducible.

The repository is expected to include scripts and configuration for:

- Environment setup
- Database initialization
- OpenStreetMap data preparation
- Data import
- OSRM preprocessing
- Application execution
- Automated testing
- Performance validation

The objective is to minimize undocumented manual configuration and allow the system to be recreated from documented steps.

## Repository Structure

The repository is expected to evolve approximately as follows:

```text
ColMaps/
│
├── frontend/            # Angular + MapLibre application
├── backend/             # NestJS REST API
├── database/            # PostGIS configuration and initialization
├── routing/             # OSRM configuration
├── data-pipeline/       # OSM preparation and import
├── scripts/             # Development and automation scripts
├── docs/                # Architecture and project documentation
│
├── .editorconfig        # Shared code formatting rules across editors and IDEs
├── .gitignore           # Files and directories excluded from Git version control
├── .nvmrc               # Node.js version used by the project
│
├── docker-compose.yml   # Definition and orchestration of local infrastructure services
├── LICENSE              # Project license and usage conditions
└── README.md            # Project overview, requirements, and basic usage instructions
```

The structure may change as the prototype evolves.

## Project Status

**Status:** Early development / Bachelor's thesis project

The project is currently in the initial architecture, environment setup, and prototype development phase.

Features and architectural decisions documented in this repository may evolve during implementation and evaluation.

## Academic Context

ColMaps is being developed as part of a **Bachelor's Thesis in Informatics at the Slovak University of Technology in Bratislava (STU), Faculty of Informatics and Information Technologies (FIIT)**.

The thesis investigates engineering practices for building Web GIS applications with particular emphasis on:

**performance · accessibility · modularity · automated validation · reproducibility**

Colombia is used as the geographic and tourism-oriented case study.

## License

The source code of this project is licensed under the **MIT License**. See the `LICENSE` file for details.

Geographic data obtained from OpenStreetMap is subject to the applicable **Open Database License (ODbL)** and is not covered by the project's MIT License.

## Author

**Lucas Daniel Espitia Corredor**

Bachelor's Thesis Project
Faculty of Informatics and Information Technologies
Slovak University of Technology in Bratislava

---

_Colomaps — Exploring Colombia through an accessible, performant and reproducible Web GIS._
