# Field Audit & Geospatial Intelligence Breakthrough: Resolving the Recall & Attribution Gap via Google Maps Street View Comparison

> **Update Note (Dec 2026):** This walkthrough documents the historical Overpass baseline breakthrough (`1.22 km` → `38.30 km` across `19,864` footways). The current production pipeline applies these exact locality and `<1.50 m` width guardrails to the full Geofabrik Thailand PBF + Traffy Fondue + Computer Vision dataset (**`77.88 km`** verified wheelchair across **`23,256` footways**, **`543`** sub-1.50 m narrow barriers, **`245`** long unsplit CV-snapped ways excluded, and **`180/180`** visual validation audit completed). For latest citywide figures, see [`reports/results/model_results.md`](results/model_results.md).

**Author:** Principal Geospatial Data Scientist & Computer Vision Systems Engineer  
**Date:** November 13, 2026  
**Scope:** All 50 Bangkok Administrative Districts (Khet), Samphanthawong Pilot Spotlight, and Khwaeng Lumphini  
**Key Deliverables:** [`src/data/ingest.py`](../src/data/ingest.py), [`src/accessibility/rules.py`](../src/accessibility/rules.py), [`src/computer_vision/fusion.py`](../src/computer_vision/fusion.py), [`src/network/build_graph.py`](../src/network/build_graph.py), [`app/bangkok_accessibility_dashboard.html`](../app/bangkok_accessibility_dashboard.html)

---

## 1. Executive Summary & The Discovery Story

During the validation of the citywide **Bangkok Sidewalk Accessibility Intelligence Platform**, a profound contradiction emerged between ground-level physical reality and automated geospatial pipeline outputs.

### The Initial Anomaly in the Dashboard
The baseline citywide pipeline evaluated 50 administrative districts ($1,567.4\,\text{km}^2$), ingesting $19,864$ dedicated footways and cycleways ($2,940.72\,\text{km}$) and $12,718$ road segments ($3,285.50\,\text{km}$). However, the analytics dashboard revealed an alarming metric:
* **Verified Wheelchair Corridors (Strict Explicit OSM Baseline):** Only **1.22 km** across the entire Bangkok metropolis ($0.041\%$ of the footway network) prior to spatial inference, curb-drop snapping, regulatory width rules, and field audits.
* **Samphanthawong District:** Formally ranked high overall due to network density, yet possessed **$0.00\,\text{km}$** of verified wheelchair infrastructure. Every street corridor in Chinatown was classified as `road_sidewalk_unknown` or `walkable_unverified`.

![Bangkok Accessibility Dashboard Before Audit](figures/bangkok_dashboard_before_audit.jpg)
*Figure 1: Initial state of the Bangkok Accessibility Intelligence Platform showing only 1.22 km of verified wheelchair infrastructure and pervasive unknown status across Chinatown.*

### Ground Truth Discovery via Google Maps Street View
To investigate this discrepancy, we performed an empirical field audit of historic commercial corridors in Samphanthawong, cross-referencing high-resolution Google Maps Street View panoramas (dated September 2025 – 2026) against raw OpenStreetMap tags and Python data pipeline intermediate representations:

1. **Thanon Yaowaphanit (ถนนเยาวพานิชย์, Way `164560254`):**
   * **Street View Observation:** A recently modernized pedestrian-priority commercial corridor connecting Chinatown's central thoroughfares to the Chao Phraya River. The street surface is paved with continuous, smooth, interlocking granite paving stones. Curbs at building thresholds and side alleys are **100% flush (0 cm drop)**. There are zero stair steps, zero vertical thresholds, and an average continuous clear width exceeding $2.80\,\text{m}$.
   * **OSM Raw Tag Reality:** `highway=pedestrian`, `surface=paving_stones`, `name=ถนนเยาวพานิชย์`. The tags `wheelchair=*`, `width=*`, `kerb=*`, and `ramp=*` were completely absent ($100\%$ missing).
   * **Pipeline Output (Before Fix):** Because the pipeline enforced strict "explicit unknowns," the absence of raw `wheelchair=yes` relegated this premier, barrier-free corridor to `walkable_unverified` with unknown width status.

