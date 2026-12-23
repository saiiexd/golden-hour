"""Paths and per-place settings. One place = one slug."""
from dataclasses import dataclass
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[2]
DATA = PIPELINE / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
CACHE = DATA / "cache"
HOSPITALS = PIPELINE / "hospitals"
WEB_DATA = PIPELINE.parent / "web" / "public" / "data"

# osmnx puts requests_timeout and overpass_url into its cache key: keep them fixed.
OSM_TIMEOUT_S = 300

# Two hospital points closer than this are treated as one campus.
CAMPUS_MERGE_M = 400.0


@dataclass(frozen=True)
class Place:
    query: str  # Nominatim query for the study area polygon
    label: str  # shown in the renderer
    gap_min: float  # "too far" threshold, minutes
    buffer_km: float  # roads and hospitals are fetched this far beyond the study area
    candidate_cell_m: float = 500.0  # grid size for new-hospital candidates


PLACES = {
    "hyderabad": Place("Hyderabad, Telangana, India", "Hyderabad", gap_min=10, buffer_km=5),
}


def place(slug: str) -> Place:
    try:
        return PLACES[slug]
    except KeyError:
        raise SystemExit(f"unknown place '{slug}'. Known: {', '.join(PLACES)}") from None
