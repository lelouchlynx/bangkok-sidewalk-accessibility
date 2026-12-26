# Error Analysis, Scientific Honesty & Limitations Audit

**Project:** Bangkok Sidewalk Accessibility Intelligence (`v0.3.0`)  
**Audit Output:** `experiments/bangkok_error_audit.json` · **Validation Audit:** `experiments/bangkok_validation_metrics.json`

---

## 1. Attribute Missingness Audit ("Explicit Unknowns" Rule)

A central scientific guardrail of this project is that **missing OpenStreetMap tags are never treated as proof of absence or non-compliance**. Across the full Geofabrik Thailand PBF Bangkok extract (**23,256 footways**, **17,673 crossing nodes**, **2,656 stairways**, **218,136 roads**), raw OSM attribute-level unknown rates are preserved transparently:

| Layer & Attribute | Raw OSM Unknown Rate (%) | Mapped / Known Rate (%) | Primary Implication |
| :--- | ---: | ---: | :--- |
| **Footway `wheelchair` tag** | **99.76%** | 0.24% | Explicit `wheelchair=yes/designated` is rarely tagged by OSM volunteers |
| **Crossing `kerb` profile** | **99.82%** | 0.18% | Curb ramps (`kerb=lowered/flush`) are almost never tagged on crossing nodes |
| **Crossing `tactile_paving`** | **99.59%** | 0.41% | Tactile paving presence cannot be inferred from OSM alone |
| **Footway `width` (`width_m`)** | **97.96%** | 2.04% | Ministerial Regulation B.E. 2548/2564 (`≥1.50m`) compliance requires CV/field measurement |
| **Crossing `traffic_signals`** | **95.48%** | 4.52% | Most crossing nodes omit explicit signal metadata |
| **All-Road `sidewalk_exists` (218,136 roads)** | **90.80%** | 9.20% | Vast majority of local sois/service roads lack sidewalk tags |
| **Stairs `ramp` status** | **89.31%** | 10.69% | Most pedestrian overpass stairs omit explicit `ramp=no` tags |
| **Stairs `handrail` status** | **78.88%** | 21.12% | Handrail presence is mapped on ~1 in 5 stairways |
| **Footway `surface` material** | **68.54%** | 31.46% | Under one-third of footways specify asphalt, paving stones, or concrete |
| **Arterial Road `sidewalk_exists` (11,622 roads)** | **50.02%** | **49.98%** | Half of primary/secondary/tertiary roads still remain explicitly unknown |

### Post-Fusion Coverage (Kept Strictly Separate from Raw OSM)
* **Observed width:** Raw OSM measured `2.05%` (`476` footways) + CV-measured `6.11%` (`1,420` footways with `width_status='cv_measured'`).
* **ML-imputed attributes (LightGBM 5-fold district-grouped CV):** Stored strictly in separate `ml_*` columns (`data/processed/cv/bangkok_osm_tag_enrichment.parquet`) covering `100.0%` of footways (`ml_predicted_width_m`, `ml_curb_ramp_prob`, `ml_tactile_paving_prob`) — **never overwriting `osm_explicit` or measured fields**.
* **CV/OSM curb-ramp & tactile coverage:** `3.35%` (`778` segments) curb ramp, `0.74%` (`172` segments) tactile paving.
* **Traffy Fondue matching:** `35.46%` of footways matched to at least one real citizen obstacle report (`39,226` total reports).

---

## 2. Bicycle Infrastructure vs. Verified Wheelchair Divergence Audit

While continuous bicycle lanes (`highway=cycleway`, `bicycle=yes`, `cycleway=*`) provide valuable supporting evidence of smooth surfaces and ramped curb transitions along Bangkok corridors, **automatically classifying bicycle infrastructure as wheelchair-accessible introduces false-positive errors**:

1. **Corridor Volume Divergence & Locality Guardrails:**
   * Under unified rules (`width_m < 1.50 m` flags **`543`** narrow barriers), locality-guarded node curb propagation (**`24.26 km`**, blocking **`4`** long unsplit curb ways), and guarded CV fusion (**`18.53 km`**, blocking **`245`** long unsplit CV-snapped ways from over-certifying multi-hundred-meter polylines), verified wheelchair corridors total **`77.88 km`** citywide (**`519`** footways).
   * Meanwhile, **`1,768` segments (`534.26 km`, including `245.75 km` dedicated cycleways)** remain strictly isolated into **`bicycle_mobility_score`** (mean `31.07`), zero-weighted inside **`wheelchair_accessibility_score`** (mean `56.27`), and excluded (`network_type == 'cycleway'`) from wheelchair routing.
