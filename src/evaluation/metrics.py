"""
System-Wide Evaluation Metrics Module.

Computes quantitative performance, coverage lift, evidence separation,
network continuity, and spatial inequality metrics across all 50 Bangkok
districts and the Lumphini pilot area.
"""

from __future__ import annotations

from typing import Any, Dict

import geopandas as gpd
import numpy as np
import pandas as pd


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
    (dedicated parallel footway evidence) over raw OSM road centerline tags.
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
            "remaining_unknown_pct": 0.0,
        }

    ev = gdf_roads.get("sidewalk_evidence", pd.Series("insufficient_evidence", index=gdf_roads.index))
    status = gdf_roads.get("sidewalk_exists", pd.Series("unknown", index=gdf_roads.index))

    explicit_yes = int((ev == "osm_tag_explicit").sum())
    total_yes = int((status == "yes").sum())
    inferred_yes = max(total_yes - explicit_yes, 0)
    unknown_cnt = int((status == "unknown").sum())

    lift = total_yes / max(explicit_yes, 1)
    return {
        "total_road_segments": total,
        "explicit_osm_yes": explicit_yes,
        "spatially_inferred_yes": inferred_yes,
        "total_confirmed_yes": total_yes,
        "explicit_yes_pct": round(explicit_yes / total * 100.0, 2),
        "total_yes_pct": round(total_yes / total * 100.0, 2),
        "coverage_lift_multiplier": round(float(lift), 2),
        "remaining_unknown_pct": round(unknown_cnt / total * 100.0, 2),
    }


def compute_citywide_evaluation_summary(
    gdf_scored_districts: gpd.GeoDataFrame,
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    network_stats: Dict[str, Any],
) -> Dict[str, Any]:
    """Compile comprehensive Bangkok-wide evaluation metrics across all 50 districts."""
    fw = bangkok_layers.get("footways", gpd.GeoDataFrame())
    cr = bangkok_layers.get("crossings", gpd.GeoDataFrame())
    st = bangkok_layers.get("stairs", gpd.GeoDataFrame())
    br = bangkok_layers.get("barriers", gpd.GeoDataFrame())
    rd = bangkok_layers.get("roads", gpd.GeoDataFrame())

    lift_stats = compute_spatial_inference_lift(rd)

    scores = gdf_scored_districts["accessibility_score"]
    conf = gdf_scored_districts["data_confidence_score"]
    fw_km = gdf_scored_districts["footway_length_km"]

    top_5 = gdf_scored_districts.nsmallest(5, "accessibility_rank")[
        ["district_name_en", "accessibility_score", "accessibility_grade"]
    ].to_dict(orient="records")
    bottom_5 = gdf_scored_districts.nlargest(5, "accessibility_rank")[
        ["district_name_en", "accessibility_score", "accessibility_grade"]
    ].to_dict(orient="records")

    return {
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
        "bicycle_shared_evidence_km": round(float(gdf_scored_districts["bicycle_shared_km"].sum()), 2),
        "mean_accessibility_score": round(float(scores.mean()), 2),
        "median_accessibility_score": round(float(scores.median()), 2),
        "std_accessibility_score": round(float(scores.std()), 2),
        "mean_data_confidence_score": round(float(conf.mean()), 2),
        "footway_distribution_gini": round(compute_gini_coefficient(fw_km), 4),
        "accessibility_score_gini": round(compute_gini_coefficient(scores), 4),
        "spatial_inference_lift": lift_stats,
        "network_continuity": network_stats,
        "top_5_districts": top_5,
        "bottom_5_districts": bottom_5,
    }
