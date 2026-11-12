"""
Sidewalk Obstacle & Curb Ramp Detection Module (Computer Vision Pipeline).

Evaluates street-level object detections (vendor stalls, utility poles, parked
motorcycles, bollards, stairs, curb ramps, zebra crossings) and determines
whether a sidewalk segment has a blocked walkway or accessible curb transition.
"""

from __future__ import annotations

from typing import Any, Dict, List

OBSTACLE_CLASSES = {
    "utility_pole",
    "vendor_stall",
    "parked_motorcycle",
    "bollard",
    "construction_barrier",
    "broken_pavement",
}

ACCESSIBLE_FEATURE_CLASSES = {
    "curb_ramp",
    "tactile_paving",
    "zebra_crossing",
    "pedestrian_signal",
}


def filter_detections_by_confidence(
    detections: List[Dict[str, Any]],
    min_confidence: float = 0.50,
) -> List[Dict[str, Any]]:
    """Filter raw bounding-box detections by confidence threshold."""
    return [
        d for d in detections
        if float(d.get("confidence", 0.0)) >= min_confidence
    ]


def summarize_corridor_detections(
    detections: List[Dict[str, Any]],
    min_confidence: float = 0.50,
) -> Dict[str, Any]:
    """
    Summarize filtered street-level detections into obstacle counts, curb-ramp
    presence, and blocked-walkway status.
    """
    valid = filter_detections_by_confidence(detections, min_confidence=min_confidence)
    obstacles = [d for d in valid if d.get("class_name") in OBSTACLE_CLASSES]
    features = [d for d in valid if d.get("class_name") in ACCESSIBLE_FEATURE_CLASSES]

    max_obstruction_ratio = max(
        (float(d.get("width_obstruction_ratio", 0.0)) for d in obstacles),
        default=0.0,
    )
    has_curb_ramp = any(d.get("class_name") == "curb_ramp" for d in features)
    blocked_walkway = len(obstacles) > 0 and max_obstruction_ratio >= 0.35

    return {
        "total_valid_detections": len(valid),
        "obstacle_count": len(obstacles),
        "accessible_feature_count": len(features),
        "max_obstruction_ratio": round(max_obstruction_ratio, 3),
        "has_curb_ramp": has_curb_ramp,
        "blocked_walkway": blocked_walkway,
    }
