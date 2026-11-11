# Project Definition & Scope

**Project:** Bangkok Sidewalk Accessibility Intelligence  
**Pilot Area:** Khwaeng Lumphini, Khet Pathum Wan, Bangkok, Thailand (OSM Relation `3320984`, `3.39 km²`)

---

## 1. Problem Statement
Pedestrian infrastructure in Bangkok faces severe fragmentation, narrow or obstructed walkways, un-ramped pedestrian footbridges (`highway=steps`), and inconsistent crossing protections. Municipal planners and mobility-impaired residents lack an integrated, spatially explicit dataset that separates **known infrastructure**, **physical barriers**, and **unmapped unknowns**.

## 2. Core Objectives
1. **Topological Baseline (Phase 2 MVP):** Extract and normalize OpenStreetMap pedestrian ways, crossings, stairs, and road sidewalk attributes in Khwaeng Lumphini while strictly distinguishing confirmed attributes from `"unknown"` data gaps.
2. **Network Continuity & Barrier Analysis (Phase 3):** Construct a pedestrian routing graph (`EPSG:32647`) to measure connected components, dead-ends, and wheelchair detour penalties imposed by stair segments.
3. **Street-Level Computer Vision Fusion (Phase 4):** Use street-level imagery (Mapillary) and citizen reports (Traffy Fondue) to estimate unobstructed sidewalk width (`width_m`) and detect physical obstructions (`blocked_walkway`).
4. **Regulatory Accessibility Scoring (Phase 5):** Evaluate segments against Thailand's Ministerial Regulation B.E. 2548 & B.E. 2564 accessibility standards.

## 3. Target Taxonomy (`configs/config.yaml`)
* **Directly Observable Targets:** `sidewalk_existence`, `blocked_walkway`, `stairs`, `pedestrian_crossings`, `sidewalk_width`
* **Network-Derived Target:** `sidewalk_continuity`
