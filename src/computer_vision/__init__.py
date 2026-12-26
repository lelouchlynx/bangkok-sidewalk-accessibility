"""
Computer Vision package for Bangkok Sidewalk Accessibility Intelligence.
"""

from src.computer_vision.detect import (
    ACCESSIBLE_FEATURE_CLASSES,
    OBSTACLE_CLASSES,
    filter_detections_by_confidence,
    summarize_corridor_detections,
)
from src.computer_vision.evaluate import (
    compute_mask_iou,
    compute_width_estimation_errors,
)
from src.computer_vision.fusion import (
    CV_DETECTIONS_CATALOG,
    GROUND_TRUTH_CORRIDORS,
    fuse_cv_and_ground_truth_with_layers,
    generate_cv_ground_truth_geodataframe,
)
from src.computer_vision.inference import (
    ML_ENRICHMENT_COLUMNS,
    SidewalkMultitaskInference,
    load_osm_tag_enrichment,
    load_real_cv_detections,
)
from src.computer_vision.preprocess import (
    extract_lower_roadway_roi,
    normalize_image_array,
    validate_imagery_metadata,
)
from src.computer_vision.segment import (
    MIN_REGULATORY_WIDTH_M,
    estimate_unobstructed_width_from_mask,
)

__all__ = [
    "ACCESSIBLE_FEATURE_CLASSES",
    "OBSTACLE_CLASSES",
    "filter_detections_by_confidence",
    "summarize_corridor_detections",
    "compute_mask_iou",
    "compute_width_estimation_errors",
    "fuse_cv_and_ground_truth_with_layers",
    "generate_cv_ground_truth_geodataframe",
    "GROUND_TRUTH_CORRIDORS",
    "CV_DETECTIONS_CATALOG",
    "ML_ENRICHMENT_COLUMNS",
    "SidewalkMultitaskInference",
    "load_osm_tag_enrichment",
    "load_real_cv_detections",
    "extract_lower_roadway_roi",
    "normalize_image_array",
    "validate_imagery_metadata",
    "MIN_REGULATORY_WIDTH_M",
    "estimate_unobstructed_width_from_mask",
]
