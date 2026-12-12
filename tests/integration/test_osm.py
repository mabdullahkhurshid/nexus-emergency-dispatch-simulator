"""OSM-01 .. OSM-05: the bundled Lahore network (real OpenStreetMap data)."""

import json
import math

import pytest

from nexus.algorithms.routing import reachable_from, reaching
from nexus.analytics.metrics import summarize
from nexus.dispatch.strategies import make_strategy
from nexus.domain.city_sources import is_strongly_connected, load_city_json
from nexus.errors import ScenarioError
from nexus.resources import data_path
from nexus.simulation.scenarios import build_scenario, load_city

LAHORE = data_path("lahore.json")


@pytest.fixture(scope="module")
def raw():
    return json.loads(LAHORE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def lahore():
    return load_city("lahore", seed=0)


def test_osm01_counts_match_the_file(raw, lahore):
    assert len(lahore) == len(raw["nodes"])
    assert lahore.road_count == len(raw["roads"])
    assert len(lahore.stations) == len(raw["stations"])
    assert 1_000 <= len(lahore) <= 3_000  # the size the plan asked for


def test_osm01_attribution_is_kept(lahore):
    assert "OpenStreetMap contributors" in lahore.attribution
    assert lahore.name.startswith("Lahore")


def test_osm01_every_service_is_present(lahore):
    kinds = {s.type.value for s in lahore.stations}
    assert kinds == {"hospital", "fire_station", "police_station"}


def test_osm02_strongly_connected(lahore):
    assert is_strongly_connected(lahore)


def test_osm02_every_station_reaches_every_junction_and_back(lahore):
    every = set(lahore.nodes)
    for station in lahore.stations:
        assert reachable_from(lahore, station.node) == every
        assert reaching(lahore, station.node) == every


def test_osm03_lengths_agree_with_projected_coordinates(lahore):
    nodes = lahore.nodes
    ratios = []
    for road in lahore.roads():
        chord = math.dist((nodes[road.u].x, nodes[road.u].y), (nodes[road.v].x, nodes[road.v].y))
        assert road.length_m >= chord - 0.5  # never shorter than straight (coords rounded)
        ratios.append(road.length_m / max(chord, 1.0))
    ratios.sort()
    assert ratios[len(ratios) // 2] < 1.05  # most segments are nearly straight
    min_x, min_y, max_x, max_y = lahore.bounds()
    assert 8_000 < max_x - min_x < 16_000 and 9_000 < max_y - min_y < 17_000  # ~12 x 13 km


def test_osm04_missing_file(tmp_path):
    with pytest.raises(ScenarioError) as info:
        load_city_json(tmp_path / "nowhere.json")
    assert info.value.user_message


def test_osm04_corrupt_file_and_synthetic_still_works(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"nodes": [[1, 0, 0]], "roads": [[1, 99', encoding="utf-8")
    with pytest.raises(ScenarioError):
        load_city_json(bad)
    assert len(load_city("synthetic", seed=1)) > 100


@pytest.mark.parametrize("key", ["v1", "v4", "v5"])
def test_osm05_full_scenario_on_lahore(key):
    engine = build_scenario("standard", "lahore", 2026).engine(make_strategy(key))
    engine.run_to_completion()
    m = summarize(engine)
    assert engine.finished
    assert m.incidents > 20 and m.resolved == m.incidents and m.unreachable == 0
    assert 60 < m.mean_response < 30 * 60  # real-city response times are plausible


@pytest.mark.parametrize("seed", [1, 7, 2026])
def test_d008_closures_scenario_on_lahore(seed):
    """D-008: Lahore has one-way streets; picking roads to close must not assume two-way."""
    run = build_scenario("closures", "lahore", seed)
    network = run.network
    assert len(run.closures) == 6
    for closure in run.closures:
        assert network.has_road(closure.u, closure.v) or network.has_road(closure.v, closure.u)
    engine = run.engine(make_strategy("v4"))
    engine.run_to_completion()
    m = summarize(engine)
    assert engine.finished and m.resolved == m.incidents
