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
        assert status_counts.get("yes") == 405
        assert status_counts.get("no") == 9
        assert status_counts.get("unknown") == 522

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
