# Bangkok Sidewalk Accessibility — Web App

This folder holds the frontend source, static bundle builder, and local server for the 50-district Bangkok sidewalk accessibility map, multimodal wheelchair & bicycle navigation, and real obstacles viewer.

**[Open the live map](https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/)**

## Files

- `web/index.html`, `web/styles.css`, `web/app.js`: Frontend source built with vanilla HTML/CSS/JS, Leaflet 1.9.4, and Esri World Light Gray Canvas (plus Dark Gray, Satellite, and Street Detail basemaps).
- `build_dashboard.py`: Combines `app/web/` with the processed 50-district GeoJSONs, infrastructure overlays, summaries, optional AI/CV & validation metrics, and 7 precomputed trip comparisons into `bangkok_accessibility_dashboard.html`, `data/walkable_footways.js`, and `data/obstacles_summary.js`.
- `bangkok_accessibility_dashboard.html`: Compiled single-page app.
- `data/walkable_footways.js`: Lazy-loaded citywide footpath layer loaded only when toggled on.
- `data/obstacles_summary.js`: Compact real-data obstacle summary (Traffy Fondue, CV detections, and/or OSM stair barriers) used before live viewport fetches.
- `server.py`: Local low-RAM HTTP server serving allowlisted static assets and REST endpoints.

## Multimodal Navigation & Obstacle Avoidance

`src/network/multimodal_router.py` (`BangkokMultimodalRouter`) powers low-memory (< 600 MB RSS) all-Bangkok A* routing with strict mode separation across **424,560 nodes and 510,861 edges** (built from **218,136 roads/streets/sois**, **23,256 footways/paths/cycleways**, **2,656 stairs**, and **77 elevators**; **97.5% wheelchair LCC**, **98.4% bicycle LCC**, **54,446 edges snapped to real Traffy Fondue obstacles**), paired with **45,673 indexed real obstacles** (`39,226` Traffy Fondue + `3,251` CV + `2,653` OSM stairs + `543` OSM narrow `<1.50 m`) and **4,518 offline geocode places**:
1. Primary fast path: compact Colab-compiled SQLite graph (`data/processed/network/bangkok_multimodal_graph.sqlite`) with on-demand edge geometry/metadata lookup.
2. Secondary check: compact NumPy archive (`data/processed/network/bangkok_routing_compact.npz`).
3. Fallback: existing NetworkX GeoJSON (`data/processed/osm/bangkok/bangkok_pedestrian_network_combined.geojson`).

Routing modes:
- **Wheelchair**: Excludes un-ramped stairs, `<1.50m` narrow ways, `inaccessible` barriers, dedicated `cycleway`s, and `motorway`/`trunk` roads (4.2 km/h ETA).
- **Bicycle**: Allows dedicated `cycleway`s, bike-shared paths, `ramp:bicycle=yes` stair channels, and non-motorway roads; excludes `motorway`/`motorway_link`, `bicycle=no`, and un-ramped non-bike stairs (15.0 km/h ETA).
- **Ambulatory**: Full walkable pedestrian network including stairs (4.8 km/h ETA).

When `avoid_obstacles=1`, edges carrying real Traffy Fondue or CV `obstacle_severity` scores are penalized so routes prefer clearer detours.

## REST API Endpoints

Start locally with:

```bash
python app/server.py --port 8080
# Open http://127.0.0.1:8080/
```

- `GET /api/health` — server readiness, active routing engine, obstacle & places index status, and supported modes.
- `GET /api/districts?q=<search>&quadrant=<quadrant>` — literal substring search across the 50 scored districts.
- `GET /api/route?orig=<lat>,<lon>&dest=<lat>,<lon>&mode=all|wheelchair|bicycle|ambulatory&avoid_obstacles=1|0` — live multimodal A* routing with ETA, stairs avoided, evidence breakdown, roadway connector warnings, and grouped turn-by-turn directions.
- `GET /api/obstacles?bbox=<south>,<west>,<north>,<east>&category=<cat>&source=all|traffy|cv|osm&limit=500` — viewport-filtered obstacles from SQLite (Traffy Fondue & CV detections) combined with OSM stair/narrow barriers fallback.
- `GET /api/geocode?q=<query>&limit=10` — offline literal substring search across `bangkok_places_index.json.gz` (or curated landmarks + 50 districts fallback).
- `GET /api/validation` — serves `experiments/bangkok_validation_metrics.json`, `experiments/cv_training_metrics.json`, and `experiments/traffy_summary.json` when present.

## Rebuilding the bundle

```bash
.venv/bin/python app/build_dashboard.py
```

## GitHub Pages deployment

[`.github/workflows/deploy-pages.yml`](../.github/workflows/deploy-pages.yml) deploys automatically on push to `main` (or manual dispatch) by staging `_site/`:
- `app/bangkok_accessibility_dashboard.html` → `_site/index.html`
- `app/data/walkable_footways.js` → `_site/data/walkable_footways.js`
- `app/data/obstacles_summary.js` → `_site/data/obstacles_summary.js` *(when present)*
- `reports/figures/bangkok_portfolio_hero.png` → `_site/og-preview.png` *(when present)*
- `_site/.nojekyll`
