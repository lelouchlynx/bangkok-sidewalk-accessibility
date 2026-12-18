# Bangkok Sidewalk Accessibility — Interactive Web App

This directory contains the modular frontend source (`app/web/`), standalone dashboard builder (`app/build_dashboard.py`), static deployment bundle (`app/bangkok_accessibility_dashboard.html` + `app/data/walkable_footways.js`), and local routing server (`app/server.py`) for all **50 Bangkok administrative districts**.

**Live Site:** https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/

## Architecture & Files

- `web/index.html`, `web/styles.css`, `web/app.js`: Modular vanilla HTML/CSS/JS frontend using Leaflet 1.9.4 and watermark-free **Esri World Light Gray Canvas** (plus Dark Gray, Satellite, and Street Detail basemaps), semantic HTML/SVG charts, and OpenStreetMap ODbL attribution.
- `build_dashboard.py`: Injects `app/web/*`, scored 50-district GeoJSONs, infrastructure layers, evaluation summaries, and 7 precomputed benchmark trip routes into `app/bangkok_accessibility_dashboard.html`, and writes the lazy-loaded vector layer `app/data/walkable_footways.js`.
- `bangkok_accessibility_dashboard.html`: Standalone compiled single-page app (~1.8 MB) ready for static hosting.
- `data/walkable_footways.js`: Lazy-loaded citywide unmapped/walkable footpath layer (`window.__WALKABLE_FW_DATA`).
- `server.py`: Local threaded HTTP server serving allowlisted static assets plus `/api/health`, `/api/districts`, and live click-anywhere A→B routing (`/api/route?orig=lat,lon&dest=lat,lon`).

## Rebuild the Static Bundle

Regenerate `app/bangkok_accessibility_dashboard.html` and `app/data/walkable_footways.js` directly from cached `data/processed/osm/` and `experiments/` artifacts:

```bash
.venv/bin/python app/build_dashboard.py
```

## Hosting & Deployment

### GitHub Pages (Primary Static Deployment)

[`.github/workflows/deploy-pages.yml`](../.github/workflows/deploy-pages.yml) deploys automatically on push to `main` (or via `workflow_dispatch`) by staging `_site/`:
- `app/bangkok_accessibility_dashboard.html` → `_site/index.html`
- `app/data/walkable_footways.js` → `_site/data/walkable_footways.js`
- `reports/figures/bangkok_portfolio_hero.png` → `_site/og-preview.png` *(if present)*
- `_site/.nojekyll`

**Static vs. Local Trade-Off:** The GitHub Pages site runs free 24/7 with all 50 districts, lazy-loaded footpaths, and 7 precomputed trip comparisons—trading away arbitrary live A→B Python NetworkX routing (`/api/route`), which only runs when served locally via `app/server.py` (the frontend only probes `/api/health` on `localhost` / `127.0.0.1` so static hosting produces zero 404 console errors). If the repository remains private on a free GitHub plan, deploy the same `_site/` directory to **Cloudflare Pages** or **Vercel**.

### Local Analytics Server (Full Live Routing)

```bash
python app/server.py --port 8080
# Open http://127.0.0.1:8080/
```

Running via `app/server.py` enables live click-anywhere **A→B wheelchair vs. on-foot routing** over the 40,186-node Bangkok pedestrian graph (`/api/route`) in addition to all static dashboard features.

> **Note on opening via `file://`:** Opening `app/bangkok_accessibility_dashboard.html` directly from disk via `file://` skips live `/api/route` and may block dynamic loading of `data/walkable_footways.js` depending on browser security settings. Use GitHub Pages or `python app/server.py --port 8080` instead.
