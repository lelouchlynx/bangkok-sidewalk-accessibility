"""
Regression Tests for Scientific Guardrails, Mode Separation & Empirical Validation.

Verifies the core methodological fixes across:
  1. Strict wheelchair vs bicycle separation in scoring and routing graphs.
  2. Curb-propagation guardrails (no bare zebra promotion; 300m unsplit locality limit).
  3. Regulatory <1.50m width enforcement across unified rules & CV fusion.
  4. Stratified Street View validation template generation & metrics calculation.
"""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point, Polygon

from src.accessibility.rules import (
    apply_rules_to_footways,
    evaluate_segment_accessibility_rule,
)
from src.accessibility.score import compute_district_accessibility_scores
from src.data.ingest import propagate_node_accessibility_to_ways
from src.evaluation.validation import (
    compute_validation_metrics,
    generate_stratified_validation_sample,
)
from src.geospatial.features import compute_district_geospatial_features
from src.network.build_graph import _surface_impedance_factor, build_pedestrian_graph


class TestModeSeparation:
    """Verify bicycle lanes never boost wheelchair accessibility scores or routing preference."""

    def test_bicycle_lanes_isolated_from_wheelchair_score(self) -> None:
        base_poly = Polygon([(100.5, 13.7), (100.51, 13.7), (100.51, 13.71), (100.5, 13.71)])
        base = {
            "osm_id": 1,
            "district_code": "BKK-1",
            "name": "เขตทดสอบ",
            "name_en": "Test District",
            "district_name_en": "District A",
            "area_km2": 5.0,
            "footway_segments": 50,
            "footway_length_km": 10.0,
            "sidewalk_segments": 30,
            "cycleway_segments": 0,
            "cycleway_length_km": 0.0,
            "verified_wheelchair_segments": 2,
            "verified_wheelchair_km": 0.5,
            "bicycle_shared_segments": 0,
            "bicycle_shared_km": 0.0,
            "narrow_barrier_segments": 0,
            "width_measured_segments": 5,
            "width_compliant_segments": 5,
            "width_unknown_segments": 45,
            "crossing_count": 20,
            "signalized_crossings": 10,
            "marked_crossings": 10,
            "curb_lowered_crossings": 5,
            "tactile_crossings": 2,
            "stair_segments": 4,
            "stair_length_km": 0.2,
            "ramped_stairs": 0,
            "bicycle_ramped_stairs": 0,
            "unramped_barrier_stairs": 4,
            "barrier_node_count": 5,
            "physical_obstacle_nodes": 1,
            "accessible_curb_nodes": 2,
            "road_segments": 40,
            "road_length_km": 12.0,
            "road_sidewalk_yes": 25,
            "road_sidewalk_no": 2,
            "road_sidewalk_unknown": 13,
            "road_cycleway_segments": 0,
            "arterial_road_segments": 30,
            "arterial_road_length_km": 9.0,
            "arterial_sidewalk_yes": 20,
            "arterial_sidewalk_no": 1,
            "arterial_sidewalk_unknown": 9,
            "geometry": base_poly,
        }
        high_bike = dict(base)
        high_bike["osm_id"] = 2
        high_bike["district_name_en"] = "District High Bike"
        high_bike["cycleway_segments"] = 40
        high_bike["cycleway_length_km"] = 8.0
        high_bike["footway_length_km"] = 18.0  # includes 8 km cycleways -> same 10 km non-cycle pedestrian paths
        high_bike["bicycle_shared_segments"] = 30
        high_bike["bicycle_shared_km"] = 5.0
        high_bike["road_cycleway_segments"] = 25
        high_bike["bicycle_ramped_stairs"] = 3

        agg = gpd.GeoDataFrame(
            compute_district_geospatial_features(pd.DataFrame([base, high_bike])),
            geometry="geometry",
            crs="EPSG:4326",
        )
        scored = compute_district_accessibility_scores(agg).set_index("district_name_en")

        assert float(scored.loc["District High Bike", "wheelchair_accessibility_score"]) == float(
            scored.loc["District A", "wheelchair_accessibility_score"]
        )
        assert float(scored.loc["District High Bike", "bicycle_mobility_score"]) > float(
            scored.loc["District A", "bicycle_mobility_score"]
        )

    def test_cycleway_excluded_from_wheelchair_graph_and_no_discount(self) -> None:
        assert _surface_impedance_factor("asphalt", "bicycle_shared_evidence") == _surface_impedance_factor(
            "asphalt", "walkable_unverified"
        )
        net = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "cw_1",
                    "network_type": "cycleway",
                    "accessible_status": "walkable",
                    "accessibility_evidence_class": "bicycle_shared_evidence",
                    "bicycle": "designated",
                    "width_m": 2.5,
                    "surface": "asphalt",
                    "geometry": LineString([(100.54, 13.73), (100.541, 13.73)]),
                },
                {
                    "feature_id": "sw_1",
                    "network_type": "sidewalk",
                    "accessible_status": "walkable",
                    "accessibility_evidence_class": "verified_wheelchair",
                    "bicycle": "unknown",
                    "width_m": 2.2,
                    "surface": "concrete",
                    "geometry": LineString([(100.541, 13.73), (100.542, 13.73)]),
                },
            ],
            crs="EPSG:4326",
        )
        G = build_pedestrian_graph(net, snap_tolerance_m=2.0)
        edge_types = {d["network_type"]: d["wheelchair_traversable"] for _, _, d in G.edges(data=True)}
        assert edge_types["cycleway"] is False
        assert edge_types["sidewalk"] is True


