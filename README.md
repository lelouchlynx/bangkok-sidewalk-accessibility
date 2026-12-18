# Bangkok Sidewalk Accessibility

**[Live map](https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/)** · [Full results](reports/results/model_results.md) · [Error analysis](reports/error_analysis/error_analysis.md) · [Street View audit](reports/recall_and_streetview_audit_breakthrough.md) · [App guide](app/README.md)

**Only 1.3% of Bangkok's mapped sidewalks are confirmed wheelchair-ready.** This project audits ~2,940 km of footpaths, ~20,200 street crossings, and ~2,600 stairways across all 50 Bangkok districts (~1,570 km²), plus a finer-grained pilot in Khwaeng Lumphini (~3.4 km²). Using OpenStreetMap data, Street View spot checks, and step-free pedestrian routing, it highlights which districts are easiest to navigate, where missing map records hide barriers, and how a single stairway can turn a short crossing into a long detour.

> **Coming soon:** Currently live with OpenStreetMap data for all 50 districts (+ Lumphini pilot) and 2 Chinatown Street View checks. Still missing and queued next: **Traffy Fondue city complaints** (`0` downloaded), **180-point Street View accuracy check** (`0/180` in `experiments/validation_sample_template.csv`), and **Mapillary street photos + computer vision models** (`0` photos, `0` labeled, `0` trained models) to fill Bangkok's ~98–99% OSM width, curb-ramp, and tactile-paving tag gap.

<p align="center">
  <img src="reports/figures/bangkok_50_districts_choropleth.png" alt="Bangkok 50-district accessibility and map detail overview" width="49%" />
  <img src="reports/figures/bangkok_district_rankings_chart.png" alt="Bangkok 50-district accessibility rankings" width="49%" />
</p>

---

## Key findings

- **Citywide average score:** **53 / 100** (median **51**, range **33–75**). No Bangkok district exceeds 75 yet.
- **Wheelchair-ready footpaths:** Only **~38 km** (**1.3%** of **~2,940 km** mapped) have verified width, smooth paving, and step-free crossings. **~520 km** of bike and shared lanes are scored separately so cycling paint does not inflate wheelchair scores.
- **Highest vs. lowest districts:** **Samphanthawong (75)**, **Phra Nakhon (75)**, and **Pathum Wan (72)** lead; **Nong Chok (33)**, **Lat Phrao (37)**, and **Wang Thonglang (40)** rank lowest.
- **Stair barriers and real-world detours:** **~2,600** stairways (~31 km) break step-free routes—forcing detours up to **14x longer** (for example, Chidlom Skywalk: **26 m** on foot vs. **370 m** step-free) or leaving no step-free crossing at all (Rama IV footbridge overpass).
- **What street maps miss:** **~98%** of footpaths lack width records and **~100%** of crossings lack curb-ramp tags in OpenStreetMap. Missing details are kept as `"unknown"` rather than guessed.

---

## How it works

- **Data and spatial checks (`src/data/`, `src/geospatial/`):** Pulls Bangkok roads, footpaths, crossings, stairs, and barriers from OpenStreetMap, then matches parallel sidewalks to nearby arterial roads in UTM Zone 47N (`EPSG:32647`) while keeping untagged features explicitly marked `"unknown"`.
- **Scoring (`src/accessibility/`):** Scores each district from 0 to 100 across five weighted factors—step-free network continuity (25%), crossing safety (20%), stair and obstacle freedom (20%), verified wheelchair paths (20%), and sidewalk coverage (15%)—checking widths against Thailand's 1.5 m minimum guideline while scoring cycling lanes in a separate index.
- **Routing and street-level checks (`src/network/`, `src/computer_vision/`):** Compares standard walking routes against strict step-free wheelchair routes across a 40,186-node pedestrian graph, and folds in Street View field checks along Yaowaphanit Road and Song Wat Road in Chinatown.
- **Interactive map (`app/`):** Packages all 50 districts, overlays, and seven real-world trip comparisons into a static web app hosted on GitHub Pages, with an optional local Python server (`app/server.py`) for live click-anywhere A→B routing.

---

## Tech stack and data sources

- **Data pipeline & routing:** Python (`geopandas`, `shapely`, `networkx`, `scikit-learn`, `pandas`, `matplotlib`, `folium`)
- **Frontend & hosting:** Vanilla HTML, CSS, and JavaScript, **Leaflet 1.9.4**, **Esri World Light Gray Canvas** (plus Dark Gray, Satellite, and Street Detail layers), and **GitHub Pages** via `.github/workflows/deploy-pages.yml`
- **Map data attribution:** © **OpenStreetMap contributors**, licensed under the **Open Database License (ODbL)**
- **Accessibility standard:** Thailand **Ministerial Regulation B.E. 2548 (2005) & B.E. 2564 (2021)** (1.50 m minimum clear sidewalk width, lowered curb ramps, tactile paving, smooth surfaces)

---

## Project structure

```text
bangkok-sidewalk-accessibility/
├── .github/workflows/
│   └── deploy-pages.yml                      # Builds and deploys the static site to GitHub Pages
├── app/
│   ├── web/                                  # Modular HTML, CSS, and JS source for the web app
│   ├── bangkok_accessibility_dashboard.html  # Compiled standalone 50-district web app
│   ├── build_dashboard.py                    # Builds the HTML bundle and lazy footpath layer
│   ├── data/walkable_footways.js             # Lazy-loaded citywide unmapped footpath vectors
│   ├── server.py                             # Local server with live /api/route and /api/districts
│   └── README.md
├── configs/config.yaml                       # Study area and pipeline settings
├── data/                                     # Raw Overpass JSONs and processed GeoJSON layers
├── experiments/                              # District scores, routing outputs, summaries, and audit template
├── notebooks/                                # Exploratory, CV, geospatial, scoring, and error notebooks
├── reports/                                  # Methodology docs, empirical results, error analysis, and figures
├── scripts/
│   ├── run_bangkok_pipeline.py               # End-to-end 50-district Bangkok & Lumphini pipeline
│   └── run_osm_extraction.py                 # Lumphini pilot extraction script
├── src/                                      # Data, geospatial, network, scoring, CV, evaluation, and plotting code
└── tests/                                    # Unit, guardrail, and server security tests
```

---

## Running locally

1. **Activate the environment:**
   ```bash
   source .venv/bin/activate
   ```

2. **Run the pipeline (from cached data or full download):**
   ```bash
   # Fast rebuild from cached GeoJSON layers (~15–30 seconds)
   python scripts/run_bangkok_pipeline.py --skip-download --skip-ingest

   # Rebuild from cached raw Overpass JSON
   python scripts/run_bangkok_pipeline.py --skip-download

   # Full download and rebuild from Overpass API
   python scripts/run_bangkok_pipeline.py
   ```

3. **Rebuild only the web app from cached outputs:**
   ```bash
   python app/build_dashboard.py
   ```

4. **Start the local server (includes live A→B routing):**
   ```bash
   python app/server.py --port 8080
   # Open http://127.0.0.1:8080/
   ```

5. **Run tests:**
   ```bash
   pytest tests/ -v
   ```
