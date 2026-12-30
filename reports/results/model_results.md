# Empirical Results: Bangkok 50-District Sidewalk Accessibility Intelligence

**Project:** Bangkok Sidewalk Accessibility Intelligence (`v0.3.0`)  
**Coverage:** All 50 Administrative Districts (Khet) of Bangkok (`1,567.39 km²`) + Khwaeng Lumphini Pilot (`3.39 km²`)  
**Primary Artifacts:** `data/processed/osm/bangkok/bangkok_districts_accessibility_scored.geojson`, `experiments/results.csv`, `experiments/bangkok_evaluation_summary.json`, `experiments/cv_training_metrics.json`, `experiments/osm_tag_enrichment_summary.json`, `experiments/bangkok_validation_metrics.json`, `experiments/traffy_summary.json`

---

## 1. Citywide Infrastructure Inventory (All 50 Bangkok Districts)

| Infrastructure Metric | Bangkok Citywide Total (Geofabrik PBF + Fusion) | Lumphini Pilot Total |
| :--- | ---: | ---: |
| **Administrative Units Evaluated** | **50 Districts (Khet)** (`1,567.39 km²`) | **1 Subdistrict (Khwaeng)** (`3.39 km²`) |
| **Dedicated Footway & Cycleway Segments** | **23,256 bbox (`3,105.08 km`) / 23,245 in 50 Khet (`3,056.80 km`)** | **428** (`42.62 km`) |
| **Verified Wheelchair-Accessible Corridors** | **44.10 km** (`323` segs, `1.44%`: `23.57` reg., `12.74` inferred ped street, `6.21` curb, `1.24` explicit OSM, `0.18` CV, `0.15` audit) | **1.35 km** (post-fusion) |
| **Walkable Unverified Paths (Explicit Unknown)** | **2,190.10 km** (`20,423` segs in 50 Khet, `71.65%`) | — |
| **Inaccessible / `<1.50 m` Barrier Paths** | **326.88 km** (`738` segs in 50 Khet, `10.69%`; `712` narrow `<1.50 m` / `730` bbox) | **1 segment** |
| **Bicycle & Shared Pedestrian-Cycle Evidence** | **495.71 km** (`1,761` segs in 50 Khet, `16.22%`, incl. `213.09 km` cycleways) | **57 segments** (`7.87 km`) |
| **Pedestrian Crossing Nodes** | **17,673 bbox / 8,440 district-joined** | **232** |
| **Stair Barriers (`highway=steps`)** | **2,656** (`31.93 km`: `2,635` un-ramped, `17` bike-channel, `4` WC-ramped) | **57** (`0.68 km`) |
| **Curb, Tactile & Physical Barrier Nodes** | **9,606 bbox / 6,974 district-joined** | **148** |
| **Mapped Elevator Nodes** | **77** | — |
| **Analyzed Road Network Segments** | **218,136 bbox (`28,423.08 km`) / 211,098 district-joined (`27,159.52 km`)** | **936** (`83.71 km`) |

---

## 2. Road Sidewalk Coverage (Geofabrik All-Roads vs. Lumphini Pilot)

Directly querying `sidewalk=yes/both/left/right` on OSM road centerlines severely undercounts Bangkok's sidewalks because mappers frequently trace sidewalks as separate parallel `highway=footway` geometries. The full Geofabrik Thailand PBF pass ingested all **218,136** drivable/shared road ways across Bangkok (including **11,622** arterial roads: `primary`, `secondary`, `tertiary`):

| Metric | Bangkok All Roads (`218,136`) | Arterial Roads (`11,622`) | Lumphini Pilot (`936`) |
| :--- | ---: | ---: | ---: |
| **Confirmed Sidewalk Presence (`sidewalk_exists='yes'`)** | **19,407 (`8.90%`)** | **5,692 (`48.98%`)** | **469 (`50.11%`)** |
| **Explicit Absence (`sidewalk_exists='no'`)** | 662 (`0.30%`) | 116 (`1.00%`) | 9 (`0.96%`) |
| **Remaining Explicit Unknown (`sidewalk_exists='unknown'`)** | 198,067 (`90.80%`) | 5,814 (`50.02%`) | 458 (`48.93%`) |
| **Coverage Lift Multiplier** | *omitted\** | *omitted\** | **12.68x** |