class TestCurbPropagationAndWidthGuardrails:
    """Verify node curb propagation never over-certifies bare zebra crossings or multi-km ways."""

    def test_bare_zebra_crossing_never_certifies_footway(self) -> None:
        fw = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "fw_zebra_only",
                    "target_type": "sidewalk",
                    "surface": "asphalt",
                    "width_m": None,
                    "wheelchair": "unknown",
                    "bicycle": "unknown",
                    "cycleway": "unknown",
                    "accessibility_evidence_class": "walkable_unverified",
                    "geometry": LineString([(100.5400, 13.7300), (100.5410, 13.7300)]),
                }
            ],
            crs="EPSG:4326",
        )
        cr = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "cr_zebra_nok",
                    "crossing_type": "zebra",
                    "kerb": "unknown",
                    "wheelchair": "unknown",
                    "tactile_paving": "unknown",
                    "geometry": Point(100.5405, 13.7300),
                }
            ],
            crs="EPSG:4326",
        )
        res = propagate_node_accessibility_to_ways(fw, cr)
        row = res.iloc[0]
        assert bool(row["has_accessible_crossing"]) is True
        assert bool(row["has_curb_ramp"]) is False
        assert row["accessibility_evidence_class"] == "walkable_unverified"

    def test_long_unsplit_way_requires_local_ramp_density(self) -> None:
        # ~1.1 km single unsplit polyline with only 1 curb ramp node
        fw = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "fw_long",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "width_m": None,
                    "kerb": "unknown",
                    "wheelchair": "unknown",
                    "bicycle": "unknown",
                    "cycleway": "unknown",
                    "accessibility_evidence_class": "walkable_unverified",
                    "geometry": LineString([(100.5400, 13.7300), (100.5500, 13.7300)]),
                }
            ],
            crs="EPSG:4326",
        )
        cr = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "cr_low",
                    "crossing_type": "marked",
                    "kerb": "lowered",
                    "wheelchair": "unknown",
                    "tactile_paving": "no",
                    "geometry": Point(100.5410, 13.7300),
                }
            ],
            crs="EPSG:4326",
        )
        prop = propagate_node_accessibility_to_ways(fw, cr)
        assert bool(prop.iloc[0]["has_curb_ramp"]) is True
        assert prop.iloc[0]["accessibility_evidence_class"] == "walkable_unverified"

        ruled = apply_rules_to_footways(prop)
        assert ruled.iloc[0]["accessibility_evidence_class"] == "walkable_unverified"
        assert ruled.iloc[0]["tier_reason"] == "local_curb_ramp_on_long_unsplit_way"

    def test_sub_1_50m_width_enforced_as_barrier(self) -> None:
        res = evaluate_segment_accessibility_rule(
            {
                "target_type": "sidewalk",
                "surface": "asphalt",
                "width_m": 1.25,
                "kerb": "lowered",
                "has_curb_ramp": True,
                "wheelchair": "unknown",
            }
        )
        assert res["accessibility_tier"] == "confirmed_barrier"
        assert res["evidence_class"] == "inaccessible"
        assert res["tier_reason"] == "width_below_1_50m_regulation"


