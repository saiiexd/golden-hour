"""Algorithm: the road graph as an adjacency list."""
from collections.abc import Sequence

Adjacency = list[list[tuple[int, float]]]


def build_adjacency(
    n_nodes: int,
    src: Sequence[int],
    dst: Sequence[int],
    weight: Sequence[float],
) -> Adjacency:
    """Build a directed adjacency list.

    Input
        n_nodes  nodes are numbered 0 .. n_nodes-1
        src, dst, weight  same length E; edge i goes src[i] -> dst[i] and costs weight[i]
                          (seconds, always >= 0). They may be numpy arrays.
    Output
        adj, a list of length n_nodes. adj[a] lists (b, w) for every edge a -> b.
        A node with no outgoing edges gets an empty list.
        Parallel edges (two edges a -> b) may stay as they are.
        Return plain Python ints and floats, not numpy scalars.

    Target: O(V + E) time and memory.

    Note: the solver calls this with src and dst SWAPPED (reversed graph), so that
    a search outward from the hospitals gives each node's time TO a hospital,
    respecting one-way streets. This function itself just builds what it is given.
    """
    adj: Adjacency = [[] for _ in range(n_nodes)]  # one empty list per node
    for a, b, w in zip(src, dst, weight):
        # int()/float() turn numpy scalars into plain Python numbers.
        adj[int(a)].append((int(b), float(w)))
    return adj
