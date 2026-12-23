"""The hospital list: a reviewed CSV, not rules hidden in code.

hospitals/<slug>.csv has one row per OSM hospital feature. `include` decides
whether it is a source for the drive-time search; `reason` says why;
`reviewed=yes` marks rows a human checked, which `seed` never overwrites.

Definition used: hospitals likely to give emergency care to anyone, meaning
public general hospitals plus anything tagged emergency=yes, minus specialist
and non-emergency places. It is a modelling choice and is labelled as such.
"""
import csv
import re

import geopandas as gpd
import numpy as np

from .config import CAMPUS_MERGE_M, HOSPITALS, RAW
from .prepare import RoadGraph

FIELDS = ["osm_type", "osm_id", "name", "lon", "lat", "emergency", "include", "reason", "reviewed"]

PUBLIC = re.compile(
    r"government|govt|district hospital|area hospital|community health|\bchc\b|civil hospital|"
    r"medical college|aiims|esic?\b|employees.? state|osmania|gandhi hospital|nims|nizam",
    re.I,
)
# Never an emergency source, whatever else the name says.
NOT_EMERGENCY = re.compile(
    r"clinic|dental|dentist|homo?eo|ayurved|unani|cancer|oncology|diagnostic|blood bank|\bopd\b|"
    r"\beyes?\b|fertility|cosmetic|\bhair\b|transplant|de-?addiction|psychiatr|mental|\buphc\b|nird",
    re.I,
)
# Specialist, unless the name also says it is a general hospital ("General and Chest Hospital").
SPECIALIST = re.compile(r"\bchest\b|maternity|child|cardiac|\bent\b", re.I)
GENERAL = re.compile(r"\bgeneral\b", re.I)


def csv_path(slug: str):
    return HOSPITALS / f"{slug}.csv"


def auto_decision(name: str, emergency: str) -> tuple[str, str]:
    if not name.strip():
        return "no", "unnamed"
    if re.search(r"[ఀ-౿]", name):  # Telugu-only names: needs a human
        return "no", "non-Latin name, review by hand"
    if m := NOT_EMERGENCY.search(name):
        return "no", f"non-emergency: '{m.group(0)}'"
    if (m := SPECIALIST.search(name)) and not GENERAL.search(name):
        return "no", f"specialist: '{m.group(0)}'"
    if PUBLIC.search(name):
        return "yes", f"public: '{PUBLIC.search(name).group(0)}'"
    if emergency == "yes":
        return "yes", "tagged emergency=yes"
    return "no", "private, no emergency tag"


def seed(slug: str) -> None:
    """Create or refresh the CSV from raw OSM data, keeping reviewed rows."""
    h = gpd.read_file(RAW / f"{slug}_hospitals.gpkg").to_crs(4326)
    utm = h.estimate_utm_crs()
    pts = h.to_crs(utm).geometry.representative_point().to_crs(4326)

    path = csv_path(slug)
    kept = {}
    if path.exists():
        with path.open() as f:
            kept = {(r["osm_type"], r["osm_id"]): r for r in csv.DictReader(f) if r["reviewed"] == "yes"}

    rows = []
    for (_, r), p in zip(h.iterrows(), pts):
        key = (str(r["element"]), str(r["id"]))
        if key in kept:
            rows.append(kept[key])
            continue
        name = r.get("name") if isinstance(r.get("name"), str) else ""
        emergency = r.get("emergency") if isinstance(r.get("emergency"), str) else ""
        include, reason = auto_decision(name, emergency)
        rows.append(dict(osm_type=key[0], osm_id=key[1], name=name, lon=f"{p.x:.6f}",
                         lat=f"{p.y:.6f}", emergency=emergency, include=include,
                         reason=reason, reviewed="no"))
    rows.sort(key=lambda r: (r["include"] != "yes", r["name"].lower()))

    HOSPITALS.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    n_yes = sum(r["include"] == "yes" for r in rows)
    print(f"{path.name}: {len(rows)} rows, {n_yes} included, {len(kept)} reviewed rows kept")


def load_sources(slug: str, g: RoadGraph) -> tuple[np.ndarray, list[dict]]:
    """Included hospitals -> (sorted unique source node indices, site list for export).

    Points within CAMPUS_MERGE_M are merged (one campus, several OSM features).
    Each site snaps to its nearest road node.
    """
    path = csv_path(slug)
    if not path.exists():
        raise SystemExit(f"{path} missing: run `python -m goldenhour hospitals {slug}` first")
    with path.open() as f:
        rows = [r for r in csv.DictReader(f) if r["include"] == "yes"]
    if not rows:
        raise SystemExit(f"{path}: no rows with include=yes")

    pts = gpd.GeoSeries.from_xy([float(r["lon"]) for r in rows], [float(r["lat"]) for r in rows],
                                crs=4326).to_crs(g.crs)
    sites: list[dict] = []
    for r, p in zip(rows, pts):
        if any(np.hypot(p.x - s["x"], p.y - s["y"]) <= CAMPUS_MERGE_M for s in sites):
            continue
        sites.append({"name": r["name"], "x": p.x, "y": p.y})

    xy = g.xy
    for s in sites:
        s["node"] = int(np.argmin((xy[:, 0] - s["x"]) ** 2 + (xy[:, 1] - s["y"]) ** 2))
    return np.unique([s["node"] for s in sites]).astype(np.int64), sites
