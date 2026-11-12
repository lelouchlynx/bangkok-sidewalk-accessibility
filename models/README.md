# Models & Scoring Artifacts

This directory stores trained computer vision checkpoints (`.pt`, `.pkl`, `.joblib`, ignored by Git per `.gitignore`) and documents the rule-based & spatial-inference models used in the Bangkok Sidewalk Accessibility Intelligence platform:

1. **Spatial Sidewalk Presence Inference Model (`src/data/ingest.py` — `infer_road_sidewalk_presence`)**:
   * Projects road centerlines and dedicated footways to `EPSG:32647` (UTM Zone 47N).
   * Applies hierarchy-aware metric buffers (`18m` primary/secondary, `15m` tertiary, `12m` residential/service) and orientation bearing alignment (`≤45°`) to infer road sidewalk presence (`2.37x` citywide coverage lift across 12,718 Bangkok road segments).
2. **Multi-Criteria District Accessibility & Confidence Scoring Model (`src/accessibility/score.py`)**:
   * Combines 5 sub-indices (`Coverage 30%`, `Continuity 25%`, `Crossings 20%`, `Barrier-Free 15%`, `Wheeled/Bike Support 10%`) alongside an orthogonal `data_confidence_score` (`0–100`).
3. **Computer Vision Sidewalk Width & Obstacle Modules (`src/computer_vision/`)**:
   * Perspective horizon-band segmentation mask width estimator (`segment.py`) and obstacle obstruction detector (`detect.py`) calibrated to Thailand's `1.50m` minimum unobstructed width regulation (Ministerial Regulation B.E. 2548 & B.E. 2564).