2. **Stairways with Bicycle Channels (`ramp:bicycle=yes`):**
   * Exactly **17 stairways** in Bangkok carry `ramp:bicycle=yes` without `wheelchair=yes`.
   * In Bangkok, `ramp:bicycle=yes` frequently denotes narrow metal U-channels bolted onto concrete steps for pushing a two-wheeled bicycle by hand—which are **completely unusable by a four-wheeled wheelchair**.
   * In `src/network/build_graph.py` and `src/accessibility/rules.py`, stairs with `ramp:bicycle=yes` (and without `ramp:wheelchair=yes` or `wheelchair=yes`) remain blocked in strict wheelchair routing (`wheelchair_traversable = False`).

---

## 3. Topological & Vertical-Layer Failure Modes

1. **Elevated Skywalks & Footbridges (`layer != 0`):**
   * Bangkok contains **3,696** non-ground-level footway segments, **3,179** bridge/skywalk segments, and **77** linked elevator nodes.
   * When an elevated skywalk is connected to ground sidewalks in OSM solely via `highway=steps` (because an adjacent elevator node is unmapped), removing stair edges disconnects the skywalk into an isolated island in strict wheelchair routing.
2. **Outer District Mapping Sparsity (Low Confidence vs. Low Infrastructure):**
   * The lowest-confidence districts in `experiments/results.csv` and `experiments/bangkok_error_audit.json` are:
     * **Phra Khanong:** `data_confidence_score = 19.72`, `98.3%` road unknown, wheelchair score `52.34`
     * **Lat Phrao:** `data_confidence_score = 21.12`, `94.3%` road unknown, wheelchair score `34.00`
     * **Nong Chok:** `data_confidence_score = 23.89`, `99.1%` road unknown, wheelchair score `51.94`
     * **Khlong Sam Wa:** `data_confidence_score = 24.40`, `98.0%` road unknown, wheelchair score `41.49`
     * **Bang Na:** `data_confidence_score = 26.17`, `97.3%` road unknown, wheelchair score `46.80`
     * **Rat Burana:** `data_confidence_score = 26.25`, `96.5%` road unknown, wheelchair score `48.48`
   * By reporting `data_confidence_score` alongside `accessibility_score`, planners can distinguish *confirmed infrastructure deficits* from *under-mapped OSM regions*.
3. **Geofabrik All-Roads Sidewalk Lift Split:**
   * In the 218,136-road Geofabrik PBF pass, `19,407` roads (`8.90%`) and `5,692` arterials (`48.98%`) were confirmed as having sidewalks, but explicit centerline tags (`explicit_osm_yes`) were not separated from spatially inferred parallel footways. Consequently, `coverage_lift_multiplier` and `arterial_coverage_lift_multiplier` are reported as `null` rather than dividing by zero.

---

## 4. 180-Point Visual Validation Audit & Real-World Barriers

All **180 / 180** stratified points in [`experiments/validation_sample_template.csv`](../../experiments/validation_sample_template.csv) have been audited (`128` real KartaView/Traffy street-level photos + Esri World Imagery z19 aerial crops; `52` aerial-only) using descriptive-first `Qwen/Qwen2.5-VL-7B-Instruct`:

* **Footway wheelchair verification (`n=120`):** Accuracy **`72.5%`** (`87 TN`, `30 FP`, `3 FN`, `0 TP`, F1 `0.0%`).
* **Road sidewalk inference (`n=60`):** Accuracy **`33.3%`** (`19 TN`, `38 FP`, `2 FN`, `1 TP`, F1 `4.8%`).
* **Primary observed obstructions:** Utility poles/trees (**`103` sites**), parked vehicles (**`59` sites**), tree/roof occlusion (`5`), vendor stalls (`3`), stairs (`2`). Only **`7` sites** showed no visible barrier (`curb_ramp` remained `unknown` on all 180 views).
* **Interpretation:** Even when OSM tags or historical geometry indicate a sidewalk exists, street-level micro-barriers (poles, parked motorbikes/cars, narrow clearances) break continuous wheelchair passability. This explains why pairing OSM geometry with **Traffy Fondue citizen complaints (`39,226`)** and **computer vision detections (`3,951` photos)** is essential for honest navigation. For the historical Chinatown Street View audit breakthrough, see [`reports/recall_and_streetview_audit_breakthrough.md`](../recall_and_streetview_audit_breakthrough.md).
