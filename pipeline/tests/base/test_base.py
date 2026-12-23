"""Tests for the pipeline around the algorithms: hospital rules, candidates, export helpers."""
import math

import numpy as np
import pytest

from goldenhour import reference
from goldenhour.export import coverage_curve
from goldenhour.hospitals import auto_decision
from goldenhour.prepare import RoadGraph
from goldenhour.solve import candidate_sites

from ..graphs import TINY_EDGES, TINY_N, arrays


def test_reference_by_hand():
    G = reference.to_digraph(TINY_N, *arrays(TINY_EDGES))
    d = reference.multi_source_dijkstra(G, [0])
    assert d[:6] == [0.0, 2.0, 4.0, 7.0, 6.0, 5.0] and math.isinf(d[6])
    assert reference.best_new_site(G, d, [1, 5, 4], 4.0) == (5, 3)


def test_reference_keeps_cheapest_parallel_edge():
    G = reference.to_digraph(2, [0, 0], [1, 1], [5.0, 3.0])
    assert G[0][1]["w"] == 3.0


@pytest.mark.parametrize("name,emergency,expected", [
    ("Osmania General Hospital", "", "yes"),
    ("Community Health Centre, BARKAS", "", "yes"),
    ("Apollo Emergency Hospital", "yes", "yes"),
    ("Yashoda Super Speciality Hospital", "", "no"),
    ("Government Ayurvedic Hospital", "", "no"),
    ("RAJUS DENTAL", "yes", "no"),
    ("", "yes", "no"),
    ("CHC KHAIRATABAD", "", "yes"),  # "hair" inside a place name must not exclude it
    ("Government General and Chest Hospital", "", "yes"),
    ("Government Chest Hospital", "", "no"),
    ("Osmania General Hospital's Blood Bank", "", "no"),
    ("ESIC medical college OPD", "", "no"),
])
def test_hospital_rules(name, emergency, expected):
    assert auto_decision(name, emergency)[0] == expected


def test_coverage_curve():
    dist_s = np.array([0, 60, 120, 600, np.inf])
    curve = coverage_curve(dist_s, np.ones(5, bool), 3, step=1)
    assert curve == [0.8, 0.6, 0.4, 0.4]  # share still farther than 0, 1, 2, 3 min


def test_candidates_one_per_cell():
    x = np.array([0, 10, 20, 1000, 1010, 5000.0])
    g = RoadGraph(crs="", node_osmid=np.arange(6), node_x=x, node_y=np.zeros(6),
                  node_in_study=np.array([1, 1, 1, 1, 1, 0], bool),
                  edge_src=np.zeros(0, np.int32), edge_dst=np.zeros(0, np.int32),
                  edge_time_s=np.zeros(0), edge_len_m=np.zeros(0),
                  geom_offsets=np.zeros(1, np.int64), geom_xy=np.zeros((0, 2)))
    dist = np.array([900, 900, 900, 900, 100, 900.0])  # node 4 is not far; node 5 outside study
    assert candidate_sites(g, dist, 600, 500).tolist() == [1, 3]