*\*Honesty note: In the Geofabrik PBF all-roads pass, confirmed sidewalk presence (`19,407` total / `5,692` arterials) was recorded without splitting explicit centerline tags (`explicit_osm_yes = 0`) from spatially inferred parallel footways. Rather than reporting a divide-by-zero placeholder multiplier, `coverage_lift_multiplier` and `arterial_coverage_lift_multiplier` are explicitly set to `null` in `experiments/bangkok_evaluation_summary.json`.*

---

## 3. Bangkok 50-District Accessibility Score Distribution

Across all 50 districts, Stream A **Wheelchair Accessibility Score (`0–100`)** (bicycle infrastructure strictly excluded; matched OSM/audit width-compliance domains `182 / 279` = `65.23%`) has a mean of **46.41**, median **44.72**, std **8.10**, and spatial Gini coefficient **0.0959**. Stream B **Bicycle Mobility Score (`0–100`)** is reported separately (mean **31.38**, median **26.95**). Mean OSM `data_confidence_score` is **48.88**, correlation between wheelchair score and confidence is **r = 0.5284**, and 2D quadrants classify all 50 districts into **Verified Accessible Leader (14)**, **Data-Sparse / Needs Survey (14)**, **Promising Under-Tagged (11)**, and **Mapped Priority Deficit (11)**. *(Tables below show the pre-refresh baseline from an earlier scoring wave; see `experiments/results.csv` and `experiments/bangkok_evaluation_summary.json` for the authoritative current 50-district table: Top 5 Phra Nakhon `63.35`, Samphanthawong `62.67`, Bang Sue `59.44`, Thawi Watthana `59.18`, Lat Krabang `59.08`; Bottom 5 Lat Phrao `25.59`, Wang Thonglang `28.71`, Nong Chok `32.71`, Bang Kapi `35.12`, Vadhana `36.74`.)*

### 3.1 Top 10 Districts by Stream A: Wheelchair Accessibility Score
| Rank | District (English) | District (Thai) | Wheelchair Score (`0–100`) | Grade | Data Confidence | Footway (`km`) | Verified WC (`km`) | Bicycle Score (`0–100`) | Shared Bike (`km`) |
| :---: | :--- | :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| **#1** | **Samphanthawong** | เขตสัมพันธวงศ์ | **74.88** | B (Moderate-High) | 77.66 | 27.99 | 3.30 | 23.46 | 0.54 |
| **#2** | **Phra Nakhon** | เขตพระนคร | **73.19** | B (Moderate-High) | 81.10 | 126.87 | 6.92 | 60.43 | 4.91 |
| **#3** | **Bang Rak** | เขตบางรัก | **71.65** | B (Moderate-High) | 84.82 | 56.90 | 4.63 | 23.95 | 0.90 |
| **#4** | **Pathum Wan** | เขตปทุมวัน | **70.09** | B (Moderate-High) | 82.62 | 133.58 | 9.30 | 59.83 | 14.02 |
| **#5** | **Dusit** | เขตดุสิต | **69.89** | B (Moderate-High) | 80.42 | 113.29 | 2.81 | 28.26 | 5.17 |
| **#6** | **Phasi Charoen** | เขตภาษีเจริญ | **66.75** | B (Moderate-High) | 48.98 | 58.76 | 3.13 | 24.14 | 2.19 |
| **#6** | **Pom Prap Sattru Phai** | เขตป้อมปราบศัตรูพ่าย | **66.75** | B (Moderate-High) | 76.44 | 48.06 | 1.26 | 39.13 | 1.59 |
| **#8** | **Sathon** | เขตสาทร | **65.85** | B (Moderate-High) | 75.39 | 60.69 | 1.73 | 28.30 | 1.78 |
| **#9** | **Khlong San** | เขตคลองสาน | **65.29** | B (Moderate-High) | 74.11 | 46.56 | 1.51 | 30.46 | 1.51 |
| **#10** | **Bang Kho Laem** | เขตบางคอแหลม | **64.90** | B (Moderate-High) | 69.93 | 59.88 | 0.46 | 3.99 | 0.54 |

