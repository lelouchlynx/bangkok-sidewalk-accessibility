"""
Real Computer Vision Inference & Artifact Loading Module.

Provides:
  - `load_real_cv_detections(path)` for `.geojson`, `.geojson.gz`, and `.parquet`
  - `load_osm_tag_enrichment(path)` for `.parquet`, `.csv.gz`, and `.csv`
  - `SidewalkMultitaskInference` local CPU wrapper for trained ONNX
    (`models/bangkok_sidewalk_multitask_v1.onnx`) or PyTorch (`.pt`) models.

Strictly real-data only: never fabricates detections, tags, or predictions when
a model artifact or runtime dependency is unavailable.
"""

from __future__ import annotations

import gzip
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import geopandas as gpd
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

WGS84_CRS = "EPSG:4326"
DEFAULT_ONNX_MODEL_PATH = Path("models/bangkok_sidewalk_multitask_v1.onnx")
DEFAULT_TORCH_MODEL_PATH = Path("models/bangkok_sidewalk_multitask_v1.pt")

ML_ENRICHMENT_COLUMNS: tuple[str, ...] = (
    "ml_predicted_width_m",
    "ml_curb_ramp_prob",
    "ml_tactile_paving_prob",
    "ml_enrichment_confidence",
)


def _normalize_cv_detections_gdf(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    if gdf.empty:
        return gpd.GeoDataFrame(
            columns=[
                "detection_id",
                "image_id",
                "source",
                "has_curb_ramp",
                "tactile_paving",
                "estimated_width_m",
                "obstacle_count",
                "blocked_walkway",
                "confidence",
                "geometry",
            ],
            crs=WGS84_CRS,
        )

    out = gdf.copy()
    if out.crs is None:
        out = out.set_crs(WGS84_CRS)
    elif str(out.crs).upper() != WGS84_CRS:
        out = out.to_crs(WGS84_CRS)

    if "detection_id" not in out.columns:
        out["detection_id"] = [f"cv_{i}" for i in range(len(out))]
    if "image_id" not in out.columns:
        out["image_id"] = ""
    if "source" not in out.columns:
        out["source"] = "cv_inference"
    if "estimated_width_m" not in out.columns and "width_m" in out.columns:
        out["estimated_width_m"] = pd.to_numeric(out["width_m"], errors="coerce")
    elif "estimated_width_m" in out.columns:
        out["estimated_width_m"] = pd.to_numeric(out["estimated_width_m"], errors="coerce")
    else:
        out["estimated_width_m"] = np.nan

    if "has_curb_ramp" not in out.columns:
        out["has_curb_ramp"] = False
    else:
        out["has_curb_ramp"] = out["has_curb_ramp"].fillna(False).astype(bool)

    if "tactile_paving" not in out.columns:
        out["tactile_paving"] = "unknown"
    else:
        out["tactile_paving"] = out["tactile_paving"].fillna("unknown").astype(str).str.lower()

    if "obstacle_count" not in out.columns:
        out["obstacle_count"] = 0
    else:
        out["obstacle_count"] = pd.to_numeric(out["obstacle_count"], errors="coerce").fillna(0).astype(int)

    if "blocked_walkway" not in out.columns:
        out["blocked_walkway"] = False
    else:
        out["blocked_walkway"] = out["blocked_walkway"].fillna(False).astype(bool)

    if "confidence" not in out.columns:
        out["confidence"] = np.nan
    else:
        out["confidence"] = pd.to_numeric(out["confidence"], errors="coerce")

    return out


def load_real_cv_detections(path: Path | str) -> gpd.GeoDataFrame:
    """
    Load real street-imagery CV detections from `.geojson`, `.geojson.gz`, or `.parquet`.
    Returns a normalized EPSG:4326 GeoDataFrame without fabricating any rows.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Real CV detections file not found: {p}")

    name_lower = p.name.lower()
    if name_lower.endswith(".geojson.gz"):
        with gzip.open(p, "rt", encoding="utf-8") as fh:
            payload = json.load(fh)
        features = payload.get("features", [])
        if not features:
            return _normalize_cv_detections_gdf(gpd.GeoDataFrame())
        gdf = gpd.GeoDataFrame.from_features(features, crs=WGS84_CRS)
        return _normalize_cv_detections_gdf(gdf)

    if name_lower.endswith(".geojson") or name_lower.endswith(".json"):
        gdf = gpd.read_file(p)
        return _normalize_cv_detections_gdf(gdf)

    if name_lower.endswith(".parquet"):
        try:
            gdf = gpd.read_parquet(p)
        except Exception:
            from shapely.geometry import Point

            df = pd.read_parquet(p)
            if df.empty:
                return _normalize_cv_detections_gdf(gpd.GeoDataFrame())
            if "lat" not in df.columns or "lon" not in df.columns:
                raise ValueError(f"Parquet CV detections file {p} lacks geometry and lat/lon columns.")
            lat_s = pd.to_numeric(df["lat"], errors="coerce")
            lon_s = pd.to_numeric(df["lon"], errors="coerce")
            valid = lat_s.notna() & lon_s.notna()
            sub = df.loc[valid].copy()
            gdf = gpd.GeoDataFrame(sub, geometry=[Point(xy) for xy in zip(lon_s.loc[valid], lat_s.loc[valid])], crs=WGS84_CRS)
        return _normalize_cv_detections_gdf(gdf)

    raise ValueError(f"Unsupported CV detections format: {p}")


def load_osm_tag_enrichment(path: Path | str) -> pd.DataFrame:
    """
    Load ML-predicted OSM tag enrichment predictions from `.parquet`, `.csv.gz`,
    or `.csv`. Preserves strict separation from measured OSM attributes.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"OSM tag enrichment file not found: {p}")

    name_lower = p.name.lower()
    if name_lower.endswith(".parquet"):
        df = pd.read_parquet(p)
    elif name_lower.endswith(".csv") or name_lower.endswith(".csv.gz"):
        df = pd.read_csv(p, low_memory=False)
    else:
        raise ValueError(f"Unsupported OSM tag enrichment format: {p}")

    if df.empty:
        return pd.DataFrame(columns=["feature_id", *ML_ENRICHMENT_COLUMNS])

    if "feature_id" not in df.columns:
        raise ValueError(f"OSM tag enrichment file {p} must contain a 'feature_id' column.")

    out = df.copy()
    out["feature_id"] = out["feature_id"].astype(str)
    for col in ML_ENRICHMENT_COLUMNS:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


