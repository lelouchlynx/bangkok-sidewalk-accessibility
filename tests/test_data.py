"""
Unit tests for OSM data ingestion, parsing, and validation (Phase 2 MVP).
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import LineString

from src.data.ingest import (
    compute_line_bearing,
    infer_road_sidewalk_presence,
    ingest_pedestrian_network,
    parse_boundary,
    parse_numeric,
)
from src.data.validate import (
    EXPECTED_LAYER_SCHEMAS,
    validate_all_layers,
    validate_raw_osm_payload,
)
from src.geospatial.load import load_lumphini_layers

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_OSM_DIR = PROJECT_ROOT / "data/raw/osm"
PROCESSED_OSM_DIR = PROJECT_ROOT / "data/processed/osm"


class TestParseNumeric:
    """Verify numeric tag parsing handles strings, units, ranges, and invalid inputs."""

    def test_plain_numbers(self) -> None:
        assert parse_numeric("1.5") == pytest.approx(1.5)
        assert parse_numeric("2") == pytest.approx(2.0)
        assert parse_numeric(2.34) == pytest.approx(2.34)

    def test_meter_units(self) -> None:
        assert parse_numeric("1.8 m") == pytest.approx(1.8)
        assert parse_numeric("2.0 meters") == pytest.approx(2.0)
        assert parse_numeric("1.50meter") == pytest.approx(1.5)

    def test_range_values_take_lower_bound(self) -> None:
        assert parse_numeric("1.5-2.0") == pytest.approx(1.5)
        assert parse_numeric("2.0-3.0 m") == pytest.approx(2.0)

    def test_missing_or_unparseable_returns_none(self) -> None:
        assert parse_numeric(None) is None
        assert parse_numeric("") is None
        assert parse_numeric("unknown") is None
        assert parse_numeric("narrow") is None


class TestRawOsmPayloads:
    """Verify committed raw OSM payloads have complete ODbL provenance metadata."""

    def test_boundary_raw_payload_valid(self) -> None:
        res = validate_raw_osm_payload(RAW_OSM_DIR / "lumphini_boundary_raw.json")
        assert res["valid"] is True
        assert res["element_count"] == 1

    def test_network_raw_payload_valid(self) -> None:
        res = validate_raw_osm_payload(RAW_OSM_DIR / "lumphini_pedestrian_network_raw.json")
        assert res["valid"] is True
        assert res["element_count"] == 1823


class TestIngestionAndProcessedLayers:
    """Verify ingestion outputs match schema and methodological guardrails."""

    @pytest.fixture(scope="class")
    @staticmethod
    def layers() -> dict[str, gpd.GeoDataFrame]:
        return load_lumphini_layers(PROCESSED_OSM_DIR, to_utm=False)

    def test_validate_all_layers_passes(self, layers: dict[str, gpd.GeoDataFrame]) -> None:
        report = validate_all_layers(layers)
        assert set(report.keys()) == set(EXPECTED_LAYER_SCHEMAS.keys())
        for info in report.values():
            assert info["valid"] is True

    def test_layer_feature_counts(self, layers: dict[str, gpd.GeoDataFrame]) -> None:
        assert len(layers["boundary"]) == 1
        assert len(layers["footways"]) == 428
        assert len(layers["crossings"]) == 232
        assert len(layers["stairs"]) == 57
        assert len(layers["roads"]) == 936
        assert len(layers["combined_network"]) == 523

    def test_explicit_unknown_semantics_preserved(self, layers: dict[str, gpd.GeoDataFrame]) -> None:
        """Missing tags must be explicitly marked 'unknown', never assumed absent."""
        roads = layers["roads"]
        status_counts = roads["sidewalk_exists"].value_counts().to_dict()
        assert status_counts.get("yes") == 469
        assert status_counts.get("no") == 9
        assert status_counts.get("unknown") == 458

        footways = layers["footways"]
        width_counts = footways["width_status"].value_counts().to_dict()
        assert width_counts.get("measured") == 9
        assert width_counts.get("unknown") == 419

    def test_spatial_sidewalk_inference_synthetic(self) -> None:
        """Verify parallel footway alongside an untagged road infers sidewalk_exists='yes'."""
        gdf_roads = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_way_1",
                    "highway": "primary",
                    "name": "Test Road",
                    "name_en": "Test Road",
                    "sidewalk_exists": "unknown",
                    "geometry": LineString([(100.5400, 13.7300), (100.5410, 13.7300)]),
                },
                {
                    "feature_id": "osm_way_2",
                    "highway": "service",
                    "name": "Isolated Alley",
                    "name_en": "Isolated Alley",
                    "sidewalk_exists": "unknown",
                    "geometry": LineString([(100.5500, 13.7450), (100.5505, 13.7450)]),
                },
            ],
            crs="EPSG:4326",
        )
        gdf_footways = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_way_10",
                    "target_type": "sidewalk",
                    "name": "unknown",
                    "name_en": "unknown",
                    "geometry": LineString([(100.5400, 13.73005), (100.5410, 13.73005)]),
                }
            ],
            crs="EPSG:4326",
        )

        inferred = infer_road_sidewalk_presence(gdf_roads, gdf_footways)
        assert inferred.loc[0, "sidewalk_exists"] == "yes"
        assert inferred.loc[0, "sidewalk_evidence"] == "spatial_dedicated_sidewalk"
        assert inferred.loc[1, "sidewalk_exists"] == "unknown"
        assert inferred.loc[1, "sidewalk_evidence"] == "insufficient_evidence"

    def test_compute_line_bearing(self) -> None:
        east_west = LineString([(0, 0), (1, 0)])
        north_south = LineString([(0, 0), (0, 1)])
        assert compute_line_bearing(east_west) == pytest.approx(0.0)
        assert compute_line_bearing(north_south) == pytest.approx(90.0)


class TestDownloadExtensions:
    """Verify Geofabrik Thailand PBF metadata and full Bangkok roads query."""

    def test_geofabrik_metadata_and_all_roads_query(self) -> None:
        from src.data.download import (
            GEOFABRIK_THAILAND_PBF_URL,
            build_bangkok_all_roads_query,
            get_geofabrik_thailand_metadata,
        )

        assert "geofabrik.de" in GEOFABRIK_THAILAND_PBF_URL
        assert GEOFABRIK_THAILAND_PBF_URL.endswith("thailand-latest.osm.pbf")
        meta = get_geofabrik_thailand_metadata()
        assert meta["pbf_url"] == GEOFABRIK_THAILAND_PBF_URL

        query = build_bangkok_all_roads_query(92277)
        assert "rel(92277);" in query
        for cls in ("primary", "secondary", "tertiary", "residential", "service", "living_street", "pedestrian"):
            assert cls in query


class TestTraffyFonduePipeline:
    """Verify Thai/English classification, SQLite export with B-tree indexes, and EPSG:32647 snapping."""

    @pytest.mark.parametrize(
        ("comment", "ticket_type", "expected_cat"),
        [
            ("หาบเร่แผงลอยวางของบนทางเท้าเดินผ่านไม่ได้", "ทางเท้า", "vendor_encroachment"),
            ("motorcycle parked on sidewalk blocking pedestrians", "sidewalk", "parked_vehicle_on_sidewalk"),
            ("กระเบื้องทางเท้าแตกเป็นหลุม", "ทางเท้า", "damaged_or_uneven_pavement"),
            ("utility pole and construction barrier on sidewalk", "", "utility_or_infrastructure_obstruction"),
            ("ไม่มีทางลาดสำหรับรถเข็นวีลแชร์และคนพิการ", "ผู้พิการ", "missing_or_blocked_curb_ramp"),
            ("น้ำท่วมทางเท้าและฝาท่อชำรุด", "ท่อระบายน้ำ", "flooding_or_drainage_hazard"),
            ("ทางม้าลายเลือนและสะพานลอยชำรุด", "ข้ามถนน", "crossing_or_footbridge_hazard"),
            ("รถจอดทับเลนจักรยานและทางจักรยาน", "จักรยาน", "bike_lane_obstruction"),
        ],
    )
    def test_classify_all_8_categories(self, comment: str, ticket_type: str, expected_cat: str) -> None:
        from src.data.traffy import classify_traffy_obstacle

        cat, sev = classify_traffy_obstacle(comment, ticket_type)
        assert cat == expected_cat
        assert 0.0 < sev <= 1.0

    def test_classify_irrelevant_returns_none(self) -> None:
        from src.data.traffy import classify_traffy_obstacle

        cat, sev = classify_traffy_obstacle("ขอให้ฉีดยุงในหมู่บ้าน", "สัตว์/แมลง")
        assert cat is None
        assert sev == 0.0

    def test_normalize_sqlite_export_roundtrip_and_snap(self, tmp_path: Path) -> None:
        import sqlite3
        import pandas as pd

        from src.data.traffy import (
            export_traffy_sqlite,
            load_traffy_obstacles,
            normalize_traffy_records,
            snap_traffy_to_segments,
        )

        raw = pd.DataFrame([
            {
                "ticket_id": "T-001",
                "type": "ทางเท้า",
                "comment": "หาบเร่แผงลอยกีดขวางทางเท้าทั้งหมด",
                "coords": "100.5405,13.73005",
                "district": "Pathum Wan",
                "state": "รอรับเรื่อง",
                "timestamp": "2026-01-10T08:00:00Z",
                "photo": "https://example.org/t1.jpg",
            },
            {
                "ticket_id": "T-002",
                "type": "ทางเท้า",
                "comment": "กระเบื้องทางเท้าแตก",
                "coords": "100.5405,13.73006",
                "district": "Pathum Wan",
                "state": "เสร็จสิ้น",
                "timestamp": "2026-01-05T08:00:00Z",
                "photo": "",
            },
            {
                "ticket_id": "T-003",
                "type": "สัตว์/แมลง",
                "comment": "เสียงดังตอนกลางคืน",
                "coords": "100.5405,13.73005",
                "district": "Pathum Wan",
                "state": "รอรับเรื่อง",
                "timestamp": "2026-01-08T08:00:00Z",
                "photo": "",
            },
        ])
        gdf_obs = normalize_traffy_records(raw, source_name="traffy_csv")
        assert len(gdf_obs) == 2

        db_path = tmp_path / "bangkok_traffy_obstacles.sqlite"
        export_traffy_sqlite(gdf_obs, db_path)
        assert db_path.exists()

        # Verify table columns and required B-tree indexes
        conn = sqlite3.connect(str(db_path))
        try:
            cols = [r[1] for r in conn.execute("PRAGMA table_info(obstacles)").fetchall()]
            assert cols == [
                "id", "source", "category", "district_name_en", "state", "timestamp",
                "description", "photo_url", "lat", "lon", "severity", "is_open",
            ]
            idx_names = {r[1] for r in conn.execute("PRAGMA index_list(obstacles)").fetchall()}
            assert {"idx_obstacles_lat_lon", "idx_obstacles_category", "idx_obstacles_source", "idx_obstacles_district"}.issubset(idx_names)
        finally:
            conn.close()

        reloaded = load_traffy_obstacles(db_path)
        assert len(reloaded) == 2

        segs = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "fw_near",
                    "wheelchair": "yes",
                    "geometry": LineString([(100.5400, 13.7300), (100.5410, 13.7300)]),
                },
                {
                    "feature_id": "fw_far",
                    "wheelchair": "unknown",
                    "geometry": LineString([(100.5600, 13.7500), (100.5610, 13.7500)]),
                },
            ],
            crs="EPSG:4326",
        )
        snapped = snap_traffy_to_segments(reloaded, segs, max_dist_m=25.0)
        assert int(snapped.loc[0, "traffy_obstacle_count"]) == 2
        assert int(snapped.loc[0, "traffy_open_count"]) == 1
        assert snapped.loc[0, "traffy_top_category"] in ("vendor_encroachment", "damaged_or_uneven_pavement")
        assert 0.5 < float(snapped.loc[0, "traffy_severity"]) <= 1.0
        assert snapped.loc[0, "wheelchair"] == "yes"
        assert int(snapped.loc[1, "traffy_obstacle_count"]) == 0
        assert float(snapped.loc[1, "traffy_severity"]) == 0.0


class TestStreetImageryClientsAndManifest:
    """Verify Mapillary token guard and street imagery manifest parsing."""

    def test_mapillary_client_requires_token(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from src.data.mapillary import MapillaryClient

        monkeypatch.delenv("MAPILLARY_ACCESS_TOKEN", raising=False)
        with pytest.raises(ValueError, match="MAPILLARY_ACCESS_TOKEN"):
            MapillaryClient()

    def test_load_street_imagery_manifest_csv_and_geojson(self, tmp_path: Path) -> None:
        import pandas as pd
        from shapely.geometry import Point

        from src.data.mapillary import load_street_imagery_manifest

        csv_path = tmp_path / "manifest.csv"
        pd.DataFrame([
            {"image_id": "m1", "source": "Mapillary", "lat": 13.731, "lon": 100.541, "is_pano": True},
            {"image_id": "bad_zero", "source": "kartaview", "lat": 0.0, "lon": 0.0, "is_pano": False},
            {"image_id": "bad_empty", "source": "kartaview", "lat": 13.732, "lon": 100.542, "is_pano": False},
        ]).to_csv(csv_path, index=False)

        loaded = load_street_imagery_manifest(csv_path)
        assert len(loaded) == 2
        assert loaded.loc[0, "source"] == "mapillary"

        gj_path = tmp_path / "manifest.geojson"
        gpd.GeoDataFrame(
            [{"image_id": "k1", "source": "kartaview", "geometry": Point(100.542, 13.732)}],
            crs="EPSG:4326",
        ).to_file(gj_path, driver="GeoJSON")
        loaded_gj = load_street_imagery_manifest(gj_path)
        assert len(loaded_gj) == 1
        assert loaded_gj.loc[0, "lat"] == pytest.approx(13.732)
        assert loaded_gj.loc[0, "lon"] == pytest.approx(100.542)