### 3.2 Bottom 10 Priority Intervention Districts (Wheelchair Accessibility)
| Rank | District (English) | District (Thai) | Wheelchair Score (`0–100`) | Grade | Data Confidence | Footway (`km`) | Road Sidewalk Unknown (%) |
| :---: | :--- | :--- | ---: | :--- | ---: | ---: | ---: |
| **#41** | **Bang Bon** | เขตบางบอน | **50.02** | C (Moderate) | 38.12 | 38.56 | 95.0% |
| **#42** | **Rat Burana** | เขตราษฎร์บูรณะ | **48.48** | C (Moderate) | 26.25 | 16.02 | 96.5% |
| **#43** | **Bang Kapi** | เขตบางกะปิ | **48.19** | C (Moderate) | 37.34 | 61.15 | 93.2% |
| **#44** | **Sai Mai** | เขตสายไหม | **47.65** | C (Moderate) | 27.57 | 30.41 | 96.4% |
| **#45** | **Bang Khen** | เขตบางเขน | **47.60** | C (Moderate) | 39.77 | 48.15 | 95.4% |
| **#46** | **Bang Na** | เขตบางนา | **46.80** | C (Moderate) | 26.17 | 15.43 | 97.3% |
| **#47** | **Don Mueang** | เขตดอนเมือง | **42.20** | D (Low / Fragmented) | 31.35 | 40.78 | 95.4% |
| **#48** | **Wang Thonglang** | เขตวังทองหลาง | **41.69** | D (Low / Fragmented) | 28.56 | 27.30 | 95.6% |
| **#49** | **Khlong Sam Wa** | เขตคลองสามวา | **41.49** | D (Low / Fragmented) | 24.40 | 28.48 | 98.0% |
| **#50** | **Lat Phrao** | เขตลาดพร้าว | **34.00** | D (Low / Fragmented) | 21.12 | 18.38 | 94.3% |

### 3.3 Top 5 Districts by Stream B: Bicycle Mobility Score (Separated)
| Rank | District (English) | Bicycle Mobility Score (`0–100`) | Grade | Wheelchair Score (`0–100`) |
| :---: | :--- | ---: | :--- | ---: |
| **#1** | **Thawi Watthana** | **85.00** | A (High Accessibility) | 61.47 |
| **#2** | **Saphan Sung** | **75.00** | A (High Accessibility) | 55.06 |
| **#3** | **Suan Luang** | **73.07** | B (Moderate-High) | 52.75 |
| **#4** | **Bang Khun Thian** | **72.48** | B (Moderate-High) | 50.76 |
| **#5** | **Bang Khae** | **66.61** | B (Moderate-High) | 52.84 |

---

## 4. Multimodal Routing Graph & Lumphini OD Benchmark

* **All-Bangkok Compact SQLite Graph (`data/processed/network/bangkok_multimodal_graph.sqlite`):** **424,560 nodes** and **510,861 edges**, achieving **97.5% wheelchair largest-connected-component (LCC)** and **98.4% bicycle LCC**, with **54,446 edges** snapped to real Traffy Fondue obstacles for obstacle-avoiding A* routing (`src/network/multimodal_router.py`).
* **Offline Geocoding Index (`bangkok_places_index.json.gz`):** **4,518** indexed Bangkok districts, landmarks, transit stops, and named streets.
* **Lumphini Benchmark OD Suite (`experiments/od_routing_results.csv`):** Across the 5 Lumphini pilot OD pairs, wheelchair barrier-free routing avoids 100% of un-ramped stair segments (`detour_ratio` `1.0x` on park promenades `OD_01`/`OD_02`, `2.82x` at Ratchadamri `OD_04`, `14.40x` at Chidlom Skywalk `OD_03`) and honestly marks disconnected footbridge endpoints (`OD_05` Rama IV Southeast Overpass) as wheelchair-unreachable rather than snapping across un-ramped steps.

