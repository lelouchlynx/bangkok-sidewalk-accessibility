# Bangkok Sidewalk Accessibility Intelligence

**[Live Interactive Dashboard](https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/)** • [Interactive App Guide](app/README.md) • [Empirical Results (50 Districts)](reports/results/model_results.md) • [Error Analysis & Guardrails](reports/error_analysis/error_analysis.md) • [Street View Audit Discovery](reports/recall_and_streetview_audit_breakthrough.md)

**Only 1.3% of Bangkok's mapped sidewalks are confirmed wheelchair-ready.** This project audits ~2,940 km of footpaths, ~20,200 crossings, and ~2,600 stairways across all **50 administrative districts (Khet) of Bangkok** (~1,570 km²) plus a high-resolution Khwaeng Lumphini pilot area (~3.4 km²). It combines an evidence-aware OpenStreetMap pipeline, street-level field audits, and pedestrian network routing to show where sidewalks work, where missing map records hide gaps, and how un-ramped stairways force long wheelchair detours.

<p align="center">
  <img src="reports/figures/bangkok_50_districts_choropleth.png" alt="Bangkok 50-District Wheelchair Accessibility and Map Detail Maps" width="49%" />
  <img src="reports/figures/bangkok_district_rankings_chart.png" alt="Bangkok 50-District Accessibility Rankings" width="49%" />
</p>

<!-- Optional social preview: saving a browser hero screenshot at reports/figures/bangkok_portfolio_hero.png will automatically publish _site/og-preview.png via .github/workflows/deploy-pages.yml. -->

---

## Key Findings (50 Districts)

- **Citywide Average Score:** **53 / 100** (median **51**, range **33–75**). No district exceeds 75 yet.
- **Confirmed Wheelchair-Ready Paths:** **~38 km** (**1.3%** of **~2,940 km** of mapped footpaths) have verified width, smooth surfaces, and step-free crossings. **~520 km** of bike & shared lanes are scored separately so cycling paint never inflates wheelchair scores.
- **Top vs. Bottom Districts:** **Samphanthawong (75)** and **Phra Nakhon (75)** lead; **Nong Chok (33)**, **Lat Phrao (37)**, and **Wang Thonglang (40)** rank lowest.
- **Stair Barriers & Real-World Detours:** **~2,600** stairways (~31 km) break step-free continuity, forcing up to **14x longer** wheelchair detours (e.g., Chidlom Skywalk: **26 m** on foot vs. **370 m** step-free; Rama IV Footbridge Overpass: **14 m** on foot vs. wheelchair-blocked).
- **What Maps Miss:** **~98%** of footpaths lack width records and **~100%** of crossings lack curb-ramp tags in OpenStreetMap. Missing records are kept strictly as `"unknown"`—never assumed pass or fail.

---

## Tech Stack & Data Sources

- **Geospatial & Network Pipeline:** Python (`geopandas`, `shapely`, `networkx`, `scikit-learn`, `pandas`, `matplotlib`, `folium`) in UTM Zone 47N (`EPSG:32647`).
- **Interactive Frontend:** Vanilla HTML/CSS/JS + **Leaflet 1.9.4** + **Esri World Light Gray Canvas** (watermark-free, no API key required) with Dark Gray, Satellite, and Street Detail layers.
- **Static Hosting & CI:** GitHub Actions (`.github/workflows/deploy-pages.yml`) deploying to **GitHub Pages**.
- **Data Attribution:** Map infrastructure © **OpenStreetMap contributors**, licensed under the **Open Database License (ODbL)**.
- **Accessibility Standard:** Geometry and obstacle rules reference Thailand's **Ministerial Regulation B.E. 2548 (2005) & B.E. 2564 (2021)** (`1.50 m` minimum unobstructed sidewalk width, lowered curb ramps, tactile paving, smooth non-slip surfaces).

---

## Static Hosting vs. Local Server Trade-Off

| Mode | What Works | Trade-Off |
| :--- | :--- | :--- |
| **GitHub Pages (Live Site, Free 24/7)** | Full 50-district choropleth, search/tier filters, district scorecards, lazy-loaded footpaths (`app/data/walkable_footways.js`), and **7 precomputed real-world trip comparisons**. | Static hosting has no Python backend, so arbitrary click-anywhere live A→B routing is disabled (zero console errors). *Note: If the repository stays private on a free GitHub plan, deploy the `_site/` bundle on Cloudflare Pages or Vercel instead.* |
| **Local Server (`python app/server.py`)** | Everything on the static site **plus** live click-anywhere **A→B wheelchair vs. on-foot routing** (`/api/route`) over the 40,186-node NetworkX graph and `/api/districts`. | Requires running the Python backend locally. |

