# Bangkok Sidewalk Accessibility Intelligence — Interactive Analytics App

This directory contains the interactive web analytics application for exploring all **50 Bangkok administrative districts (Khet)**, sidewalk & crossing layers, verified wheelchair vs. bicycle/shared-path supporting evidence, stair barriers, and wheelchair routing comparisons.

## Files
* `bangkok_accessibility_dashboard.html`: Standalone interactive HTML5 + Leaflet + Chart.js dashboard embedding all 50 scored Bangkok districts, infrastructure layers, route comparisons, and data-gap diagnostics.
* `build_dashboard.py`: Builds `bangkok_accessibility_dashboard.html` from the processed GeoJSON and evaluation artifacts.
* `server.py`: Optional local HTTP server providing `/dashboard`, `/api/summary`, and `/api/error-audit`.

## How to Open

### Option 1: Open Directly in Any Browser
Open `app/bangkok_accessibility_dashboard.html` directly in Chrome, Edge, or Firefox.

### Option 2: Run the Local Analytics Server
```bash
python app/server.py --port 8080
```
Then visit `http://127.0.0.1:8080/`.
