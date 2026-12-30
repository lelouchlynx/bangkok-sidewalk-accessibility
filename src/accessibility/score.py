"""
Accessibility Scoring & Data Confidence Index Module.

Computes a transparent, multi-criteria Accessibility Intelligence Score (0-100)
and a separate Data Completeness / Confidence Score (0-100) for all 50 Bangkok
districts and individual corridor segments.
"""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd


def _robust_min_max_scale(series: pd.Series, q_high: float = 0.90) -> pd.Series:
    """Scale a non-negative metric series to [0, 100] capped at the 90th percentile."""
    s = pd.to_numeric(series, errors="coerce").fillna(0.0).clip(lower=0.0)
    upper = float(s.quantile(q_high)) if len(s) > 1 else float(s.max())
    if upper <= 1e-9:
        upper = float(s.max())
    if upper <= 1e-9:
        return pd.Series(0.0, index=series.index)
    return (s / upper * 100.0).clip(0.0, 100.0)


def assign_accessibility_grade(score: float) -> str:
    """Assign letter grade and descriptive tier from a [0, 100] accessibility score."""
    if score >= 75.0:
        return "A (High Accessibility)"
    if score >= 60.0:
        return "B (Moderate-High)"
    if score >= 45.0:
        return "C (Moderate)"
    if score >= 30.0:
        return "D (Low / Fragmented)"
    return "E (Critical Infrastructure Gap)"


