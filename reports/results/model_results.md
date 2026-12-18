# Empirical Results: Bangkok 50-District Sidewalk Accessibility Intelligence

**Project:** Bangkok Sidewalk Accessibility Intelligence (`v0.3.0`)  
**Coverage:** All 50 Administrative Districts (Khet) of Bangkok (`1,567.39 km²`) + Khwaeng Lumphini Pilot (`3.39 km²`)  
**Primary Artifacts:** `data/processed/osm/bangkok/bangkok_districts_accessibility_scored.geojson`, `experiments/results.csv`, `experiments/bangkok_evaluation_summary.json`

---

## 1. Citywide Infrastructure Inventory (All 50 Bangkok Districts)

| Infrastructure Metric | Bangkok Citywide Total | Lumphini Pilot Total |
| :--- | ---: | ---: |
| **Administrative Units Evaluated** | **50 Districts (Khet)** (`1,567.39 km²`) | **1 Subdistrict (Khwaeng)** (`3.39 km²`) |
| **Unique OSM Elements Ingested** | **64,670** | **1,823** |
| **Dedicated Footway & Cycleway Segments** | **19,864** (`2,940.72 km`) | **428** (`42.62 km`) |
| **Verified Wheelchair-Accessible Corridors** | **38.30 km** (`14.05` explicit, `16.60` width/surface, `7.22` local curb, `0.44` field audit; `0.00` production CV) | **1.35 km** (post-fusion) |
| **Bicycle & Shared Pedestrian-Cycle Evidence** | **1,674 segments** (`521.05 km` total, including `197.70 km` dedicated cycleways) | **57 segments** (`7.87 km`) |
| **Pedestrian Crossings (Nodes + Ways)** | **20,216** | **232** |
| **Stair Barriers (`highway=steps`)** | **2,611** (`31.37 km`) | **57** (`0.68 km`) |
| **Curb, Tactile & Physical Barrier Nodes** | **9,367** | **148** |
| **Analyzed Road Network Segments** | **12,718** (`3,285.50 km`) | **936** (`83.71 km`) |

---

## 2. Spatial Sidewalk Inference Performance

Directly querying `sidewalk=yes/both/left/right` on OSM road centerlines severely undercounts Bangkok's sidewalks because mappers frequently trace sidewalks as separate parallel `highway=footway` geometries. Applying our metric buffer (`15m–24m` in `EPSG:32647`), relaxed corner/junction bearing alignment (`≤75°`), and shared flush street inference (`pedestrian_mall`, `living_street`) achieves a **2.62x citywide coverage lift** across all ingested roads (`12,718` roads) and a **3.26x unbiased coverage lift** on exhaustively queried arterial corridors (`11,310` `primary`/`secondary`/`tertiary` roads):

| Metric | Bangkok All Roads (`12,718`) | Unbiased Arterials (`11,310`) | Lumphini Pilot (`936`) |
| :--- | ---: | ---: | ---: |
| **Explicit OSM Centerline Tag (`osm_tag_explicit`)** | 3,039 (`23.90%`) | 2,160 (`19.10%`) | 37 (`3.95%`) |
| **Spatially Inferred from Parallel Footways & Flush Streets** | +4,912 (`+38.62%`) | +4,880 (`+43.15%`) | +432 (`+46.15%`) |
| **Total Confirmed Sidewalk Presence (`sidewalk_exists='yes'`)** | **7,951 (`62.52%`)** | **7,040 (`62.25%`)** | **469 (`50.11%`)** |
| **Explicit Absence (`sidewalk_exists='no'`)** | 535 (`4.21%`) | — | 9 (`0.96%`) |
| **Remaining Explicit Unknown (`sidewalk_exists='unknown'`)** | 4,232 (`33.28%`) | `37.25%` | 458 (`48.93%`) |
| **Coverage Lift Multiplier** | **2.62x** | **3.26x** | **12.68x** |

*Note: Local streets (`residential`, `service`, `unclassified`) are only fetched by Overpass when they already carry `sidewalk*` or `cycleway*` tags, so the arterial column isolates unbiased citywide coverage.*

---

## 3. Bangkok 50-District Accessibility Score Distribution

Across all 50 districts, Stream A **Wheelchair Accessibility Score (`0–100`)** (with bicycle infrastructure strictly excluded) has a mean of **52.52**, a median of **50.76**, a standard deviation of **9.04**, and a spatial Gini coefficient of **0.0949**. Stream B **Bicycle Mobility Score (`0–100`)** is reported separately (mean **32.05**, median **24.10**). Correlation between wheelchair score and OSM `data_confidence_score` is $r = 0.7104$ (down from $0.884$ prior to separating completeness and de-confounding metrics), while district quadrants categorize all 50 districts into **Verified Accessible Leader (18)**, **Data-Sparse / Needs Survey (18)**, **Promising Under-Tagged (7)**, and **Mapped Priority Deficit (7)**.

