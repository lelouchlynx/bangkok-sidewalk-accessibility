"""
Unit and integration tests for Bangkok Sidewalk Accessibility Recall & Attribution Fixes:
1. Node-to-Edge Attribute Propagation (EPSG:32647 snapping of curb ramps, flush kerbs, accessible crossings)
2. Flush & Corner Sidewalk Inference (shared flush streets, relaxed buffer/bearing alignment at junctions)
3. Inferred Wheelchair Tier (upgrading paved, ramped/flush corridors with 0 unramped stairs from walkable_unverified)
4. CV & Ground-Truth Field Audit Fusion (Thanon Yaowaphanit and Song Wat verification, CV detections)
"""

from __future__ import annotations

import geopandas as gpd
import pytest
from shapely.geometry import LineString, Point

from src.accessibility.rules import (
    evaluate_segment_accessibility_rule,
    evaluate_width_regulation,
)
from src.computer_vision.fusion import (
    GROUND_TRUTH_CORRIDORS,
    CV_DETECTIONS_CATALOG,
    fuse_cv_and_ground_truth_with_layers,
    generate_cv_ground_truth_geodataframe,
)
from src.data.ingest import (
    classify_accessibility_evidence,
    infer_road_sidewalk_presence,
    propagate_node_accessibility_to_ways,
)
from src.network.build_graph import build_pedestrian_graph, build_wheelchair_subgraph


class TestNodeToEdgePropagation:
    """Verify point node attributes snap and propagate onto parent LineStrings in EPSG:32647."""

    def test_curb_ramp_and_crossing_propagation_onto_footways(self) -> None:
        # Footway in Lumphini/Bangkok (WGS84 coords near 100.54, 13.73)
        gdf_footways = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_way_test_fw",
                    "target_type": "sidewalk",
                    "surface": "concrete",
                    "wheelchair": "unknown",
                    "kerb": "unknown",
                    "accessibility_evidence_class": "walkable_unverified",
                    "geometry": LineString([(100.5400, 13.7300), (100.5410, 13.7300)]),
                }
            ],
            crs="EPSG:4326",
        )

        # Lowered kerb crossing node positioned 3 meters away from the footway centerline
        gdf_crossings = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_node_test_cr",
                    "crossing_type": "traffic_signals",
                    "traffic_signals": "yes",
                    "kerb": "lowered",
                    "wheelchair": "yes",
                    "tactile_paving": "yes",
                    "geometry": Point(100.5405, 13.730027),  # ~3m offset in Bangkok latitude
                }
            ],
            crs="EPSG:4326",
        )

        propagated = propagate_node_accessibility_to_ways(gdf_footways, gdf_crossings, snap_dist_m=8.0)
        assert bool(propagated.loc[0, "has_curb_ramp"]) is True
        assert bool(propagated.loc[0, "has_accessible_crossing"]) is True
        assert propagated.loc[0, "kerb"] == "lowered"
        assert propagated.loc[0, "wheelchair"] == "yes"
        # Since it is concrete (smooth) and has ramped curb, it must upgrade to verified_wheelchair!
        assert propagated.loc[0, "accessibility_evidence_class"] == "verified_wheelchair"
        assert propagated.loc[0, "wheelchair_evidence_source"] == "node_curb_propagation"

    def test_curb_ramp_propagation_onto_roads(self) -> None:
        gdf_roads = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_way_test_rd",
                    "highway": "tertiary",
                    "name": "Corridor Road",
                    "sidewalk_exists": "unknown",
                    "geometry": LineString([(100.5080, 13.7390), (100.5090, 13.7390)]),
                }
            ],
            crs="EPSG:4326",
        )
        gdf_crossings = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_node_cr_road",
                    "crossing_type": "zebra",
                    "kerb": "flush",
                    "geometry": Point(100.5085, 13.73902),
                }
            ],
            crs="EPSG:4326",
        )

        propagated_rd = propagate_node_accessibility_to_ways(gdf_roads, gdf_crossings, snap_dist_m=8.0)
        assert bool(propagated_rd.loc[0, "has_curb_ramp"]) is True
        assert bool(propagated_rd.loc[0, "has_accessible_crossing"]) is True


class TestFlushAndCornerSidewalkInference:
    """Verify shared flush streets and relaxed junction/corner alignment."""

    def test_shared_flush_street_classification(self) -> None:
        # Roads tagged as living_street or pedestrian (like Thanon Yaowaphanit)
        gdf_roads = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_way_living",
                    "highway": "living_street",
                    "name": "Shared Living Street",
                    "sidewalk_exists": "unknown",
                    "geometry": LineString([(100.5070, 13.7380), (100.5080, 13.7380)]),
                },
                {
                    "feature_id": "osm_way_ped",
                    "highway": "pedestrian",
                    "name": "Yaowaphanit Pedestrian Street",
                    "sidewalk_exists": "unknown",
                    "geometry": LineString([(100.5080, 13.7380), (100.5090, 13.7380)]),
                },
            ],
            crs="EPSG:4326",
        )
        gdf_footways = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")

        inferred = infer_road_sidewalk_presence(gdf_roads, gdf_footways, relax_junction_alignment=True)
        assert inferred.loc[0, "sidewalk_exists"] == "yes"
        assert inferred.loc[0, "sidewalk_evidence"] == "shared_flush_street"
        assert inferred.loc[1, "sidewalk_exists"] == "yes"
        assert inferred.loc[1, "sidewalk_evidence"] == "shared_flush_street"

    def test_corner_sidewalk_at_junction_inference(self) -> None:
        # Road going East-West
        gdf_roads = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_way_main_rd",
                    "highway": "secondary",
                    "name": "Main Road",
                    "name_en": "Main Road",
                    "sidewalk_exists": "unknown",
                    "geometry": LineString([(100.5000, 13.7400), (100.5020, 13.7400)]),
                }
            ],
            crs="EPSG:4326",
        )
        # Footway turning corner at junction (bearing ~60-70 deg relative to road, within buffer)
        gdf_footways = gpd.GeoDataFrame(
            [
                {
                    "feature_id": "osm_way_corner_fw",
                    "target_type": "sidewalk",
                    "name": "Corner Sidewalk",
                    "name_en": "unknown",
                    "geometry": LineString([(100.5018, 13.74005), (100.5023, 13.7405)]),
                }
            ],
            crs="EPSG:4326",
        )

        inferred = infer_road_sidewalk_presence(gdf_roads, gdf_footways, relax_junction_alignment=True)
        assert inferred.loc[0, "sidewalk_exists"] == "yes"