class TestEmpiricalValidationTooling:
    """Verify stratified Street View validation template and metrics evaluator."""

    def test_stratified_sample_and_metrics_calculation(self) -> None:
        fw_rows = [
            {
                "feature_id": f"fw_{i}",
                "district_name_en": f"Dist_{i % 3}",
                "name_en": f"Walk {i}",
                "target_type": "sidewalk",
                "accessibility_evidence_class": "verified_wheelchair" if i % 2 == 0 else "walkable_unverified",
                "wheelchair_evidence_source": "osm_explicit",
                "geometry": LineString([(100.50 + i * 0.001, 13.70), (100.50 + i * 0.001, 13.701)]),
            }
            for i in range(18)
        ]
        rd_rows = [
            {
                "feature_id": f"rd_{i}",
                "district_name_en": f"Dist_{i % 3}",
                "name_en": f"Road {i}",
                "highway": "primary",
                "sidewalk_exists": "yes" if i % 2 == 0 else "unknown",
                "sidewalk_evidence": "spatial_parallel_footway" if i % 2 == 0 else "insufficient_evidence",
                "geometry": LineString([(100.51 + i * 0.001, 13.70), (100.51 + i * 0.001, 13.701)]),
            }
            for i in range(12)
        ]
        scored = gpd.GeoDataFrame(
            [
                {"district_name_en": "Dist_0", "data_confidence_score": 80.0, "geometry": Point(100.50, 13.70)},
                {"district_name_en": "Dist_1", "data_confidence_score": 50.0, "geometry": Point(100.51, 13.70)},
                {"district_name_en": "Dist_2", "data_confidence_score": 25.0, "geometry": Point(100.52, 13.70)},
            ],
            crs="EPSG:4326",
        )
        layers = {
            "footways": gpd.GeoDataFrame(fw_rows, crs="EPSG:4326"),
            "roads": gpd.GeoDataFrame(rd_rows, crs="EPSG:4326"),
        }

        template = generate_stratified_validation_sample(layers, scored, n_total=24, random_state=42)
        assert len(template) == 24
        assert template["street_view_url"].str.startswith("https://www.google.com/maps/").all()
        assert compute_validation_metrics(template)["status"] == "awaiting_human_streetview_labels"

        # Simulate perfect labels to verify precision/recall arithmetic
        labeled = template.copy()
        fw_mask = labeled["sample_domain"] == "footway_accessibility"
        rd_mask = labeled["sample_domain"] == "road_sidewalk_inference"
        labeled.loc[fw_mask, "ground_truth_accessible"] = (
            labeled.loc[fw_mask, "predicted_accessibility_class"] == "verified_wheelchair"
        ).map({True: "yes", False: "no"})
        labeled.loc[rd_mask, "ground_truth_sidewalk_exists"] = (
            labeled.loc[rd_mask, "predicted_sidewalk_exists"] == "yes"
        ).map({True: "yes", False: "no"})

        evaluated = compute_validation_metrics(labeled)
        assert evaluated["status"] == "evaluated"
        assert evaluated["footway_wheelchair_verification"]["precision"] == 1.0
        assert evaluated["road_sidewalk_inference"]["recall"] == 1.0

    def test_validation_sample_auto_joins_missing_districts(self) -> None:
        poly_a = Polygon([(100.495, 13.695), (100.505, 13.695), (100.505, 13.705), (100.495, 13.705)])
        poly_b = Polygon([(100.505, 13.695), (100.515, 13.695), (100.515, 13.705), (100.505, 13.705)])
        poly_c = Polygon([(100.515, 13.695), (100.525, 13.695), (100.525, 13.705), (100.515, 13.705)])
        scored = gpd.GeoDataFrame(
            [
                {"district_name_en": "Dist_High", "data_confidence_score": 85.0, "geometry": poly_a},
                {"district_name_en": "Dist_Med", "data_confidence_score": 55.0, "geometry": poly_b},
                {"district_name_en": "Dist_Low", "data_confidence_score": 25.0, "geometry": poly_c},
            ],
            crs="EPSG:4326",
        )
        fw = gpd.GeoDataFrame(
            [
                {
                    "feature_id": f"fw_{i}",
                    "target_type": "sidewalk",
                    "accessibility_evidence_class": "walkable_unverified",
                    "geometry": LineString([(100.50 + i * 0.01, 13.70), (100.50 + i * 0.01, 13.701)]),
                }
                for i in range(3)
            ] * 4,
            crs="EPSG:4326",
        )
        rd = gpd.GeoDataFrame(
            [
                {
                    "feature_id": f"rd_{i}",
                    "highway": "primary",
                    "sidewalk_exists": "unknown",
                    "sidewalk_evidence": "insufficient_evidence",
                    "geometry": LineString([(100.50 + i * 0.01, 13.699), (100.50 + i * 0.01, 13.70)]),
                }
                for i in range(3)
            ] * 2,
            crs="EPSG:4326",
        )
        template = generate_stratified_validation_sample({"footways": fw, "roads": rd}, scored, n_total=12, random_state=7)
        assert not (template["district_name_en"] == "unknown").any()
        assert set(template["confidence_stratum"]) == {"high", "medium", "low"}


