"""
Error Analysis & Data Gap Diagnostic Module.

Audits systematic OSM missingness ('unknown' dominance), false-certainty risks,
bicycle-vs-wheelchair divergence, and vertical-layer topological ambiguities
across all 50 Bangkok districts.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import geopandas as gpd
import pandas as pd


def analyze_bangkok_data_gaps_and_errors(
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    gdf_scored_districts: gpd.GeoDataFrame,
    spatial_inference_lift: Optional[Dict[str, Any]] = None,
    cv_metrics: Optional[Dict[str, Any]] = None,
    osm_tag_enrichment_summary: Optional[Dict[str, Any]] = None,
    sqlite_obstacle_counts: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Perform a structured audit of data gaps, potential classification errors,
    and bicycle-vs-wheelchair divergence across the Bangkok dataset.
    """
    fw = bangkok_layers.get("footways", gpd.GeoDataFrame())
    cr = bangkok_layers.get("crossings", gpd.GeoDataFrame())
    st = bangkok_layers.get("stairs", gpd.GeoDataFrame())
    rd = bangkok_layers.get("roads", gpd.GeoDataFrame())

    # 1. Raw OSM Attribute Missingness (strictly excluding post-OSM CV and field-audit overrides)
    fw_total = max(len(fw), 1)
    cr_total = max(len(cr), 1)
    st_total = max(len(st), 1)
    rd_total = max(len(rd), 1)

    if not fw.empty:
        ev_src = (
            fw["wheelchair_evidence_source"].fillna("").astype(str)
            if "wheelchair_evidence_source" in fw.columns
            else pd.Series("", index=fw.index)
        )
        is_gt_audit = ev_src == "ground_truth_audit"
        ws_col = (
            fw["width_status"].fillna("unknown").astype(str)
            if "width_status" in fw.columns
            else pd.Series("unknown", index=fw.index)
        )
        raw_osm_width_known_cnt = int(((ws_col == "measured") & (~is_gt_audit)).sum())
        raw_osm_surface_known_cnt = int((fw["surface"] != "unknown").sum()) if "surface" in fw.columns else 0
        raw_osm_wc_known_cnt = int(((fw["wheelchair"] != "unknown") & (~is_gt_audit)).sum()) if "wheelchair" in fw.columns else 0
        raw_fw_width_unk_pct = round(float((1.0 - raw_osm_width_known_cnt / fw_total) * 100.0), 2)
        raw_fw_surface_unk_pct = round(float((1.0 - raw_osm_surface_known_cnt / fw_total) * 100.0), 2)
        raw_fw_wc_unk_pct = round(float((1.0 - raw_osm_wc_known_cnt / fw_total) * 100.0), 2)
    else:
        is_gt_audit = pd.Series(dtype=bool)
        raw_osm_width_known_cnt = 0
        raw_fw_width_unk_pct = 100.0
        raw_fw_surface_unk_pct = 100.0
        raw_fw_wc_unk_pct = 100.0

    # Prefer richer Geofabrik road stats when available instead of a smaller Overpass subset
    dist_road_total = (
        int(pd.to_numeric(gdf_scored_districts["road_segments"], errors="coerce").fillna(0).sum())
        if (not gdf_scored_districts.empty and "road_segments" in gdf_scored_districts.columns)
        else 0
    )
    if spatial_inference_lift and spatial_inference_lift.get("total_road_segments", 0) > len(rd):
        rd_unk_pct = round(float(spatial_inference_lift.get("remaining_unknown_pct", 0.0)), 2)
        art_unk_pct = round(float(spatial_inference_lift.get("arterial_unknown_pct", rd_unk_pct)), 2)
        road_stats_source = "geofabrik_pbf_spatial_inference_lift"
    elif dist_road_total > len(rd) and "road_sidewalk_unknown" in gdf_scored_districts.columns:
        rd_unk_sum = float(pd.to_numeric(gdf_scored_districts["road_sidewalk_unknown"], errors="coerce").fillna(0).sum())
        rd_unk_pct = round(rd_unk_sum / max(dist_road_total, 1) * 100.0, 2)
        if "arterial_road_segments" in gdf_scored_districts.columns and "arterial_sidewalk_unknown" in gdf_scored_districts.columns:
            art_tot_sum = float(pd.to_numeric(gdf_scored_districts["arterial_road_segments"], errors="coerce").fillna(0).sum())
            art_unk_sum = float(pd.to_numeric(gdf_scored_districts["arterial_sidewalk_unknown"], errors="coerce").fillna(0).sum())
            art_unk_pct = round(art_unk_sum / max(art_tot_sum, 1.0) * 100.0, 2)
        else:
            art_unk_pct = rd_unk_pct
        road_stats_source = "scored_50_district_geofabrik_roads"
    else:
        art_rd = rd[rd["highway"].isin(["primary", "secondary", "tertiary"])] if (not rd.empty and "highway" in rd.columns) else rd
        art_total = max(len(art_rd), 1)
        rd_unk_pct = round(float((rd["sidewalk_exists"] == "unknown").sum() / rd_total * 100.0), 2) if not rd.empty else 100.0
        art_unk_pct = round(float((art_rd["sidewalk_exists"] == "unknown").sum() / art_total * 100.0), 2) if not art_rd.empty else 100.0
        road_stats_source = "roads_layer_post_parallel_join"

    enrich_raw_miss = (
        osm_tag_enrichment_summary.get("raw_osm_missingness_pct", {})
        if (isinstance(osm_tag_enrichment_summary, dict) and dist_road_total > len(rd))
        else {}
    )
    cr_kerb_unk = (
        round(float(enrich_raw_miss["crossing_kerb_unknown_pct"]), 2)
        if "crossing_kerb_unknown_pct" in enrich_raw_miss
        else (round(float((cr["kerb"] == "unknown").sum() / cr_total * 100.0), 2) if not cr.empty else 100.0)
    )
    cr_sig_unk = (
        round(float(enrich_raw_miss["crossing_signals_unknown_pct"]), 2)
        if "crossing_signals_unknown_pct" in enrich_raw_miss
        else (round(float((cr["traffic_signals"] == "unknown").sum() / cr_total * 100.0), 2) if not cr.empty else 100.0)
    )
    cr_tact_unk = (
        round(float(enrich_raw_miss["crossing_tactile_unknown_pct"]), 2)
        if "crossing_tactile_unknown_pct" in enrich_raw_miss
        else (round(float((cr["tactile_paving"] == "unknown").sum() / cr_total * 100.0), 2) if not cr.empty else 100.0)
    )

    raw_osm_missingness = {
        "footway_width_unknown_pct": raw_fw_width_unk_pct,
        "footway_surface_unknown_pct": raw_fw_surface_unk_pct,
        "footway_wheelchair_unknown_pct": raw_fw_wc_unk_pct,
        "crossing_kerb_unknown_pct": cr_kerb_unk,
        "crossing_signals_unknown_pct": cr_sig_unk,
        "crossing_tactile_unknown_pct": cr_tact_unk,
        "stairs_ramp_unknown_pct": round(float((st["ramp"] == "unknown").sum() / st_total * 100.0), 2) if not st.empty else 100.0,
        "stairs_handrail_unknown_pct": round(float((st["handrail"] == "unknown").sum() / st_total * 100.0), 2) if not st.empty else 100.0,
        "road_sidewalk_unknown_pct": rd_unk_pct,
        "arterial_road_sidewalk_unknown_pct": art_unk_pct,
    }
    missingness = dict(raw_osm_missingness)

    # 2. Bicycle Infrastructure vs. Verified Wheelchair Divergence & Guardrails Audit
    bike_only_footways = int((fw["accessibility_evidence_class"] == "bicycle_shared_evidence").sum()) if not fw.empty else 0
    verified_wc_footways = int((fw["accessibility_evidence_class"] == "verified_wheelchair").sum()) if not fw.empty else 0
    narrow_barrier_footways = int((pd.to_numeric(fw.get("width_m"), errors="coerce") < 1.50).sum()) if not fw.empty else 0
    long_unsplit_local_ramps = (
        int((fw["tier_reason"] == "local_curb_ramp_on_long_unsplit_way").sum())
        if (not fw.empty and "tier_reason" in fw.columns)
        else 0
    )
    bike_ramp_only_stairs = int(
        ((st.get("ramp_bicycle", pd.Series(dtype=str)) == "yes") & (st["wheelchair"] != "yes")).sum()
    ) if not st.empty else 0

    divergence_audit = {
        "verified_wheelchair_footways": verified_wc_footways,
        "bicycle_shared_unverified_footways": bike_only_footways,
        "stairs_with_bicycle_ramp_but_not_wheelchair": bike_ramp_only_stairs,
        "sub_1_50m_barriers_detected": narrow_barrier_footways,
        "local_curb_ramp_long_unsplit_ways_excluded": long_unsplit_local_ramps,
        "scientific_guardrail": (
            "Bicycle lanes (highway=cycleway, bicycle=yes) and bicycle stair channels (ramp:bicycle=yes) "
            "are isolated into a separate bicycle_mobility_score and excluded from wheelchair_accessibility_score "
            "and dedicated G_wheelchair cycleway routing. Bare zebra crossings no longer certify whole ways."
        ),
    }

    # 3. Multi-layer / Elevated Skywalk Planar Intersection Risk
    elevated_footways = int((fw["layer"] != "0").sum()) if not fw.empty and "layer" in fw.columns else 0
    bridge_footways = int((fw["bridge"] != "no").sum()) if not fw.empty and "bridge" in fw.columns else 0

    topological_risks = {
        "elevated_or_underground_footway_segments": elevated_footways,
        "bridge_or_skywalk_segments": bridge_footways,
        "explanation": (
            "Elevated skywalks (layer=1/2) connect via highway=steps or elevators. "
            "Without explicit elevator nodes mapped in OSM, skywalk segments linked only by stairs "
            "become disconnected islands in strict wheelchair subgraphs."
        ),
    }

    # 4. Post-Fusion Coverage Audit & CV Statistics Reconciliation
    if not fw.empty:
        ws_series = fw["width_status"].fillna("unknown").astype(str) if "width_status" in fw.columns else pd.Series("unknown", index=fw.index)
        w_num_series = pd.to_numeric(fw["width_m"], errors="coerce") if "width_m" in fw.columns else pd.Series(float("nan"), index=fw.index)
        ev_src_s = fw["wheelchair_evidence_source"].fillna("").astype(str) if "wheelchair_evidence_source" in fw.columns else pd.Series("", index=fw.index)
        is_gt_row = ev_src_s == "ground_truth_audit"

        raw_osm_width_measured = int(((ws_series == "measured") & (~is_gt_row)).sum())
        field_audit_width_measured = int(((ws_series == "measured") & is_gt_row).sum())
        cv_width_measured = int((ws_series == "cv_measured").sum())
        cv_width_narrow_barrier = int(((ws_series == "cv_measured") & (w_num_series < 1.50)).sum())
        cv_width_compliant_unblocked = int(((ws_series == "cv_measured") & (w_num_series >= 1.50)).sum())
        unknown_width_post_cv = int((ws_series == "unknown").sum())

        ml_width_count = (
            int(pd.to_numeric(fw["ml_predicted_width_m"], errors="coerce").notna().sum())
            if "ml_predicted_width_m" in fw.columns
            else 0
        )
        ml_curb_count = (
            int(pd.to_numeric(fw["ml_curb_ramp_prob"], errors="coerce").notna().sum())
            if "ml_curb_ramp_prob" in fw.columns
            else 0
        )
        ml_tactile_count = (
            int(pd.to_numeric(fw["ml_tactile_paving_prob"], errors="coerce").notna().sum())
            if "ml_tactile_paving_prob" in fw.columns
            else 0
        )
        cv_verified_count = (
            int(fw["cv_verified"].fillna(False).astype(bool).sum())
            if "cv_verified" in fw.columns
            else int((ev_src_s == "cv_detection").sum())
        )
        cv_curb_ramp_post_cnt = (
            int(fw["cv_curb_ramp"].fillna(False).astype(bool).sum())
            if "cv_curb_ramp" in fw.columns
            else 0
        )
        cv_tactile_post_cnt = (
            int(fw["cv_tactile_detected"].fillna(False).astype(bool).sum())
            if "cv_tactile_detected" in fw.columns
            else 0
        )
        traffy_tagged_count = (
            int((pd.to_numeric(fw["traffy_obstacle_count"], errors="coerce").fillna(0) > 0).sum())
            if "traffy_obstacle_count" in fw.columns
            else 0
        )
        cv_obs_blocked_count = (
            int(fw["cv_obstacle_blocked"].fillna(False).astype(bool).sum())
            if "cv_obstacle_blocked" in fw.columns
            else 0
        )
        cv_blocked_by_active_obs_count = (
            int((fw["tier_reason"] == "cv_blocked_by_active_obstacle").sum())
            if "tier_reason" in fw.columns
            else 0
        )
        cv_narrow_inacc_enforced_cnt = int(
            ((fw["accessibility_evidence_class"] == "inaccessible") & (ev_src_s == "cv_detection")).sum()
        ) if "accessibility_evidence_class" in fw.columns else 0
        cv_promoted_wc_mask = (
            (fw["accessibility_evidence_class"] == "verified_wheelchair") & (ev_src_s == "cv_detection")
        ) if "accessibility_evidence_class" in fw.columns else pd.Series(False, index=fw.index)
        cv_promoted_wc_cnt = int(cv_promoted_wc_mask.sum())
        if cv_promoted_wc_cnt > 0 and fw.crs is not None:
            cv_promoted_wc_km = round(float(fw.loc[cv_promoted_wc_mask].to_crs("EPSG:32647").geometry.length.sum() / 1000.0), 2)
        else:
            cv_promoted_wc_km = 0.0
    else:
        raw_osm_width_measured = field_audit_width_measured = cv_width_measured = 0
        cv_width_narrow_barrier = cv_width_compliant_unblocked = unknown_width_post_cv = 0
        ml_width_count = ml_curb_count = ml_tactile_count = 0
        cv_verified_count = cv_curb_ramp_post_cnt = cv_tactile_post_cnt = 0
        traffy_tagged_count = cv_obs_blocked_count = cv_blocked_by_active_obs_count = 0
        cv_narrow_inacc_enforced_cnt = cv_promoted_wc_cnt = 0
        cv_promoted_wc_km = 0.0

    total_observed_width = raw_osm_width_measured + field_audit_width_measured + cv_width_measured
    post_cv_width_unknown_pct = round(unknown_width_post_cv / fw_total * 100.0, 2) if not fw.empty else 100.0
    ml_artifact_rows = (
        int(osm_tag_enrichment_summary.get("footways_enriched", 0))
        if isinstance(osm_tag_enrichment_summary, dict)
        else 0
    )

    post_fusion_coverage = {
        "raw_osm_width_measured_count": raw_osm_width_measured,
        "raw_osm_width_measured_pct": round(raw_osm_width_measured / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "raw_osm_width_unknown_pct": raw_fw_width_unk_pct,
        "field_audit_width_measured_count": field_audit_width_measured,
        "field_audit_width_measured_pct": round(field_audit_width_measured / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "cv_width_measured_count": cv_width_measured,
        "cv_width_measured_pct": round(cv_width_measured / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "cv_width_narrow_barrier_count": cv_width_narrow_barrier,
        "cv_width_compliant_unblocked_count": cv_width_compliant_unblocked,
        "total_observed_width_count": total_observed_width,
        "total_observed_width_pct": round(total_observed_width / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "post_cv_width_unknown_count": unknown_width_post_cv,
        "post_cv_width_unknown_pct": post_cv_width_unknown_pct,
        "ml_predicted_width_count": ml_width_count,
        "ml_predicted_width_pct": round(ml_width_count / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "ml_curb_ramp_prob_count": ml_curb_count,
        "ml_tactile_paving_prob_count": ml_tactile_count,
        "ml_enrichment_artifact_rows": ml_artifact_rows,
        "cv_verified_footways_count": cv_verified_count,
        "cv_matched_footways_count": cv_verified_count,
        "cv_promoted_verified_wheelchair_count": cv_promoted_wc_cnt,
        "cv_promoted_verified_wheelchair_km": cv_promoted_wc_km,
        "cv_curb_ramp_applied_count": cv_curb_ramp_post_cnt,
        "cv_tactile_applied_count": cv_tactile_post_cnt,
        "cv_obstacle_blocked_count": cv_obs_blocked_count,
        "cv_blocked_by_active_obstacle_count": cv_blocked_by_active_obs_count,
        "traffy_tagged_footways_count": traffy_tagged_count,
        "road_stats_source": road_stats_source,
        "audit_note": (
            "raw_osm_missingness_pct (and attribute_missingness_pct) exclude post-OSM CV and field-audit overrides. "
            "Road sidewalk unknown rates reflect post-parallel-footway spatial inference on OSM centerlines. "
            "CV-measured widths carry width_status='cv_measured', and LightGBM ml_* predictions stay strictly in "
            "separate advisory columns (never overwriting osm_explicit or measured values)."
        ),
    }

    # Explicit reconciliation of all CV metrics across the pipeline and UI
    sqlite_cv_total = int(sqlite_obstacle_counts.get("cv", 0)) if isinstance(sqlite_obstacle_counts, dict) else 0
    sqlite_cv_active = int(sqlite_obstacle_counts.get("cv_active", 0)) if isinstance(sqlite_obstacle_counts, dict) else 0
    sqlite_cv_after = int(sqlite_obstacle_counts.get("cv_traffy_after", 0)) if isinstance(sqlite_obstacle_counts, dict) else 0
    cv_photos_total = int(cv_metrics.get("dataset_size", 0)) if isinstance(cv_metrics, dict) else 0
    cv_sources = dict(cv_metrics.get("sources", {})) if isinstance(cv_metrics, dict) else {}
    pre_guard_width = (
        int(osm_tag_enrichment_summary.get("cv_measured_width_added", 0))
        if isinstance(osm_tag_enrichment_summary, dict)
        else 0
    )
    pre_guard_ramp = (
        int(osm_tag_enrichment_summary.get("cv_curb_ramp_segments", 0))
        if isinstance(osm_tag_enrichment_summary, dict)
        else 0
    )
    pre_guard_tactile = (
        int(osm_tag_enrichment_summary.get("cv_tactile_segments", 0))
        if isinstance(osm_tag_enrichment_summary, dict)
        else 0
    )
    cv_statistics_reconciliation = {
        "street_photos_evaluated_total": cv_photos_total,
        "street_photos_by_source": cv_sources,
        "sqlite_cv_obstacle_records_total": sqlite_cv_total,
        "sqlite_cv_active_open_count": sqlite_cv_active,
        "sqlite_cv_traffy_after_resolved_count": sqlite_cv_after,
        "cv_matched_footways_count": cv_verified_count,
        "cv_obstacle_flagged_footways_count": cv_obs_blocked_count,
        "pre_guardrail_raw_cv_width_candidates": pre_guard_width,
        "pre_guardrail_raw_cv_curb_ramp_candidates": pre_guard_ramp,
        "pre_guardrail_raw_cv_tactile_candidates": pre_guard_tactile,
        "post_guardrail_cv_width_applied_count": cv_width_measured,
        "post_guardrail_cv_width_narrow_barrier_count": cv_width_narrow_barrier,
        "post_guardrail_cv_width_compliant_unblocked_count": cv_width_compliant_unblocked,
        "post_guardrail_cv_curb_ramp_count": cv_curb_ramp_post_cnt,
        "post_guardrail_cv_tactile_count": cv_tactile_post_cnt,
        "cv_rule_blocked_by_active_obstacle_count": cv_blocked_by_active_obs_count,
        "cv_narrow_inaccessible_enforced_count": cv_narrow_inacc_enforced_cnt,
        "cv_promoted_verified_wheelchair_count": cv_promoted_wc_cnt,
        "cv_promoted_verified_wheelchair_km": cv_promoted_wc_km,
        "definitions": {
            "street_photos_evaluated_total": "Geo-tagged Bangkok photos evaluated by MobileNetV3-Large in bangkok_cv_detections.geojson.gz.",
            "sqlite_cv_obstacle_records_total": "Obstacle records extracted into SQLite (active detections plus traffy_after post-fix photos normalized to resolved).",
            "cv_matched_footways_count": "Footway segments spatially matched within 20 m of CV imagery (legacy key: cv_verified_footways_count). Does NOT mean wheelchair-certified.",
            "cv_obstacle_flagged_footways_count": "CV-matched footways where imagery detected an obstacle or passable_prob < 0.5, blocking positive wheelchair promotion.",
            "pre_guardrail_raw_cv_width_candidates": "Pre-guardrail CV estimates referenced by LightGBM tag enrichment prior to active-obstacle and open-Traffy gating.",
            "post_guardrail_cv_width_applied_count": "CV width measurements retained after obstacle/Traffy gating (narrow <1.50 m barriers are always retained; >=1.50 m only when unblocked).",
            "cv_promoted_verified_wheelchair_count": "Footways certified verified_wheelchair solely from unblocked CV evidence (0 active open Traffy conflicts).",
        },
    }

    # 5. Districts with Highest Data Uncertainty (Lowest Data Confidence Score)
    low_confidence_districts = (
        gdf_scored_districts.nsmallest(10, "data_confidence_score")[
            [
                "district_name_en",
                "name",
                "footway_segments",
                "road_sidewalk_unknown_ratio",
                "data_confidence_score",
                "accessibility_score",
            ]
        ].to_dict(orient="records")
        if not gdf_scored_districts.empty
        else []
    )

    dist_fw_sum = int(gdf_scored_districts["footway_segments"].sum()) if (not gdf_scored_districts.empty and "footway_segments" in gdf_scored_districts.columns) else len(fw)
    boundary_note = (
        f"Bbox-extracted footways layer has {len(fw)} segments vs {dist_fw_sum} joined inside the "
        f"50 Bangkok administrative district polygons (delta={len(fw) - dist_fw_sum}). "
        "District aggregates exclude perimeter features outside official 50-Khet boundaries."
    )

    result: Dict[str, Any] = {
        "raw_osm_missingness_pct": raw_osm_missingness,
        "attribute_missingness_pct": missingness,
        "post_fusion_coverage": post_fusion_coverage,
        "cv_statistics_reconciliation": cv_statistics_reconciliation,
        "bicycle_vs_wheelchair_divergence": divergence_audit,
        "topological_and_vertical_layer_risks": topological_risks,
        "boundary_note": boundary_note,
        "lowest_confidence_districts": low_confidence_districts,
    }
    if not gdf_scored_districts.empty and "traffy_open_unique_count" in gdf_scored_districts.columns:
        result["total_open_traffy_unique"] = int(
            pd.to_numeric(gdf_scored_districts["traffy_open_unique_count"], errors="coerce").fillna(0).sum()
        )
    if not gdf_scored_districts.empty and "wheelchair_lcc_ratio" in gdf_scored_districts.columns:
        wc_lcc_s = pd.to_numeric(gdf_scored_districts["wheelchair_lcc_ratio"], errors="coerce")
        if wc_lcc_s.notna().any():
            result["mean_wheelchair_lcc_ratio"] = round(float(wc_lcc_s.mean()), 4)
    if not gdf_scored_districts.empty and "data_confidence_score" in gdf_scored_districts.columns:
        sc_col = (
            "wheelchair_accessibility_score"
            if "wheelchair_accessibility_score" in gdf_scored_districts.columns
            else "accessibility_score"
        )
        if sc_col in gdf_scored_districts.columns and len(gdf_scored_districts) >= 2:
            pr = gdf_scored_districts[sc_col].corr(gdf_scored_districts["data_confidence_score"])
            result["accessibility_confidence_pearson_r"] = 0.0 if pd.isna(pr) else round(float(pr), 4)
    return result