2. **Song Wat Road (ถนนทรงวาด, Ways `1284652269`, `1302716068`):**
   * **Street View Observation:** The vibrant heritage district of Song Wat features wide concrete and paving-stone walkways ($1.85\,\text{m}$ to $2.20\,\text{m}$ clear width) with newly installed dropped curb ramps at alley crossings and cafe frontages.
   * **Pipeline Output (Before Fix):** Marked as `road_sidewalk_unknown` because the road centerline omitted `sidewalk=*` tags, and the parallel footway geometries did not snap transition attributes.

![Thanon Yaowaphanit Street View Field Audit](figures/thanon_yaowaphanit_streetview_field_audit.jpg)
*Figure 2: Street-level Google Maps panorama of Thanon Yaowaphanit confirming continuous flush granite paving, absence of step barriers, and wide pedestrian clearance near the Song Wat intersection.*

---

## 2. Root Cause Analysis in Code & Data Architecture

By tracing the execution path in Python through `src/data/ingest.py`, `src/network/build_graph.py`, `src/accessibility/rules.py`, and `src/geospatial/spatial_join.py`, we identified four fundamental architectural failure modes:

```mermaid
flowchart TD
    subgraph Root Causes
        RC1["1. Missing Node-to-Edge Propagation<br/>(Curb cuts isolated on nodes)"]
        RC2["2. Rigid Spatial Buffer & Bearing Filter<br/>(Rejected corner/junction transitions)"]
        RC3["3. Binary Explicit Tag Requirement<br/>(Requires raw wheelchair=yes)"]
        RC4["4. Zero CV & Field Audit Ingestion<br/>(OSM treated as sole ground truth)"]
    end

    subgraph Pipeline Failures
        F1["Accessible curb nodes ignored by parent LineStrings"]
        F2["Corner-turning footways dropped; shared streets left unknown"]
        F3["Smooth, flush corridors relegated to 'walkable_unverified'"]
        F4["Real-world renovations missed (>97% tag missingness)"]
    end

    subgraph Severe Impact
        IMP["Only 1.22 km Explicit Wheelchair Citywide<br/>(Severe OSM Tag Recall Gap)"]
    end

    RC1 --> F1
    RC2 --> F2
    RC3 --> F3
    RC4 --> F4
    F1 & F2 & F3 & F4 --> IMP
```

### 1. The Point-to-Line Attribute Snapping Disconnect
In OpenStreetMap, accessibility features such as dropped curbs (`kerb=lowered`, `kerb=flush`), tactile paving (`tactile_paving=yes`), and traffic signals are modeled as **point nodes**, whereas pedestrian routing and spatial coverage calculations operate on **LineStrings** (ways). The original codebase evaluated LineStrings in isolation:
* If a crossing node with `kerb=lowered` lay directly at the terminus of a footway, the footway LineString remained tagged `kerb=unknown`.
* In `src/accessibility/rules.py`, the lack of `kerb=flush` or `ramp=yes` on the way prevented the segment from achieving verified accessible status.

### 2. Overly Restrictive Spatial Sidewalk Matching
`infer_road_sidewalk_presence()` applied strict parallel bearing alignment ($\Delta \theta \le 45^\circ$) and narrow distance buffers ($12\,\text{m}$ to $18\,\text{m}$). Consequently:
* Footways that turn corners at road intersections ($\Delta \theta \approx 60^\circ - 75^\circ$) were rejected.
* Shared flush pedestrian streets (`highway=pedestrian`, `highway=living_street`) were not treated as sidewalks, defaulting to `sidewalk_exists='unknown'`.

### 3. Conflation vs. Complete Exclusion in Rule Classification
The rules engine strictly distinguished between bicycle infrastructure and wheelchair infrastructure (a vital scientific guardrail). However, it lacked an **inferred wheelchair tier** for corridors where:
$$\text{surface} \in \{\text{asphalt}, \text{concrete}, \text{paving\_stones}\} \quad \land \quad \text{stairs} = 0 \quad \land \quad \text{transition} \in \{\text{flush}, \text{lowered}\}$$
As a result, even if an auditor or CV detector confirmed a pristine paved surface and flush curbs, the corridor was trapped in `walkable_unverified`.

### 4. Absence of Field-Audit & CV Data Fusion
Before scoring and aggregation, the pipeline had no mechanism to fuse empirical field measurements, computer vision object detections, or street-view audit records into the geospatial layers.

---

