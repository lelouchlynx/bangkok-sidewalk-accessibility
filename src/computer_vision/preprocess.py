"""
Street-Level Imagery Preprocessing Module (Computer Vision Pipeline).

Provides image normalization, perspective ROI cropping for sidewalk corridors,
and Mapillary/Traffy Fondue metadata validation.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np


def normalize_image_array(img: np.ndarray) -> np.ndarray:
    """Normalize an uint8 RGB image array (H, W, 3) to float32 [0.0, 1.0]."""
    if img.ndim != 3 or img.shape[2] != 3:
        raise ValueError(f"Expected (H, W, 3) RGB image array, got shape {img.shape}")
    arr = img.astype(np.float32)
    if arr.max() > 1.0:
        arr /= 255.0
    return np.clip(arr, 0.0, 1.0)


def extract_lower_roadway_roi(
    img: np.ndarray,
    vertical_crop_ratio: Tuple[float, float] = (0.35, 1.0),
) -> np.ndarray:
    """Crop the lower street-level region of interest containing sidewalks and curbs."""
    h = img.shape[0]
    y0 = max(int(round(h * vertical_crop_ratio[0])), 0)
    y1 = min(int(round(h * vertical_crop_ratio[1])), h)
    if y0 >= y1:
        raise ValueError("Invalid vertical_crop_ratio bounds.")
    return img[y0:y1, :, :]


def validate_imagery_metadata(meta: Dict[str, Any]) -> Dict[str, Any]:
    """Validate street-level image metadata (coordinates, compass angle, capture timestamp)."""
    lat = meta.get("lat")
    lon = meta.get("lon")
    if lat is None or lon is None:
        raise ValueError("Image metadata missing 'lat' or 'lon'.")
    if not (13.40 <= float(lat) <= 14.05 and 100.30 <= float(lon) <= 101.00):
        raise ValueError(f"Coordinates ({lat}, {lon}) outside Greater Bangkok bounding box.")
    return {
        "image_id": str(meta.get("image_id", "unknown")),
        "lat": float(lat),
        "lon": float(lon),
        "compass_angle": float(meta.get("compass_angle", 0.0)),
        "valid": True,
    }
