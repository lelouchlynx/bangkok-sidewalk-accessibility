"""
Unit and integration tests for accessibility rules, 50-district aggregation,
scoring, network continuity, wheelchair routing, evaluation metrics, and
bicycle-vs-wheelchair evidence separation.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pytest

from src.accessibility.aggregate import aggregate_by_district
from src.accessibility.rules import (
    evaluate_segment_accessibility_rule,
    evaluate_width_regulation,
)
from src.accessibility.score import (
    assign_accessibility_grade,
    compute_district_accessibility_scores,
)
from src.evaluation.error_analysis import analyze_bangkok_data_gaps_and_errors
from src.evaluation.metrics import (
    compute_citywide_evaluation_summary,
    compute_gini_coefficient,
    compute_spatial_inference_lift,
)
from src.geospatial.load import load_bangkok_layers, load_lumphini_layers
from src.network.analyze import analyze_network_topology
from src.network.build_graph import build_pedestrian_graph, build_wheelchair_subgraph
from src.network.routing import BENCHMARK_OD_PAIRS, compute_accessible_route

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROC_LUMPHINI_DIR = PROJECT_ROOT / "data/processed/osm"
PROC_BANGKOK_DIR = PROJECT_ROOT / "data/processed/osm/bangkok"


class TestAccessibilityRulesAndEvidenceSeparation:
    """Verify regulatory width checks and strict separation of bicycle evidence from verified wheelchair."""

    def test_width_regulation_thresholds(self) -> None:
        assert evaluate_width_regulation(2.5) == "compliant_preferred"
        assert evaluate_width_regulation(1.5) == "compliant_minimum"
        assert evaluate_width_regulation(1.2) == "non_compliant_narrow"
        assert evaluate_width_regulation(None) == "unknown"
        assert evaluate_width_regulation("unknown") == "unknown"

    def test_bicycle_evidence_is_not_classified_as_verified_wheelchair(self) -> None:
        """Bicycle lanes and shared paths must be classified as 'bicycle_or_shared_support', never 'verified_accessible'."""
        bike_row = {
            "target_type": "footway",
            "wheelchair": "unknown",
            "bicycle": "yes",
            "cycleway": "separate",
            "surface": "asphalt",
            "width_m": None,
        }
        res = evaluate_segment_accessibility_rule(bike_row)
        assert res["accessibility_tier"] == "bicycle_or_shared_support"
        assert res["accessibility_tier"] != "verified_accessible"

    def test_stairs_with_bicycle_ramp_vs_wheelchair_ramp(self) -> None:
        stair_bike_ramp = {
            "target_type": "stairs",
            "wheelchair": "no",
            "ramp": "no",
            "ramp_wheelchair": "unknown",
            "ramp_bicycle": "yes",
        }
        res_bike = evaluate_segment_accessibility_rule(stair_bike_ramp)
        assert res_bike["accessibility_tier"] == "bicycle_or_shared_support"

        stair_wc_ramp = {
            "target_type": "stairs",
            "wheelchair": "yes",
            "ramp": "yes",
            "ramp_wheelchair": "yes",
            "ramp_bicycle": "unknown",
        }
        res_wc = evaluate_segment_accessibility_rule(stair_wc_ramp)
        assert res_wc["accessibility_tier"] == "verified_accessible"

        stair_barrier = {
            "target_type": "stairs",
            "wheelchair": "no",
            "ramp": "no",
            "ramp_wheelchair": "no",
            "ramp_bicycle": "no",
        }
        res_bar = evaluate_segment_accessibility_rule(stair_barrier)
        assert res_bar["accessibility_tier"] == "confirmed_barrier"


class TestPedestrianNetworkAndRouting:
    """Verify network graph construction, barrier fragmentation, and wheelchair routing."""

    def test_lumphini_graph_and_wheelchair_routing(self) -> None:
        layers = load_lumphini_layers(PROC_LUMPHINI_DIR, to_utm=False)
        G = build_pedestrian_graph(layers["combined_network"], snap_tolerance_m=2.0)
        assert G.number_of_nodes() > 200
        assert G.number_of_edges() > 300

        G_wc = build_wheelchair_subgraph(G)
        assert G_wc.number_of_edges() < G.number_of_edges()
        # Ensure zero un-ramped stair edges exist in wheelchair subgraph
        for _, _, d in G_wc.edges(data=True):
            assert d["wheelchair_traversable"] is True

        stats = analyze_network_topology(G)
        assert stats["wheelchair_components"] >= stats["ambulatory_components"]
        assert 0.0 < stats["network_continuity_index"] <= 1.0

        od = BENCHMARK_OD_PAIRS[0]
        route = compute_accessible_route(G, od["origin_latlon"], od["dest_latlon"])
        assert route["reachable_ambulatory"] is True
        assert route["reachable_wheelchair"] is True
        assert route["wheelchair"]["stairs_traversed"] == 0


class TestBangkok50DistrictsAggregationAndScoring:
    """Verify all 50 Bangkok districts are ingested, aggregated, scored, and evaluated."""

    @pytest.mark.skipif(
        not (PROC_BANGKOK_DIR / "bangkok_districts_accessibility_scored.geojson").exists(),
        reason="bangkok_districts_accessibility_scored.geojson is gitignored and absent in clean checkouts",
    )
    def test_all_50_bangkok_districts_scored(self) -> None:
        scored_path = PROC_BANGKOK_DIR / "bangkok_districts_accessibility_scored.geojson"
        assert scored_path.exists(), "Scored 50-district GeoJSON must exist."
        gdf_scored = gpd.read_file(scored_path)
        assert len(gdf_scored) == 50

        scores = gdf_scored["accessibility_score"].astype(float)
        conf = gdf_scored["data_confidence_score"].astype(float)
        assert (scores >= 0.0).all() and (scores <= 100.0).all()
        assert (conf >= 0.0).all() and (conf <= 100.0).all()
        assert set(gdf_scored["accessibility_rank"].astype(int)) <= set(range(1, 51))

    def test_evaluation_and_error_analysis_outputs(self) -> None:
        eval_path = PROJECT_ROOT / "experiments/bangkok_evaluation_summary.json"
        err_path = PROJECT_ROOT / "experiments/bangkok_error_audit.json"
        results_csv = PROJECT_ROOT / "experiments/results.csv"
        dashboard_html = PROJECT_ROOT / "app/bangkok_accessibility_dashboard.html"

        assert eval_path.exists() and eval_path.stat().st_size > 200
        assert err_path.exists() and err_path.stat().st_size > 200
        assert results_csv.exists() and results_csv.stat().st_size > 1000
        assert dashboard_html.exists() and dashboard_html.stat().st_size > 50_000


class TestAggregationErrorAnalysisAndValidationPreservation:
    """Verify optional Traffy/CV/ML aggregation, post-fusion audit, and label preservation."""

    def test_aggregate_optional_columns_and_post_fusion_coverage(self) -> None:
        import pandas as pd
        from shapely.geometry import LineString, Polygon

        poly = Polygon([(100.53, 13.72), (100.55, 13.72), (100.55, 13.74), (100.53, 13.74)])
        districts = gpd.GeoDataFrame(
            [{"osm_id": 1, "name": "เขตทดสอบ", "name_en": "Test Dist", "district_name_en": "Test Dist", "geometry": poly}],
            crs="EPSG:4326",
        )
        fw_minimal = gpd.GeoDataFrame(
            [{
                "feature_id": "fw_1",
                "target_type": "sidewalk",
                "surface": "concrete",
                "width_m": None,
                "width_status": "unknown",
                "wheelchair": "unknown",
                "accessibility_evidence_class": "walkable_unverified",
                "geometry": LineString([(100.535, 13.73), (100.545, 13.73)]),
            }],
            crs="EPSG:4326",
        )
        empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
        agg_min = aggregate_by_district({"districts": districts, "footways": fw_minimal, "crossings": empty, "stairs": empty, "barriers": empty, "roads": empty})
        for col in (
            "traffy_obstacle_count",
            "traffy_open_count",
            "cv_verified_segments",
            "cv_width_measured_segments",
            "cv_curb_ramp_detections",
            "cv_tactile_detections",
            "ml_enriched_segments",
        ):
            assert int(agg_min.loc[0, col]) == 0

        fw_rich = fw_minimal.copy()
        fw_rich["width_m"] = 2.0
        fw_rich["width_status"] = "cv_measured"
        fw_rich["traffy_obstacle_count"] = 3
        fw_rich["traffy_open_count"] = 2
        fw_rich["cv_verified"] = True
        fw_rich["cv_curb_ramp"] = True
        fw_rich["cv_tactile_detected"] = True
        fw_rich["ml_predicted_width_m"] = 2.1
        fw_rich["ml_enrichment_confidence"] = 0.85

        agg_rich = aggregate_by_district({"districts": districts, "footways": fw_rich, "crossings": empty, "stairs": empty, "barriers": empty, "roads": empty})
        assert int(agg_rich.loc[0, "traffy_obstacle_count"]) == 3
        assert int(agg_rich.loc[0, "traffy_open_count"]) == 2
        assert int(agg_rich.loc[0, "cv_verified_segments"]) == 1
        assert int(agg_rich.loc[0, "cv_width_measured_segments"]) == 1
        assert int(agg_rich.loc[0, "cv_curb_ramp_detections"]) == 1
        assert int(agg_rich.loc[0, "cv_tactile_detections"]) == 1
        assert int(agg_rich.loc[0, "ml_enriched_segments"]) == 1

        scored = compute_district_accessibility_scores(agg_rich)
        audit = analyze_bangkok_data_gaps_and_errors(
            {"footways": fw_rich, "crossings": empty, "stairs": empty, "roads": empty},
            scored,
        )
        assert "footway_width_unknown_pct" in audit["attribute_missingness_pct"]
        pfc = audit["post_fusion_coverage"]
        assert pfc["raw_osm_width_measured_count"] == 0
        assert pfc["cv_width_measured_count"] == 1
        assert pfc["ml_predicted_width_count"] == 1

    def test_validation_label_preservation_and_unclear_count(self, tmp_path: Path) -> None:
        import pandas as pd
        from src.evaluation.validation import (
            compute_validation_metrics,
            preserve_existing_validation_labels,
        )

        existing_csv = tmp_path / "validation_sample_template.csv"
        pd.DataFrame([
            {
                "sample_id": "FO_001",
                "sample_domain": "footway_accessibility",
                "feature_id": "fw_keep_yes",
                "confidence_stratum": "high",
                "predicted_accessibility_class": "verified_wheelchair",
                "predicted_sidewalk_exists": "unknown",
                "ground_truth_accessible": "yes",
                "ground_truth_sidewalk_exists": "",
                "ground_truth_curb_ramp": "yes",
                "ground_truth_width_ok": "yes",
                "auditor_notes": "Verified on Street View",
            },
            {
                "sample_id": "FO_002",
                "sample_domain": "footway_accessibility",
                "feature_id": "fw_unclear",
                "confidence_stratum": "low",
                "predicted_accessibility_class": "walkable_unverified",
                "predicted_sidewalk_exists": "unknown",
                "ground_truth_accessible": "unclear",
                "ground_truth_sidewalk_exists": "",
                "ground_truth_curb_ramp": "",
                "ground_truth_width_ok": "",
                "auditor_notes": "Tree blocked camera",
            },
            {
                "sample_id": "FO_999",
                "sample_domain": "footway_accessibility",
                "feature_id": "fw_dropped_from_new_sample",
                "confidence_stratum": "medium",
                "predicted_accessibility_class": "verified_wheelchair",
                "predicted_sidewalk_exists": "unknown",
                "ground_truth_accessible": "no",
                "ground_truth_sidewalk_exists": "",
                "ground_truth_curb_ramp": "no",
                "ground_truth_width_ok": "no",
                "auditor_notes": "Keep even if resampling shifts",
            },
        ]).to_csv(existing_csv, index=False)

        new_df = pd.DataFrame([
            {
                "sample_id": "FO_001",
                "sample_domain": "footway_accessibility",
                "feature_id": "fw_keep_yes",
                "confidence_stratum": "high",
                "predicted_accessibility_class": "verified_wheelchair",
                "predicted_sidewalk_exists": "unknown",
                "ground_truth_accessible": "",
                "ground_truth_sidewalk_exists": "",
                "ground_truth_curb_ramp": "",
                "ground_truth_width_ok": "",
                "auditor_notes": "",
            },
            {
                "sample_id": "FO_002",
                "sample_domain": "footway_accessibility",
                "feature_id": "fw_unclear",
                "confidence_stratum": "low",
                "predicted_accessibility_class": "walkable_unverified",
                "predicted_sidewalk_exists": "unknown",
                "ground_truth_accessible": "",
                "ground_truth_sidewalk_exists": "",
                "ground_truth_curb_ramp": "",
                "ground_truth_width_ok": "",
                "auditor_notes": "",
            },
        ])

        merged = preserve_existing_validation_labels(new_df, existing_csv)
        assert len(merged) == 3
        by_fid = merged.set_index("feature_id")
        assert by_fid.loc["fw_keep_yes", "ground_truth_accessible"] == "yes"
        assert by_fid.loc["fw_keep_yes", "auditor_notes"] == "Verified on Street View"
        assert by_fid.loc["fw_unclear", "ground_truth_accessible"] == "unclear"
        assert by_fid.loc["fw_dropped_from_new_sample", "ground_truth_accessible"] == "no"

        metrics = compute_validation_metrics(merged)
        assert metrics["status"] == "evaluated"
        assert metrics["n_unclear"] == 1
        assert metrics["footway_wheelchair_verification"]["n_labeled"] == 2
        assert metrics["footway_wheelchair_verification"]["n_unclear"] == 1
        assert metrics["footway_wheelchair_verification"]["tp"] == 1
        assert metrics["footway_wheelchair_verification"]["fp"] == 1

    def test_metrics_loads_optional_experiment_summaries(self, tmp_path: Path) -> None:
        import json

        (tmp_path / "traffy_summary.json").write_text(json.dumps({"total_obstacles": 42}), encoding="utf-8")
        (tmp_path / "bangkok_validation_metrics.json").write_text(json.dumps({"status": "evaluated", "n_unclear": 3}), encoding="utf-8")
        empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
        scored = gpd.GeoDataFrame(
            [{
                "district_name_en": "Pathum Wan",
                "area_km2": 8.0,
                "footway_length_km": 20.0,
                "road_length_km": 50.0,
                "verified_wheelchair_km": 2.0,
                "bicycle_shared_km": 1.0,
                "wheelchair_accessibility_score": 55.0,
                "accessibility_score": 55.0,
                "bicycle_mobility_score": 30.0,
                "data_confidence_score": 70.0,
                "accessibility_rank": 1,
                "accessibility_grade": "C (Moderate)",
                "geometry": None,
            }],
            crs="EPSG:4326",
        )
        summary = compute_citywide_evaluation_summary(
            scored,
            {"footways": empty, "crossings": empty, "stairs": empty, "barriers": empty, "roads": empty},
            {},
            experiments_dir=tmp_path,
        )
        assert summary["traffy_summary"] == {"total_obstacles": 42}
        assert summary["validation_accuracy_summary"] == {"status": "evaluated", "n_unclear": 3}
        assert "cv_model_summary" not in summary
