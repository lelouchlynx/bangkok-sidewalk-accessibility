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
        import json
        import re
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent
        html_path = root / "app/bangkok_accessibility_dashboard.html"
        app_js_path = root / "app/web/app.js"
        styles_css_path = root / "app/web/styles.css"
        obs_js_path = root / "app/data/obstacles_summary.js"

        assert html_path.is_file()
        html = html_path.read_text(encoding="utf-8")
        tokens = re.findall(r"__[A-Z0-9_]+__", html)
        assert not tokens, f"Found unreplaced template tokens: {tokens[:5]}"
        for stale in ("Only 1.3%", "Nong Chok is lowest at 33", "Awaiting sync"):
            assert stale not in html, f"Found stale contradictory string in HTML: {stale}"
        assert "NARROW_BARRIERS_GEOJSON" in html
        assert "Bangkok Sidewalk Accessibility Explorer" in html

        # Freshness vs source web assets
        assert app_js_path.read_text(encoding="utf-8") in html
        assert styles_css_path.read_text(encoding="utf-8") in html

        # Non-null embedded scientific payloads
        for const_name in ("VALIDATION_METRICS", "CV_METRICS", "TRAFFY_SUMMARY"):
            m = re.search(rf"const {const_name} = ([^\n;]+);", html)
            assert m is not None, f"Missing const {const_name}"
            assert m.group(1).strip() != "null", f"{const_name} must not be null in rebuilt HTML"

        # obstacles_summary.js license header + balanced Traffy/OSM/CV + clean districts + no traffy_after open
        raw_obs = obs_js_path.read_text(encoding="utf-8")
        assert "ODbL 1.0" in raw_obs.splitlines()[0]
        assert "CC-BY-SA-4.0" in raw_obs.splitlines()[0]
        body = "\n".join(ln for ln in raw_obs.splitlines() if not ln.lstrip().startswith("//")).strip()
        prefix = "window.__OBSTACLES_SUMMARY ="
        assert body.startswith(prefix)
        payload = json.loads(body[len(prefix):].strip().rstrip(";"))
        items = payload.get("obstacles") or []
        assert len(items) > 0
        t_open = [x for x in items if x.get("source") == "traffy" and x.get("is_open") is True]
        t_closed = [x for x in items if x.get("source") == "traffy" and x.get("is_open") is False]
        osm_items = [x for x in items if x.get("source") == "osm"]
        cv_items = [x for x in items if x.get("source") == "cv"]
        assert len(t_open) > 0 and len(t_closed) > 0
        assert len(osm_items) > 0 and len(cv_items) > 0
        assert all(str(x.get("district_name_en") or "").strip().lower() not in ("", "unknown", "bangkok") for x in items)
        for x in cv_items:
            blob = " ".join(str(x.get(k) or "") for k in ("id", "state", "description", "photo_url")).lower()
            assert not ("traffy_after" in blob and x.get("is_open") is True), f"Open traffy_after CV item: {x.get('id')}"


