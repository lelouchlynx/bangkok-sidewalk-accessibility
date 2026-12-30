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

    # Evidence source breakdown for verified_wheelchair segments (counts, km, open Traffy overlap)
    verified_source_km: Dict[str, float] = {}
    verified_source_counts: Dict[str, int] = {}
    verified_open_traffy_by_source: Dict[str, int] = {}
    verified_open_traffy_total = 0
    narrow_barriers_cnt = 0
    cv_blocked_by_obs_cnt = 0
    cv_obs_flagged_cnt = 0
    bbox_breakdown: Dict[str, Any] = {}
    stair_breakdown: Dict[str, Any] = {
        "total_segments": len(st),
        "total_length_km": 0.0,
        "wheelchair_ramped_segments": 0,
        "bicycle_ramped_segments": 0,
        "unramped_segments": 0,
    }

    if not st.empty:
        st_utm = st.to_crs("EPSG:32647") if st.crs else st
        st_len_km = float(st_utm.geometry.length.sum() / 1000.0)
        st_ramp = st.get("ramp", pd.Series("unknown", index=st.index))
        st_ramp_wc = st.get("ramp_wheelchair", pd.Series("unknown", index=st.index))
        st_ramp_bk = st.get("ramp_bicycle", pd.Series("unknown", index=st.index))
        st_wc = st.get("wheelchair", pd.Series("no", index=st.index))
        wc_ramped_mask = (
            (st_ramp_wc == "yes")
            | st_wc.isin(["yes", "designated"])
            | ((st_ramp == "yes") & (st_ramp_bk != "yes") & (st_wc != "no"))
        )
        bk_ramped_mask = st_ramp_bk == "yes"
        unramped_mask = ~(wc_ramped_mask | bk_ramped_mask)
        stair_breakdown = {
            "total_segments": len(st),
            "total_length_km": round(st_len_km, 2),
            "wheelchair_ramped_segments": int(wc_ramped_mask.sum()),
            "bicycle_ramped_segments": int(bk_ramped_mask.sum()),
            "unramped_segments": int(unramped_mask.sum()),
        }

    if not fw.empty:
        fw_utm = fw.to_crs("EPSG:32647") if fw.crs else fw
        fw_len_km = fw_utm.geometry.length / 1000.0
        bbox_total_km = float(fw_len_km.sum())
        ev_series = fw.get("accessibility_evidence_class", pd.Series("walkable_unverified", index=fw.index))
        for cls_name in ("verified_wheelchair", "walkable_unverified", "inaccessible", "bicycle_shared_evidence", "barrier_stairs"):
            c_mask = ev_series == cls_name
            c_cnt = int(c_mask.sum())
            c_km = round(float(fw_len_km.loc[c_mask].sum()), 2)
            c_pct = round(c_km / bbox_total_km * 100.0, 2) if bbox_total_km > 0 else 0.0
            bbox_breakdown[cls_name] = {"segments": c_cnt, "length_km": c_km, "share_pct": c_pct}
        bbox_breakdown["total"] = {"segments": len(fw), "length_km": round(bbox_total_km, 2)}

        vc_mask = ev_series == "verified_wheelchair"
        if vc_mask.any():
            srcs = (
                fw.loc[vc_mask, "wheelchair_evidence_source"].fillna("osm_explicit").astype(str)
                if "wheelchair_evidence_source" in fw.columns
                else pd.Series("osm_explicit", index=fw.index[vc_mask])
            )
            open_tr_s = (
                pd.to_numeric(fw.loc[vc_mask, "traffy_open_count"], errors="coerce").fillna(0)
                if "traffy_open_count" in fw.columns
                else pd.Series(0, index=fw.index[vc_mask])
            )
            for src_name, grp in fw_len_km.loc[vc_mask].groupby(srcs):
                verified_source_km[str(src_name)] = round(float(grp.sum()), 2)
                verified_source_counts[str(src_name)] = int(len(grp))
                tr_cnt = int((open_tr_s.loc[grp.index] > 0).sum())
                if tr_cnt > 0:
                    verified_open_traffy_by_source[str(src_name)] = tr_cnt
            verified_open_traffy_total = int((open_tr_s > 0).sum())
        w_vals = pd.to_numeric(fw.get("width_m"), errors="coerce")
        narrow_barriers_cnt = int((w_vals < 1.50).sum())
        if "tier_reason" in fw.columns:
            cv_blocked_by_obs_cnt = int((fw["tier_reason"] == "cv_blocked_by_active_obstacle").sum())
        if "cv_obstacle_blocked" in fw.columns:
            cv_obs_flagged_cnt = int(fw["cv_obstacle_blocked"].fillna(False).astype(bool).sum())

    # Canonical 50-district class totals summed directly from district columns (NEVER by subtraction)
    def _col_sum_float(col: str) -> Optional[float]:
        if col not in gdf_scored_districts.columns:
            return None
        return round(float(pd.to_numeric(gdf_scored_districts[col], errors="coerce").fillna(0.0).sum()), 2)

    def _col_sum_int(col: str) -> Optional[int]:
        if col not in gdf_scored_districts.columns:
            return None
        return int(pd.to_numeric(gdf_scored_districts[col], errors="coerce").fillna(0).sum())

    dist_fw_sum = _col_sum_int("footway_segments") if "footway_segments" in gdf_scored_districts.columns else len(fw)
    dist_total_km = round(float(fw_km.sum()), 2)

    dist_vc_segs = _col_sum_int("verified_wheelchair_segments")
    dist_vc_km = _col_sum_float("verified_wheelchair_km")
    dist_unv_segs = _col_sum_int("walkable_unverified_segments")
    dist_unv_km = _col_sum_float("walkable_unverified_km")
    dist_inacc_segs = _col_sum_int("inaccessible_segments")
    dist_inacc_km = _col_sum_float("inaccessible_km")
    dist_bk_segs = _col_sum_int("bicycle_shared_segments")
    dist_bk_km = _col_sum_float("bicycle_shared_km")
    dist_cyc_segs = _col_sum_int("cycleway_segments")
    dist_cyc_km = _col_sum_float("cycleway_length_km")
    dist_fw_st_segs = _col_sum_int("footway_barrier_stairs_segments") or 0
    dist_fw_st_km = _col_sum_float("footway_barrier_stairs_km") or 0.0

    # Fallback directly to bbox class masks only for minimal synthetic tests lacking district columns
    if dist_vc_segs is None:
        dist_vc_segs = bbox_breakdown.get("verified_wheelchair", {}).get("segments", 0)
    if dist_vc_km is None:
        dist_vc_km = bbox_breakdown.get("verified_wheelchair", {}).get("length_km", 0.0)
    if dist_unv_segs is None:
        dist_unv_segs = bbox_breakdown.get("walkable_unverified", {}).get("segments", 0)
    if dist_unv_km is None:
        dist_unv_km = bbox_breakdown.get("walkable_unverified", {}).get("length_km", 0.0)
    if dist_inacc_segs is None:
        dist_inacc_segs = bbox_breakdown.get("inaccessible", {}).get("segments", 0)
    if dist_inacc_km is None:
        dist_inacc_km = bbox_breakdown.get("inaccessible", {}).get("length_km", 0.0)
    if dist_bk_segs is None:
        dist_bk_segs = bbox_breakdown.get("bicycle_shared_evidence", {}).get("segments", 0)
    if dist_bk_km is None:
        dist_bk_km = bbox_breakdown.get("bicycle_shared_evidence", {}).get("length_km", 0.0)
    if dist_cyc_km is None:
        dist_cyc_km = 0.0

    def _pct(part_km: float, whole_km: float) -> float:
        return round(part_km / whole_km * 100.0, 2) if whole_km > 0 else 0.0

    district_50_breakdown = {
        "verified_wheelchair": {"segments": dist_vc_segs, "length_km": dist_vc_km, "share_pct": _pct(dist_vc_km, dist_total_km)},
        "walkable_unverified": {"segments": dist_unv_segs, "length_km": dist_unv_km, "share_pct": _pct(dist_unv_km, dist_total_km)},
        "inaccessible": {"segments": dist_inacc_segs, "length_km": dist_inacc_km, "share_pct": _pct(dist_inacc_km, dist_total_km)},
        "bicycle_shared_evidence": {"segments": dist_bk_segs, "length_km": dist_bk_km, "share_pct": _pct(dist_bk_km, dist_total_km)},
        "barrier_stairs": {"segments": dist_fw_st_segs, "length_km": dist_fw_st_km, "share_pct": _pct(dist_fw_st_km, dist_total_km)},
        "total": {"segments": dist_fw_sum, "length_km": dist_total_km},
    }

    measured_sources = ("osm_explicit", "regulatory_width_and_surface", "ground_truth_audit", "cv_detection")
    inferred_sources = ("osm_inferred_pedestrian_street", "node_curb_propagation")
    measured_wc_km = round(sum(verified_source_km.get(s, 0.0) for s in measured_sources), 2)
    inferred_wc_km = round(sum(verified_source_km.get(s, 0.0) for s in inferred_sources), 2)
    measured_wc_segs = int(sum(verified_source_counts.get(s, 0) for s in measured_sources))
    inferred_wc_segs = int(sum(verified_source_counts.get(s, 0) for s in inferred_sources))

    # Width compliance summary (strictly matched domains)
    osm_meas_ped = _col_sum_int("width_measured_segments") or 0
    osm_comp_ped = _col_sum_int("width_compliant_segments") or 0
    cv_meas_ped = _col_sum_int("cv_width_measured_ped_segments") or 0
    cv_comp_ped = _col_sum_int("cv_width_compliant_ped_segments") or 0
    unk_w_ped = _col_sum_int("width_unknown_segments") or 0
    width_compliance_summary = {
        "osm_measured_ped_segments": osm_meas_ped,
        "osm_compliant_ped_segments": osm_comp_ped,
        "osm_compliant_pct": round(osm_comp_ped / osm_meas_ped * 100.0, 2) if osm_meas_ped > 0 else None,
        "cv_measured_ped_segments": cv_meas_ped,
        "cv_compliant_ped_segments": cv_comp_ped,
        "cv_compliant_pct": round(cv_comp_ped / cv_meas_ped * 100.0, 2) if cv_meas_ped > 0 else None,
        "unknown_width_ped_segments": unk_w_ped,
    }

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
        "district_footway_segments": dist_fw_sum,
        "total_footway_length_km": dist_total_km,
        "total_crossings": len(cr),
        "total_stair_segments": stair_breakdown["total_segments"],
        "total_stair_length_km": stair_breakdown["total_length_km"],
        "unramped_stair_segments": stair_breakdown["unramped_segments"],
        "bicycle_ramped_stair_segments": stair_breakdown["bicycle_ramped_segments"],
        "wheelchair_ramped_stair_segments": stair_breakdown["wheelchair_ramped_segments"],
        "total_barrier_curb_nodes": len(br),
        "total_road_segments": len(rd),
        "total_road_length_km": round(float(gdf_scored_districts["road_length_km"].sum()), 2),
        "verified_wheelchair_segments": dist_vc_segs,
        "verified_wheelchair_km": dist_vc_km,
        "walkable_unverified_segments": dist_unv_segs,
        "walkable_unverified_km": dist_unv_km,
        "inaccessible_segments": dist_inacc_segs,
        "inaccessible_km": dist_inacc_km,
        "bicycle_shared_segments": dist_bk_segs,
        "bicycle_shared_evidence_km": dist_bk_km,
        "cycleway_segments": dist_cyc_segs or 0,
        "cycleway_length_km": dist_cyc_km,
        "verified_wheelchair_by_source_km": verified_source_km,
        "verified_wheelchair_by_source_counts": verified_source_counts,
        "verified_wheelchair_open_traffy_count": verified_open_traffy_total,
        "verified_wheelchair_open_traffy_by_source": verified_open_traffy_by_source,
        "verified_wheelchair_evidence_taxonomy": {
            "measured_km": measured_wc_km,
            "measured_segments": measured_wc_segs,
            "inferred_km": inferred_wc_km,
            "inferred_segments": inferred_wc_segs,
        },
        "path_classification_breakdown": {
            "district_50": district_50_breakdown,
            "bbox_layer": bbox_breakdown,
            "stairs": stair_breakdown,
        },
        "width_compliance_summary": width_compliance_summary,
        "sub_1_50m_barriers_detected": narrow_barriers_cnt,
        "cv_blocked_by_active_obstacle_count": cv_blocked_by_obs_cnt,
        "cv_obstacle_blocked_count": cv_obs_flagged_cnt,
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
