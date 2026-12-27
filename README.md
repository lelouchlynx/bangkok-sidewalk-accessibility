# Bangkok Sidewalk Accessibility Explorer

**[Live explorer](https://lelouchlynx.github.io/bangkok-sidewalk-accessibility/)** · [Full results](reports/results/model_results.md) · [Error analysis](reports/error_analysis/error_analysis.md) · [Street View audit](reports/recall_and_streetview_audit_breakthrough.md) · [App guide](app/README.md) · [Models](models/README.md)

A decision-support tool for wheelchair users, caregivers, advocates, and planners across **all 50 Bangkok districts** (~1,567.4 km²). Designed to help you **explore an area → understand recorded sidewalk conditions → spot physical and reported barriers → make more informed travel decisions** — **not** to guarantee that any route is accessible. Built from the full Geofabrik Thailand OSM extract (**218,136 roads/streets/sois**, **23,256 footways/paths/cycleways**, **2,656 stairways**, **17,673 crossings**, **77 elevators**), **39,226 live Traffy Fondue citizen reports** (through `2026-12-26`), **89,856 Mapillary 3D map features**, **3,951 real geo-tagged Bangkok street/sidewalk photos** analyzed with Mask2Former + SigLIP, a trained **MobileNetV3-Large multi-task vision model** (`.pt` + `.onnx`), **5-fold district-grouped LightGBM OSM tag enrichment**, and a **180/180 Qwen2.5-VL-7B visual validation audit**.

<p align="center">
  <img src="reports/figures/bangkok_50_districts_choropleth.png" alt="Bangkok 50-district accessibility and map detail overview" width="49%" />
  <img src="reports/figures/bangkok_district_rankings_chart.png" alt="Bangkok 50-district accessibility rankings" width="49%" />
</p>

---

## Verified Real-Data Summary

| Pillar | Status | Exact Verified Numbers |
| :--- | :---: | :--- |
| **All-Bangkok OSM Coverage** | ✅ | **50 / 50 districts** (`1,567.4 km²`) · **`218,136` roads/streets/sois** (`28,423.1 km`) · **`23,256` footways/paths/cycleways** (`3,105.1 km`) · **`2,656` stairs** · **`17,673` crossing nodes** · **`9,606` barrier/curb nodes** · **`77` elevators** |
| **Traffy Fondue City Complaints** | ✅ | **`39,226` real Bangkok reports** across **50 / 50 districts** (`10,338` open, `28,888` resolved, `2022-01-17` to `2026-12-26`, 8 Thai/English obstacle categories) + **`45,673` indexed obstacles** in SQLite (`39,226` Traffy + `3,251` CV + `2,653` OSM stairs + `543` OSM narrow `<1.50 m`) |
| **Mapillary & Street Imagery** | ✅ | **`89,856` real Mapillary 3D map features** across **50 / 50 districts** via `tiles.mapillary.com` (`83,169` utility poles, `3,517` trash cans, `2,231` zebra crosswalks, `899` benches, `40` plain crosswalks) + **`3,452` discovered Mapillary image IDs** + **`3,951` downloaded real Bangkok photos** across **50 / 50 districts** (`2,912` Traffy before, `897` Traffy after, `115` KartaView CDN, `27` Panoramax)* |
| **AI / Computer Vision Models** | ✅ | **Trained `bangkok_sidewalk_multitask_v1`** (`MobileNetV3-Large`, `.pt` `8.58 MB` fp16 + `.onnx` `16.85 MB`) on **`3,951` real labeled photos** across `638` non-overlapping spatial tiles (`train=2,842 / val=589 / test=520`): **Val Macro-F1 `0.5516`**, **Test Macro-F1 `0.4626`**, **Test Macro-AUC `0.8473`**, **Width MAE `0.6614 m`** |
| **OSM Tag Enrichment (LightGBM)** | ✅ | **5-fold district-grouped CV** across all **`23,256` footways** (stored in separate `ml_*` columns; raw OSM missingness `97.96%` width / `99.76%` wheelchair / `99.82%` kerb / `99.59%` tactile preserved transparently): **Width MAE `0.8118 m`**, **Curb Ramp ROC-AUC `0.9497` (`PR-AUC 0.4273`)**, **Tactile Paving ROC-AUC `0.9054` (`PR-AUC 0.1848`)** |
| **180-Point Accuracy Check** | ✅ | **`180 / 180` filled** in [`experiments/validation_sample_template.csv`](experiments/validation_sample_template.csv) (`128` real street+aerial, `52` Esri z19 aerial-only) audited with descriptive-first `Qwen/Qwen2.5-VL-7B-Instruct`: Footway wheelchair accuracy **`72.5%`** (`n=120`: `87 TN`, `30 FP`, `3 FN`, `0 TP` — flagging `103` pole/tree & `59` parked-vehicle barriers!); Road sidewalk inference accuracy **`33.3%`** (`n=60`) |
| **All-Bangkok Multimodal Routing** | ✅ | Compact SQLite graph (**`424,560` nodes, `510,861` edges**, `97.5%` wheelchair LCC & `98.4%` bicycle LCC, `54,446` edges snapped to Traffy obstacles) + **`4,518` offline geocode places** (`districts`, `landmarks`, `transit`, `named streets`) |

*\*Honest API note: `tiles.mapillary.com` succeeded with the `MLY|` client token (`89,856` 3D map features + `3,452` image IDs); `graph.mapillary.com/{id}` returned `MLYApiException` (object/permission scope) for individual image thumbnails, so no auth bypass was attempted and street-level pixel CV used `3,951` real Bangkok photos from Traffy Fondue, KartaView CDN, and Panoramax (`src/data/mapillary.py` is ready for any token with image-read scope).*

---

## Key Findings

- **Citywide accessibility score (Wheelchair):** Mean **`56.27 / 100`** (median **`54.80`**, Gini **`0.087`**). Top 5: **Samphanthawong (`74.88`)**, **Phra Nakhon (`73.19`)**, **Bang Rak (`71.65`)**, **Pathum Wan (`70.09`)**, **Dusit (`69.89`)**. Bottom 5: **Bang Na (`46.80`)**, **Don Mueang (`42.20`)**, **Wang Thonglang (`41.69`)**, **Khlong Sam Wa (`41.49`)**, **Lat Phrao (`34.00`)**.
- **Separate Bicycle Mobility Score:** Mean **`31.07 / 100`** (median **`26.14`**). Top 5: **Thawi Watthana (`85.00`)**, **Saphan Sung (`75.00`)**, **Suan Luang (`73.07`)**, **Bang Khun Thian (`72.48`)**, **Bang Khae (`66.61`)**. Bike lanes and `ramp:bicycle=yes` stair channels never boost wheelchair scores or enter wheelchair routing.
- **Guarded verified wheelchair network:** **`77.88 km`** after real CV fusion (`18.53 km` CV within 300 m guard + `24.26 km` guarded curb propagation + `23.62 km` regulatory width/surface + `11.32 km` explicit OSM + `0.15 km` Chinatown field audit) — with **`245` long unsplit CV-snapped ways (`255.10 km`) explicitly excluded** by the 300 m locality guardrail and **`543` sub-1.50 m narrow barriers** enforced.
- **Why even OSM-verified paths fail on the ground:** On the 180-point visual audit, utility poles/trees (`103` points) and parked vehicles (`59` points) obstructed the vast majority of street-level sites, underscoring why combining OSM + real Traffy complaints + CV detections is essential for honest navigation.

---

## Scientific Guardrails

1. **Strict mode separation:** Bicycle infrastructure (`highway=cycleway`, `bicycle=yes`, `ramp:bicycle=yes`) is scored separately and excluded from wheelchair routing.
2. **Locality guardrails:** Bare zebra crossings never certify footways, and point-snapped curb ramps or CV detections never certify unsplit ways longer than `300 m`.
3. **1.50 m regulatory minimum width:** Any footpath measured `< 1.50 m` (by OSM or CV `width_status="cv_measured"`) is enforced as `confirmed_barrier` / `inaccessible`.
4. **Honest provenance:** Raw OSM missingness (`97.96%–99.82%`) is preserved transparently. LightGBM predictions live strictly in separate `ml_*` columns (`bangkok_osm_tag_enrichment.parquet`) and never overwrite `osm_explicit` or measured fields.

---

## Tech Stack

- **Data, Geospatial & ML:** Python (`osmium`, `geopandas`, `shapely`, `pyproj`, `scipy`, `networkx`, `lightgbm`, `scikit-learn`, `torch`, `timm`, `transformers`, `onnxruntime`, `sqlite3`)
- **Models used on Colab L4 GPU:** `facebook/mask2former-swin-large-mapillary-vistas-semantic`, `google/siglip-base-patch16-384`, `timm` `mobilenetv3_large_100` (fine-tuned), `LightGBM`, `Qwen/Qwen2.5-VL-7B-Instruct`
- **Web App & API:** Vanilla HTML/CSS/JS (desktop split-pane layout with responsive mobile view), **Leaflet 1.9.4**, **Esri World Light Gray / Dark Gray / Satellite / Street Detail**, local Python server (`app/server.py`) serving low-RAM all-Bangkok A* stair-avoiding path checks (`/api/route`), viewport barriers (`/api/obstacles` with `open_only` and `narrow_width`/`narrow_sidewalk` filtering), offline geocoding (`/api/geocode`), district filtering (`/api/districts`), and validation metrics (`/api/validation`).
- **Attribution:** © **OpenStreetMap contributors (ODbL)** · **Bangkok Metropolitan Administration Traffy Fondue Public API** · **Mapillary (CC-BY-SA-4.0)** · **KartaView (CC-BY-SA-4.0)** · **Panoramax**

---

## Running Locally (8 GB RAM Friendly)

```bash
source .venv/bin/activate

# 1. Start the full all-Bangkok navigation app & live obstacles map
python app/server.py --port 8080
# Open http://127.0.0.1:8080/

# 2. Rebuild the web dashboard bundle from cached outputs
python app/build_dashboard.py

# 3. Run the full test & scientific guardrail suite
pytest tests/ -v
```