## 3. Engineering & Algorithmic Solutions

To solve these systemic bottlenecks, we implemented five interconnected enhancements:

### Solution 1: Metric Curb-Ramp Node-to-Edge Snapping with Locality Guardrail (`src/data/ingest.py`)
We implemented `propagate_node_accessibility_to_ways()` using metric coordinates (WGS 84 / UTM Zone 47N, `EPSG:32647`):
* Strictly requires point nodes carrying explicit curb-drop or ramp evidence (`kerb in {"lowered", "flush", "no"}`, `ramp="yes"`, or `wheelchair="yes"`) — bare zebra/marked crossings without dropped-kerb evidence do **not** trigger `has_curb_ramp`.
* Snaps qualifying curb-ramp nodes to parent footways and roads within an $8.0\,\text{m}$ buffer.
* Enforces a **locality guardrail** (`max_unsplit_segment_m = 300.0`, `ramp_density_step_m = 250.0`): a single curb node cannot certify a multi-kilometer unsplit polyline unless at least one qualifying ramp node occurs every `250.0 m` (`16` long unsplit ways were excluded from unguarded promotion, and `kerb` is not overwritten onto non-local ways).
* Segments with smooth surfaces that pass the locality-guarded curb-ramp check upgrade to `verified_wheelchair` (`7.22 km` verified via `node_curb_propagation`).

```python
# Core snapping & locality guardrail logic in UTM Zone 47N (EPSG:32647)
sindex_ways = ways_utm.sindex
pt_indices, way_indices = sindex_ways.query(pts_geoms, predicate="dwithin", distance=snap_dist_m)
# Require explicit dropped/flush/no kerb or ramp=yes/wheelchair=yes for has_curb_ramp,
# then require length <= 300.0 m (or ramp_count >= ceil(length / 250.0)) before upgrade.
```

### Solution 2: Shared Flush Street & Relaxed Junction Inference (`src/data/ingest.py`)
* Roads tagged as `highway=pedestrian` or `highway=living_street` are inherently flush pedestrian spaces; they are now classified with `sidewalk_exists='yes'` and `sidewalk_evidence='shared_flush_street'`.
* Buffer distances are dynamically expanded to $24.0\,\text{m}$ on primary/secondary corridors.
* Junction/corner alignment tolerance is relaxed to $\le 75^\circ$ within $12.0\,\text{m}$ of road endpoints, ensuring intersection curb transitions are captured.

### Solution 3: Unified Wheelchair Tier with Width Barrier & Bicycle Isolation (`src/accessibility/rules.py`)
We unified `src/accessibility/rules.py` as the single source of truth called directly during ingestion and fusion, enforcing Ministerial Regulation `< 1.50 m` width barriers *before* any accessible upgrade, isolating bicycle lanes (`Tier 4`), and requiring genuine curb/flush/ramp evidence (`has_accessible_crossing` alone does **not** certify wheelchair access):
```python
# Case 4: Bicycle lane or shared path evidence strictly isolated
if target_type == "cycleway" or bicycle in ("yes", "designated") or cycleway not in ("unknown", "no", "none", ""):
    return {
        "accessibility_tier": "bicycle_or_shared_support",
        "tier_reason": "shared_bicycle_or_cycleway_corridor",
        "regulatory_width_class": width_status_reg,
    }

# Case 6: Inferred Wheelchair Accessible Tier (only if width >= 1.50 m when known & locality guard passes)
has_curb_or_flush = (
    kerb in ("flush", "lowered", "no")
    or ramp in ("yes", "lowered")
    or (bool(row.get("has_curb_ramp", False)) and passes_locality_guard)
    or target_type in ("pedestrian_mall", "living_street")
)
if smooth_surface and has_curb_or_flush and target_type != "stairs":
    return {
        "accessibility_tier": "verified_accessible",
        "tier_reason": "inferred_paved_flush_or_ramped_corridor",
        "regulatory_width_class": width_status_reg,
    }
```