class TestPipelineAndWebHardeningGuardrails:
    """Regression guardrails for Orders 2 & 7: pipeline safety, server hardening, and web a11y/security."""

    def test_pipeline_force_overpass_guard_and_metadata_preservation(self, tmp_path) -> None:
        import os
        import time
        from pathlib import Path

        import pandas as pd
        import pytest
        from shapely.geometry import Polygon

        from scripts import run_bangkok_pipeline as pipe

        raw_dir = tmp_path / "raw_bkk"
        raw_dir.mkdir(parents=True)

        # Case 1: bangkok_multimodal_graph.sqlite exists -> refuse unless force_overpass=True
        net_dir = tmp_path / "data/processed/network"
        net_dir.mkdir(parents=True)
        sqlite_graph = net_dir / "bangkok_multimodal_graph.sqlite"
        sqlite_graph.write_bytes(b"sqlite")

        with pytest.raises(RuntimeError, match="Refusing to run Overpass ingestion"):
            pipe._check_richer_geofabrik_guard(tmp_path, None, raw_dir, force_overpass=False)
        pipe._check_richer_geofabrik_guard(tmp_path, None, raw_dir, force_overpass=True)

        # Case 2: results.csv > 50k roads without sqlite -> refuse unless force_overpass=True
        sqlite_graph.unlink()
        rich_df = pd.DataFrame([
            {
                "district_name_en": "Pathum Wan",
                "road_segments": 60_000,
                "road_length_km": 420.0,
                "road_sidewalk_yes": 5000,
                "road_sidewalk_no": 1000,
                "road_sidewalk_unknown": 54_000,
                "road_cycleway_segments": 50,
                "arterial_road_segments": 2000,
                "arterial_road_length_km": 80.0,
                "arterial_sidewalk_yes": 600,
                "arterial_sidewalk_no": 100,
                "arterial_sidewalk_unknown": 1300,
            }
        ])
        with pytest.raises(RuntimeError, match="50,000"):
            pipe._check_richer_geofabrik_guard(tmp_path, rich_df, raw_dir, force_overpass=False)
        pipe._check_richer_geofabrik_guard(tmp_path, rich_df, raw_dir, force_overpass=True)

        # Case 3: preserve road columns onto subset GeoDataFrame
        poly = Polygon([(100.53, 13.72), (100.55, 13.72), (100.55, 13.74), (100.53, 13.74)])
        subset = gpd.GeoDataFrame(
            [{
                "district_name_en": "Pathum Wan",
                "area_km2": 8.0,
                "footway_segments": 100,
                "footway_length_km": 20.0,
                "cycleway_length_km": 0.0,
                "crossing_count": 10,
                "signalized_crossings": 5,
                "marked_crossings": 8,
                "curb_lowered_crossings": 4,
                "tactile_crossings": 2,
                "stair_segments": 3,
                "ramped_stairs": 1,
                "verified_wheelchair_segments": 5,
                "verified_wheelchair_km": 1.0,
                "width_measured_segments": 10,
                "width_compliant_segments": 8,
                "bicycle_shared_segments": 2,
                "bicycle_shared_km": 0.5,
                "road_segments": 1200,
                "road_length_km": 12.0,
                "road_sidewalk_yes": 10,
                "road_sidewalk_no": 2,
                "road_sidewalk_unknown": 1188,
                "road_cycleway_segments": 1,
                "arterial_road_segments": 50,
                "arterial_road_length_km": 5.0,
                "arterial_sidewalk_yes": 2,
                "arterial_sidewalk_no": 1,
                "arterial_sidewalk_unknown": 47,
                "geometry": poly,
            }],
            crs="EPSG:4326",
        )
        preserved = pipe._apply_preserved_road_columns(subset, rich_df)
        assert int(preserved.loc[0, "road_segments"]) == 60_000
        assert float(preserved.loc[0, "road_length_km"]) == pytest.approx(420.0)
        assert int(preserved.loc[0, "arterial_sidewalk_yes"]) == 600
        assert float(preserved.loc[0, "arterial_sidewalk_yes_ratio"]) == pytest.approx(600 / 2000, abs=1e-3)
        assert float(preserved.loc[0, "footway_to_road_length_ratio"]) == pytest.approx(20.0 / 420.0, abs=1e-3)

        # Case 4: preserve validation audit metadata without overwriting newly computed keys
        merged_meta = pipe._preserve_validation_audit_metadata(
            {"status": "evaluated", "n_labeled": 180},
            {
                "status": "old_status",
                "auditor_method": "vlm_visual_audit",
                "street_level_verified_count": 128,
                "aerial_only_count": 52,
                "ground_truth_accessible_counts": {"yes": 10},
                "visible_barriers_counts": {"poles": 5},
                "unrelated_stale_key": "drop_me",
            },
        )
        assert merged_meta["status"] == "evaluated"
        assert merged_meta["auditor_method"] == "vlm_visual_audit"
        assert merged_meta["street_level_verified_count"] == 128
        assert merged_meta["aerial_only_count"] == 52
        assert merged_meta["ground_truth_accessible_counts"] == {"yes": 10}
        assert merged_meta["visible_barriers_counts"] == {"poles": 5}
        assert "unrelated_stale_key" not in merged_meta

        # Case 5: pipeline script wires --force-overpass and include_bicycle=True for both OD suites
        src_text = Path(pipe.__file__).read_text(encoding="utf-8")
        assert '"--force-overpass"' in src_text
        assert src_text.count("include_bicycle=True") >= 2

        # Touch raw file mtime check doesn't throw when older raw JSON exists
        raw_json = raw_dir / "bangkok_roads_sidewalk_raw.json"
        raw_json.write_text("{}", encoding="utf-8")
        old_ts = time.time() - 3600
        os.utime(raw_json, (old_ts, old_ts))
        with pytest.raises(RuntimeError):
            pipe._check_richer_geofabrik_guard(tmp_path, rich_df, raw_dir, force_overpass=False)

    def test_server_host_validation_route_guards_and_districts_cache(self, tmp_path) -> None:
        import http.client
        import json
        import os
        import socket
        import threading
        import time
        from functools import partial
        from http.server import ThreadingHTTPServer

        from app import server as app_server

        # _extract_host_without_port handles IPv4, localhost, and bracketed IPv6
        assert app_server._extract_host_without_port("127.0.0.1:8080") == "127.0.0.1"
        assert app_server._extract_host_without_port("LOCALHOST:8000") == "localhost"
        assert app_server._extract_host_without_port("[::1]:8080") == "::1"
        assert app_server._extract_host_without_port("[::1") == ""

        # mtime+size cache returns same object when unchanged, reloads when updated
        csv_path = tmp_path / "results.csv"
        csv_path.write_text("district_name_en,name\nPathum Wan,ปทุมวัน\n", encoding="utf-8")
        orig_cache = app_server._DISTRICTS_CACHE
        app_server._DISTRICTS_CACHE = None
        try:
            df1 = app_server._get_districts_df_cached(csv_path)
            df2 = app_server._get_districts_df_cached(csv_path)
            assert df1 is df2
            csv_path.write_text("district_name_en,name\nPathum Wan,ปทุมวัน\nBang Rak,บางรัก\n", encoding="utf-8")
            future = time.time() + 5
            os.utime(csv_path, (future, future))
            df3 = app_server._get_districts_df_cached(csv_path)
            assert len(df3) == 2
            assert df3 is not df1
        finally:
            app_server._DISTRICTS_CACHE = orig_cache

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        handler = partial(app_server.AccessibilityDashboardHandler, directory=str(app_server.APP_DIR))
        httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()

        def request_with_host(path: str, host: str) -> tuple[int, bytes]:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            try:
                conn.request("GET", path, headers={"Host": host})
                resp = conn.getresponse()
                return resp.status, resp.read()
            finally:
                conn.close()

        try:
            # DNS rebinding Host rejected on loopback
            code_evil, _ = request_with_host("/api/health", "evil.example.com")
            assert code_evil == 403

            code_ok, _ = request_with_host("/api/health", f"127.0.0.1:{port}")
            assert code_ok == 200
            code_lh, _ = request_with_host("/api/health", f"localhost:{port}")
            assert code_lh == 200

            # > 60 km route rejected with 400
            # (13.35, 100.15) to (14.15, 101.05) is ~131 km straight-line
            code_far, body_far = request_with_host(
                "/api/route?orig=13.35,100.15&dest=14.15,101.05&mode=wheelchair",
                f"127.0.0.1:{port}",
            )
            assert code_far == 400
            assert "60 km" in json.loads(body_far)["error"]

            # Exhausted _ROUTE_SEMAPHORE returns 429
            assert app_server._ROUTE_SEMAPHORE.acquire(blocking=False)
            assert app_server._ROUTE_SEMAPHORE.acquire(blocking=False)
            try:
                code_busy, body_busy = request_with_host(
                    "/api/route?orig=13.736,100.534&dest=13.738,100.536&mode=wheelchair",
                    f"127.0.0.1:{port}",
                )
                assert code_busy == 429
                assert "busy" in json.loads(body_busy)["error"].lower()
            finally:
                app_server._ROUTE_SEMAPHORE.release()
                app_server._ROUTE_SEMAPHORE.release()
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_web_source_sri_csp_a11y_and_license_headers(self) -> None:
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent
        index_html = (root / "app/web/index.html").read_text(encoding="utf-8")
        app_js = (root / "app/web/app.js").read_text(encoding="utf-8")
        build_py = (root / "app/build_dashboard.py").read_text(encoding="utf-8")

        # SRI + crossorigin on Leaflet 1.9.4 CSS and JS
        assert 'leaflet@1.9.4/dist/leaflet.css" integrity="sha256-' in index_html
        assert 'leaflet@1.9.4/dist/leaflet.js" integrity="sha256-' in index_html
        assert index_html.count('crossorigin=""') >= 2

        # CSP meta tag & CC-BY-SA 4.0 attribution
        assert 'http-equiv="Content-Security-Policy"' in index_html
        assert "default-src 'self'" in index_html
        assert "CC-BY-SA 4.0" in index_html

        # Combobox ARIA & keyboard map-center buttons
        for input_id in ("navOriginInput", "navDestInput"):
            assert f'id="{input_id}"' in index_html
        assert index_html.count('role="combobox"') >= 2
        assert index_html.count('aria-autocomplete="list"') >= 2
        assert 'id="btnCenterOrigin"' in index_html
        assert 'id="btnCenterDest"' in index_html

        # JS health probe, popups, combobox keys, center listeners
        assert '.endsWith(".github.io")' in app_js
        assert "AbortController" in app_js
        assert ".bindPopup(ambHtml)" in app_js
        assert ".bindPopup(wcHtml)" in app_js
        assert "aria-activedescendant" in app_js
        for key in ("ArrowDown", "ArrowUp", "Enter", "Escape"):
            assert key in app_js
        assert 'getElementById("btnCenterOrigin")' in app_js
        assert 'getElementById("btnCenterDest")' in app_js

        # License header in build_dashboard.py
        assert "ODbL 1.0" in build_py
        assert "CC-BY-SA-4.0" in build_py


