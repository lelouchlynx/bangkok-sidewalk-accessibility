"""
Error Analysis & Data Gap Diagnostic Module.

Audits systematic OSM missingness ('unknown' dominance), false-certainty risks,
bicycle-vs-wheelchair divergence, and vertical-layer topological ambiguities
across all 50 Bangkok districts.
"""

from __future__ import annotations

from typing import Any, Dict

import geopandas as gpd
import pandas as pd


def analyze_bangkok_data_gaps_and_errors(
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    gdf_scored_districts: gpd.GeoDataFrame,
) -> Dict[str, Any]:
    """
    Perform a structured audit of data gaps, potential classification errors,
    and bicycle-vs-wheelchair divergence across the Bangkok dataset.
    """
    fw = bangkok_layers.get("footways", gpd.GeoDataFrame())
    cr = bangkok_layers.get("crossings", gpd.GeoDataFrame())
    st = bangkok_layers.get("stairs", gpd.GeoDataFrame())
    rd = bangkok_layers.get("roads", gpd.GeoDataFrame())

    # 1. Attribute Missingness ('unknown' rates)
    fw_total = max(len(fw), 1)
    cr_total = max(len(cr), 1)
    st_total = max(len(st), 1)
    rd_total = max(len(rd), 1)

    art_rd = rd[rd["highway"].isin(["primary", "secondary", "tertiary"])] if (not rd.empty and "highway" in rd.columns) else rd
    art_total = max(len(art_rd), 1)
    missingness = {
        "footway_width_unknown_pct": round(float((fw["width_status"] == "unknown").sum() / fw_total * 100.0), 2) if not fw.empty else 100.0,
        "footway_surface_unknown_pct": round(float((fw["surface"] == "unknown").sum() / fw_total * 100.0), 2) if not fw.empty else 100.0,
        "footway_wheelchair_unknown_pct": round(float((fw["wheelchair"] == "unknown").sum() / fw_total * 100.0), 2) if not fw.empty else 100.0,
        "crossing_kerb_unknown_pct": round(float((cr["kerb"] == "unknown").sum() / cr_total * 100.0), 2) if not cr.empty else 100.0,
        "crossing_signals_unknown_pct": round(float((cr["traffic_signals"] == "unknown").sum() / cr_total * 100.0), 2) if not cr.empty else 100.0,
        "crossing_tactile_unknown_pct": round(float((cr["tactile_paving"] == "unknown").sum() / cr_total * 100.0), 2) if not cr.empty else 100.0,
        "stairs_ramp_unknown_pct": round(float((st["ramp"] == "unknown").sum() / st_total * 100.0), 2) if not st.empty else 100.0,
        "stairs_handrail_unknown_pct": round(float((st["handrail"] == "unknown").sum() / st_total * 100.0), 2) if not st.empty else 100.0,
        "road_sidewalk_unknown_pct": round(float((rd["sidewalk_exists"] == "unknown").sum() / rd_total * 100.0), 2) if not rd.empty else 100.0,
        "arterial_road_sidewalk_unknown_pct": round(float((art_rd["sidewalk_exists"] == "unknown").sum() / art_total * 100.0), 2) if not art_rd.empty else 100.0,
    }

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

    # 4. Post-Fusion Coverage Audit (CV-measured + ML-imputed kept strictly separate from raw OSM missingness)
    if not fw.empty:
        raw_osm_width_measured = int((fw["width_status"] == "measured").sum()) if "width_status" in fw.columns else 0
        cv_width_measured = int((fw["width_status"] == "cv_measured").sum()) if "width_status" in fw.columns else 0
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
            else int((fw.get("wheelchair_evidence_source", pd.Series("", index=fw.index)) == "cv_detection").sum())
        )
        traffy_tagged_count = (
            int((pd.to_numeric(fw["traffy_obstacle_count"], errors="coerce").fillna(0) > 0).sum())
            if "traffy_obstacle_count" in fw.columns
            else 0
        )
    else:
        raw_osm_width_measured = cv_width_measured = 0
        ml_width_count = ml_curb_count = ml_tactile_count = 0
        cv_verified_count = traffy_tagged_count = 0

    total_observed_width = raw_osm_width_measured + cv_width_measured
    post_fusion_coverage = {
        "raw_osm_width_measured_count": raw_osm_width_measured,
        "raw_osm_width_measured_pct": round(raw_osm_width_measured / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "cv_width_measured_count": cv_width_measured,
        "cv_width_measured_pct": round(cv_width_measured / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "total_observed_width_count": total_observed_width,
        "total_observed_width_pct": round(total_observed_width / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "ml_predicted_width_count": ml_width_count,
        "ml_predicted_width_pct": round(ml_width_count / fw_total * 100.0, 2) if not fw.empty else 0.0,
        "ml_curb_ramp_prob_count": ml_curb_count,
        "ml_tactile_paving_prob_count": ml_tactile_count,
        "cv_verified_footways_count": cv_verified_count,
        "traffy_tagged_footways_count": traffy_tagged_count,
        "audit_note": (
            "Raw OSM missingness percentages remain untouched in attribute_missingness_pct. "
            "CV-measured widths are recorded as width_status='cv_measured', and ML-imputed "
            "estimates are tracked strictly in separate ml_* columns (never faking width_status='measured')."
        ),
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

    return {
        "attribute_missingness_pct": missingness,
        "post_fusion_coverage": post_fusion_coverage,
        "bicycle_vs_wheelchair_divergence": divergence_audit,
        "topological_and_vertical_layer_risks": topological_risks,
        "lowest_confidence_districts": low_confidence_districts,
    }
