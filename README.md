# Bangkok Sidewalk Accessibility Explorer

**Know the sidewalk before you go.**

A map-based explorer that shows wheelchair users, caregivers, and city planners where Bangkok's sidewalks are verified, where nobody knows, and where people have reported barriers. It covers all 50 districts.

**[Open the Live Explorer →](https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/)**

[App & API Guide](app/README.md) · [Empirical Results](reports/results/model_results.md) · [Error Analysis](reports/error_analysis/error_analysis.md) · [Street View Audit](reports/recall_and_streetview_audit_breakthrough.md) · [Models](models/README.md)

<p align="center">
  <img src="reports/figures/bangkok_portfolio_hero.png" alt="Bangkok Sidewalk Accessibility Explorer — 50-district overview and verified metrics" width="100%" />
</p>

---

## Why It Exists

Bangkok's map data can't answer the question *"Can I get there in a wheelchair?"* About **98%** of mapped footpaths have no recorded width, and **99.8%** of crossings don't say whether they have a curb ramp. Most routing tools fill those gaps silently.

The Explorer shows the gaps instead. It combines **OpenStreetMap**, **39,226 Traffy Fondue citizen reports**, and **street-photo computer vision**, and labels every piece of evidence as **Measured**, **Inferred**, **Reported**, or **Unknown**. That way you can see how much is actually known about a street before you rely on it.

## Who It's For

| Audience | Use it to |
| :--- | :--- |
| **Wheelchair users & caregivers** | Check an area's sidewalks and open barrier reports before a trip, and compare stair-avoiding options. |
| **Accessibility advocates** | Find documented barriers and unresolved citizen complaints, district by district. |
| **Urban planners & researchers** | Compare district condition scores with map coverage, and find places where missing data hides real deficits. |

> [!IMPORTANT]
> **Decision support, not a navigation app.** Use the Explorer to anticipate barriers and compare options. Don't treat it as proof that a path is passable. In our 180-point visual pseudo-audit (`Qwen/Qwen2.5-VL-7B-Instruct`: **128** street+aerial, **52** aerial-only), paths marked as verified footways still scored **0 TP / 30 FP** (`precision = 0.0`). Utility poles and trees (**103** sites) and parked vehicles (**59** sites) blocked clearance even on mapped paths. Always confirm conditions on the ground.

---

## How It Works

The Explorer has a split-pane layout on desktop and responsive tablet and mobile views. It follows four steps:

1. **Explore an area** — Search all 50 Bangkok districts (English or Thai), BTS/MRT stations, or neighborhoods, or jump straight to key hubs (`Siam & Lumphini`, `Silom`, `Yaowarat`, `Asok`, `Victory Monument`, `Bang Wa`).
2. **Understand sidewalk conditions** — Inspect each district's **Area Condition Score (`0–100`)** paired side-by-side with **Map Data Coverage (`0–100%`)**, a plain-language takeaway, verified vs. unverified path lengths, and barrier counts. Districts under `45%` coverage carry an explicit sparse-data caution so missing map records are never misread as missing sidewalks.
3. **Identify obstacles** — View permanent mapped barriers (**un-ramped stairways** and **`<1.50 m` narrow paths**) alongside **39,226** BMA Traffy Fondue citizen reports and **3,251** street-photo CV detections, with **Active & open** vs. **All (incl. resolved)** status, source, and category filters.
4. **Compare paths (advisory)** — Inspect 7 real Bangkok crossings or run custom A→B stair-avoiding estimates locally. Comparisons explicitly surface verified vs. unverified path share, roadway connectors without confirmed separate sidewalks, and reported barriers along the path.

### Hosted vs. Local Mode

