#!/usr/bin/env python3
"""
End-to-End Bangkok 50-District & Lumphini Sidewalk Accessibility Pipeline.

Executes:
  1. Resumable OSM Extraction (Lumphini Pilot + All 50 Bangkok Districts)
  2. GeoJSON Ingestion & Normalization (Footways, Cycleways, Crossings, Stairs, Barriers, Roads)
  3. Spatial Join & 50-District Aggregation
  4. Multi-Criteria Accessibility & Data Confidence Scoring
  5. Pedestrian & Wheelchair Network Graph Construction & OD Routing Suite
  6. Citywide Evaluation Metrics & Error Analysis Audit
  7. Cartographic Maps, Diagnostic Figures, and Interactive Web App Generation

Usage:
    python scripts/run_bangkok_pipeline.py [--skip-download]
"""

from __future__ import annotations

import argparse
import gc
import json
import logging
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.build_dashboard import build_interactive_dashboard_app
from src.accessibility.aggregate import aggregate_by_district
from src.accessibility.score import compute_district_accessibility_scores
from src.computer_vision.fusion import fuse_cv_and_ground_truth_with_layers
from src.data.download import download_bangkok_osm, download_lumphini_osm
from src.data.ingest import export_geojson, process_bangkok_osm, process_lumphini_osm
from src.evaluation.error_analysis import analyze_bangkok_data_gaps_and_errors
from src.evaluation.metrics import compute_citywide_evaluation_summary
from src.evaluation.validation import (
    compute_validation_metrics,
    generate_stratified_validation_sample,
    preserve_existing_validation_labels,
)
from src.geospatial.load import load_bangkok_layers, load_lumphini_layers
from src.geospatial.maps import (
    create_bangkok_choropleth_static_map,
    create_bangkok_districts_interactive_map,
    create_bangkok_explorer_hero_card,
)
from src.network.analyze import analyze_network_topology
from src.network.build_graph import build_pedestrian_graph
from src.network.routing import (
    BENCHMARK_OD_PAIRS,
    CITYWIDE_CORRIDOR_OD_PAIRS,
    compute_accessible_route,
    evaluate_od_routing_suite,
)
from src.visualization.accessibility_map import generate_all_maps
from src.visualization.plots import (
    plot_district_rankings,
    plot_evidence_and_gap_diagnostics,
    plot_wheelchair_vs_bicycle_and_quadrant,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("BangkokPipeline")


def run_full_bangkok_pipeline(
    skip_download: bool = False,
    skip_ingest: bool = False,
    skip_heavy_plots: bool = False,
) -> dict:
    """Execute the complete end-to-end Bangkok & Lumphini accessibility intelligence pipeline."""
    raw_lumphini_dir = PROJECT_ROOT / "data/raw/osm"
    proc_lumphini_dir = PROJECT_ROOT / "data/processed/osm"
    raw_bangkok_dir = PROJECT_ROOT / "data/raw/osm/bangkok"
    proc_bangkok_dir = PROJECT_ROOT / "data/processed/osm/bangkok"
    proc_traffy_dir = PROJECT_ROOT / "data/processed/traffy"
    proc_cv_dir = PROJECT_ROOT / "data/processed/cv"
    figures_dir = PROJECT_ROOT / "reports/figures"
    experiments_dir = PROJECT_ROOT / "experiments"
    experiments_dir.mkdir(parents=True, exist_ok=True)

    # 1. Download (Resumable)
    if not skip_download:
        logger.info("=== STEP 1: ENSURING LUMPHINI & 50-DISTRICT BANGKOK OSM DATA ===")
        if not (raw_lumphini_dir / "lumphini_pedestrian_network_raw.json").exists():
            download_lumphini_osm(PROJECT_ROOT / "configs/config.yaml")
        download_bangkok_osm(PROJECT_ROOT / "configs/config.yaml", resume=True)
    else:
        logger.info("=== STEP 1: SKIPPING OVERPASS DOWNLOAD (USING CACHED RAW DATA) ===")

    # 2. Ingest & Normalize Lumphini + All 50 Bangkok Districts
    if not skip_ingest:
        logger.info("=== STEP 2: INGESTING LUMPHINI & BANGKOK-WIDE GEOJSON LAYERS ===")
        process_lumphini_osm(raw_osm_dir=raw_lumphini_dir, processed_osm_dir=proc_lumphini_dir)
        process_bangkok_osm(raw_bangkok_dir=raw_bangkok_dir, processed_bangkok_dir=proc_bangkok_dir)
        gc.collect()
    else:
        logger.info("=== STEP 2: SKIPPING INGESTION (USING CACHED PROCESSED LAYERS) ===")

    lumphini_layers = load_lumphini_layers(proc_lumphini_dir, to_utm=False)
    bangkok_layers = load_bangkok_layers(proc_bangkok_dir, to_utm=False)

    # Discover optional real Traffy / CV / OSM-enrichment artifacts on disk
    def _first_present(candidates: list[Path]) -> Path | None:
        return next((p for p in candidates if p.exists()), None)

    cv_det_path = _first_present([
        proc_cv_dir / "bangkok_cv_detections.geojson.gz",
        proc_cv_dir / "bangkok_cv_detections.geojson",
        proc_cv_dir / "bangkok_cv_detections.parquet",
    ])
    traffy_obs_path = _first_present([
        proc_traffy_dir / "bangkok_traffy_obstacles.sqlite",
        proc_traffy_dir / "bangkok_traffy_obstacles.geojson.gz",
        proc_traffy_dir / "bangkok_traffy_obstacles.geojson",
        proc_traffy_dir / "bangkok_traffy_obstacles.parquet",
    ])
    enrich_path = _first_present([
        proc_cv_dir / "bangkok_osm_tag_enrichment.parquet",
        proc_cv_dir / "bangkok_osm_tag_enrichment.csv.gz",
        proc_cv_dir / "bangkok_osm_tag_enrichment.csv",
    ])
    logger.info(
        "Optional real artifacts discovered: cv_detections=%s, traffy_obstacles=%s, osm_enrichment=%s",
        cv_det_path,
        traffy_obs_path,
        enrich_path,
    )

    # 2.5. Fuse Ground-Truth Audits & Optional Real Traffy/CV/ML Artifacts BEFORE Aggregation & Scoring
    logger.info("=== STEP 2.5: FUSING REAL CV DETECTIONS, TRAFFY OBSTACLES & GROUND-TRUTH AUDITS ===")
    bangkok_layers = fuse_cv_and_ground_truth_with_layers(
        bangkok_layers,
        enable_prototype_cv=False,
        cv_detections_path=cv_det_path,
        traffy_obstacles_path=traffy_obs_path,
        osm_enrichment_path=enrich_path,
        auto_discover_artifacts=False,
    )
    lumphini_layers = fuse_cv_and_ground_truth_with_layers(
        lumphini_layers,
        enable_prototype_cv=False,
        cv_detections_path=cv_det_path,
        traffy_obstacles_path=traffy_obs_path,
        osm_enrichment_path=enrich_path,
        auto_discover_artifacts=False,
    )

    # Persist updated GeoDataFrames with fused attributes
    export_geojson(bangkok_layers["footways"], proc_bangkok_dir / "bangkok_footways.geojson")
    export_geojson(bangkok_layers["roads"], proc_bangkok_dir / "bangkok_roads_sidewalk_attributes.geojson")
    export_geojson(bangkok_layers["combined_network"], proc_bangkok_dir / "bangkok_pedestrian_network_combined.geojson")
    if "cv_ground_truth" in bangkok_layers:
        export_geojson(bangkok_layers["cv_ground_truth"], proc_bangkok_dir / "bangkok_cv_ground_truth.geojson")
    gc.collect()

    # 3. Aggregate & Score All 50 Bangkok Districts
    logger.info("=== STEP 3: AGGREGATING & SCORING ALL 50 BANGKOK DISTRICTS ===")
    gdf_districts_agg = aggregate_by_district(bangkok_layers)
    gdf_scored_districts = compute_district_accessibility_scores(gdf_districts_agg)

    scored_geojson_path = export_geojson(
        gdf_scored_districts,
        proc_bangkok_dir / "bangkok_districts_accessibility_scored.geojson",
    )

    # Save tabular 50-district results to experiments/results.csv
    results_df = gdf_scored_districts.drop(columns=["geometry"]).copy()
    results_csv_path = experiments_dir / "results.csv"
    results_df.to_csv(results_csv_path, index=False, encoding="utf-8")
    logger.info("Saved 50-district scored table to %s", results_csv_path)
    del gdf_districts_agg
    gc.collect()

    # 4. Build Pedestrian Graphs & Run Wheelchair Routing Suite
    logger.info("=== STEP 4: BUILDING PEDESTRIAN GRAPHS & WHEELCHAIR ROUTING ===")
    G_lumphini = build_pedestrian_graph(lumphini_layers["combined_network"], snap_tolerance_m=2.0)
    lumphini_net_stats = analyze_network_topology(G_lumphini)

    G_bangkok = build_pedestrian_graph(bangkok_layers["combined_network"], snap_tolerance_m=2.5)
    bangkok_net_stats = analyze_network_topology(G_bangkok)

    od_df = evaluate_od_routing_suite(G_lumphini, BENCHMARK_OD_PAIRS)
    od_csv_path = experiments_dir / "od_routing_results.csv"
    od_df.to_csv(od_csv_path, index=False, encoding="utf-8")

    od_routes_payload = []
    for item in BENCHMARK_OD_PAIRS:
        r = compute_accessible_route(G_lumphini, item["origin_latlon"], item["dest_latlon"])
        r["od_id"] = item["od_id"]
        r["name"] = item["name"]
        od_routes_payload.append(r)

    for item in CITYWIDE_CORRIDOR_OD_PAIRS:
        r = compute_accessible_route(G_bangkok, item["origin_latlon"], item["dest_latlon"])
        r["od_id"] = item["od_id"]
        r["name"] = item["name"]
        od_routes_payload.append(r)
    gc.collect()

    # 5. Export Stratified Street View Validation Template (Preserving Human Labels) & Metrics
    logger.info("=== STEP 5: VALIDATION PRESERVATION, EVALUATION METRICS & ERROR ANALYSIS ===")
    val_csv_path = experiments_dir / "validation_sample_template.csv"
    val_metrics_path = experiments_dir / "bangkok_validation_metrics.json"
    val_df = generate_stratified_validation_sample(bangkok_layers, gdf_scored_districts, n_total=180, random_state=42)
    val_df = preserve_existing_validation_labels(val_df, val_csv_path)
    val_df.to_csv(val_csv_path, index=False, encoding="utf-8")
    val_metrics = compute_validation_metrics(val_df)
    val_metrics_path.write_text(json.dumps(val_metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(
        "Saved stratified Street View validation sheet (%d points) to %s and metrics (status=%s) to %s",
        len(val_df),
        val_csv_path,
        val_metrics.get("status"),
        val_metrics_path,
    )

    eval_summary = compute_citywide_evaluation_summary(
        gdf_scored_districts=gdf_scored_districts,
        bangkok_layers=bangkok_layers,
        network_stats=bangkok_net_stats,
        experiments_dir=experiments_dir,
    )
    eval_summary["lumphini_network_continuity"] = lumphini_net_stats

    error_audit = analyze_bangkok_data_gaps_and_errors(
        bangkok_layers=bangkok_layers,
        gdf_scored_districts=gdf_scored_districts,
    )

    eval_json_path = experiments_dir / "bangkok_evaluation_summary.json"
    error_json_path = experiments_dir / "bangkok_error_audit.json"
    eval_json_path.write_text(json.dumps(eval_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    error_json_path.write_text(json.dumps(error_audit, indent=2, ensure_ascii=False), encoding="utf-8")

    # 6. Generate Cartographic Maps & Diagnostic Figures
    if not skip_heavy_plots:
        logger.info("=== STEP 6: GENERATING MAPS & DIAGNOSTIC VISUALIZATIONS ===")
        generate_all_maps(processed_osm_dir=proc_lumphini_dir, figures_dir=figures_dir)
        create_bangkok_districts_interactive_map(
            gdf_scored_districts=gdf_scored_districts,
            bangkok_layers=bangkok_layers,
            G_lumphini=G_lumphini,
            output_html_path=figures_dir / "bangkok_50_districts_accessibility_map.html",
        )
        create_bangkok_choropleth_static_map(
            gdf_scored_districts=gdf_scored_districts,
            output_png_path=figures_dir / "bangkok_50_districts_choropleth.png",
        )
        create_bangkok_explorer_hero_card(
            gdf_scored_districts=gdf_scored_districts,
            bangkok_layers=bangkok_layers,
            eval_summary=eval_summary,
            error_audit=error_audit,
            output_png_path=figures_dir / "bangkok_portfolio_hero.png",
        )
        plot_district_rankings(
            gdf_scored_districts=gdf_scored_districts,
            output_path=figures_dir / "bangkok_district_rankings_chart.png",
        )
        plot_evidence_and_gap_diagnostics(
            gdf_scored_districts=gdf_scored_districts,
            eval_summary=eval_summary,
            error_audit=error_audit,
            od_df=od_df,
            output_path=figures_dir / "bangkok_evidence_and_barriers_breakdown.png",
        )
        plot_wheelchair_vs_bicycle_and_quadrant(
            gdf_scored_districts=gdf_scored_districts,
            output_path=figures_dir / "bangkok_wheelchair_vs_bicycle_quadrant.png",
        )
        gc.collect()
    else:
        logger.info("=== STEP 6: SKIPPING HEAVY MAPS & PLOTS (--skip-heavy-plots) ===")

    # 7. Build Interactive Analytics Web Application
    logger.info("=== STEP 7: BUILDING INTERACTIVE ANALYTICS APPLICATION ===")
    dashboard_path = build_interactive_dashboard_app(
        gdf_scored_districts=gdf_scored_districts,
        bangkok_layers=bangkok_layers,
        eval_summary=eval_summary,
        error_audit=error_audit,
        od_routes_payload=od_routes_payload,
        output_html_path=PROJECT_ROOT / "app/bangkok_accessibility_dashboard.html",
    )

    print("\n" + "=" * 78)
    print(" BANGKOK SIDEWALK ACCESSIBILITY INTELLIGENCE — 50-DISTRICT SUMMARY ")
    print("=" * 78)
    print(f"  • Bangkok Districts Evaluated:     {eval_summary['districts_evaluated']} / 50 ({eval_summary['total_bangkok_area_km2']:.1f} km²)")
    print(f"  • Dedicated Footways & Cycleways:  {eval_summary['total_footway_segments']:,} segments ({eval_summary['total_footway_length_km']:,.2f} km)")
    print(f"  • Verified Wheelchair Corridors:   {eval_summary['verified_wheelchair_km']:,.2f} km")
    print(f"  • Shared Bicycle/Cycleway Support: {eval_summary['bicycle_shared_evidence_km']:,.2f} km (Separated from Verified WC)")
    print(f"  • Pedestrian Crossings Mapped:     {eval_summary['total_crossings']:,}")
    print(f"  • Stair Barriers (highway=steps):  {eval_summary['total_stair_segments']:,}")
    print(f"  • Curb & Physical Barrier Nodes:   {eval_summary['total_barrier_curb_nodes']:,}")
    print(f"  • Road Network Analyzed:           {eval_summary['total_road_segments']:,} segments ({eval_summary['total_road_length_km']:,.2f} km)")
    print(f"  • Spatial Sidewalk Inference Lift: {eval_summary['spatial_inference_lift']['coverage_lift_multiplier']}x all / {eval_summary['spatial_inference_lift']['arterial_coverage_lift_multiplier']}x arterial")
    print(f"  • Mean Wheelchair Accessibility:   {eval_summary['mean_accessibility_score']:.2f} / 100 (Gini: {eval_summary['accessibility_score_gini']:.3f}, r_conf: {eval_summary['accessibility_confidence_pearson_r']:.3f})")
    print(f"  • Mean Bicycle Mobility Score:     {eval_summary['mean_bicycle_mobility_score']:.2f} / 100 (Separated Stream)")
    print("  • Top 5 Accessible Districts (Wheelchair):")
    for d in eval_summary["top_5_districts"]:
        print(f"      - {d['district_name_en']}: {d['accessibility_score']:.2f} ({d['accessibility_grade']})")
    print("  • Bottom 5 Priority Districts (Wheelchair):")
    for d in eval_summary["bottom_5_districts"]:
        print(f"      - {d['district_name_en']}: {d['accessibility_score']:.2f} ({d['accessibility_grade']})")
    print(f"  • Validation Sheet Generated:      {val_csv_path}")
    print(f"  • Validation Metrics Exported:     {val_metrics_path}")
    print(f"  • Interactive Dashboard Built:     {dashboard_path}")
    print("=" * 78)

    return {
        "scored_districts_geojson": scored_geojson_path,
        "results_csv": results_csv_path,
        "od_csv": od_csv_path,
        "eval_json": eval_json_path,
        "error_json": error_json_path,
        "validation_csv": val_csv_path,
        "validation_metrics_json": val_metrics_path,
        "dashboard_html": dashboard_path,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full 50-district Bangkok sidewalk accessibility pipeline.")
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Use existing cached raw OSM JSON files without contacting Overpass.",
    )
    parser.add_argument(
        "--skip-ingest",
        action="store_true",
        help="Use existing cached processed GeoJSON layers without re-ingesting raw OSM data.",
    )
    parser.add_argument(
        "--skip-heavy-plots",
        action="store_true",
        help="Skip generating heavy interactive HTML/PNG maps and diagnostic plots to reduce RAM usage.",
    )
    args = parser.parse_args()
    run_full_bangkok_pipeline(
        skip_download=args.skip_download,
        skip_ingest=args.skip_ingest,
        skip_heavy_plots=args.skip_heavy_plots,
    )


if __name__ == "__main__":
    main()
