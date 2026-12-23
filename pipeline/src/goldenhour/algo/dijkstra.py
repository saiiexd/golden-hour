"""Algorithm: shortest paths with a binary heap (heapq)."""
import heapq
import math
from collections.abc import Iterable

from .graph import Adjacency


def multi_source_dijkstra(adj: Adjacency, sources: Iterable[int]) -> list[float]:
    """Distance from the NEAREST source to every node.

    Input
        adj      adjacency list from build_adjacency
        sources  node indices (may contain duplicates; may be empty)
    Output
        dist, a list of length len(adj):
            dist[s] == 0.0 for every source s
            dist[v] == shortest path length from any source to v
            dist[v] == math.inf if no source can reach v

    Must be ONE search, not one search per source.
    Target: O((V + E) log V) using heapq.
    """
    dist = [math.inf] * len(adj)
    heap: list[tuple[float, int]] = []

    # Seed every source at distance 0 in the same heap: one search, not one per source.
    for s in sources:
        s = int(s)
        if dist[s] != 0.0:  # skip duplicate sources
            dist[s] = 0.0
            heap.append((0.0, s))
    heapq.heapify(heap)

    while heap:
        d, u = heapq.heappop(heap)
        # heapq cannot lower a key, so a node may be pushed several times.
        # Only the entry matching dist[u] is current; older (larger) ones are stale.
        if d > dist[u]:
            continue
        # Edge weights are >= 0, so d is now final for u.
        for v, w in adj[u]:
            new_d = d + w
            if new_d < dist[v]:
                dist[v] = new_d
                heapq.heappush(heap, (new_d, v))
    return dist


def bounded_dijkstra(adj: Adjacency, source: int, cutoff: float) -> dict[int, float]:
    """Distances from a single source, stopping at `cutoff`.

    Output
        {node: distance} for every node with distance <= cutoff (the source maps to 0.0).
        Nodes farther than cutoff are NOT in the dict.

    The greedy step calls this hundreds of times, so it must stop exploring once
    the nearest unsettled node is beyond cutoff instead of searching the whole city.
    """
    source = int(source)
    dist: dict[int, float] = {source: 0.0}  # a dict, so we only touch nodes we reach
    heap: list[tuple[float, int]] = [(0.0, source)]

    while heap:
        d, u = heapq.heappop(heap)
        # Pops come out in increasing distance, so once one is past the cutoff,
        # every node still in the heap is too: nothing left can be within reach.
        if d > cutoff:
            break
        if d > dist[u]:  # stale entry, as in multi_source_dijkstra
            continue
        for v, w in adj[u]:
            new_d = d + w
            if new_d < dist.get(v, math.inf):
                dist[v] = new_d
                heapq.heappush(heap, (new_d, v))

    # dist may hold tentative values for nodes just past the cutoff; drop them.
    return {v: d for v, d in dist.items() if d <= cutoff}
