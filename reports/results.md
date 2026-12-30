# Bangkok Sidewalk Accessibility Intelligence: Summary Results & Breakthroughs

This directory contains empirical results, statistical evaluations, and ground-truth audit reports for the **Bangkok Sidewalk Accessibility Intelligence** project covering all 50 administrative districts of Bangkok, Thailand.

---

## Key Reports & Documents

1. **[Empirical Model Results & 50-District Rankings](results/model_results.md)**
   * Complete citywide inventory from the Geofabrik Thailand PBF extract (**218,136 bbox road ways / 211,098 district-joined `road_segments`**, **23,256 bbox footways/paths/cycleways totaling 3,056.80 km / 23,245 inside 50 Khet polygons (Δ=11)**, **17,673 crossings**, **2,656 stairs**, **77 elevators**).
   * Recalibrated, de-confounded **Wheelchair Accessibility Score** with strictly matched OSM/audit width-compliance domains (mean **`46.41`**, median **`44.72`**, std **`8.10`**, Gini **`0.0959`**, `r(score, confidence) = 0.5284`, Spearman vs. pre-fix **`0.5893`**, mean LCC `ped 0.1117 / wc 0.0917`, quadrants `14/14/11/11`; top 5: Phra Nakhon `63.35`, Samphanthawong `62.67`, Bang Sue `59.44`, Thawi Watthana `59.18`, Lat Krabang `59.08`; bottom 5: Lat Phrao `25.59`, Wang Thonglang `28.71`, Nong Chok `32.71`, Bang Kapi `35.12`, Vadhana `36.74`) vs. independent **Bicycle Mobility Score** (mean **`31.38`**, median **`26.95`**; top 5: Thawi Watthana `85.00`, Saphan Sung `75.00`, Suan Luang `72.93`, Bang Khun Thian `72.48`, Bang Khae `66.49`). Only the 4 districts with mixed OSM/CV width-compliance numerators shifted (`Bang Rak`, `Prawet`, `Ratchathewi`, `Din Daeng`).
   * **Caveats:** `subscore_coverage` is a Bayesian-shrunk *known arterial sidewalk-tag ratio* (`~49%` unknown; mean `82.74`, SD `8.60`, weighted SD `~1.3 pts`), flattening rather than resolving unknown coverage. Rankings remain sensitive to mapping/reporting density (bottom 5 all have `verified = 0` and confidence `20–36`). Colab Stage C1–C6 GPU training/graph-compile scripts are not currently checked into the repo.
   * **All-Bangkok Multimodal Routing Graph** (`424,560` nodes, `510,861` edges; `25,043` unsafe arterial road connectors blocked for wheelchairs, `12,799` `tertiary` connectors penalized `2.5×` with warnings, `28,584` resolved-only SQLite `obs_sev <= 0.45` edges zeroed, `O(1)` per-mode connected-component skipping), **39,226 Traffy Fondue reports** (`10,338` unique open, `28,888` resolved), **89,856 Mapillary 3D features**, **MobileNetV3 multi-task CV** (Test Macro-AUC `0.8473`, Width MAE `0.6614 m`), and **LightGBM 5-fold OSM tag enrichment**.

2. **[Error Analysis, Scientific Honesty & Limitations Audit](error_analysis/error_analysis.md)**
   * Transparent audit of raw OSM missingness (`99.76%` wheelchair, `99.82%` kerb, `99.59%` tactile, **`97.96%` width**, `95.48%` signals, `89.31%` stair ramp, `68.54%` surface, `90.80%` all-road / `50.02%` arterial sidewalk post-join) kept strictly separate from post-CV width coverage (`474` raw OSM + `2` field audit + `646` guarded CV = `1,122` / `4.82%` observed, **`95.18%` post-CV unknown**) and `ml_*` imputed columns. Reconciled CV funnel: `3,951` photos → `3,251` SQLite CV records (`2,628` active + `623` `traffy_after`) & `2,473` CV-matched footways (legacy `cv_verified`; `2,315` obstacle-flagged) → `646` guarded widths (`630` `<1.50 m` + `16` `≥1.50 m`, vs. `1,420` pre-guardrail candidates) → **`4` (`0.18 km`) CV wheelchair-certified**.
   * Actual non-subtracted 50-district path class totals (`3,056.80 km` / `23,245` ways): **`44.10 km`** (`323`, `1.44%`) `verified_wheelchair` (Measured `25.14 km` / Inferred `18.95 km`), **`2,190.10 km`** (`20,423`, `71.65%`) `walkable_unverified`, **`326.88 km`** (`738`, `10.69%`) `inaccessible`, **`495.71 km`** (`1,761`, `16.22%`, incl. `213.09 km` cycleways) `bicycle_shared_evidence`; separate `stairs` layer **`31.93 km`** (`2,656` total: `2,635` un-ramped, `17` bike-channel, `4` WC-ramped). Matched-domain pedestrian width compliance: OSM/audit **`182 / 279` (`65.23%`)**, CV **`16 / 622` (`2.57%`)**, unknown **`20,557`**.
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