class TestCVFusionValidationAndScoringGuardrails:
    """Regression guardrails for Orders 4 & 6: CV gating, validation splits, unique Traffy, LCC, and scoring."""

    def test_cv_fusion_blocks_obstacles_traffy_and_obeys_300m_guardrail(self) -> None:
        from src.accessibility.rules import apply_rules_to_footways, evaluate_segment_accessibility_rule
        from src.computer_vision.fusion import _apply_real_cv_detections_to_footways

        # Five 500 m footways so a single curb ramp point triggers the 300 m locality guardrail
        def make_fw(fid: str, y: float, traffy_open: int = 0) -> dict:
            return {
                "feature_id": fid,
                "target_type": "sidewalk",
                "surface": "concrete",
                "width_m": None,
                "width_status": "unknown",
                "wheelchair": "unknown",
                "kerb": "unknown",
                "has_curb_ramp": False,
                "curb_ramp_node_count": 0,
                "traffy_open_count": traffy_open,
                "wheelchair_evidence_source": "osm_explicit",
                "accessibility_evidence_class": "walkable_unverified",
                "geometry": LineString([(100.530, y), (100.5346, y)]),  # ~500 m
            }

        fw = gpd.GeoDataFrame(
            [
                make_fw("fw_obs_cnt", 13.7300),
                make_fw("fw_blocked_flag", 13.7310),
                make_fw("fw_low_pass", 13.7320),
                make_fw("fw_open_traffy", 13.7330, traffy_open=2),
                make_fw("fw_clean_long", 13.7340),
            ],
            crs="EPSG:4326",
        )
        cv = gpd.GeoDataFrame(
            [
                {"has_curb_ramp": True, "estimated_width_m": 2.2, "obstacle_count": 1, "blocked_walkway": False, "passable_prob": 0.9, "geometry": Point(100.532, 13.7300)},
                {"has_curb_ramp": True, "estimated_width_m": 2.2, "obstacle_count": 0, "blocked_walkway": True, "passable_prob": 0.9, "geometry": Point(100.532, 13.7310)},
                {"has_curb_ramp": True, "estimated_width_m": 2.2, "obstacle_count": 0, "blocked_walkway": False, "passable_prob": 0.35, "geometry": Point(100.532, 13.7320)},
                {"has_curb_ramp": True, "estimated_width_m": 2.2, "obstacle_count": 0, "blocked_walkway": False, "passable_prob": 0.95, "geometry": Point(100.532, 13.7330)},
                {"has_curb_ramp": True, "estimated_width_m": None, "obstacle_count": 0, "blocked_walkway": False, "passable_prob": 0.95, "geometry": Point(100.532, 13.7340)},
            ],
            crs="EPSG:4326",
        )

        fused = _apply_real_cv_detections_to_footways(fw, cv, snap_tolerance_m=15.0).set_index("feature_id")
        for blocked_id in ("fw_obs_cnt", "fw_blocked_flag", "fw_low_pass"):
            assert bool(fused.loc[blocked_id, "cv_verified"]) is True
            assert bool(fused.loc[blocked_id, "cv_obstacle_blocked"]) is True
            assert bool(fused.loc[blocked_id, "cv_curb_ramp"]) is False
            assert pd.isna(fused.loc[blocked_id, "width_m"])

        # Open Traffy blocks positive CV curb ramp & wide width promotion
        assert bool(fused.loc["fw_open_traffy", "cv_verified"]) is True
        assert bool(fused.loc["fw_open_traffy", "cv_curb_ramp"]) is False
        assert pd.isna(fused.loc["fw_open_traffy", "width_m"])

        # Clean CV curb ramp NEVER overwrites kerb='lowered' or OSM has_curb_ramp; increments node count
        assert bool(fused.loc["fw_clean_long", "cv_curb_ramp"]) is True
        assert bool(fused.loc["fw_clean_long", "has_curb_ramp"]) is False
        assert fused.loc["fw_clean_long", "kerb"] == "unknown"
        assert int(fused.loc["fw_clean_long", "curb_ramp_node_count"]) == 1

        # 500 m segment with 1 CV curb ramp point must NOT be promoted (300 m locality guardrail!)
        ruled = apply_rules_to_footways(fused.reset_index()).set_index("feature_id")
        assert ruled.loc["fw_clean_long", "accessibility_tier"] != "verified_accessible"

        # Explicit rule check: CV-only evidence blocked when traffy_open_count > 0 or cv_obstacle_blocked
        cv_blocked = evaluate_segment_accessibility_rule({
            "target_type": "sidewalk",
            "surface": "concrete",
            "width_m": 2.0,
            "width_status": "cv_measured",
            "wheelchair_evidence_source": "cv_detection",
            "traffy_open_count": 1,
            "cv_obstacle_blocked": False,
        })
        assert cv_blocked["accessibility_tier"] != "verified_accessible"
        assert cv_blocked["tier_reason"] == "cv_blocked_by_active_obstacle"

        # OSM explicit evidence must NEVER be downgraded by cv_obstacle_blocked or traffy_open_count
        osm_exp = evaluate_segment_accessibility_rule({
            "target_type": "sidewalk",
            "wheelchair": "yes",
            "wheelchair_evidence_source": "osm_explicit",
            "traffy_open_count": 3,
            "cv_obstacle_blocked": True,
        })
        assert osm_exp["accessibility_tier"] == "verified_accessible"

    def test_validation_excludes_unknown_road_preds_and_splits_imagery(self) -> None:
        from src.evaluation.validation import compute_validation_metrics

        df = pd.DataFrame([
            # Road rows: 1 unknown (must be excluded from negatives), 1 street-level yes/yes, 1 aerial no/no
            {
                "sample_domain": "road_sidewalk_inference",
                "feature_id": "r_unk",
                "confidence_stratum": "low",
                "predicted_sidewalk_exists": "unknown",
                "ground_truth_sidewalk_exists": "yes",
                "auditor_notes": "[mapillary:1] clearly has sidewalk",
            },
            {
                "sample_domain": "road_sidewalk_inference",
                "feature_id": "r_street_tp",
                "confidence_stratum": "high",
                "predicted_sidewalk_exists": "yes",
                "ground_truth_sidewalk_exists": "yes",
                "auditor_notes": "[kartaview:2] sidewalk verified",
            },
            {
                "sample_domain": "road_sidewalk_inference",
                "feature_id": "r_aerial_tn",
                "confidence_stratum": "medium",
                "predicted_sidewalk_exists": "no",
                "ground_truth_sidewalk_exists": "no",
                "auditor_notes": "aerial z19 crop only",
            },
            # Footway rows: 1 street-level FP, 1 aerial TN
            {
                "sample_domain": "footway_accessibility",
                "feature_id": "f_street_fp",
                "confidence_stratum": "high",
                "predicted_accessibility_class": "verified_wheelchair",
                "ground_truth_accessible": "no",
                "auditor_notes": "[traffy:9] vendor blocks path",
            },
            {
                "sample_domain": "footway_accessibility",
                "feature_id": "f_aerial_tn",
                "confidence_stratum": "low",
                "predicted_accessibility_class": "walkable_unverified",
                "ground_truth_accessible": "no",
                "auditor_notes": "aerial z19 crop only",
            },
        ])

        metrics = compute_validation_metrics(df)
        rd = metrics["road_sidewalk_inference"]
        assert rd["n_predicted_unknown"] == 1
        assert rd["n_labeled"] == 2
        assert rd["tp"] == 1
        assert rd["tn"] == 1
        assert rd["fn"] == 0

        assert metrics["street_level_only"]["n_rows"] == 3
        assert metrics["aerial_only"]["n_rows"] == 2
        assert "high" in metrics["footway_by_confidence_stratum"]
        assert "by_confidence_stratum" in metrics
        assert isinstance(metrics.get("interpretation_note"), str) and len(metrics["interpretation_note"]) > 20

    def test_aggregate_unique_traffy_lcc_and_scoring_decoupling(self) -> None:
        from shapely.geometry import Polygon

        from src.accessibility.aggregate import aggregate_by_district
        from src.accessibility.score import compute_district_accessibility_scores

        poly = Polygon([(100.53, 13.72), (100.55, 13.72), (100.55, 13.74), (100.53, 13.74)])
        districts = gpd.GeoDataFrame(
            [{"osm_id": 1, "name": "เขตทดสอบ", "name_en": "Test Dist", "district_name_en": "Test Dist", "geometry": poly}],
            crs="EPSG:4326",
        )
        # Two connected wheelchair footways (~550 m each = ~1.1 km) + one disconnected cycleway
        footways = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "fw_a",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "width_m": 2.0,
                    "width_status": "measured",
                    "wheelchair": "yes",
                    "traffy_obstacle_count": 2,
                    "traffy_open_count": 2,
                    "accessibility_evidence_class": "verified_wheelchair",
                    "geometry": LineString([(100.535, 13.730), (100.540, 13.730)]),
                },
                {
                    "feature_id": "fw_b",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "width_m": 2.0,
                    "width_status": "measured",
                    "wheelchair": "yes",
                    "traffy_obstacle_count": 2,
                    "traffy_open_count": 2,
                    "accessibility_evidence_class": "verified_wheelchair",
                    "geometry": LineString([(100.540, 13.730), (100.545, 13.730)]),
                },
                {
                    "feature_id": "fw_iso_bar",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "width_m": 1.0,
                    "width_status": "measured",
                    "wheelchair": "no",
                    "traffy_obstacle_count": 0,
                    "traffy_open_count": 0,
                    "accessibility_evidence_class": "confirmed_barrier",
                    "geometry": LineString([(100.535, 13.735), (100.537, 13.735)]),
                },
                {
                    "feature_id": "cw_1",
                    "target_type": "cycleway",
                    "surface": "asphalt",
                    "width_m": 2.5,
                    "width_status": "measured",
                    "wheelchair": "unknown",
                    "accessibility_evidence_class": "bicycle_or_shared_support",
                    "geometry": LineString([(100.532, 13.725), (100.548, 13.725)]),
                },
            ],
            crs="EPSG:4326",
        )
        # 1 unique open Traffy ticket (even though footways claim 2+2=4 snapped hits!), 1 closed, 1 OSM, 1 CV
        traffy_obs = gpd.GeoDataFrame(
            [
                {"id": "t_open_1", "source": "traffy", "is_open": 1, "geometry": Point(100.540, 13.730)},
                {"id": "t_closed_1", "source": "traffy", "is_open": 0, "geometry": Point(100.541, 13.730)},
                {"id": "osm_1", "source": "osm", "is_open": 1, "geometry": Point(100.542, 13.730)},
                {"id": "cv_1", "source": "cv", "is_open": 1, "geometry": Point(100.543, 13.730)},
            ],
            crs="EPSG:4326",
        )
        roads = gpd.GeoDataFrame(
            [
                {"feature_id": "rd_1", "highway": "primary", "sidewalk": "unknown", "geometry": LineString([(100.533, 13.728), (100.547, 13.728)])},
                {"feature_id": "rd_2", "highway": "primary", "sidewalk": "yes", "geometry": LineString([(100.533, 13.732), (100.547, 13.732)])},
            ],
            crs="EPSG:4326",
        )
        empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
        agg = aggregate_by_district({
            "districts": districts,
            "footways": footways,
            "crossings": empty,
            "stairs": empty,
            "barriers": empty,
            "roads": roads,
            "traffy_obstacles": traffy_obs,
        })
        assert int(agg.loc[0, "traffy_open_unique_count"]) == 1
        assert 0.5 < float(agg.loc[0, "wheelchair_lcc_ratio"]) < 1.0
        assert float(agg.loc[0, "pedestrian_lcc_ratio"]) >= float(agg.loc[0, "wheelchair_lcc_ratio"])

        scored = compute_district_accessibility_scores(agg)
        # Bayesian-shrunk known arterial ratio: (1 + 2.5) / (1 + 0 + 5) = 0.5833 -> must NOT crush unknown to 0!
        assert float(scored.loc[0, "subscore_coverage"]) > 45.0

        # Open Traffy reduces subscore_barrier_free vs zero open Traffy
        agg_no_traffy = agg.copy()
        agg_no_traffy["traffy_open_unique_count"] = 0
        agg_no_traffy["traffy_open_count"] = 0
        scored_no_traffy = compute_district_accessibility_scores(agg_no_traffy)
        assert float(scored.loc[0, "subscore_barrier_free"]) < float(scored_no_traffy.loc[0, "subscore_barrier_free"])

        # Fallback continuity works when wheelchair_lcc_ratio is absent
        agg_no_lcc = agg.drop(columns=["wheelchair_lcc_ratio"])
        scored_no_lcc = compute_district_accessibility_scores(agg_no_lcc)
        assert float(scored_no_lcc.loc[0, "subscore_continuity"]) > 0.0

        # Strict 0% bicycle contamination check on wheelchair_accessibility_score
        agg_bike_boost = agg.copy()
        agg_bike_boost["bicycle_shared_segments"] = 999
        agg_bike_boost["bicycle_shared_km"] = 50.0
        agg_bike_boost["cycleway_length_km"] = 50.0
        agg_bike_boost["road_cycleway_segments"] = 500
        scored_bike = compute_district_accessibility_scores(agg_bike_boost)
        assert float(scored_bike.loc[0, "wheelchair_accessibility_score"]) == float(
            scored.loc[0, "wheelchair_accessibility_score"]
        )

    def test_blocked_cv_detection_preserves_narrow_barrier_width(self) -> None:
        import pytest

        from src.accessibility.rules import apply_rules_to_footways
        from src.computer_vision.fusion import _apply_real_cv_detections_to_footways

        def make_fw(fid: str, y: float, traffy_open: int = 0) -> dict:
            return {
                "feature_id": fid,
                "target_type": "sidewalk",
                "surface": "concrete",
                "width_m": None,
                "width_status": "unknown",
                "wheelchair": "unknown",
                "kerb": "unknown",
                "has_curb_ramp": False,
                "curb_ramp_node_count": 0,
                "traffy_open_count": traffy_open,
                "wheelchair_evidence_source": "osm_explicit",
                "accessibility_evidence_class": "walkable_unverified",
                "geometry": LineString([(100.530, y), (100.531, y)]),
            }

        fw = gpd.GeoDataFrame(
            [
                make_fw("fw_blk_obs_narrow", 13.7300),
                make_fw("fw_blk_flag_narrow", 13.7310),
                make_fw("fw_blk_pass_narrow", 13.7320),
                make_fw("fw_traffy_narrow", 13.7330, traffy_open=2),
                make_fw("fw_blk_wide", 13.7340),
            ],
            crs="EPSG:4326",
        )
        cv = gpd.GeoDataFrame(
            [
                {"has_curb_ramp": True, "estimated_width_m": 0.8, "obstacle_count": 1, "blocked_walkway": False, "passable_prob": 0.9, "geometry": Point(100.5305, 13.7300)},
                {"has_curb_ramp": True, "estimated_width_m": 0.8, "obstacle_count": 0, "blocked_walkway": True, "passable_prob": 0.9, "geometry": Point(100.5305, 13.7310)},
                {"has_curb_ramp": True, "estimated_width_m": 0.8, "obstacle_count": 0, "blocked_walkway": False, "passable_prob": 0.3, "geometry": Point(100.5305, 13.7320)},
                {"has_curb_ramp": True, "estimated_width_m": 0.8, "obstacle_count": 0, "blocked_walkway": False, "passable_prob": 0.95, "geometry": Point(100.5305, 13.7330)},
                {"has_curb_ramp": True, "estimated_width_m": 2.2, "obstacle_count": 1, "blocked_walkway": False, "passable_prob": 0.9, "geometry": Point(100.5305, 13.7340)},
            ],
            crs="EPSG:4326",
        )

        fused = _apply_real_cv_detections_to_footways(fw, cv, snap_tolerance_m=15.0)
        ruled = apply_rules_to_footways(fused).set_index("feature_id")

        for nid in ("fw_blk_obs_narrow", "fw_blk_flag_narrow", "fw_blk_pass_narrow", "fw_traffy_narrow"):
            assert float(ruled.loc[nid, "width_m"]) == pytest.approx(0.8)
            assert ruled.loc[nid, "width_status"] == "cv_measured"
            assert ruled.loc[nid, "accessibility_tier"] == "confirmed_barrier"
            assert ruled.loc[nid, "tier_reason"] == "width_below_1_50m_regulation"
            assert ruled.loc[nid, "accessibility_evidence_class"] == "inaccessible"
            assert bool(ruled.loc[nid, "cv_curb_ramp"]) is False

        assert bool(ruled.loc["fw_blk_wide", "cv_obstacle_blocked"]) is True
        assert pd.isna(ruled.loc["fw_blk_wide", "width_m"])
        assert ruled.loc["fw_blk_wide", "accessibility_evidence_class"] != "verified_wheelchair"

    def test_pedestrian_mall_living_street_labeled_inferred_not_osm_explicit(self) -> None:
        from src.accessibility.rules import apply_rules_to_footways

        fw = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "ped_mall_unk",
                    "target_type": "pedestrian_mall",
                    "surface": "paving_stones",
                    "wheelchair": "unknown",
                    "width_m": None,
                    "width_status": "unknown",
                    "has_curb_ramp": False,
                    "kerb": "unknown",
                    "geometry": LineString([(100.530, 13.730), (100.531, 13.730)]),
                },
                {
                    "feature_id": "living_unk",
                    "target_type": "living_street",
                    "surface": "asphalt",
                    "wheelchair": "unknown",
                    "width_m": None,
                    "width_status": "unknown",
                    "has_curb_ramp": False,
                    "kerb": "unknown",
                    "geometry": LineString([(100.530, 13.731), (100.531, 13.731)]),
                },
                {
                    "feature_id": "exp_wc_yes",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "wheelchair": "yes",
                    "width_m": None,
                    "width_status": "unknown",
                    "has_curb_ramp": False,
                    "kerb": "unknown",
                    "geometry": LineString([(100.530, 13.732), (100.531, 13.732)]),
                },
            ],
            crs="EPSG:4326",
        )
        ruled = apply_rules_to_footways(fw).set_index("feature_id")
        for inf_id in ("ped_mall_unk", "living_unk"):
            assert ruled.loc[inf_id, "accessibility_evidence_class"] == "verified_wheelchair"
            assert ruled.loc[inf_id, "wheelchair_evidence_source"] == "osm_inferred_pedestrian_street"
        assert ruled.loc["exp_wc_yes", "accessibility_evidence_class"] == "verified_wheelchair"
        assert ruled.loc["exp_wc_yes", "wheelchair_evidence_source"] == "osm_explicit"


