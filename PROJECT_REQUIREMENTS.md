# Project Requirements & Specification Compliance

**Project:** Bangkok Sidewalk Accessibility Intelligence (`v0.3.0`)

## 1. Functional Requirements
1. **Bangkok-Wide 50-District OSM Extraction (`src/data/download.py`)**: Resumable, partitioned Overpass QL extraction covering all 50 administrative districts (`admin_level=6`, relation `92277`) and the Khwaeng Lumphini pilot (`relation 3320984`).
2. **Multi-Layer Normalization (`src/data/ingest.py`)**: Standardized GeoJSON output for districts/boundaries, footways/cycleways, crossings, stairs, curb/barrier nodes, road sidewalk attributes, and combined routing networks.
3. **Bicycle & Shared-Path Evidence Separation (`src/accessibility/rules.py`)**: Explicit separation between `verified_wheelchair`, `bicycle_shared_evidence`, `walkable_unverified`, and `barrier_stairs`.
4. **Topological Network & Wheelchair Routing (`src/network/`)**: Intermediate-junction graph splitting in `EPSG:32647`, connected-component continuity analysis, and comparative ambulatory vs. wheelchair routing.
5. **50-District Scoring & Confidence Index (`src/accessibility/score.py`)**: 5-component accessibility score (`0–100`) paired with a separate data completeness confidence score (`0–100`).
6. **Interactive Explorer (`app/`)**: Self-contained HTML5/Leaflet Bangkok Sidewalk Accessibility Explorer (`app/bangkok_accessibility_dashboard.html`) with desktop split-pane layout, responsive mobile view, and local HTTP server (`app/server.py`).

## 2. Scientific & Methodological Guardrails
* **Explicit Unknowns:** Unmapped OSM tags are stored as `"unknown"` and never treated as negative evidence.
* **Regulatory Alignment:** Width compliance is evaluated against Thailand's Ministerial Regulation B.E. 2548 & B.E. 2564 (`1.50 m` minimum unobstructed width, `2.00 m` preferred width).
* **Provenance & Licensing:** Full ODbL 1.0 attribution and UTC query timestamps preserved in raw JSON envelopes.
