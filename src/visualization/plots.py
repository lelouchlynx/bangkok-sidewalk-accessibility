"""
Analytical Visualization & Publication Plotting Module.

Generates statistical figures for district rankings, verified wheelchair vs.
shared bicycle infrastructure breakdown, spatial sidewalk inference lift,
data missingness audits, and wheelchair routing comparisons.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict

import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from src.network.routing import BENCHMARK_OD_PAIRS, compute_accessible_route

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def plot_district_rankings(
    gdf_scored_districts: gpd.GeoDataFrame,
    output_path: Path = Path("reports/figures/bangkok_district_rankings_chart.png"),
) -> Path:
    """Plot Top 15 vs. Bottom 15 Bangkok districts by Accessibility Score with subscore breakdown."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = gdf_scored_districts.sort_values("accessibility_score", ascending=False).reset_index(drop=True)

    fig, axes = plt.subplots(1, 2, figsize=(15, 7.5), dpi=200)
    fig.patch.set_facecolor("#ffffff")

    top15 = df.head(15).iloc[::-1]
    bot15 = df.tail(15).iloc[::-1]

    ax1 = axes[0]
    bars1 = ax1.barh(top15["district_name_en"], top15["accessibility_score"], color="#059669", alpha=0.88)
    ax1.set_xlim(0, 100)
    ax1.set_title("Top 15 Bangkok Districts by Wheelchair Accessibility Score", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Wheelchair Accessibility Score (0–100, Bike-Isolated)")
    ax1.grid(axis="x", linestyle=":", alpha=0.5)
    for bar in bars1:
        w = bar.get_width()
        ax1.text(w + 1.2, bar.get_y() + bar.get_height() / 2, f"{w:.1f}", va="center", fontsize=8)

    ax2 = axes[1]
    bars2 = ax2.barh(bot15["district_name_en"], bot15["accessibility_score"], color="#e11d48", alpha=0.82)
    ax2.set_xlim(0, 100)
    ax2.set_title("Bottom 15 Bangkok Districts (Priority Intervention Zones)", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Wheelchair Accessibility Score (0–100, Bike-Isolated)")
    ax2.grid(axis="x", linestyle=":", alpha=0.5)
    for bar in bars2:
        w = bar.get_width()
        ax2.text(w + 1.2, bar.get_y() + bar.get_height() / 2, f"{w:.1f}", va="center", fontsize=8)

    plt.suptitle("Bangkok 50-District Wheelchair Accessibility Ranking (Separated from Bicycle Lanes)", fontsize=13, fontweight="bold", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved district rankings chart to %s", output_path)
    return output_path


def plot_evidence_and_gap_diagnostics(
    gdf_scored_districts: gpd.GeoDataFrame,
    eval_summary: Dict[str, Any],
    error_audit: Dict[str, Any],
    od_df: pd.DataFrame,
    output_path: Path = Path("reports/figures/bangkok_evidence_and_barriers_breakdown.png"),
) -> Path:
    """
    Generate a 4-panel diagnostic figure showing:
      A. Verified Wheelchair vs. Shared Bicycle Evidence (Top 10 Districts, km)
      B. Road Sidewalk Evidence Breakdown (Explicit vs. Spatial Inference vs. Unknown)
      C. Attribute Missingness ('Unknown' Data Gap Audit across Bangkok)
      D. Ambulatory vs. Wheelchair Route Distances across Benchmark OD Pairs
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(15, 11), dpi=200)
    fig.patch.set_facecolor("#ffffff")

    # Panel A: Verified Wheelchair vs Bicycle Shared Evidence (km) in Top 10 Districts
    ax_a = axes[0, 0]
    if "accessibility_rank" in gdf_scored_districts.columns:
        top10 = gdf_scored_districts.sort_values("accessibility_rank", ascending=True).head(10).iloc[::-1]
    else:
        top10 = gdf_scored_districts.sort_values("accessibility_score", ascending=False).head(10).iloc[::-1]
    y = np.arange(len(top10))
    ax_a.barh(y - 0.18, top10["verified_wheelchair_km"], height=0.35, color="#0284c7", label="Verified Wheelchair (km)")
    ax_a.barh(y + 0.18, top10["bicycle_shared_km"], height=0.35, color="#7c3aed", label="Bicycle / Shared Evidence (km)")
    ax_a.set_yticks(y)
    ax_a.set_yticklabels(top10["district_name_en"], fontsize=8.5)
    ax_a.set_xlabel("Corridor Length (km)")
    ax_a.set_title("A. Verified Wheelchair vs. Bicycle/Shared Evidence (Top 10 Districts)", fontsize=10.5, fontweight="bold")
    ax_a.legend(fontsize=8.5, loc="lower right")
    ax_a.grid(axis="x", linestyle=":", alpha=0.5)

    # Panel B: Spatial Sidewalk Inference Lift on Bangkok Roads
    ax_b = axes[0, 1]
    lift = eval_summary.get("spatial_inference_lift", {})
    explicit_yes = int(lift.get("explicit_osm_yes", 0) or 0)
    lift_mult = lift.get("coverage_lift_multiplier")
    remaining_unk = int(lift.get("remaining_unknown_roads", round(lift.get("remaining_unknown_pct", 0.0) / 100.0 * lift.get("total_road_segments", 0))))
    if explicit_yes > 0 and lift_mult is not None:
        categories = ["Explicit OSM\nRoad Tag", "Spatially Inferred\nfrom Footways", "Total Confirmed\nSidewalk ('yes')", "Remaining\n'unknown'"]
        values = [
            explicit_yes,
            int(lift.get("spatially_inferred_yes", 0) or 0),
            int(lift.get("total_confirmed_yes", 0) or 0),
            remaining_unk,
        ]
        colors_b = ["#0ea5e9", "#10b981", "#059669", "#94a3b8"]
        title_b = f"B. Road Sidewalk Detection Lift ({lift_mult}x Gain via Spatial Evidence)"
    else:
        categories = ["Confirmed Sidewalk\n('yes')", "Explicit Absence\n('no')", "Remaining\n'unknown'"]
        values = [
            int(lift.get("total_confirmed_yes", 0) or 0),
            int(lift.get("explicit_osm_no", 0) or 0),
            remaining_unk,
        ]
        colors_b = ["#059669", "#e11d48", "#94a3b8"]
        title_b = f"B. Road Sidewalk Coverage ({int(lift.get('total_confirmed_yes', 0) or 0):,} Confirmed / {int(lift.get('total_road_segments', 0) or 0):,} Roads)"
    bars_b = ax_b.bar(categories, values, color=colors_b, width=0.55)
    ax_b.set_ylabel("Road Segments (Bangkok-wide)")
    ax_b.set_title(title_b, fontsize=10.5, fontweight="bold")
    ax_b.grid(axis="y", linestyle=":", alpha=0.5)
    for b in bars_b:
        h = b.get_height()
        ax_b.text(b.get_x() + b.get_width() / 2, h + max(values, default=1) * 0.015, f"{int(h):,}", ha="center", fontsize=8.5, fontweight="bold")

    # Panel C: OSM Attribute Missingness ('unknown' %)
    ax_c = axes[1, 0]
    miss = error_audit.get("attribute_missingness_pct", {})
    m_labels = [
        "Footway Width",
        "Footway Wheelchair",
        "Footway Surface",
        "Crossing Kerb",
        "Crossing Tactile",
        "Crossing Signals",
        "Stairs Ramp",
        "All-Road Sidewalk",
        "Arterial Sidewalk",
    ]
    m_vals = [
        miss.get("footway_width_unknown_pct", 0.0),
        miss.get("footway_wheelchair_unknown_pct", 0.0),
        miss.get("footway_surface_unknown_pct", 0.0),
        miss.get("crossing_kerb_unknown_pct", 0.0),
        miss.get("crossing_tactile_unknown_pct", 0.0),
        miss.get("crossing_signals_unknown_pct", 0.0),
        miss.get("stairs_ramp_unknown_pct", 0.0),
        miss.get("road_sidewalk_unknown_pct", 0.0),
        miss.get("arterial_road_sidewalk_unknown_pct", miss.get("road_sidewalk_unknown_pct", 0.0)),
    ]
    bars_c = ax_c.barh(m_labels[::-1], m_vals[::-1], color="#f59e0b", alpha=0.88)
    ax_c.set_xlim(0, 108)
    ax_c.set_xlabel("Percentage Explicitly Marked 'unknown' (%)")
    ax_c.set_title("C. Scientific Honesty Audit: Unmapped Attribute Rates in OSM", fontsize=10.5, fontweight="bold")
    ax_c.grid(axis="x", linestyle=":", alpha=0.5)
    for b in bars_c:
        w = b.get_width()
        ax_c.text(w + 1.0, b.get_y() + b.get_height() / 2, f"{w:.1f}%", va="center", fontsize=8)

    # Panel D: Wheelchair vs Ambulatory Routing Distance Comparison
    ax_d = axes[1, 1]
    if not od_df.empty:
        x = np.arange(len(od_df))
        ax_d.bar(x - 0.18, od_df["ambulatory_distance_m"], width=0.35, color="#64748b", label="Ambulatory Shortest Path (m)")
        ax_d.bar(x + 0.18, od_df["wheelchair_distance_m"], width=0.35, color="#0284c7", label="Wheelchair Barrier-Free Path (m)")
        ax_d.set_xticks(x)
        ax_d.set_xticklabels(od_df["od_id"], fontsize=9)
        ax_d.set_ylabel("Route Distance (m)")
        ax_d.set_title("D. Ambulatory vs. Wheelchair Barrier-Free Route Comparison", fontsize=10.5, fontweight="bold")
        ax_d.legend(fontsize=8.5)
        ax_d.grid(axis="y", linestyle=":", alpha=0.5)

    plt.suptitle("Bangkok Sidewalk Accessibility — Multi-Dimensional Diagnostic Summary", fontsize=13, fontweight="bold", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved diagnostic 4-panel figure to %s", output_path)
    return output_path


def plot_wheelchair_vs_bicycle_and_quadrant(
    gdf_scored_districts: gpd.GeoDataFrame,
    output_path: Path = Path("reports/figures/bangkok_wheelchair_vs_bicycle_quadrant.png"),
) -> Path:
    """
    Plot 2-panel diagnostic resolving key methodological confounders:
      A. 2D Quadrant Scatter: Wheelchair Accessibility Score vs Data Confidence Index
      B. Stream Separation: Wheelchair Accessibility Score vs Bicycle Mobility Score
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = gdf_scored_districts.copy()

    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.8), dpi=200)
    fig.patch.set_facecolor("#ffffff")

    # Panel A: 2D Quadrant (Observed Accessibility vs Mapping Completeness)
    ax1 = axes[0]
    wc_scores = df["wheelchair_accessibility_score"] if "wheelchair_accessibility_score" in df.columns else df["accessibility_score"]
    conf_scores = df["data_confidence_score"]
    quad_colors = {
        "Verified Accessible Leader": "#059669",
        "Mapped Priority Deficit": "#dc2626",
        "Promising Under-Tagged": "#0284c7",
        "Data-Sparse / Needs Survey": "#d97706",
    }
    if "district_quadrant" in df.columns:
        for q_label, color in quad_colors.items():
            sub = df[df["district_quadrant"] == q_label]
            if sub.empty:
                continue
            sub_wc = sub["wheelchair_accessibility_score"] if "wheelchair_accessibility_score" in sub.columns else sub["accessibility_score"]
            ax1.scatter(sub_wc, sub["data_confidence_score"], color=color, s=70, alpha=0.88, edgecolors="#0f172a", linewidths=0.6, label=f"{q_label} ({len(sub)})")
    else:
        ax1.scatter(wc_scores, conf_scores, color="#0284c7", s=70, alpha=0.88)

    wc_med = float(wc_scores.median())
    conf_med = float(conf_scores.median())
    ax1.axvline(wc_med, color="#64748b", linestyle="--", linewidth=1.1, alpha=0.8)
    ax1.axhline(conf_med, color="#64748b", linestyle="--", linewidth=1.1, alpha=0.8)
    r_val = wc_scores.corr(conf_scores) if len(df) >= 2 else 0.0
    r_txt = f"{r_val:.3f}" if not pd.isna(r_val) else "n/a"

    for _, row in pd.concat([df.head(5), df.tail(4)]).drop_duplicates(subset=["district_name_en"]).iterrows():
        rx = float(row["wheelchair_accessibility_score"] if "wheelchair_accessibility_score" in row else row["accessibility_score"])
        ry = float(row["data_confidence_score"])
        ax1.annotate(row["district_name_en"], (rx, ry), xytext=(4, 4), textcoords="offset points", fontsize=7.5, color="#1e293b")

    ax1.set_xlim(0, 100)
    ax1.set_ylim(0, 100)
    ax1.set_xlabel("Wheelchair Accessibility Score (0–100)")
    ax1.set_ylabel("OSM Mapping Completeness / Confidence Score (0–100)")
    ax1.set_title(f"A. 2D Accessibility vs. Mapping Completeness (Pearson r = {r_txt})", fontsize=11, fontweight="bold")
    ax1.legend(fontsize=8, loc="lower right", frameon=True)
    ax1.grid(True, linestyle=":", alpha=0.5)

    # Panel B: Wheelchair Score vs Separated Bicycle Mobility Score
    ax2 = axes[1]
    bike_scores = df["bicycle_mobility_score"] if "bicycle_mobility_score" in df.columns else pd.Series(0.0, index=df.index)
    r_wb = wc_scores.corr(bike_scores) if len(df) >= 2 else 0.0
    r_wb_txt = f"{r_wb:.3f}" if not pd.isna(r_wb) else "n/a"
    ax2.scatter(wc_scores, bike_scores, color="#7c3aed", s=70, alpha=0.82, edgecolors="#0f172a", linewidths=0.6)
    ax2.plot([0, 100], [0, 100], color="#94a3b8", linestyle=":", linewidth=1.0, label="1:1 Parity Reference")
    top_bike = df.nlargest(5, "bicycle_mobility_score") if "bicycle_mobility_score" in df.columns else df.head(5)
    for _, row in pd.concat([df.head(4), top_bike]).drop_duplicates(subset=["district_name_en"]).iterrows():
        rx = float(row["wheelchair_accessibility_score"] if "wheelchair_accessibility_score" in row else row["accessibility_score"])
        ry = float(row.get("bicycle_mobility_score", 0.0))
        ax2.annotate(row["district_name_en"], (rx, ry), xytext=(4, 4), textcoords="offset points", fontsize=7.5, color="#1e293b")

    ax2.set_xlim(0, 100)
    ax2.set_ylim(0, 100)
    ax2.set_xlabel("Wheelchair Accessibility Score (0–100, Bike-Isolated)")
    ax2.set_ylabel("Bicycle Mobility Score (0–100, Separate Evaluation)")
    ax2.set_title(f"B. Stream Separation: Wheelchair vs. Bicycle Mobility (r = {r_wb_txt})", fontsize=11, fontweight="bold")
    ax2.legend(fontsize=8.5, loc="upper left")
    ax2.grid(True, linestyle=":", alpha=0.5)

    plt.suptitle("Methodological De-Confounding: Observed Quality, Completeness & Mode Separation", fontsize=13, fontweight="bold", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved 2D quadrant & wheelchair-vs-bicycle plot to %s", output_path)
    return output_path
