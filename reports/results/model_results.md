# Empirical Results: Bangkok 50-District Sidewalk Accessibility Intelligence

**Project:** Bangkok Sidewalk Accessibility Intelligence (`v1.0.0`)  
**Coverage:** All 50 Administrative Districts (Khet) of Bangkok (`1,567.39 km²`) + Khwaeng Lumphini Pilot (`3.39 km²`)  
**Primary Artifacts:** `data/processed/osm/bangkok/bangkok_districts_accessibility_scored.geojson`, `experiments/results.csv`, `experiments/bangkok_evaluation_summary.json`

---

## 1. Citywide Infrastructure Inventory (All 50 Bangkok Districts)

| Infrastructure Metric | Bangkok Citywide Total | Lumphini Pilot Total |
| :--- | ---: | ---: |
| **Administrative Units Evaluated** | **50 Districts (Khet)** (`1,567.39 km²`) | **1 Subdistrict (Khwaeng)** (`3.39 km²`) |
| **Unique OSM Elements Ingested** | **64,670** | **1,823** |
| **Dedicated Footway & Cycleway Segments** | **19,864** (`2,940.72 km`) | **428** (`42.62 km`) |
| **Verified Wheelchair-Accessible Corridors** | **293.30 km** | **5.90 km** |
| **Bicycle & Shared Pedestrian-Cycle Evidence** | **1,716 segments** (`536.46 km`) | **61 segments** (`7.54 km`) |
| **Pedestrian Crossings (Nodes + Ways)** | **20,216** | **232** |
| **Stair Barriers (`highway=steps`)** | **2,611** (`52.95 km`) | **57** (`0.68 km`) |
| **Curb, Tactile & Physical Barrier Nodes** | **9,367** | **148** |
| **Analyzed Road Network Segments** | **12,718** (`3,285.50 km`) | **936** (`83.71 km`) |

---

## 2. Spatial Sidewalk Inference Performance

Directly querying `sidewalk=yes/both/left/right` on OSM road centerlines severely undercounts Bangkok's sidewalks because mappers frequently trace sidewalks as separate parallel `highway=footway` geometries. Applying our metric buffer (`12m–24m` in `EPSG:32647`), relaxed corner/junction bearing alignment (`≤75°`), and shared flush street inference (`pedestrian_mall`, `living_street`) achieves a **2.66x citywide coverage lift**:

| Metric | Bangkok Citywide (`12,718` Roads) | Lumphini Pilot (`936` Roads) |
| :--- | ---: | ---: |
| **Explicit OSM Centerline Tag (`osm_tag_explicit`)** | 2,995 (`23.55%`) | 37 (`3.95%`) |
| **Spatially Inferred from Parallel Footways & Flush Streets** | +4,960 (`+39.00%`) | +432 (`+46.15%`) |
| **Total Confirmed Sidewalk Presence (`sidewalk_exists='yes'`)** | **7,955 (`62.55%`)** | **469 (`50.11%`)** |
| **Explicit Absence (`sidewalk_exists='no'`)** | 536 (`4.21%`) | 9 (`0.96%`) |
| **Remaining Explicit Unknown (`sidewalk_exists='unknown'`)** | 4,227 (`33.25%`) | 458 (`48.93%`) |
| **Coverage Lift Multiplier** | **2.66x** | **12.68x** |

---

## 3. Bangkok 50-District Accessibility Score Distribution

Across all 50 districts, the composite **Accessibility Intelligence Score (`0–100`)** has a mean of **57.88**, a median of **57.41**, a standard deviation of **13.65**, and a spatial Gini coefficient of **0.1314** (while raw footway kilometer distribution across districts exhibits an inequality Gini of **0.3156**).