---

## Key Capabilities & System Architecture

1. **Bangkok-Wide 50-District & Lumphini OSM Extraction (`src/data/download.py`)**
   * Resumable, partitioned Overpass QL client with automatic multi-mirror failover (`overpass-api.de`, `kumi.systems`, `mail.ru`).
   * Extracts all 50 Bangkok administrative district polygons (`admin_level=6`, relation `92277`), `19,864` footway/cycleway segments (`2,940.72 km`), `20,216` pedestrian crossings, `2,611` stair barriers (`31.37 km`), `9,367` curb/tactile/barrier nodes, and `12,718` road segments (`3,285.50 km`).
2. **Evidence-Aware Normalization, Recall Lift & Spatial Inference (`src/data/ingest.py`, `src/accessibility/rules.py`)**
   * Strictly enforces **"Explicit Unknowns"**: missing OSM tags remain `"unknown"` and are never assumed negative or compliant.
   * **Spatial Sidewalk Inference**: Uses UTM Zone 47N (`EPSG:32647`) hierarchy-buffered spatial intersections (`15m–24m`), junction bearing alignment (`≤45°`, relaxed to `≤75°` at corners), and shared flush street inference (`pedestrian_mall`, `living_street`) to achieve a **2.62x citywide coverage lift** (`3,039` explicit road tags $\to$ `7,951` confirmed segments, `62.52%` overall; **3.26x lift** on exhaustively queried arterial roads from `19.10%` $\to$ `62.25%`).
   * **Locality-Guarded Node-to-Edge Curb Propagation & Width Regulation**: Spatially snaps lowered/flush curb cuts (`kerb=lowered|flush|no`, `ramp=yes`) and field audits into parent ways with a `300 m` / `250 m` ramp-density locality guard and enforces Thailand's `< 1.50 m` minimum width barrier (`94` narrow walkways flagged). Verified wheelchair corridors total **38.30 km** (`14.05 km` explicit OSM + `16.60 km` regulatory width/surface + `7.22 km` verified local curb propagation + `0.44 km` Street View field audits).
   * **Strict Wheelchair vs. Bicycle Separation**: Separates `verified_wheelchair` (`38.30 km`) from `bicycle_shared_evidence` (`521.05 km` across `1,674` segments, including `197.70 km` of dedicated `cycleway` lanes). Dedicated `cycleway` corridors and `ramp:bicycle=yes` stair channels are excluded from `G_wheelchair` and evaluated independently in the **Bicycle Mobility Score**.
3. **Verified Field Audits & Offline CV Tooling (`src/computer_vision/`)**
   * Integrates 2 empirical Google Street View field-audit corridor overrides in Samphanthawong Chinatown (**Thanon Yaowaphanit** `osm_way_164560254` and **Song Wat Road**, matched strictly by verified OSM `feature_id`) alongside modular segmentation/obstacle-detection utilities (`preprocess.py`, `detect.py`, `segment.py`, `evaluate.py`).
4. **Topological Pedestrian Graph & Wheelchair Routing (`src/network/`)**
   * Splits OSM ways at all shared intermediate junctions in metric `EPSG:32647` (`40,186` nodes and `42,978` edges citywide; `856` nodes and `956` edges in Lumphini).
   * Compares standard on-foot shortest paths against strict barrier-free wheelchair paths (`G_wheelchair`), quantifying stair/cycleway/narrow-walkway fragmentation and detour ratios (`1.0x` on shared parkways up to `14.40x` around un-ramped overpass stairs, while flagging disconnected footbridges like Rama IV Overpass as wheelchair-unreachable).
5. **Dual-Stream 50-District Scoring, Confidence & Empirical Validation (`src/accessibility/`, `src/evaluation/validation.py`)**
   * Computes a bike-isolated **Wheelchair Accessibility Score (`0–100`)** across 5 de-confounded sub-indices (`Coverage 15%`, `Continuity 25%`, `Crossings 20%`, `Barrier-Free 20%`, `Verified Wheelchair 20%`), a separated **Bicycle Mobility Score (`0–100`)**, a **Map Detail / Data Completeness Score (`0–100`)**, and a 180-point district-stratified Street View validation sheet (`experiments/validation_sample_template.csv`).