class SidewalkMultitaskInference:
    """
    Graceful CPU inference wrapper for the Bangkok multitask sidewalk model.

    Attempts to load an ONNX model via `onnxruntime` (preferred for low-RAM CPU
    deployment) or falls back to a PyTorch `.pt` checkpoint via `torch`.
    When neither the trained model artifact nor runtime library is present,
    the wrapper stays inactive (`available=False`) and raises explicit errors
    on `predict_image` / `predict_batch` instead of returning mock predictions.
    """

    def __init__(
        self,
        model_path: Optional[Path | str] = None,
        onnx_model_path: Path | str = DEFAULT_ONNX_MODEL_PATH,
        torch_model_path: Path | str = DEFAULT_TORCH_MODEL_PATH,
        device: str = "cpu",
    ) -> None:
        self.device = device
        self.backend: Optional[str] = None
        self.model_path: Optional[Path] = None
        self.load_error: Optional[str] = None
        self._session: Any = None
        self._torch_model: Any = None
        self._input_name: Optional[str] = None

        candidates: List[Path] = []
        if model_path is not None:
            candidates.append(Path(model_path))
        else:
            candidates.extend([Path(onnx_model_path), Path(torch_model_path)])

        self._try_load(candidates)

    def _try_load(self, candidates: Sequence[Path]) -> None:
        existing = [p for p in candidates if p.exists()]
        if not existing:
            checked = ", ".join(str(p) for p in candidates)
            self.load_error = f"No trained model artifact found (checked: {checked})."
            return

        errors: List[str] = []
        for path in existing:
            suffix = path.suffix.lower()
            if suffix == ".onnx":
                try:
                    import onnxruntime as ort  # type: ignore

                    self._session = ort.InferenceSession(
                        str(path),
                        providers=["CPUExecutionProvider"],
                    )
                    self._input_name = self._session.get_inputs()[0].name
                    self.backend = "onnxruntime"
                    self.model_path = path
                    self.load_error = None
                    logger.info("Loaded ONNX sidewalk model from %s", path)
                    return
                except ImportError:
                    errors.append(f"onnxruntime is not installed (cannot load {path}).")
                except Exception as exc:
                    errors.append(f"Failed to load ONNX model {path}: {exc}")
            elif suffix in (".pt", ".pth"):
                try:
                    import torch  # type: ignore

                    model = torch.jit.load(str(path), map_location=self.device)
                    model.eval()
                    self._torch_model = model
                    self.backend = "torch"
                    self.model_path = path
                    self.load_error = None
                    logger.info("Loaded TorchScript sidewalk model from %s", path)
                    return
                except ImportError:
                    errors.append(f"torch is not installed (cannot load {path}).")
                except Exception as exc:
                    errors.append(f"Failed to load PyTorch model {path}: {exc}")
            else:
                errors.append(f"Unsupported model suffix '{suffix}' for {path}.")

        self.load_error = " | ".join(errors) if errors else "Unable to initialize model."

    @property
    def available(self) -> bool:
        return self.backend is not None

    def is_available(self) -> bool:
        return self.available

    def describe(self) -> Dict[str, Any]:
        return {
            "available": self.available,
            "backend": self.backend,
            "model_path": str(self.model_path) if self.model_path is not None else None,
            "device": self.device,
            "load_error": self.load_error,
        }

    def predict_batch(self, images: np.ndarray) -> Dict[str, Any]:
        """
        Run local CPU inference on a float32 NCHW batch array `(N, C, H, W)`.
        Raises `RuntimeError` explicitly when no model/runtime is loaded.
        """
        if not self.available:
            raise RuntimeError(
                f"SidewalkMultitaskInference is unavailable: {self.load_error}"
            )

        arr = np.asarray(images, dtype=np.float32)
        if arr.ndim == 3:
            arr = arr[np.newaxis, ...]
        if arr.ndim != 4:
            raise ValueError(f"Expected 4D batch array (N, C, H, W), got shape {arr.shape}.")

        if self.backend == "onnxruntime":
            assert self._session is not None and self._input_name is not None
            outputs = self._session.run(None, {self._input_name: arr})
            out_names = [o.name for o in self._session.get_outputs()]
            return {name: val for name, val in zip(out_names, outputs)}

        if self.backend == "torch":
            import torch  # type: ignore

            assert self._torch_model is not None
            with torch.inference_mode():
                tensor = torch.from_numpy(arr).to(self.device)
                raw_out = self._torch_model(tensor)
            if isinstance(raw_out, dict):
                return {str(k): v.detach().cpu().numpy() for k, v in raw_out.items()}
            if isinstance(raw_out, (tuple, list)):
                return {f"output_{i}": v.detach().cpu().numpy() for i, v in enumerate(raw_out)}
            return {"output_0": raw_out.detach().cpu().numpy()}

        raise RuntimeError(f"Unsupported backend state: {self.backend}")

    def predict_image(self, image: np.ndarray) -> Dict[str, Any]:
        """Run inference on a single CHW or HWC float/uint8 image array."""
        arr = np.asarray(image, dtype=np.float32)
        if arr.ndim != 3:
            raise ValueError(f"Expected 3D image array, got shape {arr.shape}.")
        if arr.max() > 1.0:
            arr = arr / 255.0
        # Convert HWC -> CHW if last dimension looks like channels
        if arr.shape[-1] in (1, 3, 4) and arr.shape[0] not in (1, 3, 4):
            arr = np.transpose(arr, (2, 0, 1))
        return self.predict_batch(arr[np.newaxis, ...])
