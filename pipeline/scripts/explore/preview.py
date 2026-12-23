# HISTORICAL: exploration script from 23 Dec 2026, kept for the record. It reads the old
# data/<slug>_drive.graphml layout; the package (python -m goldenhour) replaces it.
"""Golden Hour preview stills (matplotlib mock of the planned Three.js look).
Real data: <slug> roads + hospitals (definition C, hand-cleaned).
Drive times use networkx here only for the preview; the project's Dijkstra lives in src/goldenhour/algo/.
"""
import re
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import networkx as nx
import numpy as np
import osmnx as ox
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap

SLUG, LABEL, OUT = sys.argv[1], sys.argv[2], Path(sys.argv[3])
GAP = float(sys.argv[4])  # minutes that count as "too far"
T1, T2, T3 = (float(x) for x in sys.argv[5:8])
OUT.mkdir(parents=True, exist_ok=True)

G = ox.load_graphml(f"data/{SLUG}_drive.graphml")
G = ox.add_edge_speeds(G)
G = ox.add_edge_travel_times(G)
Gp = ox.project_graph(G)

PUBLIC = re.compile(
    r"pgi|gmch|gmsh|civil hospital|esic|government|govt|district hospital|"
    r"medical college|aiims|area hospital|community health|\bchc\b|employees.? state|"
    r"osmania|gandhi hospital|nims|nizam",
    re.I,
)
JUNK = re.compile(r"hair|transplant|clinic|dental|dentist|homo?eo|ayurved|cancer|oncology|diagnostic|"
                  r"blood bank|opd|\bent\b|chest|maternity|child|cardiac|uphc|nird|^$|[\u0C00-\u0C7F]", re.I)
h = gpd.read_file(f"data/{SLUG}_hospitals.gpkg").to_crs(Gp.graph["crs"])
h["name"] = h["name"].fillna("")
h["pt"] = h.geometry.centroid
h = h[(h.name.str.contains(PUBLIC) | (h.get("emergency") == "yes")) & ~h.name.str.contains(JUNK)]
kept = []
for _, r in h.iterrows():
    if all(r.pt.distance(k.pt) > 400 for k in kept):
        kept.append(r)
print("hospitals:", len(kept), sorted(k["name"] for k in kept))

ids = np.array(list(Gp.nodes))
xy = np.array([(Gp.nodes[n]["x"], Gp.nodes[n]["y"]) for n in ids])
idx = {n: i for i, n in enumerate(ids)}


def nearest(p):
    return ids[np.argmin(((xy - (p.x, p.y)) ** 2).sum(axis=1))]


src = {nearest(k.pt) for k in kept}
R = Gp.reverse()


def arrival(sources):
    t = nx.multi_source_dijkstra_path_length(R, sources, weight="travel_time")
    a = np.full(len(ids), np.inf)
    for n, v in t.items():
        a[idx[n]] = v / 60
    return a


A = arrival(src)

# Greedy pick of one new hospital: among spread-out far nodes, the one that
# most reduces road nodes beyond 15 min.
far = np.where(np.isfinite(A) & (A > GAP))[0]
rng = np.random.default_rng(0)
cand = rng.choice(far, size=min(60, len(far)), replace=False)
best, best_gain = None, -1
for c in cand:
    tc = nx.single_source_dijkstra_path_length(R, ids[c], cutoff=GAP * 60, weight="travel_time")
    gain = sum(1 for n in tc if A[idx[n]] > GAP)
    if gain > best_gain:
        best, best_gain = ids[c], gain
A2 = arrival(src | {best})
print(f">{GAP} min before {100*np.mean(A>GAP):.1f}%  after {100*np.mean(A2>GAP):.1f}%")

# Edge segments with geometry
segs, eu, ev = [], [], []
for u, v, d in Gp.edges(data=True):
    if "geometry" in d:
        c = np.asarray(d["geometry"].coords)
    else:
        c = np.array([xy[idx[u]], xy[idx[v]]])
    segs.append(c)
    eu.append(idx[u])
    ev.append(idx[v])
eu, ev = np.array(eu), np.array(ev)

BG = "#07060b"
gold = LinearSegmentedColormap.from_list(
    "golden", ["#fff6d8", "#ffc94a", "#ff8a2a", "#c2410c", "#5b1a2e"]
)
DARK = "#1b1f2e"


