# Data Dictionary — Processed GeoJSON Layers

**Project:** Bangkok Sidewalk Accessibility Intelligence (Phase 2 MVP)  
**Directory:** `data/processed/osm/`  
**Default Storage CRS:** WGS 84 (`EPSG:4326`)  
**Metric Analysis CRS:** WGS 84 / UTM Zone 47N (`EPSG:32647`)

---

## 1. `lumphini_boundary.geojson`
Administrative boundary polygon for Khwaeng Lumphini (`1` feature, `Polygon`, `3.39 km²`).

| Column | Type | Allowed / Example Values | Description |
| :--- | :--- | :--- | :--- |
| `osm_id` | `int` | `3320984` | OpenStreetMap relation identifier |
| `osm_type` | `str` | `"relation"` | OSM element type |
| `name` | `str` | `"แขวงลุมพินี"` | Official Thai name |
| `name_en` | `str` | `"Lumphini Subdistrict"` | Official English name |
| `admin_level` | `str` | `"8"` | OSM administrative hierarchy level (Khwaeng / Subdistrict) |
| `boundary` | `str` | `"administrative"` | Boundary category |
| `source` | `str` | `"OpenStreetMap"` | Data source attribution |
| `license` | `str` | `"ODbL 1.0"` | Open Database License 1.0 |
| `geometry` | `Polygon` | `POLYGON ((...))` | Administrative boundary geometry |

---

## 2. `lumphini_footways.geojson`
Dedicated pedestrian pathways, sidewalks, pedestrian malls, and park paths (`428` features, `LineString`, `42.62 km`).

| Column | Type | Allowed / Example Values | Description |
| :--- | :--- | :--- | :--- |
| `feature_id` | `str` | `"osm_way_24912345"` | Unique feature identifier (`osm_{type}_{id}`) |
| `osm_type` | `str` | `"way"` | OSM element type |
| `osm_id` | `int` | `24912345` | OSM way ID |
| `target_type` | `str` | `"footway"` (278), `"pedestrian_mall"` (54), `"park_path"` (48), `"sidewalk"` (48) | Normalized pedestrian infrastructure subtype |
| `sidewalk_exists` | `str` | `"yes"` (428) | Confirmed walkable pedestrian infrastructure |
| `name` | `str` | Thai name or `"unknown"` (379) | Street/path name in Thai |
| `name_en` | `str` | English name or `"unknown"` (382) | Street/path name in English |
| `surface` | `str` | `"unknown"` (294), `"paving_stones"` (61), `"asphalt"` (41), `"paved"` (16), `"concrete"` (10), `"dirt"` (3), `"metal"` (1), `"wood"` (1) | Mapped surface material |
| `width_m` | `float \| null` | `2.0`, `2.34`, `3.0`, or `null` (419) | Parsed numeric width in meters |
| `width_status` | `str` | `"measured"` (9), `"unknown"` (419) | Whether numeric width is present in OSM |
| `tactile_paving` | `str` | `"unknown"` (428), `"yes"`, `"no"` | Presence of tactile paving for visually impaired |
| `wheelchair` | `str` | `"unknown"` (426), `"designated"` (1), `"no"` (1) | Explicit OSM wheelchair accessibility tag |
| `lit` | `str` | `"unknown"` (402), `"yes"` (25), `"no"` (1) | Street lighting status |
| `incline` | `str` | `"unknown"` (427), `"up"` (1) | Longitudinal slope tag |
| `layer` | `str` | `"0"` (362), `"1"` (57), `"-1"` (5), `"2"` (2), `"2;1"` (2) | Vertical layer (`1` = skywalk/footbridge, `-1` = tunnel) |
| `bridge` | `str` | `"no"` (367), `"yes"` (51), `"viaduct"` (10) | Elevated structure indicator |
| `source` | `str` | `"OpenStreetMap"` | Provenance tag |
| `geometry` | `LineString` | `LINESTRING (...)` | Footway centerline geometry |

---

## 3. `lumphini_crossings.geojson`
Pedestrian crossing nodes and ways (`232` features: `194` `Point`, `38` `LineString`).

