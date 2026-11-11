# Phase 2 Baseline Report: OpenStreetMap Pedestrian Infrastructure in Lumphini

**Project:** Bangkok Sidewalk Accessibility Intelligence  
**Pilot Area:** Khwaeng Lumphini, Khet Pathum Wan, Bangkok (`3.39 km²`, OSM Relation `3320984`)  
**Pipeline Version:** `0.2.0-phase2-mvp`

---

## 1. Executive Summary

Phase 2 establishes a reproducible, audit-grade OpenStreetMap (OSM) baseline for **Khwaeng Lumphini**, encompassing major arterial corridors (Rama IV, Witthayu/Wireless, Ratchadamri, Phloen Chit, Sarasin), Lumphini Park, elevated skywalks (The Green Mile), and residential/commercial sub-sois.

Key empirical findings from the 1,823 ingested OSM elements:
1. **Dedicated Pedestrian Network:** **428** footway/sidewalk segments totaling **42.62 km** (44.10 km when combined with way crossings and stairs).
2. **Physical Mobility Barriers (Stairs):** **57** stair segments (**0.68 km**), primarily at pedestrian overpass bridges and skywalk transitions, with only **1** segment mapped as having an accompanying ramp (`ramp=yes`).
3. **Pedestrian Crossings:** **232** crossings (`194` point nodes, `38` way segments), of which only **8.6%** (`20`) are explicitly tagged as signalized and **0** have confirmed tactile paving (`tactile_paving=yes`).
4. **Spatial Sidewalk Inference on Roads:** Direct centerline tags (`sidewalk=*`) exist on only **46** of **936** road segments (`4.9%`). By incorporating spatial buffer and bearing-alignment evidence from adjacent dedicated footway geometries, confirmed sidewalk coverage increases from **3.9%** (`37` segments) to **43.3%** (`405` segments), while **55.8%** (`522` segments, mostly private/service lanes) remain explicitly `"unknown"`.
5. **The Sidewalk Width Gap:** **97.9%** (`419` of `428`) of footway segments lack width measurements in OSM, proving that OSM alone cannot verify compliance with Thailand's **1.50 m** minimum unobstructed width regulation (Ministerial Regulation B.E. 2548/2564).

---

## 2. Empirical Inventory Breakdown

### 2.1 Dedicated Footways & Sidewalks (`428` segments, `42.62 km`)
| Subtype (`target_type`) | Segments | Share (%) | Description |
| :--- | ---: | ---: | :--- |
| `footway` | 278 | 65.0% | General footpaths, skywalk links, and unmarked walkways |
| `pedestrian_mall` | 54 | 12.6% | Plazas and pedestrianized zones (`highway=pedestrian`) |
| `park_path` | 48 | 11.2% | Internal trails (`highway=path`), primarily inside Lumphini Park |
| `sidewalk` | 48 | 11.2% | Explicitly tagged roadside sidewalks (`footway=sidewalk`) |
| **Total** | **428** | **100.0%** | **42.62 km** (`EPSG:32647`) |

* **Surface Distribution:** `unknown` (`294`, `68.7%`), `paving_stones` (`61`, `14.3%`), `asphalt` (`41`, `9.6%`), `paved` (`16`, `3.7%`), `concrete` (`10`, `2.3%`), `dirt` (`3`, `0.7%`), `metal` (`1`), `wood` (`1`).
* **Vertical Layering:** `362` segments at ground level (`layer=0`), `59` elevated segments (`layer=1` or `2`, including `51` bridges and `10` viaducts), and `5` underground connections (`layer=-1`).

### 2.2 Stairs & Vertical Barriers (`57` segments, `0.68 km`)
* **Wheelchair Impact:** `56` of `57` stairways (`98.2%`) are non-traversable for wheelchair users (`wheelchair=no`).
* **Handrails & Ramps:** `25` segments (`43.9%`) have `handrail=yes` mapped; `32` (`56.1%`) are `unknown`. Only `1` segment is tagged `ramp=yes`, `15` are `ramp=no`, and `41` are `unknown`.

### 2.3 Pedestrian Crossings (`232` features)
| Crossing Type (`crossing_type`) | Count | Share (%) | Signalized (`traffic_signals=yes`) |
| :--- | ---: | ---: | ---: |
| `unknown` | 132 | 56.9% | 6 |
| `marked` | 35 | 15.1% | 0 |
| `uncontrolled` | 31 | 13.4% | 0 |
| `unmarked` | 20 | 8.6% | 0 |
| `traffic_signals` | 14 | 6.0% | 14 |
| **Total** | **232** | **100.0%** | **20 (8.6%)** |

* **Curb & Tactile Attributes:** `229` crossings (`98.7%`) have `kerb=unknown` (`2` `lowered`, `1` `flush`), and `228` (`98.3%`) have `tactile_paving=unknown` (`4` `no`, `0` `yes`).

---

## 3. Spatial Sidewalk Inference on Vehicular Roads

In `src/data/ingest.py` (`infer_road_sidewalk_presence`), roads with `sidewalk_exists="unknown"` are projected to UTM Zone 47N (`EPSG:32647`) and buffered dynamically by road hierarchy (`18 m` for primary/secondary, `15 m` for tertiary, `12 m` for residential/service). Supporting evidence from `lumphini_footways.geojson` upgrades `sidewalk_exists` to `"yes"` under three hierarchical criteria:

| Evidence Category (`sidewalk_evidence`) | Resulting `sidewalk_exists` | Segments | Share (%) |
| :--- | :---: | ---: | ---: |
| `osm_tag_explicit` (`sidewalk=yes/both/left/right`) | `yes` | 37 | 4.0% |
| `spatial_dedicated_sidewalk` (intersects `footway=sidewalk` in buffer) | `yes` | 273 | 29.2% |
| `spatial_parallel_footway` (parallel within `≤45°` & `≥8m` or `≥25%` length) | `yes` | 84 | 9.0% |
| `spatial_name_match` (matching Thai/English road & footway name) | `yes` | 11 | 1.2% |
| `osm_tag_negative` (`sidewalk=no/none`) | `no` | 9 | 1.0% |
| `insufficient_evidence` (no tag and no qualifying adjacent footway) | `unknown` | 522 | 55.8% |
| **Total Road Segments (`83.71 km`)** | — | **936** | **100.0%** |

---

## 4. Implications for Next Phases

1. **Network Graph & Barrier Routing (`src/network/`):** With `466` walkable edges and `57` stair barrier edges in `lumphini_pedestrian_network_combined.geojson`, Phase 3 will quantify network fragmentation and detour penalties caused by stairs when routing wheelchair users vs. ambulatory pedestrians.
2. **Computer Vision & Street-Level Imagery (`src/computer_vision/`):** Because **97.9%** of footways lack width data and OSM does not capture dynamic obstructions (vendor stalls, utility poles, parked motorcycles), street-level imagery analysis is essential before computing Ministerial Regulation B.E. 2548/2564 accessibility compliance scores.
