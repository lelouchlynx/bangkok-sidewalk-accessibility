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

### 1.3 Bangkok Citywide 50-District Raw Artifacts (`data/raw/osm/bangkok/`)
1. **`bangkok_districts_raw.json`**: **50** administrative district relations (`admin_level=6`, `boundary=administrative`) inside `rel(92277)` (`Krung Thep Maha Nakhon`).
2. **`bangkok_pedestrian_ways_raw.json`**: **25,505** dedicated pedestrian ways, sidewalks, cycleways (`highway=cycleway`, `way["cycleway"]`), steps, paths, and living streets across Bangkok.
3. **`bangkok_crossings_barriers_raw.json`**: **29,368** pedestrian crossings, curb transition nodes (`node["kerb"]`), tactile paving nodes, and physical barrier points (`node["barrier"]`).
4. **`bangkok_roads_sidewalk_raw.json`**: **12,718** arterial/collector road ways (`primary`, `secondary`, `tertiary`) and sidewalk/cycleway-tagged streets across Bangkok.
* **Total Deduplicated Citywide Elements:** **64,670** unique OSM elements.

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
