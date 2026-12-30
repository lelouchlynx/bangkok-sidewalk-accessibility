"""
District-Level Spatial Aggregation Module.

Aggregates pedestrian footways, sidewalks, cycleways, crossings, stairs,
barriers, and road sidewalk attributes across all 50 Bangkok administrative
districts (Khet).
"""

from __future__ import annotations

import logging
from typing import Dict

import geopandas as gpd
import numpy as np
import pandas as pd

from src.accessibility.rules import MIN_UNOBSTRUCTED_WIDTH_M
from src.geospatial.features import compute_district_geospatial_features
from src.geospatial.spatial_join import BANGKOK_UTM_CRS, assign_districts_to_features

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _compute_lcc_length_m(
    geoms: np.ndarray,
    grid_m: float = 2.5,
) -> tuple[float, float]:
    """
    Compute (largest_connected_component_length_m, total_length_m) using fast
    union-find on endpoints snapped to a `grid_m` grid in projected CRS (EPSG:32647).
    """
    parent: Dict[tuple[int, int], tuple[int, int]] = {}
    comp_len: Dict[tuple[int, int], float] = {}

    def _find(x: tuple[int, int]) -> tuple[int, int]:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def _union(a: tuple[int, int], b: tuple[int, int], length: float) -> None:
        if a not in parent:
            parent[a] = a
            comp_len[a] = 0.0
        if b not in parent:
            parent[b] = b
            comp_len[b] = 0.0
        ra, rb = _find(a), _find(b)
        if ra == rb:
            comp_len[ra] += length
        else:
            if comp_len[ra] < comp_len[rb]:
                ra, rb = rb, ra
            parent[rb] = ra
            comp_len[ra] += comp_len[rb] + length

    total_len = 0.0
    for geom in geoms:
        if geom is None or geom.is_empty:
            continue
        gtype = geom.geom_type
        if gtype == "LineString":
            lines = (geom,)
        elif gtype == "MultiLineString":
            lines = tuple(geom.geoms)
        else:
            continue
        for ln in lines:
            coords = ln.coords
            if len(coords) < 2:
                continue
            seg_len = float(ln.length)
            if seg_len <= 0.0:
                continue
            a = (int(round(coords[0][0] / grid_m)), int(round(coords[0][1] / grid_m)))
            b = (int(round(coords[-1][0] / grid_m)), int(round(coords[-1][1] / grid_m)))
            _union(a, b, seg_len)
            total_len += seg_len

    max_comp = max(comp_len.values()) if comp_len else 0.0
    return max_comp, total_len


