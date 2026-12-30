# Bangkok Sidewalk Accessibility Intelligence: Summary Results & Breakthroughs

This directory contains empirical results, statistical evaluations, and ground-truth audit reports for the **Bangkok Sidewalk Accessibility Intelligence** project covering all 50 administrative districts of Bangkok, Thailand.

---

## Key Reports & Documents

1. **[Empirical Model Results & 50-District Rankings](results/model_results.md)**
   * Complete citywide inventory from the Geofabrik Thailand PBF extract (**218,136 bbox road ways / 211,098 district-joined `road_segments`**, **23,256 bbox footways/paths/cycleways totaling 3,056.80 km / 23,245 inside 50 Khet polygons (Δ=11)**, **17,673 crossings**, **2,656 stairs**, **77 elevators**).
   * Recalibrated, de-confounded **Wheelchair Accessibility Score** (mean **`46.75`**, median **`45.94`**, std **`8.12`**, Gini **`0.0958`**, `r(score, confidence) = 0.5577`, Spearman vs. pre-fix **`0.5893`**, mean LCC `ped 0.1117 / wc 0.0917`, quadrants `15/15/10/10`; top 5: Phra Nakhon `63.35`, Samphanthawong `62.67`, Bang Sue `59.44`, Thawi Watthana `59.18`, Lat Krabang `59.08`; bottom 5: Lat Phrao `25.59`, Wang Thonglang `28.71`, Nong Chok `32.71`, Bang Kapi `35.12`, Vadhana `36.74`) vs. independent **Bicycle Mobility Score** (mean **`31.38`**, median **`26.95`**; top 5: Thawi Watthana `85.00`, Saphan Sung `75.00`, Suan Luang `72.93`, Bang Khun Thian `72.48`, Bang Khae `66.49`).
   * **Caveats:** `subscore_coverage` is a Bayesian-shrunk *known arterial sidewalk-tag ratio* (`~49%` unknown; mean `82.74`, SD `8.60`, weighted SD `~1.3 pts`), flattening rather than resolving unknown coverage. Rankings remain sensitive to mapping/reporting density (bottom 5 all have `verified = 0` and confidence `20–36`). Colab Stage C1–C6 GPU training/graph-compile scripts are not currently checked into the repo.
   * **All-Bangkok Multimodal Routing Graph** (`424,560` nodes, `510,861` edges; `25,043` unsafe arterial road connectors blocked for wheelchairs, `12,799` `tertiary` connectors penalized `2.5×` with warnings, `28,584` resolved-only SQLite `obs_sev <= 0.45` edges zeroed, `O(1)` per-mode connected-component skipping), **39,226 Traffy Fondue reports** (`10,338` unique open, `28,888` resolved), **89,856 Mapillary 3D features**, **MobileNetV3 multi-task CV** (Test Macro-AUC `0.8473`, Width MAE `0.6614 m`), and **LightGBM 5-fold OSM tag enrichment**.

2. **[Error Analysis, Scientific Honesty & Limitations Audit](error_analysis/error_analysis.md)**
   * Transparent audit of raw OSM missingness (`99.76%` wheelchair, `99.82%` kerb, `99.59%` tactile, `97.96%` width, `90.80%` all-road sidewalk / `50.02%` arterial sidewalk) kept strictly separate from CV-measured (`646` CV-measured widths → `95.18%` width unknown post-fusion) and `ml_*` imputed columns.
   * Scientific guardrails enforcing **`44.10 km`** (`323` segments; `0` `inaccessible → verified_wheelchair` / `walkable_unverified` regressions) verified wheelchair (`23.57 km` / `151` `regulatory_width_and_surface`, `12.74 km` / `81` `osm_inferred_pedestrian_street`, `6.21 km` / `50` `node_curb_propagation`, `1.24 km` / `35` `osm_explicit`, `0.18 km` / `4` unblocked `cv_detection` with `0` active Traffy tickets, `0.15 km` / `2` `ground_truth_audit`; **`72` non-CV verified segments still carry `traffy_open_count > 0`**: `33` curb, `25` inferred pedestrian street, `7` regulatory, `5` explicit, `2` GT). Blocked CV detections still enforce `<1.50 m` narrow widths (`2,315` `cv_obstacle_blocked`, `2` `cv_blocked_by_active_obstacle`, `14` long unsplit curb ways excluded, **`730` bbox / `712` district-joined** `<1.50 m` narrow barriers flagged, `739` `inaccessible`), isolating **`495.71 km`** (`1,764` segments, including `213.09 km` cycleways) from wheelchair scoring/routing.
   * **180 / 180 Visual Validation Audit (weak VLM pseudo-labels)** (`Qwen/Qwen2.5-VL-7B-Instruct`: `128` street+aerial, `52` aerial-only): footway wheelchair **`0 TP / 30 FP / 3 FN / 87 TN`** (`precision = 0.0`, `recall = 0.0`, `72.5%` raw accuracy driven by TN majority); road sidewalk inference **`n=48`** (`12` `predicted_sidewalk_exists='unknown'` excluded from negatives; `1 TP / 38 FP / 1 FN / 8 TN`, `prec = 2.56%`, `recall = 50.0%`, `acc = 18.75%`); surfacing **`103` pole/tree** and **`59` parked-vehicle** obstructions.

3. **[Field Audit & Geospatial Intelligence Breakthrough (Historical Baseline)](recall_and_streetview_audit_breakthrough.md)**
   * Documents the original Chinatown (Samphanthawong) Street View discovery and the locality-guarded curb-ramp and `<1.50 m` width rules that evolved into the current all-Bangkok fusion pipeline.

---

## Primary Machine-Readable Data Artifacts

* **50-District Scored Polygons (GeoJSON, local):** `data/processed/osm/bangkok/bangkok_districts_accessibility_scored.geojson`
* **Tabular Results & Sub-Scores (CSV):** [`experiments/results.csv`](../experiments/results.csv)
* **Citywide Evaluation Summary (JSON):** [`experiments/bangkok_evaluation_summary.json`](../experiments/bangkok_evaluation_summary.json)
* **Data Gap & Error Audit (JSON):** [`experiments/bangkok_error_audit.json`](../experiments/bangkok_error_audit.json)
* **Traffy Fondue Summary (JSON):** [`experiments/traffy_summary.json`](../experiments/traffy_summary.json)
* **CV Training Metrics (JSON):** [`experiments/cv_training_metrics.json`](../experiments/cv_training_metrics.json)
* **LightGBM Tag Enrichment Summary (JSON):** [`experiments/osm_tag_enrichment_summary.json`](../experiments/osm_tag_enrichment_summary.json)
* **180-Point Validation Metrics (JSON):** [`experiments/bangkok_validation_metrics.json`](../experiments/bangkok_validation_metrics.json)
* **180-Point Validation Sample (CSV):** [`experiments/validation_sample_template.csv`](../experiments/validation_sample_template.csv)
* **Benchmark OD Routing Metrics (CSV):** [`experiments/od_routing_results.csv`](../experiments/od_routing_results.csv)
* **Interactive Single-Page Dashboard:** [`app/bangkok_accessibility_dashboard.html`](../app/bangkok_accessibility_dashboard.html)
