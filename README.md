# Bangkok Sidewalk Accessibility Intelligence

A citywide pedestrian and wheeled accessibility mapping, network routing, and intelligence platform covering **all 50 administrative districts (Khet) of Bangkok, Thailand** (`1,567.39 km²`) alongside the **Khwaeng Lumphini** high-resolution pilot area (`3.39 km²`).

> **Key Reports & App:** [Empirical Results (50 Districts)](reports/results/model_results.md) • [Error Analysis & Guardrails](reports/error_analysis/error_analysis.md) • [Street View Audit Discovery](reports/recall_and_streetview_audit_breakthrough.md) • [Interactive Web App Guide](app/README.md)

<p align="center">
  <img src="reports/figures/bangkok_50_districts_choropleth.png" alt="Bangkok 50-District Wheelchair Accessibility and Data Confidence Maps" width="49%" />
  <img src="reports/figures/bangkok_district_rankings_chart.png" alt="Bangkok 50-District Accessibility Rankings" width="49%" />
</p>

---

## Key Capabilities & System Architecture

1. **Bangkok-Wide 50-District & Lumphini OSM Extraction (`src/data/download.py`)**
   * Resumable, partitioned Overpass QL client with automatic multi-mirror failover (`overpass-api.de`, `kumi.systems`, `mail.ru`).
   * Extracts all 50 Bangkok administrative district polygons (`admin_level=6`, relation `92277`), `19,864` footway/cycleway segments (`2,940.72 km`), `20,216` pedestrian crossings, `2,611` stair barriers (`31.37 km`), `9,367` curb/tactile/barrier nodes, and `12,718` road segments (`3,285.50 km`).
2. **Evidence-Aware Normalization, Recall Lift & Spatial Inference (`src/data/ingest.py`, `src/accessibility/rules.py`)**
   * Strictly enforces **"Explicit Unknowns"**: missing OSM tags remain `"unknown"` and are never assumed negative or compliant.
   * **Spatial Sidewalk Inference**: Uses UTM Zone 47N (`EPSG:32647`) hierarchy-buffered spatial intersections (`15m–24m`), junction bearing alignment (`≤45°`, relaxed to `≤75°` at corners), and shared flush street inference (`pedestrian_mall`, `living_street`) to achieve a **2.62x citywide coverage lift** (`3,039` explicit road tags $\to$ `7,951` confirmed segments, `62.52%` overall; **3.26x lift** on exhaustively queried arterial roads from `19.10%` $\to$ `62.25%`).
   * **Locality-Guarded Node-to-Edge Curb Propagation & Width Regulation**: Spatially snaps lowered/flush curb cuts (`kerb=lowered|flush|no`, `ramp=yes`) and field audits into parent ways with a `300 m` / `250 m` ramp-density locality guard (blocking bare `zebra`/`traffic_signals` crossings from certifying multi-kilometer polylines) and enforces Thailand's `< 1.50 m` minimum width barrier (`94` narrow walkways flagged). Verified wheelchair corridors total **38.30 km** (`14.05 km` explicit OSM + `16.60 km` regulatory width/surface + `7.22 km` verified local curb propagation + `0.44 km` Street View field audits).
   * **Strict Wheelchair vs. Bicycle Separation**: Separates `verified_wheelchair` (`38.30 km`) from `bicycle_shared_evidence` (`521.05 km` across `1,674` segments, including `197.70 km` of dedicated `cycleway` lanes). Dedicated `cycleway` corridors and `ramp:bicycle=yes` stair channels are excluded from `G_wheelchair`, bicycle lanes receive no wheelchair routing discount, and cycling infrastructure is evaluated independently in the **Bicycle Mobility Score**.
3. **Verified Field Audits & Offline CV Tooling (`src/computer_vision/`)**
   * Integrates 2 empirical Google Street View field-audit corridor overrides in Samphanthawong Chinatown (**Thanon Yaowaphanit** `osm_way_164560254` and **Song Wat Road**, matched strictly by verified OSM `feature_id`) alongside modular segmentation/obstacle-detection utilities (`preprocess.py`, `detect.py`, `segment.py`, `evaluate.py`) and an opt-in prototype CV catalog (`enable_prototype_cv=False` in production until real Mapillary/Street View imagery is ingested).
