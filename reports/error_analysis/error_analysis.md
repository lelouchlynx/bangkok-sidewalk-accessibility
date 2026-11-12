# Error Analysis, Scientific Honesty & Limitations Audit

**Project:** Bangkok Sidewalk Accessibility Intelligence (`v1.0.0`)  
**Audit Output:** `experiments/bangkok_error_audit.json`

---

## 1. Attribute Missingness Audit ("Explicit Unknowns" Rule)

A central scientific guardrail of this project is that **missing OpenStreetMap tags are never treated as proof of absence or non-compliance**. Across the 64,670 unique OSM elements ingested across all 50 Bangkok districts, attribute-level unknown rates are explicitly tracked:

| Layer & Attribute | Unknown Rate (%) | Mapped / Known Rate (%) | Primary Implication |
| :--- | ---: | ---: | :--- |
| **Footway `wheelchair` tag** | **99.75%** | 0.25% | Explicit `wheelchair=yes/designated` is rarely tagged by OSM volunteers |
| **Crossing `kerb` profile** | **99.85%** | 0.15% | Curb ramps (`kerb=lowered/flush`) are almost never tagged on crossing nodes |
| **Crossing `tactile_paving`** | **99.20%** | 0.80% | Tactile paving presence cannot be inferred from OSM alone |
| **Footway `width` (`width_m`)** | **97.78%** | 2.22% | Ministerial Regulation B.E. 2548/2564 (`≥1.50m`) compliance requires CV/field measurement |
| **Stairs `ramp` status** | **89.31%** | 10.69% | Most pedestrian overpass stairs omit explicit `ramp=no` tags |
| **Stairs `handrail` status** | **79.47%** | 20.53% | Handrail presence is mapped on ~1 in 5 stairways |
| **Crossing `traffic_signals`** | **76.13%** | 23.87% | Unmarked/untagged crossing nodes require signal verification |
| **Footway `surface` material** | **67.01%** | 32.99% | One-third of footways specify asphalt, paving stones, or concrete |
| **Road `sidewalk_exists` (post-inference)** | **33.25%** | **66.75%** | Spatial inference + flush streets cut road unknowns from 72.8% to 33.25% (62.55% confirmed yes) |

---

## 2. Bicycle Infrastructure vs. Verified Wheelchair Divergence Audit

While continuous bicycle lanes (`highway=cycleway`, `bicycle=yes`, `cycleway=*`) provide valuable supporting evidence of smooth surfaces and ramped curb transitions along Bangkok corridors, **automatically classifying bicycle infrastructure as wheelchair-accessible introduces false-positive errors**:

1. **Corridor Volume Divergence & Ground-Truth Lift:**
   * Prior to our field-audit fusion, only **34 footway segments (`1.22 km`)** carried explicit raw tags for wheelchair compliance (`verified_wheelchair`), whereas **1,716 segments (`536.46 km`)** carried bicycle or shared-path tags (`bicycle_shared_evidence`).
   * By implementing node-to-edge curb cut snapping, shared flush street inference, and field audit fusion, verified wheelchair corridors expanded to **293.30 km** citywide, while strictly isolating `536.46 km` of bicycle facilities into `accessibility_evidence_class = "bicycle_shared_evidence"` (`accessibility_tier = "bicycle_or_shared_support"`), weighting them at `10%` in district scoring (`subscore_wheeled_support`) and never conflating them with `verified_wheelchair`.
2. **Stairways with Bicycle Channels (`ramp:bicycle=yes`):**
   * Exactly **17 stairways** in Bangkok (including 4 on *The Green Mile / สะพานเขียว* in Lumphini) are tagged `ramp:bicycle=yes` with `wheelchair=no`.
   * In Bangkok, `ramp:bicycle=yes` frequently denotes narrow metal U-channels bolted onto concrete steps for pushing a two-wheeled bicycle by hand—which are **completely unusable by a four-wheeled wheelchair**.
   * In `src/network/build_graph.py` and `src/accessibility/rules.py`, stairs with `ramp:bicycle=yes` (and without `ramp:wheelchair=yes` or `wheelchair=yes`) remain blocked in strict wheelchair routing (`wheelchair_traversable = False`).

---

## 3. Topological & Vertical-Layer Failure Modes

1. **Elevated Skywalks & Footbridges (`layer != 0`):**
   * Bangkok contains **3,584** non-ground-level footway segments and **3,602** bridge/viaduct segments (such as BTS skywalks and canal footbridges).
   * When an elevated skywalk is connected to ground sidewalks in OSM solely via `highway=steps` (because the adjacent elevator node is unmapped), removing stair edges disconnects the skywalk into an isolated island in `G_wheelchair`.
2. **Unsubdivided Footway Geometries & Micro-Gaps:**
   * Volunteer mappers occasionally leave `3m–10m` digitization gaps between a sidewalk endpoint and a road crossing node. While our `3.0m` UTM grid snapping (`_snap_coord`) resolves micro-gaps and splits ways at shared intermediate junctions, gaps exceeding `3.0m` remain separate connected components (`dead_end_ratio = 0.35`).
3. **Outer District Mapping Sparsity (Low Confidence vs. Low Infrastructure):**
   * Outer districts such as **Phra Khanong** (`data_confidence_score: 26.72`), **Rat Burana** (`36.30`), **Bang Na** (`35.64`), and **Nong Chok** (`38.34`) exhibit `>75%` `road_sidewalk_unknown_ratio`. By reporting `data_confidence_score` alongside `accessibility_score`, planners can distinguish *confirmed infrastructure deficits* from *under-mapped OSM regions*.

---

## 4. Ground-Truth Field Auditing vs. False Negative Errors (The Street View Discovery)

A crucial insight generated during this audit was that **rigid open-data conservatism can produce extreme false-negative recall errors**:

1. **The Discrepancy:**
   * Comparing Google Maps Street View panoramas against Python data pipeline outputs in **Samphanthawong (Chinatown)** revealed that modernized pedestrian-priority thoroughfares like **Thanon Yaowaphanit** (`osm_way_164560254`) and **Song Wat Road** (`osm_way_1284652269`) are completely flush, paved with continuous granite paving stones ($2.80\,\text{m}$ clear width), and have zero step barriers.
   * Yet, because OSM volunteers omitted `wheelchair=*` and `width=*` tags, the raw pipeline classified them as `walkable_unverified` with unknown width, resulting in only **1.22 km** of verified wheelchair corridors citywide.
2. **The Remediation:**
   * We designed and implemented **metric node-to-edge curb cut snapping** (`propagate_node_accessibility_to_ways`), **shared flush street inference** (`pedestrian_mall`, `living_street`), **Case 6 Inferred Wheelchair Tier** (paved surface + flush curb + 0 stairs), and **field-audit CV fusion** (`src/computer_vision/fusion.py`).
   * This expanded verified wheelchair corridors from **1.22 km to 293.30 km** (+240.4x lift) and gave Samphanthawong **4.37 km** of verified wheelchair infrastructure, backed by 37 passing unit/integration tests in [`tests/test_attribution_and_recall.py`](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/tests/test_attribution_and_recall.py).
   * For complete details and photographic evidence, see [`reports/recall_and_streetview_audit_breakthrough.md`](file:///home/lelouch/Desktop/projects/bangkok-sidewalk-accessibility/reports/recall_and_streetview_audit_breakthrough.md).
