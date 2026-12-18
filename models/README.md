# Models & Scoring Artifacts

This directory is reserved for trained computer vision checkpoints (`.pt`, `.pkl`, `.joblib`, ignored by Git per `.gitignore`; none are bundled yet) and documents the deterministic geospatial & scoring models used in the Bangkok Sidewalk Accessibility Intelligence platform:

1. **Spatial Sidewalk Presence Inference Model (`src/data/ingest.py` — `infer_road_sidewalk_presence`)**:
   * Projects road centerlines and dedicated footways to `EPSG:32647` (UTM Zone 47N).
   * Applies hierarchy-aware metric buffers (`24m` primary/secondary, `18m` tertiary, `15m` residential/service with `relax_junction_alignment=True`), junction bearing alignment (`≤45°`, relaxed to `≤75°` at corners), and shared flush street detection to infer road sidewalk presence (`2.62x` lift across `12,718` road segments; `3.26x` lift across exhaustively queried arterials).
2. **Dual-Stream 50-District Accessibility & Confidence Scorer (`src/accessibility/score.py`)**:
   * Strictly separates **Wheelchair Accessibility Score** (`Coverage 15%`, `Continuity 25%`, `Crossings 20%`, `Barrier-Free 20%`, `Verified Wheelchair 20%`; zero bicycle inputs) from **Bicycle Mobility Score** (`0–100`) and evaluates **Data Confidence (`0–100`)** + 2D district quadrants.
3. **Verified Field Audits & Offline Computer Vision Utilities (`src/computer_vision/`)**:
   * Integrates 2 empirical Samphanthawong Street View field audits (**Thanon Yaowaphanit** and **Song Wat Road**, matched strictly by verified OSM `feature_id`), while perspective horizon-band segmentation mask width estimation (`segment.py`), obstacle detection (`detect.py`), and the opt-in prototype CV catalog (`fusion.py`, `enable_prototype_cv=False` in production) remain ready for batch Mapillary/Street View imagery inference.
