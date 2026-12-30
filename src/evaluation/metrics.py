"""
System-Wide Evaluation Metrics Module.

Computes quantitative performance, coverage lift, evidence separation,
network continuity, and spatial inequality metrics across all 50 Bangkok
districts and the Lumphini pilot area.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

import geopandas as gpd
import numpy as np
import pandas as pd

OPTIONAL_EXPERIMENT_SUMMARIES: Dict[str, tuple[str, ...]] = {
    "traffy_summary": ("traffy_summary.json", "bangkok_traffy_summary.json"),
    "cv_model_summary": ("cv_model_summary.json", "bangkok_cv_model_summary.json"),
    "street_imagery_summary": ("street_imagery_summary.json", "bangkok_street_imagery_summary.json"),
    "validation_accuracy_summary": ("bangkok_validation_metrics.json", "validation_metrics.json"),
    "osm_tag_enrichment_summary": ("osm_tag_enrichment_summary.json", "bangkok_osm_tag_enrichment_summary.json"),
}


def _load_optional_experiment_json(experiments_dir: Path, candidates: Sequence[str]) -> Optional[Dict[str, Any]]:
    for filename in candidates:
        cand = experiments_dir / filename
        if cand.exists() and cand.stat().st_size > 0:
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                continue
    return None


def compute_gini_coefficient(values: np.ndarray | pd.Series) -> float:
    """Compute the Gini coefficient of spatial inequality across districts [0, 1]."""
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    arr = np.clip(arr, 0.0, None)
    if len(arr) == 0 or np.sum(arr) <= 1e-9:
        return 0.0
    sorted_arr = np.sort(arr)
    n = len(sorted_arr)
    index = np.arange(1, n + 1)
    return float((np.sum((2 * index - n - 1) * sorted_arr)) / (n * np.sum(sorted_arr)))


def compute_spatial_inference_lift(gdf_roads: gpd.GeoDataFrame) -> Dict[str, Any]:
    """
    Quantify the coverage gain achieved by spatial sidewalk inference
    (dedicated parallel footway evidence) over raw OSM road centerline tags,
    reporting both all-road totals and unbiased exhaustive-arterial metrics.
    """
    total = len(gdf_roads)
    if total == 0:
        return {
            "total_road_segments": 0,
            "explicit_osm_yes": 0,
            "spatially_inferred_yes": 0,
            "total_confirmed_yes": 0,
            "explicit_yes_pct": 0.0,
            "total_yes_pct": 0.0,
            "coverage_lift_multiplier": 1.0,
            "explicit_osm_no": 0,
            "remaining_unknown_roads": 0,
            "remaining_unknown_pct": 0.0,
            "arterial_road_segments": 0,
            "arterial_explicit_osm_yes": 0,
            "arterial_spatially_inferred_yes": 0,
            "arterial_total_confirmed_yes": 0,
            "arterial_explicit_yes_pct": 0.0,
            "arterial_total_yes_pct": 0.0,
            "arterial_coverage_lift_multiplier": 1.0,
            "arterial_unknown_pct": 0.0,
        }

    ev = gdf_roads.get("sidewalk_evidence", pd.Series("insufficient_evidence", index=gdf_roads.index))
    status = gdf_roads.get("sidewalk_exists", pd.Series("unknown", index=gdf_roads.index))

    explicit_yes = int((ev == "osm_tag_explicit").sum())
    explicit_no = int((status == "no").sum())
    total_yes = int((status == "yes").sum())
    inferred_yes = max(total_yes - explicit_yes, 0)
    unknown_cnt = int((status == "unknown").sum())
    if explicit_yes > 0:
        lift: Optional[float] = round(float(total_yes / explicit_yes), 2)
    elif total_yes > 0:
        lift = None
    else:
        lift = 1.0

    if "highway" in gdf_roads.columns:
        art_mask = gdf_roads["highway"].isin(["primary", "secondary", "tertiary"])
        art_df = gdf_roads[art_mask]
    else:
        art_df = gdf_roads

    art_total = len(art_df)
    if art_total > 0:
        art_ev = art_df.get("sidewalk_evidence", pd.Series("insufficient_evidence", index=art_df.index))
        art_status = art_df.get("sidewalk_exists", pd.Series("unknown", index=art_df.index))
        art_exp = int((art_ev == "osm_tag_explicit").sum())
        art_yes = int((art_status == "yes").sum())
        art_inf = max(art_yes - art_exp, 0)
        art_unk = int((art_status == "unknown").sum())
        if art_exp > 0:
            art_lift: Optional[float] = round(float(art_yes / art_exp), 2)
        elif art_yes > 0:
            art_lift = None
        else:
            art_lift = 1.0
    else:
        art_exp = art_yes = art_inf = art_unk = 0
        art_lift = 1.0

    return {
        "total_road_segments": total,
        "explicit_osm_yes": explicit_yes,
        "spatially_inferred_yes": inferred_yes,
        "total_confirmed_yes": total_yes,
        "explicit_yes_pct": round(explicit_yes / total * 100.0, 2),
        "total_yes_pct": round(total_yes / total * 100.0, 2),
        "coverage_lift_multiplier": lift,
        "explicit_osm_no": explicit_no,
        "remaining_unknown_roads": unknown_cnt,
        "remaining_unknown_pct": round(unknown_cnt / total * 100.0, 2),
        "arterial_road_segments": art_total,
        "arterial_explicit_osm_yes": art_exp,
        "arterial_spatially_inferred_yes": art_inf,
        "arterial_total_confirmed_yes": art_yes,
        "arterial_explicit_yes_pct": round(art_exp / max(art_total, 1) * 100.0, 2),
        "arterial_total_yes_pct": round(art_yes / max(art_total, 1) * 100.0, 2),
        "arterial_coverage_lift_multiplier": art_lift,
        "arterial_unknown_pct": round(art_unk / max(art_total, 1) * 100.0, 2),
    }


def compute_citywide_evaluation_summary(
    gdf_scored_districts: gpd.GeoDataFrame,
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    network_stats: Dict[str, Any],
    experiments_dir: Optional[Path | str] = Path("experiments"),
) -> Dict[str, Any]:
    """Compile comprehensive Bangkok-wide evaluation metrics across all 50 districts."""
    fw = bangkok_layers.get("footways", gpd.GeoDataFrame())
    cr = bangkok_layers.get("crossings", gpd.GeoDataFrame())
    st = bangkok_layers.get("stairs", gpd.GeoDataFrame())
    br = bangkok_layers.get("barriers", gpd.GeoDataFrame())
    rd = bangkok_layers.get("roads", gpd.GeoDataFrame())

    lift_stats = compute_spatial_inference_lift(rd)

    scores = (
        gdf_scored_districts["wheelchair_accessibility_score"]
        if "wheelchair_accessibility_score" in gdf_scored_districts.columns
        else gdf_scored_districts["accessibility_score"]
    )
    bike_scores = (
        gdf_scored_districts["bicycle_mobility_score"]
        if "bicycle_mobility_score" in gdf_scored_districts.columns
        else pd.Series(0.0, index=gdf_scored_districts.index)
    )
    conf = gdf_scored_districts["data_confidence_score"]
    fw_km = gdf_scored_districts["footway_length_km"]

    pearson_r = scores.corr(conf) if len(scores) >= 2 else 0.0
    pearson_r_val = 0.0 if pd.isna(pearson_r) else round(float(pearson_r), 4)

    quadrant_counts = (
        {str(k): int(v) for k, v in gdf_scored_districts["district_quadrant"].value_counts().items()}
        if "district_quadrant" in gdf_scored_districts.columns
        else {}
    )

    top_5 = gdf_scored_districts.nsmallest(5, "accessibility_rank")[
        ["district_name_en", "accessibility_score", "accessibility_grade"]
    ].to_dict(orient="records")
    bottom_5 = gdf_scored_districts.nlargest(5, "accessibility_rank")[
        ["district_name_en", "accessibility_score", "accessibility_grade"]
    ].to_dict(orient="records")
    top_5_bike = (
        gdf_scored_districts.nsmallest(5, "bicycle_mobility_rank")[
            ["district_name_en", "bicycle_mobility_score", "bicycle_mobility_grade"]
        ].to_dict(orient="records")
        if "bicycle_mobility_rank" in gdf_scored_districts.columns
        else []
    )

    # Evidence source breakdown for verified_wheelchair segments
    verified_source_km: Dict[str, float] = {}
    narrow_barriers_cnt = 0
    cv_blocked_by_obs_cnt = 0
    if not fw.empty:
        fw_utm = fw.to_crs("EPSG:32647") if fw.crs else fw
        fw_len_km = fw_utm.geometry.length / 1000.0
        vc_mask = fw["accessibility_evidence_class"] == "verified_wheelchair"
        if vc_mask.any():
            srcs = fw.loc[vc_mask, "wheelchair_evidence_source"] if "wheelchair_evidence_source" in fw.columns else pd.Series("osm_explicit", index=fw.index[vc_mask])
            for src_name, grp in fw_len_km.loc[vc_mask].groupby(srcs):
                verified_source_km[str(src_name)] = round(float(grp.sum()), 2)
        w_vals = pd.to_numeric(fw.get("width_m"), errors="coerce")
        narrow_barriers_cnt = int((w_vals < 1.50).sum())
        if "tier_reason" in fw.columns:
            cv_blocked_by_obs_cnt = int((fw["tier_reason"] == "cv_blocked_by_active_obstacle").sum())

    dist_fw_sum = int(gdf_scored_districts["footway_segments"].sum()) if "footway_segments" in gdf_scored_districts.columns else len(fw)
    fw_bbox_delta = len(fw) - dist_fw_sum
    boundary_note = (
        f"Geofabrik bbox layer contains {len(fw)} footway segments vs {dist_fw_sum} summed across the "
        f"50 official Bangkok administrative district polygons (delta={fw_bbox_delta} perimeter/non-Bangkok bbox segments); "
        "district-level scores and KPIs reflect strictly polygon-joined Bangkok features."
    )

    summary: Dict[str, Any] = {
        "districts_evaluated": len(gdf_scored_districts),
        "total_bangkok_area_km2": round(float(gdf_scored_districts["area_km2"].sum()), 2),
        "total_footway_segments": len(fw),
        "total_footway_length_km": round(float(fw_km.sum()), 2),
        "total_crossings": len(cr),
        "total_stair_segments": len(st),
        "total_barrier_curb_nodes": len(br),
        "total_road_segments": len(rd),
        "total_road_length_km": round(float(gdf_scored_districts["road_length_km"].sum()), 2),
        "verified_wheelchair_km": round(float(gdf_scored_districts["verified_wheelchair_km"].sum()), 2),
        "verified_wheelchair_by_source_km": verified_source_km,
        "sub_1_50m_barriers_detected": narrow_barriers_cnt,
        "cv_blocked_by_active_obstacle_count": cv_blocked_by_obs_cnt,
        "bicycle_shared_evidence_km": round(float(gdf_scored_districts["bicycle_shared_km"].sum()), 2),
        "cycleway_length_km": round(float(gdf_scored_districts["cycleway_length_km"].sum()), 2) if "cycleway_length_km" in gdf_scored_districts.columns else 0.0,
        "mean_wheelchair_accessibility_score": round(float(scores.mean()), 2),
        "mean_accessibility_score": round(float(scores.mean()), 2),
        "median_accessibility_score": round(float(scores.median()), 2),
        "std_accessibility_score": round(float(scores.std()), 2),
        "mean_bicycle_mobility_score": round(float(bike_scores.mean()), 2),
        "median_bicycle_mobility_score": round(float(bike_scores.median()), 2),
        "mean_data_confidence_score": round(float(conf.mean()), 2),
        "accessibility_confidence_pearson_r": pearson_r_val,
        "quadrant_counts": quadrant_counts,
        "footway_distribution_gini": round(compute_gini_coefficient(fw_km), 4),
        "accessibility_score_gini": round(compute_gini_coefficient(scores), 4),
        "boundary_note": boundary_note,
        "spatial_inference_lift": lift_stats,
        "network_continuity": network_stats,
        "top_5_districts": top_5,
        "bottom_5_districts": bottom_5,
        "top_5_bicycle_districts": top_5_bike,
    }

    if "wheelchair_lcc_ratio" in gdf_scored_districts.columns:
        wc_lcc_s = pd.to_numeric(gdf_scored_districts["wheelchair_lcc_ratio"], errors="coerce")
        if wc_lcc_s.notna().any():
            summary["mean_wheelchair_lcc_ratio"] = round(float(wc_lcc_s.mean()), 4)
    if "pedestrian_lcc_ratio" in gdf_scored_districts.columns:
        ped_lcc_s = pd.to_numeric(gdf_scored_districts["pedestrian_lcc_ratio"], errors="coerce")
        if ped_lcc_s.notna().any():
            summary["mean_pedestrian_lcc_ratio"] = round(float(ped_lcc_s.mean()), 4)
    if "traffy_open_unique_count" in gdf_scored_districts.columns:
        summary["total_open_traffy_unique"] = int(
            pd.to_numeric(gdf_scored_districts["traffy_open_unique_count"], errors="coerce").fillna(0).sum()
        )

    if experiments_dir is not None:
        exp_path = Path(experiments_dir)
        if exp_path.exists():
            for summary_key, cand_files in OPTIONAL_EXPERIMENT_SUMMARIES.items():
                loaded = _load_optional_experiment_json(exp_path, cand_files)
                if loaded is not None:
                    summary[summary_key] = loaded

    return summary
