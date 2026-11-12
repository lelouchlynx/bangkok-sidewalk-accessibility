"""
Spatial Join Module for Bangkok Sidewalk Accessibility Intelligence.

Assigns infrastructure features (footways, crossings, stairs, barriers, roads)
to Bangkok's 50 administrative districts (Khet) using vectorized spatial joins
and nearest-district fallback for boundary-straddling segments.
"""

from __future__ import annotations

import logging
from typing import Dict

import geopandas as gpd
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BANGKOK_UTM_CRS = "EPSG:32647"


def assign_districts_to_features(
    gdf_features: gpd.GeoDataFrame,
    gdf_districts: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """
    Spatially join a feature GeoDataFrame (points or lines) to the 50 Bangkok
    districts using representative points in UTM Zone 47N (EPSG:32647).

    Adds columns:
        - 'district_osm_id'
        - 'district_name_th'
        - 'district_name_en'
    """
    if gdf_features.empty or gdf_districts.empty:
        out = gdf_features.copy()
        out["district_osm_id"] = "unknown"
        out["district_name_th"] = "unknown"
        out["district_name_en"] = "unknown"
        return out

    target_crs = gdf_features.crs or "EPSG:4326"
    feat_utm = gdf_features.to_crs(BANGKOK_UTM_CRS).copy()
    dist_utm = gdf_districts.to_crs(BANGKOK_UTM_CRS)[
        ["osm_id", "name", "district_name_en", "geometry"]
    ].rename(
        columns={
            "osm_id": "district_osm_id",
            "name": "district_name_th",
        }
    )

    # Use representative_point() so lines/polygons are guaranteed a point on the geometry
    rep_pts = gpd.GeoDataFrame(
        geometry=feat_utm.geometry.representative_point(),
        index=feat_utm.index,
        crs=BANGKOK_UTM_CRS,
    )

    joined = gpd.sjoin(rep_pts, dist_utm, how="left", predicate="within")
    joined = joined[~joined.index.duplicated(keep="first")]

    # Fallback to sjoin_nearest for boundary-edge features within 500m of Bangkok boundary
    unmatched_mask = joined["district_name_en"].isna()
    if unmatched_mask.any():
        unmatched_pts = rep_pts.loc[unmatched_mask]
        nearest = gpd.sjoin_nearest(
            unmatched_pts,
            dist_utm,
            how="left",
            max_distance=500.0,
        )
        nearest = nearest[~nearest.index.duplicated(keep="first")]
        for col in ("district_osm_id", "district_name_th", "district_name_en"):
            joined.loc[nearest.index, col] = nearest[col]

    result = gdf_features.copy()
    result["district_osm_id"] = joined["district_osm_id"].fillna("unknown").astype(str).values
    result["district_name_th"] = joined["district_name_th"].fillna("unknown").astype(str).values
    result["district_name_en"] = joined["district_name_en"].fillna("unknown").astype(str).values

    return result.to_crs(target_crs)
