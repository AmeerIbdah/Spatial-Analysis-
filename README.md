<div align="center">

# Smart Waste Management — Ramallah

**An Arabic GIS decision-support platform for preliminary waste-container planning.**

Interactive maps · Spatial analysis · AI-assisted queries · Population context · Cited planning documents

`React` · `Leaflet` · `FastAPI` · `PostGIS` · `Groq` · `MCP` · `RAG` · `Docker`

[Features](#features) · [Architecture](#system-architecture) · [Quick start](#quick-start) · [Results](#demonstrated-results) · [Documentation](#documentation) · [الشرح بالعربية](README_AR.md)

</div>

![Smart Waste Ramallah dashboard with an interactive map, data indicators, Arabic assistant, layer controls and results panel](docs/evidence/08_dashboard_overview.webp)

*Dashboard overview — combined from two actual application screenshots. Map data © OpenStreetMap contributors.*

## Project overview

Choosing locations for waste containers and planning collection routes requires more than looking at a map. This academic project combines spatial data, demographic indicators and planning documents into one interactive platform for the Ramallah study area.

The user can ask a question in Arabic, select an analysis, adjust the distance or draw a study area. The assistant routes the request to a predefined tool; the spatial engine performs the calculations and returns the result with its source and limitations. Results are shown on the map, in tables and in summary charts.

The platform is a **decision-support prototype**, not a live municipal waste inventory or an operational navigation system.

## Features

| Feature | What the platform does |
| --- | --- |
| **Interactive GIS dashboard** | Displays buildings, roads, the recorded waste point, locality boundaries, land-use polygons, density cells and a reference dump site. |
| **Arabic assistant** | Accepts Arabic questions and chooses a supported read-only analysis tool. |
| **Proximity analysis** | Creates a distance buffer around mapped waste points and identifies intersecting building footprints. |
| **Candidate site selection** | Screens preliminary locations by mapped building density, eligible-road proximity and planned land use. |
| **Collection routing** | Builds a directed road network and calculates an experimental route between candidate stops. |
| **Population and census** | Retrieves PCBS locality projections and published 2017 census indicators. |
| **Document retrieval (RAG)** | Retrieves relevant curated planning and regulatory summaries with source links. |
| **Integrated planning** | Combines candidate locations, locality statistics and cited document context in one result. |
| **Demo-ready controls** | Quick analyses, expandable map, reset controls, numbered stops, searchable results, charts and CSV/GeoJSON/JSON export where supported. |

## System architecture

```mermaid
flowchart TD
    U["User / Arabic question"] --> F["React + Leaflet"]
    F -->|HTTP JSON| A["FastAPI"]
    A --> S["Assistant / routing"]
    S <-->|Structured tool selection| G["Groq API"]
    S -->|Local MCP stdio| M["MCP server: 13 read-only tools"]
    M --> P["PostGIS: GIS calculations"]
    M --> R["RAG: cited document retrieval"]
    M --> C["PCBS: population and census"]
    M --> N["Network graph: Dijkstra + greedy"]
    P --> O["Results + geometry + sources"]
    R --> O
    C --> O
    N --> O
    O --> F
```

Groq is used as a model provider (`openai/gpt-oss-120b` by default) for structured selection of supported tools. Explicit planning intents and a local-rule fallback are also provided. **The model does not calculate spatial numbers or generate arbitrary SQL**; predefined backend tools perform the analysis. The MCP server exposes 13 read-only tools.

| Component | Technology / responsibility |
| --- | --- |
| Frontend | React, Vite, Leaflet — map, chat, layers and analysis results |
| Backend | Python, FastAPI — API, request validation and orchestration |
| Spatial engine | PostgreSQL + PostGIS — spatial queries and metric calculations |
| AI routing | Groq structured tool selection + deterministic local rules |
| Tool integration | Model Context Protocol (MCP), local stdio transport |
| Knowledge retrieval | Arabic normalization, character n-gram TF-IDF and topic matching |
| Routing | Directed road graph, Dijkstra and greedy nearest-stop ordering |
| Deployment | Docker Compose — frontend, backend and database |

## Data sources

| Dataset | Source | Included study-area data |
| --- | --- | ---: |
| Buildings | OpenStreetMap / Geofabrik | 3,992 building features |
| Roads | OpenStreetMap / Geofabrik | 1,154 road features |
| Mapped waste points | OpenStreetMap | 1 waste basket |
| Planned land use | GeoMOLG, via Ramallah GIS | 2,090 clipped features |
| Study area | UNDP locality boundary | 18.14 km² |
| Building-density grid | Derived spatial layer | 221 occupied 250 × 250 m cells |
| Population projection | Palestinian Central Bureau of Statistics (PCBS) | 46,528 projected residents in 2026 |
| Census | PCBS, 2017 | 8,918 private households; 17,136 housing units |
| Waste planning documents | Municipal plans and relevant regulations | Curated summaries with source references |

Spatial measurements use the metric CRS **EPSG:28191**; map geometries are returned in WGS84 (EPSG:4326). The table describes the supplied snapshots, not real-time municipal statistics. See [data sources and limitations](docs/DATA_SOURCES.md) for provenance and usage restrictions.

## Demonstrated results

### 1. Proximity analysis — 200 metres

The system constructs a buffer around the mapped waste point and uses spatial intersection to count building footprints within the proximity range.

| Metric | Recorded result |
| --- | ---: |
| Building features in study area | 3,992 |
| Buildings intersecting the buffer | 116 |
| Buildings outside the buffer | 3,876 |
| Proximity percentage | 2.91% |

![Independent QGIS verification of the waste-point buffer](docs/evidence/01_qgis_buffer.png)

*Independent QGIS buffer check. The result measures geometric proximity to the recorded OSM point only; it is not a measure of actual municipal collection coverage.*

### 2. Candidate site selection

The system evaluates a density grid, retains suitable planned-use categories, screens for road access and distance from mapped building footprints, then ranks feasible sites. The default score weights nearby building count at **70%** and road proximity at **30%**. The demonstrated run returned **10 preliminary candidate locations**.

![QGIS view of candidate sites for preliminary waste-container planning](docs/evidence/04_qgis_candidates.png)

### 3. Experimental network routing

Dijkstra finds shortest paths between reachable stops in the directed road graph; a greedy heuristic selects the next reachable stop. The demonstrated route visited **10 of 10** candidates, with a road-network distance of **3,806.33 m**. An independent QGIS check reproduced the distance at **3,806.334 m**.

This is an open experimental route, not a globally optimal or operationally approved truck route.

## Quick start

### Prerequisites

- Docker Desktop with Docker Compose running.
- Git, if cloning the repository.
- A Groq API key is optional for model-based tool selection; local rules can serve supported requests without a key.

Open PowerShell in the repository root (or use the IntelliJ terminal).

```powershell
git clone https://github.com/AmeerIbdah/Spatial-Analysis-.git
cd Spatial-Analysis-
```

If you already have the repository, open that folder instead. Create the environment file only if it is missing:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

For Groq-based tool selection, set your own `OPENAI_API_KEY` in the local `.env` file. The example configuration already specifies the Groq endpoint and default model. **Never commit or share the API key or `.env`.**

Start the existing Compose project:

```powershell
$env:COMPOSE_PROJECT_NAME = "smart_waste_management_ramallah"
docker compose up -d --build
docker compose ps
```

| Service | Local address |
| --- | --- |
| Application | [http://localhost:5173](http://localhost:5173) |
| API documentation | [http://localhost:8000/docs](http://localhost:8000/docs) |
| Data status | [http://localhost:8000/api/status](http://localhost:8000/api/status) |
| PostgreSQL / PostGIS | `localhost:15433` (default) |

The backend imports missing tables from the supplied processed snapshots at startup. Allow time for the database to become healthy. Do not run multiple copies with the same fixed container names. Avoid `docker compose down -v`, which removes the database volume.

To stop the project without deleting persistent data:

```powershell
docker compose stop
```

## Try it out

Use the quick-analysis buttons or paste one of these Arabic questions into the assistant:

| Analysis | Example question |
| --- | --- |
| Proximity | حلل قرب نقاط النفايات ضمن 200 متر |
| Candidate sites | اقترح مواقع حاويات ضمن 200 متر |
| Road-network route | اقترح مسار شاحنة جمع النفايات |
| Population | كم سكان رام الله 2026؟ |
| Census | كم عدد الأسر والمساكن في رام الله 2017؟ |
| Land use | مساحات استعمالات الأراضي |
| Planning documents | ما القانون حول أماكن الحاويات؟ |
| Integrated analysis | اعمل تحليل متكامل للنفايات ضمن 200 متر |

For a location-specific query, click a point on the map first. The study-area controls also allow a custom polygon. Locality-level PCBS statistics are not allocated to custom polygons.

## Repository structure

```text
Spatial-Analysis-/
├── backend/
│   ├── app/                 # FastAPI, MCP, GIS, AI routing and planning logic
│   ├── knowledge/           # Curated document summaries and search index
│   └── sql/                 # Database setup and example spatial queries
├── frontend/
│   └── src/                 # React and Leaflet dashboard
├── data/                    # Processed spatial and demographic snapshots
├── scripts/                 # Data preparation and acceptance tests
├── tests/                   # Core logic and snapshot tests
├── docs/                    # Report, evidence and verification records
├── .env.example
├── docker-compose.yml
└── README.md
```

## Testing and validation

| Check | Recorded result |
| --- | ---: |
| Original API acceptance suite | 30/30 passed |
| Correct tool selection (excluding invalid-radius HTTP test) | 29/29 |
| Core, snapshot and extension Python tests | 20/20 passed |
| Candidate-site spatial checks in QGIS | 10/10 sites |
| Independent QGIS route checks | 34/34 passed |
| Isolated DB/LLM failure checks | 2/2 passed |

These are recorded runs for the supplied project and data. They are not a guarantee that every future API call, model response or field condition will pass.

With the services running, execute the smoke and live extension tests:

```powershell
docker compose exec backend python -m app.smoke
docker compose exec -T backend python -m app.test_extensions --live
```

To rerun the original 30 acceptance cases (requires Python 3.11 on the host):

```powershell
py -3.11 .\scripts\RUN_FINAL_TESTS.py
```

Back up the existing `docs/final_test_results.csv` before rerunning because the script replaces it. Groq access is needed when evaluating model-based routing; local fallback and deterministic routing are separate modes.

## Documentation

| Document | Description |
| --- | --- |
| [Final report (PDF)](docs/Report/FINAL_REPORT.pdf) | Project design, methodology and results |
| [Arabic user guide](README_AR.md) | Arabic setup and usage instructions |
| [Architecture diagram](docs/ARCHITECTURE/ARCHITECTURE.png) | Component relationships |
| [Data sources and limitations](docs/DATA_SOURCES.md) | Dataset provenance, coverage and reuse restrictions |
| [Acceptance test results](docs/final_test_results.csv) | Recorded questions, tools, responses and test status |
| [QGIS verification](docs/QGIS_VERIFICATION.csv) | Independent spatial comparisons |
| [Extension test log](docs/extension_run_log.txt) | Population, routing, integration and failure tests |
| [QGIS workflow](docs/QGIS_WORKFLOW_AR.md) | Spatial validation workflow |

## Limitations and data attribution

- OpenStreetMap contains only **one recorded waste basket** in this study snapshot. Actual municipal container locations, capacities and collection volumes are not established.
- The study boundary is a UNDP locality polygon; equivalence with legal municipal and PCBS statistical boundaries is not confirmed.
- The 200 m radius, site-screening rules and scoring weights are project assumptions. Candidate suitability requires ownership, safety, access and field checks.
- Road restrictions, live conditions and truck feasibility are incomplete. The experimental route excludes depot return and off-network snap distances.
- GeoMOLG plan version, detailed zoning definitions and redistribution rights remain unverified. Verify permissions before sharing restricted datasets publicly; restrict distribution to authorized reviewers until confirmed.
- RAG returns source-linked summaries, not legal advice or permits. Locality demographic figures are contextual; the model does not infer waste quantities or allocate residents to individual sites.

OpenStreetMap data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL). Other dataset attributions and usage qualifications are documented in [DATA_SOURCES.md](docs/DATA_SOURCES.md).

---

**Smart Waste Management — Ramallah**  
Academic Spatial Analysis Project · Ameer Ibdah