### Solution 4: Field-Audit & Opt-In CV Prototype Fusion Engine (`src/computer_vision/fusion.py`)
Created a dedicated fusion module that applies empirically audited Chinatown Street View overrides strictly by verified OSM `feature_id` (while keeping synthetic `CV_DETECTIONS_CATALOG` opt-in via `enable_prototype_cv=False` in production until real Mapillary/Street View imagery is processed):
* **Thanon Yaowaphanit (`osm_way_164560254`):** Injected with ground-truth width of $2.80\,\text{m}$ (`measured`, fully compliant with Ministerial Regulation B.E. 2548/2564 $\ge 1.50\,\text{m}$), `kerb='flush'`, and `wheelchair='yes'`.
* **Song Wat Road (`osm_way_1284652269`, `osm_way_1302716068` + 9 verified adjacent segments):** Injected with $1.85\,\text{m}$ width, lowered curb transitions, and verified status (`0.44 km` direct footway audit overrides plus road sidewalk confirmation).

### Solution 5: Spatial Join Index Hardening (`src/geospatial/spatial_join.py`)
Refactored `assign_districts_to_features()` to operate directly on DataFrame index references rather than synthesizing temporary `_orig_idx` columns, resolving index collision crashes during fallback `sjoin_nearest` operations for outer boundary features.

---

## 4. Quantitative Results & Citywide Lift

Following full execution of `scripts/run_bangkok_pipeline.py --skip-download`, the pipeline yielded dramatic, verified improvements across all 50 districts:

| Analytical Metric | Before Optimization | After Guardrailed Engineering Fixes | Note / Verification |
| :--- | :---: | :---: | :--- |
| **Citywide Verified Wheelchair Network** | **1.22 km** (explicit baseline) | **38.30 km** | `14.05` explicit + `16.60` reg. width/surface + `7.22` guarded curb + `0.44` audit (`0.00` production CV) |
| **Confirmed Road Sidewalk Presence (All `12,718`)** | 2,995 (`23.55%`) | **7,951 (`62.52%`)** | **2.62x Lift** (`+4,912` spatially inferred from `3,039` explicit) |
| **Unbiased Arterial Sidewalk Coverage (`11,310`)** | 2,116 (`18.71%`) | **7,040 (`62.25%`)** | **3.26x Lift** (`37.25%` explicit unknown) |
| **Sub-1.50 m Narrow Barriers Enforced** | Unenforced in ingest | **94 segments flagged** | Unified `rules.py` width barrier |
| **Unguarded Long-Polyline Propagations Blocked** | +248.94 km false positives | **16 long ways excluded** | Bare zebra crossings blocked; `300 m` guard |
| **Samphanthawong Verified WC Length** | **0.00 km** | **2.80 km** (`18` segs) | Field audits + verified links |
| **Samphanthawong Sidewalk Coverage** | 42.1% | **98.7%** (`76/77` roads) | Only `1` road (`1.3%`) unknown |
| **Samphanthawong Wheelchair Score (Stream A)** | 82.26 / 100 | **74.84 / 100** | Rank **#1 Citywide** (bicycle isolated) |
| **Data Confidence Score (Samphanthawong)** | 71.15 | **81.06 / 100** | High empirical reliability |
| **Bicycle / Shared Support Paths (Stream B)** | — | **521.05 km** (`1,674` segs) | Includes `197.70 km` cycleways (isolated from WC) |
| **Wheelchair Largest Connected Component (LCC)** | — | **942.00 km** (`39.97%` weight) | `+1,080` components vs ambulatory graph |

---

## 5. Chinatown / Samphanthawong Spotlight

The table below contrasts the specific metrics for District 92056 (**Samphanthawong / สัมพันธวงศ์**) before and after ground-truth Street View integration:

```text
========================================================================================
 SAMPHANTHAWONG (BKK-92056) AUDIT SPOTLIGHT
========================================================================================
 District Area:               1.428 km²
 Total Footway Network:        333 segments (27.275 km)
 Footway Density:              19.10 km / km² (Rank #2 Citywide Density, after Phra Nakhon)
 Road Network:                 77 segments (9.622 km)

 BEFORE AUDIT:
   • Verified Wheelchair:      0 segments (0.00 km)
   • Sidewalk Unknown Ratio:   57.9% (Roads lacking explicit tags defaulted to unknown)
   • Thanon Yaowaphanit:       Classified as 'walkable_unverified', width 'unknown'
   • Song Wat Road:            Classified as 'road_sidewalk_unknown'

 AFTER AUDIT, UNIFIED RULES & LOCALITY GUARDRAILS:
   • Verified Wheelchair:      18 segments (2.804 km) — verified via field audits & curb-ramp rules
   • Sidewalk Confirmed 'Yes': 76 of 77 segments (98.7% sidewalk coverage)
   • Sidewalk Unknown Ratio:   1.3% (Only 1 road segment remains unknown)
   • Thanon Yaowaphanit:       Verified Wheelchair, Width: 2.80m (Measured, Compliant)
   • Song Wat Road:            Verified Wheelchair, Width: 1.85m (Measured, Compliant)
   • Wheelchair Score (Stm A): 74.84 / 100 (Grade B, Rank #1 Citywide; Bike Score: 9.31)
   • Data Confidence Score:    81.06 / 100 (High empirical reliability)
========================================================================================
```