- **Live Hosted Explorer (GitHub Pages):** Includes all 50 districts with paired **Wheelchair**, **Cycling**, and **Map Data Coverage** lenses, actual non-subtracted path class breakdowns (`44.10 km` verified WC, `2,190.10 km` walkable unverified, `326.88 km` inaccessible `<1.50 m` / `wheelchair=no`, `495.71 km` bike/shared across `3,056.80 km`), explicit **Measured / Inferred / Reported / Unknown** evidence badges, mapped stairways (`2,656` total: `2,635` un-ramped, `17` bike-channel, `4` WC-ramped) & `<1.50 m` narrow barriers, lazy-loaded unverified footpaths, a 50-district balanced sample of reported barriers (`open_only`/source/category filters, 220 Traffy open+resolved / 100 OSM / 80 CV), raw-OSM vs. post-CV width coverage, reconciled CV funnel, and 7 pre-computed 3-mode Bangkok crossing comparisons.
- **Full Local Server (`python app/server.py --port 8080`):** Adds viewport queries across all **`45,673`** deduplicated barriers, custom A→B stair-avoiding path checks over the `424,560`-node SQLite graph (with `25,043` unsafe arterial road connectors blocked, `28,584` resolved-only edges zeroed, and `O(1)` component skipping), and offline search across `4,518` Bangkok places.

---

## Under the Hood: Data & Models

- **All-Bangkok OSM Coverage:** **50 / 50 districts** (`1,567.39 km²`) — `218,136` bbox road ways (`28,423.1 km`; `211,098` polygon-joined district `road_segments`), `23,256` bbox footways/paths/cycleways (`3,056.8 km`; `23,245` polygon-joined inside the 50 Khet boundaries, Δ=11 perimeter ways), `2,656` stairs, `17,673` crossing nodes, `9,606` barrier/curb nodes, and `77` elevators.
- **Traffy Fondue Citizen Reports:** **`39,226` real Bangkok reports** across 50/50 districts (`10,338` unique open, `28,888` resolved, `2022-01-17` to `2026-12-26`, 8 Thai/English categories) plus **`45,673` deduplicated indexed barriers** in SQLite (`39,226` Traffy + `3,251` CV + `3,196` OSM stair/narrow barriers).
- **Mapillary & Street Imagery:** **`89,856` Mapillary 3D map features** across 50/50 districts via `tiles.mapillary.com` (`83,169` utility poles, `3,517` trash cans, `2,231` zebra crosswalks, `899` benches, `40` plain crosswalks), `3,452` discovered Mapillary image IDs, and **`3,951` downloaded real Bangkok photos** (`2,912` Traffy before, `897` Traffy after, `115` KartaView CDN, `27` Panoramax).*
- **Computer Vision Model (`bangkok_sidewalk_multitask_v1`):** Fine-tuned `MobileNetV3-Large` (`.pt` `8.58 MB` fp16 + `.onnx` `16.85 MB`) trained on `3,951` labeled photos across `638` non-overlapping spatial tiles (`train=2,842 / val=589 / test=520`) — **Val Macro-F1 `0.5516`**, **Test Macro-F1 `0.4626`**, **Test Macro-AUC `0.8473`**, **Width MAE `0.6614 m`**.
- **OSM Tag Enrichment (LightGBM):** 5-fold district-grouped CV across all `23,256` footways, stored strictly in separate `ml_*` columns (raw OSM missingness `97.96%` width / `99.76%` wheelchair / `99.82%` kerb / `99.59%` tactile preserved transparently) — **Width MAE `0.8118 m`**, **Curb Ramp ROC-AUC `0.9497` (`PR-AUC 0.4273`)**, **Tactile Paving ROC-AUC `0.9054` (`PR-AUC 0.1848`)**.
- **180-Point Visual Audit (weak VLM pseudo-labels):** **`180 / 180` filled** in [`experiments/validation_sample_template.csv`](experiments/validation_sample_template.csv) (`128` real street+aerial, `52` Esri z19 aerial-only) audited with descriptive-first `Qwen/Qwen2.5-VL-7B-Instruct` — footway wheelchair **`0 TP / 30 FP / 3 FN / 87 TN`** (`precision = 0.0`, `recall = 0.0`, `72.5%` raw accuracy driven by TN majority; flagging `103` pole/tree & `59` parked-vehicle barriers) and road sidewalk inference **`n=48`** (`12` `predicted_sidewalk_exists='unknown'` excluded from binary negatives; `1 TP / 38 FP / 1 FN / 8 TN`, `precision = 2.56%`, `recall = 50.0%`, `acc = 18.75%`). Requires human field confirmation before publication claims.
- **All-Bangkok Routing Graph & Geocoder:** Compact SQLite graph (**`424,560` nodes, `510,861` edges**, `25,043` unsafe arterial `is_road_conn=1` edges blocked for wheelchairs, `12,799` `tertiary` connectors penalized `2.5×` with warnings, `28,584` resolved-only SQLite `obs_sev <= 0.45` edges zeroed, `O(1)` per-mode connected-component skipping) paired with **`4,518` offline geocode places** (`districts`, `landmarks`, `transit`, `named streets`).

