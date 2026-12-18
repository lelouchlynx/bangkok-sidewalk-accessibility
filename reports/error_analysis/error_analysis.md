# Error Analysis, Scientific Honesty & Limitations Audit

**Project:** Bangkok Sidewalk Accessibility Intelligence (`v0.3.0`)  
**Audit Output:** `experiments/bangkok_error_audit.json`

---

## 1. Attribute Missingness Audit ("Explicit Unknowns" Rule)

A central scientific guardrail of this project is that **missing OpenStreetMap tags are never treated as proof of absence or non-compliance**. Across the 64,670 unique OSM elements ingested across all 50 Bangkok districts, attribute-level unknown rates are explicitly tracked:

| Layer & Attribute | Unknown Rate (%) | Mapped / Known Rate (%) | Primary Implication |
| :--- | ---: | ---: | :--- |
| **Footway `wheelchair` tag** | **99.70%** | 0.30% | Explicit `wheelchair=yes/designated` is rarely tagged by OSM volunteers |
| **Crossing `kerb` profile** | **99.85%** | 0.15% | Curb ramps (`kerb=lowered/flush`) are almost never tagged on crossing nodes |
| **Crossing `tactile_paving`** | **99.20%** | 0.80% | Tactile paving presence cannot be inferred from OSM alone |
| **Footway `width` (`width_m`)** | **97.77%** | 2.23% | Ministerial Regulation B.E. 2548/2564 (`≥1.50m`) compliance requires CV/field measurement |
| **Stairs `ramp` status** | **89.31%** | 10.69% | Most pedestrian overpass stairs omit explicit `ramp=no` tags |
| **Stairs `handrail` status** | **79.47%** | 20.53% | Handrail presence is mapped on ~1 in 5 stairways |
| **Crossing `traffic_signals`** | **76.13%** | 23.87% | Unmarked/untagged crossing nodes require signal verification |
| **Footway `surface` material** | **67.01%** | 32.99% | One-third of footways specify asphalt, paving stones, or concrete |
| **Road `sidewalk_exists` (post-inference)** | **33.28%** | **66.72%** | Spatial inference + flush streets cut road unknowns to 33.28% overall (62.52% confirmed yes) and 37.25% across exhaustively queried arterials (62.25% confirmed yes, 3.26x lift) |

---

## 2. Bicycle Infrastructure vs. Verified Wheelchair Divergence Audit

While continuous bicycle lanes (`highway=cycleway`, `bicycle=yes`, `cycleway=*`) provide valuable supporting evidence of smooth surfaces and ramped curb transitions along Bangkok corridors, **automatically classifying bicycle infrastructure as wheelchair-accessible introduces false-positive errors**:

1. **Corridor Volume Divergence & Ground-Truth Lift:**
   * Prior to width/curb unification and field-audit fusion, explicit raw OSM wheelchair tags captured only **`14.05 km`**, whereas **`1,674` segments (`521.05 km`, including `197.70 km` dedicated cycleways)** carried bicycle or shared-path tags (`bicycle_shared_evidence`).
   * By applying unified rules (`width_m < 1.50 m` flags **`94`** narrow barriers), locality-guarded node curb propagation (**`7.22 km`**, blocking **`16`** unsplit multi-hundred-meter ways from bare-zebra or single-node over-certification), and verified Street View field-audit overrides (**`0.44 km`**, with synthetic CV disabled in production), verified wheelchair corridors total **`38.30 km`** citywide (`306` footways). Meanwhile, bicycle facilities are strictly isolated into **`bicycle_mobility_score`** (mean `32.05`), zero-weighted inside **`wheelchair_accessibility_score`** (mean `52.52`), and excluded (`network_type == 'cycleway'`) from `G_wheelchair`.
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
   * Outer districts such as **Phra Khanong** (`data_confidence_score: 20.01`, `84.9%` unknown), **Bang Na** (`27.53`, `78.7%` unknown), **Nong Chok** (`28.16`, `83.6%` unknown), **Khlong Sam Wa** (`28.73`, `74.8%` unknown), and **Rat Burana** (`29.73`, `75.0%` unknown) exhibit `~75%+` `road_sidewalk_unknown_ratio`. By reporting `data_confidence_score` alongside `accessibility_score`, planners can distinguish *confirmed infrastructure deficits* from *under-mapped OSM regions*.

---

## 4. Ground-Truth Field Auditing vs. False Negative Errors (The Street View Discovery)

A crucial insight generated during this audit was that **rigid open-data conservatism can produce extreme false-negative recall errors**:

1. **The Discrepancy:**
   * Comparing Google Maps Street View panoramas against Python data pipeline outputs in **Samphanthawong (Chinatown)** revealed that modernized pedestrian-priority thoroughfares like **Thanon Yaowaphanit** (`osm_way_164560254`) and **Song Wat Road** (`osm_way_1284652269`) are completely flush, paved with continuous granite paving stones ($2.80\,\text{m}$ clear width), and have zero step barriers.
   * Yet, because OSM volunteers omitted `wheelchair=*` and `width=*` tags, explicit raw OSM wheelchair tags undercounted accessible corridors in Chinatown while bare crossing snapping initially over-certified long unsplit sidewalks.
2. **The Remediation:**
   * We unified regulatory width checking (`< 1.50 m` minimum enforcement), **locality-guarded node-to-edge curb cut snapping** (`propagate_node_accessibility_to_ways` requiring lowered/flush/no kerbs or explicit ramps and blocking multi-kilometer over-certification), **Case 6 Inferred Wheelchair Tier**, and **exact-ID field-audit fusion** (`src/computer_vision/fusion.py`, keeping prototype CV opt-in only).
   * This yielded a grounded **`38.30 km`** of verified wheelchair corridors citywide (`2.80 km` in Samphanthawong), flagged **`94`** narrow barriers (`< 1.50 m`), exported an unlabeled 180-point district-stratified Street View validation template ([`experiments/validation_sample_template.csv`](../../experiments/validation_sample_template.csv)), and is verified by unit and guardrail tests in [`tests/test_attribution_and_recall.py`](../../tests/test_attribution_and_recall.py) and [`tests/test_scientific_guardrails.py`](../../tests/test_scientific_guardrails.py).
   * For complete details and photographic evidence, see [`reports/recall_and_streetview_audit_breakthrough.md`](../recall_and_streetview_audit_breakthrough.md).
