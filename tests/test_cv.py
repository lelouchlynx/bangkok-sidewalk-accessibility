"""
Unit tests for computer vision preprocessing, obstacle detection, segmentation
width estimation, and CV evaluation metrics.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.computer_vision.detect import (
    filter_detections_by_confidence,
    summarize_corridor_detections,
)
from src.computer_vision.evaluate import (
    compute_mask_iou,
    compute_width_estimation_errors,
)
from src.computer_vision.preprocess import (
    extract_lower_roadway_roi,
    normalize_image_array,
    validate_imagery_metadata,
)
from src.computer_vision.segment import estimate_unobstructed_width_from_mask


class TestComputerVisionPipeline:
    """Verify preprocessing, obstacle detection, width segmentation, and evaluation metrics."""

    def test_preprocess_and_roi_crop(self) -> None:
        raw_img = np.full((100, 200, 3), 255, dtype=np.uint8)
        norm = normalize_image_array(raw_img)
        assert norm.dtype == np.float32
        assert np.allclose(norm, 1.0)

        roi = extract_lower_roadway_roi(norm, (0.4, 1.0))
        assert roi.shape == (60, 200, 3)

    def test_validate_imagery_metadata(self) -> None:
        valid_meta = validate_imagery_metadata({"image_id": "mly_1", "lat": 13.731, "lon": 100.541})
        assert valid_meta["valid"] is True

        with pytest.raises(ValueError):
            validate_imagery_metadata({"image_id": "bad", "lat": 0.0, "lon": 0.0})

    def test_corridor_obstacle_detection(self) -> None:
        detections = [
            {"class_name": "vendor_stall", "confidence": 0.88, "width_obstruction_ratio": 0.45},
            {"class_name": "curb_ramp", "confidence": 0.91},
            {"class_name": "utility_pole", "confidence": 0.25, "width_obstruction_ratio": 0.80},
        ]
        summary = summarize_corridor_detections(detections, min_confidence=0.50)
        assert summary["total_valid_detections"] == 2
        assert summary["obstacle_count"] == 1
        assert summary["has_curb_ramp"] is True
        assert summary["blocked_walkway"] is True

    def test_width_estimation_from_segmentation_mask(self) -> None:
        mask = np.zeros((100, 300), dtype=np.uint8)
        # 160 clear pixels * 0.012 m/px = 1.92 m (>= 1.50 m compliant)
        mask[50:90, 50:210] = 1
        res = estimate_unobstructed_width_from_mask(mask, meters_per_pixel_at_horizon_band=0.012)
        assert res["sidewalk_detected"] is True
        assert res["estimated_width_m"] == pytest.approx(1.92, abs=0.02)
        assert res["regulatory_compliant"] == "yes"

        # Add obstacle blocking 80 pixels -> 80 clear pixels * 0.012 = 0.96 m (< 1.50 m non-compliant)
        obs = np.zeros((100, 300), dtype=np.uint8)
        obs[50:90, 50:130] = 1
        res_blocked = estimate_unobstructed_width_from_mask(mask, obs, meters_per_pixel_at_horizon_band=0.012)
        assert res_blocked["estimated_width_m"] == pytest.approx(0.96, abs=0.02)
        assert res_blocked["regulatory_compliant"] == "no"

    def test_cv_evaluation_metrics(self) -> None:
        m1 = np.array([[1, 1], [0, 0]])
        m2 = np.array([[1, 0], [1, 0]])
        assert compute_mask_iou(m1, m2) == pytest.approx(1 / 3, abs=1e-3)

        errs = compute_width_estimation_errors([1.6, 1.4, 2.0], [1.5, 1.3, 2.2])
        assert errs["mae_m"] == pytest.approx(0.1333, abs=1e-3)
        assert errs["regulatory_threshold_accuracy"] == pytest.approx(1.0)