### 3.1 Top 10 Districts by Stream A: Wheelchair Accessibility Score
| Rank | District (English) | District (Thai) | Wheelchair Score (`0–100`) | Grade | Data Confidence | Footway (`km`) | Verified WC (`km`) | Bicycle Score (`0–100`) | Shared Bike (`km`) |
| :---: | :--- | :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| **#1** | **Samphanthawong** | เขตสัมพันธวงศ์ | **74.84** | B (Moderate-High) | 81.06 | 27.28 | 2.80 | 9.31 | 0.54 |
| **#2** | **Phra Nakhon** | เขตพระนคร | **74.74** | B (Moderate-High) | 83.36 | 119.41 | 5.58 | 22.87 | 4.55 |
| **#3** | **Pathum Wan** | เขตปทุมวัน | **71.99** | B (Moderate-High) | 83.86 | 130.40 | 6.95 | 58.29 | 15.41 |
| **#4** | **Dusit** | เขตดุสิต | **65.68** | B (Moderate-High) | 81.78 | 109.41 | 0.00 | 36.16 | 8.27 |
| **#5** | **Chatuchak** | เขตจตุจักร | **63.27** | B (Moderate-High) | 53.03 | 106.87 | 8.18 | 44.43 | 20.02 |
| **#6** | **Bang Kho Laem** | เขตบางคอแหลม | **62.33** | B (Moderate-High) | 71.92 | 58.95 | 0.38 | 3.35 | 0.54 |
| **#7** | **Khlong Toei** | เขตคลองเตย | **61.08** | B (Moderate-High) | 66.80 | 89.65 | 1.98 | 41.64 | 12.38 |
| **#8** | **Lak Si** | เขตหลักสี่ | **60.98** | B (Moderate-High) | 56.13 | 71.93 | 0.55 | 23.21 | 4.49 |
| **#9** | **Pom Prap Sattru Phai** | เขตป้อมปราบศัตรูพ่าย | **60.90** | B (Moderate-High) | 81.57 | 45.20 | 0.60 | 15.45 | 1.56 |
| **#10** | **Sathon** | เขตสาทร | **60.18** | B (Moderate-High) | 77.32 | 58.37 | 0.75 | 24.28 | 1.78 |

### 3.2 Bottom 10 Priority Intervention Districts (Wheelchair Accessibility)
| Rank | District (English) | District (Thai) | Wheelchair Score (`0–100`) | Grade | Data Confidence | Footway (`km`) | Road Sidewalk Unknown (%) |
| :---: | :--- | :--- | ---: | :--- | ---: | ---: | ---: |
| **#41** | **Bang Na** | เขตบางนา | **45.30** | C (Moderate) | 27.53 | 15.37 | 78.7% |
| **#42** | **Suan Luang** | เขตสวนหลวง | **44.89** | D (Low / Fragmented) | 41.60 | 49.77 | 54.8% |
| **#43** | **Min Buri** | เขตมีนบุรี | **43.06** | D (Low / Fragmented) | 35.03 | 41.80 | 50.7% |
| **#44** | **Bang Kapi** | เขตบางกะปิ | **42.33** | D (Low / Fragmented) | 41.89 | 60.96 | 53.6% |
| **#45** | **Bang Bon** | เขตบางบอน | **42.19** | D (Low / Fragmented) | 44.01 | 38.78 | 44.2% |
| **#46** | **Sai Mai** | เขตสายไหม | **41.39** | D (Low / Fragmented) | 33.06 | 29.91 | 47.9% |
| **#47** | **Khlong Sam Wa** | เขตคลองสามวา | **40.78** | D (Low / Fragmented) | 28.73 | 32.00 | 74.8% |
| **#48** | **Wang Thonglang** | เขตวังทองหลาง | **40.32** | D (Low / Fragmented) | 45.51 | 27.33 | 21.8% |
| **#49** | **Lat Phrao** | เขตลาดพร้าว | **37.43** | D (Low / Fragmented) | 38.00 | 18.28 | 19.6% |
| **#50** | **Nong Chok** | เขตหนองจอก | **33.15** | D (Low / Fragmented) | 28.16 | 29.23 | 83.6% |

### 3.3 Top 5 Districts by Stream B: Bicycle Mobility Score (Separated)
| Rank | District (English) | Bicycle Mobility Score (`0–100`) | Grade |
| :---: | :--- | ---: | :--- |
| **#1** | **Thawi Watthana** | **89.76** | A (High Accessibility) |
| **#2** | **Bang Khun Thian** | **89.69** | A (High Accessibility) |
| **#3** | **Bang Khae** | **75.00** | A (High Accessibility) |
| **#3** | **Saphan Sung** | **75.00** | A (High Accessibility) |
| **#5** | **Prawet** | **74.92** | B (Moderate-High) |

---

## 4. Pedestrian Network Topology & Wheelchair Routing Evaluation

When un-ramped stair segments (`2,611` stairways totaling `31.37 km` across Bangkok; `30.70 km` in the split routing graph) are removed alongside narrow walkways and dedicated cycleways (`244.57 km` total non-wheelchair-traversable) to form the strict **Wheelchair Barrier-Free Subgraph (`G_wheelchair`)**:
* **Citywide Fragmentation Impact:** Removing un-ramped stairs, sub-1.50 m narrow walkways (`94` barriers), and dedicated `cycleway` lanes splits the pedestrian graph by **+1,080 additional disconnected components** (`3,825` ambulatory $\to$ `4,905` wheelchair components), isolating pedestrian footbridges and skywalks that lack mapped elevators or ramps (`wheelchair_lcc_edge_ratio = 0.3997` / `942.00 km`, `network_continuity_index = 0.7105`).
* **Corridor Routing Verification:** Across the 5 Lumphini benchmark Origin–Destination (OD) pairs (`experiments/od_routing_results.csv`), wheelchair barrier-free routing avoids 100% of un-ramped stair segments (`detour_ratio` `1.0x` on park promenades `OD_01`/`OD_02`, `2.82x` at Ratchadamri `OD_04`, `14.40x` at Chidlom Skywalk `OD_03`) and honestly marks disconnected footbridge endpoints (`OD_05` Rama IV Southeast Overpass) as wheelchair-unreachable rather than snapping across un-ramped steps.
