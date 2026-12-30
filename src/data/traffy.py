"""
Traffy Fondue Real Complaint Loader, Normalizer, Classifier, and Spatial Snapper.

Supports:
  - Official Bangkok Traffy Fondue CSV dumps (`bangkok_traffy.csv`) with chunked streaming
  - Public Traffy search API GeoJSON/JSON payloads
  - Kaggle CSV export variants
  - Processed `.sqlite`, `.geojson`, `.geojson.gz`, `.parquet`, and `.csv` layers

Strictly uses real records (zero fabricated complaints). Classifies Thai and English
text into 8 standardized sidewalk, accessibility, and bike-lane obstacle categories.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BANGKOK_UTM_CRS = "EPSG:32647"
WGS84_CRS = "EPSG:4326"

# Inclusive Bangkok Metropolitan bounding box for coordinate validation
BANGKOK_LAT_MIN = 13.45
BANGKOK_LAT_MAX = 14.00
BANGKOK_LON_MIN = 100.30
BANGKOK_LON_MAX = 100.98

STANDARD_OBSTACLE_CATEGORIES: Tuple[str, ...] = (
    "vendor_encroachment",
    "parked_vehicle_on_sidewalk",
    "damaged_or_uneven_pavement",
    "utility_or_infrastructure_obstruction",
    "missing_or_blocked_curb_ramp",
    "flooding_or_drainage_hazard",
    "crossing_or_footbridge_hazard",
    "bike_lane_obstruction",
)

# Priority-ordered rules: (category, base_severity, thai_and_english_keywords)
# Ordered from most specific accessibility/mobility hazards to general surface hazards.
_CATEGORY_RULES: List[Tuple[str, float, Tuple[str, ...]]] = [
    (
        "missing_or_blocked_curb_ramp",
        0.90,
        (
            "ทางลาด",
            "วีลแชร์",
            "รถเข็น",
            "คนพิการ",
            "ผู้พิการ",
            "ผู้สูงอายุ",
            "อารยสถาปัตย์",
            "เบรลล์",
            "เบลล์",
            "บล็อกนำทาง",
            "ทางเดินคนตาบอด",
            "ขอบทาง",
            "curb ramp",
            "kerb ramp",
            "wheelchair",
            "tactile paving",
            "blind path",
            "accessible ramp",
            "disabled ramp",
            "missing ramp",
            "blocked ramp",
            "no ramp",
            "drop curb",
            "universal design",
        ),
    ),
    (
        "bike_lane_obstruction",
        0.65,
        (
            "เลนจักรยาน",
            "ทางจักรยาน",
            "ไบค์เลน",
            "ช่องจักรยาน",
            "จักรยาน",
            "bike lane",
            "cycle lane",
            "bicycle lane",
            "cycleway",
            "bike path",
            "bicycle path",
        ),
    ),
    (
        "crossing_or_footbridge_hazard",
        0.80,
        (
            "ทางม้าลาย",
            "สะพานลอย",
            "ข้ามถนน",
            "คนข้าม",
            "สัญญาณไฟคนข้าม",
            "ไฟข้ามถนน",
            "zebra crossing",
            "pedestrian crossing",
            "crosswalk",
            "footbridge",
            "overpass",
            "skywalk",
            "pedestrian signal",
        ),
    ),
    (
        "parked_vehicle_on_sidewalk",
        0.80,
        (
            "จอดบนทางเท้า",
            "จอดรถบนทางเท้า",
            "จอดกีดขวางทางเท้า",
            "ขับบนทางเท้า",
            "ขี่บนทางเท้า",
            "วิ่งบนทางเท้า",
            "มอเตอร์ไซค์บนทางเท้า",
            "มอไซต์บนทางเท้า",
            "จยย.บนทางเท้า",
            "จยย บนทางเท้า",
            "วินมอเตอร์ไซค์บนทางเท้า",
            "รถจอดบนฟุตบาท",
            "จอดบนฟุตบาท",
            "ขับบนฟุตบาท",
            "ขี่บนฟุตบาท",
            "parked on sidewalk",
            "parking on sidewalk",
            "motorcycle on sidewalk",
            "motorbike on sidewalk",
            "driving on sidewalk",
            "riding on sidewalk",
            "car on footpath",
            "vehicle on sidewalk",
            "vehicle on footpath",
            "illegal parking on pavement",
        ),
    ),
    (
        "vendor_encroachment",
        0.72,
        (
            "หาบเร่",
            "แผงลอย",
            "ร้านค้าล้ำ",
            "ตั้งโต๊ะบนทางเท้า",
            "ตั้งของบนทางเท้า",
            "วางของบนทางเท้า",
            "ขายของบนทางเท้า",
            "ขายของบนฟุตบาท",
            "วางของบนฟุตบาท",
            "ลุกล้ำทางเท้า",
            "รุกล้ำทางเท้า",
            "กีดขวางทางเท้า",
            "กีดขวางฟุตบาท",
            "street vendor",
            "food stall",
            "vendor stall",
            "hawker",
            "sidewalk vendor",
            "encroachment",
            "encroaching",
            "blocking sidewalk",
            "blocked sidewalk",
            "blocking footpath",
            "tables on sidewalk",
            "merchandise on sidewalk",
        ),
    ),
    (
        "utility_or_infrastructure_obstruction",
        0.70,
        (
            "เสาไฟฟ้าบนทางเท้า",
            "เสาไฟกีดขวาง",
            "ตู้ไฟบนทางเท้า",
            "ตู้โทรศัพท์",
            "สายไฟห้อย",
            "สายไฟร่วง",
            "สายสื่อสาร",
            "ป้ายโฆษณาบนทางเท้า",
            "ป้ายกีดขวาง",
            "แบริเออร์",
            "สิ่งกีดขวางทางเท้า",
            "ก่อสร้างบนทางเท้า",
            "วัสดุก่อสร้าง",
            "เสาป้าย",
            "utility pole",
            "electric pole",
            "electrical box",
            "cable hanging",
            "power line",
            "signboard",
            "billboard blocking",
            "bollard",
            "construction barrier",
            "scaffolding on sidewalk",
            "infrastructure obstruction",
        ),
    ),
    (
        "flooding_or_drainage_hazard",
        0.75,
        (
            "น้ำท่วมทางเท้า",
            "น้ำขังทางเท้า",
            "น้ำท่วมฟุตบาท",
            "น้ำขังฟุตบาท",
            "ท่อระบายน้ำชำรุด",
            "ฝาท่อชำรุด",
            "ฝาท่อหาย",
            "ฝาท่อพัง",
            "ฝาท่อเปิด",
            "ตะแกรงท่อ",
            "ตกท่อ",
            "flooded sidewalk",
            "flooding on sidewalk",
            "standing water on sidewalk",
            "waterlogged footpath",
            "open manhole",
            "broken manhole",
            "missing manhole",
            "broken drain",
            "drainage grate",
            "drain cover",
        ),
    ),
    (
        "damaged_or_uneven_pavement",
        0.74,
        (
            "ทางเท้าชำรุด",
            "ทางเท้าพัง",
            "ฟุตบาทพัง",
            "ฟุตบาทชำรุด",
            "กระเบื้องทางเท้า",
            "กระเบื้องหลุด",
            "กระเบื้องแตก",
            "กระเบื้องกระดก",
            "แผ่นปูทางเท้า",
            "ผิวทางเท้า",
            "ทางเท้าเป็นหลุม",
            "ทางเท้าทรุด",
            "ทางเท้าต่างระดับ",
            "ทางเท้าไม่เรียบ",
            "หลุมบนทางเท้า",
            "หลุมบนฟุตบาท",
            "broken sidewalk",
            "damaged sidewalk",
            "uneven pavement",
            "uneven sidewalk",
            "broken pavement",
            "cracked pavement",
            "loose tile",
            "broken tile",
            "pothole on sidewalk",
            "damaged footpath",
            "tripping hazard",
        ),
    ),
]

# Contextual keywords used when ticket_type already indicates sidewalk/footpath
_SIDEWALK_TYPE_HINTS: Tuple[str, ...] = (
    "ทางเท้า",
    "ฟุตบาท",
    "คนเดิน",
    "ทางเดิน",
    "วีลแชร์",
    "ผู้พิการ",
    "คนพิการ",
    "จักรยาน",
    "สะพานลอย",
    "ทางม้าลาย",
    "sidewalk",
    "footpath",
    "pavement",
    "pedestrian",
    "walkway",
    "wheelchair",
    "accessibility",
    "bicycle",
    "bike",
    "crossing",
    "footbridge",
)

# Secondary fallback keywords when ticket_type confirms sidewalk context
_SIDEWALK_FALLBACK_KEYWORDS: List[Tuple[str, float, Tuple[str, ...]]] = [
    ("flooding_or_drainage_hazard", 0.68, ("น้ำท่วม", "น้ำขัง", "ท่อ", "ฝาท่อ", "flood", "drain", "manhole", "water")),
    ("parked_vehicle_on_sidewalk", 0.72, ("จอดรถ", "จอดกีดขวาง", "มอเตอร์ไซค์", "มอไซต์", "จยย", "parked", "motorcycle", "motorbike", "ขับขี่")),
    ("vendor_encroachment", 0.66, ("ขายของ", "ตั้งร้าน", "ตั้งของ", "วางของ", "แผง", "vendor", "stall", "table", "chair", "shop")),
    ("utility_or_infrastructure_obstruction", 0.64, ("เสาไฟ", "เสา", "สายไฟ", "ป้าย", "ตู้ไฟ", "ก่อสร้าง", "กีดขวาง", "pole", "cable", "sign", "barrier", "construction", "tree")),
    ("damaged_or_uneven_pavement", 0.66, ("ชำรุด", "พัง", "แตก", "หลุม", "ทรุด", "หลุด", "กระเบื้อง", "ไม่เรียบ", "ต่างระดับ", "broken", "crack", "damage", "hole", "uneven", "tile")),
]

# Severity modifiers (additive adjustments clipped to [0.0, 1.0])
_HIGH_SEVERITY_MODIFIERS: Tuple[str, ...] = (
    "อุบัติเหตุ",
    "ล้ม",
    "บาดเจ็บ",
    "อันตรายมาก",
    "ผ่านไม่ได้",
    "เดินไม่ได้",
    "ปิดทาง",
    "มิด",
    "ทั้งทาง",
    "ทั้งหมด",
    "ด่วน",
    "วีลแชร์",
    "รถเข็น",
    "คนตาบอด",
    "ผู้สูงอายุ",
    "wheelchair",
    "completely blocked",
    "impassable",
    "cannot pass",
    "accident",
    "injured",
    "injury",
    "dangerous",
    "severe",
    "urgent",
)

_LOW_SEVERITY_MODIFIERS: Tuple[str, ...] = (
    "เล็กน้อย",
    "บางจุด",
    "minor",
    "slightly",
    "small",
)

_CLOSED_STATES = frozenset({
    "เสร็จสิ้น",
    "ดำเนินการเสร็จสิ้น",
    "ปิดงาน",
    "resolved",
    "closed",
    "done",
    "completed",
    "finished",
})

SQLITE_OBSTACLES_COLUMNS: Tuple[str, ...] = (
    "id",
    "source",
    "category",
    "district_name_en",
    "state",
    "timestamp",
    "description",
    "photo_url",
    "lat",
    "lon",
    "severity",
    "is_open",
)


def classify_traffy_obstacle(comment: str, ticket_type: str = "") -> Tuple[Optional[str], float]:
    """
    Classify a real Traffy Fondue complaint into one of 8 standardized obstacle
    categories using Thai + English keywords.

    Returns:
        (category, severity) where severity is in [0.0, 1.0],
        or (None, 0.0) if the ticket is not relevant to sidewalk, accessibility,
        crossing, or bike-lane infrastructure.
    """
    comment_text = "" if comment is None else str(comment).strip().lower()
    type_text = "" if ticket_type is None else str(ticket_type).strip().lower()
    combined = f"{type_text} {comment_text}".strip()
    if not combined:
        return None, 0.0

    matched_category: Optional[str] = None
    base_severity = 0.0

    for category, sev, keywords in _CATEGORY_RULES:
        if any(kw in combined for kw in keywords):
            matched_category = category
            base_severity = sev
            break

    # Secondary check: if ticket_type explicitly mentions sidewalk/pedestrian/bike,
    # match shorter generic hazard terms inside the comment.
    if matched_category is None and any(hint in type_text for hint in _SIDEWALK_TYPE_HINTS):
        for category, sev, keywords in _SIDEWALK_FALLBACK_KEYWORDS:
            if any(kw in combined for kw in keywords):
                matched_category = category
                base_severity = sev
                break
        if matched_category is None and any(k in type_text for k in ("จักรยาน", "bike", "bicycle")):
            matched_category = "bike_lane_obstruction"
            base_severity = 0.60
        elif matched_category is None and any(k in type_text for k in ("สะพานลอย", "ทางม้าลาย", "crossing", "footbridge")):
            matched_category = "crossing_or_footbridge_hazard"
            base_severity = 0.72
        elif matched_category is None and any(k in type_text for k in ("ทางเท้า", "ฟุตบาท", "sidewalk", "footpath")):
            # Generic sidewalk complaint without specific hazard keyword
            matched_category = "damaged_or_uneven_pavement"
            base_severity = 0.55

    if matched_category is None:
        return None, 0.0

    severity = base_severity
    if any(mod in combined for mod in _HIGH_SEVERITY_MODIFIERS):
        severity += 0.12
    if any(mod in combined for mod in _LOW_SEVERITY_MODIFIERS):
        severity -= 0.10

    severity = round(float(np.clip(severity, 0.10, 1.00)), 4)
    return matched_category, severity


def _parse_lat_lon_from_row(row: Dict[str, Any]) -> Tuple[Optional[float], Optional[float]]:
    """Parse (lat, lon) from official CSV 'coords', GeoJSON dict, or explicit lat/lon columns."""
    # Direct numeric columns
    for lat_key, lon_key in (("lat", "lon"), ("latitude", "longitude"), ("LAT", "LON"), ("y", "x")):
        if lat_key in row and lon_key in row:
            lat_val = pd.to_numeric(row.get(lat_key), errors="coerce")
            lon_val = pd.to_numeric(row.get(lon_key), errors="coerce")
            if pd.notna(lat_val) and pd.notna(lon_val):
                return float(lat_val), float(lon_val)

    # Traffy official CSV 'coords' format is usually "lon,lat"
    coords = row.get("coords")
    if coords is not None and not (isinstance(coords, float) and np.isnan(coords)):
        if isinstance(coords, (list, tuple)) and len(coords) >= 2:
            lon_val = pd.to_numeric(coords[0], errors="coerce")
            lat_val = pd.to_numeric(coords[1], errors="coerce")
            if pd.notna(lat_val) and pd.notna(lon_val):
                return float(lat_val), float(lon_val)
        else:
            parts = [p.strip() for p in re.split(r"[,;\s]+", str(coords).strip()) if p.strip()]
            if len(parts) >= 2:
                v0 = pd.to_numeric(parts[0], errors="coerce")
                v1 = pd.to_numeric(parts[1], errors="coerce")
                if pd.notna(v0) and pd.notna(v1):
                    # Bangkok lon ~100.x, lat ~13.x — auto-orient safely
                    if 95.0 <= float(v0) <= 106.0 and 5.0 <= float(v1) <= 21.0:
                        return float(v1), float(v0)
                    if 5.0 <= float(v0) <= 21.0 and 95.0 <= float(v1) <= 106.0:
                        return float(v0), float(v1)
                    return float(v1), float(v0)

    return None, None


def _is_valid_bangkok_coord(lat: Optional[float], lon: Optional[float]) -> bool:
    if lat is None or lon is None:
        return False
    if np.isnan(lat) or np.isnan(lon) or not np.isfinite(lat) or not np.isfinite(lon):
        return False
    return (BANGKOK_LAT_MIN <= lat <= BANGKOK_LAT_MAX) and (BANGKOK_LON_MIN <= lon <= BANGKOK_LON_MAX)


def _is_open_state(state: Any) -> int:
    if state is None or (isinstance(state, float) and np.isnan(state)):
        return 1
    s = str(state).strip().lower()
    if not s:
        return 1
    return 0 if s in _CLOSED_STATES else 1


def normalize_traffy_records(
    df_raw: pd.DataFrame,
    source_name: str = "traffy_fondue",
    filter_bangkok_bbox: bool = True,
) -> gpd.GeoDataFrame:
    """
    Normalize raw Traffy DataFrame (official CSV, public API, or Kaggle schema)
    into the standardized obstacle GeoDataFrame in EPSG:4326.
    """
    if df_raw.empty:
        return _empty_obstacles_gdf()

    records: List[Dict[str, Any]] = []
    for i, row in enumerate(df_raw.to_dict(orient="records")):
        ticket_id = row.get("id") or row.get("ticket_id") or row.get("message_id") or f"traffy_{i}"
        comment = row.get("description") if row.get("description") is not None else row.get("comment", "")
        ticket_type = row.get("ticket_type") if row.get("ticket_type") is not None else row.get("type", "")
        if pd.isna(comment):
            comment = ""
        if pd.isna(ticket_type):
            ticket_type = ""

        # Respect pre-classified valid category if already normalized
        pre_cat = row.get("category")
        if isinstance(pre_cat, str) and pre_cat in STANDARD_OBSTACLE_CATEGORIES:
            category = pre_cat
            raw_sev = pd.to_numeric(row.get("severity"), errors="coerce")
            if pd.notna(raw_sev):
                severity = float(np.clip(float(raw_sev), 0.0, 1.0))
            else:
                _, severity = classify_traffy_obstacle(str(comment), str(ticket_type))
                if severity <= 0.0:
                    severity = 0.65
        else:
            category, severity = classify_traffy_obstacle(str(comment), str(ticket_type))
            if category is None:
                continue

        lat, lon = _parse_lat_lon_from_row(row)
        if filter_bangkok_bbox:
            if not _is_valid_bangkok_coord(lat, lon):
                continue
        elif lat is None or lon is None or np.isnan(lat) or np.isnan(lon):
            continue

        state_val = row.get("state", row.get("status", "unknown"))
        if pd.isna(state_val):
            state_val = "unknown"
        is_open_val = row.get("is_open")
        if is_open_val is None or (isinstance(is_open_val, float) and np.isnan(is_open_val)):
            is_open_int = _is_open_state(state_val)
        else:
            is_open_int = int(bool(int(is_open_val))) if str(is_open_val).strip().isdigit() else int(str(is_open_val).strip().lower() in ("true", "yes", "open", "1"))

        district = (
            row.get("district_name_en")
            if row.get("district_name_en") is not None
            else row.get("district", "unknown")
        )
        if pd.isna(district) or str(district).strip() == "":
            district = "unknown"

        ts = row.get("timestamp", row.get("created_at", row.get("last_activity", "")))
        ts_str = "" if ts is None or (isinstance(ts, float) and np.isnan(ts)) else str(ts)

        photo_url = row.get("photo_url") if row.get("photo_url") is not None else row.get("photo", "")
        photo_str = "" if photo_url is None or (isinstance(photo_url, float) and np.isnan(photo_url)) else str(photo_url)

        src = row.get("source")
        src_str = source_name if src is None or (isinstance(src, float) and np.isnan(src)) or str(src).strip() == "" else str(src)

        records.append({
            "id": str(ticket_id),
            "source": src_str,
            "category": category,
            "district_name_en": str(district).strip(),
            "state": str(state_val).strip(),
            "timestamp": ts_str,
            "description": str(comment).strip(),
            "photo_url": photo_str.strip(),
            "lat": round(float(lat), 7),
            "lon": round(float(lon), 7),
            "severity": round(float(severity), 4),
            "is_open": is_open_int,
            "geometry": Point(float(lon), float(lat)),
        })

    if not records:
        return _empty_obstacles_gdf()
    return gpd.GeoDataFrame(records, geometry="geometry", crs=WGS84_CRS)


def _empty_obstacles_gdf() -> gpd.GeoDataFrame:
    df = pd.DataFrame(columns=list(SQLITE_OBSTACLES_COLUMNS))
    return gpd.GeoDataFrame(df, geometry=gpd.GeoSeries([], crs=WGS84_CRS), crs=WGS84_CRS)


def iter_traffy_csv_chunks(
    csv_path: Path | str,
    chunksize: int = 50000,
    source_name: str = "traffy_fondue_csv",
    filter_bangkok_bbox: bool = True,
) -> Iterator[gpd.GeoDataFrame]:
    """
    Stream a large raw Traffy CSV (`bangkok_traffy.csv`) in bounded-memory chunks
    suitable for 8GB RAM laptops.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Traffy CSV not found: {path}")

    for chunk in pd.read_csv(path, chunksize=chunksize, low_memory=False):
        gdf_chunk = normalize_traffy_records(
            chunk,
            source_name=source_name,
            filter_bangkok_bbox=filter_bangkok_bbox,
        )
        if not gdf_chunk.empty:
            yield gdf_chunk


