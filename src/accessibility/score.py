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
    Compute the 5 component sub-scores, composite Accessibility Score (0-100),
    Data Completeness Confidence Index (0-100), letter grade, and priority rank
    across all 50 Bangkok districts.

    Sub-score weights (aligned with configs/config.yaml):
        1. Coverage & Sidewalk Presence:       30%
        2. Network Continuity & Walkability:   25%
        3. Crossing Protection & Curb Ramps:   20%
        4. Barrier-Free Ratio (Stair/Obstacle):15%
        5. Wheeled & Shared-Bike Support:      10%
    """
    if gdf_districts_agg.empty:
        return gdf_districts_agg.copy()

    df = gdf_districts_agg.copy()

    # 1. Coverage Subscore (30%): Footway density + road sidewalk confirmed ratio + footway/road ratio
    s_fw_density = _robust_min_max_scale(df["footway_density_km_per_km2"], q_high=0.90)
    s_road_sw = (df["road_sidewalk_yes_ratio"] * 100.0).clip(0.0, 100.0)
    s_fw_road = _robust_min_max_scale(df["footway_to_road_length_ratio"], q_high=0.90)
    df["subscore_coverage"] = (0.45 * s_fw_density + 0.35 * s_road_sw + 0.20 * s_fw_road).round(2)

    # 2. Continuity Subscore (25%): Walkable network scale vs stair interruption
    walkable_share = (
        df["footway_length_km"] / (df["footway_length_km"] + df["stair_length_km"] + 1e-6)
    ).clip(0.0, 1.0)
    has_network = (df["footway_length_km"] > 0.05).astype(float)
    s_scale = _robust_min_max_scale(np.log1p(df["footway_length_km"]), q_high=0.90)
    df["subscore_continuity"] = (has_network * (0.65 * walkable_share * 100.0 + 0.35 * s_scale)).round(2)

    # 3. Crossing Safety & Curb Subscore (20%): Crossing density + signalized/marked share + curb cuts
    crossing_per_road_km = (df["crossing_count"] / df["road_length_km"].replace(0, np.nan)).fillna(0.0)
    s_cr_density = _robust_min_max_scale(crossing_per_road_km, q_high=0.90)
    s_cr_protected = ((0.60 * df["signalized_crossing_ratio"] + 0.40 * df["marked_crossing_ratio"]) * 100.0).clip(0.0, 100.0)
    s_curbs = _robust_min_max_scale(df["curb_lowered_crossings"] + df["accessible_curb_nodes"], q_high=0.90)
    df["subscore_crossings"] = (0.45 * s_cr_density + 0.35 * s_cr_protected + 0.20 * s_curbs).round(2)

    # 4. Barrier-Free Subscore (15%): Penalizes un-ramped stair barriers and physical obstacles per footway km
    unramped_per_km = (df["unramped_barrier_stairs"] / df["footway_length_km"].replace(0, np.nan)).fillna(0.0)
    obstacles_per_km = (df["physical_obstacle_nodes"] / df["footway_length_km"].replace(0, np.nan)).fillna(0.0)
    barrier_penalty = (unramped_per_km * 12.0 + obstacles_per_km * 4.0).clip(0.0, 100.0)
    df["subscore_barrier_free"] = np.where(
        df["footway_length_km"] > 0.0,
        (100.0 - barrier_penalty).clip(10.0, 100.0),
        20.0,
    ).round(2)

    # 5. Wheeled & Shared-Path Support Subscore (10%):
    # Strictly weights verified wheelchair (2x) higher than bicycle/shared-path supporting evidence (1x)
    s_verified_wc = _robust_min_max_scale(df["verified_wheelchair_km"], q_high=0.90)
    s_bike_support = _robust_min_max_scale(df["bicycle_shared_km"] + df["road_cycleway_segments"] * 0.2, q_high=0.90)
    df["subscore_wheeled_support"] = (0.60 * s_verified_wc + 0.40 * s_bike_support).round(2)

    # Composite Accessibility Score (0 - 100)
    df["accessibility_score"] = (
        0.30 * df["subscore_coverage"]
        + 0.25 * df["subscore_continuity"]
        + 0.20 * df["subscore_crossings"]
        + 0.15 * df["subscore_barrier_free"]
        + 0.10 * df["subscore_wheeled_support"]
    ).round(2)

    # Separate Data Completeness / Confidence Index (0 - 100)
    # Reflects known road sidewalk tags, width measurements, and mapped feature density
    known_road_sw_ratio = 1.0 - df["road_sidewalk_unknown_ratio"]
    s_mapped_volume = _robust_min_max_scale(np.log1p(df["footway_segments"] + df["crossing_count"]), q_high=0.90)
    df["data_confidence_score"] = (
        0.45 * (known_road_sw_ratio * 100.0)
        + 0.20 * (df["width_known_ratio"] * 100.0)
        + 0.35 * s_mapped_volume
    ).round(2)

    df["accessibility_grade"] = df["accessibility_score"].apply(assign_accessibility_grade)
    df["accessibility_rank"] = df["accessibility_score"].rank(ascending=False, method="min").astype(int)
    df = df.sort_values(["accessibility_rank", "district_name_en"]).reset_index(drop=True)

    return df