def aggregate_by_district(layers: Dict[str, gpd.GeoDataFrame]) -> gpd.GeoDataFrame:
    """
    Spatially join all Bangkok infrastructure layers to the 50 Bangkok districts
    and compute per-district physical, barrier, bicycle-evidence, and data-gap metrics.
    """
    gdf_districts = layers.get("districts", gpd.GeoDataFrame()).copy()
    if gdf_districts.empty:
        raise ValueError("Cannot aggregate by district: 'districts' layer is empty.")

    if "area_km2" not in gdf_districts.columns:
        gdf_districts["area_km2"] = (gdf_districts.to_crs(BANGKOK_UTM_CRS).area / 1e6).round(3)

    # Spatially join each infrastructure layer to districts and project to UTM for lengths
    fw = assign_districts_to_features(layers.get("footways", gpd.GeoDataFrame()), gdf_districts)
    cr = assign_districts_to_features(layers.get("crossings", gpd.GeoDataFrame()), gdf_districts)
    st = assign_districts_to_features(layers.get("stairs", gpd.GeoDataFrame()), gdf_districts)
    br = assign_districts_to_features(layers.get("barriers", gpd.GeoDataFrame()), gdf_districts)
    rd = assign_districts_to_features(layers.get("roads", gpd.GeoDataFrame()), gdf_districts)

    # Optional point-in-polygon deduplicated Traffy complaint counts per district
    # (avoids 25m segment-buffer double-counting across adjacent footways)
    traffy_obs_layer = layers.get("traffy_obstacles", gpd.GeoDataFrame())
    traffy_open_unique_by_dist: Dict[str, int] = {}
    traffy_total_unique_by_dist: Dict[str, int] = {}
    has_traffy_obs_layer = traffy_obs_layer is not None and not traffy_obs_layer.empty
    if has_traffy_obs_layer:
        tr_pts = traffy_obs_layer.copy()
        if "source" in tr_pts.columns:
            src_lower = tr_pts["source"].fillna("").astype(str).str.strip().str.lower()
            if src_lower.str.startswith("traffy").any():
                tr_pts = tr_pts[src_lower.str.startswith("traffy")].copy()
        if not tr_pts.empty:
            target_crs = gdf_districts.crs or "EPSG:4326"
            if tr_pts.crs is None:
                tr_pts = tr_pts.set_crs("EPSG:4326")
            if str(tr_pts.crs) != str(target_crs):
                tr_pts = tr_pts.to_crs(target_crs)
            join_cols = ["geometry"]
            if "id" in tr_pts.columns:
                join_cols.append("id")
            if "is_open" in tr_pts.columns:
                tr_pts["_is_open_int"] = pd.to_numeric(tr_pts["is_open"], errors="coerce").fillna(1).astype(int)
            else:
                tr_pts["_is_open_int"] = 1
            join_cols.append("_is_open_int")
            tr_joined = gpd.sjoin(
                tr_pts[join_cols],
                gdf_districts[["district_name_en", "geometry"]],
                how="inner",
                predicate="within",
            )
            if not tr_joined.empty:
                if "id" in tr_joined.columns:
                    traffy_total_unique_by_dist = tr_joined.groupby("district_name_en")["id"].nunique().to_dict()
                    traffy_open_unique_by_dist = (
                        tr_joined[tr_joined["_is_open_int"] == 1]
                        .groupby("district_name_en")["id"]
                        .nunique()
                        .to_dict()
                    )
                else:
                    traffy_total_unique_by_dist = tr_joined.groupby("district_name_en").size().to_dict()
                    traffy_open_unique_by_dist = (
                        tr_joined[tr_joined["_is_open_int"] == 1]
                        .groupby("district_name_en")
                        .size()
                        .to_dict()
                    )

    fw_utm = gpd.GeoDataFrame()
    if not fw.empty:
        fw_utm = fw.to_crs(BANGKOK_UTM_CRS)
        fw["length_km"] = fw_utm.geometry.length / 1000.0
        fw["width_num"] = pd.to_numeric(fw.get("width_m"), errors="coerce")
    if not st.empty:
        st_utm = st.to_crs(BANGKOK_UTM_CRS)
        st["length_km"] = st_utm.geometry.length / 1000.0
    if not rd.empty:
        rd_utm = rd.to_crs(BANGKOK_UTM_CRS)
        rd["length_km"] = rd_utm.geometry.length / 1000.0

    rows = []
    for _, d_row in gdf_districts.iterrows():
        d_en = str(d_row["district_name_en"])

        fw_d = fw[fw["district_name_en"] == d_en] if not fw.empty else gpd.GeoDataFrame()
        cr_d = cr[cr["district_name_en"] == d_en] if not cr.empty else gpd.GeoDataFrame()
        st_d = st[st["district_name_en"] == d_en] if not st.empty else gpd.GeoDataFrame()
        br_d = br[br["district_name_en"] == d_en] if not br.empty else gpd.GeoDataFrame()
        rd_d = rd[rd["district_name_en"] == d_en] if not rd.empty else gpd.GeoDataFrame()

        # Footway & Bikeable metrics
        fw_segs = len(fw_d)
        fw_len_km = float(fw_d["length_km"].sum()) if not fw_d.empty else 0.0
        sidewalk_segs = int((fw_d["target_type"] == "sidewalk").sum()) if not fw_d.empty else 0
        cycleway_segs = int((fw_d["target_type"] == "cycleway").sum()) if not fw_d.empty else 0
        cycleway_len_km = float(fw_d.loc[fw_d["target_type"] == "cycleway", "length_km"].sum()) if not fw_d.empty else 0.0

        if not fw_d.empty and "accessibility_evidence_class" in fw_d.columns:
            ev_col = fw_d["accessibility_evidence_class"]
            vc_mask = ev_col == "verified_wheelchair"
            unv_mask = ev_col == "walkable_unverified"
            inacc_mask = ev_col == "inaccessible"
            bk_mask = ev_col == "bicycle_shared_evidence"
            fw_stair_mask = ev_col == "barrier_stairs"
            verified_wc_segs = int(vc_mask.sum())
            verified_wc_km = float(fw_d.loc[vc_mask, "length_km"].sum())
            walkable_unv_segs = int(unv_mask.sum())
            walkable_unv_km = float(fw_d.loc[unv_mask, "length_km"].sum())
            inaccessible_segs = int(inacc_mask.sum())
            inaccessible_km = float(fw_d.loc[inacc_mask, "length_km"].sum())
            bike_shared_segs = int(bk_mask.sum())
            bike_shared_km = float(fw_d.loc[bk_mask, "length_km"].sum())
            fw_stair_segs = int(fw_stair_mask.sum())
            fw_stair_km = float(fw_d.loc[fw_stair_mask, "length_km"].sum())
            narrow_barrier_segs = int((inacc_mask & (fw_d["target_type"] != "cycleway")).sum())
            ped_mask = (fw_d["target_type"] != "cycleway") & (~bk_mask)
        else:
            verified_wc_segs = 0
            verified_wc_km = 0.0
            walkable_unv_segs = len(fw_d)
            walkable_unv_km = fw_len_km
            inaccessible_segs = 0
            inaccessible_km = 0.0
            bike_shared_segs = 0
            bike_shared_km = 0.0
            fw_stair_segs = 0
            fw_stair_km = 0.0
            narrow_barrier_segs = 0
            ped_mask = (fw_d["target_type"] != "cycleway") if not fw_d.empty else pd.Series(dtype=bool)

        fw_ped = fw_d[ped_mask] if not fw_d.empty else fw_d
        if not fw_ped.empty:
            if "width_status" in fw_ped.columns:
                ws_ped = fw_ped["width_status"].fillna("unknown").astype(str)
                osm_meas_mask = ws_ped == "measured"
                cv_meas_mask = ws_ped == "cv_measured"
                unk_w_mask = ws_ped == "unknown"
            else:
                osm_meas_mask = fw_ped["width_num"].notna() if "width_num" in fw_ped.columns else pd.Series(False, index=fw_ped.index)
                cv_meas_mask = pd.Series(False, index=fw_ped.index)
                unk_w_mask = ~osm_meas_mask
            width_measured = int(osm_meas_mask.sum())
            width_compliant = int((osm_meas_mask & (fw_ped["width_num"] >= MIN_UNOBSTRUCTED_WIDTH_M)).sum())
            cv_width_measured_ped = int(cv_meas_mask.sum())
            cv_width_compliant_ped = int((cv_meas_mask & (fw_ped["width_num"] >= MIN_UNOBSTRUCTED_WIDTH_M)).sum())
            width_unknown = int(unk_w_mask.sum())
        else:
            width_measured = 0
            width_compliant = 0
            cv_width_measured_ped = 0
            cv_width_compliant_ped = 0
            width_unknown = 0
        post_cv_width_observed = width_measured + cv_width_measured_ped
        post_cv_width_compliant = width_compliant + cv_width_compliant_ped

        # Connected-component continuity (2.5m endpoint snapping in EPSG:32647), 0% cycleway contamination
        if not fw_ped.empty and not fw_utm.empty:
            ped_geoms_utm = fw_utm.loc[fw_ped.index, "geometry"].values
            ped_max_len, ped_total_len = _compute_lcc_length_m(ped_geoms_utm, grid_m=2.5)
            if "accessibility_evidence_class" in fw_ped.columns:
                wc_trav_mask = (
                    (~fw_ped["accessibility_evidence_class"].isin(["inaccessible", "barrier_stairs", "bicycle_shared_evidence"]))
                    & (fw_ped["target_type"] != "stairs")
                    & (fw_ped["target_type"] != "cycleway")
                )
            else:
                wc_trav_mask = (fw_ped["target_type"] != "stairs") & (fw_ped["target_type"] != "cycleway")
            wc_idx = fw_ped.index[wc_trav_mask]
            wc_max_len, _ = _compute_lcc_length_m(fw_utm.loc[wc_idx, "geometry"].values, grid_m=2.5) if len(wc_idx) > 0 else (0.0, 0.0)
            ped_lcc_ratio = float(np.clip(ped_max_len / ped_total_len, 0.0, 1.0)) if ped_total_len > 0.0 else 0.0
            wc_lcc_ratio = float(np.clip(wc_max_len / ped_total_len, 0.0, 1.0)) if ped_total_len > 0.0 else 0.0
        else:
            ped_lcc_ratio = 0.0
            wc_lcc_ratio = 0.0

        # Crossings
        crossing_cnt = len(cr_d)
        sig_crossings = int((cr_d["traffic_signals"] == "yes").sum()) if not cr_d.empty and "traffic_signals" in cr_d.columns else 0
        marked_crossings = int(cr_d["crossing_type"].isin(["marked", "zebra", "traffic_signals"]).sum()) if not cr_d.empty and "crossing_type" in cr_d.columns else 0
        curb_lowered = int(cr_d["kerb"].isin(["lowered", "flush", "no"]).sum()) if not cr_d.empty and "kerb" in cr_d.columns else 0
        tactile_crossings = int((cr_d["tactile_paving"] == "yes").sum()) if not cr_d.empty and "tactile_paving" in cr_d.columns else 0

        # Stairs & Ramps
        stair_segs = len(st_d)
        stair_len_km = float(st_d["length_km"].sum()) if not st_d.empty else 0.0
        if not st_d.empty:
            st_ramp = st_d.get("ramp", pd.Series("unknown", index=st_d.index))
            st_ramp_wc = st_d.get("ramp_wheelchair", pd.Series("unknown", index=st_d.index))
            st_ramp_bk = st_d.get("ramp_bicycle", pd.Series("unknown", index=st_d.index))
            st_wc = st_d.get("wheelchair", pd.Series("no", index=st_d.index))
            wc_ramped_mask = (
                (st_ramp_wc == "yes")
                | st_wc.isin(["yes", "designated"])
                | ((st_ramp == "yes") & (st_ramp_bk != "yes") & (st_wc != "no"))
            )
            bike_ramped_mask = st_ramp_bk == "yes"
            ramped_stairs = int(wc_ramped_mask.sum())
            bike_ramped_stairs = int(bike_ramped_mask.sum())
            unramped_stairs = int((~(wc_ramped_mask | bike_ramped_mask)).sum())
        else:
            ramped_stairs = 0
            bike_ramped_stairs = 0
            unramped_stairs = 0

        # Barriers & Curbs
        barrier_cnt = len(br_d)
        obstacle_nodes = int((br_d["node_role"] == "physical_obstacle").sum()) if not br_d.empty and "node_role" in br_d.columns else 0
        accessible_curb_nodes = int((br_d["node_role"] == "accessible_curb_or_gate").sum()) if not br_d.empty and "node_role" in br_d.columns else 0

        # Roads (separate exhaustively fetched arterials from tag-filtered local streets)
        road_segs = len(rd_d)
        road_len_km = float(rd_d["length_km"].sum()) if not rd_d.empty else 0.0
        rd_sw_yes = int((rd_d["sidewalk_exists"] == "yes").sum()) if not rd_d.empty and "sidewalk_exists" in rd_d.columns else 0
        rd_sw_no = int((rd_d["sidewalk_exists"] == "no").sum()) if not rd_d.empty and "sidewalk_exists" in rd_d.columns else 0
        rd_sw_unk = int((rd_d["sidewalk_exists"] == "unknown").sum()) if not rd_d.empty and "sidewalk_exists" in rd_d.columns else 0
        rd_cycle = int((~rd_d.get("cycleway", pd.Series("unknown", index=rd_d.index)).isin(["unknown", "no", "none"])).sum()) if not rd_d.empty else 0

        if not rd_d.empty and "highway" in rd_d.columns:
            art_d = rd_d[rd_d["highway"].isin(["primary", "secondary", "tertiary"])]
        else:
            art_d = rd_d
        art_segs = len(art_d)
        art_len_km = float(art_d["length_km"].sum()) if not art_d.empty else 0.0
        art_sw_yes = int((art_d["sidewalk_exists"] == "yes").sum()) if not art_d.empty and "sidewalk_exists" in art_d.columns else 0
        art_sw_no = int((art_d["sidewalk_exists"] == "no").sum()) if not art_d.empty and "sidewalk_exists" in art_d.columns else 0
        art_sw_unk = int((art_d["sidewalk_exists"] == "unknown").sum()) if not art_d.empty and "sidewalk_exists" in art_d.columns else 0

        # Optional real Traffy / CV / ML enrichment metrics (default strictly to 0 when absent)
        if not fw_d.empty and "traffy_obstacle_count" in fw_d.columns:
            traffy_obs_cnt = int(pd.to_numeric(fw_d["traffy_obstacle_count"], errors="coerce").fillna(0).sum())
        else:
            traffy_obs_cnt = 0
        if not fw_d.empty and "traffy_open_count" in fw_d.columns:
            traffy_open_cnt = int(pd.to_numeric(fw_d["traffy_open_count"], errors="coerce").fillna(0).sum())
        else:
            traffy_open_cnt = 0
        if has_traffy_obs_layer:
            traffy_open_unique_cnt = int(traffy_open_unique_by_dist.get(d_en, 0))
            traffy_total_unique_cnt = int(traffy_total_unique_by_dist.get(d_en, 0))
        else:
            traffy_open_unique_cnt = traffy_open_cnt
            traffy_total_unique_cnt = traffy_obs_cnt

        if not fw_d.empty:
            if "cv_verified" in fw_d.columns:
                cv_verified_cnt = int(fw_d["cv_verified"].fillna(False).astype(bool).sum())
            elif "wheelchair_evidence_source" in fw_d.columns:
                cv_verified_cnt = int((fw_d["wheelchair_evidence_source"] == "cv_detection").sum())
            else:
                cv_verified_cnt = 0

            cv_matched_cnt = cv_verified_cnt
            if "accessibility_evidence_class" in fw_d.columns and "wheelchair_evidence_source" in fw_d.columns:
                cv_promoted_wc_cnt = int(
                    (
                        (fw_d["accessibility_evidence_class"] == "verified_wheelchair")
                        & (fw_d["wheelchair_evidence_source"] == "cv_detection")
                    ).sum()
                )
            else:
                cv_promoted_wc_cnt = 0
            cv_obs_flagged_cnt = (
                int(fw_d["cv_obstacle_blocked"].fillna(False).astype(bool).sum())
                if "cv_obstacle_blocked" in fw_d.columns
                else 0
            )

            cv_width_cnt = (
                int((fw_d["width_status"] == "cv_measured").sum())
                if "width_status" in fw_d.columns
                else 0
            )
            if "cv_curb_ramp" in fw_d.columns:
                cv_ramp_cnt = int(fw_d["cv_curb_ramp"].fillna(False).astype(bool).sum())
            elif "cv_curb_ramp_detected" in fw_d.columns:
                cv_ramp_cnt = int(fw_d["cv_curb_ramp_detected"].fillna(False).astype(bool).sum())
            else:
                cv_ramp_cnt = 0

            cv_tactile_cnt = (
                int(fw_d["cv_tactile_detected"].fillna(False).astype(bool).sum())
                if "cv_tactile_detected" in fw_d.columns
                else 0
            )

            ml_cols_present = [
                c for c in ("ml_enrichment_confidence", "ml_predicted_width_m", "ml_curb_ramp_prob", "ml_tactile_paving_prob")
                if c in fw_d.columns
            ]
            if ml_cols_present:
                ml_enriched_cnt = int(fw_d[ml_cols_present].notna().any(axis=1).sum())
            else:
                ml_enriched_cnt = 0
        else:
            cv_verified_cnt = 0
            cv_matched_cnt = 0
            cv_promoted_wc_cnt = 0
            cv_obs_flagged_cnt = 0
            cv_width_cnt = 0
            cv_ramp_cnt = 0
            cv_tactile_cnt = 0
            ml_enriched_cnt = 0

        rows.append({
            "osm_id": d_row["osm_id"],
            "district_code": d_row.get("district_code", f"BKK-{d_row['osm_id']}"),
            "name": d_row["name"],
            "name_en": d_row["name_en"],
            "district_name_en": d_en,
            "area_km2": float(d_row["area_km2"]),
            "footway_segments": fw_segs,
            "footway_length_km": round(fw_len_km, 3),
            "sidewalk_segments": sidewalk_segs,
            "cycleway_segments": cycleway_segs,
            "cycleway_length_km": round(cycleway_len_km, 3),
            "verified_wheelchair_segments": verified_wc_segs,
            "verified_wheelchair_km": round(verified_wc_km, 3),
            "walkable_unverified_segments": walkable_unv_segs,
            "walkable_unverified_km": round(walkable_unv_km, 3),
            "inaccessible_segments": inaccessible_segs,
            "inaccessible_km": round(inaccessible_km, 3),
            "bicycle_shared_segments": bike_shared_segs,
            "bicycle_shared_km": round(bike_shared_km, 3),
            "footway_barrier_stairs_segments": fw_stair_segs,
            "footway_barrier_stairs_km": round(fw_stair_km, 3),
            "narrow_barrier_segments": narrow_barrier_segs,
            "width_measured_segments": width_measured,
            "width_compliant_segments": width_compliant,
            "cv_width_measured_ped_segments": cv_width_measured_ped,
            "cv_width_compliant_ped_segments": cv_width_compliant_ped,
            "post_cv_width_observed_segments": post_cv_width_observed,
            "post_cv_width_compliant_segments": post_cv_width_compliant,
            "width_unknown_segments": width_unknown,
            "crossing_count": crossing_cnt,
            "signalized_crossings": sig_crossings,
            "marked_crossings": marked_crossings,
            "curb_lowered_crossings": curb_lowered,
            "tactile_crossings": tactile_crossings,
            "stair_segments": stair_segs,
            "stair_length_km": round(stair_len_km, 3),
            "ramped_stairs": ramped_stairs,
            "bicycle_ramped_stairs": bike_ramped_stairs,
            "unramped_barrier_stairs": unramped_stairs,
            "barrier_node_count": barrier_cnt,
            "physical_obstacle_nodes": obstacle_nodes,
            "accessible_curb_nodes": accessible_curb_nodes,
            "road_segments": road_segs,
            "road_length_km": round(road_len_km, 3),
            "road_sidewalk_yes": rd_sw_yes,
            "road_sidewalk_no": rd_sw_no,
            "road_sidewalk_unknown": rd_sw_unk,
            "road_cycleway_segments": int(rd_cycle),
            "arterial_road_segments": art_segs,
            "arterial_road_length_km": round(art_len_km, 3),
            "arterial_sidewalk_yes": art_sw_yes,
            "arterial_sidewalk_no": art_sw_no,
            "arterial_sidewalk_unknown": art_sw_unk,
            "traffy_obstacle_count": traffy_obs_cnt,
            "traffy_open_count": traffy_open_cnt,
            "traffy_obstacle_unique_count": traffy_total_unique_cnt,
            "traffy_open_unique_count": traffy_open_unique_cnt,
            "pedestrian_lcc_ratio": round(ped_lcc_ratio, 4),
            "wheelchair_lcc_ratio": round(wc_lcc_ratio, 4),
            "cv_verified_segments": cv_verified_cnt,
            "cv_matched_segments": cv_matched_cnt,
            "cv_promoted_wheelchair_segments": cv_promoted_wc_cnt,
            "cv_obstacle_flagged_segments": cv_obs_flagged_cnt,
            "cv_width_measured_segments": cv_width_cnt,
            "cv_curb_ramp_detections": cv_ramp_cnt,
            "cv_tactile_detections": cv_tactile_cnt,
            "ml_enriched_segments": ml_enriched_cnt,
            "geometry": d_row.geometry,
        })

    agg_df = pd.DataFrame(rows)
    enriched_df = compute_district_geospatial_features(agg_df)
    gdf_out = gpd.GeoDataFrame(enriched_df, geometry="geometry", crs=gdf_districts.crs or "EPSG:4326")
    logger.info("Aggregated accessibility metrics across %d Bangkok districts.", len(gdf_out))
    return gdf_out