class TestStairAndParallelEdgeGuardrails:
    """Verify bicycle-channel stairs and parallel barrier edges do not pollute wheelchair graphs."""

    def test_bicycle_channel_stair_excluded_from_wheelchair_graph(self) -> None:
        res = evaluate_segment_accessibility_rule(
            {
                "target_type": "stairs",
                "wheelchair": "no",
                "ramp": "yes",
                "ramp_wheelchair": "unknown",
                "ramp_bicycle": "yes",
            }
        )
        assert res["accessibility_tier"] == "bicycle_or_shared_support"
        assert res["evidence_class"] == "bicycle_shared_evidence"

        net = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "stair_bike_ramp",
                    "network_type": "stairs",
                    "accessible_status": "barrier_stairs",
                    "accessibility_evidence_class": res["evidence_class"],
                    "bicycle": "yes",
                    "width_m": None,
                    "surface": "concrete",
                    "geometry": LineString([(100.54, 13.73), (100.5401, 13.73)]),
                }
            ],
            crs="EPSG:4326",
        )
        G = build_pedestrian_graph(net, snap_tolerance_m=2.0)
        assert all(not d["wheelchair_traversable"] for _, _, d in G.edges(data=True))

    def test_shorter_barrier_edge_never_overwrites_wheelchair_edge(self) -> None:
        net = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "accessible_ramp_bypass",
                    "network_type": "sidewalk",
                    "accessible_status": "walkable",
                    "accessibility_evidence_class": "verified_wheelchair",
                    "bicycle": "unknown",
                    "width_m": 2.0,
                    "surface": "concrete",
                    "geometry": LineString([(100.54, 13.73), (100.5402, 13.7302), (100.5404, 13.73)]),
                },
                {
                    "feature_id": "short_stair_cut",
                    "network_type": "stairs",
                    "accessible_status": "barrier_stairs",
                    "accessibility_evidence_class": "barrier_stairs",
                    "bicycle": "unknown",
                    "width_m": None,
                    "surface": "concrete",
                    "geometry": LineString([(100.54, 13.73), (100.5404, 13.73)]),
                },
            ],
            crs="EPSG:4326",
        )
        G = build_pedestrian_graph(net, snap_tolerance_m=2.0)
        assert G.number_of_edges() == 1
        edge_data = next(iter(G.edges(data=True)))[2]
        assert edge_data["wheelchair_traversable"] is True
        assert edge_data["feature_id"] == "accessible_ramp_bypass"


class TestDashboardServerSecurity:
    """Verify static allowlist, regex safety, and coordinate validation on app/server.py."""

    def test_server_allowlist_and_input_validation(self) -> None:
        import json
        import socket
        import threading
        import urllib.error
        import urllib.request
        from functools import partial
        from http.server import ThreadingHTTPServer

        from app import server as app_server

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()

        handler = partial(app_server.AccessibilityDashboardHandler, directory=str(app_server.APP_DIR))
        httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"

        def fetch(path: str) -> tuple[int, bytes]:
            try:
                with urllib.request.urlopen(base + path, timeout=10) as resp:
                    return resp.status, resp.read()
            except urllib.error.HTTPError as err:
                return err.code, err.read()

        try:
            assert fetch("/")[0] == 200
            assert fetch("/data/walkable_footways.js")[0] == 200
            code_health, body_health = fetch("/api/health")
            assert code_health == 200
            assert json.loads(body_health)["status"] == "ok"

            # Static source & directory disclosure must be blocked
            for blocked in ("/server.py", "/build_dashboard.py", "/README.md", "/data/", "/%00", "/../pyproject.toml"):
                assert fetch(blocked)[0] == 404, f"Expected 404 for {blocked}"

            # Regex metacharacter must not crash /api/districts
            code_q, body_q = fetch("/api/districts?q=[")
            assert code_q == 200
            assert json.loads(body_q)["districts_count"] == 0

            # Non-finite and out-of-bounds coordinates must return 400
            for bad_route in (
                "/api/route?orig=nan,100.5&dest=13.73,100.54",
                "/api/route?orig=inf,100.5&dest=13.73,100.54",
                "/api/route?orig=999,999&dest=13.73,100.54",
                "/api/route?orig=bad&dest=13.73,100.54",
            ):
                assert fetch(bad_route)[0] == 400, f"Expected 400 for {bad_route}"
        finally:
            httpd.shutdown()
            httpd.server_close()
