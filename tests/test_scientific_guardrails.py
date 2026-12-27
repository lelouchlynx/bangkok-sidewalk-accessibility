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
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def fetch(path: str) -> tuple[int, bytes]:
            try:
                with opener.open(base + path, timeout=10) as resp:
                    return resp.status, resp.read()
            except urllib.error.HTTPError as err:
                return err.code, err.read()

        try:
            assert fetch("/")[0] == 200
            assert fetch("/data/walkable_footways.js")[0] == 200
            assert fetch("/data/obstacles_summary.js")[0] == 200
            code_health, body_health = fetch("/api/health")
            assert code_health == 200
            health_json = json.loads(body_health)
            assert health_json["status"] == "ok"
            assert health_json["modes"] == ["wheelchair", "bicycle", "ambulatory"]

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
                "/api/route?orig=13.73,100.54&dest=13.74,100.55&mode=scooter",
                "/api/route?orig=13.73,100.54&dest=13.74,100.55&avoid_obstacles=maybe",
            ):
                assert fetch(bad_route)[0] == 400, f"Expected 400 for {bad_route}"

            # Obstacles input validation
            for bad_obs in (
                "/api/obstacles?bbox=bad",
                "/api/obstacles?bbox=13.8,100.5,13.7,100.6",
                "/api/obstacles?bbox=nan,100.5,13.8,100.6",
                "/api/obstacles?bbox=13.7,100.5,13.8,100.6&source=bogus",
                "/api/obstacles?bbox=13.7,100.5,13.8,100.6&limit=abc",
            ):
                assert fetch(bad_obs)[0] == 400, f"Expected 400 for {bad_obs}"

            code_obs, body_obs = fetch("/api/obstacles?bbox=13.7,100.5,13.8,100.6&limit=9999")
            assert code_obs == 200
            assert "obstacles" in json.loads(body_obs)

            # Geocode regex safety & validation
            code_geo, body_geo = fetch("/api/geocode?q=[")
            assert code_geo == 200
            assert json.loads(body_geo)["count"] == 0
            code_geo_siam, body_geo_siam = fetch("/api/geocode?q=Siam&limit=5")
            assert code_geo_siam == 200
            assert json.loads(body_geo_siam)["count"] >= 1
            assert fetch("/api/geocode?q=Siam&limit=xyz")[0] == 400

            # Validation endpoint returns clean JSON even when optional files absent
            code_val, body_val = fetch("/api/validation")
            assert code_val == 200
            val_json = json.loads(body_val)
            assert val_json["status"] == "ok"
            assert "validation_metrics" in val_json
            assert "cv_metrics" in val_json
            assert "traffy_summary" in val_json
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_server_live_multimodal_route_and_obstacles_sqlite(self, tmp_path) -> None:
        import json
        import socket
        import sqlite3
        import threading
        import urllib.error
        import urllib.request
        from functools import partial
        from http.server import ThreadingHTTPServer

        from app import server as app_server
        from src.network.multimodal_router import BangkokMultimodalRouter

        # Build tiny SQLite routing graph
        graph_db = tmp_path / "bangkok_multimodal_graph.sqlite"
        conn = sqlite3.connect(graph_db)
        conn.execute("CREATE TABLE nodes(id INTEGER PRIMARY KEY, lat REAL, lon REAL, x REAL, y REAL)")
        conn.execute(
            "CREATE TABLE edges(id INTEGER PRIMARY KEY, u INTEGER, v INTEGER, length_m REAL, name TEXT, "
            "highway TEXT, surface TEXT, width_m REAL, ev_class TEXT, wc_ok INTEGER, bike_ok INTEGER, "
            "amb_ok INTEGER, w_wc REAL, w_bike REAL, w_amb REAL, obs_sev REAL, obs_cats TEXT, "
            "is_stair INTEGER, is_road_conn INTEGER, coords_json TEXT)"
        )
        conn.executemany(
            "INSERT INTO nodes VALUES (?, ?, ?, ?, ?)",
            [
                (1, 13.7300, 100.5400, 666500.0, 1518200.0),
                (2, 13.7310, 100.5400, 666500.0, 1518310.0),
            ],
        )
        conn.execute(
            "INSERT INTO edges VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                10, 1, 2, 110.0, "Rama IV Footpath", "sidewalk", "concrete", 2.0, "verified_wheelchair",
                1, 1, 1, 99.0, 105.0, 110.0, 0.0, "", 0, 0,
                json.dumps([[13.7300, 100.5400], [13.7310, 100.5400]]),
            ),
        )
        conn.commit()
        conn.close()

        # Build tiny SQLite obstacles DB
        obs_db = tmp_path / "bangkok_traffy_obstacles.sqlite"
        oconn = sqlite3.connect(obs_db)
        oconn.execute(
            "CREATE TABLE obstacles(id TEXT PRIMARY KEY, source TEXT, category TEXT, district_name_en TEXT, "
            "state TEXT, timestamp TEXT, description TEXT, photo_url TEXT, lat REAL, lon REAL, severity REAL, is_open INTEGER)"
        )
        oconn.execute(
            "INSERT INTO obstacles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "t1", "traffy", "vendor_encroachment", "Pathum Wan", "open", "2026-10-01",
                "Blocked sidewalk vendor stall", "https://example.com/photo.jpg", 13.7305, 100.5402, 0.8, 1,
            ),
        )
        oconn.commit()
        oconn.close()

        orig_router = app_server._MULTIMODAL_ROUTER
        orig_obs_path = app_server._OBSTACLES_SQLITE_PATH
        app_server._MULTIMODAL_ROUTER = BangkokMultimodalRouter(sqlite_path=graph_db)
        app_server._OBSTACLES_SQLITE_PATH = obs_db

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        handler = partial(app_server.AccessibilityDashboardHandler, directory=str(app_server.APP_DIR))
        httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def fetch(path: str) -> tuple[int, bytes]:
            try:
                with opener.open(base + path, timeout=10) as resp:
                    return resp.status, resp.read()
            except urllib.error.HTTPError as err:
                return err.code, err.read()

        try:
            code_r, body_r = fetch("/api/route?orig=13.7300,100.5400&dest=13.7310,100.5400&mode=bicycle")
            assert code_r == 200
            rj = json.loads(body_r)
            assert rj["reachable_bicycle"] is True
            assert rj["engine"] == "sqlite_astar"
            assert rj["bicycle"]["distance_m"] == 110.0

            code_o, body_o = fetch("/api/obstacles?bbox=13.72,100.53,13.74,100.55&source=traffy&category=vendor_encroachment")
            assert code_o == 200
            oj = json.loads(body_o)
            assert oj["count"] == 1
            assert oj["obstacles"][0]["id"] == "t1"
        finally:
            app_server._MULTIMODAL_ROUTER.close()
            app_server._MULTIMODAL_ROUTER = orig_router
            app_server._OBSTACLES_SQLITE_PATH = orig_obs_path
            httpd.shutdown()
            httpd.server_close()


