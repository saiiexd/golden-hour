"""Small graphs shared by the tests. Edges are (src, dst, weight)."""
import numpy as np

# A tiny directed road map with a one-way street and an unreachable node.
#
#   0 --2--> 1 --2--> 2
#   ^        |        |
#   1        5 (one   1
#   |        v  way)  v
#   3 <--1-- 4 <--1-- 5        6 (isolated)
TINY_N = 7
TINY_EDGES = [(0, 1, 2.0), (1, 2, 2.0), (1, 4, 5.0), (2, 5, 1.0), (5, 4, 1.0), (4, 3, 1.0), (3, 0, 1.0)]


def arrays(edges):
    e = np.array(edges, dtype=np.float64).reshape(-1, 3)
    return e[:, 0].astype(np.int32), e[:, 1].astype(np.int32), e[:, 2]


def random_graph(seed: int, n: int = 300, avg_degree: float = 3.0):
    """Random sparse directed graph with parallel edges and zero-weight edges."""
    rng = np.random.default_rng(seed)
    m = int(n * avg_degree)
    src = rng.integers(0, n, m).astype(np.int32)
    dst = rng.integers(0, n, m).astype(np.int32)
    w = rng.uniform(0, 100, m).round(1)
    w[rng.random(m) < 0.03] = 0.0
    dup = rng.choice(m, m // 20, replace=False)  # parallel edges with other weights
    src, dst = np.r_[src, src[dup]], np.r_[dst, dst[dup]]
    w = np.r_[w, rng.uniform(0, 100, len(dup)).round(1)]
    return n, src, dst, w
