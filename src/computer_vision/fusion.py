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
from typing import Any, Dict, List

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, LineString

from src.accessibility.rules import (
    MIN_UNOBSTRUCTED_WIDTH_M,
    apply_rules_to_footways,
    sync_combined_network_with_footways,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BANGKOK_UTM_CRS = "EPSG:32647"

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


def fuse_cv_and_ground_truth_with_layers(
    layers: Dict[str, gpd.GeoDataFrame],
    snap_tolerance_m: float = 15.0,
    enable_prototype_cv: bool = False,
) -> Dict[str, gpd.GeoDataFrame]:
    """
    Fuse verified ground-truth field audits (matched strictly by OSM feature_id)
    and optional prototype CV detections into the pedestrian network GeoDataFrames.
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

    # 3. Spatially Fuse Prototype CV Detections into Footways (only when explicitly enabled)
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
                if has_ramp:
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

                if curr_class == "walkable_unverified" and smooth and has_ramp and target_type != "stairs" and width_ok:
                    fw.iloc[w_i, fw.columns.get_loc("accessibility_evidence_class")] = "verified_wheelchair"
                    fw.iloc[w_i, fw.columns.get_loc("wheelchair")] = "yes"
                    fw.iloc[w_i, fw.columns.get_loc("wheelchair_evidence_source")] = "cv_detection"

        # Re-apply unified rules across all footways so < 1.50m widths become barriers
        fw = apply_rules_to_footways(fw)

    # 4. Sync Combined Network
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
