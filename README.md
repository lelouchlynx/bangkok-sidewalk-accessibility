# Bangkok Sidewalk Accessibility Explorer

An interactive decision-support tool helping wheelchair users, caregivers, advocates, and urban planners understand sidewalk conditions, spot mapped and citizen-reported barriers, and make more informed travel decisions across all 50 Bangkok districts.

**[Live Explorer](https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/)** · [App & API Guide](app/README.md) · [Empirical Results](reports/results/model_results.md) · [Error Analysis](reports/error_analysis/error_analysis.md) · [Street View Audit](reports/recall_and_streetview_audit_breakthrough.md) · [Models](models/README.md)

> [!IMPORTANT]
> **Decision support, not a route guarantee.** Across Bangkok's OpenStreetMap data, **97.96%** of mapped footpaths lack width tags and **99.82%** of crossings lack curb-ramp tags — and our 180-point street-level visual audit found utility poles/trees (**103** sites) and parked vehicles (**59** sites) blocking clearance even on mapped paths. Use this explorer to anticipate barriers and compare options, never as a guarantee that a path is passable.

<p align="center">
  <img src="reports/figures/bangkok_portfolio_hero.png" alt="Bangkok Sidewalk Accessibility Explorer — 50-district overview and verified metrics" width="100%" />
</p>

---

## How the Explorer Works

Built with a desktop split-pane workbench and responsive tablet/mobile views around a clear four-step flow:

1. **Explore an area** — Search all 50 Bangkok districts (English or Thai), BTS/MRT stations, or neighborhoods, or jump straight to key hubs (`Siam & Lumphini`, `Silom`, `Yaowarat`, `Asok`, `Victory Monument`, `Bang Wa`).
2. **Understand sidewalk conditions** — Inspect each district's **Area Condition Score (`0–100`)** paired side-by-side with **Map Data Coverage (`0–100%`)**, a plain-language takeaway, verified vs. unverified path lengths, and barrier counts. Districts under `45%` coverage carry an explicit sparse-data caution so missing map records are never misread as missing sidewalks.
3. **Identify obstacles** — View permanent mapped barriers (**un-ramped stairways** and **`<1.50 m` narrow paths**) alongside **39,226** BMA Traffy Fondue citizen reports and **3,251** street-photo CV detections, with **Active & open** vs. **All (incl. resolved)** status, source, and category filters.
4. **Compare paths (advisory)** — Inspect 7 real Bangkok crossings or run custom A→B stair-avoiding estimates locally. Comparisons explicitly surface verified vs. unverified path share, roadway connectors without confirmed separate sidewalks, and reported barriers along the path.

### Hosted vs. Local Mode

- **Live Hosted Explorer (GitHub Pages):** Includes all 50 districts with paired scores & coverage, verified paths, mapped stairways & `<1.50 m` narrow barriers, lazy-loaded unverified footpaths (`~2,493 km`), a 50-district sample of reported barriers with `open_only`/source/category filters, and 7 pre-computed Bangkok crossing comparisons.
- **Full Local Server (`python app/server.py --port 8080`):** Adds viewport queries across all **`45,673`** deduplicated barriers, custom A→B stair-avoiding path checks over the `424,560`-node SQLite graph, and offline search across `4,518` Bangkok places.

---

## Verified Real-Data & Modeling Summary

- **All-Bangkok OSM Coverage:** **50 / 50 districts** (`1,567.4 km²`) — `218,136` roads/streets/sois (`28,423.1 km`), `23,256` footways/paths/cycleways (`3,105.1 km`), `2,656` stairs, `17,673` crossing nodes, `9,606` barrier/curb nodes, and `77` elevators.
- **Traffy Fondue Citizen Reports:** **`39,226` real Bangkok reports** across 50/50 districts (`10,338` open, `28,888` resolved, `2022-01-17` to `2026-12-26`, 8 Thai/English categories) plus **`45,673` deduplicated indexed barriers** in SQLite (`39,226` Traffy + `3,251` CV + `2,653` OSM stairs + `543` OSM narrow `<1.50 m`).
- **Mapillary & Street Imagery:** **`89,856` Mapillary 3D map features** across 50/50 districts via `tiles.mapillary.com` (`83,169` utility poles, `3,517` trash cans, `2,231` zebra crosswalks, `899` benches, `40` plain crosswalks), `3,452` discovered Mapillary image IDs, and **`3,951` downloaded real Bangkok photos** (`2,912` Traffy before, `897` Traffy after, `115` KartaView CDN, `27` Panoramax).*
- **Computer Vision Model (`bangkok_sidewalk_multitask_v1`):** Fine-tuned `MobileNetV3-Large` (`.pt` `8.58 MB` fp16 + `.onnx` `16.85 MB`) trained on `3,951` labeled photos across `638` non-overlapping spatial tiles (`train=2,842 / val=589 / test=520`) — **Val Macro-F1 `0.5516`**, **Test Macro-F1 `0.4626`**, **Test Macro-AUC `0.8473`**, **Width MAE `0.6614 m`**.
- **OSM Tag Enrichment (LightGBM):** 5-fold district-grouped CV across all `23,256` footways, stored strictly in separate `ml_*` columns (raw OSM missingness `97.96%` width / `99.76%` wheelchair / `99.82%` kerb / `99.59%` tactile preserved transparently) — **Width MAE `0.8118 m`**, **Curb Ramp ROC-AUC `0.9497` (`PR-AUC 0.4273`)**, **Tactile Paving ROC-AUC `0.9054` (`PR-AUC 0.1848`)**.
- **180-Point Visual Audit:** **`180 / 180` filled** in [`experiments/validation_sample_template.csv`](experiments/validation_sample_template.csv) (`128` real street+aerial, `52` Esri z19 aerial-only) audited with descriptive-first `Qwen/Qwen2.5-VL-7B-Instruct` — footway wheelchair accuracy **`72.5%`** (`n=120`: `87 TN`, `30 FP`, `3 FN`, `0 TP`; flagging `103` pole/tree & `59` parked-vehicle barriers) and road sidewalk inference accuracy **`33.3%`** (`n=60`).
- **All-Bangkok Routing Graph & Geocoder:** Compact SQLite graph (**`424,560` nodes, `510,861` edges**, `97.5%` wheelchair LCC & `98.4%` bicycle LCC, `54,446` edges snapped to Traffy obstacles) paired with **`4,518` offline geocode places** (`districts`, `landmarks`, `transit`, `named streets`).

