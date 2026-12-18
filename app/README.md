# Bangkok Sidewalk Accessibility Intelligence — Interactive Analytics App

This directory contains the interactive web analytics application for exploring all **50 Bangkok administrative districts (Khet)**, sidewalk & crossing layers, verified wheelchair vs. bicycle/shared-path supporting evidence, stair barriers, and wheelchair routing comparisons.

## Files
* `bangkok_accessibility_dashboard.html`: Standalone interactive HTML5 + Leaflet + Chart.js dashboard embedding all 50 scored Bangkok districts, infrastructure layers, route comparisons, and data-gap diagnostics.
* `build_dashboard.py`: Builds `bangkok_accessibility_dashboard.html` from the processed GeoJSON and evaluation artifacts.
* `server.py`: Local HTTP server providing `/`, `/api/health`, `/api/districts`, `/api/route?orig=lat,lon&dest=lat,lon` (live citywide wheelchair vs. ambulatory routing), and static `/data/walkable_footways.js` lazy-loaded vector layer serving.

## How to Open

### Option 1: Open HTML Directly (`file://` — Limited Static Preview Only)
You can double-click `app/bangkok_accessibility_dashboard.html` in Chrome, Edge, or Firefox for a quick static preview of the **50-district choropleth, sub-score breakdowns, 7 precomputed OD routes, charts, verified wheelchair corridors, stairs, and bicycle paths**.

> **Important Limitation of Option 1 (`file://`):**
> * **Walkable Footways layer (`data/walkable_footways.js`)** relies on external dynamic script loading, which browsers frequently block or fail to resolve when opened directly via `file://` (especially in sandboxed browsers or if the HTML is opened standalone). As a result, toggling **Walkable Footways (Cyan, Lazy)** may show nothing under Option 1.
> * **Live Custom Route (`Pick Map Points A -> B`)** and `/api/districts` require the local Python backend (`/api/route`) and **will not run in Option 1**.

### Option 2: Run the Local Analytics Server (**Recommended — Full Interactive Features**)
```bash
python app/server.py --port 8080
```
Then visit `http://127.0.0.1:8080/`.

Running via `server.py` unlocks the complete platform:
* Reliably loads and renders the full citywide **Walkable Footways (Cyan)** sidewalk network (`/data/walkable_footways.js`).
* Enables live **Click-to-Route Anywhere (`Pick Map Points A -> B`)** comparing shortest ambulatory vs. barrier-free wheelchair paths over the 40,186-node Bangkok network (`/api/route`).
* Serves `/api/districts` and `/api/health` REST endpoints.
