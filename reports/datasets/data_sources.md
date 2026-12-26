# Data Sources & Provenance Audit

**Project:** Bangkok Sidewalk Accessibility Intelligence  
**Scope:** All 50 Administrative Districts (Khet) of Bangkok (`1,567.39 km²`, OSM Relation `92277`) & Khwaeng Lumphini Pilot Area (`3.39 km²`, OSM Relation `3320984`)

---

## 1. Primary Geospatial Source: OpenStreetMap (OSM)

### 1.1 Source Metadata & Provenance
| Attribute | Value |
| :--- | :--- |
| **Source Organization** | OpenStreetMap Foundation & Contributors |
| **Extraction Interface** | Overpass API v0.7.62.11 (`https://overpass-api.de/api/interpreter`) |
| **Failover Mirrors** | `https://overpass.kumi.systems/api/interpreter`, `https://maps.mail.ru/osm/tools/overpass/api/interpreter` |
| **License** | Open Database License (ODbL) 1.0 (`https://opendatacommons.org/licenses/odbl/`) |
| **Copyright Attribution** | `© OpenStreetMap contributors` |
| **OSM Database Snapshot** | `2026-09-29T21:06:20Z` (`timestamp_osm_base`) |
| **OSM Areas Snapshot** | `2026-09-28T16:30:26Z` (`timestamp_areas_base`) |
| **Coordinate Reference System** | WGS 84 (`EPSG:4326`) raw; UTM Zone 47N (`EPSG:32647`) metric analysis |

### 1.2 Raw Data Artifacts (`data/raw/osm/`)
1. **`lumphini_boundary_raw.json`**
   * **Download Timestamp (UTC):** `2026-09-29T21:07:34.570114+00:00`
   * **Element Count:** 1 relation (`id: 3320984`, `admin_level: 8`, `name: แขวงลุมพินี`, `name:en: Lumphini Subdistrict`)
   * **Bounding Box:** South `13.7225037`, West `100.5366511`, North `13.7493997`, East `100.5529529` (Area: `3.39 km²`)
   * **Overpass QL Query:**
     ```ql
     [out:json][timeout:90];
     rel(3320984);
     out geom;
     ```

2. **`lumphini_pedestrian_network_raw.json`**
   * **Download Timestamp (UTC):** `2026-09-29T21:07:42.724283+00:00`
   * **Element Count:** 1,823 OSM elements (nodes and ways with full geometry)
   * **Captured Feature Classes:**
     * Dedicated pedestrian ways (`highway=footway`, `pedestrian`, `path`, `steps`, `living_street`)
     * Pedestrian crossings (`node["highway"="crossing"]`, `node["crossing"]`, `way["footway"="crossing"]`)
     * Curb, tactile paving, and barrier nodes (`node["kerb"]`, `node["tactile_paving"]`, `node["barrier"]`)
     * Vehicular road network (`highway=primary`, `secondary`, `tertiary`, `residential`, `service`, `unclassified`)

### 1.3 Bangkok Citywide 50-District Sources (Current Geofabrik PBF + Real Data Fusion)
* **Geofabrik Thailand OSM PBF (`download.geofabrik.de/asia/thailand-latest.osm.pbf`):** Extracted all 50 Bangkok administrative districts (`rel(92277)`, `1,567.39 km²`), yielding **218,136** roads/streets/sois (`28,423.08 km`), **23,256** footways/paths/cycleways (`3,105.08 km`), **2,656** stairways, **17,673** crossing nodes, **9,606** curb/barrier nodes, and **77** elevators. *(Supersedes the earlier 64,670-element Overpass subset.)*
* **BMA Traffy Fondue Official Public API (`publicapi.traffy.in.th/share/teamchadchart/search`):** **39,226** real Bangkok sidewalk/accessibility complaints (`10,338` open, `28,888` resolved, `2022-01-17` to `2026-12-26`) across all 50 districts, indexed alongside CV and OSM barriers in `data/processed/traffy/bangkok_traffy_obstacles.sqlite` (**45,673** obstacles).
* **Mapillary 3D Map Features (`tiles.mapillary.com`, CC-BY-SA-4.0):** **89,856** real 3D vector map features (`83,169` utility poles, `3,517` trash cans, `2,231` zebra crosswalks, `899` benches, `40` plain crosswalks) + **3,452** image IDs across 50 districts. *(Individual image thumbnail fetches via `graph.mapillary.com` returned `MLYApiException` due to token object/permission scope; no auth bypass was attempted.)*
* **Street-Level Imagery for CV Training (`3,951` photos, 50/50 districts):** **2,912** Traffy Fondue before-photos, **897** Traffy Fondue resolved after-photos, **115** KartaView CDN photos (CC-BY-SA-4.0), and **27** Panoramax photos.
* **Compact Routing & Places Bundles (`data/processed/network/`):** `bangkok_multimodal_graph.sqlite` (**424,560** nodes, **510,861** edges) and `bangkok_places_index.json.gz` (**4,518** places).

---

## 2. Regulatory & Standards Reference

| Standard | Authority | Key Thresholds Configured (`configs/config.yaml`) |
| :--- | :--- | :--- |
| **Ministerial Regulation B.E. 2548 (2005) & B.E. 2564 (2021)** | Ministry of Social Development and Human Security (MSDHS), Thailand | • Minimum unobstructed sidewalk width: **1.50 m**<br>• Preferred sidewalk width: **2.00 m**<br>• Maximum ramp slope ratio: **1:12**<br>• Maximum curb profile height: **10.0 cm** |

---

## 3. Known Data Limitations & Methodological Guardrails

1. **Incomplete Tagging ("Explicit Unknowns" Rule):**
   * Volunteer-contributed OSM features in Bangkok frequently omit secondary physical tags (`width`, `surface`, `tactile_paving`, `kerb`, `sidewalk`).
   * **Guardrail:** Missing tags are never interpreted as negative evidence. All unmapped attributes are explicitly assigned `"unknown"` (or `null` with `width_status="unknown"`).
2. **Severe Sidewalk Width Data Gap (97.9% Missing):**
   * Only **9 of 428** (2.1%) dedicated footway segments in Lumphini have a numeric `width` tag in OSM.
   * **Mitigation:** Phase 4 integrates street-level imagery (Mapillary) and computer vision segmentation to estimate unobstructed walkway width and detect surface obstacles.
3. **Separate Sidewalk Ways vs. Road Centerline Tags:**
   * Only 37 road segments carry explicit `sidewalk=yes/both/left/right` tags on the road centerline, because mappers in central Bangkok often draw sidewalks as separate parallel `highway=footway` geometries.
   * **Mitigation:** `src/data/ingest.py` (`infer_road_sidewalk_presence`) performs metric buffer (`15m–24m` in `EPSG:32647` with `relax_junction_alignment=True`) and bearing-alignment (`≤45°`, relaxed to `≤75°` at corners) spatial inference, identifying supporting footway evidence for an additional **432** Lumphini road segments (`469` total confirmed) while leaving **458** segments (`48.9%`) as `"unknown"`.