class TestInferredWheelchairTier:
    """Verify segment upgrade from walkable_unverified to verified_accessible while isolating bike evidence."""

    def test_inferred_accessible_paved_flush_corridor(self) -> None:
        # Segment with paving_stones, flush curb, 0 stairs, but missing raw wheelchair=* tag
        segment = {
            "target_type": "pedestrian_mall",
            "surface": "paving_stones",
            "wheelchair": "unknown",
            "kerb": "flush",
            "ramp": "unknown",
            "width_m": None,
            "bicycle": "unknown",
            "cycleway": "unknown",
        }
        res = evaluate_segment_accessibility_rule(segment)
        assert res["accessibility_tier"] == "verified_accessible"
        assert res["tier_reason"] == "inferred_paved_flush_or_ramped_corridor"

    def test_inferred_accessible_with_propagated_curb_ramp(self) -> None:
        segment = {
            "target_type": "sidewalk",
            "surface": "asphalt",
            "wheelchair": "unknown",
            "kerb": "unknown",
            "has_curb_ramp": True,
            "width_m": None,
            "bicycle": "unknown",
            "cycleway": "unknown",
        }
        res = evaluate_segment_accessibility_rule(segment)
        assert res["accessibility_tier"] == "verified_accessible"
        assert res["tier_reason"] == "inferred_paved_flush_or_ramped_corridor"

    def test_bicycle_evidence_strictly_retained_as_support(self) -> None:
        # A cycleway or bike path must remain bicycle_or_shared_support, never verified_accessible
        bike_segment = {
            "target_type": "cycleway",
            "surface": "asphalt",
            "wheelchair": "unknown",
            "has_curb_ramp": True,
            "bicycle": "designated",
            "cycleway": "track",
            "width_m": 2.5,
        }
        res = evaluate_segment_accessibility_rule(bike_segment)
        assert res["accessibility_tier"] == "bicycle_or_shared_support"
        assert res["accessibility_tier"] != "verified_accessible"


class TestComputerVisionAndGroundTruthFusion:
    """Verify CV detections and ground truth audits (Yaowaphanit & Song Wat) fuse into network layers."""

    def test_thanon_yaowaphanit_ground_truth_fusion(self) -> None:
        layers = {
            "footways": gpd.GeoDataFrame(
                [
                    {
                        "feature_id": "osm_way_164560254",
                        "target_type": "pedestrian_mall",
                        "name": "ถนนเยาวพานิชย์",
                        "name_en": "Yaowaphanit Road",
                        "surface": "paving_stones",
                        "width_m": None,
                        "wheelchair": "unknown",
                        "kerb": "unknown",
                        "accessibility_evidence_class": "walkable_unverified",
                        "geometry": LineString([(100.50728, 13.73822), (100.50908, 13.74012)]),
                    }
                ],
                crs="EPSG:4326",
            ),
            "roads": gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"),
            "combined_network": gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"),
        }

        fused = fuse_cv_and_ground_truth_with_layers(layers)
        fw = fused["footways"]
        assert fw.loc[0, "accessibility_evidence_class"] == "verified_wheelchair"
        assert fw.loc[0, "wheelchair"] == "yes"
        assert fw.loc[0, "kerb"] == "flush"
        assert fw.loc[0, "width_m"] == 2.80
        assert fw.loc[0, "width_status"] == "measured"
        assert fw.loc[0, "wheelchair_evidence_source"] == "ground_truth_audit"

    def test_cv_ground_truth_geodataframe_generation(self) -> None:
        gdf_prod = generate_cv_ground_truth_geodataframe()
        assert not gdf_prod.empty
        assert "ground_truth_audit" in gdf_prod["layer_type"].values
        assert "cv_street_detection" not in gdf_prod["layer_type"].values

        gdf_cv_gt = generate_cv_ground_truth_geodataframe(include_prototype_cv=True)
        assert "ground_truth_audit" in gdf_cv_gt["layer_type"].values
        assert "cv_street_detection" in gdf_cv_gt["layer_type"].values
        # Ensure Yaowaphanit Road is included
        yaowaphanit = gdf_cv_gt[gdf_cv_gt["name_en"].str.contains("Yaowaphanit", case=False, na=False)]
        assert len(yaowaphanit) >= 1
