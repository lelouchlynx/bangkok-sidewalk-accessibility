"""
Accessibility Rules & Regulatory Evaluation Module.

Single source of truth applying Thailand's Ministerial Regulation B.E. 2548 (2005)
& B.E. 2564 (2021) accessibility standards and project methodological guardrails:
  1. Missing OSM tags remain 'unknown' (no false certainty).
  2. Bicycle lanes and shared paths ('bicycle_or_shared_support' /
     'bicycle_shared_evidence') are strictly separated from verified
     wheelchair-accessible infrastructure ('verified_accessible' / 'verified_wheelchair').
  3. Un-ramped stairs and sub-1.50m widths are classified as barriers
     ('confirmed_barrier' -> 'barrier_stairs' / 'inaccessible').
  4. Node-to-edge curb propagation requires genuine lowered/flush/ramped evidence
     (never bare zebra/signal crossings) and spatial locality on unsplit ways.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

import geopandas as gpd
import numpy as np
import pandas as pd

MIN_UNOBSTRUCTED_WIDTH_M = 1.50
PREFERRED_WIDTH_M = 2.00
SMOOTH_SURFACES = frozenset({"asphalt", "concrete", "paving_stones", "paved"})
MAX_UNSPLIT_CURB_PROPAGATION_M = 300.0
RAMP_DENSITY_STEP_M = 250.0

TIER_TO_EVIDENCE_CLASS = {
    "verified_accessible": "verified_wheelchair",
    "bicycle_or_shared_support": "bicycle_shared_evidence",
    "walkable_unverified_osm": "walkable_unverified",
}


def tier_to_evidence_class(tier: str, target_type: str = "footway") -> str:
    """Map canonical rule tier to geospatial layer evidence class."""
    if tier == "confirmed_barrier":
        return "barrier_stairs" if target_type == "stairs" else "inaccessible"
    return TIER_TO_EVIDENCE_CLASS.get(tier, "walkable_unverified")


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


def _to_bool_flag(val: Any) -> bool:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return False
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes")
    try:
        if pd.isna(val):
            return False
    except (ValueError, TypeError):
        pass
    return bool(val)


def evaluate_segment_accessibility_rule(row: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Classify a single pedestrian or stair feature into the unified 4-tier
    accessibility taxonomy while preserving explicit unknowns, enforcing the
    1.50 m regulatory minimum width, and isolating bicycle evidence.
    """
    target_type = str(row.get("target_type", row.get("network_type", "footway"))).lower()
    wheelchair = str(row.get("wheelchair", "unknown")).lower()
    bicycle = str(row.get("bicycle", "unknown")).lower()
    cycleway = str(row.get("cycleway", "unknown")).lower()
    ramp = str(row.get("ramp", "unknown")).lower()
    ramp_wc = str(row.get("ramp_wheelchair", "unknown")).lower()
    ramp_bike = str(row.get("ramp_bicycle", "unknown")).lower()
    surface = str(row.get("surface", "unknown")).lower()
    kerb = str(row.get("kerb", "unknown")).lower()

    width_status_reg = evaluate_width_regulation(row.get("width_m"))

    def _result(tier: str, reason: str) -> Dict[str, Any]:
        return {
            "accessibility_tier": tier,
            "evidence_class": tier_to_evidence_class(tier, target_type=target_type),
            "tier_reason": reason,
            "regulatory_width_class": width_status_reg,
        }

    # Case 1: Stairs
    if target_type == "stairs":
        if wheelchair in ("yes", "designated") or ramp_wc == "yes":
            return _result("verified_accessible", "stairs_with_wheelchair_ramp")
        if ramp_bike == "yes":
            return _result("bicycle_or_shared_support", "stairs_with_bicycle_ramp_only")
        if ramp == "yes" and wheelchair != "no":
            return _result("verified_accessible", "stairs_with_wheelchair_ramp")
        return _result("confirmed_barrier", "unramped_stairs_barrier")

    # Case 2: Non-stair segment with explicit barrier (wheelchair=no or width < 1.50 m)
    if wheelchair == "no":
        return _result("confirmed_barrier", "explicit_wheelchair_no")
    if width_status_reg == "non_compliant_narrow":
        return _result("confirmed_barrier", "width_below_1_50m_regulation")

    # Case 3: Explicit verified wheelchair tag
    if wheelchair in ("yes", "designated"):
        return _result("verified_accessible", "explicit_wheelchair_tag")

    # Case 4: Bicycle lane or shared pedestrian-cycle evidence (strictly isolated)
    if target_type == "cycleway" or bicycle in ("yes", "designated") or cycleway not in ("unknown", "no", "none", "nan", ""):
        return _result("bicycle_or_shared_support", "shared_bicycle_or_cycleway_corridor")

    # Active obstacle signals used to gate CV-only positive promotions (never downgrading OSM/GT)
    traffy_open_raw = row.get("traffy_open_count", 0)
    try:
        traffy_open_cnt = int(float(traffy_open_raw)) if traffy_open_raw is not None and not pd.isna(traffy_open_raw) else 0
    except (ValueError, TypeError):
        traffy_open_cnt = 0
    cv_obs_blocked = _to_bool_flag(row.get("cv_obstacle_blocked", False))
    active_obstacle_blocks_cv = (traffy_open_cnt > 0) or cv_obs_blocked
    width_source = str(row.get("width_status", "unknown")).strip().lower()
    evidence_source = str(row.get("wheelchair_evidence_source", "")).strip().lower()
    is_gt_audit = evidence_source == "ground_truth_audit"
    is_cv_only_width = (width_source == "cv_measured") or (evidence_source == "cv_detection")

    # Case 5: Measured compliant width (>= 1.50 m) and smooth surface (unless raised kerb)
    smooth_surface = surface in SMOOTH_SURFACES
    if width_status_reg in ("compliant_preferred", "compliant_minimum") and smooth_surface and kerb != "raised":
        if is_cv_only_width and not is_gt_audit and active_obstacle_blocks_cv:
            return _result("walkable_unverified_osm", "cv_blocked_by_active_obstacle")
        return _result("verified_accessible", "measured_compliant_width_and_smooth_surface")

    # Case 6: Inferred Wheelchair Accessible Tier (requires genuine curb/flush/ramp evidence,
    # never bare crossing markings, plus locality check for point-snapped unsplit polylines)
    has_explicit_flush_or_ramp = (
        kerb in ("flush", "lowered", "no")
        or ramp in ("yes", "lowered")
        or ramp_wc == "yes"
        or target_type in ("pedestrian_mall", "living_street")
    )
    has_osm_propagated_curb = _to_bool_flag(row.get("has_curb_ramp", False))
    has_cv_curb_ramp = _to_bool_flag(row.get("cv_curb_ramp", False))
    has_propagated_curb = has_osm_propagated_curb or has_cv_curb_ramp

    length_m_raw = row.get("length_m")
    try:
        length_m = float(length_m_raw) if length_m_raw is not None and not pd.isna(length_m_raw) else None
    except (ValueError, TypeError):
        length_m = None

    ramp_node_count_raw = row.get("curb_ramp_node_count")
    try:
        ramp_node_count = int(ramp_node_count_raw) if ramp_node_count_raw is not None and not pd.isna(ramp_node_count_raw) else 1
    except (ValueError, TypeError):
        ramp_node_count = 1

    propagated_is_local = True
    if has_propagated_curb and not has_explicit_flush_or_ramp and length_m is not None:
        required_nodes = max(2, int(length_m // RAMP_DENSITY_STEP_M))
        propagated_is_local = (length_m <= MAX_UNSPLIT_CURB_PROPAGATION_M) or (ramp_node_count >= required_nodes)

    if smooth_surface and (has_explicit_flush_or_ramp or (has_propagated_curb and propagated_is_local)):
        is_cv_only_inferred = (
            (not has_explicit_flush_or_ramp)
            and (not has_osm_propagated_curb)
            and (has_cv_curb_ramp or evidence_source == "cv_detection")
        )
        if is_cv_only_inferred and not is_gt_audit and active_obstacle_blocks_cv:
            return _result("walkable_unverified_osm", "cv_blocked_by_active_obstacle")
        return _result("verified_accessible", "inferred_paved_flush_or_ramped_corridor")

    if smooth_surface and has_propagated_curb and not propagated_is_local:
        return _result("walkable_unverified_osm", "local_curb_ramp_on_long_unsplit_way")

    # Case 7: Walkable OSM path with unverified wheelchair/width attributes
    return _result("walkable_unverified_osm", "unverified_osm_attributes")


def apply_rules_to_footways(gdf_footways: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Apply regulatory width and unified 4-tier accessibility classification to a footways GeoDataFrame."""
    if gdf_footways.empty:
        return gdf_footways.copy()

    out = gdf_footways.copy()
    if "geometry" in out.columns and out.crs is not None:
        try:
            out["length_m"] = out.to_crs("EPSG:32647").geometry.length.round(2)
        except Exception:
            pass

    evals = [evaluate_segment_accessibility_rule(row) for _, row in out.iterrows()]
    eval_df = pd.DataFrame(evals, index=out.index)
    for col in ("accessibility_tier", "tier_reason", "regulatory_width_class"):
        out[col] = eval_df[col]
    out["accessibility_evidence_class"] = eval_df["evidence_class"]

    # Keep wheelchair_evidence_source accurate when rules upgrade/downgrade a segment
    if "wheelchair_evidence_source" not in out.columns:
        out["wheelchair_evidence_source"] = "osm_explicit"

    reason_to_source = {
        "measured_compliant_width_and_smooth_surface": "regulatory_width_and_surface",
        "inferred_paved_flush_or_ramped_corridor": "node_curb_propagation",
        "explicit_wheelchair_tag": "osm_explicit",
        "stairs_with_wheelchair_ramp": "osm_explicit",
    }
    for idx in out.index:
        existing_src = str(out.at[idx, "wheelchair_evidence_source"])
        tier = str(out.at[idx, "accessibility_tier"])
        reason = str(out.at[idx, "tier_reason"])
        if tier == "verified_accessible" and existing_src in ("ground_truth_audit", "cv_detection", "node_curb_propagation"):
            continue
        if reason in ("width_below_1_50m_regulation", "cv_blocked_by_active_obstacle"):
            if (
                existing_src == "cv_detection"
                or ("width_status" in out.columns and str(out.at[idx, "width_status"]) == "cv_measured")
                or ("cv_curb_ramp" in out.columns and _to_bool_flag(out.at[idx, "cv_curb_ramp"]))
            ):
                out.at[idx, "wheelchair_evidence_source"] = "cv_detection"
                continue
        if reason == "inferred_paved_flush_or_ramped_corridor":
            has_prop = _to_bool_flag(out.at[idx, "has_curb_ramp"]) if "has_curb_ramp" in out.columns else False
            has_cv_prop = _to_bool_flag(out.at[idx, "cv_curb_ramp"]) if "cv_curb_ramp" in out.columns else False
            if has_prop:
                out.at[idx, "wheelchair_evidence_source"] = "node_curb_propagation"
            elif has_cv_prop:
                out.at[idx, "wheelchair_evidence_source"] = "cv_detection"
            else:
                out.at[idx, "wheelchair_evidence_source"] = "osm_inferred_pedestrian_street"
        elif reason in reason_to_source:
            out.at[idx, "wheelchair_evidence_source"] = reason_to_source[reason]
        else:
            out.at[idx, "wheelchair_evidence_source"] = "osm_explicit"

    return out


def sync_combined_network_with_footways(
    gdf_combined: gpd.GeoDataFrame,
    gdf_footways: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Propagate updated footway classification, width, and curb status onto combined_network."""
    if gdf_combined.empty or gdf_footways.empty or "feature_id" not in gdf_footways.columns:
        return gdf_combined

    out = gdf_combined.copy()
    fw_indexed = gdf_footways.drop_duplicates(subset=["feature_id"]).set_index("feature_id")
    fw_ev = fw_indexed["accessibility_evidence_class"].to_dict() if "accessibility_evidence_class" in fw_indexed.columns else {}
    fw_width = fw_indexed["width_m"].to_dict() if "width_m" in fw_indexed.columns else {}
    fw_ramp = fw_indexed["has_curb_ramp"].to_dict() if "has_curb_ramp" in fw_indexed.columns else {}

    for idx in out.index:
        fid = str(out.at[idx, "feature_id"]) if "feature_id" in out.columns else ""
        if fid in fw_ev:
            ev_val = fw_ev[fid]
            out.at[idx, "accessibility_evidence_class"] = ev_val
            if "accessible_status" in out.columns and str(out.at[idx, "network_type"]) != "stairs":
                out.at[idx, "accessible_status"] = "barrier_narrow" if ev_val == "inaccessible" else "walkable"
        if fid in fw_width and fw_width[fid] is not None and not pd.isna(fw_width[fid]):
            out.at[idx, "width_m"] = fw_width[fid]
        if fid in fw_ramp and "has_curb_ramp" in out.columns:
            out.at[idx, "has_curb_ramp"] = bool(fw_ramp[fid])

    return out
