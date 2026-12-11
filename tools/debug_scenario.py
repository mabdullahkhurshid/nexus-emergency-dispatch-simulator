"""Run one small scenario without the GUI - a convenient target for the debugger.

Set breakpoints in HungarianDispatch.allocate (dispatch/strategies.py) or in
hungarian() (algorithms/assignment.py), then run this file under the debugger.
"""

from nexus.analytics.metrics import summarize
from nexus.dispatch.strategies import make_strategy
from nexus.simulation.scenarios import build_scenario


def main() -> None:
    run = build_scenario("simultaneous", seed=2026)
    engine = run.engine(make_strategy("v5"))
    engine.run_until(130)  # the 8 simultaneous incidents arrive at t = 120 s
    for decision in engine.decisions:
        print(f"{decision.incident_id}: {decision.unit_id} - {decision.reason}")
    engine.run_to_completion()
    print(summarize(engine).as_dict())


if __name__ == "__main__":
    main()
