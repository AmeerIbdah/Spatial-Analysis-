# Smart Waste Management – Ramallah
Arabic GIS decision-support prototype for preliminary waste-container planning.

## Features
- React/Leaflet chat, map, layer controls and result tables.
- FastAPI, read-only MCP (13 tools), PostGIS, Groq structured routing and local rules.
- Coverage, land-use analysis, density, candidate screening, directed network routing, PCBS projections and census, integrated GIS/PCBS/RAG.

## Run on Windows
Install Docker Desktop and open PowerShell in the repository root. Copy `.env.example` to `.env` and optionally set your own Groq key in `OPENAI_API_KEY`. Never commit `.env`.

```powershell
Copy-Item .env.example .env  # only if .env does not exist
$env:COMPOSE_PROJECT_NAME = "smart_waste_management_ramallah"
powershell -ExecutionPolicy Bypass -File .\START.ps1
```
Open http://localhost:5173 (API docs: http://localhost:8000/docs). PostGIS is exposed on port 15433 by default. The bootstrap loads missing tables from supplied processed snapshots and preserves existing tables. Do not run two copies with the fixed container names or remove the volume with `down -v`.

## Tests
```powershell
docker compose exec backend python -m app.smoke
docker compose exec -T backend python -m app.test_extensions --live
py -3.11 .\scripts\RUN_FINAL_TESTS.py
```
The last command overwrites the acceptance CSV; save the existing evidence first. Groq access is needed for model-based evaluation. Test results may vary. The live failure tests isolate endpoints in the test process rather than stopping services.

## Documentation
- [Final report (PDF)](docs/FINAL_REPORT.pdf) and [editable report](docs/FINAL_REPORT.docx)
- [Architecture](docs/ARCHITECTURE.png) · [Arabic setup](README_AR.md) · [Data sources](docs/DATA_SOURCES.md)
- [Acceptance results](docs/final_test_results.csv) · [Extension run](docs/extension_run_log.txt) · [QGIS checks](docs/QGIS_VERIFICATION.csv)

## Scope and data permissions
Academic prototype only. The mapped waste point is a small waste basket, not a municipal inventory. The 200 m threshold and candidate weights are assumptions; routes are experimental and not approved for trucks. PCBS figures are locality-level context. GeoMOLG plan version and reuse terms and boundary equivalence are unverified. OSM © OpenStreetMap contributors (ODbL). Share this data-containing repository only with authorized reviewers and verify data reuse rights before public distribution. The project scope adapts the general assignment to waste planning; age, education, schools, parcels and detailed neighbourhood/plan definitions are not implemented.
