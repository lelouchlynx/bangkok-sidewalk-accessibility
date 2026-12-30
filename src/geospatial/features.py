"""
Geospatial Feature Engineering Module.

Computes normalized metric densities, coverage ratios, barrier intensities,
and regulatory width compliance indicators across Bangkok's 50 districts and
corridor segments.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_district_geospatial_features(district_agg_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute normalized geospatial density and coverage features from raw district counts.
    """
    df = district_agg_df.copy()
    area = df["area_km2"].replace(0, np.nan)
    road_km = df["road_length_km"].replace(0, np.nan)
    cycle_km = df["cycleway_length_km"] if "cycleway_length_km" in df.columns else pd.Series(0.0, index=df.index)
    ped_fw_km = (df["footway_length_km"] - cycle_km).clip(lower=0.0)
    ped_fw_km_denom = ped_fw_km.replace(0, np.nan)
    fw_count = df["footway_segments"].replace(0, np.nan)
    road_count = df["road_segments"].replace(0, np.nan)
    crossing_count = df["crossing_count"].replace(0, np.nan)
    stair_count = df["stair_segments"].replace(0, np.nan) if "stair_segments" in df.columns else pd.Series(np.nan, index=df.index)
    width_measured_cnt = df["width_measured_segments"].replace(0, np.nan) if "width_measured_segments" in df.columns else pd.Series(np.nan, index=df.index)

    art_count = df["arterial_road_segments"].replace(0, np.nan) if "arterial_road_segments" in df.columns else road_count
    art_yes = df["arterial_sidewalk_yes"] if "arterial_sidewalk_yes" in df.columns else df["road_sidewalk_yes"]
    art_unk = df["arterial_sidewalk_unknown"] if "arterial_sidewalk_unknown" in df.columns else df["road_sidewalk_unknown"]

    df["pedestrian_footway_length_km"] = ped_fw_km.round(3)
    df["footway_density_km_per_km2"] = (df["footway_length_km"] / area).fillna(0.0).round(3)
    df["footway_to_road_length_ratio"] = (ped_fw_km / road_km).fillna(0.0).clip(0.0, 2.0).round(3)
    df["road_sidewalk_yes_ratio"] = (df["road_sidewalk_yes"] / road_count).fillna(0.0).round(3)
    df["road_sidewalk_unknown_ratio"] = (df["road_sidewalk_unknown"] / road_count).fillna(0.0).round(3)
    df["arterial_sidewalk_yes_ratio"] = (art_yes / art_count).fillna(0.0).clip(0.0, 1.0).round(3)
    df["arterial_sidewalk_unknown_ratio"] = (art_unk / art_count).fillna(0.0).clip(0.0, 1.0).round(3)
    df["signalized_crossing_ratio"] = (df["signalized_crossings"] / crossing_count).fillna(0.0).round(3)
    df["marked_crossing_ratio"] = (df["marked_crossings"] / crossing_count).fillna(0.0).round(3)
    df["curb_lowered_crossing_ratio"] = (df["curb_lowered_crossings"] / crossing_count).fillna(0.0).clip(0.0, 1.0).round(3)
    tact_cr = df["tactile_crossings"] if "tactile_crossings" in df.columns else pd.Series(0.0, index=df.index)
    df["tactile_crossing_ratio"] = (tact_cr / crossing_count).fillna(0.0).clip(0.0, 1.0).round(3)
    df["stairs_per_footway_km"] = (df["stair_segments"] / ped_fw_km_denom).fillna(0.0).round(3)
    ramped_st = df["ramped_stairs"] if "ramped_stairs" in df.columns else pd.Series(0.0, index=df.index)
    df["ramped_stair_ratio"] = (ramped_st / stair_count).fillna(0.0).clip(0.0, 1.0).round(3)
    df["verified_wheelchair_ratio"] = (df["verified_wheelchair_segments"] / fw_count).fillna(0.0).round(3)
    df["verified_wheelchair_length_ratio"] = (df["verified_wheelchair_km"] / ped_fw_km_denom).fillna(0.0).clip(0.0, 1.0).round(3)
    df["width_known_ratio"] = (df["width_measured_segments"] / fw_count).fillna(0.0).round(3)
    if "post_cv_width_observed_segments" in df.columns:
        df["post_cv_width_known_ratio"] = (df["post_cv_width_observed_segments"] / fw_count).fillna(0.0).round(3)
    w_comp = df["width_compliant_segments"] if "width_compliant_segments" in df.columns else pd.Series(0.0, index=df.index)
    df["width_compliant_among_measured_ratio"] = (w_comp / width_measured_cnt).clip(0.0, 1.0).round(3)

    # Separated bicycle mobility indicators (strictly excluded from wheelchair scoring)
    df["bicycle_shared_evidence_ratio"] = (df["bicycle_shared_segments"] / fw_count).fillna(0.0).round(3)
    df["bicycle_infrastructure_km"] = np.maximum(df["bicycle_shared_km"], cycle_km).round(3)
    df["bicycle_to_road_length_ratio"] = (df["bicycle_infrastructure_km"] / road_km).fillna(0.0).clip(0.0, 1.0).round(3)
    df["road_cycleway_ratio"] = (df["road_cycleway_segments"] / road_count).fillna(0.0).clip(0.0, 1.0).round(3)

    return df
