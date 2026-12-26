"""
Street-Level Imagery Clients & Manifest Loader.

Provides:
  - `MapillaryClient`: Production Mapillary Graph API v4 client honoring
    `MAPILLARY_ACCESS_TOKEN` (raises explicit error when token is missing;
    never bypasses authentication or fabricates imagery).
  - `KartaViewClient`: Token-free KartaView / OpenStreetCam v2 public API client.
  - `load_street_imagery_manifest`: Validated loader for `.csv`, `.csv.gz`,
    `.parquet`, `.geojson`, `.geojson.gz`, and `.json` imagery manifests.
"""

from __future__ import annotations

import gzip
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

MAPILLARY_API_BASE = "https://graph.mapillary.com"
MAPILLARY_TOKEN_ENV = "MAPILLARY_ACCESS_TOKEN"
KARTAVIEW_API_BASE = "https://api.openstreetcam.org/2.0"

MANIFEST_REQUIRED_COLUMNS: Tuple[str, ...] = ("image_id", "source", "lat", "lon")
MANIFEST_STANDARD_COLUMNS: Tuple[str, ...] = (
    "image_id",
    "source",
    "lat",
    "lon",
    "captured_at",
    "compass_angle",
    "is_pano",
    "image_url",
    "local_path",
    "district_name_en",
)

# Bangkok Metropolitan bounding box for sanity validation
BANGKOK_LAT_RANGE = (13.45, 14.00)
BANGKOK_LON_RANGE = (100.30, 100.98)