def compute_district_accessibility_scores(gdf_districts_agg: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Compute two strictly separated district evaluations across all 50 Bangkok districts:
      - Stream A: `wheelchair_accessibility_score` (0-100, aliased to `accessibility_score`)
        using scale-free mapped quality ratios and zero bicycle lane contribution:
          1. Coverage & Footway-to-Road Presence: 15%
          2. Network Continuity & Step-Free Share:  25%
          3. Crossing Safety, Curb & Tactile Ratio: 20%
          4. Barrier-Free Ratio (<1.50m & Stairs):  20%
          5. Verified Wheelchair & Width Rate:      20%
      - Stream B: `bicycle_mobility_score` (0-100) evaluated purely on cycleways,
        shared bike lanes, and bicycle-ramped crossings/stairs.
      - Axis Y: `data_confidence_score` (0-100) + `district_quadrant` separating
        OSM mapping completeness from observed physical accessibility quality.

    Any optional real-data columns from Traffy Fondue, CV inference, or ML
    enrichment (`traffy_obstacle_count`, `cv_verified_segments`,
    `ml_enriched_segments`, etc.) are preserved untouched on the output
    GeoDataFrame without altering bicycle isolation or wheelchair score weights.
    """
    if gdf_districts_agg.empty:
        return gdf_districts_agg.copy()

    df = gdf_districts_agg.copy()

    # ==========================================================================
    # STREAM A: WHEELCHAIR ACCESSIBILITY SCORE (0% Bicycle Contamination,
    #           Scale-Free Mapped Quality Ratios to Decouple Mapping Completeness)
    # ==========================================================================
    ped_fw_km = (
        df["pedestrian_footway_length_km"]
        if "pedestrian_footway_length_km" in df.columns
        else df["footway_length_km"]
    )
    art_sw_yes_ratio = (
        df["arterial_sidewalk_yes_ratio"]
        if "arterial_sidewalk_yes_ratio" in df.columns
        else df["road_sidewalk_yes_ratio"]
    )
    art_sw_unk_ratio = (
        df["arterial_sidewalk_unknown_ratio"]
        if "arterial_sidewalk_unknown_ratio" in df.columns
        else df["road_sidewalk_unknown_ratio"]
    )

    # 1. Coverage Subscore (15%): Bayesian-shrunk known arterial sidewalk ratio
    #    (avoids treating unknown tags as 0) + log-damped footway-to-road ratio
    if "arterial_sidewalk_yes" in df.columns and "arterial_sidewalk_no" in df.columns:
        sw_yes = pd.to_numeric(df["arterial_sidewalk_yes"], errors="coerce").fillna(0.0).clip(lower=0.0)
        sw_no = pd.to_numeric(df["arterial_sidewalk_no"], errors="coerce").fillna(0.0).clip(lower=0.0)
        s_art_sw = (((sw_yes + 5.0 * 0.5) / (sw_yes + sw_no + 5.0)).clip(0.0, 1.0) * 100.0)
    elif "road_sidewalk_yes" in df.columns and "road_sidewalk_no" in df.columns:
        sw_yes = pd.to_numeric(df["road_sidewalk_yes"], errors="coerce").fillna(0.0).clip(lower=0.0)
        sw_no = pd.to_numeric(df["road_sidewalk_no"], errors="coerce").fillna(0.0).clip(lower=0.0)
        s_art_sw = (((sw_yes + 5.0 * 0.5) / (sw_yes + sw_no + 5.0)).clip(0.0, 1.0) * 100.0)
    else:
        s_art_sw = (art_sw_yes_ratio * 100.0).clip(0.0, 100.0)

    fw_road_ratio = pd.to_numeric(df["footway_to_road_length_ratio"], errors="coerce").fillna(0.0).clip(lower=0.0, upper=1.0)
    s_fw_road = (np.log1p(fw_road_ratio * 10.0) / np.log1p(10.0) * 100.0).clip(0.0, 100.0)
    df["subscore_coverage"] = (0.80 * s_art_sw + 0.20 * s_fw_road).round(2)

    # 2. Continuity Subscore (25%): Wheelchair connected-component ratio (when available)
    #    blended with non-cycle walkable share and step-free rate
    walkable_share = (ped_fw_km / (ped_fw_km + df["stair_length_km"] + 1e-6)).clip(0.0, 1.0)
    has_network = (ped_fw_km > 0.05).astype(float)
    step_free_rate = (1.0 - (df["stairs_per_footway_km"] / 2.5).clip(0.0, 1.0)) * 100.0
    fallback_cont = 0.70 * walkable_share * 100.0 + 0.30 * step_free_rate
    if "wheelchair_lcc_ratio" in df.columns:
        wc_lcc = pd.to_numeric(df["wheelchair_lcc_ratio"], errors="coerce")
        has_lcc = wc_lcc.notna() & np.isfinite(wc_lcc.fillna(0.0))
        wc_lcc_pct = wc_lcc.fillna(0.0).clip(0.0, 1.0) * 100.0
        lcc_cont = 0.50 * wc_lcc_pct + 0.35 * walkable_share * 100.0 + 0.15 * step_free_rate
        raw_cont = np.where(has_lcc, lcc_cont, fallback_cont)
    else:
        raw_cont = fallback_cont
    df["subscore_continuity"] = (has_network * raw_cont).round(2)

    # 3. Crossing Safety & Curb Subscore (20%): Per-crossing protection, curb-ramp, and tactile quality ratios
    s_cr_protected = ((0.60 * df["signalized_crossing_ratio"] + 0.40 * df["marked_crossing_ratio"]) * 100.0).clip(0.0, 100.0)
    curb_cr_ratio = (
        df["curb_lowered_crossing_ratio"]
        if "curb_lowered_crossing_ratio" in df.columns
        else (df["curb_lowered_crossings"] / df["crossing_count"].replace(0, np.nan)).fillna(0.0).clip(0.0, 1.0)
    )
    tact_cr_ratio = (
        df["tactile_crossing_ratio"]
        if "tactile_crossing_ratio" in df.columns
        else pd.Series(0.0, index=df.index)
    )
    has_crossings = (df["crossing_count"] > 0).astype(float)
    df["subscore_crossings"] = (
        has_crossings * (0.50 * s_cr_protected + 0.35 * (curb_cr_ratio * 100.0) + 0.15 * (tact_cr_ratio * 100.0))
    ).round(2)

    # 4. Barrier-Free Subscore (20%): Per-km penalty for unramped stairs, <1.50m narrow segments,
    #    OSM physical obstacles, and active open Traffy Fondue complaints (using unique ticket counts
    #    when available to avoid 25m segment-buffer double-counting).
    narrow_cnt = df["narrow_barrier_segments"] if "narrow_barrier_segments" in df.columns else pd.Series(0.0, index=df.index)
    if "traffy_open_unique_count" in df.columns:
        traffy_open_series = pd.to_numeric(df["traffy_open_unique_count"], errors="coerce").fillna(0.0).clip(lower=0.0)
    elif "traffy_open_count" in df.columns:
        traffy_open_series = pd.to_numeric(df["traffy_open_count"], errors="coerce").fillna(0.0).clip(lower=0.0)
    else:
        traffy_open_series = pd.Series(0.0, index=df.index)
    ped_denom = ped_fw_km.replace(0, np.nan)
    unramped_per_km = (df["unramped_barrier_stairs"] / ped_denom).fillna(0.0)
    narrow_per_km = (narrow_cnt / ped_denom).fillna(0.0)
    obstacles_per_km = (df["physical_obstacle_nodes"] / ped_denom).fillna(0.0)
    open_traffy_per_km = (traffy_open_series / ped_denom).fillna(0.0)
    traffy_penalty = np.minimum(35.0, open_traffy_per_km * 3.5)
    barrier_penalty = (unramped_per_km * 10.0 + narrow_per_km * 8.0 + obstacles_per_km * 4.0 + traffy_penalty).clip(0.0, 100.0)
    df["subscore_barrier_free"] = np.where(
        ped_fw_km > 0.0,
        (100.0 - barrier_penalty).clip(10.0, 100.0),
        20.0,
    ).round(2)

    # 5. Verified Wheelchair Quality Subscore (20%): Verified wheelchair share & compliant width ratio (0% bicycle)
    wc_len_ratio = (
        df["verified_wheelchair_length_ratio"]
        if "verified_wheelchair_length_ratio" in df.columns
        else (df["verified_wheelchair_km"] / ped_denom).fillna(0.0).clip(0.0, 1.0)
    )
    s_verified_share = _robust_min_max_scale(wc_len_ratio, q_high=0.90)
    w_comp_ratio = (
        pd.to_numeric(df["width_compliant_among_measured_ratio"], errors="coerce").fillna(0.0)
        if "width_compliant_among_measured_ratio" in df.columns
        else pd.Series(0.0, index=df.index)
    )
    has_measured_w = df["width_measured_segments"] > 0
    s_verified_wc = np.where(
        has_measured_w,
        0.65 * s_verified_share + 0.35 * (w_comp_ratio * 100.0),
        s_verified_share,
    )
    df["subscore_verified_wheelchair"] = pd.Series(s_verified_wc, index=df.index).round(2)

    # Composite Wheelchair Accessibility Score (0 - 100)
    df["wheelchair_accessibility_score"] = (
        0.15 * df["subscore_coverage"]
        + 0.25 * df["subscore_continuity"]
        + 0.20 * df["subscore_crossings"]
        + 0.20 * df["subscore_barrier_free"]
        + 0.20 * df["subscore_verified_wheelchair"]
    ).round(2)
    # Alias kept for downstream schema compatibility; strictly equals wheelchair_accessibility_score
    df["accessibility_score"] = df["wheelchair_accessibility_score"]

    # ==========================================================================
    # STREAM B: BICYCLE MOBILITY SCORE (Dedicated Cycleways & Shared Corridors)
    # ==========================================================================
    bike_km = df["bicycle_infrastructure_km"] if "bicycle_infrastructure_km" in df.columns else df["bicycle_shared_km"]
    bike_road_ratio = (
        df["bicycle_to_road_length_ratio"]
        if "bicycle_to_road_length_ratio" in df.columns
        else (bike_km / df["road_length_km"].replace(0, np.nan)).fillna(0.0).clip(0.0, 1.0)
    )
    road_cycle_ratio = (
        df["road_cycleway_ratio"]
        if "road_cycleway_ratio" in df.columns
        else (df["road_cycleway_segments"] / df["road_segments"].replace(0, np.nan)).fillna(0.0).clip(0.0, 1.0)
    )
    bike_ramped = df["bicycle_ramped_stairs"] if "bicycle_ramped_stairs" in df.columns else pd.Series(0.0, index=df.index)
    bike_stair_ratio = (bike_ramped / df["stair_segments"].replace(0, np.nan)).fillna(0.0).clip(0.0, 1.0)

    s_bike_ratio = _robust_min_max_scale(bike_road_ratio, q_high=0.90)
    s_bike_scale = _robust_min_max_scale(bike_km, q_high=0.90)
    s_road_cycle = _robust_min_max_scale(road_cycle_ratio, q_high=0.90)
    s_bike_ramp = (bike_stair_ratio * 100.0).clip(0.0, 100.0)

    df["bicycle_mobility_score"] = (
        0.45 * s_bike_ratio + 0.30 * s_bike_scale + 0.15 * s_road_cycle + 0.10 * s_bike_ramp
    ).round(2)
    df["bicycle_mobility_grade"] = df["bicycle_mobility_score"].apply(assign_accessibility_grade)
    df["bicycle_mobility_rank"] = df["bicycle_mobility_score"].rank(ascending=False, method="min").astype(int)

    # Separate Data Completeness / Confidence Index (0 - 100)
    known_arterial_sw_ratio = 1.0 - art_sw_unk_ratio
    s_density_completeness = _robust_min_max_scale(df["footway_density_km_per_km2"], q_high=0.90)
    s_mapped_volume = _robust_min_max_scale(np.log1p(df["footway_segments"] + df["crossing_count"]), q_high=0.90)
    df["data_confidence_score"] = (
        0.35 * (known_arterial_sw_ratio * 100.0)
        + 0.15 * (df["width_known_ratio"] * 100.0)
        + 0.25 * s_density_completeness
        + 0.25 * s_mapped_volume
    ).round(2)

    # 2D Quadrant Classification (Observed Wheelchair Accessibility vs Mapping Completeness)
    score_thresh = float(df["wheelchair_accessibility_score"].median()) if len(df) >= 10 else 50.0
    conf_thresh = float(df["data_confidence_score"].median()) if len(df) >= 10 else 50.0

    def _quadrant(r: pd.Series) -> str:
        high_acc = float(r["wheelchair_accessibility_score"]) >= score_thresh
        high_conf = float(r["data_confidence_score"]) >= conf_thresh
        if high_acc and high_conf:
            return "Verified Accessible Leader"
        if not high_acc and high_conf:
            return "Mapped Priority Deficit"
        if high_acc and not high_conf:
            return "Promising Under-Tagged"
        return "Data-Sparse / Needs Survey"

    df["district_quadrant"] = df.apply(_quadrant, axis=1)

    df["accessibility_grade"] = df["accessibility_score"].apply(assign_accessibility_grade)
    df["accessibility_rank"] = df["accessibility_score"].rank(ascending=False, method="min").astype(int)
    df = df.sort_values(["accessibility_rank", "district_name_en"]).reset_index(drop=True)

    return df