6. **Interactive Analytics Platform & CI Deployment (`app/`, `.github/workflows/deploy-pages.yml`)**
   * Modular frontend source in `app/web/` (`index.html`, `styles.css`, `app.js`) compiled by `app/build_dashboard.py` into `app/bangkok_accessibility_dashboard.html` with lazy-loaded `app/data/walkable_footways.js`, automated GitHub Pages deployment, and local threaded HTTP server (`app/server.py`) with static asset allowlisting and live `/api/route`.

---

## Repository Structure

```text
bangkok-sidewalk-accessibility/
├── .github/workflows/
│   └── deploy-pages.yml                      # GitHub Pages CI workflow staging _site/
├── app/
│   ├── web/
│   │   ├── index.html                        # Modular editorial dashboard HTML template
│   │   ├── styles.css                        # Light editorial + mapcn-style CSS
│   │   └── app.js                            # Map, filter, scorecard & trip logic
│   ├── bangkok_accessibility_dashboard.html  # Standalone 50-district interactive web application
│   ├── build_dashboard.py                    # Inlines app/web/* + GeoJSONs into standalone bundle
│   ├── data/walkable_footways.js             # Lazy-loaded walkable footway GeoJSON bundle
│   ├── server.py                             # Local HTTP server, asset allowlist & live /api/route
│   └── README.md
├── configs/
│   └── config.yaml                           # Declarative configuration (Lumphini + 50 Bangkok districts)
├── data/
│   ├── raw/osm/                              # Raw Lumphini & 50-district Bangkok Overpass JSON payloads
│   └── processed/osm/                        # Normalized GeoJSON layers (Lumphini + bangkok/ 50 districts)
├── experiments/
│   ├── results.csv                           # Complete 50-district scored table & sub-scores
│   ├── od_routing_results.csv                # Benchmark ambulatory vs. wheelchair OD routing metrics
│   ├── bangkok_evaluation_summary.json       # Citywide evaluation & spatial inference lift summary
│   ├── bangkok_error_audit.json              # Missingness, bike-vs-wheelchair divergence & error audit
│   └── validation_sample_template.csv        # 180-point district-stratified Street View audit template
├── notebooks/                                # Discovery, exploration, CV, geospatial, scoring & network notebooks
├── reports/
│   ├── datasets/                             # data_sources.md & data_dictionary.md
│   ├── methodology/                          # project_definition.md, accessibility_definition.md, phase2_osm_baseline.md
│   ├── results.md                            # Executive results summary & artifact index
│   ├── results/model_results.md              # Full 50-district empirical findings & rankings
│   ├── error_analysis/error_analysis.md      # Data gaps, bike-vs-wheelchair divergence & failure modes
│   ├── recall_and_streetview_audit_breakthrough.md  # Chinatown Street View field audit & guardrail analysis
│   └── figures/                              # Interactive HTML maps & 200 DPI publication PNG figures
├── scripts/
│   ├── run_bangkok_pipeline.py               # Master end-to-end 50-district Bangkok & Lumphini CLI
│   └── run_osm_extraction.py                 # Phase 2 Lumphini pilot extraction CLI
├── src/
│   ├── data/                                 # download.py, ingest.py, validate.py
│   ├── geospatial/                           # load.py, spatial_join.py, features.py, maps.py
│   ├── network/                              # build_graph.py, analyze.py, routing.py
│   ├── accessibility/                        # rules.py, aggregate.py, score.py
│   ├── computer_vision/                      # preprocess.py, detect.py, segment.py, evaluate.py, fusion.py
│   ├── evaluation/                           # metrics.py, error_analysis.py, validation.py
│   └── visualization/                        # accessibility_map.py, plots.py
└── tests/                                    # 47 unit, guardrail & security tests across 6 suites
```

---

## How to Run

### 1. Activate Environment
```bash
source .venv/bin/activate
```

### 2. Run the Full 50-District Bangkok & Lumphini Pipeline
```bash
# Use cached processed GeoJSON layers (ultra-fast, ~15-30 seconds):
python scripts/run_bangkok_pipeline.py --skip-download --skip-ingest

# Or run with full spatial propagation from cached raw Overpass JSON:
python scripts/run_bangkok_pipeline.py --skip-download

# Or run complete end-to-end extraction from live Overpass API:
python scripts/run_bangkok_pipeline.py
```

### 3. Rebuild the Dashboard Only (from Cached Outputs)
```bash
.venv/bin/python app/build_dashboard.py
```

### 4. Launch the Interactive Analytics Platform Locally
```bash
python app/server.py --port 8080
# Open http://127.0.0.1:8080/
```

### 5. Run Automated Tests
```bash
pytest tests/ -v
```
