# HISTORICAL: exploration script from 23 Dec 2026, kept for the record. It reads the old
# data/<slug>_drive.graphml layout; the package (python -m goldenhour) replaces it.
"""Coverage check: how much of the road network is far from a hospital,
under different definitions of "hospital".

Uses networkx's built-in multi-source Dijkstra only to size the problem.
The project's own Dijkstra lives in src/goldenhour/algo/.
Reads files saved in data/ (no network).
Run: uv run python coverage_check.py [slug]   (default: chandigarh)
"""
import re
import sys

import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox

SLUG = sys.argv[1] if len(sys.argv) > 1 else "chandigarh"
G = ox.load_graphml(f"data/{SLUG}_drive.graphml")
G = ox.add_edge_speeds(G)  # OSM maxspeed, else imputed per road type
G = ox.add_edge_travel_times(G)
Gp = ox.project_graph(G)

h = gpd.read_file(f"data/{SLUG}_hospitals.gpkg").to_crs(Gp.graph["crs"])
h["pt"] = h.geometry.centroid
h["name"] = h["name"].fillna("")

# B: drop specialist / non-emergency / non-human / unnamed by name
NOT_EMERGENCY = re.compile(
    r"eye|cornea|dental|homeo|pet |fertility|cosmetic|de-?addiction|psychiatr|"
    r"mental|kidney|uro|gynae|opd|engineer|lab\b|clinic|dispe|arthroscopy|"
    r"endoscopy|child health|ayur|dhanwantry|cancer",
    re.I,
)

# C: public general hospitals (free emergency care) + anything tagged emergency=yes
PUBLIC = re.compile(
    r"pgi|gmch|gmsh|civil hospital|esic|government|govt|district hospital|"
    r"medical college|aiims|area hospital|community health|\bchc\b|osmania|"
    r"gandhi hospital|nims|employees.? state",
    re.I,
)


def dedupe(df, metres=400):
    """Collapse hospitals whose centroids are within `metres` (same campus)."""
    kept = []
    for _, r in df.iterrows():
        if all(r.pt.distance(k.pt) > metres for k in kept):
            kept.append(r)
    return gpd.GeoDataFrame(kept, crs=df.crs)


defs = {
    "A raw OSM": h,
    "B cleaned": dedupe(h[(h.name != "") & ~h.name.str.contains(NOT_EMERGENCY)]),
    "C public+emergency": dedupe(
        h[h.name.str.contains(PUBLIC) | (h.get("emergency") == "yes")]
    ),
}

node_ids = np.array(list(Gp.nodes))
node_xy = np.array([(Gp.nodes[n]["x"], Gp.nodes[n]["y"]) for n in node_ids])


def nearest(points):
    """Nearest road node per point (brute force; ~12k nodes is small)."""
    return {
        node_ids[np.argmin(((node_xy - (p.x, p.y)) ** 2).sum(axis=1))] for p in points
    }


R = Gp.reverse()  # time FROM every node TO the nearest hospital
N = Gp.number_of_nodes()
for label, df in defs.items():
    src = nearest(df.pt)
    t = nx.multi_source_dijkstra_path_length(R, src, weight="travel_time")
    unreach = N - len(t)
    far = {m: sum(1 for v in t.values() if v > m * 60) for m in (5, 10, 15, 30)}
    print(
        f"{label:20s} hospitals={len(df):3d} sites={len(src):3d} | "
        + " ".join(f">{m}min={100 * far[m] / N:5.1f}%" for m in far)
        + f" | unreachable={100 * unreach / N:.1f}% | max={max(t.values()) / 60:.1f} min"
    )
    if label.startswith("C"):
        print("   C list:", sorted(df.name))
