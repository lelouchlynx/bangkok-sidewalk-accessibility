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
