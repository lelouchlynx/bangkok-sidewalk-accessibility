# Bangkok Sidewalk Accessibility Intelligence

A data-driven pedestrian accessibility mapping and measurement system combining OpenStreetMap (OSM) topologies, computer vision on street-level imagery, and pedestrian network analysis for Bangkok, Thailand.

---

## Phase 2 MVP: Lumphini Pilot Pipeline

Phase 2 focuses on an achievable, verifiable Minimum Viable Product (MVP) centered on **Khwaeng Lumphini (Pathum Wan District, Bangkok)** to establish the foundational pedestrian network before fusing street-level imagery.

### System Workflow
```text
Lumphini Study Area (OSM Rel 3320984)
            │
            ▼
 Overpass QL Extraction Pipeline (src/data/download.py)
            │
            ▼
 Raw GeoJSON Ingestion & Normalization (src/data/ingest.py)
            │
            ├──► Dedicated Footways (lumphini_footways.geojson)
            ├──► Stairs & Barriers (lumphini_stairs.geojson)
            ├──► Crossings (lumphini_crossings.geojson)
            ├──► Road Sidewalk Attributes (lumphini_roads_sidewalk_attributes.geojson)
            └──► Combined Pedestrian Network (lumphini_pedestrian_network_combined.geojson)
            │
            ▼
 Cartographic Visualization (src/visualization/accessibility_map.py)
            ├──► Interactive Web Map (reports/figures/lumphini_pedestrian_network_map.html)
            └──► Publication Static Map (reports/figures/lumphini_pedestrian_network_map.png)
```

---

## Files Created & Architecture

### 1. Configuration & Orchestration
* **[`configs/config.yaml`](configs/config.yaml)**
  * **Role:** Central declarative configuration for Phase 2.
  * **Details:** Defines the study area boundary coordinates, OSM relation ID (`3320984`), Overpass endpoints with failover retry policies, national accessibility standards (e.g., 1.50m minimum unobstructed width per Ministerial Regulation B.E. 2548/2564), and output paths.
* **[`scripts/run_osm_extraction.py`](scripts/run_osm_extraction.py)**
  * **Role:** Reproducible end-to-end command-line interface (CLI).
  * **How it works:** Sequentially executes data download, GeoJSON ingestion/normalization, map generation, and outputs a formatted statistical audit table. Supports `--skip-download` to rapidly reprocess local cached data.

### 2. Core Source Code (`src/`)
* **[`src/data/download.py`](src/data/download.py)**
  * **Role:** Overpass API extraction client.
  * **How it works:** Implements a resilient client with automatic failover across multiple Overpass mirrors (`overpass-api.de`, `kumi.systems`, `mail.ru`) and exponential backoff. Queries the administrative boundary polygon and pedestrian features (`highway=footway`, `pedestrian`, `steps`, `crossing`, and roads), saving raw JSON with an audit metadata envelope.
* **[`src/data/ingest.py`](src/data/ingest.py)**
  * **Role:** Raw data normalization and feature classification.
  * **How it works:** Reconstructs geographic geometries (`LineString`, `Point`, `Polygon`) using Shapely and GeoPandas. Partitions raw features into distinct accessibility layers, enforces numeric parsing (e.g., width, steps), and strictly assigns `'unknown'` to unmapped or missing attributes to avoid false negative assumptions.
* **[`src/visualization/accessibility_map.py`](src/visualization/accessibility_map.py)**
  * **Role:** Dual-format cartographic rendering.
  * **How it works:**
    1. **Interactive HTML Map:** Generates a Leaflet/Folium web map utilizing CDN-hosted **CartoDB Positron** and **Esri WorldStreetMap** basemaps (avoiding 403 access restrictions from local `file://` contexts), featuring custom floating legends, layer toggles, and popups.
    2. **Static Publication Map:** Renders a publication-ready 200 DPI Matplotlib figure with UTM metric coordinate frames, dedicated layer styling, and custom legends.