*\*Honest API note: `tiles.mapillary.com` succeeded with the `MLY|` client token (`89,856` 3D map features + `3,452` image IDs); `graph.mapillary.com/{id}` returned `MLYApiException` (object/permission scope) for individual image thumbnails, so no auth bypass was attempted and street-level pixel CV used `3,951` real Bangkok photos from Traffy Fondue, KartaView CDN, and Panoramax (`src/data/mapillary.py` is ready for any token with image-read scope).*

---

## Key Findings

- **Citywide Wheelchair Condition Score (recalibrated, de-confounded, matched width-compliance domains):** Mean **`46.41 / 100`** (median **`44.72`**, std **`8.10`**, Gini **`0.0959`**, `r(score, confidence) = 0.5284`; Spearman vs. pre-fix `0.5893`; mean LCC `ped 0.1117 / wc 0.0917`; quadrants: `14` Verified Leader / `14` Data-Sparse / `11` Promising Under-Tagged / `11` Mapped Priority Deficit). Only the 4 districts previously affected by mixed OSM/CV width-compliance numerators shifted (`Bang Rak`: `48.40 → 46.66`, `Prawet`: `51.80 → 44.80`, `Ratchathewi`: `49.32 → 44.65`, `Din Daeng`: `45.44 → 41.94`).
  - **Top 5:** Phra Nakhon (`63.35`), Samphanthawong (`62.67`), Bang Sue (`59.44`), Thawi Watthana (`59.18`), Lat Krabang (`59.08`).
  - **Bottom 5:** Lat Phrao (`25.59`), Wang Thonglang (`28.71`), Nong Chok (`32.71`), Bang Kapi (`35.12`), Vadhana (`36.74`).
  - *Score sensitivity & coverage caveat:* `subscore_coverage` measures the Bayesian-shrunk *known arterial sidewalk-tag ratio* (`~50%` remain unknown; mean `82.74`, SD `8.60`, weighted SD `~1.3 pts`), so it flattens rather than resolves unknown coverage. Rankings remain sensitive to mapping and reporting density: the verified-wheelchair subscore carries the largest weighted variance (SD `31.86`), while open Traffy reports per mapped km penalize sparsely mapped districts (all bottom-5 districts have `verified = 0` and confidence `20–36`).
- **Separate Bicycle Mobility Score:** Mean **`31.38 / 100`** (median **`26.95`**). Top 5: Thawi Watthana (`85.00`), Saphan Sung (`75.00`), Suan Luang (`72.93`), Bang Khun Thian (`72.48`), Bang Khae (`66.49`). Bike lanes and `ramp:bicycle=yes` stair channels (`495.71 km` / `1,761` district-joined segments, including `213.09 km` cycleways) never boost wheelchair scores or enter stair-avoiding wheelchair paths.
- **Actual 50-District Path Classification Totals (`3,056.80 km` / `23,245` ways; zero subtraction):**
  - `verified_wheelchair`: **`44.10 km`** (`323` segs, `1.44%`) — **Measured `25.14 km` (`192` segs)** vs. **Inferred `18.95 km` (`131` segs)**
  - `walkable_unverified`: **`2,190.10 km`** (`20,423` segs, `71.65%`) — explicit **Unknown**
  - `inaccessible` (`<1.50 m` / `wheelchair=no`): **`326.88 km`** (`738` segs, `10.69%`)
  - `bicycle_shared_evidence`: **`495.71 km`** (`1,761` segs, `16.22%`, incl. `213.09 km` dedicated `cycleway`)
  - Separate `highway=steps` stair layer: **`31.93 km`** (`2,656` stairways: `2,635` un-ramped, `17` `ramp:bicycle=yes` bike-channel only, `4` wheelchair-ramped).
  - *Bbox layer totals (`23,256` ways, `3,105.08 km`, Δ=11 perimeter ways):* `44.10 km` verified WC, `2,200.45 km` unverified, `327.46 km` inaccessible, `533.08 km` bike/shared.
