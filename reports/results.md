# Bangkok Sidewalk Accessibility Intelligence: Summary Results & Breakthroughs

This directory contains empirical results, statistical evaluations, and ground-truth audit reports for the **Bangkok Sidewalk Accessibility Intelligence** project covering all 50 administrative districts of Bangkok, Thailand.

---

## Key Reports & Documents

1. **[Empirical Model Results & 50-District Rankings](results/model_results.md)**
   * Complete citywide inventory from the Geofabrik Thailand PBF extract (**218,136 roads**, **23,256 footways/paths/cycleways** totaling **3,105.08 km**, **17,673 crossings**, **2,656 stairs**, **77 elevators**).
   * Separated **Wheelchair Accessibility Score** (mean **`56.27`**, Gini **`0.0870`**; top 5: Samphanthawong `74.88`, Phra Nakhon `73.19`, Bang Rak `71.65`, Pathum Wan `70.09`, Dusit `69.89`) vs. independent **Bicycle Mobility Score** (mean **`31.07`**; top 5: Thawi Watthana `85.00`, Saphan Sung `75.00`, Suan Luang `73.07`, Bang Khun Thian `72.48`, Bang Khae `66.61`).
   * **All-Bangkok Multimodal Routing Graph** (`424,560` nodes, `510,861` edges, `97.5%` wheelchair LCC / `98.4%` bicycle LCC, `54,446` obstacle-snapped edges), **39,226 Traffy Fondue reports**, **89,856 Mapillary 3D features**, **MobileNetV3 multi-task CV** (Test Macro-AUC `0.8473`, Width MAE `0.6614 m`), and **LightGBM 5-fold OSM tag enrichment**.

2. **[Error Analysis, Scientific Honesty & Limitations Audit](error_analysis/error_analysis.md)**
   * Transparent audit of raw OSM missingness (`99.76%` wheelchair, `99.82%` kerb, `99.59%` tactile, `97.96%` width, `90.80%` all-road sidewalk / `50.02%` arterial sidewalk) kept strictly separate from CV-measured and `ml_*` imputed columns.
   * Scientific guardrails enforcing **`77.88 km`** verified wheelchair (`245` long unsplit CV ways and `4` curb ways excluded; `543` `<1.50 m` narrow barriers flagged) and isolating **`534.26 km`** (`1,768` segments, including `245.75 km` cycleways) from wheelchair scoring/routing.
   * **180 / 180 Visual Validation Audit** (`Qwen/Qwen2.5-VL-7B-Instruct`: `128` street+aerial, `52` aerial-only): `72.5%` footway accuracy, `33.3%` road sidewalk accuracy, surfacing **`103` pole/tree** and **`59` parked-vehicle** obstructions.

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
