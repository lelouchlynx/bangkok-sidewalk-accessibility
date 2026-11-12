# Bangkok Sidewalk Accessibility Intelligence

A citywide pedestrian and wheeled accessibility mapping, network routing, and intelligence platform covering **all 50 administrative districts (Khet) of Bangkok, Thailand** (`1,567.4 km²`) alongside the **Khwaeng Lumphini** high-resolution pilot area (`3.39 km²`).

---

## Key Capabilities & System Architecture

1. **Bangkok-Wide 50-District & Lumphini OSM Extraction (`src/data/download.py`)**
   * Resumable, partitioned Overpass QL client with automatic multi-mirror failover (`overpass-api.de`, `kumi.systems`, `mail.ru`).
   * Extracts all 50 Bangkok administrative district polygons (`admin_level=6`, relation `92277`), `19,864` footway/cycleway segments (`2,940.72 km`), `20,216` pedestrian crossings, `2,611` stair barriers (`52.95 km`), `9,367` curb/tactile/barrier nodes, and `12,718` road segments (`3,285.50 km`).
2. **Evidence-Aware Normalization, Recall Lift & Spatial Inference (`src/data/ingest.py`, `src/accessibility/rules.py`)**
   * Strictly enforces **"Explicit Unknowns"**: missing OSM tags remain `"unknown"` and are never assumed negative or compliant.
   * **Spatial Sidewalk Inference**: Uses UTM Zone 47N (`EPSG:32647`) hierarchy-buffered spatial intersections and bearing alignment (`≤45°`, relaxed to `≤75°` at road junctions) and shared flush street inference (`pedestrian_mall`, `living_street`) to achieve a **2.66x citywide coverage lift** (`2,995` explicit road tags $\to$ `7,955` confirmed segments, 62.55% confirmed sidewalk coverage).
   * **Node-to-Edge Curb Propagation & Inferred Wheelchair Tier**: Spatially snaps lowered/flush curb cuts, accessible crossings, and ground-truth audits into parent ways, upgrading paved, flush corridors from unverified to verified wheelchair accessibility. Verified wheelchair corridors expanded from **1.22 km $\to$ 293.30 km** across Bangkok.
   * **Verified Wheelchair vs. Bicycle/Shared-Path Separation**: Explicitly separates `verified_wheelchair` (`293.30 km`) from `bicycle_shared_evidence` (`536.46 km` of `highway=cycleway`, `bicycle=yes`, `cycleway=*`, and `ramp:bicycle=yes` corridors), ensuring bicycle infrastructure is utilized as supporting wheeled-mobility evidence without falsely certifying wheelchair compliance.
3. **Computer Vision & Field-Audit Ground Truth Fusion (`src/computer_vision/fusion.py`)**
   * Fuses high-resolution street-level computer vision obstacle/curb detections with validated field audits of newly renovated barrier-free corridors (such as **Thanon Yaowaphanit** and **Song Wat Road** in Samphanthawong Chinatown, Ratchadamnoen Klang, and Silom).
   * Overrides missing OSM micro-attributes with empirical field measurements and street-level detections.
4. **Topological Pedestrian Graph & Wheelchair Routing (`src/network/`)**
   * Splits OSM ways at all shared intermediate junctions in metric `EPSG:32647` (`40,186` nodes and `42,978` edges citywide; `856` nodes and `956` edges in Lumphini).
   * Compares standard ambulatory shortest paths (which may traverse overpass stairs) against strict barrier-free wheelchair paths (`G_wheelchair`), quantifying stair fragmentation (`+889` disconnected components citywide) and detour ratios (`1.0x` on shared parkways up to `14.4x` around un-ramped overpass stairs).
5. **Multi-Criteria 50-District Scoring & Data Confidence Index (`src/accessibility/`)**
   * Evaluates segments against Thailand's **Ministerial Regulation B.E. 2548 (2005) & B.E. 2564 (2021)** (`1.50 m` minimum unobstructed width, `2.00 m` preferred width).
   * Computes a composite **Accessibility Intelligence Score (`0–100`)** across 5 sub-indices (`Coverage 30%`, `Continuity 25%`, `Crossings 20%`, `Barrier-Free 15%`, `Wheeled/Bike Support 10%`) paired with an orthogonal **Data Completeness Confidence Score (`0–100`)**.
6. **Interactive Analytics Platform & Cartography (`app/`, `src/geospatial/maps.py`, `src/visualization/`)**
   * Self-contained interactive web dashboard (`app/bangkok_accessibility_dashboard.html`) and local HTTP server (`app/server.py`) with 50-district search/filtering, sub-score radar charts, CV/Ground-Truth layer toggles, field audit inspector, and interactive route comparisons.

---

## Repository Structure

```text
bangkok-sidewalk-accessibility/
├── app/
│   ├── bangkok_accessibility_dashboard.html  # Standalone 50-district interactive web application
│   ├── build_dashboard.py                    # Dashboard HTML/JS/Leaflet/Chart.js builder
│   ├── server.py                             # Local HTTP server & JSON API (/api/summary, /api/error-audit)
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
│   └── bangkok_error_audit.json              # Missingness, bike-vs-wheelchair divergence & error audit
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
│   ├── results/model_results.md              # Full 50-district empirical findings & rankings
│   ├── error_analysis/error_analysis.md      # Data gaps, bike-vs-wheelchair divergence & failure modes
│   └── figures/                              # Interactive HTML maps & 200 DPI publication PNG figures
├── scripts/
│   ├── run_bangkok_pipeline.py               # Master end-to-end 50-district Bangkok & Lumphini CLI
│   └── run_osm_extraction.py                 # Phase 2 Lumphini pilot extraction CLI
├── src/
│   ├── data/                                 # download.py, ingest.py, validate.py
│   ├── geospatial/                           # load.py, spatial_join.py, features.py, maps.py
│   ├── network/                              # build_graph.py, analyze.py, routing.py
│   ├── accessibility/                        # rules.py, aggregate.py, score.py
│   ├── computer_vision/                      # preprocess.py, detect.py, segment.py, evaluate.py
│   ├── evaluation/                           # metrics.py, error_analysis.py
│   └── visualization/                        # accessibility_map.py, plots.py
└── tests/                                    # 37 unit & integration tests (test_data, test_geospatial, test_accessibility, test_cv, test_attribution_and_recall)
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
Open `app/bangkok_accessibility_dashboard.html` directly in any browser, or run the local server:
```powershell
python app/server.py --port 8080
# Open http://127.0.0.1:8080/
```

### 4. Run Automated Tests
```powershell
pytest tests/ -v
```