class TestObstaclesAndRoutingHardeningGuardrails:
    """Regression guardrails for Orders 1, 4 (SQLite filter), and 5: obstacle quotas, Traffy filter, and routing."""

    def test_sample_obstacles_balanced_quotas_and_traffy_after_normalization(self, tmp_path) -> None:
        import sqlite3

        from src.network.multimodal_router import (
            _is_traffy_after_cv_row,
            query_obstacles_sqlite,
            sample_obstacles_summary,
        )

        assert _is_traffy_after_cv_row("cv_1", "cv", "detected", "CV detected (traffy_after): clear", "") is True
        assert _is_traffy_after_cv_row("cv_2", "cv", "detected", "CV detected: vendor stall", "") is False

        obs_db = tmp_path / "obs_balance.sqlite"
        conn = sqlite3.connect(obs_db)
        conn.execute(
            "CREATE TABLE obstacles(id TEXT PRIMARY KEY, source TEXT, category TEXT, district_name_en TEXT, "
            "state TEXT, timestamp TEXT, description TEXT, photo_url TEXT, lat REAL, lon REAL, severity REAL, is_open INTEGER)"
        )
        rows = []
        districts = ["Pathum Wan", "Bang Rak", "Khlong Toei", "Ratchathewi", "unknown", "bangkok"]
        for i in range(60):
            d = districts[i % len(districts)]
            rows.append((f"to_{i}", "traffy", "vendor_encroachment", d, "open", f"2026-10-{(i%28)+1:02d}", "Open stall", "", 13.73 + i*1e-4, 100.54, 0.85, 1))
        for i in range(40):
            d = districts[i % len(districts)]
            rows.append((f"tc_{i}", "traffy", "vendor_encroachment", d, "closed", f"2026-09-{(i%28)+1:02d}", "Closed stall", "", 13.74 + i*1e-4, 100.54, 0.38, 0))
        for i in range(30):
            d = districts[i % len(districts)]
            rows.append((f"osm_{i}", "osm", "unramped_stairs", d, "mapped_barrier", "", "Stairs", "", 13.75 + i*1e-4, 100.54, 0.90, 1))
        for i in range(25):
            d = districts[i % len(districts)]
            rows.append((f"cv_ok_{i}", "cv", "damaged_or_uneven_pavement", d, "detected", "2026-10-10", "CV detected: crack", "", 13.76 + i*1e-4, 100.54, 0.75, 1))
        for i in range(15):
            rows.append((f"cv_after_{i}", "cv", "vendor_encroachment", "Pathum Wan", "detected", "2026-10-11", "CV detected (traffy_after): post fix", "", 13.765 + i*1e-4, 100.54, 0.70, 1))
        conn.executemany("INSERT INTO obstacles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        conn.commit()
        conn.close()

        # query_obstacles_sqlite with open_only=True excludes traffy_after and normalizes district
        open_cv = query_obstacles_sqlite(obs_db, 13.7, 100.5, 13.8, 100.6, source="cv", open_only=True, limit=25)
        assert len(open_cv) == 25
        assert all("traffy_after" not in r["description"].lower() for r in open_cv)
        assert all(r["is_open"] is True for r in open_cv)
        assert all(r["district_name_en"].lower() not in ("unknown", "bangkok") for r in open_cv)

        # open_only=False keeps traffy_after rows but normalizes is_open=False & state='resolved_after_photo'
        all_cv = query_obstacles_sqlite(obs_db, 13.7, 100.5, 13.8, 100.6, source="cv", open_only=False, limit=100)
        after_rows = [r for r in all_cv if "traffy_after" in r["description"].lower()]
        assert len(after_rows) == 15
        assert all(r["is_open"] is False and r["state"] == "resolved_after_photo" for r in after_rows)

        # sample_obstacles_summary produces balanced quotas, zero 'unknown' districts, zero traffy_after open
        summary = sample_obstacles_summary(sqlite_path=obs_db, bangkok_layers=None, limit=60)
        assert summary["source_counts"] == {"traffy": 100, "cv": 40, "osm": 30, "total": 170}
        items = summary["obstacles"]
        assert len(items) == 60
        t_open = [x for x in items if x["source"] == "traffy" and x["is_open"]]
        t_closed = [x for x in items if x["source"] == "traffy" and not x["is_open"]]
        osm_items = [x for x in items if x["source"] == "osm"]
        cv_items = [x for x in items if x["source"] == "cv"]
        assert len(t_open) > 0 and len(t_closed) > 0
        assert len(t_open) + len(t_closed) >= 30
        assert len(osm_items) >= 12
        assert len(cv_items) >= 10
        assert all(x["district_name_en"].lower() not in ("unknown", "bangkok") for x in items)
        assert all(not ("traffy_after" in x["description"].lower() and x["is_open"]) for x in cv_items)

    def test_load_traffy_sqlite_filter_and_resolved_only_zero_severity(self, tmp_path) -> None:
        import sqlite3

        from src.data.traffy import load_traffy_obstacles, snap_traffy_to_segments

        obs_db = tmp_path / "mixed.sqlite"
        conn = sqlite3.connect(obs_db)
        conn.execute(
            "CREATE TABLE obstacles(id TEXT PRIMARY KEY, source TEXT, category TEXT, district_name_en TEXT, "
            "state TEXT, timestamp TEXT, description TEXT, photo_url TEXT, lat REAL, lon REAL, severity REAL, is_open INTEGER)"
        )
        conn.executemany(
            "INSERT INTO obstacles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("t1", "traffy", "vendor_encroachment", "Pathum Wan", "open", "2026-10-01", "Open", "", 13.73, 100.54, 0.85, 1),
                ("t2", "traffy_fondue_csv", "damaged_or_uneven_pavement", "Pathum Wan", "closed", "2026-09-01", "Fixed", "", 13.731, 100.54, 0.80, 0),
                ("o1", "osm", "unramped_stairs", "Pathum Wan", "mapped_barrier", "", "Stairs", "", 13.732, 100.54, 0.90, 1),
                ("c1", "cv", "vendor_encroachment", "Pathum Wan", "detected", "2026-10-02", "CV", "", 13.733, 100.54, 0.75, 1),
            ],
        )
        conn.commit()
        conn.close()

        only_traffy = load_traffy_obstacles(obs_db, source_filter="traffy")
        assert set(only_traffy["source"].str.lower()) == {"traffy", "traffy_fondue_csv"}
        assert len(only_traffy) == 2

        all_obs = load_traffy_obstacles(obs_db, source_filter="all")
        assert len(all_obs) == 4

        # snap_traffy_to_segments sets eff_sev == 0.0 for resolved-only tickets while preserving historical count
        seg = gpd.GeoDataFrame(
            [{"feature_id": "s1", "geometry": LineString([(100.539, 13.730), (100.541, 13.730)])}],
            crs="EPSG:4326",
        )
        resolved_only = gpd.GeoDataFrame(
            [{
                "id": "t_res",
                "source": "traffy",
                "category": "vendor_encroachment",
                "state": "closed",
                "is_open": False,
                "severity": 0.90,
                "geometry": Point(100.540, 13.730),
            }],
            crs="EPSG:4326",
        )
        snapped = snap_traffy_to_segments(resolved_only, seg, max_dist_m=25.0)
        assert int(snapped.loc[0, "traffy_obstacle_count"]) == 1
        assert int(snapped.loc[0, "traffy_open_count"]) == 0
        assert float(snapped.loc[0, "traffy_severity"]) == 0.0
        assert snapped.loc[0, "traffy_top_category"] == "vendor_encroachment"

    def test_router_blocks_unsafe_arterial_connectors_penalizes_tertiary_zeroes_resolved_obs_and_skips_components(self, tmp_path) -> None:
        import json
        import sqlite3

        import pytest

        from src.network.build_graph import (
            TERTIARY_ROAD_CONN_WC_PENALTY,
            UNSAFE_WC_ROAD_CONNECTOR_HIGHWAYS,
            build_pedestrian_graph,
        )
        from src.network.multimodal_router import BangkokMultimodalRouter

        # 1. build_graph.py blocks unsafe arterial road connectors and penalizes tertiary connectors
        net_gdf = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "rc_primary",
                    "target_type": "road_connector",
                    "highway": "primary",
                    "is_road_connector": True,
                    "wheelchair_traversable": True,
                    "geometry": LineString([(100.530, 13.730), (100.531, 13.730)]),
                },
                {
                    "feature_id": "rc_tertiary",
                    "target_type": "road_connector",
                    "highway": "tertiary",
                    "is_road_connector": True,
                    "wheelchair_traversable": True,
                    "geometry": LineString([(100.531, 13.730), (100.532, 13.730)]),
                },
                {
                    "feature_id": "fw_plain",
                    "target_type": "sidewalk",
                    "highway": "footway",
                    "is_road_connector": False,
                    "wheelchair_traversable": True,
                    "geometry": LineString([(100.532, 13.730), (100.533, 13.730)]),
                },
            ],
            crs="EPSG:4326",
        )
        G = build_pedestrian_graph(net_gdf, snap_tolerance_m=2.0)
        by_fid = {d.get("feature_id"): d for _, _, d in G.edges(data=True)}
        assert "primary" in UNSAFE_WC_ROAD_CONNECTOR_HIGHWAYS
        assert by_fid["rc_primary"]["wheelchair_traversable"] is False
        assert by_fid["rc_tertiary"]["wheelchair_traversable"] is True
        assert by_fid["rc_tertiary"]["weight_wheelchair"] > by_fid["fw_plain"]["weight_wheelchair"] * (TERTIARY_ROAD_CONN_WC_PENALTY - 0.5)

        # 2. BangkokMultimodalRouter SQLite loading:
        #    - blocks primary is_road_conn=1
        #    - keeps primary is_road_conn=0 (road_with_sidewalk) allowed
        #    - penalizes tertiary is_road_conn=1 by 2.5x + emits warning
        #    - zeroes resolved-only obs_sev (0.38 <= 0.45) while keeping active obs_sev (0.95)
        #    - builds O(1) _mode_comp IDs so disconnected nodes fail fast
        graph_db = tmp_path / "router_hardening.sqlite"
        conn = sqlite3.connect(graph_db)
        conn.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")
        conn.execute("CREATE TABLE nodes(id INTEGER PRIMARY KEY, lat REAL, lon REAL, x REAL, y REAL)")
        conn.execute(
            "CREATE TABLE edges(id INTEGER PRIMARY KEY, u INTEGER, v INTEGER, length_m REAL, name TEXT, "
            "highway TEXT, surface TEXT, width_m REAL, ev_class TEXT, wc_ok INTEGER, bike_ok INTEGER, amb_ok INTEGER, "
            "w_wc REAL, w_bike REAL, w_amb REAL, obs_sev REAL, obs_cats TEXT, is_stair INTEGER, is_road_conn INTEGER, coords_json TEXT)"
        )
        # Component 1: 0 --(primary rc, BLOCKED)--> 1; 0 --(primary sidewalk, OK, obs=0.38 ZEROED)--> 2 --(tertiary rc, 2.5x, obs=0.95)--> 3
        # Component 2 (isolated): 4 --(footway, OK)--> 5
        nodes = [
            (0, 13.7300, 100.5300, 665400.0, 1518200.0),
            (1, 13.7300, 100.5310, 665510.0, 1518200.0),
            (2, 13.7310, 100.5300, 665400.0, 1518310.0),
            (3, 13.7310, 100.5310, 665510.0, 1518310.0),
            (4, 13.7400, 100.5400, 666500.0, 1519300.0),
            (5, 13.7400, 100.5410, 666610.0, 1519300.0),
        ]
        edges = [
            (10, 0, 1, 110.0, "Rama IV Rd", "primary", "asphalt", None, "road_connector", 1, 1, 1, 110.0, 110.0, 110.0, 0.0, "", 0, 1, json.dumps([[13.7300, 100.5300], [13.7300, 100.5310]])),
            (11, 0, 2, 110.0, "Sathorn Sidewalk", "primary", "concrete", 2.0, "road_with_sidewalk", 1, 1, 1, 110.0, 110.0, 110.0, 0.38, "vendor_encroachment", 0, 0, json.dumps([[13.7300, 100.5300], [13.7310, 100.5300]])),
            (12, 2, 3, 110.0, "Minor Soi", "tertiary", "asphalt", None, "road_connector", 1, 1, 1, 110.0, 110.0, 110.0, 0.95, "blocked_sidewalk", 0, 1, json.dumps([[13.7310, 100.5300], [13.7310, 100.5310]])),
            (13, 4, 5, 110.0, "Isolated Path", "footway", "concrete", 2.0, "verified_wheelchair", 1, 1, 1, 110.0, 110.0, 110.0, 0.0, "", 0, 0, json.dumps([[13.7400, 100.5400], [13.7400, 100.5410]])),
        ]
        conn.executemany("INSERT INTO nodes VALUES (?, ?, ?, ?, ?)", nodes)
        conn.executemany("INSERT INTO edges VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", edges)
        conn.commit()
        conn.close()

        router = BangkokMultimodalRouter(sqlite_path=graph_db, npz_path=tmp_path / "missing.npz", geojson_path=tmp_path / "missing.geojson")
        assert router.engine == "sqlite_astar"

        # Verify edge flags & weights in adjacency list
        e0_map = {e[1]: e for e in router.adj[0]}
        assert not (e0_map[10][7] & router.FLAG_WC_OK)  # primary is_road_conn=1 blocked
        assert bool(e0_map[11][7] & router.FLAG_WC_OK)  # primary is_road_conn=0 allowed
        assert e0_map[11][6] == 0.0  # obs_sev 0.38 <= 0.45 zeroed out

        e2_map = {e[1]: e for e in router.adj[2]}
        assert e2_map[12][3] == pytest.approx(110.0 * TERTIARY_ROAD_CONN_WC_PENALTY)
        assert e2_map[12][6] == pytest.approx(0.95)  # active barrier preserved

        # Connected-component IDs separate node 0 from node 1 (wc blocked) and node 4 (isolated)
        wc_comp = router._mode_comp["wheelchair"]
        assert wc_comp[0] > 0
        assert wc_comp[0] == wc_comp[2] == wc_comp[3]
        assert wc_comp[0] != wc_comp[1]
        assert wc_comp[0] != wc_comp[4]

        # Routing 0 -> 3 traverses resolved-only edge 11 (0 counted obs) + tertiary/active edge 12 (warned + 1 obs)
        res = router.route((13.7300, 100.5300), (13.7310, 100.5310), mode="wheelchair")
        assert res["reachable_wheelchair"] is True
        wc_info = res["wheelchair"]
        assert wc_info["obstacle_exposure_count"] == 1
        assert any("tertiary roadway connectors" in w.lower() for w in wc_info["warnings"])
        assert any("passes 1 segment(s) with reported" in w.lower() for w in wc_info["warnings"])

        # O(1) component skipping: disconnected candidate pairs never invoke _run_astar
        astar_calls = []
        orig_astar = router._run_astar
        router._run_astar = lambda *a, **kw: (astar_calls.append(a), orig_astar(*a, **kw))[1]
        try:
            path, _, _ = router._find_mode_route(
                [(0, 0.0), (2, 110.0)], [(4, 0.0), (5, 110.0)], mode="wheelchair", avoid_obstacles=True
            )
            assert path is None
            assert len(astar_calls) == 0
        finally:
            router._run_astar = orig_astar