### 3.1 Top 10 Most Accessible Districts in Bangkok
| Rank | District (English) | District (Thai) | Score (`0–100`) | Grade | Data Confidence | Footway (`km`) | Verified WC (`km`) | Shared Bike (`km`) |
| :---: | :--- | :--- | ---: | :--- | ---: | ---: | ---: | ---: |
| **#1** | **Phra Nakhon** | เขตพระนคร | **87.45** | A (High Accessibility) | 78.42 | 119.41 | 18.63 | 4.55 |
| **#2** | **Pathum Wan** | เขตปทุมวัน | **85.39** | A (High Accessibility) | 78.76 | 130.40 | 19.77 | 15.41 |
| **#3** | **Dusit** | เขตดุสิต | **84.61** | A (High Accessibility) | 77.54 | 109.41 | 31.71 | 8.27 |
| **#4** | **Bang Rak** | เขตบางรัก | **83.47** | A (High Accessibility) | 80.15 | 54.07 | 20.00 | 0.90 |
| **#5** | **Pom Prap Sattru Phai** | เขตป้อมปราบศัตรูพ่าย | **79.77** | A (High Accessibility) | 75.60 | 45.32 | 5.93 | 1.56 |
| **#6** | **Ratchathewi** | เขตราชเทวี | **78.74** | A (High Accessibility) | 75.97 | 64.51 | 21.01 | 4.76 |
| **#7** | **Samphanthawong** | เขตสัมพันธวงศ์ | **77.80** | A (High Accessibility) | 74.66 | 27.16 | 4.37 | 0.59 |
| **#8** | **Bang Kho Laem** | เขตบางคอแหลม | **73.99** | B (Moderate-High) | 73.11 | 58.95 | 10.41 | 0.54 |
| **#9** | **Sathon** | เขตสาทร | **72.43** | B (Moderate-High) | 77.95 | 58.37 | 8.41 | 1.78 |
| **#10** | **Khlong San** | เขตคลองสาน | **71.15** | B (Moderate-High) | 76.85 | 45.96 | 3.97 | 1.51 |

### 3.2 Bottom 10 Priority Intervention Districts
| Rank | District (English) | District (Thai) | Score (`0–100`) | Grade | Data Confidence | Footway (`km`) | Road Sidewalk Unknown (%) |
| :---: | :--- | :--- | ---: | :--- | ---: | ---: | ---: |
| **#41** | **Khan Na Yao** | เขตคันนายาว | **45.52** | C (Moderate) | 44.01 | 43.86 | 69.2% |
| **#42** | **Wang Thonglang** | เขตวังทองหลาง | **45.25** | C (Moderate) | 60.29 | 27.33 | 47.9% |
| **#43** | **Chom Thong** | เขตจอมทอง | **44.70** | D (Low / Fragmented) | 42.72 | 28.87 | 68.3% |
| **#44** | **Don Mueang** | เขตดอนเมือง | **44.44** | D (Low / Fragmented) | 42.34 | 41.65 | 71.0% |
| **#45** | **Lat Phrao** | เขตลาดพร้าว | **43.69** | D (Low / Fragmented) | 62.53 | 18.28 | 44.7% |
| **#46** | **Rat Burana** | เขตราษฎร์บูรณะ | **41.50** | D (Low / Fragmented) | 36.30 | 15.60 | 75.0% |
| **#47** | **Khlong Sam Wa** | เขตคลองสามวา | **39.55** | D (Low / Fragmented) | 40.24 | 32.00 | 74.8% |
| **#48** | **Nong Chok** | เขตหนองจอก | **39.51** | D (Low / Fragmented) | 38.34 | 29.23 | 83.6% |
| **#49** | **Phra Khanong** | เขตพระโขนง | **34.93** | D (Low / Fragmented) | 26.72 | 10.14 | 84.9% |
| **#50** | **Bang Na** | เขตบางนา | **32.56** | D (Low / Fragmented) | 35.64 | 15.37 | 78.7% |

---

## 4. Pedestrian Network Topology & Wheelchair Routing Evaluation

When un-ramped stair segments (`2,611` stairways totaling `52.95 km` across Bangkok) are removed to form the strict **Wheelchair Barrier-Free Subgraph (`G_wheelchair`)**:
* **Citywide Fragmentation Impact:** Removing un-ramped stairs splits the pedestrian graph by **+286 additional disconnected components**, isolating pedestrian footbridges and skywalks that lack mapped elevators or ramps.
* **Corridor Routing Verification:** Across the 5 Lumphini benchmark Origin–Destination (OD) pairs (`experiments/od_routing_results.csv`), wheelchair barrier-free routing successfully avoids 100% of un-ramped stair segments while prioritizing `verified_wheelchair` and `bicycle_shared_evidence` corridors (such as *Sai Klang Walk* and *Lumphini Park* perimeter paths).
