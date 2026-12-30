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
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from src.network.routing import BENCHMARK_OD_PAIRS, compute_accessible_route

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _tier_color(score: float) -> str:
    """Exact 4-tier colorblind-safe palette used in the Explorer UI."""
    if score >= 60.0:
        return "#0369a1"
    if score >= 50.0:
        return "#7dd3fc"
    if score >= 45.0:
        return "#fbbf24"
    return "#be123c"


def _clean_axes(ax: plt.Axes) -> None:
    """Apply clean publication styling by removing top/right spines."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#cbd5e1")
    ax.spines["bottom"].set_color("#cbd5e1")
    ax.tick_params(colors="#334155")
    ax.set_facecolor("#ffffff")


def plot_district_rankings(
    gdf_scored_districts: gpd.GeoDataFrame,
    output_path: Path = Path("reports/figures/bangkok_district_rankings_chart.png"),
) -> Path:
    """Plot Top 15 vs. Bottom 15 Bangkok districts using the Explorer 4-tier palette and coverage labels."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = gdf_scored_districts.sort_values("accessibility_score", ascending=False).reset_index(drop=True)
    median_score = float(df["accessibility_score"].astype(float).median())

    fig, axes = plt.subplots(1, 2, figsize=(16, 8.2), dpi=240)
    fig.patch.set_facecolor("#f8fafc")

    top15 = df.head(15).iloc[::-1]
    bot15 = df.tail(15).iloc[::-1]

    panels = [
        (axes[0], top15, "Top 15 Districts (Higher Relative Access)"),
        (axes[1], bot15, "Bottom 15 Districts (Priority Gaps & Sparse Areas)"),
    ]
    for ax, sub, title in panels:
        _clean_axes(ax)
        colors = [_tier_color(float(v)) for v in sub["accessibility_score"]]
        bars = ax.barh(sub["district_name_en"], sub["accessibility_score"], color=colors, height=0.68, edgecolor="none")
        ax.axvline(median_score, color="#475569", linestyle="--", linewidth=1.1, alpha=0.85, zorder=1)
        ax.text(
            median_score + 0.8,
            -0.62,
            f"Median {median_score:.1f}",
            fontsize=7.8,
            color="#475569",
            fontweight="bold",
        )
        ax.set_xlim(0, 108)
        ax.set_ylim(-0.9, len(sub) - 0.3)
        ax.set_title(title, fontsize=11.5, fontweight="bold", color="#0f172a", loc="left", pad=10)
        ax.set_xlabel("Area Condition Score (0–100, Bike-Isolated)", fontsize=9.5, color="#334155")
        ax.grid(axis="x", linestyle=":", alpha=0.55, color="#cbd5e1")
        ax.set_axisbelow(True)
        for bar, (_, row) in zip(bars, sub.iterrows()):
            w = float(bar.get_width())
            conf = float(row.get("data_confidence_score", 0.0))
            cov_tag = f"Cov {round(conf)}% · Sparse" if conf < 45 else f"Cov {round(conf)}%"
            ax.text(
                w + 1.2,
                bar.get_y() + bar.get_height() / 2,
                f"{w:.1f}  ({cov_tag})",
                va="center",
                fontsize=7.7,
                color="#1e293b",
                zorder=4,
                bbox={"facecolor": "#ffffff", "edgecolor": "none", "pad": 0.9, "alpha": 0.88},
            )

    legend_patches = [
        mpatches.Patch(color="#0369a1", label="Higher 60–75"),
        mpatches.Patch(color="#7dd3fc", label="Moderate 50–59"),
        mpatches.Patch(color="#fbbf24", label="Limited 45–49"),
        mpatches.Patch(color="#be123c", label="Major gaps <45"),
    ]
    fig.legend(
        handles=legend_patches,
        loc="upper right",
        bbox_to_anchor=(0.98, 0.96),
        ncol=4,
        frameon=True,
        facecolor="#ffffff",
        edgecolor="#cbd5e1",
        fontsize=8.5,
    )
    fig.suptitle(
        "Bangkok 50-District Wheelchair Condition Rankings",
        fontsize=15.5,
        fontweight="bold",
        color="#0f172a",
        x=0.035,
        y=0.965,
        ha="left",
    )
    fig.text(
        0.035,
        0.922,
        "Every district score is paired with Map Data Coverage (Cov %) so sparse outer districts are not misread as confirmed sidewalk absence.",
        fontsize=9.8,
        color="#475569",
    )
    fig.text(
        0.035,
        0.02,
        "Bicycle lanes and ramp:bicycle=yes stair channels are strictly excluded from wheelchair condition scores.",
        fontsize=8.2,
        color="#64748b",
    )
    plt.tight_layout(rect=[0.02, 0.04, 0.99, 0.905])
    plt.savefig(output_path, dpi=240, facecolor="#f8fafc", bbox_inches="tight")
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
    Generate a 4-panel diagnostic figure matching the Explorer palette:
      A. Verified Wheelchair vs. Bike/Shared Evidence (Top 10 Districts, km)
      B. Citizen-Reported Sidewalk Barriers by Category (Traffy Fondue)
      C. What Street Maps Miss (Raw OSM Unknown Rates %)
      D. Real Crossing Detours: Shortest Walk vs. Stair-Avoiding Estimate
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(15.5, 11.2), dpi=240)
    fig.patch.set_facecolor("#f8fafc")

    # Panel A: Verified Wheelchair vs Bicycle Shared Evidence (km) in Top 10 Districts
    ax_a = axes[0, 0]
    _clean_axes(ax_a)
    if "accessibility_rank" in gdf_scored_districts.columns:
        top10 = gdf_scored_districts.sort_values("accessibility_rank", ascending=True).head(10).iloc[::-1]
    else:
        top10 = gdf_scored_districts.sort_values("accessibility_score", ascending=False).head(10).iloc[::-1]
    y = np.arange(len(top10))
    ax_a.barh(y - 0.19, top10["verified_wheelchair_km"], height=0.36, color="#059669", label="Verified paths (wheelchair)")
    ax_a.barh(y + 0.19, top10["bicycle_shared_km"], height=0.36, color="#ea580c", label="Bike / shared (not WC-verified)")
    ax_a.set_yticks(y)
    ax_a.set_yticklabels(top10["district_name_en"], fontsize=8.5)
    ax_a.set_xlabel("Corridor Length (km)", fontsize=9, color="#334155")
    ax_a.set_title("A. Verified Paths vs. Bike/Shared Evidence (Top 10)", fontsize=11, fontweight="bold", color="#0f172a", loc="left", pad=8)
    ax_a.legend(fontsize=8.2, loc="lower right", frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1")
    ax_a.grid(axis="x", linestyle=":", alpha=0.55, color="#cbd5e1")
    ax_a.set_axisbelow(True)

    # Panel B: Traffy Fondue Citizen-Reported Barriers by Category (fallback to road coverage if absent)
    ax_b = axes[0, 1]
    _clean_axes(ax_b)
    by_cat = eval_summary.get("traffy_summary", {}).get("by_category", {})
    if by_cat:
        cat_labels = {
            "vendor_encroachment": "Vendors on sidewalk",
            "missing_or_blocked_curb_ramp": "Missing / blocked curb ramp",
            "crossing_or_footbridge_hazard": "Crossing / footbridge hazard",
            "parked_vehicle_on_sidewalk": "Parked vehicles",
            "damaged_or_uneven_pavement": "Broken / uneven pavement",
            "utility_or_infrastructure_obstruction": "Utility poles / works",
            "bike_lane_obstruction": "Bike lane obstruction",
            "flooding_or_drainage_hazard": "Flooding / drainage",
        }
        items = sorted(by_cat.items(), key=lambda kv: kv[1])
        labels_b = [cat_labels.get(k, k.replace("_", " ").title()) for k, _ in items]
        vals_b = [int(v) for _, v in items]
        bars_b = ax_b.barh(labels_b, vals_b, color="#d97706", height=0.62, alpha=0.9)
        ax_b.set_xlim(0, max(vals_b) * 1.18)
        ax_b.set_xlabel("Citizen Reports (Traffy Fondue)", fontsize=9, color="#334155")
        total_tr = sum(vals_b)
        ax_b.set_title(f"B. Reported Street Barriers ({total_tr:,} Traffy Reports)", fontsize=11, fontweight="bold", color="#0f172a", loc="left", pad=8)
        for b in bars_b:
            w = b.get_width()
            ax_b.text(w + max(vals_b) * 0.015, b.get_y() + b.get_height() / 2, f"{int(w):,}", va="center", fontsize=8, color="#1e293b", fontweight="bold")
        ax_b.grid(axis="x", linestyle=":", alpha=0.55, color="#cbd5e1")
    else:
        lift = eval_summary.get("spatial_inference_lift", {})
        categories = ["Confirmed ('yes')", "Explicit ('no')", "Unknown"]
        values = [int(lift.get("total_confirmed_yes", 0) or 0), int(lift.get("explicit_osm_no", 0) or 0), int(lift.get("remaining_unknown_roads", 0) or 0)]
        bars_b = ax_b.bar(categories, values, color=["#059669", "#be123c", "#64748b"], width=0.52)
        ax_b.set_ylabel("Road Segments", fontsize=9)
        ax_b.set_title("B. Road Sidewalk Coverage", fontsize=11, fontweight="bold", color="#0f172a", loc="left", pad=8)
        for b in bars_b:
            h = b.get_height()
            ax_b.text(b.get_x() + b.get_width() / 2, h + max(values, default=1) * 0.02, f"{int(h):,}", ha="center", fontsize=8.5, fontweight="bold")
        ax_b.grid(axis="y", linestyle=":", alpha=0.55, color="#cbd5e1")
    ax_b.set_axisbelow(True)

    # Panel C: What Street Maps Miss (Raw OSM Unknown Rates %)
    ax_c = axes[1, 0]
    _clean_axes(ax_c)
    miss = error_audit.get("raw_osm_missingness_pct") or error_audit.get("attribute_missingness_pct", {})
    m_pairs = sorted(
        [
            ("Crossing kerb profile", float(miss.get("crossing_kerb_unknown_pct", 0.0))),
            ("Footway wheelchair tag", float(miss.get("footway_wheelchair_unknown_pct", 0.0))),
            ("Crossing tactile paving", float(miss.get("crossing_tactile_unknown_pct", 0.0))),
            ("Footway width (m)", float(miss.get("footway_width_unknown_pct", 0.0))),
            ("Crossing signals", float(miss.get("crossing_signals_unknown_pct", 0.0))),
            ("All-road sidewalk tag", float(miss.get("road_sidewalk_unknown_pct", 0.0))),
            ("Stairs ramp status", float(miss.get("stairs_ramp_unknown_pct", 0.0))),
            ("Footway surface", float(miss.get("footway_surface_unknown_pct", 0.0))),
            ("Arterial sidewalk tag", float(miss.get("arterial_road_sidewalk_unknown_pct", miss.get("road_sidewalk_unknown_pct", 0.0)))),
        ],
        key=lambda kv: kv[1],
    )
    m_labels = [k for k, _ in m_pairs]
    m_vals = [v for _, v in m_pairs]
    m_colors = ["#be123c" if v >= 95 else ("#0369a1" if v >= 70 else "#64748b") for v in m_vals]
    bars_c = ax_c.barh(m_labels, m_vals, color=m_colors, height=0.62)
    ax_c.set_xlim(0, 112)
    ax_c.set_xlabel("Raw OSM Unknown Rate (%)", fontsize=9, color="#334155")
    ax_c.set_title("C. What Street Maps Miss (Missing = 'Unknown')", fontsize=11, fontweight="bold", color="#0f172a", loc="left", pad=8)
    ax_c.grid(axis="x", linestyle=":", alpha=0.55, color="#cbd5e1")
    ax_c.set_axisbelow(True)
    for b in bars_c:
        w = b.get_width()
        ax_c.text(w + 1.1, b.get_y() + b.get_height() / 2, f"{w:.1f}%", va="center", fontsize=8, color="#1e293b", fontweight="medium")

    # Panel D: Real Crossing Detours (Shortest Walk vs Stair-Avoiding Estimate)
    ax_d = axes[1, 1]
    _clean_axes(ax_d)
    if not od_df.empty:
        short_names = {
            "OD_01": "Lumphini\nSW→NE",
            "OD_02": "Lumphini\nW→SE",
            "OD_03": "Chidlom\nSkywalk",
            "OD_04": "Ratchadamri\nGate",
            "OD_05": "Rama IV\nOverpass",
        }
        x = np.arange(len(od_df))
        amb_d = od_df["ambulatory_distance_m"].astype(float).values
        wc_d = od_df["wheelchair_distance_m"].astype(float).values
        ax_d.bar(x - 0.19, amb_d, width=0.36, color="#334155", label="Shortest walk (stairs incl.)")
        ax_d.bar(x + 0.19, wc_d, width=0.36, color="#059669", label="Stair-avoiding estimate")
        ax_d.set_xticks(x)
        ax_d.set_xticklabels([short_names.get(str(oid), str(oid)) for oid in od_df["od_id"]], fontsize=8.5)
        ax_d.set_ylabel("Route Distance (m)", fontsize=9, color="#334155")
        ax_d.set_ylim(0, max(float(amb_d.max()), float(wc_d.max()), 1.0) * 1.24)
        ax_d.set_title("D. Real Crossing Detours (Stairs vs. Step-Free)", fontsize=11, fontweight="bold", color="#0f172a", loc="left", pad=8)
        ax_d.legend(fontsize=8.2, loc="upper left", frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1")
        ax_d.grid(axis="y", linestyle=":", alpha=0.55, color="#cbd5e1")
        ax_d.set_axisbelow(True)
        for i, (_, row) in enumerate(od_df.iterrows()):
            if not bool(row.get("reachable_wheelchair", True)):
                ax_d.text(i + 0.19, float(amb_d[i]) * 0.15 + 22, "Blocked\n(no ramp)", ha="center", va="bottom", fontsize=7.3, color="#be123c", fontweight="bold")
            else:
                ratio = row.get("detour_ratio")
                if ratio is not None and not pd.isna(ratio) and float(ratio) > 1.05:
                    ax_d.text(i + 0.19, float(wc_d[i]) + 18, f"{float(ratio):.1f}×", ha="center", va="bottom", fontsize=7.8, color="#047857", fontweight="bold")

    fig.suptitle(
        "Bangkok Sidewalk Accessibility Explorer — Evidence, Barriers & Detours",
        fontsize=15.5,
        fontweight="bold",
        color="#0f172a",
        x=0.035,
        y=0.975,
        ha="left",
    )
    fig.text(
        0.035,
        0.942,
        "Combining OpenStreetMap geometry, citizen-reported barriers, and stair-avoiding checks reveals where maps fall short.",
        fontsize=10,
        color="#475569",
    )
    plt.tight_layout(rect=[0.02, 0.02, 0.99, 0.925])
    plt.savefig(output_path, dpi=240, facecolor="#f8fafc", bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved diagnostic 4-panel figure to %s", output_path)
    return output_path


def plot_wheelchair_vs_bicycle_and_quadrant(
    gdf_scored_districts: gpd.GeoDataFrame,
    output_path: Path = Path("reports/figures/bangkok_wheelchair_vs_bicycle_quadrant.png"),
) -> Path:
    """
    Plot 2-panel diagnostic resolving key methodological confounders:
      A. 2D Quadrant Scatter: Area Condition Score vs Map Data Coverage
      B. Stream Separation: Wheelchair Condition Score vs Bicycle Mobility Score
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = gdf_scored_districts.copy()

    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.9), dpi=240)
    fig.patch.set_facecolor("#f8fafc")

    # Panel A: 2D Quadrant (Observed Accessibility vs Mapping Completeness)
    ax1 = axes[0]
    _clean_axes(ax1)
    wc_scores = df["wheelchair_accessibility_score"] if "wheelchair_accessibility_score" in df.columns else df["accessibility_score"]
    conf_scores = df["data_confidence_score"]
    wc_med = float(wc_scores.median())
    conf_med = float(conf_scores.median())

    # Subtle quadrant tints
    ax1.axvspan(wc_med, 100, ymin=conf_med / 100.0, ymax=1.0, color="#f0f9ff", alpha=0.65, zorder=0)
    ax1.axvspan(0, wc_med, ymin=0.0, ymax=conf_med / 100.0, color="#fffbeb", alpha=0.55, zorder=0)

    quad_colors = {
        "Verified Accessible Leader": "#0369a1",
        "Mapped Priority Deficit": "#be123c",
        "Promising Under-Tagged": "#059669",
        "Data-Sparse / Needs Survey": "#d97706",
    }
    if "district_quadrant" in df.columns:
        for q_label, color in quad_colors.items():
            sub = df[df["district_quadrant"] == q_label]
            if sub.empty:
                continue
            sub_wc = sub["wheelchair_accessibility_score"] if "wheelchair_accessibility_score" in sub.columns else sub["accessibility_score"]
            ax1.scatter(sub_wc, sub["data_confidence_score"], color=color, s=74, alpha=0.9, edgecolors="#ffffff", linewidths=0.8, label=f"{q_label} ({len(sub)})", zorder=3)
    else:
        ax1.scatter(wc_scores, conf_scores, color="#0369a1", s=74, alpha=0.9, zorder=3)

    ax1.axvline(wc_med, color="#64748b", linestyle="--", linewidth=1.0, alpha=0.85, zorder=2)
    ax1.axhline(conf_med, color="#64748b", linestyle="--", linewidth=1.0, alpha=0.85, zorder=2)
    r_val = wc_scores.corr(conf_scores) if len(df) >= 2 else 0.0
    r_txt = f"{r_val:.2f}" if not pd.isna(r_val) else "n/a"

    labels_a = {
        "Samphanthawong": (6, 4),
        "Bang Rak": (6, 6),
        "Pathum Wan": (-58, -14),
        "Phra Nakhon": (-64, 6),
        "Lat Phrao": (6, -4),
        "Phra Khanong": (6, -8),
        "Nong Chok": (6, 5),
    }
    by_name = df.set_index("district_name_en")
    for dname, (dx, dy) in labels_a.items():
        if dname not in by_name.index:
            continue
        row = by_name.loc[dname]
        if isinstance(row, gpd.GeoDataFrame):
            row = row.iloc[0]
        rx = float(row["wheelchair_accessibility_score"] if "wheelchair_accessibility_score" in row else row["accessibility_score"])
        ry = float(row["data_confidence_score"])
        ax1.annotate(dname, (rx, ry), xytext=(dx, dy), textcoords="offset points", fontsize=7.6, color="#0f172a", fontweight="medium")

    ax1.set_xlim(22, 95)
    ax1.set_ylim(10, 95)
    ax1.set_xlabel("Wheelchair Condition Score (0–100)", fontsize=9.5, color="#334155")
    ax1.set_ylabel("Map Data Coverage (0–100%)", fontsize=9.5, color="#334155")
    ax1.set_title(f"A. Condition Score vs. Map Data Coverage (r = {r_txt})", fontsize=11.5, fontweight="bold", color="#0f172a", loc="left", pad=10)
    ax1.legend(fontsize=8, loc="lower right", frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1")
    ax1.grid(True, linestyle=":", alpha=0.5, color="#cbd5e1")

    # Panel B: Wheelchair Score vs Separated Bicycle Mobility Score
    ax2 = axes[1]
    _clean_axes(ax2)
    bike_scores = df["bicycle_mobility_score"] if "bicycle_mobility_score" in df.columns else pd.Series(0.0, index=df.index)
    r_wb = wc_scores.corr(bike_scores) if len(df) >= 2 else 0.0
    r_wb_txt = f"{r_wb:.2f}" if not pd.isna(r_wb) else "n/a"
    ax2.scatter(wc_scores, bike_scores, color="#7c3aed", s=74, alpha=0.86, edgecolors="#ffffff", linewidths=0.8, zorder=3)
    ax2.plot([20, 95], [20, 95], color="#94a3b8", linestyle=":", linewidth=1.1, label="1:1 parity reference", zorder=2)

    labels_b = {
        "Thawi Watthana": (-55, 6),
        "Saphan Sung": (6, 4),
        "Suan Luang": (6, -4),
        "Samphanthawong": (-74, -15),
        "Bang Rak": (4, 7),
        "Phra Nakhon": (6, 4),
    }
    for dname, (dx, dy) in labels_b.items():
        if dname not in by_name.index:
            continue
        row = by_name.loc[dname]
        if isinstance(row, gpd.GeoDataFrame):
            row = row.iloc[0]
        rx = float(row["wheelchair_accessibility_score"] if "wheelchair_accessibility_score" in row else row["accessibility_score"])
        ry = float(row.get("bicycle_mobility_score", 0.0))
        ax2.annotate(dname, (rx, ry), xytext=(dx, dy), textcoords="offset points", fontsize=7.6, color="#0f172a", fontweight="medium")

    ax2.set_xlim(22, 95)
    ax2.set_ylim(-2, 95)
    ax2.set_xlabel("Wheelchair Condition Score (0–100, Bike-Isolated)", fontsize=9.5, color="#334155")
    ax2.set_ylabel("Bicycle Mobility Score (0–100, Separate)", fontsize=9.5, color="#334155")
    ax2.set_title(f"B. Mode Separation: Wheelchair vs. Bicycle (r = {r_wb_txt})", fontsize=11.5, fontweight="bold", color="#0f172a", loc="left", pad=10)
    ax2.legend(fontsize=8.2, loc="upper left", frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1")
    ax2.grid(True, linestyle=":", alpha=0.5, color="#cbd5e1")

    fig.suptitle(
        "Methodological Guardrails: Mapping Completeness & Mode Separation",
        fontsize=15.5,
        fontweight="bold",
        color="#0f172a",
        x=0.035,
        y=0.97,
        ha="left",
    )
    fig.text(
        0.035,
        0.922,
        "Bike lanes and ramp:bicycle=yes stair channels never boost wheelchair condition scores or enter stair-avoiding path checks.",
        fontsize=9.8,
        color="#475569",
    )
    plt.tight_layout(rect=[0.02, 0.02, 0.99, 0.90])
    plt.savefig(output_path, dpi=240, facecolor="#f8fafc", bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved 2D quadrant & wheelchair-vs-bicycle plot to %s", output_path)
    return output_path