- **Guarded verified wheelchair network:** **`44.10 km`** (`323` segments; `0` `inaccessible → verified_wheelchair` or `walkable_unverified` regressions) after obstacle-gated CV fusion:
  - `23.57 km` (`151` segs) `regulatory_width_and_surface` *(Measured)*
  - `12.74 km` (`81` segs) `osm_inferred_pedestrian_street` *(Inferred — distinct from explicit OSM tags)*
  - `6.21 km` (`50` segs) `node_curb_propagation` *(Inferred — `14` long unsplit curb ways excluded)*
  - `1.24 km` (`35` segs) `osm_explicit` *(Measured — explicit `wheelchair=yes/designated` or ramped stairs)*
  - `0.18 km` (`4` segs) `cv_detection` *(Measured — unblocked, **`0` with `traffy_open_count > 0`**)*
  - `0.15 km` (`2` segs) `ground_truth_audit` *(Measured — Chinatown field checks)*
  - **Active Traffy overlap disclosure:** While `0` CV-promoted segments have open Traffy reports, **`72` non-CV `verified_wheelchair` segments** still carry `traffy_open_count > 0` (`33` `node_curb_propagation`, `25` `osm_inferred_pedestrian_street`, `7` `regulatory_width_and_surface`, `5` `osm_explicit`, `2` `ground_truth_audit`) and are flagged on map tooltips.
  - **Reconciled CV Funnel & Raw vs. Post-CV Width Coverage:** Raw OSM width missingness stays untouched at **`97.96%`** (`474 / 23,256` raw OSM measured). Post-CV & audit observed width reaches **`1,122` (`4.82%`: `474` OSM + `2` field audit + `646` guarded CV; `95.18%` still unknown)**. Across CV stages: `3,951` photos evaluated → `3,251` SQLite CV records (`2,628` active open + `623` `traffy_after` resolved) & `2,473` CV-matched footways (legacy `cv_verified`; `2,315` obstacle-flagged) → `646` guarded CV widths (`630` `<1.50 m` narrow barriers + `16` `≥1.50 m` unblocked, vs. `1,420` pre-guardrail raw candidates) → **`4` segments (`0.18 km`)** CV wheelchair-certified. Pedestrian width compliance uses strictly matched domains: OSM/audit **`182 / 279` (`65.23%`)**, CV **`16 / 622` (`2.57%`)**, unknown **`20,557`**.
- **Why even OSM-verified paths fail on the ground:** In the same weak VLM pseudo-audit that scored **`0 TP / 30 FP`** on verified footways (`128` street+aerial, `52` aerial-only), utility poles/trees (`103` sites) and parked vehicles (`59` sites) were frequently flagged, illustrating why combining OSM + real Traffy complaints + obstacle-gated street-photo checks — plus human field confirmation — is essential for honest travel planning.
- **Reproducibility note:** Core geospatial, scoring, routing, API, and dashboard code are fully reproducible locally (`pytest`: 82 tests). Note that Colab Stage C1–C6 GPU training/graph-compile scripts used to produce the cached `models/*`, `data/processed/cv/*`, and `data/processed/network/bangkok_multimodal_graph.sqlite` artifacts are not currently checked into this repository; `pyarrow` is declared in `pyproject.toml`/`requirements.txt` for loading `bangkok_osm_tag_enrichment.parquet`.

<p align="center">
  <img src="reports/figures/bangkok_50_districts_choropleth.png" alt="Bangkok 50-district Area Condition Score and Map Data Coverage overview" width="49%" />
  <img src="reports/figures/bangkok_district_rankings_chart.png" alt="Bangkok 50-district wheelchair condition rankings paired with data coverage" width="49%" />