4. **Topological Pedestrian Graph & Wheelchair Routing (`src/network/`)**
   * Splits OSM ways at all shared intermediate junctions in metric `EPSG:32647` (`40,186` nodes and `42,978` edges citywide; `856` nodes and `956` edges in Lumphini).
   * Compares standard ambulatory shortest paths (which may traverse overpass stairs) against strict barrier-free wheelchair paths (`G_wheelchair`), quantifying stair/cycleway/narrow-walkway fragmentation (`+1,080` disconnected components citywide) and detour ratios (`1.0x` on shared parkways up to `14.40x` around un-ramped overpass stairs, while flagging disconnected footbridges like `OD_05` as wheelchair-unreachable).
5. **Dual-Stream 50-District Scoring, Confidence & Empirical Validation (`src/accessibility/`, `src/evaluation/validation.py`)**
   * Evaluates segments against Thailand's **Ministerial Regulation B.E. 2548 (2005) & B.E. 2564 (2021)** (`1.50 m` minimum unobstructed width, `2.00 m` preferred width).
   * Computes a bike-isolated **Wheelchair Accessibility Score (`0–100`)** across 5 de-confounded sub-indices (`Coverage 15%`, `Continuity 25%`, `Crossings 20%`, `Barrier-Free 20%`, `Verified Wheelchair 20%`, citywide mean `52.52`), a separated **Bicycle Mobility Score (`0–100`)** (mean `32.05`), a **Data Completeness Confidence Score (`0–100`)** with 2D quadrant labels, and an unlabeled 180-point district-stratified Street View validation sheet (`experiments/validation_sample_template.csv`).
6. **Interactive Analytics Platform & Cartography (`app/`, `src/geospatial/maps.py`, `src/visualization/`)**
   * Hardened interactive web dashboard (`app/bangkok_accessibility_dashboard.html` at ~`1.76 MB` with lazy-loaded `app/data/walkable_footways.js`) and threaded HTTP server (`app/server.py`) with static asset allowlisting, `/api/districts`, live click-anywhere A$\to$B `/api/route`, 50-district search/filtering, and dual Wheelchair vs. Bicycle inspection.

---

## Repository Structure

```text
bangkok-sidewalk-accessibility/
├── app/
│   ├── bangkok_accessibility_dashboard.html  # Standalone 50-district interactive web application
│   ├── build_dashboard.py                    # Hardened HTML/JS/Leaflet/Chart.js dashboard builder
│   ├── data/walkable_footways.js             # Lazy-loaded walkable footway GeoJSON bundle
│   ├── server.py                             # Local HTTP server, asset allowlist & live /api/route, /api/districts APIs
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
├── notebooks/
│   ├── 01_data_discovery.ipynb               # Lumphini & Bangkok dataset discovery
│   ├── 02_dataset_exploration.ipynb          # 50-district infrastructure distributions
│   ├── 03_image_annotation.ipynb             # Street-level obstacle & curb-ramp taxonomy
│   ├── 04_computer_vision_baseline.ipynb     # Segmentation width & obstacle detection evaluation
│   ├── 05_geospatial_features.ipynb          # UTM Zone 47N spatial join & density engineering
│   ├── 06_accessibility_scoring.ipynb        # 50-district scoring & confidence index analysis
│   ├── 07_pedestrian_network.ipynb           # Graph continuity & wheelchair detour routing
│   └── 08_error_analysis.ipynb               # Scientific honesty & unknown-gap error analysis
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
└── tests/                                    # 47 unit, guardrail & security tests across 6 suites (incl. test_scientific_guardrails.py)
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

### 3. Launch the Interactive Analytics Platform
Run the local server for the full experience (lazy-loaded Walkable Footways layer and live click-to-route `A -> B` over `/api/route`; opening `app/bangkok_accessibility_dashboard.html` directly via `file://` provides a limited static preview only — see [app/README.md](app/README.md)):
```bash
python app/server.py --port 8080
# Open http://127.0.0.1:8080/
```

### 4. Run Automated Tests
```bash
pytest tests/ -v
```