def _ensure_geometry_from_lat_lon(df: pd.DataFrame) -> gpd.GeoDataFrame:
    if isinstance(df, gpd.GeoDataFrame) and "geometry" in df.columns and df.geometry.notna().any():
        gdf = df.copy()
        if gdf.crs is None:
            gdf = gdf.set_crs(WGS84_CRS)
        elif str(gdf.crs).upper() != WGS84_CRS:
            gdf = gdf.to_crs(WGS84_CRS)
        if "lat" not in gdf.columns:
            gdf["lat"] = gdf.geometry.y
        if "lon" not in gdf.columns:
            gdf["lon"] = gdf.geometry.x
        return gdf

    if "lat" in df.columns and "lon" in df.columns:
        lat_s = pd.to_numeric(df["lat"], errors="coerce")
        lon_s = pd.to_numeric(df["lon"], errors="coerce")
        valid = lat_s.notna() & lon_s.notna()
        sub = df.loc[valid].copy()
        sub["lat"] = lat_s.loc[valid].astype(float)
        sub["lon"] = lon_s.loc[valid].astype(float)
        geom = [Point(xy) for xy in zip(sub["lon"], sub["lat"])]
        return gpd.GeoDataFrame(sub, geometry=geom, crs=WGS84_CRS)

    return normalize_traffy_records(df, filter_bangkok_bbox=True)