class MapillaryClient:
    """Production client for the Mapillary Graph API v4."""

    def __init__(
        self,
        access_token: Optional[str] = None,
        base_url: str = MAPILLARY_API_BASE,
        timeout: int = 30,
        session: Optional[requests.Session] = None,
    ) -> None:
        token = access_token if access_token is not None else os.getenv(MAPILLARY_TOKEN_ENV, "")
        token = token.strip()
        if not token:
            raise ValueError(
                f"Mapillary access token is required. Set the {MAPILLARY_TOKEN_ENV} "
                "environment variable with a valid Mapillary Graph API v4 token "
                "(https://www.mapillary.com/dashboard/developers) before calling MapillaryClient."
            )
        self._access_token = token
        self.base_url = base_url.rstrip("/")
        self.timeout = int(timeout)
        self._session = session or requests.Session()

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": f"OAuth {self._access_token}"}

    def search_images_in_bbox(
        self,
        bbox: Sequence[float],
        limit: int = 100,
        fields: Optional[Sequence[str]] = None,
        is_pano: Optional[bool] = None,
        start_captured_at: Optional[str] = None,
        end_captured_at: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Query Mapillary images within bbox `(west, south, east, north)`.
        Returns normalized manifest record dicts.
        """
        if len(bbox) != 4:
            raise ValueError("bbox must contain 4 values: (west, south, east, north).")
        west, south, east, north = (float(x) for x in bbox)
        req_fields = list(
            fields
            or (
                "id",
                "computed_geometry",
                "geometry",
                "captured_at",
                "compass_angle",
                "is_pano",
                "thumb_1024_url",
                "thumb_2048_url",
            )
        )
        params: Dict[str, Any] = {
            "bbox": f"{west},{south},{east},{north}",
            "fields": ",".join(req_fields),
            "limit": int(limit),
        }
        if is_pano is not None:
            params["is_pano"] = "true" if is_pano else "false"
        if start_captured_at:
            params["start_captured_at"] = start_captured_at
        if end_captured_at:
            params["end_captured_at"] = end_captured_at

        resp = self._session.get(
            f"{self.base_url}/images",
            params=params,
            headers=self._headers(),
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json().get("data", [])

        records: List[Dict[str, Any]] = []
        for item in data:
            geom = item.get("computed_geometry") or item.get("geometry") or {}
            coords = geom.get("coordinates") or []
            if len(coords) < 2:
                continue
            lon_v, lat_v = float(coords[0]), float(coords[1])
            records.append({
                "image_id": str(item.get("id", "")),
                "source": "mapillary",
                "lat": lat_v,
                "lon": lon_v,
                "captured_at": str(item.get("captured_at", "")),
                "compass_angle": float(item["compass_angle"]) if item.get("compass_angle") is not None else np.nan,
                "is_pano": bool(item.get("is_pano", False)),
                "image_url": str(item.get("thumb_2048_url") or item.get("thumb_1024_url") or ""),
                "local_path": "",
                "district_name_en": "unknown",
            })
        return records

    def get_image_metadata(self, image_id: str) -> Dict[str, Any]:
        """Fetch full metadata for a single Mapillary image ID."""
        params = {
            "fields": "id,computed_geometry,geometry,captured_at,compass_angle,is_pano,thumb_1024_url,thumb_2048_url,camera_type"
        }
        resp = self._session.get(
            f"{self.base_url}/{image_id}",
            params=params,
            headers=self._headers(),
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()


class KartaViewClient:
    """Token-free client for the public KartaView / OpenStreetCam v2 API."""

    def __init__(
        self,
        base_url: str = KARTAVIEW_API_BASE,
        timeout: int = 30,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = int(timeout)
        self._session = session or requests.Session()

    def search_photos_in_bbox(
        self,
        bbox: Sequence[float],
        limit: int = 100,
        page: int = 1,
    ) -> List[Dict[str, Any]]:
        """
        Query public KartaView v2 photos inside `(west, south, east, north)`.
        Returns normalized manifest record dicts.
        """
        if len(bbox) != 4:
            raise ValueError("bbox must contain 4 values: (west, south, east, north).")
        west, south, east, north = (float(x) for x in bbox)

        params = {
            "bbTopLeft": f"{north},{west}",
            "bbBottomRight": f"{south},{east}",
            "ipp": int(limit),
            "page": int(page),
        }
        resp = self._session.get(
            f"{self.base_url}/photo/",
            params=params,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        payload = resp.json()

        items = (payload.get("result") or {}).get("data") or []
        records: List[Dict[str, Any]] = []
        for item in items:
            lat_v = pd.to_numeric(item.get("lat"), errors="coerce")
            lon_v = pd.to_numeric(item.get("lng", item.get("lon")), errors="coerce")
            if pd.isna(lat_v) or pd.isna(lon_v):
                continue
            img_url = (
                item.get("fileurlLTh")
                or item.get("fileurlTh")
                or item.get("fileurlProc")
                or item.get("fileurl")
                or ""
            )
            heading = pd.to_numeric(item.get("heading"), errors="coerce")
            records.append({
                "image_id": str(item.get("id", "")),
                "source": "kartaview",
                "lat": float(lat_v),
                "lon": float(lon_v),
                "captured_at": str(item.get("shotDate") or item.get("dateAdded") or ""),
                "compass_angle": float(heading) if pd.notna(heading) else np.nan,
                "is_pano": str(item.get("projection", "")).upper() == "SPHERE",
                "image_url": str(img_url),
                "local_path": "",
                "district_name_en": "unknown",
            })
        return records


def _load_manifest_raw(path: Path) -> pd.DataFrame:
    name_lower = path.name.lower()
    if name_lower.endswith(".parquet"):
        return pd.read_parquet(path)
    if name_lower.endswith(".csv") or name_lower.endswith(".csv.gz"):
        return pd.read_csv(path, low_memory=False)
    if name_lower.endswith(".geojson.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            data = json.load(fh)
        features = data.get("features", [])
        if not features:
            return pd.DataFrame(columns=list(MANIFEST_STANDARD_COLUMNS))
        gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
        if "lat" not in gdf.columns:
            gdf["lat"] = gdf.geometry.y
        if "lon" not in gdf.columns:
            gdf["lon"] = gdf.geometry.x
        return pd.DataFrame(gdf.drop(columns=["geometry"], errors="ignore"))
    if name_lower.endswith(".geojson"):
        gdf = gpd.read_file(path)
        if gdf.empty:
            return pd.DataFrame(columns=list(MANIFEST_STANDARD_COLUMNS))
        if gdf.crs is not None and str(gdf.crs).upper() != "EPSG:4326":
            gdf = gdf.to_crs("EPSG:4326")
        if "lat" not in gdf.columns:
            gdf["lat"] = gdf.geometry.y
        if "lon" not in gdf.columns:
            gdf["lon"] = gdf.geometry.x
        return pd.DataFrame(gdf.drop(columns=["geometry"], errors="ignore"))
    if name_lower.endswith(".json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return pd.DataFrame(payload)
        if isinstance(payload, dict):
            if "data" in payload and isinstance(payload["data"], list):
                return pd.DataFrame(payload["data"])
            if "images" in payload and isinstance(payload["images"], list):
                return pd.DataFrame(payload["images"])
        raise ValueError(f"Unsupported JSON manifest structure in {path}")
    raise ValueError(f"Unsupported street imagery manifest format: {path}")


def load_street_imagery_manifest(
    path: Path | str,
    filter_bangkok_bbox: bool = True,
) -> pd.DataFrame:
    """
    Load and normalize a street-level imagery manifest from `.csv`, `.csv.gz`,
    `.parquet`, `.geojson`, `.geojson.gz`, or `.json`.

    Validates required columns (`image_id`, `source`, `lat`, `lon`), coerces
    coordinates, removes empty/invalid coordinates, and optionally filters to
    the Bangkok bounding box.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Street imagery manifest not found: {p}")

    df = _load_manifest_raw(p)
    if df.empty:
        return pd.DataFrame(columns=list(MANIFEST_STANDARD_COLUMNS))

    # Normalize common alias column names before validating
    if "lon" not in df.columns and "lng" in df.columns:
        df["lon"] = df["lng"]
    if "lat" not in df.columns and "latitude" in df.columns:
        df["lat"] = df["latitude"]
    if "lon" not in df.columns and "longitude" in df.columns:
        df["lon"] = df["longitude"]
    if "image_id" not in df.columns and "id" in df.columns:
        df["image_id"] = df["id"]

    missing = [c for c in MANIFEST_REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Street imagery manifest {p} is missing required columns: {missing}")

    df = df.copy()
    df["image_id"] = df["image_id"].astype(str).str.strip()
    df["source"] = df["source"].astype(str).str.strip().str.lower()
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")

    valid_mask = (
        (df["image_id"] != "")
        & df["lat"].notna()
        & df["lon"].notna()
        & np.isfinite(df["lat"])
        & np.isfinite(df["lon"])
    )
    if filter_bangkok_bbox:
        valid_mask &= (
            df["lat"].between(BANGKOK_LAT_RANGE[0], BANGKOK_LAT_RANGE[1])
            & df["lon"].between(BANGKOK_LON_RANGE[0], BANGKOK_LON_RANGE[1])
        )
    else:
        valid_mask &= ~((df["lat"] == 0.0) & (df["lon"] == 0.0))

    df = df.loc[valid_mask].reset_index(drop=True)

    # Ensure standard optional columns exist cleanly
    if "captured_at" not in df.columns:
        df["captured_at"] = ""
    if "compass_angle" not in df.columns:
        df["compass_angle"] = np.nan
    else:
        df["compass_angle"] = pd.to_numeric(df["compass_angle"], errors="coerce")
    if "is_pano" not in df.columns:
        df["is_pano"] = False
    else:
        df["is_pano"] = df["is_pano"].fillna(False).astype(bool)
    if "image_url" not in df.columns:
        df["image_url"] = ""
    if "local_path" not in df.columns:
        df["local_path"] = ""
    if "district_name_en" not in df.columns:
        df["district_name_en"] = "unknown"

    ordered = list(MANIFEST_STANDARD_COLUMNS) + [c for c in df.columns if c not in MANIFEST_STANDARD_COLUMNS]
    return df[ordered]
