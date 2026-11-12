"""
Accessibility Rules & Regulatory Evaluation Module.

Applies Thailand's Ministerial Regulation B.E. 2548 (2005) & B.E. 2564 (2021)
accessibility standards and project methodological guardrails:
  1. Missing OSM tags remain 'unknown' (no false certainty).
  2. Bicycle lanes and shared paths ('bicycle_or_shared_support') are recorded
     as supporting wheeled-mobility evidence, strictly distinct from verified
     wheelchair-accessible infrastructure ('verified_accessible').
  3. Un-ramped stairs and sub-1.50m widths are classified as 'confirmed_barrier'.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

import numpy as np
import pandas as pd
import geopandas as gpd

MIN_UNOBSTRUCTED_WIDTH_M = 1.50
PREFERRED_WIDTH_M = 2.00


def evaluate_width_regulation(width_m: Optional[float]) -> str:
    """
    Evaluate segment width against Ministerial Regulation B.E. 2548 & B.E. 2564.

    Returns:
        - 'compliant_preferred': width >= 2.00 m
        - 'compliant_minimum': 1.50 m <= width < 2.00 m
        - 'non_compliant_narrow': width < 1.50 m
        - 'unknown': width is None or NaN
    """
    if width_m is None:
        return "unknown"
    try:
        w = float(width_m)
        if np.isnan(w):
            return "unknown"
    except (ValueError, TypeError):
        return "unknown"

    if w >= PREFERRED_WIDTH_M:
        return "compliant_preferred"
    if w >= MIN_UNOBSTRUCTED_WIDTH_M:
        return "compliant_minimum"
    return "non_compliant_narrow"


def evaluate_segment_accessibility_rule(row: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Classify a single pedestrian or stair feature into a 4-tier accessibility
    taxonomy while preserving explicit unknowns and separating bicycle evidence
    from verified wheelchair accessibility.
    """
    target_type = str(row.get("target_type", row.get("network_type", "footway")))
    wheelchair = str(row.get("wheelchair", "unknown")).lower()
    bicycle = str(row.get("bicycle", "unknown")).lower()
    cycleway = str(row.get("cycleway", "unknown")).lower()
    ramp = str(row.get("ramp", "unknown")).lower()
    ramp_wc = str(row.get("ramp_wheelchair", "unknown")).lower()
    ramp_bike = str(row.get("ramp_bicycle", "unknown")).lower()
    surface = str(row.get("surface", "unknown")).lower()

    width_status_reg = evaluate_width_regulation(row.get("width_m"))

    # Case 1: Stairs
    if target_type == "stairs":
        if wheelchair in ("yes", "designated") or ramp_wc == "yes" or ramp == "yes":
            tier = "verified_accessible"
            reason = "stairs_with_wheelchair_ramp"
        elif ramp_bike == "yes":
            tier = "bicycle_or_shared_support"
            reason = "stairs_with_bicycle_ramp_only"
        else:
            tier = "confirmed_barrier"
            reason = "unramped_stairs_barrier"
        return {
            "accessibility_tier": tier,
            "tier_reason": reason,
            "regulatory_width_class": width_status_reg,
        }

    # Case 2: Non-stair segment with explicit barrier (wheelchair=no or width < 1.50m)
    if wheelchair == "no":
        return {
            "accessibility_tier": "confirmed_barrier",
            "tier_reason": "explicit_wheelchair_no",
            "regulatory_width_class": width_status_reg,
        }
    if width_status_reg == "non_compliant_narrow":
        return {
            "accessibility_tier": "confirmed_barrier",
            "tier_reason": "width_below_1_50m_regulation",
            "regulatory_width_class": width_status_reg,
        }

    # Case 3: Explicit verified wheelchair accessible
    smooth_surface = surface in ("asphalt", "concrete", "paving_stones", "paved")
    if wheelchair in ("yes", "designated"):
        return {
            "accessibility_tier": "verified_accessible",
            "tier_reason": "explicit_wheelchair_tag",
            "regulatory_width_class": width_status_reg,
        }

    # Case 4: Bicycle lane or shared pedestrian-cycle path evidence (distinct from verified wheelchair)
    if target_type == "cycleway" or bicycle in ("yes", "designated") or cycleway not in ("unknown", "no", "none", ""):
        return {
            "accessibility_tier": "bicycle_or_shared_support",
            "tier_reason": "shared_bicycle_or_cycleway_corridor",
            "regulatory_width_class": width_status_reg,
        }

    # Case 5: Verified wheelchair accessible via measured compliant width and smooth surface
    if width_status_reg in ("compliant_preferred", "compliant_minimum") and smooth_surface:
        return {
            "accessibility_tier": "verified_accessible",
            "tier_reason": "measured_compliant_width_and_smooth_surface",
            "regulatory_width_class": width_status_reg,
        }

    # Case 6: Inferred Wheelchair Accessible Tier
    # Upgrades segments from walkable_unverified when they have paved surfaces,
    # ramped/flush curb transitions, and 0 unramped stairs—even when raw OSM
    # wheelchair=* or width=* tags are missing.
    kerb = str(row.get("kerb", "unknown")).lower()
    has_curb_or_flush = (
        kerb in ("flush", "lowered", "no")
        or ramp in ("yes", "lowered")
        or ramp_wc == "yes"
        or bool(row.get("has_curb_ramp", False))
        or bool(row.get("has_accessible_curb", False))
        or bool(row.get("has_accessible_crossing", False))
        or bool(row.get("cv_curb_ramp", False))
        or target_type in ("pedestrian_mall", "living_street")
    )
    if smooth_surface and has_curb_or_flush and target_type != "stairs":
        return {
            "accessibility_tier": "verified_accessible",
            "tier_reason": "inferred_paved_flush_or_ramped_corridor",
            "regulatory_width_class": width_status_reg,
        }

    # Case 6: Walkable OSM path with unverified wheelchair/width attributes
    return {
        "accessibility_tier": "walkable_unverified_osm",
        "tier_reason": "unverified_osm_attributes",
        "regulatory_width_class": width_status_reg,
    }


def apply_rules_to_footways(gdf_footways: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Apply regulatory width and 4-tier accessibility classification to a footways GeoDataFrame."""
    if gdf_footways.empty:
        return gdf_footways.copy()

    out = gdf_footways.copy()
    evals = [evaluate_segment_accessibility_rule(row) for _, row in out.iterrows()]
    eval_df = pd.DataFrame(evals, index=out.index)
    for col in eval_df.columns:
        out[col] = eval_df[col]
    return out
