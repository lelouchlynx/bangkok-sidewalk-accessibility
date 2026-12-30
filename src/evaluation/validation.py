"""
Empirical Street View Validation Protocol Module.

Generates stratified random Street View validation samples across Bangkok's
high-, medium-, and low-confidence districts (without fabricating labels), and
computes empirical precision, recall, F1, and accuracy once human auditors
populate ground-truth columns from Street View panoramas or field audits.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import geopandas as gpd
import numpy as np
import pandas as pd

from src.geospatial.spatial_join import assign_districts_to_features

VALIDATION_LABEL_COLUMNS: tuple[str, ...] = (
    "ground_truth_accessible",
    "ground_truth_sidewalk_exists",
    "ground_truth_curb_ramp",
    "ground_truth_width_ok",
    "auditor_notes",
)

UNCLEAR_LABEL_VALUES = frozenset({
    "unclear",
    "unsure",
    "unknown",
    "ambiguous",
    "unreadable",
    "skip",
    "n/a",
    "?",
})


def _assign_confidence_tertiles(gdf_scored: gpd.GeoDataFrame) -> Dict[str, str]:
    """Map district_name_en to high / medium / low data-confidence strata."""
    if gdf_scored.empty or "data_confidence_score" not in gdf_scored.columns:
        return {}
    conf = gdf_scored["data_confidence_score"].astype(float)
    q_low, q_high = conf.quantile([1 / 3, 2 / 3]).tolist()
    mapping: Dict[str, str] = {}
    for _, row in gdf_scored.iterrows():
        val = float(row["data_confidence_score"])
        if val >= q_high:
            stratum = "high"
        elif val >= q_low:
            stratum = "medium"
        else:
            stratum = "low"
        mapping[str(row["district_name_en"])] = stratum
    return mapping


def _representative_latlon(geom) -> tuple[float, float]:
    """Return a clean representative (lat, lon) tuple on EPSG:4326 geometries."""
    if geom is None or geom.is_empty:
        return 0.0, 0.0
    if geom.geom_type == "LineString":
        pt = geom.interpolate(0.5, normalized=True)
    elif geom.geom_type == "Point":
        pt = geom
    else:
        pt = geom.representative_point()
    return round(float(pt.y), 6), round(float(pt.x), 6)


def generate_stratified_validation_sample(
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    gdf_scored_districts: gpd.GeoDataFrame,
    n_total: int = 180,
    random_state: int = 42,
) -> pd.DataFrame:
    """
    Create a deterministic stratified random Street View validation sheet
    spanning ~2/3 footway accessibility predictions and ~1/3 road spatial
    sidewalk-inference predictions across high/medium/low confidence districts.

    Leaves ground_truth_* columns blank so field/Street View auditors can
    score true empirical precision and recall for publication.
    """
    rng = np.random.default_rng(random_state)
    district_stratum = _assign_confidence_tertiles(gdf_scored_districts)

    fw = bangkok_layers.get("footways", gpd.GeoDataFrame()).copy()
    rd = bangkok_layers.get("roads", gpd.GeoDataFrame()).copy()

    def _ensure_districts(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        if gdf.empty or gdf_scored_districts.empty or "geometry" not in gdf_scored_districts.columns:
            return gdf
        needs_join = (
            "district_name_en" not in gdf.columns
            or gdf["district_name_en"].isna().all()
            or (gdf["district_name_en"].astype(str).str.lower() == "unknown").all()
        )
        if needs_join:
            dist_df = gdf_scored_districts
            if "osm_id" not in dist_df.columns or "name" not in dist_df.columns:
                dist_df = dist_df.copy()
                if "osm_id" not in dist_df.columns:
                    dist_df["osm_id"] = range(1, len(dist_df) + 1)
                if "name" not in dist_df.columns:
                    dist_df["name"] = dist_df["district_name_en"]
            return assign_districts_to_features(gdf, dist_df)
        return gdf

    fw = _ensure_districts(fw)
    rd = _ensure_districts(rd)

    n_fw_target = max(int(round(n_total * 2 / 3)), 1)
    n_rd_target = max(n_total - n_fw_target, 1)

    records: List[Dict[str, Any]] = []

    def _sample_domain(
        gdf: gpd.GeoDataFrame,
        domain_name: str,
        target_count: int,
        class_col: str,
    ) -> None:
        if gdf.empty:
            return
        df = gdf.copy()
        if df.crs is not None and str(df.crs).upper() != "EPSG:4326":
            df = df.to_crs("EPSG:4326")
        df["confidence_stratum"] = (
            df["district_name_en"].map(district_stratum).fillna("medium")
            if "district_name_en" in df.columns
            else "medium"
        )
        df["_pred_group"] = df[class_col].astype(str) if class_col in df.columns else "unknown"
        strata = list(df.groupby(["confidence_stratum", "_pred_group"], dropna=False))
        if not strata:
            return
        per_stratum = max(1, target_count // len(strata))
        picked_indices: List[Any] = []
        for _, grp in strata:
            take = min(len(grp), per_stratum)
            chosen = rng.choice(grp.index.to_numpy(), size=take, replace=False)
            picked_indices.extend(chosen.tolist())

        # Top up or trim deterministically to match target_count when possible
        remaining_pool = [i for i in df.index.tolist() if i not in set(picked_indices)]
        if len(picked_indices) < target_count and remaining_pool:
            need = min(target_count - len(picked_indices), len(remaining_pool))
            extra = rng.choice(np.asarray(remaining_pool), size=need, replace=False)
            picked_indices.extend(extra.tolist())
        elif len(picked_indices) > target_count:
            chosen_idx = rng.choice(len(picked_indices), size=target_count, replace=False)
            picked_indices = [picked_indices[i] for i in sorted(chosen_idx)]

        for sample_num, idx in enumerate(picked_indices, start=1):
            row = df.loc[idx]
            lat, lon = _representative_latlon(row.geometry)
            records.append({
                "sample_id": f"{domain_name[:2].upper()}_{sample_num:03d}",
                "sample_domain": domain_name,
                "feature_id": str(row.get("feature_id", "")),
                "district_name_en": str(row.get("district_name_en", "unknown")),
                "confidence_stratum": str(row.get("confidence_stratum", "medium")),
                "name_en": str(row.get("name_en", row.get("name", "unknown"))),
                "highway": str(row.get("highway", row.get("target_type", "unknown"))),
                "predicted_accessibility_class": str(row.get("accessibility_evidence_class", "unknown")),
                "wheelchair_evidence_source": str(row.get("wheelchair_evidence_source", "n/a")),
                "predicted_sidewalk_exists": str(row.get("sidewalk_exists", "unknown")),
                "sidewalk_evidence": str(row.get("sidewalk_evidence", "n/a")),
                "lat": lat,
                "lon": lon,
                "street_view_url": f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat:.6f},{lon:.6f}",
                "ground_truth_accessible": "",
                "ground_truth_sidewalk_exists": "",
                "ground_truth_curb_ramp": "",
                "ground_truth_width_ok": "",
                "auditor_notes": "",
            })

    _sample_domain(fw, "footway_accessibility", n_fw_target, "accessibility_evidence_class")
    _sample_domain(rd, "road_sidewalk_inference", n_rd_target, "sidewalk_evidence")

    return pd.DataFrame(records)


def preserve_existing_validation_labels(
    new_df: pd.DataFrame,
    existing_csv_path: Path | str,
) -> pd.DataFrame:
    """
    Merge any previously human-annotated validation rows from `existing_csv_path`
    into `new_df` so re-running the pipeline NEVER wipes populated
    `ground_truth_*` labels or `auditor_notes`.

    Matches rows by `(sample_domain, feature_id)` when both columns exist,
    falling back to `feature_id`. Any previously labeled rows that are absent
    from `new_df` are appended so human audit work is never lost.
    """
    path = Path(existing_csv_path)
    out = new_df.copy()
    if not path.exists() or path.stat().st_size == 0:
        return out

    try:
        prev = pd.read_csv(path, dtype=str, keep_default_na=False)
    except Exception:
        return out

    if prev.empty or "feature_id" not in prev.columns:
        return out

    label_cols = [c for c in VALIDATION_LABEL_COLUMNS if c in prev.columns]
    if not label_cols:
        return out

    def _row_has_label(row: pd.Series) -> bool:
        return any(str(row.get(c, "")).strip() != "" for c in label_cols)

    use_domain_key = "sample_domain" in prev.columns and "sample_domain" in out.columns

    def _make_key(domain_val: Any, fid_val: Any) -> tuple[str, str]:
        d = str(domain_val).strip() if use_domain_key else ""
        return (d, str(fid_val).strip())

    prev_labeled_by_key: Dict[tuple[str, str], Dict[str, Any]] = {}
    prev_labeled_rows: Dict[tuple[str, str], Dict[str, str]] = {}
    for _, row in prev.iterrows():
        if not _row_has_label(row):
            continue
        key = _make_key(row.get("sample_domain", ""), row.get("feature_id", ""))
        if not key[1]:
            continue
        prev_labeled_by_key[key] = {c: str(row.get(c, "")) for c in label_cols}
        prev_labeled_rows[key] = {k: str(v) for k, v in row.items()}

    if not prev_labeled_by_key:
        return out

    for col in label_cols:
        if col not in out.columns:
            out[col] = ""
        else:
            out[col] = out[col].fillna("").astype(str)

    matched_keys: set[tuple[str, str]] = set()
    for idx in out.index:
        key = _make_key(out.at[idx, "sample_domain"] if use_domain_key else "", out.at[idx, "feature_id"])
        saved = prev_labeled_by_key.get(key)
        if saved:
            matched_keys.add(key)
            for col, val in saved.items():
                if val.strip() != "":
                    out.at[idx, col] = val

    # Append any previously labeled rows not regenerated in new_df
    extra_rows: List[Dict[str, str]] = []
    for key, row_dict in prev_labeled_rows.items():
        if key not in matched_keys:
            extra_rows.append({c: row_dict.get(c, "") for c in out.columns})
    if extra_rows:
        out = pd.concat([out, pd.DataFrame(extra_rows)], ignore_index=True)

    return out


def _count_unclear_labels(series: pd.Series) -> int:
    """Count rows explicitly marked unclear/ambiguous/unsure by human auditors."""
    if series.empty:
        return 0
    return int(series.fillna("").astype(str).str.strip().str.lower().isin(UNCLEAR_LABEL_VALUES).sum())


def _binary_classification_stats(
    y_true: pd.Series,
    y_pred: pd.Series,
    n_unclear: int = 0,
) -> Dict[str, Any]:
    """Compute confusion counts plus precision, recall, F1, accuracy, and n_unclear."""
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    tn = int(((y_true == 0) & (y_pred == 0)).sum())
    total = tp + fp + fn + tn

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    acc = (tp + tn) / total if total > 0 else 0.0

    return {
        "n_labeled": total,
        "n_unclear": int(n_unclear),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round(acc, 4),
    }


def _parse_bool_label(series: pd.Series) -> pd.Series:
    """Parse yes/no/true/false/1/0 strings into nullable {1.0, 0.0, NaN}."""
    def _conv(v: Any):
        if v is None or pd.isna(v):
            return np.nan
        s = str(v).strip().lower()
        if s in ("yes", "true", "1", "y", "pass", "accessible"):
            return 1.0
        if s in ("no", "false", "0", "n", "fail", "inaccessible"):
            return 0.0
        return np.nan

    return series.apply(_conv)


_STREET_LEVEL_NOTE_PATTERN = r"\[(?:kartaview|traffy|mapillary|street_view|streetview):"


def _has_street_level_evidence(notes_series: pd.Series) -> pd.Series:
    """Identify rows backed by street-level imagery rather than aerial-only crops."""
    if notes_series.empty:
        return pd.Series(dtype=bool)
    return notes_series.fillna("").astype(str).str.contains(
        _STREET_LEVEL_NOTE_PATTERN, case=False, regex=True
    )


def _evaluate_domain_subset(df_subset: pd.DataFrame) -> Dict[str, Any]:
    """Evaluate footway and road metrics on a subset (e.g. street-level vs aerial-only)."""
    fw_sub = df_subset[df_subset["sample_domain"] == "footway_accessibility"].copy()
    fw_stats: Dict[str, Any] = {"n_labeled": 0, "n_unclear": 0}
    if not fw_sub.empty and "ground_truth_accessible" in fw_sub.columns:
        fw_unclear = _count_unclear_labels(fw_sub["ground_truth_accessible"])
        fw_sub["_gt"] = _parse_bool_label(fw_sub["ground_truth_accessible"])
        fw_valid = fw_sub.dropna(subset=["_gt"]).copy()
        if not fw_valid.empty:
            y_true = fw_valid["_gt"].astype(int)
            y_pred = (fw_valid["predicted_accessibility_class"] == "verified_wheelchair").astype(int)
            fw_stats = _binary_classification_stats(y_true, y_pred, n_unclear=fw_unclear)
        else:
            fw_stats = {"n_labeled": 0, "n_unclear": fw_unclear}

    rd_sub = df_subset[df_subset["sample_domain"] == "road_sidewalk_inference"].copy()
    rd_stats: Dict[str, Any] = {"n_labeled": 0, "n_unclear": 0, "n_predicted_unknown": 0}
    if not rd_sub.empty and "ground_truth_sidewalk_exists" in rd_sub.columns:
        rd_unclear = _count_unclear_labels(rd_sub["ground_truth_sidewalk_exists"])
        rd_sub["_gt"] = _parse_bool_label(rd_sub["ground_truth_sidewalk_exists"])
        rd_valid = rd_sub.dropna(subset=["_gt"]).copy()
        if not rd_valid.empty:
            pred_norm = rd_valid["predicted_sidewalk_exists"].fillna("").astype(str).str.strip().str.lower()
            known_pred_mask = pred_norm.isin(["yes", "no"])
            n_pred_unknown = int((~known_pred_mask).sum())
            rd_eval = rd_valid[known_pred_mask].copy()
            if not rd_eval.empty:
                y_true = rd_eval["_gt"].astype(int)
                y_pred = (pred_norm.loc[rd_eval.index] == "yes").astype(int)
                rd_stats = _binary_classification_stats(y_true, y_pred, n_unclear=rd_unclear)
                rd_stats["n_predicted_unknown"] = n_pred_unknown
            else:
                rd_stats = {"n_labeled": 0, "n_unclear": rd_unclear, "n_predicted_unknown": n_pred_unknown}
        else:
            rd_stats = {"n_labeled": 0, "n_unclear": rd_unclear, "n_predicted_unknown": 0}

    return {
        "n_rows": int(len(df_subset)),
        "footway_wheelchair_verification": fw_stats,
        "road_sidewalk_inference": rd_stats,
    }


def compute_validation_metrics(df_labeled: pd.DataFrame) -> Dict[str, Any]:
    """
    Evaluate empirical Street View precision/recall from a human-annotated validation CSV.
    Tracks `n_unclear` explicitly, excludes `predicted_sidewalk_exists == 'unknown'`
    from road binary negative predictions (`n_predicted_unknown`), separates
    street-level vs aerial-only audits, and includes per-stratum breakdowns.
    """
    if df_labeled.empty:
        return {"status": "empty_dataset", "total_rows": 0, "n_unclear": 0}

    summary: Dict[str, Any] = {
        "total_rows": len(df_labeled),
        "n_unclear": 0,
        "footway_wheelchair_verification": {"n_labeled": 0, "n_unclear": 0},
        "road_sidewalk_inference": {"n_labeled": 0, "n_unclear": 0, "n_predicted_unknown": 0},
        "by_confidence_stratum": {},
        "footway_by_confidence_stratum": {},
        "street_level_only": {},
        "aerial_only": {},
    }

    # 1. Footway verified_wheelchair evaluation (+ footway_by_confidence_stratum)
    fw_sub = df_labeled[df_labeled["sample_domain"] == "footway_accessibility"].copy()
    fw_unclear = 0
    if not fw_sub.empty and "ground_truth_accessible" in fw_sub.columns:
        fw_unclear = _count_unclear_labels(fw_sub["ground_truth_accessible"])
        fw_sub["_gt"] = _parse_bool_label(fw_sub["ground_truth_accessible"])
        fw_valid = fw_sub.dropna(subset=["_gt"]).copy()
        if not fw_valid.empty:
            y_true = fw_valid["_gt"].astype(int)
            y_pred = (fw_valid["predicted_accessibility_class"] == "verified_wheelchair").astype(int)
            summary["footway_wheelchair_verification"] = _binary_classification_stats(y_true, y_pred, n_unclear=fw_unclear)
            if "confidence_stratum" in fw_valid.columns:
                for stratum, grp in fw_valid.groupby("confidence_stratum"):
                    gt_s = grp["_gt"].astype(int)
                    pr_s = (grp["predicted_accessibility_class"] == "verified_wheelchair").astype(int)
                    raw_stratum_unclear = _count_unclear_labels(
                        fw_sub.loc[fw_sub["confidence_stratum"] == stratum, "ground_truth_accessible"]
                    )
                    summary["footway_by_confidence_stratum"][str(stratum)] = _binary_classification_stats(
                        gt_s, pr_s, n_unclear=raw_stratum_unclear
                    )
        else:
            summary["footway_wheelchair_verification"] = {"n_labeled": 0, "n_unclear": fw_unclear}

    # 2. Road spatial sidewalk inference evaluation (exclude unknown/blank predictions from negatives)
    rd_sub = df_labeled[df_labeled["sample_domain"] == "road_sidewalk_inference"].copy()
    rd_unclear = 0
    rd_pred_unknown = 0
    if not rd_sub.empty and "ground_truth_sidewalk_exists" in rd_sub.columns:
        rd_unclear = _count_unclear_labels(rd_sub["ground_truth_sidewalk_exists"])
        rd_sub["_gt"] = _parse_bool_label(rd_sub["ground_truth_sidewalk_exists"])
        rd_valid = rd_sub.dropna(subset=["_gt"]).copy()
        if not rd_valid.empty:
            rd_valid["_pred_norm"] = rd_valid["predicted_sidewalk_exists"].fillna("").astype(str).str.strip().str.lower()
            known_pred_mask = rd_valid["_pred_norm"].isin(["yes", "no"])
            rd_pred_unknown = int((~known_pred_mask).sum())
            rd_eval = rd_valid[known_pred_mask].copy()
            if not rd_eval.empty:
                y_true = rd_eval["_gt"].astype(int)
                y_pred = (rd_eval["_pred_norm"] == "yes").astype(int)
                rd_stats = _binary_classification_stats(y_true, y_pred, n_unclear=rd_unclear)
                rd_stats["n_predicted_unknown"] = rd_pred_unknown
                summary["road_sidewalk_inference"] = rd_stats
            else:
                summary["road_sidewalk_inference"] = {
                    "n_labeled": 0,
                    "n_unclear": rd_unclear,
                    "n_predicted_unknown": rd_pred_unknown,
                }
            if "confidence_stratum" in rd_valid.columns:
                for stratum, grp in rd_valid.groupby("confidence_stratum"):
                    grp_known = grp[grp["_pred_norm"].isin(["yes", "no"])]
                    stratum_pred_unk = int((~grp["_pred_norm"].isin(["yes", "no"])).sum())
                    raw_stratum_unclear = _count_unclear_labels(
                        rd_sub.loc[rd_sub["confidence_stratum"] == stratum, "ground_truth_sidewalk_exists"]
                    )
                    if not grp_known.empty:
                        gt_s = grp_known["_gt"].astype(int)
                        pr_s = (grp_known["_pred_norm"] == "yes").astype(int)
                        s_stats = _binary_classification_stats(gt_s, pr_s, n_unclear=raw_stratum_unclear)
                        s_stats["n_predicted_unknown"] = stratum_pred_unk
                        summary["by_confidence_stratum"][str(stratum)] = s_stats
                    else:
                        summary["by_confidence_stratum"][str(stratum)] = {
                            "n_labeled": 0,
                            "n_unclear": raw_stratum_unclear,
                            "n_predicted_unknown": stratum_pred_unk,
                        }
        else:
            summary["road_sidewalk_inference"] = {"n_labeled": 0, "n_unclear": rd_unclear, "n_predicted_unknown": 0}

    # 3. Separate street-level verified vs aerial-only audits
    if "auditor_notes" in df_labeled.columns:
        has_street = _has_street_level_evidence(df_labeled["auditor_notes"])
        summary["street_level_only"] = _evaluate_domain_subset(df_labeled[has_street])
        summary["aerial_only"] = _evaluate_domain_subset(df_labeled[~has_street])
    else:
        summary["street_level_only"] = _evaluate_domain_subset(df_labeled.iloc[0:0])
        summary["aerial_only"] = _evaluate_domain_subset(df_labeled.iloc[0:0])

    summary["n_unclear"] = int(fw_unclear + rd_unclear)
    n_total_labeled = (
        summary["footway_wheelchair_verification"]["n_labeled"]
        + summary["road_sidewalk_inference"]["n_labeled"]
    )
    summary["status"] = "evaluated" if n_total_labeled > 0 else "awaiting_human_streetview_labels"

    if summary["status"] == "evaluated":
        notes: List[str] = []
        fw_res = summary["footway_wheelchair_verification"]
        if fw_res.get("n_labeled", 0) > 0 and fw_res.get("tp", 0) == 0:
            notes.append(
                f"Footway verified_wheelchair has 0 TP / {fw_res.get('fp', 0)} FP "
                "(precision=0.0, recall=0.0); raw accuracy is driven by true-negative majority "
                "and must not be cited as positive-class validity."
            )
        aerial_n = summary["aerial_only"].get("n_rows", 0)
        street_n = summary["street_level_only"].get("n_rows", 0)
        if aerial_n > 0:
            notes.append(
                f"{aerial_n}/{len(df_labeled)} rows are aerial-only (Esri z19 without street-level imagery), "
                f"versus {street_n}/{len(df_labeled)} street-level rows; aerial-only labels cannot reliably "
                "observe curb ramps, widths, or overhead-occluded sidewalks."
            )
        if rd_pred_unknown > 0:
            notes.append(
                f"{rd_pred_unknown} road_sidewalk_inference rows with predicted_sidewalk_exists='unknown' "
                "(or blank) were excluded from binary negative predictions rather than scored as 'no'."
            )
        notes.append(
            "Labels from automated VLM pseudo-audits are weak proxy labels and require human street-level "
            "or field confirmation before publication claims."
        )
        summary["interpretation_note"] = " ".join(notes)
    else:
        summary["interpretation_note"] = "Awaiting human street-level ground-truth labels."

    return summary
