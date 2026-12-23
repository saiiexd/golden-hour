"""Convert the raw OSM graph into plain arrays, once.

Everything downstream (your algorithms, the solver, the export) reads
data/processed/<slug>_graph.npz through `load_graph`, never the 130 MB GraphML.

Nodes are numbered 0..n-1. Edge i goes from edge_src[i] to edge_dst[i] in the
real driving direction (one-way streets appear once, two-way streets twice).
"""
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import osmnx as ox
import shapely

from .config import PROCESSED, RAW


@dataclass
class RoadGraph:
    crs: str  # projected CRS (metres) of node_x/node_y and geometry
    node_osmid: np.ndarray  # int64 [n]
    node_x: np.ndarray  # float64 [n], metres
    node_y: np.ndarray  # float64 [n], metres
    node_in_study: np.ndarray  # bool [n], inside the study polygon (stats use these)
    edge_src: np.ndarray  # int32 [e]
    edge_dst: np.ndarray  # int32 [e]
    edge_time_s: np.ndarray  # float64 [e], free-flow travel time
    edge_len_m: np.ndarray  # float64 [e]
    geom_offsets: np.ndarray  # int64 [e+1], edge i's polyline is geom_xy[off[i]:off[i+1]]
    geom_xy: np.ndarray  # float64 [m, 2]

    @property
    def n_nodes(self) -> int:
        return len(self.node_osmid)

    @property
    def xy(self) -> np.ndarray:
        return np.column_stack([self.node_x, self.node_y])


def graph_path(slug: str):
    return PROCESSED / f"{slug}_graph.npz"


def prepare(slug: str) -> RoadGraph:
    G = ox.load_graphml(RAW / f"{slug}_drive.graphml")
    G = ox.add_edge_speeds(G)  # OSM maxspeed where tagged, else imputed per road type
    G = ox.add_edge_travel_times(G)
    Gp = ox.project_graph(G)

    osmid = np.fromiter(Gp.nodes, dtype=np.int64)
    index = {n: i for i, n in enumerate(osmid)}
    x = np.array([Gp.nodes[n]["x"] for n in osmid])
    y = np.array([Gp.nodes[n]["y"] for n in osmid])

    src, dst, t, length, offsets, pts = [], [], [], [], [0], []
    for u, v, d in Gp.edges(data=True):
        src.append(index[u])
        dst.append(index[v])
        t.append(d["travel_time"])
        length.append(d["length"])
        if "geometry" in d:
            c = np.asarray(d["geometry"].coords)[:, :2]
        else:
            c = np.array([[x[index[u]], y[index[u]]], [x[index[v]], y[index[v]]]])
        pts.append(c)
        offsets.append(offsets[-1] + len(c))

    study_file = RAW / f"{slug}_study.gpkg"
    if study_file.exists():
        poly = gpd.read_file(study_file).to_crs(Gp.graph["crs"]).union_all()
        in_study = shapely.contains_xy(poly, x, y)
    else:  # data fetched without a buffer: the whole graph is the study area
        in_study = np.ones(len(osmid), dtype=bool)

    g = RoadGraph(
        crs=str(Gp.graph["crs"]),
        node_osmid=osmid,
        node_x=x,
        node_y=y,
        node_in_study=in_study,
        edge_src=np.array(src, dtype=np.int32),
        edge_dst=np.array(dst, dtype=np.int32),
        edge_time_s=np.array(t, dtype=np.float64),
        edge_len_m=np.array(length, dtype=np.float64),
        geom_offsets=np.array(offsets, dtype=np.int64),
        geom_xy=np.concatenate(pts),
    )
    PROCESSED.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(graph_path(slug), **{k: np.asarray(v) for k, v in vars(g).items()})
    print(f"{slug}: {g.n_nodes} nodes ({in_study.sum()} in study area), {len(g.edge_src)} edges, "
          f"{len(g.geom_xy)} geometry points -> {graph_path(slug).name}")
    return g


def load_graph(slug: str) -> RoadGraph:
    path = graph_path(slug)
    if not path.exists():
        raise SystemExit(f"{path} missing: run `python -m goldenhour prepare {slug}` first")
    z = np.load(path)
    return RoadGraph(**{k: (str(z[k]) if k == "crs" else z[k]) for k in z.files})