class TestBicycleAndObstacleRouting:
    """Verify bicycle routing separation, obstacle avoidance, and compact SQLite router."""

    def test_bicycle_subgraph_vs_wheelchair_subgraph_rules(self) -> None:
        from src.network.build_graph import build_bicycle_subgraph, build_wheelchair_subgraph

        net = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "cw_1",
                    "network_type": "cycleway",
                    "highway": "cycleway",
                    "accessible_status": "walkable",
                    "accessibility_evidence_class": "bicycle_shared_evidence",
                    "bicycle": "designated",
                    "width_m": 2.5,
                    "surface": "asphalt",
                    "geometry": LineString([(100.540, 13.730), (100.541, 13.730)]),
                },
                {
                    "feature_id": "stair_bike_1",
                    "network_type": "stairs",
                    "highway": "steps",
                    "accessible_status": "barrier_stairs",
                    "accessibility_evidence_class": "bicycle_shared_evidence",
                    "bicycle": "yes",
                    "ramp_bicycle": "yes",
                    "width_m": None,
                    "surface": "concrete",
                    "geometry": LineString([(100.541, 13.730), (100.542, 13.730)]),
                },
                {
                    "feature_id": "stair_unramped",
                    "network_type": "stairs",
                    "highway": "steps",
                    "accessible_status": "barrier_stairs",
                    "accessibility_evidence_class": "barrier_stairs",
                    "bicycle": "unknown",
                    "ramp_bicycle": "no",
                    "width_m": None,
                    "surface": "concrete",
                    "geometry": LineString([(100.542, 13.730), (100.543, 13.730)]),
                },
                {
                    "feature_id": "mw_1",
                    "network_type": "road_connector",
                    "highway": "motorway",
                    "accessible_status": "walkable",
                    "accessibility_evidence_class": "walkable_unverified",
                    "bicycle": "yes",
                    "width_m": 10.0,
                    "surface": "asphalt",
                    "geometry": LineString([(100.543, 13.730), (100.544, 13.730)]),
                },
                {
                    "feature_id": "sw_nobike",
                    "network_type": "sidewalk",
                    "highway": "footway",
                    "accessible_status": "walkable",
                    "accessibility_evidence_class": "verified_wheelchair",
                    "bicycle": "no",
                    "width_m": 2.2,
                    "surface": "concrete",
                    "geometry": LineString([(100.544, 13.730), (100.545, 13.730)]),
                },
            ],
            crs="EPSG:4326",
        )
        G = build_pedestrian_graph(net, snap_tolerance_m=2.0)
        G_wc = build_wheelchair_subgraph(G)
        G_bk = build_bicycle_subgraph(G)

        wc_ids = {d["feature_id"] for _, _, d in G_wc.edges(data=True)}
        bk_ids = {d["feature_id"] for _, _, d in G_bk.edges(data=True)}

        assert wc_ids == {"sw_nobike"}
        assert bk_ids == {"cw_1", "stair_bike_1"}

    def test_sqlite_router_obstacle_avoidance_and_turn_by_turn(self, tmp_path) -> None:
        import json
        import sqlite3

        from src.network.multimodal_router import (
            BangkokMultimodalRouter,
            load_places_index,
            query_obstacles_sqlite,
            search_places,
        )

        from pyproj import Transformer

        to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32647", always_xy=True)
        n1_x, n1_y = to_utm.transform(100.5400, 13.7300)
        n2_x, n2_y = to_utm.transform(100.5410, 13.7300)
        n3_x, n3_y = to_utm.transform(100.5405, 13.7305)

        db_path = tmp_path / "graph.sqlite"
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE nodes(id INTEGER PRIMARY KEY, lat REAL, lon REAL, x REAL, y REAL)")
        conn.execute(
            "CREATE TABLE edges(id INTEGER PRIMARY KEY, u INTEGER, v INTEGER, length_m REAL, name TEXT, "
            "highway TEXT, surface TEXT, width_m REAL, ev_class TEXT, wc_ok INTEGER, bike_ok INTEGER, "
            "amb_ok INTEGER, w_wc REAL, w_bike REAL, w_amb REAL, obs_sev REAL, obs_cats TEXT, "
            "is_stair INTEGER, is_road_conn INTEGER, coords_json TEXT)"
        )
        conn.executemany(
            "INSERT INTO nodes VALUES (?, ?, ?, ?, ?)",
            [
                (1, 13.7300, 100.5400, n1_x, n1_y),
                (2, 13.7300, 100.5410, n2_x, n2_y),
                (3, 13.7305, 100.5405, n3_x, n3_y),
            ],
        )
        conn.executemany(
            "INSERT INTO edges VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    1, 1, 2, 108.0, "Direct Blocked Soi", "sidewalk", "asphalt", 2.0, "verified_wheelchair",
                    1, 1, 1, 97.2, 108.0, 108.0, 0.95, "vendor_encroachment", 0, 0,
                    json.dumps([[13.7300, 100.5400], [13.7300, 100.5410]]),
                ),
                (
                    2, 1, 3, 77.0, "Clean Bypass Walk", "sidewalk", "concrete", 2.2, "verified_wheelchair",
                    1, 1, 1, 69.3, 77.0, 77.0, 0.0, "", 0, 0,
                    json.dumps([[13.7300, 100.5400], [13.7305, 100.5405]]),
                ),
                (
                    3, 3, 2, 77.0, "Clean Bypass Walk", "sidewalk", "concrete", 2.2, "verified_wheelchair",
                    1, 1, 1, 69.3, 77.0, 77.0, 0.0, "", 0, 0,
                    json.dumps([[13.7305, 100.5405], [13.7300, 100.5410]]),
                ),
            ],
        )
        conn.commit()
        conn.close()

        router = BangkokMultimodalRouter(sqlite_path=db_path)
        try:
            r_no_avoid = router.route((13.7300, 100.5400), (13.7300, 100.5410), mode="all", avoid_obstacles=False)
            assert r_no_avoid["engine"] == "sqlite_astar"
            assert r_no_avoid["wheelchair"]["distance_m"] == 108.0
            assert r_no_avoid["wheelchair"]["obstacle_exposure_count"] == 1

            r_avoid = router.route((13.7300, 100.5400), (13.7300, 100.5410), mode="all", avoid_obstacles=True)
            assert r_avoid["wheelchair"]["distance_m"] == 154.0
            assert r_avoid["wheelchair"]["obstacle_exposure_count"] == 0
            assert r_avoid["obstacles_avoided_count"] == 1
            assert r_avoid["wheelchair"]["estimated_duration_min"] > 0
            assert r_avoid["bicycle"]["estimated_duration_min"] > 0
            assert len(r_avoid["wheelchair"]["turn_by_turn"]) == 1
            assert r_avoid["wheelchair"]["turn_by_turn"][0]["street_name"] == "Clean Bypass Walk"
        finally:
            router.close()

        # Verify query_obstacles_sqlite sanitizes unsafe photo URLs
        obs_db = tmp_path / "obs.sqlite"
        oc = sqlite3.connect(obs_db)
        oc.execute(
            "CREATE TABLE obstacles(id TEXT PRIMARY KEY, source TEXT, category TEXT, district_name_en TEXT, "
            "state TEXT, timestamp TEXT, description TEXT, photo_url TEXT, lat REAL, lon REAL, severity REAL, is_open INTEGER)"
        )
        oc.executemany(
            "INSERT INTO obstacles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("o1", "cv", "damaged_or_uneven_pavement", "Bang Rak", "open", "2026-10-02", "Crack", "javascript:alert(1)", 13.73, 100.54, 0.7, 1),
                ("o2", "traffy", "flooding_or_drainage_hazard", "Sathon", "closed", "2026-10-03", "Drain", "https://safe.example/img.jpg", 13.73, 100.54, 0.5, 0),
            ],
        )
        oc.commit()
        oc.close()
        res_obs = query_obstacles_sqlite(obs_db, 13.72, 100.53, 13.74, 100.55)
        assert len(res_obs) == 2
        by_id = {x["id"]: x for x in res_obs}
        assert by_id["o1"]["photo_url"] == ""
        assert by_id["o2"]["photo_url"] == "https://safe.example/img.jpg"

        # Verify places loader + regex-safe search
        import gzip

        places_gz = tmp_path / "places.json.gz"
        with gzip.open(places_gz, "wt", encoding="utf-8") as fh:
            json.dump(
                [{"name": "Lumphini Park", "name_th": "สวนลุมพินี", "kind": "park", "district": "Pathum Wan", "lat": 13.73, "lon": 100.54}],
                fh,
            )
        loaded_places = load_places_index(places_gz)
        assert len(search_places(loaded_places, "ลุมพินี")) == 1
        assert len(search_places(loaded_places, "[")) == 0

    def test_spatial_inference_lift_returns_none_when_explicit_zero(self) -> None:
        from src.evaluation.metrics import compute_spatial_inference_lift

        roads = gpd.GeoDataFrame(
            [
                {
                    "highway": "primary",
                    "sidewalk_exists": "yes",
                    "sidewalk_evidence": "spatial_parallel_footway",
                    "geometry": LineString([(100.54, 13.73), (100.541, 13.73)]),
                },
                {
                    "highway": "residential",
                    "sidewalk_exists": "unknown",
                    "sidewalk_evidence": "insufficient_evidence",
                    "geometry": LineString([(100.541, 13.73), (100.542, 13.73)]),
                },
            ],
            crs="EPSG:4326",
        )
        lift = compute_spatial_inference_lift(roads)
        assert lift["explicit_osm_yes"] == 0
        assert lift["total_confirmed_yes"] == 1
        assert lift["coverage_lift_multiplier"] is None
        assert lift["arterial_coverage_lift_multiplier"] is None

        empty_lift = compute_spatial_inference_lift(gpd.GeoDataFrame())
        assert empty_lift["coverage_lift_multiplier"] == 1.0
        assert empty_lift["arterial_coverage_lift_multiplier"] == 1.0