| Column | Type | Allowed / Example Values | Description |
| :--- | :--- | :--- | :--- |
| `feature_id` | `str` | `"osm_node_269742149"` | Unique feature identifier |
| `osm_type` | `str` | `"node"` (194), `"way"` (38) | OSM element type |
| `osm_id` | `int` | `269742149` | OSM element ID |
| `target_type` | `str` | `"pedestrian_crossing"` | Target taxonomy class |
| `name` | `str` | `"unknown"` (231) or street name | Crossing name (Thai) |
| `name_en` | `str` | `"unknown"` (231) or street name | Crossing name (English) |
| `crossing_type` | `str` | `"unknown"` (132), `"marked"` (35), `"uncontrolled"` (31), `"unmarked"` (20), `"traffic_signals"` (14) | Crossing control / marking classification |
| `traffic_signals` | `str` | `"unknown"` (146), `"no"` (66), `"yes"` (20) | Whether pedestrian traffic signals are present |
| `tactile_paving` | `str` | `"unknown"` (228), `"no"` (4), `"yes"` (0) | Tactile warning surface at crossing |
| `kerb` | `str` | `"unknown"` (229), `"lowered"` (2), `"flush"` (1) | Curb ramp profile at crossing |
| `lit` | `str` | `"unknown"` (230), `"yes"` (2) | Crossing illumination |
| `source` | `str` | `"OpenStreetMap"` | Provenance tag |
| `geometry` | `Point \| LineString` | `POINT (...)` or `LINESTRING (...)` | Crossing location or way geometry |

---

## 4. `lumphini_stairs.geojson`
Stair and step segments representing physical vertical barriers to wheeled mobility (`57` features, `LineString`, `0.68 km`).

| Column | Type | Allowed / Example Values | Description |
| :--- | :--- | :--- | :--- |
| `feature_id` | `str` | `"osm_way_..."` | Unique feature identifier |
| `osm_type` | `str` | `"way"` | OSM element type |
| `osm_id` | `int` | `...` | OSM way ID |
| `target_type` | `str` | `"stairs"` | Target taxonomy class (`highway=steps`) |
| `name` | `str` | `"unknown"` (51), `"สะพานเขียว"` (5), etc. | Stairway / footbridge name (Thai) |
| `name_en` | `str` | `"unknown"` (52), `"The Green Mile"` (5) | Stairway / footbridge name (English) |
| `step_count` | `str` | `"unknown"` (47), or integer string (`"12"`–`"54"`) | Number of steps |
| `handrail` | `str` | `"unknown"` (32), `"yes"` (25) | Presence of handrails |
| `ramp` | `str` | `"unknown"` (41), `"no"` (15), `"yes"` (1) | Presence of accompanying ramp |
| `wheelchair` | `str` | `"no"` (56), `"yes"` (1) | Wheelchair traversability (defaults to `"no"` for steps) |
| `incline` | `str` | `"unknown"` (40), `"down"` (11), `"up"` (6) | Step direction |
| `lit` | `str` | `"unknown"` (51), `"yes"` (6) | Illumination status |
| `surface` | `str` | `"unknown"` (42), `"concrete"` (8), `"paving_stones"` (3), `"metal"` (2), `"asphalt"` (1), `"paved"` (1) | Step surface material |
| `width_m` | `float \| null` | `2.34` (1) or `null` (56) | Step width in meters |
| `width_status` | `str` | `"measured"` (1), `"unknown"` (56) | Width measurement availability |
| `source` | `str` | `"OpenStreetMap"` | Provenance tag |
| `geometry` | `LineString` | `LINESTRING (...)` | Stair segment geometry |

---

## 5. `lumphini_roads_sidewalk_attributes.geojson`
Vehicular road network segments enriched with explicit and spatially inferred sidewalk presence (`936` features, `LineString`, `83.71 km`).

| Column | Type | Allowed / Example Values | Description |
| :--- | :--- | :--- | :--- |
| `feature_id` | `str` | `"osm_way_..."` | Unique feature identifier |
| `osm_type` | `str` | `"way"` | OSM element type |
| `osm_id` | `int` | `...` | OSM way ID |
| `highway` | `str` | `"service"` (718), `"residential"` (90), `"primary"` (70), `"secondary"` (33), `"tertiary"` (21), `"unclassified"` (4) | OSM road hierarchy class |
| `name` | `str` | Thai road name or `"unknown"` (733) | Road name (Thai) |
| `name_en` | `str` | English road name or `"unknown"` (739) | Road name (English) |
| `sidewalk_exists` | `str` | `"yes"` (469), `"unknown"` (458), `"no"` (9) | Sidewalk presence status (explicit + spatial evidence) |
| `sidewalk_sides` | `str` | `"unknown"` (890), `"left"` (27), `"both"` (9), `"none"` (9), `"right"` (1) | Explicitly mapped sidewalk side on road centerline |
| `surface` | `str` | `"unknown"` (767), `"asphalt"` (97), `"concrete"` (37), `"paving_stones"` (20), etc. | Roadway surface material |
| `lanes` | `str` | `"unknown"` (820), `"1"`–`"6"` | Number of vehicular lanes |
| `maxspeed_kmh` | `str` | `"unknown"` (797), `"20"`–`"60"` | Posted speed limit in km/h |
| `lit` | `str` | `"unknown"` (917), `"yes"` (15), `"no"` (4) | Roadway lighting |
| `oneway` | `str` | `"unknown"` (552), `"yes"` (332), `"no"` (51), `"-1"` (1) | One-way traffic restriction |
| `source` | `str` | `"OpenStreetMap"` | Provenance tag |
| `sidewalk_evidence` | `str` | `"insufficient_evidence"` (458), `"spatial_dedicated_sidewalk"` (295), `"spatial_parallel_footway"` (126), `"osm_tag_explicit"` (37), `"spatial_name_match"` (11), `"osm_tag_negative"` (9) | Audit trail explaining how `sidewalk_exists` was determined |
| `geometry` | `LineString` | `LINESTRING (...)` | Road centerline geometry |

