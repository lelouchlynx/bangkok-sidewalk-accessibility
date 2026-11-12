"""
Sidewalk Semantic Segmentation & Unobstructed Width Estimation Module.

Computes pixel-level sidewalk mask ratios and estimates unobstructed physical
walkway width (meters) using camera-to-ground perspective scaling, checking
compliance against Thailand's 1.50m minimum standard (Ministerial Regulation
B.E. 2548 & B.E. 2564).
"""

from __future__ import annotations

from typing import Any, Dict

import numpy as np

MIN_REGULATORY_WIDTH_M = 1.50


def estimate_unobstructed_width_from_mask(
    sidewalk_mask: np.ndarray,
    obstacle_mask: np.ndarray | None = None,
    meters_per_pixel_at_horizon_band: float = 0.012,
) -> Dict[str, Any]:
    """
    Estimate unobstructed sidewalk width (in meters) from a binary sidewalk
    segmentation mask (H, W) and optional obstacle mask (H, W).
    """
    if sidewalk_mask.ndim != 2:
        raise ValueError("sidewalk_mask must be a 2D array (H, W).")

    sw_bool = sidewalk_mask > 0
    if obstacle_mask is not None:
        if obstacle_mask.shape != sidewalk_mask.shape:
            raise ValueError("obstacle_mask must have the same shape as sidewalk_mask.")
        clear_bool = sw_bool & (~(obstacle_mask > 0))
    else:
        clear_bool = sw_bool

    h = clear_bool.shape[0]
    # Sample measurement band in lower-middle foreground (60% to 85% of image height)
    y0, y1 = int(h * 0.60), max(int(h * 0.85), int(h * 0.60) + 1)
    band = clear_bool[y0:y1, :]

    row_pixel_widths = band.sum(axis=1)
    positive_rows = row_pixel_widths[row_pixel_widths > 0]
    if len(positive_rows) == 0:
        return {
            "sidewalk_detected": False,
            "estimated_width_m": None,
            "regulatory_compliant": "unknown",
        }

    median_px = float(np.median(positive_rows))
    est_width_m = round(median_px * meters_per_pixel_at_horizon_band, 2)
    compliant = "yes" if est_width_m >= MIN_REGULATORY_WIDTH_M else "no"

    return {
        "sidewalk_detected": True,
        "median_clear_pixels": round(median_px, 1),
        "estimated_width_m": est_width_m,
        "regulatory_compliant": compliant,
    }
