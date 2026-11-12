# PHASE 2 — MVP

## Bangkok Sidewalk Accessibility Intelligence

**Pilot area:** Lumphini, Bangkok

### Goal

Build a small working prototype that combines:

**OSM + street imagery → sidewalk/accessibility observations → map**

### MVP targets

Start with only:

- Sidewalk existence
- Sidewalk continuity
- Blocked walkway / parked vehicles
- Stairs
- Pedestrian crossings
- Sidewalk width where measurable

Leave vendors, curb-ramp quality, slope, and the final accessibility score for later.

### Data sources

**OpenStreetMap / Overpass**
- Sidewalk / footway network
- Stairs
- Crossings
- Road information
- Network connectivity

**Mapillary**
- Street-level imagery
- Image dates / metadata
- Later CV experiments

**Traffy Fondue**
- Supporting evidence for reported sidewalk problems and obstruction hotspots

### Basic workflow

```text
Lumphini study area
        ↓
   OSM / Overpass
        ↓
 Pedestrian network
        ↓
 Mapillary imagery
        ↓
 Basic CV observations
        ↓
 Segment-level attributes
        ↓
    Accessibility map
```

### First task

**Build the OSM extraction pipeline for Lumphini.**

Output:

```text
Lumphini boundary
→ Overpass query
→ raw OSM data
→ GeoJSON
→ basic map
```

After that works, move to Mapillary.

### Important rules

- Use `unknown` when evidence is insufficient.
- Don't treat missing OSM data as proof that something doesn't exist.
- Keep timestamps for dynamic observations.
- Don't create an accessibility score yet.
- Record the source, date, license, and limitations of datasets.

### Suggested repository structure

```text
data/raw/osm/
data/raw/mapillary/
data/raw/traffy/

notebooks/
scripts/
src/
reports/
```

### Definition of success for this first step

A reproducible script can download OSM pedestrian/network data for the Lumphini pilot area and produce a usable GeoJSON dataset and map.