def load_traffy_obstacles(
    path: Path | str,
    source_filter: Optional[str] = "traffy",
) -> gpd.GeoDataFrame:
    """
    Load normalized Traffy Fondue obstacle records from `.sqlite`, `.geojson`,
    `.geojson.gz`, `.parquet`, or `.csv` cleanly into an EPSG:4326 GeoDataFrame.

    When loading from `.sqlite`/`.db`, `source_filter` defaults to `"traffy"` so
    OSM and CV rows stored in the combined obstacles table are excluded from
    Traffy-only counts and snapping. Pass `source_filter=None` or `"all"` to
    load all sources.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Traffy obstacles file not found: {p}")

    name_lower = p.name.lower()
    if name_lower.endswith(".sqlite") or name_lower.endswith(".db"):
        conn = sqlite3.connect(str(p))
        try:
            cols = {str(r[1]).lower() for r in conn.execute("PRAGMA table_info(obstacles)").fetchall()}
            src_norm = "" if source_filter is None else str(source_filter).strip().lower()
            if src_norm and src_norm != "all" and "source" in cols:
                if src_norm == "traffy":
                    df = pd.read_sql_query(
                        "SELECT * FROM obstacles WHERE LOWER(COALESCE(source, 'traffy')) LIKE ?",
                        conn,
                        params=("traffy%",),
                    )
                else:
                    df = pd.read_sql_query(
                        "SELECT * FROM obstacles WHERE LOWER(COALESCE(source, 'traffy')) = ?",
                        conn,
                        params=(src_norm,),
                    )
            else:
                df = pd.read_sql_query("SELECT * FROM obstacles", conn)
        finally:
            conn.close()
        return _ensure_geometry_from_lat_lon(df)

    if name_lower.endswith(".geojson.gz"):
        import gzip
        import json

        with gzip.open(p, "rt", encoding="utf-8") as fh:
            data = json.load(fh)
        features = data.get("features", [])
        if not features:
            return _empty_obstacles_gdf()
        gdf = gpd.GeoDataFrame.from_features(features, crs=WGS84_CRS)
        return _ensure_geometry_from_lat_lon(gdf)

    if name_lower.endswith(".geojson") or name_lower.endswith(".json"):
        gdf = gpd.read_file(p)
        if gdf.empty:
            return _empty_obstacles_gdf()
        return _ensure_geometry_from_lat_lon(gdf)

    if name_lower.endswith(".parquet"):
        try:
            gdf = gpd.read_parquet(p)
            return _ensure_geometry_from_lat_lon(gdf)
        except Exception:
            df = pd.read_parquet(p)
            return _ensure_geometry_from_lat_lon(df)

    if name_lower.endswith(".csv") or name_lower.endswith(".csv.gz"):
        df = pd.read_csv(p, low_memory=False)
        if df.empty:
            return _empty_obstacles_gdf()
        if "category" in df.columns and "lat" in df.columns and "lon" in df.columns and "severity" in df.columns:
            return _ensure_geometry_from_lat_lon(df)
        return normalize_traffy_records(df, source_name="traffy_fondue_csv", filter_bangkok_bbox=True)

    raise ValueError(f"Unsupported Traffy obstacle file format: {p}")


def export_traffy_sqlite(
    gdf_obs: gpd.GeoDataFrame | pd.DataFrame,
    sqlite_path: Path | str,
) -> Path:
    """
    Export normalized Traffy obstacle records to an indexed SQLite database with
    table `obstacles(id, source, category, district_name_en, state, timestamp,
    description, photo_url, lat, lon, severity, is_open)` and B-tree indexes on
    `(lat, lon)`, `category`, `source`, and `district_name_en`.
    """
    out_path = Path(sqlite_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    df = gdf_obs.copy()
    if isinstance(df, gpd.GeoDataFrame) and "geometry" in df.columns:
        if df.crs is not None and str(df.crs).upper() != WGS84_CRS:
            df = df.to_crs(WGS84_CRS)
        if "lat" not in df.columns and not df.empty:
            df["lat"] = df.geometry.y
        if "lon" not in df.columns and not df.empty:
            df["lon"] = df.geometry.x

    rows_to_insert: List[Tuple[Any, ...]] = []
    if not df.empty:
        for i, row in enumerate(df.to_dict(orient="records")):
            lat_v = pd.to_numeric(row.get("lat"), errors="coerce")
            lon_v = pd.to_numeric(row.get("lon"), errors="coerce")
            if pd.isna(lat_v) or pd.isna(lon_v):
                continue
            sev_v = pd.to_numeric(row.get("severity"), errors="coerce")
            sev_f = float(np.clip(float(sev_v) if pd.notna(sev_v) else 0.0, 0.0, 1.0))
            is_open_raw = row.get("is_open")
            if is_open_raw is None or (isinstance(is_open_raw, float) and np.isnan(is_open_raw)):
                is_open_i = _is_open_state(row.get("state"))
            else:
                is_open_i = int(bool(int(is_open_raw))) if str(is_open_raw).strip().isdigit() else int(str(is_open_raw).strip().lower() in ("true", "yes", "open", "1"))

            rows_to_insert.append((
                str(row.get("id", f"obs_{i}")),
                str(row.get("source", "traffy_fondue")),
                str(row.get("category", "damaged_or_uneven_pavement")),
                str(row.get("district_name_en", "unknown")),
                str(row.get("state", "unknown")),
                "" if pd.isna(row.get("timestamp")) else str(row.get("timestamp", "")),
                "" if pd.isna(row.get("description")) else str(row.get("description", "")),
                "" if pd.isna(row.get("photo_url")) else str(row.get("photo_url", "")),
                float(lat_v),
                float(lon_v),
                round(sev_f, 4),
                is_open_i,
            ))

    conn = sqlite3.connect(str(out_path))
    try:
        cur = conn.cursor()
        cur.execute("DROP TABLE IF EXISTS obstacles")
        cur.execute(
            """
            CREATE TABLE obstacles (
                id TEXT PRIMARY KEY,
                source TEXT,
                category TEXT,
                district_name_en TEXT,
                state TEXT,
                timestamp TEXT,
                description TEXT,
                photo_url TEXT,
                lat REAL,
                lon REAL,
                severity REAL,
                is_open INTEGER
            )
            """
        )
        if rows_to_insert:
            cur.executemany(
                """
                INSERT OR REPLACE INTO obstacles (
                    id, source, category, district_name_en, state, timestamp,
                    description, photo_url, lat, lon, severity, is_open
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert,
            )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_obstacles_lat_lon ON obstacles (lat, lon)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_obstacles_category ON obstacles (category)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_obstacles_source ON obstacles (source)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_obstacles_district ON obstacles (district_name_en)")
        conn.commit()
    finally:
        conn.close()

    logger.info("Exported %d Traffy obstacle records to SQLite: %s", len(rows_to_insert), out_path)
    return out_path


