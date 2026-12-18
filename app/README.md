# Bangkok Sidewalk Accessibility — Web App

This folder holds the frontend source, static bundle builder, and local server for the 50-district Bangkok sidewalk accessibility map.

**[Open the live map](https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/)**

## Files

- `web/index.html`, `web/styles.css`, `web/app.js`: Frontend source built with vanilla HTML/CSS/JS, Leaflet 1.9.4, and Esri World Light Gray Canvas (plus Dark Gray, Satellite, and Street Detail basemaps).
- `build_dashboard.py`: Combines `app/web/` with the processed 50-district GeoJSONs, infrastructure overlays, summaries, and 7 precomputed trip comparisons into `bangkok_accessibility_dashboard.html` and `data/walkable_footways.js`.
- `bangkok_accessibility_dashboard.html`: Compiled single-page app (~1.8 MB).
- `data/walkable_footways.js`: Lazy-loaded citywide footpath layer loaded only when toggled on.
- `server.py`: Local HTTP server that serves the app along with `/api/health`, `/api/districts`, and live click-anywhere A→B routing (`/api/route?orig=lat,lon&dest=lat,lon`).

## Rebuilding the bundle

Regenerate `bangkok_accessibility_dashboard.html` and `data/walkable_footways.js` from cached `data/processed/osm/` and `experiments/` files:

```bash
.venv/bin/python app/build_dashboard.py
```

## Running locally

Start the local server to explore the map and test live click-anywhere A→B wheelchair routing across the 40,186-node Bangkok pedestrian graph:

```bash
python app/server.py --port 8080
# Open http://127.0.0.1:8080/
```

## GitHub Pages deployment

[`.github/workflows/deploy-pages.yml`](../.github/workflows/deploy-pages.yml) deploys automatically on push to `main` (or manual dispatch) by staging `_site/`:
- `app/bangkok_accessibility_dashboard.html` → `_site/index.html`
- `app/data/walkable_footways.js` → `_site/data/walkable_footways.js`
- `reports/figures/bangkok_portfolio_hero.png` → `_site/og-preview.png` *(when present)*
- `_site/.nojekyll`
