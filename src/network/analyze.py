"""
Pedestrian Network Continuity & Barrier Fragmentation Analysis Module.

Quantifies connected components, largest connected component (LCC) share,
dead-end nodes, and the fragmentation penalty caused by stair barriers across
Bangkok's pedestrian network.
"""

from __future__ import annotations

from typing import Any, Dict

import networkx as nx

from src.network.build_graph import build_wheelchair_subgraph


def analyze_network_topology(G: nx.Graph) -> Dict[str, Any]:
    """
    Compute comprehensive topological and accessibility continuity metrics
    comparing the full ambulatory network against the barrier-free wheelchair network.
    """
    if G.number_of_edges() == 0:
        return {
            "total_nodes": 0,
            "total_edges": 0,
            "total_length_km": 0.0,
            "walkable_length_km": 0.0,
            "stair_barrier_length_km": 0.0,
            "non_wheelchair_traversable_length_km": 0.0,
            "verified_wheelchair_length_km": 0.0,
            "bicycle_shared_length_km": 0.0,
            "ambulatory_components": 0,
            "wheelchair_components": 0,
            "fragmentation_increase_components": 0,
            "ambulatory_lcc_edge_ratio": 0.0,
            "wheelchair_lcc_edge_ratio": 0.0,
            "network_continuity_index": 0.0,
            "dead_end_node_count": 0,
            "dead_end_ratio": 0.0,
        }

    total_len_m = sum(d.get("length_m", 0.0) for _, _, d in G.edges(data=True))
    non_wc_len_m = sum(
        d.get("length_m", 0.0)
        for _, _, d in G.edges(data=True)
        if not d.get("wheelchair_traversable", True)
    )
    stair_len_m = sum(
        d.get("length_m", 0.0)
        for _, _, d in G.edges(data=True)
        if d.get("network_type") == "stairs" and not d.get("wheelchair_traversable", True)
    )
    walkable_len_m = total_len_m - non_wc_len_m

    verified_wc_len_m = sum(
        d.get("length_m", 0.0)
        for _, _, d in G.edges(data=True)
        if d.get("accessibility_evidence_class") == "verified_wheelchair"
    )
    bike_shared_len_m = sum(
        d.get("length_m", 0.0)
        for _, _, d in G.edges(data=True)
        if d.get("accessibility_evidence_class") == "bicycle_shared_evidence"
    )

    # Connected components on full ambulatory graph
    amb_components = list(nx.connected_components(G))
    amb_comp_count = len(amb_components)
    if amb_components:
        largest_amb = max(amb_components, key=len)
        amb_lcc_edges = G.subgraph(largest_amb).number_of_edges()
        amb_lcc_ratio = amb_lcc_edges / max(G.number_of_edges(), 1)
    else:
        amb_lcc_ratio = 0.0

    # Connected components on wheelchair barrier-free subgraph
    G_wc = build_wheelchair_subgraph(G)
    wc_components = list(nx.connected_components(G_wc)) if G_wc.number_of_edges() > 0 else []
    wc_comp_count = len(wc_components)
    if wc_components and G_wc.number_of_edges() > 0:
        largest_wc = max(wc_components, key=len)
        wc_lcc_sub = G_wc.subgraph(largest_wc)
        wc_lcc_edges = wc_lcc_sub.number_of_edges()
        wc_lcc_ratio = wc_lcc_edges / max(G_wc.number_of_edges(), 1)
        wc_lcc_len_m = sum(d.get("length_m", 0.0) for _, _, d in wc_lcc_sub.edges(data=True))
    else:
        wc_lcc_ratio = 0.0
        wc_lcc_len_m = 0.0

    # Dead-end nodes (degree == 1)
    dead_ends = sum(1 for _, deg in G.degree() if deg == 1)
    dead_end_ratio = dead_ends / max(G.number_of_nodes(), 1)

    # Continuity index: combines barrier-free share and largest component connectivity
    barrier_free_share = walkable_len_m / max(total_len_m, 1e-6)
    continuity_index = float(0.60 * barrier_free_share + 0.40 * wc_lcc_ratio)

    return {
        "total_nodes": G.number_of_nodes(),
        "total_edges": G.number_of_edges(),
        "total_length_km": round(total_len_m / 1000.0, 3),
        "walkable_length_km": round(walkable_len_m / 1000.0, 3),
        "stair_barrier_length_km": round(stair_len_m / 1000.0, 3),
        "non_wheelchair_traversable_length_km": round(non_wc_len_m / 1000.0, 3),
        "verified_wheelchair_length_km": round(verified_wc_len_m / 1000.0, 3),
        "bicycle_shared_length_km": round(bike_shared_len_m / 1000.0, 3),
        "ambulatory_components": amb_comp_count,
        "wheelchair_components": wc_comp_count,
        "fragmentation_increase_components": wc_comp_count - amb_comp_count,
        "ambulatory_lcc_edge_ratio": round(amb_lcc_ratio, 4),
        "wheelchair_lcc_edge_ratio": round(wc_lcc_ratio, 4),
        "wheelchair_lcc_length_km": round(wc_lcc_len_m / 1000.0, 3),
        "barrier_free_edge_ratio": round(barrier_free_share, 4),
        "network_continuity_index": round(continuity_index, 4),
        "dead_end_node_count": dead_ends,
        "dead_end_ratio": round(dead_end_ratio, 4),
    }
