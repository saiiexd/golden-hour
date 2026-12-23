"""networkx versions of the algo/ contracts.

Used by the tests to check algo/, and by `solve --engine reference` so the
renderer can be built before algo/ is finished. Same inputs, same outputs.
"""
import math
from collections.abc import Sequence

import networkx as nx
import numpy as np


def to_digraph(n_nodes: int, src, dst, weight) -> nx.DiGraph:
    """Directed graph; for parallel edges keep the cheapest (same shortest paths)."""
    G = nx.DiGraph()
    G.add_nodes_from(range(n_nodes))
    for a, b, w in zip(np.asarray(src).tolist(), np.asarray(dst).tolist(), np.asarray(weight).tolist()):
        if not G.has_edge(a, b) or w < G[a][b]["w"]:
            G.add_edge(a, b, w=w)
    return G


def multi_source_dijkstra(G: nx.DiGraph, sources) -> list[float]:
    dist = [math.inf] * G.number_of_nodes()
    sources = set(int(s) for s in sources)
    if sources:
        for v, d in nx.multi_source_dijkstra_path_length(G, sources, weight="w").items():
            dist[v] = float(d)
    return dist


def bounded_dijkstra(G: nx.DiGraph, source: int, cutoff: float) -> dict[int, float]:
    return {v: float(d) for v, d in
            nx.single_source_dijkstra_path_length(G, int(source), cutoff=cutoff, weight="w").items()}


def best_new_site(G: nx.DiGraph, dist: Sequence[float], candidates: Sequence[int],
                  threshold: float, counts: Sequence[bool] | None = None) -> tuple[int, int]:
    if len(candidates) == 0:
        raise ValueError("no candidates")
    gap = {v for v, d in enumerate(dist) if d > threshold and (counts is None or counts[v])}
    gains = [len(gap.intersection(bounded_dijkstra(G, c, threshold))) for c in candidates]
    i = max(range(len(gains)), key=gains.__getitem__)  # max() keeps the first of equal values
    return int(candidates[i]), gains[i]
