"""E5 safety net: the optimisations must not change any decision."""

import pytest

from nexus.algorithms import routing
from nexus.dispatch.strategies import (
    DispatchContext,
    DispatchStats,
    HungarianDispatch,
    make_strategy,
)
from nexus.domain.network import congestion_factor
from nexus.simulation.scenarios import build_scenario


class NoCache(HungarianDispatch):
    cache_limit = 0

    def _times_to(self, ctx, goal):
        result = routing.travel_times_to(ctx.network, goal, ctx.now)
        ctx.stats.searches += 1
        return result


@pytest.mark.parametrize("scenario", ["standard", "closures", "shortage"])
def test_cache_gives_identical_decisions(scenario):
    run = build_scenario(scenario, seed=2026)
    cached, plain = run.engine(make_strategy("v5")), run.engine(NoCache())
    cached.run_to_completion()
    plain.run_to_completion()
    assert [(d.time_s, d.incident_id, d.unit_id) for d in cached.decisions] == [
        (d.time_s, d.incident_id, d.unit_id) for d in plain.decisions
    ]
    assert cached.stats.searches <= plain.stats.searches
    if scenario == "shortage":  # requests wait across rounds, so searches are reused
        assert cached.stats.cache_hits > 0
        assert cached.stats.searches < plain.stats.searches / 3


def _ctx(network, now):
    return DispatchContext(
        network=network, now=now, stats=DispatchStats(), can_reach=lambda a, b: True
    )


def test_closure_invalidates_the_cache(city):
    city = city.copy()  # never change the shared fixture
    strategy = HungarianDispatch()
    goal = next(iter(city.nodes))
    first = strategy._times_to(_ctx(city, 0), goal)
    assert strategy._times_to(_ctx(city, 10), goal) is first  # same band, same roads
    road = next(r for r in city.roads() if r.v == goal)
    city.close_road(road.u, road.v)
    second = strategy._times_to(_ctx(city, 20), goal)
    assert second is not first
    assert second[0] == routing.travel_times_to(city, goal, 20)[0]


def test_band_change_invalidates_the_cache(city):
    strategy = HungarianDispatch()
    goal = next(iter(city.nodes))
    early = strategy._times_to(_ctx(city, 0), goal)
    later = strategy._times_to(_ctx(city, 2 * 3600), goal)  # 08:00 -> 10:00, new band
    assert later is not early


def test_factor_table_matches_formula(city):
    road = next(iter(city.roads()))
    for t in range(0, 24 * 3600, 1800):
        hour = city.hour_at(t)
        expected = road.free_flow_time_s * congestion_factor(hour, road.road_class)
        assert city.travel_time(road, t) == pytest.approx(expected)
    assert road.free_flow_time_s == pytest.approx(road.length_m / road.road_class.speed_mps)


def test_version_changes_only_on_real_changes(city):
    city = city.copy()
    road = next(iter(city.roads()))
    v0 = city.version
    city.close_road(road.u, road.v)
    v1 = city.version
    city.close_road(road.u, road.v)  # already closed
    assert v1 == v0 + 1 and city.version == v1
    city.reopen_road(road.u, road.v)
    assert city.version == v1 + 1