*\*Honest API note: `tiles.mapillary.com` succeeded with the `MLY|` client token (`89,856` 3D map features + `3,452` image IDs); `graph.mapillary.com/{id}` returned `MLYApiException` (object/permission scope) for individual image thumbnails, so no auth bypass was attempted and street-level pixel CV used `3,951` real Bangkok photos from Traffy Fondue, KartaView CDN, and Panoramax (`src/data/mapillary.py` is ready for any token with image-read scope).*

---

## Key Findings

- **Citywide Wheelchair Condition Score:** Mean **`56.27 / 100`** (median **`54.80`**, Gini **`0.087`**).
  - **Top 5:** Samphanthawong (`74.88`), Phra Nakhon (`73.19`), Bang Rak (`71.65`), Pathum Wan (`70.09`), Dusit (`69.89`).
  - **Bottom 5:** Bang Na (`46.80`), Don Mueang (`42.20`), Wang Thonglang (`41.69`), Khlong Sam Wa (`41.49`), Lat Phrao (`34.00`).
- **Separate Bicycle Mobility Score:** Mean **`31.07 / 100`** (median **`26.14`**). Top 5: Thawi Watthana (`85.00`), Saphan Sung (`75.00`), Suan Luang (`73.07`), Bang Khun Thian (`72.48`), Bang Khae (`66.61`). Bike lanes and `ramp:bicycle=yes` stair channels never boost wheelchair scores or enter stair-avoiding wheelchair paths.
- **Guarded verified wheelchair network:** **`77.88 km`** after real CV fusion (`24.26 km` guarded curb propagation + `23.62 km` regulatory width/surface + `18.53 km` CV within `300 m` guard + `11.32 km` explicit OSM + `0.15 km` Chinatown field audit) — with **`245` long unsplit CV-snapped ways (`255.10 km`) explicitly excluded** by the `300 m` locality guardrail and **`543` sub-`1.50 m` narrow barriers** enforced.
- **Why even OSM-verified paths fail on the ground:** On the 180-point visual audit, utility poles/trees (`103` sites) and parked vehicles (`59` sites) obstructed the vast majority of street-level views, showing why combining OSM + real Traffy complaints + street-photo checks is essential for honest travel planning.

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

# 3. Run the full test & scientific guardrail suite (73 tests)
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
tests/          # 73 unit, integration, API security, and scientific guardrail tests
```

---

## Tech Stack, Attribution & License

- **Data, Geospatial & ML:** Python (`osmium`, `geopandas`, `shapely`, `pyproj`, `scipy`, `networkx`, `lightgbm`, `scikit-learn`, `torch`, `timm`, `transformers`, `onnxruntime`, `sqlite3`)
- **Models used on Colab L4 GPU:** `facebook/mask2former-swin-large-mapillary-vistas-semantic`, `google/siglip-base-patch16-384`, `timm` `mobilenetv3_large_100` (fine-tuned), `LightGBM`, `Qwen/Qwen2.5-VL-7B-Instruct`
- **Web App & API:** Vanilla HTML/CSS/JS (desktop split-pane layout with responsive tablet/mobile views), **Leaflet 1.9.4**, **Esri World Light Gray / Street Detail / Satellite / Dark Gray**, local Python server (`app/server.py`) serving `/api/health`, `/api/districts`, `/api/route`, `/api/obstacles` (`open_only`, `narrow_width`/`narrow_sidewalk` parity), `/api/geocode`, and `/api/validation`
- **Attribution:** © **OpenStreetMap contributors (ODbL)** · **Bangkok Metropolitan Administration Traffy Fondue Public API** · **Mapillary (CC-BY-SA-4.0)** · **KartaView (CC-BY-SA-4.0)** · **Panoramax**
- **License:** See [`LICENSE`](LICENSE) for details.
