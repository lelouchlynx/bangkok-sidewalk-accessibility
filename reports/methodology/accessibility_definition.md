# Accessibility Definition & Regulatory Standards

**Project:** Bangkok Sidewalk Accessibility Intelligence  
**Legal Framework:** Ministerial Regulation Prescribing the Facilities in Buildings for Disabled or Deformed Persons and Aged Persons B.E. 2548 (2005) & B.E. 2564 (2021), Ministry of Social Development and Human Security (MSDHS), Thailand.

---

## 1. Physical Dimensional Thresholds (`configs/config.yaml`)

| Parameter | Threshold | Application in Pipeline |
| :--- | :--- | :--- |
| `minimum_unobstructed_width_m` | **1.50 m** | Minimum clear width required for wheelchair passage on sidewalks and footways |
| `preferred_width_m` | **2.00 m** | Two-way wheelchair / pedestrian passing width standard |
| `max_ramp_slope_ratio` | **1:12** (`~8.3%`) | Maximum longitudinal slope for curb ramps and accessible inclines |
| `curb_profile_height_cm` | **10.0 cm** | Maximum curb drop height; crossings require `kerb=flush` or `kerb=lowered` |

---

## 2. Methodological Guardrails

1. **Explicit Unknowns (`"unknown"`):** Missing OSM tags (`width`, `surface`, `kerb`, `tactile_paving`, `sidewalk`) are never treated as compliance failures or proof of absence; they are flagged as `"unknown"` awaiting computer vision or field verification.
2. **Observable vs. Derived Separation:** Physical features (stairs, crossing markings, width) are stored at the segment/node level before computing route-level continuity or composite accessibility scores.
3. **Absolute Barrier Classification:** Any `highway=steps` segment without `ramp=yes` (`wheelchair=no`) is classified as `accessible_status="barrier_stairs"` in `lumphini_pedestrian_network_combined.geojson`, severing wheelchair connectivity across that edge.