* **[`src/geospatial/load.py`](src/geospatial/load.py)**
  * **Role:** Geospatial loader and projection utility.
  * **How it works:** Loads generated GeoJSON layers into GeoDataFrames with automated on-the-fly reprojection between WGS 84 (`EPSG:4326`) and Bangkok's UTM metric projection (`EPSG:32647` / UTM Zone 47N).

### 3. Data Outputs
* **`data/raw/osm/`**
  * `lumphini_boundary_raw.json`: Raw Overpass relation payload with query metadata.
  * `lumphini_pedestrian_network_raw.json`: 1,823 raw OSM pedestrian, transit, and road elements.
* **`data/processed/osm/`**
  * `lumphini_boundary.geojson`: Validated administrative subdistrict polygon.
  * `lumphini_footways.geojson`: 428 dedicated sidewalk, pedestrian plaza, and park path segments (42.62 km).
  * `lumphini_crossings.geojson`: 232 pedestrian crossings (signalized, zebra, and marked).
  * `lumphini_stairs.geojson`: 57 stair and step segments cataloged as physical network barriers.
  * `lumphini_roads_sidewalk_attributes.geojson`: 936 road segments with inferred sidewalk status (`yes`, `no`, `unknown`).
  * `lumphini_pedestrian_network_combined.geojson`: 523 connected walkable line features for network routing.

### 4. Visualizations (`reports/figures/`)
* **[`reports/figures/lumphini_pedestrian_network_map.html`](reports/figures/lumphini_pedestrian_network_map.html)**: Interactive web map with layer filters, responsive legend, and inspection popups.
* **[`reports/figures/lumphini_pedestrian_network_map.png`](reports/figures/lumphini_pedestrian_network_map.png)**: Publication-grade static overview map.

### 5. Documentation & Research Reports (`reports/`)
* **[`reports/datasets/data_sources.md`](reports/datasets/data_sources.md)**: Exhaustive reproducibility audit covering source organization, endpoints, access timestamps, licensing (ODbL 1.0), and limitations.
* **[`reports/datasets/data_dictionary.md`](reports/datasets/data_dictionary.md)**: Column-by-column attribute reference for all GeoJSON layers.
* **[`reports/methodology/phase2_osm_baseline.md`](reports/methodology/phase2_osm_baseline.md)**: Comprehensive empirical findings report detailing the Lumphini baseline analysis.
* **[`notebooks/01_data_discovery.ipynb`](notebooks/01_data_discovery.ipynb)**: Executable Jupyter Notebook demonstrating dataset inspection, statistical metrics, and visual rendering.

### 6. Testing & Environment
* **[`tests/test_data.py`](tests/test_data.py)**: Unit tests for data ingestion, string parsing, and GeoJSON output validity.
* **[`tests/test_geospatial.py`](tests/test_geospatial.py)**: Unit tests for topological validity, UTM projection, and metric distance computations.
* **[`pyproject.toml`](pyproject.toml)** & **[`requirements.txt`](requirements.txt)**: Python package configuration, dependencies, and pytest options.

---

## How to Run

### 1. Activate Environment
```bash
source .venv/bin/activate
```

### 2. Run OSM Extraction Pipeline
```bash
# Run full download from Overpass API, parse GeoJSON, generate maps, and print audit:
python scripts/run_osm_extraction.py

# Or reprocess existing raw data without re-downloading:
python scripts/run_osm_extraction.py --skip-download
```

### 3. Run Tests
```bash
pytest tests/
```

### 4. View Interactive Map
Open the generated HTML map in any modern web browser:
```text
file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/reports/figures/lumphini_pedestrian_network_map.html
```

---

## Core Rules & Methodological Guardrails

1. **Explicit Unknowns:** An unmapped sidewalk or width tag is marked as `'unknown'`. Missing OSM data is never treated as proof of absence.
2. **Detection vs. Derived Distinction:** Directly observable targets (stairs, crosswalk markings) remain separated from network-level calculations (continuity, route accessibility).
3. **No Premature Scoring:** Accessibility scores are not arbitrarily fabricated prior to data fusion and validation.
4. **License & Provenance Integrity:** OpenStreetMap data is ingested under the Open Database License (ODbL) 1.0 with complete metadata traceability.
