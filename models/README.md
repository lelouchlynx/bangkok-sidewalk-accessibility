# Models & Scoring Artifacts

This directory stores the trained Bangkok computer vision artifacts (`.pt`, `.onnx`, ignored by Git per `.gitignore` if oversized; metadata tracked in `model_card.json` and `experiments/cv_training_metrics.json`) and documents every modeling component in the pipeline:

## 1. Trained Multi-Task Vision Model (`bangkok_sidewalk_multitask_v1`)
- **Files:** `models/bangkok_sidewalk_multitask_v1.pt` (`8.58 MB`, fp16), `models/bangkok_sidewalk_multitask_v1.onnx` (`16.85 MB`), `models/model_card.json`
- **Architecture:** `timm` `mobilenetv3_large_100` (`feat_dim=1280`) + 8-class multi-label classification head (`BCEWithLogitsLoss`, capped `pos_weight`) + unobstructed width regression head (`SmoothL1Loss`, `Softplus`).
- **Training Data:** `3,951` real geo-tagged Bangkok street/sidewalk photos across **50 / 50 districts** (`2,912` Traffy Fondue before, `897` Traffy Fondue resolved after, `115` KartaView CDN, `27` Panoramax), labeled with Traffy citizen reports + `facebook/mask2former-swin-large-mapillary-vistas-semantic` + `google/siglip-base-patch16-384`.
- **Evaluation Split:** Spatial-tile-grouped (`0.01°` tiles, `638` tiles, **zero spatial leakage**): `train=2,842`, `val=589`, `test=520`.
- **Held-Out Test Metrics (`experiments/cv_training_metrics.json`):**
  - Val Macro-F1 (tuned): **`0.5516`**
  - Test Macro-F1: **`0.4626`** | Test Macro-AUC: **`0.8473`** | Width MAE: **`0.6614 m`**
  - Per-class F1 / AUC: `sidewalk_present` `0.8333 / 0.9001`, `utility_obs` `0.692 / 0.8440`, `parked_obs` `0.6510 / 0.8816`, `damaged_surface` `0.5779 / 0.8217`, `vendor_obs` `0.4800 / 0.8636`, `curb_ramp` `0.4667 / 0.7730`, `tactile_paving` `0.0000 / 0.9223` (`n_pos=7`), `clear_passable` `0.0000 / 0.7723` (`n_pos=12`).
- **Local Wrapper:** `src/computer_vision/inference.py` (`SidewalkMultitaskInference`) loads `.onnx` or `.pt` gracefully on CPU.

## 2. Citywide OSM Tag-Enrichment Model (LightGBM)
- **Validation:** 5-fold **district-grouped** cross-validation across all `23,256` Bangkok footways using OSM morphology, spatial density, `39,226` Traffy reports, `3,951` CV detections, and **`89,856` real Mapillary 3D map features** (`data/processed/cv/bangkok_osm_tag_enrichment.parquet`).
- **CV Metrics (`experiments/osm_tag_enrichment_summary.json`):**
  - Width regression (`n=1,895` OSM+CV measured): **MAE `0.8118 m`**, **RMSE `1.0119 m`**
  - Curb ramp classifier (`pos=778`): **ROC-AUC `0.9497`**, **PR-AUC `0.4273`**
  - Tactile paving classifier (`pos=172`): **ROC-AUC `0.9054`**, **PR-AUC `0.1848`**
- **Guardrail:** Stored strictly in separate `ml_*` columns (`ml_predicted_width_m`, `ml_curb_ramp_prob`, `ml_tactile_paving_prob`, `ml_enrichment_confidence`) and never overwrites `osm_explicit` or measured values.

## 3. Automated 180-Point Visual Audit (`Qwen/Qwen2.5-VL-7B-Instruct`)
- Descriptive-first rubric run across all `180/180` rows of `experiments/validation_sample_template.csv` (`128` real KartaView/Traffy street photos + Esri z19 aerial crops; `52` Esri z19 aerial-only).
- Results in `experiments/bangkok_validation_metrics.json`.

## 4. Dual-Stream 50-District Accessibility & Confidence Scorer (`src/accessibility/score.py`)
- Strictly isolates **Wheelchair Accessibility Score** (0% bicycle weight) from **Bicycle Mobility Score** and **Data Confidence Score** (`0–100`) + 2D district quadrants.