---

## 6. `lumphini_pedestrian_network_combined.geojson`
Unified line network combining walkable footways, line crossings, and stair barriers for graph construction (`523` features, `LineString`, `44.10 km`).

| Column | Type | Allowed / Example Values | Description |
| :--- | :--- | :--- | :--- |
| `feature_id` | `str` | `"osm_way_..."` | Unique feature identifier |
| `network_type` | `str` | `"footway"` (278), `"stairs"` (57), `"pedestrian_mall"` (54), `"park_path"` (48), `"sidewalk"` (48), `"crossing"` (38) | Edge functional classification |
| `accessible_status` | `str` | `"walkable"` (470), `"barrier_stairs"` (52), `"barrier_narrow"` (1) | Baseline traversability class (`barrier_stairs` and `barrier_narrow` block wheelchair routing) |
| `accessibility_evidence_class` | `str` | `"walkable_unverified"` (394), `"bicycle_shared_evidence"` (61), `"barrier_stairs"` (52), `"verified_wheelchair"` (15), `"inaccessible"` (1) | Strict separation of verified wheelchair infrastructure vs. bicycle/shared-path supporting evidence and barriers |
| `bicycle` | `str` | `"yes"`, `"designated"`, `"no"`, `"unknown"` | Explicit OSM bicycle traversability tag |
| `width_m` | `float \| null` | `2.0`, `2.34`, `3.0`, or `null` (513) | Edge width in meters where known |
| `surface` | `str` | `"unknown"` (365), `"paving_stones"` (65), `"asphalt"` (50), `"concrete"` (18), `"paved"` (17), `"metal"` (3), `"dirt"` (3), `"wood"` (1) | Edge surface material |
| `geometry` | `LineString` | `LINESTRING (...)` | Edge geometry |

---

## 7. Bangkok 50-District Layers (`data/processed/osm/bangkok/`)

* **`bangkok_districts.geojson`** (`50` features, `Polygon`/`MultiPolygon`, `1,567.39 km²`): Administrative district polygons with `osm_id`, `district_code`, `name` (Thai), `name_en`, `district_name_en`, and `area_km2`.
* **`bangkok_districts_accessibility_scored.geojson`** (`50` features) & **`experiments/results.csv`**: Enriched 50-district dataset containing all physical counts (`footway_segments`, `footway_length_km`, `verified_wheelchair_km`, `bicycle_shared_km`, `cycleway_length_km`, `crossing_count`, `stair_segments`, `road_sidewalk_yes/no/unknown`, unbiased `arterial_sidewalk_*`, `traffy_obstacle_count`, `cv_verified_segments`), normalized densities, 5 wheelchair sub-scores (`subscore_coverage`, `subscore_continuity`, `subscore_crossings`, `subscore_barrier_free`, `subscore_verified_wheelchair`), separated `wheelchair_accessibility_score` (aliased as `accessibility_score`), `bicycle_mobility_score` (`0–100`), `data_confidence_score` (`0–100`), `district_quadrant`, `accessibility_grade`, and `accessibility_rank` (`1..50`).
* **Current Geofabrik PBF + Fusion Counts (gitignored local processed outputs):** **`bangkok_footways.geojson`** (`23,256` features, `3,105.08 km`), **`bangkok_stairs.geojson`** (`2,656` features), **`17,673` crossing nodes**, **`9,606` curb/tactile/barrier nodes**, **`77` elevator nodes**, **`218,136` road segments** (`28,423.08 km`), plus **`data/processed/traffy/bangkok_traffy_obstacles.sqlite`** (`45,673` indexed obstacles), **`data/processed/cv/`** (`bangkok_cv_detections.geojson.gz`, `bangkok_mapillary_map_features.parquet`, `bangkok_osm_tag_enrichment.parquet`), and **`data/processed/network/`** (`bangkok_multimodal_graph.sqlite` with `424,560` nodes / `510,861` edges, `bangkok_places_index.json.gz` with `4,518` places).
