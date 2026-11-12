"""
Computer Vision Evaluation Metrics Module.

Computes mask Intersection-over-Union (IoU), binary classification precision/recall/F1,
and sidewalk width Mean Absolute Error (MAE in meters).
"""

from __future__ import annotations

from typing import Dict, Sequence

import numpy as np


def compute_mask_iou(pred_mask: np.ndarray, true_mask: np.ndarray) -> float:
    """Compute binary Intersection-over-Union (IoU) between two 2D masks."""
    p = pred_mask > 0
    t = true_mask > 0
    inter = float(np.logical_and(p, t).sum())
    union = float(np.logical_or(p, t).sum())
    if union == 0.0:
        return 1.0
    return round(inter / union, 4)


def compute_width_estimation_errors(
    pred_widths_m: Sequence[float],
    true_widths_m: Sequence[float],
) -> Dict[str, float]:
    """Compute MAE, RMSE, and 1.50m regulatory threshold accuracy for width estimates."""
    p = np.asarray(pred_widths_m, dtype=float)
    t = np.asarray(true_widths_m, dtype=float)
    if len(p) != len(t) or len(p) == 0:
        raise ValueError("pred_widths_m and true_widths_m must have equal non-zero length.")

    diff = np.abs(p - t)
    mae = float(np.mean(diff))
    rmse = float(np.sqrt(np.mean((p - t) ** 2)))
    reg_acc = float(np.mean((p >= 1.50) == (t >= 1.50)))

    return {
        "mae_m": round(mae, 4),
        "rmse_m": round(rmse, 4),
        "regulatory_threshold_accuracy": round(reg_acc, 4),
    }