</p>

<details>
<summary><strong>View diagnostic charts (mode separation &amp; evidence breakdown)</strong></summary>
<br />
<p align="center">
  <img src="reports/figures/bangkok_wheelchair_vs_bicycle_quadrant.png" alt="Wheelchair accessibility vs bicycle mobility and mapping completeness quadrant" width="49%" />
  <img src="reports/figures/bangkok_evidence_and_barriers_breakdown.png" alt="Verified wheelchair vs bicycle evidence, OSM missingness, and routing detours" width="49%" />
</p>
</details>

---

## Scientific Guardrails

1. **Strict mode separation:** Bicycle infrastructure (`highway=cycleway`, `bicycle=yes`, `ramp:bicycle=yes`) is scored separately and excluded from wheelchair scoring and stair-avoiding path checks.
2. **Locality guardrails:** Bare zebra crossings never certify footways, and point-snapped curb ramps or CV detections never certify unsplit ways longer than `300 m`.
3. **1.50 m regulatory minimum width:** Following Thailand's Ministerial Regulation B.E. 2548 (2005) & B.E. 2564 (2021), any footpath measured `< 1.50 m` (by OSM or CV `width_status="cv_measured"`) is enforced as `confirmed_barrier` / `inaccessible`.
4. **Honest provenance:** Raw OSM missingness (`97.96%–99.82%`) is preserved transparently. LightGBM predictions stay strictly in separate `ml_*` columns (`bangkok_osm_tag_enrichment.parquet`) and never overwrite `osm_explicit` or measured fields.

---

## Quick Start

```bash
source .venv/bin/activate

# 1. Launch the full local Explorer & live barrier/path API
python app/server.py --port 8080
# Open http://127.0.0.1:8080/

# 2. Rebuild the standalone Explorer bundle from cached outputs
python app/build_dashboard.py

# 3. Run the full test & scientific guardrail suite (82 tests)
pytest tests/ -v

# 4. Re-run the citywide processing pipeline using cached raw OSM data
python scripts/run_bangkok_pipeline.py --skip-download
```

## Repository Structure

```text
app/            # Frontend source (web/), bundle builder, local API server, compiled Explorer HTML
src/            # Core pipeline: data, geospatial, accessibility, computer_vision, network, evaluation, visualization
scripts/        # End-to-end OSM extraction and 50-district pipeline runners
experiments/    # Verified metrics JSON/CSV summaries and 180-point validation sheet
models/         # Trained MobileNetV3-Large weights (.pt + .onnx) and model card
reports/        # Empirical results, error analysis, Street View audit, and diagnostic figures
tests/          # 82 unit, integration, API security, and scientific guardrail tests
```

---

## Tech Stack, Attribution & License

- **Data, Geospatial & ML:** Python (`osmium`, `geopandas`, `shapely`, `pyproj`, `scipy`, `networkx`, `lightgbm`, `scikit-learn`, `torch`, `timm`, `transformers`, `onnxruntime`, `sqlite3`)
- **Models used on Colab L4 GPU:** `facebook/mask2former-swin-large-mapillary-vistas-semantic`, `google/siglip-base-patch16-384`, `timm` `mobilenetv3_large_100` (fine-tuned), `LightGBM`, `Qwen/Qwen2.5-VL-7B-Instruct`
- **Web App & API:** Vanilla HTML/CSS/JS (desktop split-pane layout with responsive tablet/mobile views), **Leaflet 1.9.4**, **Esri World Light Gray / Street Detail / Satellite / Dark Gray**, local Python server (`app/server.py`) serving `/api/health`, `/api/districts`, `/api/route`, `/api/obstacles` (`open_only`, `narrow_width`/`narrow_sidewalk` parity), `/api/geocode`, and `/api/validation`
- **Attribution:** © **OpenStreetMap contributors (ODbL)** · **Bangkok Metropolitan Administration Traffy Fondue Public API** · **Mapillary (CC-BY-SA-4.0)** · **KartaView (CC-BY-SA-4.0)** · **Panoramax**
- **License:** See [`LICENSE`](LICENSE) for details.
