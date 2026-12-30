# Bangkok Sidewalk Accessibility Explorer — Web App

This folder holds the frontend source, static bundle builder, and local server for the **Bangkok Sidewalk Accessibility Explorer**: a desktop split-pane explorer with a responsive mobile view covering all 50 Bangkok districts across **walking, wheelchair mobility, and cycling** — with explicit **Measured / Inferred / Reported / Unknown** evidence provenance, actual non-subtracted path class lengths, raw OSM vs. post-CV coverage separation, and a reconciled CV funnel. It is advisory decision support only — never a guaranteed accessible route.

**[Open the live explorer](https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/)**

## 4-Step User Journey

1. **Explore an area**: Search a district, BTS/MRT station, or neighborhood, or browse all 50 districts with score tier filters.
2. **Understand conditions**: Switch the district map & ranking lens across **Wheelchair**, **Cycling**, and **OSM Map Data Coverage**; inspect actual path class lengths (`verified_wheelchair`, `walkable_unverified`, `inaccessible`, `bicycle_shared_evidence`, plus separate `stairs`), matched-domain OSM width compliance (`>=1.50 m`), and barrier counts.
3. **Spot barriers**: Toggle permanent stairways & narrow (`<1.50 m`) paths alongside reported citizen/photo barriers with **Active & open** vs. **All (incl. resolved)** status, source, and category filters (including `bike_lane_obstruction`).
4. **Compare path (advisory)**: Inspect 7 real Bangkok crossings or run a custom A→B **Walking / Wheelchair / Cycling** comparison (`mode=all` locally), showing mutually exclusive edge-class evidence breakdowns, roadway connectors, and warnings.

## Files

- `web/index.html`, `web/styles.css`, `web/app.js`: Frontend source built with vanilla HTML/CSS/JS, Leaflet 1.9.4, and Esri World Light Gray Canvas (plus Street Detail, Satellite, and Dark Gray basemaps).
- `build_dashboard.py`: Combines `app/web/` with the processed 50-district GeoJSONs, verified paths, narrow/inaccessible `<1.50 m` barriers, stair barriers, optional AI/CV & validation metrics, and 7 precomputed trip comparisons into `bangkok_accessibility_dashboard.html`, `data/walkable_footways.js`, and `data/obstacles_summary.js`.
- `bangkok_accessibility_dashboard.html`: Compiled single-page app.
- `data/walkable_footways.js`: Lazy-loaded unverified footpaths layer loaded only when toggled on.
- `data/obstacles_summary.js`: Deduplicated, 50-district round-robin real barrier sample used before live viewport fetches (or in static hosting).
- `server.py`: Local low-RAM HTTP server serving allowlisted static assets and REST endpoints.

## Multimodal Navigation & Obstacle Avoidance

`src/network/multimodal_router.py` (`BangkokMultimodalRouter`) powers low-memory (< 600 MB RSS) all-Bangkok A* routing with strict mode separation across **424,560 nodes and 510,861 edges** (built from **218,136 bbox road ways / 211,098 district-joined road segments**, **23,256 bbox footways/paths/cycleways / 23,245 district-joined**, **2,656 stairs**, and **77 elevators**; `25,043` unsafe arterial `is_road_conn=1` edges blocked for wheelchair mode, `12,799` `tertiary` connectors penalized `2.5×` with warnings, `28,584` resolved-only SQLite `obs_sev <= 0.45` edges zeroed, and `O(1)` per-mode connected-component skipping), paired with **45,673 indexed real obstacles** (`39,226` Traffy Fondue + `3,251` CV + `3,196` OSM stair/narrow barriers) and **4,518 offline geocode places**:
1. Primary fast path: compact precompiled SQLite graph (`data/processed/network/bangkok_multimodal_graph.sqlite`; built offline via external Colab Stage C1–C6 pipeline not checked into this repo) with on-demand edge geometry/metadata lookup.
2. Secondary check: compact NumPy archive (`data/processed/network/bangkok_routing_compact.npz`).
3. Fallback: existing NetworkX GeoJSON (`data/processed/osm/bangkok/bangkok_pedestrian_network_combined.geojson`).

Routing modes:
- **Wheelchair**: Excludes un-ramped stairs, `<1.50m` narrow ways, `inaccessible` barriers, dedicated `cycleway`s, and unsafe arterial road connectors (`motorway`/`trunk`/`primary`/`secondary`/`track` with `is_road_conn=1`, `25,043` edges blocked); penalizes `tertiary`/`tertiary_link` `is_road_conn=1` (`2.5×`, with turn-by-turn warning) and active Traffy/CV barriers (zeroing `28,584` resolved-only SQLite edges with `obs_sev <= 0.45`); 4.2 km/h ETA.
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
- `GET /api/obstacles?bbox=<south>,<west>,<north>,<east>&category=<cat>&source=all|traffy|cv|osm&open_only=0|1&limit=500` — viewport-filtered barriers from SQLite (Traffy Fondue, CV detections, and OSM stair/narrow barriers; matches both `narrow_width` and `narrow_sidewalk`) with optional `open_only=1` filter and deduplicated GeoJSON fallback only when SQLite lacks OSM rows.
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
