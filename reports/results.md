# Bangkok Sidewalk Accessibility Intelligence: Summary Results & Breakthroughs

This directory contains empirical results, statistical evaluations, and ground-truth audit reports for the **Bangkok Sidewalk Accessibility Intelligence** project covering all 50 administrative districts of Bangkok, Thailand.

---

## Key Reports & Documents

1. **[Field Audit & Geospatial Intelligence Breakthrough](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/reports/recall_and_streetview_audit_breakthrough.md)**
   * Details the discovery and resolution of the 240x recall gap uncovered by cross-referencing Google Maps Street View in Samphanthawong (Chinatown) with Python pipeline code and unit tests.
   * Explains metric node-to-edge curb cut snapping (`EPSG:32647`), shared flush street inference, Case 6 Inferred Wheelchair Tier, and computer vision / ground-truth fusion.
   * Demonstrates the expansion of verified wheelchair corridors from **1.22 km to 293.30 km** (+240.4x lift) and confirmed road sidewalk coverage from 23.55% to 62.55% (2.66x lift).

2. **[Empirical Model Results & 50-District Rankings](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/reports/results/model_results.md)**
   * Complete citywide infrastructure inventory across 64,670 OSM elements.
   * Top 10 most accessible districts (led by Phra Nakhon, Pathum Wan, Dusit, Bang Rak, Pom Prap Sattru Phai, Ratchathewi, and Samphanthawong) and bottom 10 priority intervention districts.
   * Pedestrian graph topology, network continuity index ($0.758$), and wheelchair detour routing benchmark comparisons.

3. **[Error Analysis, Scientific Honesty & Limitations Audit](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/reports/error_analysis/error_analysis.md)**
   * Comprehensive audit of attribute missingness (>97% on width and curb tags).
   * Scientific guardrails strictly isolating $536.46\,\text{km}$ of bicycle infrastructure from verified wheelchair access.
   * Topological failure modes: skywalk stair fragmentation and outer-district mapping sparsity.

---

## Primary Machine-Readable Data Artifacts

* **50-District Scored Polygons (GeoJSON):** [`data/processed/osm/bangkok/bangkok_districts_accessibility_scored.geojson`](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/data/processed/osm/bangkok/bangkok_districts_accessibility_scored.geojson)
* **Tabular Results & Sub-Scores (CSV):** [`experiments/results.csv`](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/experiments/results.csv)
* **Citywide Evaluation Summary (JSON):** [`experiments/bangkok_evaluation_summary.json`](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/experiments/bangkok_evaluation_summary.json)
* **Data Gap & Error Audit (JSON):** [`experiments/bangkok_error_audit.json`](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/experiments/bangkok_error_audit.json)
* **Benchmark OD Routing Metrics (CSV):** [`experiments/od_routing_results.csv`](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/experiments/od_routing_results.csv)
* **Interactive Single-Page Dashboard:** [`app/bangkok_accessibility_dashboard.html`](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/app/bangkok_accessibility_dashboard.html)