class TestMultimodalTotalsMissingnessAndDashboardGuardrails:
    """Regression guardrails for actual class totals, raw vs post-CV missingness, width compliance, router partition, and dashboard hygiene."""

    def test_non_subtracted_path_classification_totals(self) -> None:
        import json
        from pathlib import Path

        import pytest
        from shapely.geometry import LineString, Polygon

        from src.accessibility.aggregate import aggregate_by_district

        poly = Polygon([(100.53, 13.72), (100.55, 13.72), (100.55, 13.74), (100.53, 13.74)])
        districts = gpd.GeoDataFrame(
            [{"osm_id": 1, "name": "เขตทดสอบ", "name_en": "Test Dist", "district_name_en": "Test Dist", "geometry": poly}],
            crs="EPSG:4326",
        )
        fw = gpd.GeoDataFrame(
            [
                {"feature_id": "vc", "target_type": "sidewalk", "surface": "concrete", "width_m": 2.0, "width_status": "measured", "wheelchair": "yes", "accessibility_evidence_class": "verified_wheelchair", "geometry": LineString([(100.535, 13.730), (100.536, 13.730)])},
                {"feature_id": "unv", "target_type": "footway", "surface": "unknown", "width_m": None, "width_status": "unknown", "wheelchair": "unknown", "accessibility_evidence_class": "walkable_unverified", "geometry": LineString([(100.535, 13.731), (100.537, 13.731)])},
                {"feature_id": "inacc", "target_type": "footway", "surface": "concrete", "width_m": 1.0, "width_status": "cv_measured", "wheelchair": "unknown", "accessibility_evidence_class": "inaccessible", "geometry": LineString([(100.535, 13.732), (100.536, 13.732)])},
                {"feature_id": "bk", "target_type": "cycleway", "surface": "asphalt", "width_m": None, "width_status": "unknown", "wheelchair": "unknown", "accessibility_evidence_class": "bicycle_shared_evidence", "geometry": LineString([(100.535, 13.733), (100.538, 13.733)])},
            ],
            crs="EPSG:4326",
        )
        empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
        agg = aggregate_by_district({"districts": districts, "footways": fw, "crossings": empty, "stairs": empty, "barriers": empty, "roads": empty})
        row = agg.iloc[0]
        summed_km = (
            float(row["verified_wheelchair_km"])
            + float(row["walkable_unverified_km"])
            + float(row["inaccessible_km"])
            + float(row["bicycle_shared_km"])
        )
        assert summed_km == pytest.approx(float(row["footway_length_km"]), abs=0.005)
        assert int(row["verified_wheelchair_segments"]) == 1
        assert int(row["walkable_unverified_segments"]) == 1
        assert int(row["inaccessible_segments"]) == 1
        assert int(row["bicycle_shared_segments"]) == 1
        # Width compliance & unknown width must be computed strictly from status masks (no subtraction!)
        assert int(row["width_measured_segments"]) == 1
        assert int(row["width_compliant_segments"]) == 1
        assert int(row["cv_width_measured_ped_segments"]) == 1
        assert int(row["cv_width_compliant_ped_segments"]) == 0
        assert int(row["width_unknown_segments"]) == 1

        # Verify committed citywide summary JSON totals match non-subtracted sum
        summary_path = Path("experiments/bangkok_evaluation_summary.json")
        if summary_path.is_file():
            es = json.loads(summary_path.read_text(encoding="utf-8"))
            cls_sum = (
                float(es["verified_wheelchair_km"])
                + float(es["walkable_unverified_km"])
                + float(es["inaccessible_km"])
                + float(es["bicycle_shared_evidence_km"])
            )
            assert cls_sum == pytest.approx(float(es["total_footway_length_km"]), abs=0.05)
            assert float(es["inaccessible_km"]) > 300.0
            assert float(es["walkable_unverified_km"]) < float(es["total_footway_length_km"]) - float(es["inaccessible_km"])

    def test_raw_osm_missingness_vs_post_cv_and_reconciliation(self) -> None:
        import json
        from pathlib import Path

        import pytest
        from shapely.geometry import LineString

        from src.evaluation.error_analysis import analyze_bangkok_data_gaps_and_errors

        fw = gpd.GeoDataFrame(
            [
                {"feature_id": "raw_m", "target_type": "sidewalk", "surface": "concrete", "width_m": 2.0, "width_status": "measured", "wheelchair": "yes", "wheelchair_evidence_source": "osm_explicit", "accessibility_evidence_class": "verified_wheelchair", "cv_verified": False, "cv_obstacle_blocked": False, "geometry": LineString([(100.53, 13.73), (100.531, 13.73)])},
                {"feature_id": "gt_m", "target_type": "sidewalk", "surface": "paving_stones", "width_m": 1.85, "width_status": "measured", "wheelchair": "yes", "wheelchair_evidence_source": "ground_truth_audit", "accessibility_evidence_class": "verified_wheelchair", "cv_verified": False, "cv_obstacle_blocked": False, "geometry": LineString([(100.53, 13.731), (100.531, 13.731)])},
                {"feature_id": "cv_narrow", "target_type": "footway", "surface": "concrete", "width_m": 1.1, "width_status": "cv_measured", "wheelchair": "unknown", "wheelchair_evidence_source": "cv_detection", "accessibility_evidence_class": "inaccessible", "cv_verified": True, "cv_obstacle_blocked": True, "geometry": LineString([(100.53, 13.732), (100.531, 13.732)])},
                {"feature_id": "unk", "target_type": "footway", "surface": "unknown", "width_m": None, "width_status": "unknown", "wheelchair": "unknown", "wheelchair_evidence_source": "osm_explicit", "accessibility_evidence_class": "walkable_unverified", "cv_verified": True, "cv_obstacle_blocked": False, "geometry": LineString([(100.53, 13.733), (100.531, 13.733)])},
            ],
            crs="EPSG:4326",
        )
        empty = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
        audit = analyze_bangkok_data_gaps_and_errors(
            {"footways": fw, "crossings": empty, "stairs": empty, "roads": empty},
            gpd.GeoDataFrame(),
        )
        # Raw OSM width excludes both field audit (gt_m) and CV (cv_narrow): 1/4 known -> 75.0% unknown
        assert audit["raw_osm_missingness_pct"]["footway_width_unknown_pct"] == pytest.approx(75.0)
        assert audit["attribute_missingness_pct"]["footway_width_unknown_pct"] == pytest.approx(75.0)
        pfc = audit["post_fusion_coverage"]
        assert pfc["raw_osm_width_measured_count"] == 1
        assert pfc["field_audit_width_measured_count"] == 1
        assert pfc["cv_width_measured_count"] == 1
        assert pfc["cv_width_narrow_barrier_count"] == 1
        assert pfc["total_observed_width_count"] == 3
        assert pfc["post_cv_width_unknown_pct"] == pytest.approx(25.0)
        rec = audit["cv_statistics_reconciliation"]
        assert rec["cv_matched_footways_count"] == 2
        assert rec["cv_promoted_verified_wheelchair_count"] == 0

        err_path = Path("experiments/bangkok_error_audit.json")
        if err_path.is_file():
            ea = json.loads(err_path.read_text(encoding="utf-8"))
            assert ea["raw_osm_missingness_pct"]["footway_width_unknown_pct"] == pytest.approx(97.96)
            assert ea["post_fusion_coverage"]["post_cv_width_unknown_pct"] == pytest.approx(95.18)
            assert ea["cv_statistics_reconciliation"]["cv_matched_footways_count"] == 2473
            assert ea["cv_statistics_reconciliation"]["cv_promoted_verified_wheelchair_count"] == 4

    def test_width_compliance_invariants_across_50_districts_and_zero_measured(self) -> None:
        from pathlib import Path

        import numpy as np

        from src.accessibility.score import compute_district_accessibility_scores
        from src.geospatial.features import compute_district_geospatial_features

        # Synthetic district with 0 OSM measured widths and 2 CV compliant widths must produce NaN ratio (not 0.0 or NaN score)
        df = pd.DataFrame([{
            "osm_id": 1, "district_code": "BKK-1", "name": "ทดสอบ", "name_en": "ZeroMeas", "district_name_en": "ZeroMeas",
            "area_km2": 5.0, "footway_segments": 10, "footway_length_km": 2.0, "sidewalk_segments": 5,
            "cycleway_segments": 0, "cycleway_length_km": 0.0, "verified_wheelchair_segments": 1, "verified_wheelchair_km": 0.2,
            "bicycle_shared_segments": 0, "bicycle_shared_km": 0.0, "narrow_barrier_segments": 0,
            "width_measured_segments": 0, "width_compliant_segments": 0, "width_unknown_segments": 8,
            "cv_width_measured_ped_segments": 2, "cv_width_compliant_ped_segments": 2, "post_cv_width_observed_segments": 2,
            "crossing_count": 5, "signalized_crossings": 2, "marked_crossings": 3, "curb_lowered_crossings": 1, "tactile_crossings": 0,
            "stair_segments": 1, "stair_length_km": 0.05, "ramped_stairs": 0, "bicycle_ramped_stairs": 0, "unramped_barrier_stairs": 1,
            "barrier_node_count": 2, "physical_obstacle_nodes": 1, "accessible_curb_nodes": 1,
            "road_segments": 50, "road_length_km": 10.0, "road_sidewalk_yes": 20, "road_sidewalk_no": 5, "road_sidewalk_unknown": 25,
            "road_cycleway_segments": 0, "arterial_road_segments": 10, "arterial_road_length_km": 3.0,
            "arterial_sidewalk_yes": 5, "arterial_sidewalk_no": 2, "arterial_sidewalk_unknown": 3,
            "geometry": None,
        }])
        feat = compute_district_geospatial_features(df)
        assert pd.isna(feat.loc[0, "width_compliant_among_measured_ratio"])
        scored = compute_district_accessibility_scores(feat)
        assert np.isfinite(float(scored.loc[0, "wheelchair_accessibility_score"]))

        res_csv = Path("experiments/results.csv")
        if res_csv.is_file():
            rdf = pd.read_csv(res_csv)
            assert (rdf["width_compliant_segments"] <= rdf["width_measured_segments"]).all()
            assert (rdf["width_compliant_segments"] >= 0).all()
            ped_total = rdf["footway_segments"] - rdf["cycleway_segments"] - rdf["bicycle_shared_segments"]
            # Check sum matches actual status partition (allowing small overlap where cycleway is also inaccessible)
            assert ((rdf["width_measured_segments"] + rdf["cv_width_measured_ped_segments"] + rdf["width_unknown_segments"]) >= ped_total).all()
            zero_meas = rdf[rdf["width_measured_segments"] == 0]
            if not zero_meas.empty:
                assert zero_meas["width_compliant_among_measured_ratio"].isna().all()
            assert rdf["wheelchair_accessibility_score"].notna().all()

    def test_router_summarize_path_mutually_exclusive_partition(self, tmp_path) -> None:
        import json
        import sqlite3

        import pytest
        from src.network.multimodal_router import BangkokMultimodalRouter

        db = tmp_path / "partition.sqlite"
        conn = sqlite3.connect(db)
        conn.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")
        conn.execute("CREATE TABLE nodes(id INTEGER PRIMARY KEY, lat REAL, lon REAL, x REAL, y REAL)")
        conn.execute(
            "CREATE TABLE edges(id INTEGER PRIMARY KEY, u INTEGER, v INTEGER, length_m REAL, name TEXT, "
            "highway TEXT, surface TEXT, width_m REAL, ev_class TEXT, wc_ok INTEGER, bike_ok INTEGER, amb_ok INTEGER, "
            "w_wc REAL, w_bike REAL, w_amb REAL, obs_sev REAL, obs_cats TEXT, is_stair INTEGER, is_road_conn INTEGER, coords_json TEXT)"
        )
        conn.executemany(
            "INSERT INTO nodes VALUES (?, ?, ?, ?, ?)",
            [
                (0, 13.730, 100.530, 665400.0, 1518200.0),
                (1, 13.730, 100.531, 665500.0, 1518200.0),
                (2, 13.730, 100.532, 665600.0, 1518200.0),
                (3, 13.730, 100.533, 665700.0, 1518200.0),
                (4, 13.730, 100.534, 665800.0, 1518200.0),
            ],
        )
        conn.executemany(
            "INSERT INTO edges VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (1, 0, 1, 100.0, "Conn Rd", "residential", "asphalt", None, "walkable_unverified", 1, 1, 1, 100.0, 100.0, 100.0, 0.0, "", 0, 1, json.dumps([[13.73, 100.53], [13.73, 100.531]])),
                (2, 1, 2, 100.0, "SW Rd", "primary", "concrete", 2.0, "road_with_sidewalk", 1, 1, 1, 100.0, 100.0, 100.0, 0.0, "", 0, 0, json.dumps([[13.73, 100.531], [13.73, 100.532]])),
                (3, 2, 3, 100.0, "Unv Path", "footway", "unknown", None, "walkable_unverified", 1, 1, 1, 100.0, 100.0, 100.0, 0.0, "", 0, 0, json.dumps([[13.73, 100.532], [13.73, 100.533]])),
                (4, 3, 4, 100.0, "Narrow", "footway", "concrete", 1.0, "inaccessible", 0, 1, 1, None, 100.0, 100.0, 0.0, "", 0, 0, json.dumps([[13.73, 100.533], [13.73, 100.534]])),
            ],
        )
        conn.commit()
        conn.close()

        router = BangkokMultimodalRouter(sqlite_path=db, npz_path=tmp_path / "none.npz", geojson_path=tmp_path / "none.geojson")
        summary = router._summarize_path([(0, 1, 1), (1, 2, 2), (2, 3, 3), (3, 4, 4)], mode="ambulatory")
        assert summary["distance_m"] == pytest.approx(400.0)
        assert summary["roadway_connector_m"] == pytest.approx(100.0)
        assert summary["road_with_sidewalk_m"] == pytest.approx(100.0)
        assert summary["walkable_unverified_m"] == pytest.approx(100.0)  # must NOT double-count edge 1!
        assert summary["inaccessible_m"] == pytest.approx(100.0)
        total_partition = (
            summary["verified_wheelchair_m"]
            + summary["walkable_unverified_m"]
            + summary["road_with_sidewalk_m"]
            + summary["bicycle_shared_m"]
            + summary["inaccessible_m"]
            + summary["barrier_stairs_m"]
            + summary["roadway_connector_m"]
            + summary["other_evidence_m"]
        )
        assert total_partition == pytest.approx(summary["distance_m"])

    def test_dashboard_no_subtraction_no_hardcoded_fallbacks_and_multimodal_badges(self) -> None:
        import re
        from pathlib import Path

        js = Path("app/web/app.js").read_text(encoding="utf-8")
        html = Path("app/bangkok_accessibility_dashboard.html").read_text(encoding="utf-8")

        for forbidden in (
            "totalFootKm - wcKm - bikeKm",
            "totalKm - wcKm - bikeKm",
            "100 - verPct - roadPct",
            "|| 3056.8",
            "|| 44.1",
            "|| 495.71",
            "?? 95",
            "?? 98",
            "?? 45673",
        ):
            assert forbidden not in js, f"Forbidden hardcoded fallback or subtraction in app.js: {forbidden}"

        assert re.findall(r"__[A-Z0-9_]+__", html) == []
        for token in ("Walking", "Wheelchair", "Cycling", "Measured", "Inferred", "Reported", "Unknown"):
            assert token in html, f"Missing expected multimodal/evidence label in dashboard HTML: {token}"