def snap_traffy_to_segments(
    gdf_obs: gpd.GeoDataFrame,
    gdf_segments: gpd.GeoDataFrame,
    max_dist_m: float = 25.0,
) -> gpd.GeoDataFrame:
    """
    Spatially snap Traffy obstacle points to network segments in EPSG:32647 and
    attach per-segment aggregate columns:
      - `traffy_obstacle_count` (int)
      - `traffy_open_count` (int)
      - `traffy_top_category` (str, "" when count == 0)
      - `traffy_severity` (float in [0, 1])

    Never alters explicit OSM accessibility/wheelchair attributes.
    """
    out = gdf_segments.copy()
    if out.empty:
        for col, default in (
            ("traffy_obstacle_count", 0),
            ("traffy_open_count", 0),
            ("traffy_top_category", ""),
            ("traffy_severity", 0.0),
        ):
            out[col] = pd.Series(dtype=type(default))
        return out

    n = len(out)
    out["traffy_obstacle_count"] = np.zeros(n, dtype=int)
    out["traffy_open_count"] = np.zeros(n, dtype=int)
    out["traffy_top_category"] = ""
    out["traffy_severity"] = np.zeros(n, dtype=float)

    if gdf_obs is None or gdf_obs.empty:
        return out

    obs_gdf = _ensure_geometry_from_lat_lon(gdf_obs)
    if obs_gdf.empty:
        return out

    seg_utm = out.to_crs(BANGKOK_UTM_CRS) if out.crs is not None else out.set_crs(WGS84_CRS).to_crs(BANGKOK_UTM_CRS)
    obs_utm = obs_gdf.to_crs(BANGKOK_UTM_CRS)

    seg_sindex = seg_utm.sindex
    obs_idx_arr, seg_idx_arr = seg_sindex.query(
        obs_utm.geometry.values,
        predicate="dwithin",
        distance=float(max_dist_m),
    )
    if len(seg_idx_arr) == 0:
        return out

    obs_cat = obs_utm["category"].astype(str).to_numpy() if "category" in obs_utm.columns else np.full(len(obs_utm), "unknown")
    obs_sev = pd.to_numeric(obs_utm.get("severity", 0.0), errors="coerce").fillna(0.0).clip(0.0, 1.0).to_numpy()
    if "is_open" in obs_utm.columns:
        obs_open = pd.to_numeric(obs_utm["is_open"], errors="coerce").fillna(1).astype(int).clip(0, 1).to_numpy()
    else:
        obs_open = np.array([_is_open_state(s) for s in obs_utm.get("state", ["unknown"] * len(obs_utm))], dtype=int)

    grouped: Dict[int, List[int]] = {}
    for o_i, s_i in zip(obs_idx_arr.tolist(), seg_idx_arr.tolist()):
        grouped.setdefault(s_i, []).append(o_i)

    col_cnt = out.columns.get_loc("traffy_obstacle_count")
    col_open = out.columns.get_loc("traffy_open_count")
    col_cat = out.columns.get_loc("traffy_top_category")
    col_sev = out.columns.get_loc("traffy_severity")

    for s_i, o_indices in grouped.items():
        # Deduplicate in case spatial index returns duplicates
        unique_o = list(dict.fromkeys(o_indices))
        total_cnt = len(unique_o)
        open_indices = [oi for oi in unique_o if obs_open[oi] == 1]
        open_cnt = len(open_indices)

        # Pick top category by count, tie-breaking by highest severity
        cat_counts: Dict[str, Tuple[int, float]] = {}
        for oi in unique_o:
            c = str(obs_cat[oi])
            prev_c, prev_s = cat_counts.get(c, (0, 0.0))
            cat_counts[c] = (prev_c + 1, max(prev_s, float(obs_sev[oi])))
        top_cat = max(cat_counts.items(), key=lambda kv: (kv[1][0], kv[1][1]))[0]

        if open_cnt > 0:
            max_open_sev = max(float(obs_sev[oi]) for oi in open_indices)
            eff_sev = min(1.0, max_open_sev + 0.05 * max(0, open_cnt - 1))
        else:
            # Resolved-only tickets keep historical counts/category but incur zero routing penalty.
            eff_sev = 0.0

        out.iloc[s_i, col_cnt] = total_cnt
        out.iloc[s_i, col_open] = open_cnt
        out.iloc[s_i, col_cat] = top_cat
        out.iloc[s_i, col_sev] = round(float(eff_sev), 4)

    return out


