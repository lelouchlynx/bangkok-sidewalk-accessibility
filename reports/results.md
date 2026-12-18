# Bangkok Sidewalk Accessibility Intelligence: Summary Results & Breakthroughs

This directory contains empirical results, statistical evaluations, and ground-truth audit reports for the **Bangkok Sidewalk Accessibility Intelligence** project covering all 50 administrative districts of Bangkok, Thailand.

---

## Key Reports & Documents

1. **[Field Audit & Geospatial Intelligence Breakthrough](recall_and_streetview_audit_breakthrough.md)**
   * Details the discovery and resolution of false-negative recall gaps and subsequent false-positive unsplit-way propagation guards using Google Maps Street View audits in Samphanthawong (Chinatown) and unit/guardrail tests.
   * Explains locality-guarded node-to-edge curb cut snapping (`EPSG:32647`), `< 1.50 m` regulatory width enforcement, shared flush street inference, and exact-ID field-audit fusion.
   * Establishes a grounded **38.30 km** verified wheelchair corridor baseline (up from **1.22 km** initial explicit OSM baseline, without multi-km bare zebra false positives or synthetic CV inflation) and confirmed road sidewalk coverage from `23.90%` to `62.52%` (`2.62x` overall lift; `3.26x` on arterial roads).

2. **[Empirical Model Results & 50-District Rankings](results/model_results.md)**
   * Complete citywide infrastructure inventory across 64,670 OSM elements.
   * Separated **Wheelchair Accessibility Score** top-10 districts (led by Samphanthawong `74.84`, Phra Nakhon `74.74`, Pathum Wan `71.99`, Dusit `65.68`, Chatuchak `63.27`) vs. independent **Bicycle Mobility Score** top-5 districts (led by Thawi Watthana `89.76`, Bang Khun Thian `89.69`, Bang Khae `75.00`, Saphan Sung `75.00`, Prawet `74.92`).
   * Pedestrian graph topology, network continuity index (`0.7105`, `+1,080` barrier/cycleway fragmentation components), and wheelchair detour routing benchmark comparisons.

3. **[Error Analysis, Scientific Honesty & Limitations Audit](error_analysis/error_analysis.md)**
   * Comprehensive audit of attribute missingness (>97% on width and curb tags), unbiased arterial vs. local-street sampling, and 2D Confidence vs. Observed Accessibility separation (`Pearson r = 0.7104`).
   * Scientific guardrails strictly isolating `521.05 km` (`1,674` segments, including `197.70 km` cycleways) from wheelchair scoring and dedicated cycleway wheelchair routing, plus `experiments/validation_sample_template.csv` (`180` district-stratified Street View validation points).
   * Topological failure modes: skywalk stair fragmentation and outer-district mapping sparsity.

---

## Primary Machine-Readable Data Artifacts

* **50-District Scored Polygons (GeoJSON, generated locally):** `data/processed/osm/bangkok/bangkok_districts_accessibility_scored.geojson`
* **Tabular Results & Sub-Scores (CSV):** [`experiments/results.csv`](../experiments/results.csv)
* **Citywide Evaluation Summary (JSON):** [`experiments/bangkok_evaluation_summary.json`](../experiments/bangkok_evaluation_summary.json)
* **Data Gap & Error Audit (JSON):** [`experiments/bangkok_error_audit.json`](../experiments/bangkok_error_audit.json)
* **Benchmark OD Routing Metrics (CSV):** [`experiments/od_routing_results.csv`](../experiments/od_routing_results.csv)
* **Interactive Single-Page Dashboard:** [`app/bangkok_accessibility_dashboard.html`](../app/bangkok_accessibility_dashboard.html)