---

## 5. Real-World Obstacles, Computer Vision, Tag Enrichment & Validation

### 5.1 Traffy Fondue Citizen Reports (`experiments/traffy_summary.json`)
* **39,226 real Bangkok reports** across **50 / 50 districts** (`10,338` open, `28,888` resolved, `2022-01-17` to `2026-12-26`; `39,226` `photo_url` / `30,028` `after_photo`).
* Top categories: `vendor_encroachment` (`8,932`), `missing_or_blocked_curb_ramp` (`7,992`), `crossing_or_footbridge_hazard` (`7,099`), `parked_vehicle_on_sidewalk` (`6,611`), `damaged_or_uneven_pavement` (`5,743`), `utility_or_infrastructure_obstruction` (`1,202`), `bike_lane_obstruction` (`1,037`), `flooding_or_drainage_hazard` (`610`).
* **Indexed Obstacles SQLite (`bangkok_traffy_obstacles.sqlite`):** **45,673 total obstacles** (`39,226` Traffy + `3,251` CV + `3,196` OSM stair/narrow barriers).

### 5.2 Computer Vision & Mapillary 3D Features (`experiments/cv_training_metrics.json`)
* **Mapillary 3D Map Features (`tiles.mapillary.com`):** **89,856 features** across 50 districts (`83,169` utility poles, `3,517` trash cans, `2,231` zebra crosswalks, `899` benches, `40` plain crosswalks) + `3,452` discovered image IDs.
* **Trained `bangkok_sidewalk_multitask_v1` (`mobilenetv3_large_100`):** Trained on **3,951 real geo-tagged Bangkok photos** (`2,912` Traffy before, `897` Traffy after, `115` KartaView CDN, `27` Panoramax) labeled with Traffy reports + Mask2Former-Swin-Large-Mapillary-Vistas + SigLIP across `638` non-overlapping spatial tiles (`train=2,842 / val=589 / test=520`).
* **Performance:** Val Macro-F1 **`0.5516`** (`0.5291` at default `0.5` threshold) · Test Macro-F1 **`0.4626`** · Test Macro-AUC **`0.8473`** · Unobstructed Width MAE **`0.6614 m`**.

### 5.3 5-Fold District-Grouped LightGBM OSM Tag Enrichment (`experiments/osm_tag_enrichment_summary.json`)
* Applied across all **23,256** footways using OSM morphology, spatial density, Traffy reports, CV detections, and **89,856** Mapillary 3D features — stored strictly in separate `ml_*` columns:
  * Width regression (`n=1,895` measured): **MAE `0.8118 m`**, **RMSE `1.0119 m`**
  * Curb ramp classifier (`pos=778`): **ROC-AUC `0.9497`**, **PR-AUC `0.4273`**
  * Tactile paving classifier (`pos=172`): **ROC-AUC `0.9054`**, **PR-AUC `0.1848`**

### 5.4 180-Point Visual Validation Audit (`experiments/bangkok_validation_metrics.json`)
* **180 / 180** stratified points evaluated (`128` real KartaView/Traffy street photos + Esri z19 aerial crops; `52` Esri z19 aerial-only) using descriptive-first `Qwen/Qwen2.5-VL-7B-Instruct`.
* **Footway wheelchair verification (`n=120`):** Accuracy **`72.5%`** (`87 TN`, `30 FP`, `3 FN`, `0 TP`, F1 `0.0%`).
* **Road sidewalk inference (`n=60`):** Accuracy **`33.3%`** (`19 TN`, `38 FP`, `2 FN`, `1 TP`, F1 `4.8%`).
* **Key ground-truth takeaway:** Utility poles/trees (`103` sites) and parked vehicles (`59` sites) obstruct the vast majority of street-level sites, meaning OSM-tagged corridors frequently fail real-world wheelchair clearance without dynamic obstacle layers.
