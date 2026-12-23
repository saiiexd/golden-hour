"""Algorithm: where should one new hospital go?"""
from collections.abc import Sequence

from .dijkstra import bounded_dijkstra
from .graph import Adjacency


def best_new_site(
    adj: Adjacency,
    dist: Sequence[float],
    candidates: Sequence[int],
    threshold: float,
    counts: Sequence[bool] | None = None,
) -> tuple[int, int]:
    """Pick the candidate that rescues the most nodes from the gap.

    Input
        adj         same adjacency list used to compute dist
        dist        current distance of every node to its nearest hospital
        candidates  node indices that could host the new hospital
        threshold   "too far" limit, same unit as dist (seconds)
        counts      optional mask: only nodes with counts[v] True are counted
                    (nodes in the study area). None means count every node.
    Definition
        gap(v)  = dist[v] > threshold
        gain(c) = number of counted nodes v with gap(v) True whose distance
                  from c is <= threshold
    Output
        (best_candidate, its_gain). Ties go to the candidate that comes first in
        `candidates`. Raise ValueError if candidates is empty.

    Use bounded_dijkstra from dijkstra.py.
    """
    if len(candidates) == 0:
        raise ValueError("candidates is empty")

    if counts is None:
        counts = [True] * len(dist)
    # Work out once which nodes are in the gap and counted, instead of per candidate.
    in_gap = [bool(d > threshold and c) for d, c in zip(dist, counts)]

    best_site, best_gain = -1, -1
    for c in candidates:
        reached = bounded_dijkstra(adj, int(c), threshold)
        gain = sum(1 for v in reached if in_gap[v])
        # Strictly greater, so on a tie the earlier candidate is kept.
        if gain > best_gain:
            best_site, best_gain = int(c), gain
    return best_site, best_gain
