"""
Unit tests for geospatial loading, UTM reprojection, topological invariants,
and cartographic visualization outputs (Phase 2 MVP).
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pytest

from src.geospatial.load import BANGKOK_UTM_CRS, load_lumphini_layers
from src.visualization.accessibility_map import generate_all_maps

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_OSM_DIR = PROJECT_ROOT / "data/processed/osm"
FIGURES_DIR = PROJECT_ROOT / "reports/figures"


class TestGeospatialLoaderAndProjections:
    """Verify WGS 84 and UTM Zone 47N loading, CRS transformations, and metric calculations."""

    @pytest.fixture(scope="class")
    @staticmethod
    def layers_wgs84() -> dict[str, gpd.GeoDataFrame]:
        return load_lumphini_layers(PROCESSED_OSM_DIR, to_utm=False)

    @pytest.fixture(scope="class")
    @staticmethod
    def layers_utm() -> dict[str, gpd.GeoDataFrame]:
        return load_lumphini_layers(PROCESSED_OSM_DIR, to_utm=True)

    def test_wgs84_crs(self, layers_wgs84: dict[str, gpd.GeoDataFrame]) -> None:
        for name, gdf in layers_wgs84.items():
            assert not gdf.empty, f"Layer {name} should not be empty"
            assert gdf.crs is not None
            assert gdf.crs.to_epsg() == 4326

    def test_utm_zone_47n_crs(self, layers_utm: dict[str, gpd.GeoDataFrame]) -> None:
        assert BANGKOK_UTM_CRS == "EPSG:32647"
        for name, gdf in layers_utm.items():
            assert not gdf.empty, f"Layer {name} should not be empty"
            assert gdf.crs is not None
            assert gdf.crs.to_epsg() == 32647

    def test_topological_validity(self, layers_utm: dict[str, gpd.GeoDataFrame]) -> None:
        for name, gdf in layers_utm.items():
            assert gdf.geometry.is_valid.all(), f"Invalid geometry in layer {name}"
            assert not gdf.geometry.is_empty.any(), f"Empty geometry in layer {name}"

    def test_lumphini_boundary_bounds_and_area(
        self,
        layers_wgs84: dict[str, gpd.GeoDataFrame],
        layers_utm: dict[str, gpd.GeoDataFrame],
    ) -> None:
        minx, miny, maxx, maxy = layers_wgs84["boundary"].total_bounds
        assert minx == pytest.approx(100.53665, abs=1e-3)
        assert miny == pytest.approx(13.72250, abs=1e-3)
        assert maxx == pytest.approx(100.55295, abs=1e-3)
        assert maxy == pytest.approx(13.74940, abs=1e-3)

        area_km2 = layers_utm["boundary"].area.sum() / 1e6
        assert area_km2 == pytest.approx(3.388, abs=0.05)

    def test_metric_network_lengths(self, layers_utm: dict[str, gpd.GeoDataFrame]) -> None:
        footway_km = layers_utm["footways"].length.sum() / 1000.0
        road_km = layers_utm["roads"].length.sum() / 1000.0
        combined_km = layers_utm["combined_network"].length.sum() / 1000.0

        assert footway_km == pytest.approx(42.62, abs=0.1)
        assert road_km == pytest.approx(83.71, abs=0.1)
        assert combined_km == pytest.approx(44.10, abs=0.1)


class TestCartographicOutputs:
    """Verify interactive HTML and static PNG maps are generated and non-empty."""

    def test_map_files_exist_and_non_empty(self) -> None:
        html_path = FIGURES_DIR / "lumphini_pedestrian_network_map.html"
        png_path = FIGURES_DIR / "lumphini_pedestrian_network_map.png"

        if not html_path.exists() or not png_path.exists():
            generate_all_maps(processed_osm_dir=PROCESSED_OSM_DIR, figures_dir=FIGURES_DIR)

        assert html_path.exists() and html_path.stat().st_size > 50_000
        assert png_path.exists() and png_path.stat().st_size > 50_000

        html_text = html_path.read_text(encoding="utf-8")
        assert "Bangkok Sidewalk Intelligence" in html_text
        assert "Esri World Street Map" in html_text