def frame(arr, t, name, title, sub, new_site=None, show_gaps=False):
    ea = np.minimum(arr[eu], arr[ev])
    fig = plt.figure(figsize=(12, 12), dpi=150, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1], facecolor=BG)
    ax.set_aspect("equal")
    ax.axis("off")
    reached = ea <= t
    # unreached streets: faint cold lines
    ax.add_collection(LineCollection([s for s, r in zip(segs, reached) if not r],
                                     colors=DARK, linewidths=0.35, alpha=0.9))
    rs = [s for s, r in zip(segs, reached) if r]
    rv = ea[reached]
    cols = gold(np.clip(rv / (2 * GAP), 0, 1))
    # glow pass, then core pass
    ax.add_collection(LineCollection(rs, colors=cols, linewidths=2.4, alpha=0.10))
    ax.add_collection(LineCollection(rs, colors=cols, linewidths=0.55, alpha=0.95))
    # bright wavefront band
    front = reached & (ea > t - 0.08 * t) & (new_site is None) & (name != "04_gaps.png")
    if np.isfinite(t) and front.any():
        fs = [s for s, f in zip(segs, front) if f]
        ax.add_collection(LineCollection(fs, colors="#fffbea", linewidths=3.5, alpha=0.18))
        ax.add_collection(LineCollection(fs, colors="#fffbea", linewidths=0.9, alpha=1))
    if new_site is not None:
        gained = (np.minimum(A[eu], A[ev]) > t) & reached
        gs = [s for s, g in zip(segs, gained) if g]
        ax.add_collection(LineCollection(gs, colors="#5eead4", linewidths=3, alpha=0.15))
        ax.add_collection(LineCollection(gs, colors="#5eead4", linewidths=0.8, alpha=1))
    hp = np.array([xy[idx[s]] for s in src])
    for s_, a_ in ((260, 0.08), (90, 0.25), (14, 1)):
        ax.scatter(hp[:, 0], hp[:, 1], s=s_, c="#ffffff", alpha=a_, lw=0, zorder=5)
    if new_site is not None:
        p = xy[idx[new_site]]
        for s_, a_ in ((900, 0.08), (300, 0.25), (40, 1)):
            ax.scatter(*p, s=s_, c="#5eead4", alpha=a_, lw=0, zorder=6)
        ax.annotate("new hospital", p, xytext=(18, 14), textcoords="offset points",
                    color="#ffffff", fontsize=12, weight="bold", family="DejaVu Sans", zorder=8,
                    path_effects=[pe.withStroke(linewidth=4, foreground=BG)])
    ax.set_xlim(xy[:, 0].min() - 500, xy[:, 0].max() + 500)
    ax.set_ylim(xy[:, 1].min() - 500, xy[:, 1].max() + 500)
    fig.text(0.04, 0.955, title, color="#f5efe0", fontsize=22, family="DejaVu Sans", weight="bold")
    fig.text(0.04, 0.93, sub, color="#a8a29e", fontsize=12, family="DejaVu Sans")
    fig.text(0.04, 0.03, "Modelled free-flow drive time to nearest public / emergency hospital. "
             "Data: OpenStreetMap contributors.", color="#57534e", fontsize=9)
    fig.savefig(OUT / name, facecolor=BG)
    plt.close(fig)
    print("saved", name)


pct = lambda a, m: 100 * np.mean(a > m)
fmt = lambda m: f"{m:g} min"
frame(A, T1, "01_wave.png", f"{LABEL}  ·  {fmt(T1)}", f"{len(src)} hospitals. Waves spread along real roads.")
frame(A, T2, "02_wave.png", fmt(T2), f"{pct(A,T2):.0f}% of the road network still dark")
frame(A, T3, "03_wave.png", fmt(T3), f"{pct(A,T3):.0f}% still dark")
frame(A, GAP, "04_gaps.png", "The dark gaps",
      f"{pct(A,GAP):.1f}% of the road network is more than {fmt(GAP)} from a hospital")
frame(A2, GAP, "05_new_hospital.png", "One new hospital",
      f"More than {fmt(GAP)} away: {pct(A,GAP):.1f}% -> {pct(A2,GAP):.1f}%. Teal = newly covered roads",
      new_site=best)