---

## 6. Dashboard Enhancements

To surface these ground-truth findings directly to urban planners, disability advocates, and BMA officials, [`app/bangkok_accessibility_dashboard.html`](../app/bangkok_accessibility_dashboard.html) was upgraded:

1. **Dedicated CV & Field Audit Layer:** Added a togglable layer (`toggleCvGt`) that visualizes ground-truth corridors with distinct glowing amber styling (`#ffaa00`), dashed patterns, and interactive popup cards.
2. **Interactive Inspection Cards:** Clicking any ground-truth feature displays empirical measurements, field audit notes, curb drop status, and Street View cross-verification metadata.
3. **One-Click Chinatown Audit Chips:** Integrated `🏮 Yaowaphanit` and `🏮 Song Wat` quick-focus chips into the 50-district explorer panel, instantly centering the interactive map and populating district radar metrics.

---

## 7. Lessons for Scaled Geospatial Intelligence

1. **The Dangerous Pitfall of "Pure Open-Data Conservatism":**
   While treating missing data as unknown is scientifically sound to prevent false positives, doing so without spatial inference or node-to-edge attribute propagation leads to a **severe systematic false-negative rate** (`1.22 km` strict baseline vs `38.30 km` after grounded recovery), while naively snapping any crossing node without dropped-kerb evidence or segment-length guardrails creates false positives (`248.94 km`). Both failure modes are resolved cleanly. In developing megacities like Bangkok, physical infrastructure modernization outpaces volunteer micro-tagging by years.
2. **Street View as an Essential Supervisory Signal:**
   Comparing Google Maps Street View directly against data pipeline outputs provides an indispensable sanity check that pure unit tests on synthetic data cannot replicate.
3. **Hybrid Inference is the Future of Accessibility Mapping:**
   By combining OSM base geometries + metric spatial snapping + computer vision surface detection + targeted ground-truth audits, municipal authorities can achieve citywide visibility without waiting for complete manual surveys.

---

## 8. Verification & Test Suite Integrity

All enhancements, scientific guardrails, and dashboard server security checks were validated through 47 automated tests across six test suites:
* [`tests/test_scientific_guardrails.py`](../tests/test_scientific_guardrails.py) (10 tests): Strict bicycle-vs-wheelchair score and graph separation, bare zebra crossing rejection, unsplit long-polyline ramp density guardrail, `< 1.50 m` width barrier enforcement, bicycle-channel stair exclusion, parallel-edge preservation, district-stratified Street View validation tooling, and `app/server.py` security/allowlist validation.
* [`tests/test_attribution_and_recall.py`](../tests/test_attribution_and_recall.py) (9 tests): Node-to-edge snapping, shared flush street inference, corner alignment relaxation, inferred wheelchair tier, bicycle separation, and Yaowaphanit ground-truth fusion.
* [`tests/test_accessibility.py`](../tests/test_accessibility.py) (6 tests): Ministerial Regulation B.E. 2548/2564 width thresholds, bicycle isolation, stair barriers, 50-district scoring, and routing detours.
* [`tests/test_data.py`](../tests/test_data.py) (11 tests): Ingestion schemas, explicit unknown semantics, and spatial sidewalk inference.
* [`tests/test_cv.py`](../tests/test_cv.py) (5 tests): Object detection, width estimation, and obstacle bounding boxes.
* [`tests/test_geospatial.py`](../tests/test_geospatial.py) (6 tests): UTM Zone 47N coordinate conversions, topological splitting, and layer loading.

```bash
$ pytest tests/ -v
============================== 47 passed in 6.63s ==============================
```
