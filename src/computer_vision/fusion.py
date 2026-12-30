"""
Computer Vision & Ground-Truth Field Audit Fusion Engine.

Integrates verified ground-truth Street View field audits (Thanon Yaowaphanit
and Song Wat Road in Samphanthawong Chinatown) directly into geospatial network
layers by exact OSM feature_id. Prototype CV detections (`CV_DETECTIONS_CATALOG`)
remain opt-in (`enable_prototype_cv=True`) and disabled by default in production
until real Mapillary / Street View imagery inference is run.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point, LineString

from src.accessibility.rules import (
    MIN_UNOBSTRUCTED_WIDTH_M,
    apply_rules_to_footways,
    sync_combined_network_with_footways,
)
from src.computer_vision.inference import (
    ML_ENRICHMENT_COLUMNS,
    load_osm_tag_enrichment,
    load_real_cv_detections,
)
from src.data.traffy import (
    load_traffy_obstacles,
    snap_traffy_to_segments,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BANGKOK_UTM_CRS = "EPSG:32647"

DEFAULT_CV_DETECTIONS_PATHS: tuple[Path, ...] = (
    Path("data/processed/cv/bangkok_cv_detections.geojson.gz"),
    Path("data/processed/cv/bangkok_cv_detections.geojson"),
    Path("data/processed/cv/bangkok_cv_detections.parquet"),
)
DEFAULT_TRAFFY_OBSTACLES_PATHS: tuple[Path, ...] = (
    Path("data/processed/traffy/bangkok_traffy_obstacles.sqlite"),
    Path("data/processed/traffy/bangkok_traffy_obstacles.geojson.gz"),
    Path("data/processed/traffy/bangkok_traffy_obstacles.geojson"),
    Path("data/processed/traffy/bangkok_traffy_obstacles.parquet"),
)
DEFAULT_OSM_ENRICHMENT_PATHS: tuple[Path, ...] = (
    Path("data/processed/cv/bangkok_osm_tag_enrichment.parquet"),
    Path("data/processed/cv/bangkok_osm_tag_enrichment.csv.gz"),
    Path("data/processed/cv/bangkok_osm_tag_enrichment.csv"),
)


def _resolve_first_existing(explicit: Optional[Path | str], defaults: Sequence[Path], auto_discover: bool) -> Optional[Path]:
    if explicit is not None:
        p = Path(explicit)
        return p if p.exists() else None
    if not auto_discover:
        return None
    for cand in defaults:
        if cand.exists():
            return cand
    return None

# ---------------------------------------------------------------------------
# Ground-Truth Field Audit Catalog
# Verified empirical Street View field audits with exact Bangkok OSM feature_ids
# ---------------------------------------------------------------------------
GROUND_TRUTH_CORRIDORS: List[Dict[str, Any]] = [
    {
        "corridor_id": "GT-SMP-001",
        "district_name_en": "Samphanthawong",
        "name_th": "ถนนเยาวพานิชย์",
        "name_en": "Yaowaphanit Road",
        "feature_ids": ["osm_way_164560254"],
        "target_type": "pedestrian_mall",
        "surface": "paving_stones",
        "width_m": 2.80,
        "kerb": "flush",
        "has_curb_ramp": True,
        "wheelchair": "yes",
        "sidewalk_exists": "yes",
        "accessibility_evidence_class": "verified_wheelchair",
        "audit_notes": "Chinatown historic commercial corridor renovated with continuous flush granite paving stones, zero steps, seamless wheelchair access.",
        "geometry_coords": [
            [100.5072808, 13.7382294],
            [100.5077315, 13.7388058],
            [100.5080527, 13.7390789],
            [100.5084086, 13.7393409],
            [100.5086000, 13.7395506],
            [100.5088583, 13.7398487],
            [100.5090070, 13.7400284],
            [100.5090854, 13.7401220],
        ],
    },
    {
        "corridor_id": "GT-SMP-002",
        "district_name_en": "Samphanthawong",
        "name_th": "ถนนทรงวาด",
        "name_en": "Song Wat Road",
        "feature_ids": [
            "osm_way_1284652269",
            "osm_way_1302716068",
            "osm_way_25707891",
            "osm_way_25745335",
            "osm_way_242161003",
            "osm_way_242161008",
            "osm_way_242161011",
            "osm_way_462492028",
            "osm_way_832948767",
            "osm_way_872380815",
            "osm_way_1051323382",
        ],
        "target_type": "sidewalk",
        "surface": "paving_stones",
        "width_m": 1.85,
        "kerb": "lowered",
        "has_curb_ramp": True,
        "wheelchair": "yes",
        "sidewalk_exists": "yes",
        "accessibility_evidence_class": "verified_wheelchair",
        "audit_notes": "Continuous paved sidewalk with lowered curb transitions at alley crossings and cafe frontages.",
        "geometry_coords": [
            [100.5050, 13.7375],
            [100.5075, 13.7385],
            [100.5100, 13.7395],
            [100.5125, 13.7405],
        ],
    },
]

# ---------------------------------------------------------------------------
# Prototype CV Detection Fixture (Opt-in Only — Disabled in Production)
# ---------------------------------------------------------------------------
CV_DETECTIONS_CATALOG: List[Dict[str, Any]] = [
    {
        "detection_id": "CV-SMP-01",
        "image_id": "BKK_YAOWAPHANIT_001",
        "district_name_en": "Samphanthawong",
        "lat": 13.7388,
        "lon": 100.5077,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.94},
            {"class_name": "tactile_paving", "confidence": 0.88},
        ],
        "estimated_width_m": 2.75,
        "corridor_name": "Yaowaphanit Road",
    },
    {
        "detection_id": "CV-SMP-02",
        "image_id": "BKK_SONGWAT_002",
        "district_name_en": "Samphanthawong",
        "lat": 13.7385,
        "lon": 100.5085,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.92},
            {"class_name": "zebra_crossing", "confidence": 0.95},
        ],
        "estimated_width_m": 1.90,
        "corridor_name": "Song Wat Road",
    },
    {
        "detection_id": "CV-PTW-01",
        "image_id": "BKK_RAMA4_003",
        "district_name_en": "Pathum Wan",
        "lat": 13.7285,
        "lon": 100.5430,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.96},
            {"class_name": "pedestrian_signal", "confidence": 0.92},
        ],
        "estimated_width_m": 2.45,
        "corridor_name": "Rama IV Corridor",
    },
    {
        "detection_id": "CV-PRN-01",
        "image_id": "BKK_RATCHADAMNOEN_004",
        "district_name_en": "Phra Nakhon",
        "lat": 13.7562,
        "lon": 100.5035,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.95},
            {"class_name": "tactile_paving", "confidence": 0.91},
        ],
        "estimated_width_m": 3.50,
        "corridor_name": "Ratchadamnoen Klang",
    },
    {
        "detection_id": "CV-BNR-01",
        "image_id": "BKK_SILOM_005",
        "district_name_en": "Bang Rak",
        "lat": 13.7270,
        "lon": 100.5330,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.93},
            {"class_name": "vendor_stall", "confidence": 0.65, "width_obstruction_ratio": 0.20},
        ],
        "estimated_width_m": 2.20,
        "corridor_name": "Silom Road",
    },
    {
        "detection_id": "CV-KTO-01",
        "image_id": "BKK_SUKHUMVIT_006",
        "district_name_en": "Khlong Toei",
        "lat": 13.7355,
        "lon": 100.5630,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.91},
            {"class_name": "zebra_crossing", "confidence": 0.93},
        ],
        "estimated_width_m": 2.10,
        "corridor_name": "Sukhumvit Road",
    },
    {
        "detection_id": "CV-PSC-01",
        "image_id": "BKK_BANGWA_007",
        "district_name_en": "Phasi Charoen",
        "lat": 13.7210,
        "lon": 100.4580,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.94},
            {"class_name": "tactile_paving", "confidence": 0.89},
        ],
        "estimated_width_m": 1.95,
        "corridor_name": "Bang Wa Interchange",
    },
    {
        "detection_id": "CV-DST-01",
        "image_id": "BKK_RATCHAWITHI_008",
        "district_name_en": "Dusit",
        "lat": 13.7715,
        "lon": 100.5200,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.92},
            {"class_name": "curb_ramp", "confidence": 0.90},
        ],
        "estimated_width_m": 2.50,
        "corridor_name": "Ratchawithi Road",
    },
    {
        "detection_id": "CV-CTC-01",
        "image_id": "BKK_PHAHON_009",
        "district_name_en": "Chatuchak",
        "lat": 13.8030,
        "lon": 100.5530,
        "detections": [
            {"class_name": "curb_ramp", "confidence": 0.95},
            {"class_name": "zebra_crossing", "confidence": 0.92},
        ],
        "estimated_width_m": 2.65,
        "corridor_name": "Phahonyothin Walkway",
    },
]


def generate_cv_ground_truth_geodataframe(
    include_prototype_cv: bool = False,
) -> gpd.GeoDataFrame:
    """Create a GeoDataFrame of verified ground-truth field audits (and optional prototype CV points)."""
    records = []
    for gt in GROUND_TRUTH_CORRIDORS:
        pts = gt["geometry_coords"]
        geom = LineString(pts) if len(pts) >= 2 else Point(pts[0])
        records.append({
            "feature_id": gt["corridor_id"],
            "layer_type": "ground_truth_audit",
            "name": gt["name_th"],
            "name_en": gt["name_en"],
            "district_name_en": gt["district_name_en"],
            "target_type": gt["target_type"],
            "surface": gt["surface"],
            "width_m": gt["width_m"],
            "kerb": gt["kerb"],
            "wheelchair": gt["wheelchair"],
            "accessibility_status": gt["accessibility_evidence_class"],
            "verification_source": "field_audit",
            "notes": gt["audit_notes"],
            "geometry": geom,
        })

    if include_prototype_cv:
        for cv in CV_DETECTIONS_CATALOG:
            has_ramp = any(d["class_name"] == "curb_ramp" and d["confidence"] >= 0.85 for d in cv["detections"])
            records.append({
                "feature_id": cv["detection_id"],
                "layer_type": "cv_street_detection",
                "name": cv["corridor_name"],
                "name_en": cv["corridor_name"],
                "district_name_en": cv["district_name_en"],
                "target_type": "street_detection_point",
                "surface": "paved",
                "width_m": cv["estimated_width_m"],
                "kerb": "lowered" if has_ramp else "unknown",
                "wheelchair": "yes" if has_ramp else "unknown",
                "accessibility_status": "verified_wheelchair" if has_ramp else "walkable_unverified",
                "verification_source": f"computer_vision_{cv['image_id']}",
                "notes": f"CV prototype estimated width {cv['estimated_width_m']}m, curb ramp detected: {has_ramp}",
                "geometry": Point(cv["lon"], cv["lat"]),
            })

    return gpd.GeoDataFrame(records, crs="EPSG:4326")


def _is_cv_detection_blocked(det: pd.Series) -> bool:
    """Return True when a CV detection reports obstacles, blockage, or passable_prob < 0.5."""
    obs_cnt_raw = pd.to_numeric(det.get("obstacle_count"), errors="coerce")
    if pd.notna(obs_cnt_raw) and float(obs_cnt_raw) > 0.0:
        return True
    obs_list = det.get("obstacles")
    if isinstance(obs_list, (list, tuple)) and len(obs_list) > 0:
        return True
    bw_raw = det.get("blocked_walkway", False)
    if bw_raw is not None and not (isinstance(bw_raw, float) and np.isnan(bw_raw)):
        if isinstance(bw_raw, str):
            if bw_raw.strip().lower() in ("true", "1", "yes"):
                return True
        elif bool(bw_raw):
            return True
    pass_raw = pd.to_numeric(det.get("passable_prob"), errors="coerce")
    if pd.notna(pass_raw) and float(pass_raw) < 0.5:
        return True
    return False


def _apply_real_cv_detections_to_footways(
    fw: gpd.GeoDataFrame,
    gdf_cv_real: gpd.GeoDataFrame,
    snap_tolerance_m: float = 15.0,
) -> gpd.GeoDataFrame:
    """Spatially fuse real CV detections onto footways without masking barriers or bypassing guardrails."""
    if fw.empty or gdf_cv_real.empty:
        return fw

    out = fw.copy()
    if "has_curb_ramp" not in out.columns:
        out["has_curb_ramp"] = False
    if "curb_ramp_node_count" not in out.columns:
        out["curb_ramp_node_count"] = out["has_curb_ramp"].fillna(False).astype(bool).astype(int)
    else:
        existing_cnt = pd.to_numeric(out["curb_ramp_node_count"], errors="coerce")
        fallback_cnt = out["has_curb_ramp"].fillna(False).astype(bool).astype(int)
        out["curb_ramp_node_count"] = existing_cnt.fillna(fallback_cnt).astype(int)
    if "cv_curb_ramp" not in out.columns:
        out["cv_curb_ramp"] = False
    if "cv_tactile_detected" not in out.columns:
        out["cv_tactile_detected"] = False
    if "cv_verified" not in out.columns:
        out["cv_verified"] = False
    if "cv_obstacle_blocked" not in out.columns:
        out["cv_obstacle_blocked"] = False
    else:
        out["cv_obstacle_blocked"] = out["cv_obstacle_blocked"].fillna(False).astype(bool)
    if "tactile_paving" not in out.columns:
        out["tactile_paving"] = "unknown"
    if "width_m" not in out.columns:
        out["width_m"] = np.nan
    if "width_status" not in out.columns:
        out["width_status"] = "unknown"
    if "wheelchair_evidence_source" not in out.columns:
        out["wheelchair_evidence_source"] = "osm_explicit"
    if "kerb" not in out.columns:
        out["kerb"] = "unknown"
    if "accessibility_evidence_class" not in out.columns:
        out["accessibility_evidence_class"] = "walkable_unverified"
    if "wheelchair" not in out.columns:
        out["wheelchair"] = "unknown"

    fw_utm = out.to_crs(BANGKOK_UTM_CRS) if out.crs is not None else out.set_crs("EPSG:4326").to_crs(BANGKOK_UTM_CRS)
    cv_utm = gdf_cv_real.to_crs(BANGKOK_UTM_CRS) if gdf_cv_real.crs is not None else gdf_cv_real.set_crs("EPSG:4326").to_crs(BANGKOK_UTM_CRS)

    sindex_fw = fw_utm.sindex
    pt_idx, way_idx = sindex_fw.query(cv_utm.geometry.values, predicate="dwithin", distance=float(snap_tolerance_m))
    if len(way_idx) == 0:
        return out

    col_ramp_cnt = out.columns.get_loc("curb_ramp_node_count")
    col_cv_ramp = out.columns.get_loc("cv_curb_ramp")
    col_cv_tact = out.columns.get_loc("cv_tactile_detected")
    col_cv_ver = out.columns.get_loc("cv_verified")
    col_cv_obs_blk = out.columns.get_loc("cv_obstacle_blocked")
    col_tact = out.columns.get_loc("tactile_paving")
    col_w = out.columns.get_loc("width_m")
    col_ws = out.columns.get_loc("width_status")
    col_src = out.columns.get_loc("wheelchair_evidence_source")
    col_traffy_open = out.columns.get_loc("traffy_open_count") if "traffy_open_count" in out.columns else None

    for w_i, p_i in zip(way_idx.tolist(), pt_idx.tolist()):
        det = cv_utm.iloc[p_i]
        out.iloc[w_i, col_cv_ver] = True

        # Gate positive CV attributes when detection shows obstacles/low passability,
        # while STILL recording narrow (<1.50m) CV widths as regulatory barriers.
        cv_blocked = _is_cv_detection_blocked(det)
        if cv_blocked:
            out.iloc[w_i, col_cv_obs_blk] = True

        # Also block positive CV promotion when segment has active open Traffy tickets
        traffy_open_val = 0.0
        if col_traffy_open is not None:
            raw_to = pd.to_numeric(out.iloc[w_i, col_traffy_open], errors="coerce")
            traffy_open_val = float(raw_to) if pd.notna(raw_to) else 0.0
        segment_has_open_traffy = traffy_open_val > 0.0

        has_ramp = bool(det.get("has_curb_ramp", False))
        if has_ramp and not segment_has_open_traffy and not cv_blocked:
            # Never overwrite kerb='lowered' or OSM has_curb_ramp from a single CV point;
            # set cv_curb_ramp and increment curb_ramp_node_count so rules.py enforces
            # the 300m/250m locality guardrail identically to OSM curb nodes.
            out.iloc[w_i, col_cv_ramp] = True
            out.iloc[w_i, col_ramp_cnt] = int(out.iloc[w_i, col_ramp_cnt]) + 1

        tact_val = str(det.get("tactile_paving", "unknown")).strip().lower()
        if tact_val in ("yes", "true", "1", "detected") and not cv_blocked:
            out.iloc[w_i, col_cv_tact] = True
            curr_tact = str(out.iloc[w_i, col_tact]).strip().lower()
            if curr_tact in ("unknown", "", "none", "nan"):
                out.iloc[w_i, col_tact] = "yes"

        # Fill width ONLY when missing/unknown; tag explicitly as cv_measured (never faking OSM 'measured').
        # Always allow narrow (<1.50m) CV barrier measurements even when blocked or with open Traffy,
        # while blocking positive (>=1.50m) width promotion.
        est_w = pd.to_numeric(det.get("estimated_width_m"), errors="coerce")
        curr_w = out.iloc[w_i, col_w]
        if (curr_w is None or pd.isna(curr_w)) and pd.notna(est_w) and float(est_w) > 0.0:
            est_w_f = float(est_w)
            if (not segment_has_open_traffy and not cv_blocked) or (est_w_f < MIN_UNOBSTRUCTED_WIDTH_M):
                out.iloc[w_i, col_w] = round(est_w_f, 3)
                out.iloc[w_i, col_ws] = "cv_measured"
                if str(out.iloc[w_i, col_src]) != "ground_truth_audit":
                    out.iloc[w_i, col_src] = "cv_detection"
        elif (
            has_ramp
            and not segment_has_open_traffy
            and not cv_blocked
            and str(out.iloc[w_i, col_src]) not in ("ground_truth_audit", "osm_explicit")
        ):
            out.iloc[w_i, col_src] = "cv_detection"

    return out


def _attach_osm_tag_enrichment(
    gdf: gpd.GeoDataFrame,
    df_enrichment: pd.DataFrame,
) -> gpd.GeoDataFrame:
    """
    Attach ML-predicted OSM tag enrichment columns strictly as separate
    `ml_*` columns. NEVER overwrites `width_m`, `width_status="measured"`,
    `has_curb_ramp`, `tactile_paving`, `wheelchair`, or `osm_explicit`.
    """
    if gdf.empty or df_enrichment.empty or "feature_id" not in gdf.columns:
        return gdf

    out = gdf.copy()
    keep_cols = ["feature_id"] + [c for c in ML_ENRICHMENT_COLUMNS if c in df_enrichment.columns]
    if len(keep_cols) <= 1:
        return out

    enrich_dedup = df_enrichment[keep_cols].copy()
    enrich_dedup["feature_id"] = enrich_dedup["feature_id"].astype(str)
    enrich_dedup = enrich_dedup.drop_duplicates(subset=["feature_id"], keep="last").set_index("feature_id")

    fid_series = out["feature_id"].astype(str)
    for col in ML_ENRICHMENT_COLUMNS:
        if col in enrich_dedup.columns:
            out[col] = fid_series.map(enrich_dedup[col])
    return out


def fuse_cv_and_ground_truth_with_layers(
    layers: Dict[str, gpd.GeoDataFrame],
    snap_tolerance_m: float = 15.0,
    enable_prototype_cv: bool = False,
    cv_detections_path: Optional[Path | str] = None,
    traffy_obstacles_path: Optional[Path | str] = None,
    osm_enrichment_path: Optional[Path | str] = None,
    auto_discover_artifacts: bool = True,
    traffy_snap_distance_m: float = 25.0,
) -> Dict[str, gpd.GeoDataFrame]:
    """
    Fuse verified ground-truth field audits (matched strictly by OSM feature_id),
    real CV detections (when present on disk), real Traffy Fondue obstacles
    (when present on disk), ML OSM tag enrichment predictions (kept strictly in
    separate `ml_*` columns), and optional prototype CV fixtures into network layers.
    """
    fused_layers = {k: v.copy() for k, v in layers.items()}
    fw = fused_layers.get("footways", gpd.GeoDataFrame()).copy()
    rd = fused_layers.get("roads", gpd.GeoDataFrame()).copy()
    cmb = fused_layers.get("combined_network", gpd.GeoDataFrame()).copy()

    if fw.empty and rd.empty:
        return fused_layers

    # Build strict OSM feature_id lookup dictionary from Ground-Truth catalog
    gt_by_feat_id: Dict[str, Dict[str, Any]] = {}
    for gt in GROUND_TRUTH_CORRIDORS:
        for fid in gt["feature_ids"]:
            gt_by_feat_id[fid] = gt

    # 1. Apply Ground-Truth Overrides to Footways
    if not fw.empty:
        if "has_curb_ramp" not in fw.columns:
            fw["has_curb_ramp"] = False
        if "wheelchair_evidence_source" not in fw.columns:
            fw["wheelchair_evidence_source"] = "osm_explicit"

        for idx, row in fw.iterrows():
            fid = str(row.get("feature_id", ""))
            gt = gt_by_feat_id.get(fid)
            if gt:
                fw.at[idx, "accessibility_evidence_class"] = gt["accessibility_evidence_class"]
                fw.at[idx, "wheelchair"] = gt["wheelchair"]
                fw.at[idx, "kerb"] = gt["kerb"]
                fw.at[idx, "surface"] = gt["surface"]
                fw.at[idx, "width_m"] = gt["width_m"]
                fw.at[idx, "width_status"] = "measured"
                fw.at[idx, "has_curb_ramp"] = gt["has_curb_ramp"]
                fw.at[idx, "wheelchair_evidence_source"] = "ground_truth_audit"

    # 2. Apply Ground-Truth Overrides to Roads
    if not rd.empty:
        for idx, row in rd.iterrows():
            fid = str(row.get("feature_id", ""))
            gt = gt_by_feat_id.get(fid)
            if gt:
                rd.at[idx, "sidewalk_exists"] = gt["sidewalk_exists"]
                rd.at[idx, "sidewalk_evidence"] = "ground_truth_audit"

    # 3a. Auto-fuse real Traffy Fondue obstacles BEFORE CV fusion and rule evaluation
    # (keeps osm_explicit and ground_truth_audit untouched while blocking CV-only promotion
    # on segments with active open complaints)
    resolved_traffy = _resolve_first_existing(traffy_obstacles_path, DEFAULT_TRAFFY_OBSTACLES_PATHS, auto_discover_artifacts)
    if resolved_traffy is not None:
        gdf_traffy = load_traffy_obstacles(resolved_traffy)
        if not gdf_traffy.empty:
            if not fw.empty:
                fw = snap_traffy_to_segments(gdf_traffy, fw, max_dist_m=traffy_snap_distance_m)
            if not rd.empty:
                rd = snap_traffy_to_segments(gdf_traffy, rd, max_dist_m=traffy_snap_distance_m)
            if not cmb.empty:
                cmb = snap_traffy_to_segments(gdf_traffy, cmb, max_dist_m=traffy_snap_distance_m)
            logger.info("Fused %d real Traffy Fondue obstacles from %s (OSM explicit wheelchair tags preserved).", len(gdf_traffy), resolved_traffy)

    # 3b. Auto-fuse real CV detections when present on disk
    resolved_cv = _resolve_first_existing(cv_detections_path, DEFAULT_CV_DETECTIONS_PATHS, auto_discover_artifacts)
    if not fw.empty and resolved_cv is not None:
        gdf_cv_real = load_real_cv_detections(resolved_cv)
        if not gdf_cv_real.empty:
            fw = _apply_real_cv_detections_to_footways(fw, gdf_cv_real, snap_tolerance_m=snap_tolerance_m)
            logger.info("Fused %d real CV detections from %s into footways.", len(gdf_cv_real), resolved_cv)

    # 3c. Spatially Fuse Prototype CV Detections into Footways (only when explicitly enabled)
    if not fw.empty:
        if enable_prototype_cv and CV_DETECTIONS_CATALOG:
            cv_pts = [
                {"geometry": Point(cv["lon"], cv["lat"]), **cv}
                for cv in CV_DETECTIONS_CATALOG
            ]
            gdf_cv = gpd.GeoDataFrame(cv_pts, crs="EPSG:4326").to_crs(BANGKOK_UTM_CRS)
            fw_utm = fw.to_crs(BANGKOK_UTM_CRS)

            sindex_fw = fw_utm.sindex
            pt_idx, way_idx = sindex_fw.query(gdf_cv.geometry.values, predicate="dwithin", distance=snap_tolerance_m)

            for w_i, p_i in zip(way_idx, pt_idx):
                cv_item = gdf_cv.iloc[p_i]
                has_ramp = any(d["class_name"] == "curb_ramp" and d["confidence"] >= 0.85 for d in cv_item["detections"])
                has_open_traffy = False
                if "traffy_open_count" in fw.columns:
                    raw_to = pd.to_numeric(fw.iloc[w_i]["traffy_open_count"], errors="coerce")
                    has_open_traffy = pd.notna(raw_to) and float(raw_to) > 0.0
                if has_ramp and not has_open_traffy:
                    fw.iloc[w_i, fw.columns.get_loc("has_curb_ramp")] = True
                    curr_kerb = str(fw.iloc[w_i].get("kerb", "unknown")).lower()
                    if curr_kerb in ("unknown", "", "none"):
                        fw.iloc[w_i, fw.columns.get_loc("kerb")] = "lowered"

                est_w = cv_item.get("estimated_width_m")
                if (pd.isna(fw.iloc[w_i]["width_m"]) or fw.iloc[w_i]["width_m"] is None) and est_w is not None:
                    fw.iloc[w_i, fw.columns.get_loc("width_m")] = est_w
                    fw.iloc[w_i, fw.columns.get_loc("width_status")] = "measured"

                curr_class = fw.iloc[w_i]["accessibility_evidence_class"]
                surface = str(fw.iloc[w_i].get("surface", "unknown")).lower()
                smooth = surface in ("asphalt", "concrete", "paving_stones", "paved")
                target_type = str(fw.iloc[w_i].get("target_type", ""))
                eff_w = fw.iloc[w_i]["width_m"]
                width_ok = eff_w is None or pd.isna(eff_w) or float(eff_w) >= MIN_UNOBSTRUCTED_WIDTH_M

                if curr_class == "walkable_unverified" and smooth and has_ramp and not has_open_traffy and target_type != "stairs" and width_ok:
                    fw.iloc[w_i, fw.columns.get_loc("accessibility_evidence_class")] = "verified_wheelchair"
                    fw.iloc[w_i, fw.columns.get_loc("wheelchair")] = "yes"
                    fw.iloc[w_i, fw.columns.get_loc("wheelchair_evidence_source")] = "cv_detection"

        # Re-apply unified rules across all footways after Traffy snapping and CV fusion
        # so < 1.50m widths become barriers and CV-only promotions obey active-obstacle & locality guardrails
        fw = apply_rules_to_footways(fw)

    # 3d. Auto-attach ML OSM tag enrichment strictly as separate `ml_*` columns
    resolved_enrich = _resolve_first_existing(osm_enrichment_path, DEFAULT_OSM_ENRICHMENT_PATHS, auto_discover_artifacts)
    if resolved_enrich is not None:
        try:
            df_enrich = load_osm_tag_enrichment(resolved_enrich)
        except ImportError as exc:
            if osm_enrichment_path is not None:
                raise
            logger.warning("Skipping auto-discovered ML enrichment %s (optional dependency missing): %s", resolved_enrich, exc)
            df_enrich = pd.DataFrame()
        if not df_enrich.empty:
            if not fw.empty:
                fw = _attach_osm_tag_enrichment(fw, df_enrich)
            if not cmb.empty:
                cmb = _attach_osm_tag_enrichment(cmb, df_enrich)
            logger.info("Attached %d ML OSM tag enrichment rows from %s as separate ml_* columns.", len(df_enrich), resolved_enrich)

    # 4. Sync Combined Network (after rules so barriers/widths/curbs match footways)
    cmb = sync_combined_network_with_footways(cmb, fw)

    # Generate Ground-Truth Audit (and optional CV prototype) GeoDataFrame
    gdf_cv_gt = generate_cv_ground_truth_geodataframe(include_prototype_cv=enable_prototype_cv)

    fused_layers["footways"] = fw
    fused_layers["roads"] = rd
    fused_layers["combined_network"] = cmb
    fused_layers["cv_ground_truth"] = gdf_cv_gt

    vc_km = (
        float(fw[fw["accessibility_evidence_class"] == "verified_wheelchair"].to_crs(BANGKOK_UTM_CRS).geometry.length.sum() / 1000.0)
        if not fw.empty
        else 0.0
    )
    logger.info("Fused field audits (prototype_cv=%s): verified wheelchair network at %.2f km across Bangkok.", enable_prototype_cv, vc_km)

    return fused_layers
