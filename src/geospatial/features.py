"""
Geospatial Feature Engineering Module.

Computes normalized metric densities, coverage ratios, barrier intensities,
and regulatory width compliance indicators across Bangkok's 50 districts and
corridor segments.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import geopandas as gpd

MIN_WIDTH_REGULATION_M = 1.50  # Ministerial Regulation B.E. 2548 & B.E. 2564


def compute_segment_geospatial_features(gdf_footways_utm: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Enrich footway/sidewalk GeoDataFrame (in EPSG:32647) with metric length,
    regulatory width compliance status, and evidence flags.
    """
    if gdf_footways_utm.empty:
        return gdf_footways_utm.copy()

    df = gdf_footways_utm.copy()
    df["length_m"] = df.geometry.length.round(2)

    width_num = pd.to_numeric(df.get("width_m"), errors="coerce")
    df["width_m_numeric"] = width_num

    # Regulatory compliance per Ministerial Regulation B.E. 2548/2564 (>= 1.50m)
    # Crucial rule: missing width remains 'unknown', never assumed compliant or non-compliant.
    compliance = np.where(
        width_num.isna(),
        "unknown",
        np.where(width_num >= MIN_WIDTH_REGULATION_M, "compliant", "substandard"),
    )
    df["width_compliance_status"] = compliance

    ev_col = df.get("accessibility_evidence_class", pd.Series("walkable_unverified", index=df.index))
    df["is_verified_wheelchair"] = ev_col == "verified_wheelchair"
    df["is_bicycle_shared_evidence"] = ev_col == "bicycle_shared_evidence"

    return df


def compute_district_geospatial_features(district_agg_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute normalized geospatial density and coverage features from raw district counts.
    """
    df = district_agg_df.copy()
    area = df["area_km2"].replace(0, np.nan)
    road_km = df["road_length_km"].replace(0, np.nan)
    fw_km = df["footway_length_km"].replace(0, np.nan)
    fw_count = df["footway_segments"].replace(0, np.nan)
    road_count = df["road_segments"].replace(0, np.nan)
    crossing_count = df["crossing_count"].replace(0, np.nan)

    df["footway_density_km_per_km2"] = (df["footway_length_km"] / area).fillna(0.0).round(3)
    df["footway_to_road_length_ratio"] = (df["footway_length_km"] / road_km).fillna(0.0).clip(0.0, 2.0).round(3)
    df["road_sidewalk_yes_ratio"] = (df["road_sidewalk_yes"] / road_count).fillna(0.0).round(3)
    df["road_sidewalk_unknown_ratio"] = (df["road_sidewalk_unknown"] / road_count).fillna(0.0).round(3)
    df["signalized_crossing_ratio"] = (df["signalized_crossings"] / crossing_count).fillna(0.0).round(3)
    df["marked_crossing_ratio"] = (df["marked_crossings"] / crossing_count).fillna(0.0).round(3)
    df["stairs_per_footway_km"] = (df["stair_segments"] / fw_km).fillna(0.0).round(3)
    df["verified_wheelchair_ratio"] = (df["verified_wheelchair_segments"] / fw_count).fillna(0.0).round(3)
    df["bicycle_shared_evidence_ratio"] = (df["bicycle_shared_segments"] / fw_count).fillna(0.0).round(3)
    df["width_known_ratio"] = (df["width_measured_segments"] / fw_count).fillna(0.0).round(3)

    return df
