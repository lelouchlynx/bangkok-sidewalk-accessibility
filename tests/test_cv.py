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


class TestRealCVInferenceAndFusionGuardrails:
    """Verify missing-model safety, CV <1.50m barrier guardrail, ML non-contamination, and Traffy fusion."""

    def test_inference_wrapper_unavailable_when_missing_model(self, tmp_path) -> None:
        from src.computer_vision.inference import SidewalkMultitaskInference

        inf = SidewalkMultitaskInference(
            onnx_model_path=tmp_path / "missing.onnx",
            torch_model_path=tmp_path / "missing.pt",
        )
        assert inf.available is False
        desc = inf.describe()
        assert desc["available"] is False
        assert "No trained model artifact found" in str(desc["load_error"])
        with pytest.raises(RuntimeError):
            inf.predict_image(np.zeros((3, 64, 64), dtype=np.float32))

    def test_real_cv_fusion_enforces_narrow_barrier_and_cv_measured_status(self, tmp_path) -> None:
        import gzip
        import json
        import geopandas as gpd
        from shapely.geometry import LineString, Point

        from src.computer_vision.fusion import fuse_cv_and_ground_truth_with_layers
        from src.computer_vision.inference import load_real_cv_detections

        det_path = tmp_path / "bangkok_cv_detections.geojson.gz"
        fc = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "detection_id": "det_narrow",
                        "image_id": "img_1",
                        "has_curb_ramp": True,
                        "tactile_paving": "yes",
                        "estimated_width_m": 1.15,
                        "confidence": 0.91,
                    },
                    "geometry": {"type": "Point", "coordinates": [100.5405, 13.73002]},
                },
                {
                    "type": "Feature",
                    "properties": {
                        "detection_id": "det_wide",
                        "image_id": "img_2",
                        "has_curb_ramp": True,
                        "tactile_paving": "yes",
                        "estimated_width_m": 2.10,
                        "confidence": 0.93,
                    },
                    "geometry": {"type": "Point", "coordinates": [100.5455, 13.73502]},
                },
            ],
        }
        with gzip.open(det_path, "wt", encoding="utf-8") as fh:
            json.dump(fc, fh)

        loaded_det = load_real_cv_detections(det_path)
        assert len(loaded_det) == 2

        fw = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "fw_narrow_cv",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "width_m": None,
                    "width_status": "unknown",
                    "kerb": "unknown",
                    "tactile_paving": "unknown",
                    "wheelchair": "unknown",
                    "accessibility_evidence_class": "walkable_unverified",
                    "wheelchair_evidence_source": "osm_explicit",
                    "geometry": LineString([(100.5400, 13.7300), (100.5410, 13.7300)]),
                },
                {
                    "feature_id": "fw_wide_cv",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "width_m": None,
                    "width_status": "unknown",
                    "kerb": "unknown",
                    "tactile_paving": "unknown",
                    "wheelchair": "unknown",
                    "accessibility_evidence_class": "walkable_unverified",
                    "wheelchair_evidence_source": "osm_explicit",
                    "geometry": LineString([(100.5450, 13.7350), (100.5460, 13.7350)]),
                },
            ],
            crs="EPSG:4326",
        )
        fused = fuse_cv_and_ground_truth_with_layers(
            {"footways": fw, "roads": gpd.GeoDataFrame(), "combined_network": gpd.GeoDataFrame()},
            cv_detections_path=det_path,
            auto_discover_artifacts=False,
        )["footways"]

        # <1.50m CV width MUST be enforced as confirmed_barrier / inaccessible
        narrow = fused.loc[fused["feature_id"] == "fw_narrow_cv"].iloc[0]
        assert narrow["width_status"] == "cv_measured"
        assert narrow["accessibility_tier"] == "confirmed_barrier"
        assert narrow["accessibility_evidence_class"] == "inaccessible"
        assert narrow["wheelchair_evidence_source"] == "cv_detection"
        assert bool(narrow["cv_curb_ramp"]) is True
        assert narrow["tactile_paving"] == "yes"

        wide = fused.loc[fused["feature_id"] == "fw_wide_cv"].iloc[0]
        assert wide["width_status"] == "cv_measured"
        assert wide["accessibility_evidence_class"] == "verified_wheelchair"
        assert wide["wheelchair_evidence_source"] == "cv_detection"

    def test_ml_enrichment_never_contaminates_osm_explicit_or_measured(self, tmp_path) -> None:
        import pandas as pd
        import geopandas as gpd
        from shapely.geometry import LineString

        from src.computer_vision.fusion import fuse_cv_and_ground_truth_with_layers
        from src.data.traffy import export_traffy_sqlite

        enrich_path = tmp_path / "bangkok_osm_tag_enrichment.csv"
        pd.DataFrame([
            {
                "feature_id": "fw_osm_unknown",
                "ml_predicted_width_m": 2.40,
                "ml_curb_ramp_prob": 0.92,
                "ml_tactile_paving_prob": 0.85,
                "ml_enrichment_confidence": 0.88,
            },
            {
                "feature_id": "fw_osm_measured",
                "ml_predicted_width_m": 3.50,
                "ml_curb_ramp_prob": 0.15,
                "ml_tactile_paving_prob": 0.10,
                "ml_enrichment_confidence": 0.72,
            },
        ]).to_csv(enrich_path, index=False)

        traffy_db = tmp_path / "bangkok_traffy_obstacles.sqlite"
        export_traffy_sqlite(
            pd.DataFrame([
                {
                    "id": "tr_1",
                    "source": "traffy_fondue",
                    "category": "vendor_encroachment",
                    "district_name_en": "Pathum Wan",
                    "state": "รอรับเรื่อง",
                    "timestamp": "2026-01-01",
                    "description": "vendor stall",
                    "photo_url": "",
                    "lat": 13.73003,
                    "lon": 100.5405,
                    "severity": 0.72,
                    "is_open": 1,
                }
            ]),
            traffy_db,
        )

        fw = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "fw_osm_unknown",
                    "target_type": "sidewalk",
                    "surface": "unknown",
                    "width_m": None,
                    "width_status": "unknown",
                    "kerb": "unknown",
                    "tactile_paving": "unknown",
                    "wheelchair": "unknown",
                    "accessibility_evidence_class": "walkable_unverified",
                    "wheelchair_evidence_source": "osm_explicit",
                    "geometry": LineString([(100.5400, 13.7300), (100.5410, 13.7300)]),
                },
                {
                    "feature_id": "fw_osm_measured",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "width_m": 1.80,
                    "width_status": "measured",
                    "kerb": "lowered",
                    "tactile_paving": "no",
                    "wheelchair": "yes",
                    "accessibility_evidence_class": "verified_wheelchair",
                    "wheelchair_evidence_source": "osm_explicit",
                    "geometry": LineString([(100.5400, 13.73005), (100.5410, 13.73005)]),
                },
            ],
            crs="EPSG:4326",
        )

        fused = fuse_cv_and_ground_truth_with_layers(
            {"footways": fw, "roads": gpd.GeoDataFrame(), "combined_network": gpd.GeoDataFrame()},
            traffy_obstacles_path=traffy_db,
            osm_enrichment_path=enrich_path,
            auto_discover_artifacts=False,
        )["footways"]

        unk = fused.loc[fused["feature_id"] == "fw_osm_unknown"].iloc[0]
        assert np.isnan(unk["width_m"])
        assert unk["width_status"] == "unknown"
        assert unk["wheelchair"] == "unknown"
        assert unk["wheelchair_evidence_source"] == "osm_explicit"
        assert unk["ml_predicted_width_m"] == pytest.approx(2.40)
        assert unk["ml_curb_ramp_prob"] == pytest.approx(0.92)
        assert int(unk["traffy_obstacle_count"]) == 1

        meas = fused.loc[fused["feature_id"] == "fw_osm_measured"].iloc[0]
        assert meas["width_m"] == pytest.approx(1.80)
        assert meas["width_status"] == "measured"
        assert meas["wheelchair"] == "yes"
        assert meas["wheelchair_evidence_source"] == "osm_explicit"
        assert meas["ml_predicted_width_m"] == pytest.approx(3.50)
        assert int(meas["traffy_obstacle_count"]) == 1
