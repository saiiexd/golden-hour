"""Export a solution for the renderer: typed arrays + a JSON manifest.

web/public/data/<slug>/
    vertices.bin  float32, 5 per vertex: x, y (metres from centre, y = north),
                  t_before, t_after (minutes to nearest hospital), in_study (0/1)
    indices.bin   uint32 pairs, one pair per line segment
    manifest.json bounds, hospitals, new site, coverage curves, labels

Each two-way street is drawn once. Points inside a street get a time
interpolated from its two end nodes, so the wave moves smoothly along it:
    t(f) = min(t_u + f * w, t_v + (1 - f) * w), f = fraction of length from u
"""
import json
from datetime import date

import numpy as np
import shapely

from .config import WEB_DATA, place
from .prepare import load_graph
from .solve import solution_path

UNREACHED_MIN = 1.0e4  # stands in for infinity in float32 data
SIMPLIFY_M = 2.0  # drop polyline points that move a street by less than this


def coverage_curve(dist_s: np.ndarray, mask: np.ndarray, max_min: float, step: float = 0.1):
    """Share of study nodes still farther than m minutes, for m = 0, step, ... max_min."""
    m = np.arange(0, max_min + step / 2, step)
    d = np.sort(dist_s[mask] / 60.0)
    return (1.0 - np.searchsorted(d, m, side="right") / len(d)).round(5).tolist()


def export(slug: str, engine: str = "own") -> None:
    p = place(slug)
    g = load_graph(slug)
    path = solution_path(slug, engine)
    if not path.exists():
        raise SystemExit(f"{path} missing: run `python -m goldenhour solve {slug} --engine {engine}`")
    sol = np.load(path)
    tb = np.minimum(sol["dist_before"] / 60.0, UNREACHED_MIN)
    ta = np.minimum(sol["dist_after"] / 60.0, UNREACHED_MIN)

    # one representative per undirected street
    u, v = g.edge_src.astype(np.int64), g.edge_dst.astype(np.int64)
    key = np.column_stack([np.minimum(u, v), np.maximum(u, v), np.round(g.edge_len_m).astype(np.int64)])
    _, keep = np.unique(key, axis=0, return_index=True)
    keep.sort()
    u, v, w_min = u[keep], v[keep], g.edge_time_s[keep] / 60.0

    lines = [shapely.LineString(g.geom_xy[g.geom_offsets[i]:g.geom_offsets[i + 1]]) for i in keep]
    lines = shapely.simplify(np.array(lines, dtype=object), SIMPLIFY_M, preserve_topology=False)
    pts, line_of = shapely.get_coordinates(lines, return_index=True)

    # position of each point along its street, as a fraction of the street length
    step = np.r_[0.0, np.hypot(*np.diff(pts, axis=0).T)]
    first = np.r_[True, line_of[1:] != line_of[:-1]]
    step[first] = 0.0
    cum = np.cumsum(step)
    cum -= np.repeat(cum[first], np.diff(np.r_[np.flatnonzero(first), len(cum)]))
    total = np.bincount(line_of, weights=step)
    f = np.divide(cum, total[line_of], out=np.zeros_like(cum), where=total[line_of] > 0)

    last = np.r_[first[1:], True]
    interior = ~(first | last)
    n = g.n_nodes
    vid = np.empty(len(pts), dtype=np.int64)
    vid[first] = u[line_of[first]]
    vid[last] = v[line_of[last]]
    vid[interior] = n + np.arange(interior.sum())

    lu, lv, lw, fi = u[line_of[interior]], v[line_of[interior]], w_min[line_of[interior]], f[interior]
    t_int_b = np.minimum(tb[lu] + fi * lw, tb[lv] + (1 - fi) * lw)
    t_int_a = np.minimum(ta[lu] + fi * lw, ta[lv] + (1 - fi) * lw)
    in_int = g.node_in_study[lu] & g.node_in_study[lv]

    centre = np.array([(g.node_x[g.node_in_study].min() + g.node_x[g.node_in_study].max()) / 2,
                       (g.node_y[g.node_in_study].min() + g.node_y[g.node_in_study].max()) / 2])
    xy = np.vstack([g.xy, pts[interior]]) - centre
    verts = np.column_stack([
        xy,
        np.r_[tb, t_int_b], np.r_[ta, t_int_a],
        np.r_[g.node_in_study, in_int].astype(np.float64),
    ]).astype(np.float32)

    same_line = line_of[1:] == line_of[:-1]
    seg = np.column_stack([vid[:-1][same_line], vid[1:][same_line]]).astype(np.uint32)

    out = WEB_DATA / slug
    out.mkdir(parents=True, exist_ok=True)
    verts.tofile(out / "vertices.bin")
    seg.tofile(out / "indices.bin")

    sites = json.loads(str(sol["sites"]))
    new = int(sol["new_site"])
    gap = p.gap_min
    study = g.xy[g.node_in_study] - centre
    manifest = {
        "slug": slug,
        "label": p.label,
        "engine": engine,
        "generated": date.today().isoformat(),
        "gapMinutes": gap,
        "vertexCount": len(verts),
        "segmentCount": len(seg),
        "vertexStride": 5,
        "unreachedMinutes": UNREACHED_MIN,
        "bounds": {"minX": float(study[:, 0].min()), "maxX": float(study[:, 0].max()),
                   "minY": float(study[:, 1].min()), "maxY": float(study[:, 1].max())},
        "hospitals": [{"name": s["name"], "x": float(s["x"] - centre[0]), "y": float(s["y"] - centre[1])}
                      for s in sites],
        "newSite": {"x": float(g.node_x[new] - centre[0]), "y": float(g.node_y[new] - centre[1]),
                    "gainNodes": int(sol["gain"])},
        "coverage": {
            "stepMinutes": 0.1,
            "before": coverage_curve(sol["dist_before"], g.node_in_study, 3 * gap),
            "after": coverage_curve(sol["dist_after"], g.node_in_study, 3 * gap),
        },
        "note": "Modelled free-flow drive time to the nearest public or emergency hospital. "
                "OSM road speeds in India are mostly imputed; real times with traffic are longer.",
        "attribution": "Road and hospital data: OpenStreetMap contributors (ODbL)",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    mb = (verts.nbytes + seg.nbytes) / 1e6
    print(f"{slug} [{engine}] -> {out}: {len(verts)} vertices, {len(seg)} segments, {mb:.1f} MB")
