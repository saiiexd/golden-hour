"""Run the drive-time search and the greedy new-hospital step for one place.

engine "own"        the algo/ package (the default; the project's real result)
engine "reference"  networkx, for checking and for building the renderer early

Writes data/processed/<slug>_solution_<engine>.npz.
"""
import json
import time

import numpy as np

from . import reference
from .config import PROCESSED, place
from .hospitals import load_sources
from .prepare import RoadGraph, load_graph


def solution_path(slug: str, engine: str):
    return PROCESSED / f"{slug}_solution_{engine}.npz"


def candidate_sites(g: RoadGraph, dist: np.ndarray, threshold: float, cell_m: float) -> np.ndarray:
    """One candidate per grid cell, among study-area nodes farther than threshold/2.

    In each cell, take the node nearest the mean position of that cell's pool
    nodes. Nodes between threshold/2 and threshold are included because a site
    at the edge of a gap can cover more of it than one in the middle.
    """
    pool = np.flatnonzero(g.node_in_study & (dist > threshold / 2))
    if len(pool) == 0:
        return pool
    xy = g.xy[pool]
    cell = np.floor(xy / cell_m).astype(np.int64)
    _, inverse = np.unique(cell, axis=0, return_inverse=True)
    out = []
    for k in range(inverse.max() + 1):
        members = np.flatnonzero(inverse == k)
        centre = xy[members].mean(axis=0)
        out.append(pool[members[np.argmin(((xy[members] - centre) ** 2).sum(axis=1))]])
    return np.array(sorted(out), dtype=np.int64)


def _engine(name: str, g: RoadGraph):
    # Reversed edges (dst -> src): searching outward from hospitals on the reversed
    # graph gives every node's driving time TO its nearest hospital.
    if name == "own":
        from .algo.dijkstra import multi_source_dijkstra
        from .algo.graph import build_adjacency
        from .algo.greedy import best_new_site
        G = build_adjacency(g.n_nodes, g.edge_dst.tolist(), g.edge_src.tolist(), g.edge_time_s.tolist())
        return G, multi_source_dijkstra, best_new_site
    if name == "reference":
        G = reference.to_digraph(g.n_nodes, g.edge_dst, g.edge_src, g.edge_time_s)
        return G, reference.multi_source_dijkstra, reference.best_new_site
    raise SystemExit(f"unknown engine '{name}' (own | reference)")


def solve(slug: str, engine: str = "own") -> None:
    p = place(slug)
    g = load_graph(slug)
    sources, sites = load_sources(slug, g)
    T = p.gap_min * 60.0

    t0 = time.perf_counter()
    G, msd, best_site = _engine(engine, g)
    before = np.array(msd(G, sources.tolist()), dtype=np.float64)
    t1 = time.perf_counter()
    cands = candidate_sites(g, before, T, p.candidate_cell_m)
    best, gain = best_site(G, before.tolist(), cands.tolist(), T, g.node_in_study.tolist())
    t2 = time.perf_counter()
    after = np.array(msd(G, sources.tolist() + [best]), dtype=np.float64)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        solution_path(slug, engine),
        dist_before=before, dist_after=after, sources=sources, candidates=cands,
        new_site=np.int64(best), gain=np.int64(gain), threshold_s=np.float64(T),
        engine=np.str_(engine), sites=np.str_(json.dumps(sites)),
    )

    s = g.node_in_study
    print(f"{slug} [{engine}]: {len(sources)} hospital nodes, {len(cands)} candidates")
    print(f"  search {t1 - t0:.1f}s, greedy {t2 - t1:.1f}s")
    print(f"  study nodes > {p.gap_min:g} min: before {100 * np.mean(before[s] > T):.1f}%, "
          f"after {100 * np.mean(after[s] > T):.1f}% (gain {gain} nodes)")
    print(f"  unreachable study nodes: {int(np.isinf(before[s]).sum())}")
