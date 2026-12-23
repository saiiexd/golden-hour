"""Download the drive network and hospitals from OpenStreetMap (Overpass).

The study area is the place polygon. Roads and hospitals are fetched from the
polygon grown by `buffer_km`, so a hospital just outside the boundary still
counts (otherwise edge areas look falsely dark). Statistics use study-area
nodes only; see prepare.py.

Writes data/raw/<slug>_drive.graphml, <slug>_hospitals.gpkg, <slug>_study.gpkg.
"""
import os

import osmnx as ox

from .config import CACHE, OSM_TIMEOUT_S, RAW, place

HOSPITAL_COLS = ["name", "healthcare", "emergency", "healthcare:speciality", "operator:type"]


def fetch(slug: str) -> None:
    p = place(slug)
    ox.settings.use_cache = True
    ox.settings.cache_folder = str(CACHE)
    ox.settings.requests_timeout = OSM_TIMEOUT_S
    if url := os.environ.get("OVERPASS_URL"):
        ox.settings.overpass_url = url

    RAW.mkdir(parents=True, exist_ok=True)
    study = ox.geocode_to_gdf(p.query)
    utm = study.estimate_utm_crs()
    fetch_area = study.to_crs(utm).buffer(p.buffer_km * 1000).to_crs(4326).iloc[0]

    G = ox.graph_from_polygon(fetch_area, network_type="drive", simplify=True)
    ox.save_graphml(G, RAW / f"{slug}_drive.graphml")

    h = ox.features_from_polygon(fetch_area, tags={"amenity": "hospital"})
    h = h[[c for c in HOSPITAL_COLS if c in h.columns] + ["geometry"]].reset_index()
    h.to_file(RAW / f"{slug}_hospitals.gpkg", driver="GPKG")
    study[["geometry"]].to_file(RAW / f"{slug}_study.gpkg", driver="GPKG")

    km2 = study.to_crs(utm).area.iloc[0] / 1e6
    print(f"{p.query}: study {km2:.0f} km2 (+{p.buffer_km} km buffer), "
          f"{G.number_of_nodes()} nodes, {G.number_of_edges()} edges, {len(h)} hospital tags")