def fetch_traffy_public_api(
    api_url: str = "https://publicapi.traffy.in.th/teamchadchart-stat-api/geojson/v1",
    limit: int = 1000,
    offset: int = 0,
    timeout: int = 60,
    extra_params: Optional[Dict[str, Any]] = None,
) -> gpd.GeoDataFrame:
    """
    Query the public Traffy Fondue GeoJSON API cleanly without bypassing any
    access control. Returns normalized EPSG:4326 obstacle GeoDataFrame.
    """
    import requests

    params: Dict[str, Any] = {"limit": int(limit), "offset": int(offset)}
    if extra_params:
        params.update(extra_params)

    resp = requests.get(api_url, params=params, timeout=timeout)
    resp.raise_for_status()
    payload = resp.json()

    features = payload.get("features", []) if isinstance(payload, dict) else []
    if not features:
        return _empty_obstacles_gdf()

    flat_rows: List[Dict[str, Any]] = []
    for feat in features:
        props = dict(feat.get("properties") or {})
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates")
        if isinstance(coords, (list, tuple)) and len(coords) >= 2:
            props.setdefault("lon", coords[0])
            props.setdefault("lat", coords[1])
        flat_rows.append(props)

    return normalize_traffy_records(
        pd.DataFrame(flat_rows),
        source_name="traffy_public_api",
        filter_bangkok_bbox=True,
    )


def summarize_traffy_obstacles(gdf_obs: gpd.GeoDataFrame) -> Dict[str, Any]:
    """Compute compact real-data summary metrics for reporting."""
    if gdf_obs is None or gdf_obs.empty:
        return {
            "total_obstacles": 0,
            "open_obstacles": 0,
            "closed_obstacles": 0,
            "by_category": {},
            "by_source": {},
            "mean_severity": 0.0,
        }

    open_mask = pd.to_numeric(gdf_obs.get("is_open", 1), errors="coerce").fillna(1).astype(int) == 1
    sev_s = pd.to_numeric(gdf_obs.get("severity", 0.0), errors="coerce").fillna(0.0)
    return {
        "total_obstacles": int(len(gdf_obs)),
        "open_obstacles": int(open_mask.sum()),
        "closed_obstacles": int((~open_mask).sum()),
        "by_category": {str(k): int(v) for k, v in gdf_obs["category"].value_counts().items()} if "category" in gdf_obs.columns else {},
        "by_source": {str(k): int(v) for k, v in gdf_obs["source"].value_counts().items()} if "source" in gdf_obs.columns else {},
        "mean_severity": round(float(sev_s.mean()), 4),
    }
