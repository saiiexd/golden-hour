"""Algorithm tests: `uv run pytest tests/algo -q`.

Hand-worked answers first, then comparisons against networkx on random graphs
and (if the data is prepared) on the real Hyderabad road network.
"""
import math

import numpy as np
import pytest

from goldenhour import reference
from goldenhour.algo.dijkstra import bounded_dijkstra, multi_source_dijkstra
from goldenhour.algo.graph import build_adjacency
from goldenhour.algo.greedy import best_new_site

from ..graphs import TINY_EDGES, TINY_N, arrays, random_graph


@pytest.fixture
def tiny():
    return build_adjacency(TINY_N, *arrays(TINY_EDGES))


# ---- build_adjacency ---------------------------------------------------------

def test_adjacency_shape_and_direction(tiny):
    assert len(tiny) == TINY_N
    assert sorted(tiny[1]) == [(2, 2.0), (4, 5.0)]
    assert tiny[4] == [(3, 1.0)]  # one-way: 4 -> 3 only
    assert tiny[6] == []  # isolated node still has a slot


def test_adjacency_plain_python_types(tiny):
    b, w = tiny[0][0]
    assert type(b) is int and type(w) is float


def test_adjacency_keeps_parallel_edges():
    adj = build_adjacency(2, [0, 0], [1, 1], [5.0, 3.0])
    assert sorted(adj[0]) == [(1, 3.0), (1, 5.0)]


# ---- multi_source_dijkstra -----------------------------------------------------

def test_single_source_by_hand(tiny):
    d = multi_source_dijkstra(tiny, [0])
    assert d[:6] == [0.0, 2.0, 4.0, 7.0, 6.0, 5.0]  # 4 via 2->5->4 (6) beats 1->4 (7)
    assert math.isinf(d[6])


def test_multi_source_by_hand(tiny):
    d = multi_source_dijkstra(tiny, [0, 5])
    assert d[:6] == [0.0, 2.0, 4.0, 2.0, 1.0, 0.0]


def test_duplicate_and_empty_sources(tiny):
    assert multi_source_dijkstra(tiny, [0, 0, 0]) == multi_source_dijkstra(tiny, [0])
    assert all(math.isinf(x) for x in multi_source_dijkstra(tiny, []))


@pytest.mark.parametrize("seed", range(5))
def test_multi_source_matches_networkx(seed):
    n, src, dst, w = random_graph(seed)
    sources = np.random.default_rng(seed).choice(n, 4, replace=False).tolist()
    mine = multi_source_dijkstra(build_adjacency(n, src, dst, w), sources)
    ref = reference.multi_source_dijkstra(reference.to_digraph(n, src, dst, w), sources)
    assert mine == pytest.approx(ref)


# ---- bounded_dijkstra ------------------------------------------------------------

def test_bounded_by_hand(tiny):
    assert bounded_dijkstra(tiny, 0, 4.0) == {0: 0.0, 1: 2.0, 2: 4.0}  # cutoff is inclusive


@pytest.mark.parametrize("seed", range(5))
def test_bounded_matches_networkx(seed):
    n, src, dst, w = random_graph(seed)
    mine = bounded_dijkstra(build_adjacency(n, src, dst, w), 7, 120.0)
    ref = reference.bounded_dijkstra(reference.to_digraph(n, src, dst, w), 7, 120.0)
    assert mine.keys() == ref.keys()
    assert [mine[k] for k in sorted(mine)] == pytest.approx([ref[k] for k in sorted(ref)])


# ---- best_new_site ---------------------------------------------------------------

def test_greedy_by_hand(tiny):
    dist = multi_source_dijkstra(tiny, [0])  # gap at threshold 4: nodes 3, 4, 5 (and unreachable 6)
    assert best_new_site(tiny, dist, [1, 5, 4], 4.0) == (5, 3)  # 5 reaches 5, 4, 3
    assert best_new_site(tiny, dist, [3, 4], 4.0) == (4, 2)  # 3 rescues only itself
    assert best_new_site(tiny, dist, [1, 4], 4.0) == (1, 2)  # tie (both 2): earliest wins
    assert best_new_site(tiny, dist, [4, 1], 4.0) == (4, 2)
    with pytest.raises(ValueError):
        best_new_site(tiny, dist, [], 4.0)


def test_greedy_respects_counts(tiny):
    dist = multi_source_dijkstra(tiny, [0])
    counts = [True, True, True, False, False, True, True]  # 3 and 4 outside the study area
    assert best_new_site(tiny, dist, [5, 4], 4.0, counts) == (5, 1)


@pytest.mark.parametrize("seed", range(3))
def test_greedy_matches_networkx(seed):
    n, src, dst, w = random_graph(seed)
    rng = np.random.default_rng(seed)
    sources = rng.choice(n, 3, replace=False).tolist()
    cands = rng.choice(n, 40, replace=False).tolist()
    adj, G = build_adjacency(n, src, dst, w), reference.to_digraph(n, src, dst, w)
    dist = reference.multi_source_dijkstra(G, sources)
    assert best_new_site(adj, dist, cands, 60.0) == reference.best_new_site(G, dist, cands, 60.0)


# ---- the real city -------------------------------------------------------------

@pytest.mark.data
def test_hyderabad_matches_reference():
    from goldenhour.hospitals import load_sources
    from goldenhour.prepare import graph_path, load_graph
    if not graph_path("hyderabad").exists():
        pytest.skip("run `python -m goldenhour prepare hyderabad` first")
    g = load_graph("hyderabad")
    sources, _ = load_sources("hyderabad", g)
    args = (g.n_nodes, g.edge_dst, g.edge_src, g.edge_time_s)  # reversed, as the solver does
    mine = np.array(multi_source_dijkstra(build_adjacency(*args), sources.tolist()))
    ref = np.array(reference.multi_source_dijkstra(reference.to_digraph(*args), sources.tolist()))
    assert np.array_equal(np.isinf(mine), np.isinf(ref))
    assert np.allclose(mine[np.isfinite(ref)], ref[np.isfinite(ref)])