class TestExplorerObstaclesAndBundleGuardrails:
    """Verify narrow category parity, open_only filtering, OSM deduplication, and bundle integrity."""

    def test_query_obstacles_narrow_parity_and_open_only(self, tmp_path) -> None:
        import sqlite3

        from src.network.multimodal_router import query_obstacles_sqlite, sample_obstacles_summary

        obs_db = tmp_path / "obs_parity.sqlite"
        conn = sqlite3.connect(obs_db)
        conn.execute(
            "CREATE TABLE obstacles(id TEXT PRIMARY KEY, source TEXT, category TEXT, district_name_en TEXT, "
            "state TEXT, timestamp TEXT, description TEXT, photo_url TEXT, lat REAL, lon REAL, severity REAL, is_open INTEGER)"
        )
        conn.executemany(
            "INSERT INTO obstacles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("n1", "osm", "narrow_sidewalk", "Pathum Wan", "mapped_barrier", "", "Narrow footpath", "", 13.73, 100.54, 0.85, 1),
                ("t_open", "traffy", "vendor_encroachment", "Pathum Wan", "open", "2026-10-01", "Open stall", "", 13.731, 100.541, 0.8, 1),
                ("t_closed", "traffy", "vendor_encroachment", "Bang Rak", "closed", "2026-09-01", "Resolved stall", "", 13.732, 100.542, 0.8, 0),
            ],
        )
        conn.commit()
        conn.close()

        narrow_res = query_obstacles_sqlite(obs_db, 13.7, 100.5, 13.8, 100.6, category="narrow_width")
        assert [r["id"] for r in narrow_res] == ["n1"]

        narrow_alias = query_obstacles_sqlite(obs_db, 13.7, 100.5, 13.8, 100.6, category="narrow_sidewalk")
        assert [r["id"] for r in narrow_alias] == ["n1"]

        open_res = query_obstacles_sqlite(obs_db, 13.7, 100.5, 13.8, 100.6, open_only=True)
        assert {r["id"] for r in open_res} == {"n1", "t_open"}

        # sample_obstacles_summary must NOT double-count GeoJSON stairs when SQLite already has source='osm'
        fake_stairs = gpd.GeoDataFrame(
            [{"feature_id": "s1", "name": "Stair", "ramp": "no", "wheelchair": "no", "geometry": LineString([(100.54, 13.73), (100.541, 13.73)])}],
            crs="EPSG:4326",
        )
        summary = sample_obstacles_summary(sqlite_path=obs_db, bangkok_layers={"stairs": fake_stairs}, limit=10)
        assert summary["source_counts"]["osm"] == 1
        assert summary["source_counts"]["total"] == 3

    def test_server_obstacles_open_only_and_no_osm_duplication(self, tmp_path) -> None:
        import json
        import socket
        import sqlite3
        import threading
        import urllib.error
        import urllib.request
        from functools import partial
        from http.server import ThreadingHTTPServer

        from app import server as app_server

        obs_db = tmp_path / "obs_api.sqlite"
        conn = sqlite3.connect(obs_db)
        conn.execute(
            "CREATE TABLE obstacles(id TEXT PRIMARY KEY, source TEXT, category TEXT, district_name_en TEXT, "
            "state TEXT, timestamp TEXT, description TEXT, photo_url TEXT, lat REAL, lon REAL, severity REAL, is_open INTEGER)"
        )
        conn.executemany(
            "INSERT INTO obstacles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("o_osm", "osm", "narrow_sidewalk", "Pathum Wan", "mapped_barrier", "", "Narrow", "", 13.73, 100.54, 0.85, 1),
                ("o_open", "traffy", "vendor_encroachment", "Pathum Wan", "open", "2026-10-01", "Open", "", 13.731, 100.541, 0.8, 1),
                ("o_closed", "traffy", "vendor_encroachment", "Pathum Wan", "closed", "2026-09-01", "Closed", "", 13.732, 100.542, 0.8, 0),
            ],
        )
        conn.commit()
        conn.close()

        orig_obs_path = app_server._OBSTACLES_SQLITE_PATH
        orig_osm_cache = app_server._OSM_BARRIERS_CACHE
        app_server._OBSTACLES_SQLITE_PATH = obs_db
        app_server._OSM_BARRIERS_CACHE = [
            {"id": "dup_stair", "source": "osm", "category": "unramped_stairs", "district_name_en": "Pathum Wan",
             "state": "mapped_barrier", "timestamp": "", "description": "Dup", "photo_url": "",
             "lat": 13.73, "lon": 100.54, "severity": 0.9, "is_open": True}
        ]

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        handler = partial(app_server.AccessibilityDashboardHandler, directory=str(app_server.APP_DIR))
        httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def fetch(path: str) -> tuple[int, bytes]:
            try:
                with opener.open(base + path, timeout=10) as resp:
                    return resp.status, resp.read()
            except urllib.error.HTTPError as err:
                return err.code, err.read()

        try:
            assert fetch("/api/obstacles?bbox=13.72,100.53,13.74,100.55&open_only=maybe")[0] == 400
            code, body = fetch("/api/obstacles?bbox=13.72,100.53,13.74,100.55&open_only=1")
            assert code == 200
            data = json.loads(body)
            ids = {x["id"] for x in data["obstacles"]}
            assert ids == {"o_osm", "o_open"}
            assert "dup_stair" not in ids
            assert data["source_counts"]["osm"] == 1
        finally:
            app_server._OBSTACLES_SQLITE_PATH = orig_obs_path
            app_server._OSM_BARRIERS_CACHE = orig_osm_cache
            httpd.shutdown()
            httpd.server_close()

    def test_rebuilt_dashboard_html_has_no_unreplaced_tokens_or_stale_copy(self) -> None:
        import re
        from pathlib import Path

        html_path = Path(__file__).resolve().parent.parent / "app/bangkok_accessibility_dashboard.html"
        assert html_path.is_file()
        html = html_path.read_text(encoding="utf-8")
        tokens = re.findall(r"__[A-Z0-9_]+__", html)
        assert not tokens, f"Found unreplaced template tokens: {tokens[:5]}"
        for stale in ("Only 1.3%", "Nong Chok is lowest at 33", "Awaiting sync"):
            assert stale not in html, f"Found stale contradictory string in HTML: {stale}"
        assert "NARROW_BARRIERS_GEOJSON" in html
        assert "Bangkok Sidewalk Accessibility Explorer" in html
