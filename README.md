# NEXUS: Emergency Response Simulation and Dispatch Optimisation

NEXUS is a desktop command centre that simulates emergencies across a city and decides which ambulance, fire engine or police unit to send, by which route, and why. It runs on a generated city or on the real road network of central Lahore (OpenStreetMap). Six dispatch algorithms, from a simple first-come-first-served rule to a globally optimal assignment with pre-positioning, can be compared on identical incidents.

## Running it

| Option | How |
|---|---|
| Windows executable | Open `dist/NEXUS/NEXUS.exe` (no Python needed) |
| From source (Windows) | Double-click `run_nexus.bat`. The first run creates `.venv` and installs the four runtime packages. |
| From source (any OS) | `python -m venv .venv`, activate it, `pip install -r requirements.txt`, then `PYTHONPATH=src python -m nexus` |

Python 3.12 or newer is required. Everything works offline. The Lahore map is bundled, and no account, key or paid service is used.

## What you can do

- **Command Centre:** watch incidents appear and units move on the live map, with a priority queue, unit status, a plain-English explanation of every dispatch decision, and KPIs. Close roads or report incidents by clicking the map, with undo and redo. A heat-map toggle shows where incidents cluster.
- **Algorithm Lab:** step through BFS, Dijkstra and A* one junction at a time on a sandbox copy of the city, block roads, compare the three, and run benchmarks on a background thread.
- **Replay:** scrub through the current run or any saved run with a time slider.
- **Analytics:** save runs to SQLite, see SQL breakdowns, export an HTML after-action report or CSV, and compare V1–V6 on the same incidents.

## The algorithms

| Version | Dispatch rule | Key algorithms |
|---|---|---|
| V1 | First come, first served; nearest unit by straight line | FIFO queue |
| V2 | Most severe first | Indexed binary heap with decrease-key |
| V3 | Real travel time | Dijkstra, time-of-day congestion |
| V4 | Same decisions as V3 with less work | A* (admissible straight-line heuristic) |
| V5 | All waiting calls planned together | Hungarian algorithm, reverse Dijkstra, aging |
| V6 | Idle units wait where incidents cluster | Weighted k-means |

Also used: binary search (unit positions, replay, congestion bands), BFS reachability, a discrete-event simulation engine, a NumPy density grid, and SQL aggregation.

## Project layout

```
src/nexus/
  algorithms/   priority queues, search, routing, assignment, clustering, density
  domain/       road network, incidents, units, city loaders (synthetic, Lahore OSM)
  simulation/   event queue, incident generator, engine, scenarios, frames
  dispatch/     strategies V1-V6, pre-positioning, explanations
  analytics/    metrics, benchmarks, memory measurement, reports
  persistence/  SQLite repository
  ui/           PySide6 interface (the only package that imports Qt)
  data/         lahore.json (© OpenStreetMap contributors, ODbL)
tests/          unit, differential, integration, stress and GUI tests
benchmarks/     experiments E1-E7 and their CSV results
tools/          OSM download, figure generation, debug target
docs/           plan, test plan, coding standards, development journal, defect log
```

## Quality checks

```
.venv\Scripts\python -m pytest            # 967 tests (GUI tests run off-screen)
.venv\Scripts\python -m pytest --cov=nexus
.venv\Scripts\ruff check src tests        # PEP 8 + PEP 257
.venv\Scripts\mypy                        # strict typing on the core
```

## Assignment deliverables

All in `deliverables/`, generated from the code and the measured results so they stay consistent:

| File | Brief item | Rebuild with |
|---|---|---|
| `Presentation1_Programming_Paradigms.pptx` | Presentation 1 (14 slides, speaker notes) | `node tools/decks/build_decks.js` |
| `Report1_Algorithms.docx` | Report 1: algorithms, steps, challenges, standards, enhancement | `python tools/build_reports.py` |
| `Presentation2_Debugging_and_IDE.pptx` | Presentation 2 (15 slides, speaker notes; screenshots D1, D2, D3, D6 to insert) | `node tools/decks/build_decks.js` |
| `Report2_Evaluation.docx` | Report 2: algorithms, IDE, coding standards in teams | `python tools/build_reports.py` |
| `figures/` | Charts and diagrams used in all four | `python tools/make_figures.py` |

The finished files are committed; rebuilding the decks needs `npm install` in `tools/decks` (and the optional `PPTX_SKILL_DIR` theme helper for the colour theme). The experiment data behind every number is in `benchmarks/results/` (`python benchmarks/run_experiments.py`). Screenshot steps are in `docs/DEBUG_SCREENSHOT_SCRIPT.md`; viva preparation in `docs/VIVA_GUIDE.md`.

## Building the executable

Run `build_exe.bat`. PyInstaller writes `dist/NEXUS/NEXUS.exe`, a single folder with no console window and the map data bundled.

## Data and licences

Lahore road data © OpenStreetMap contributors, available under the Open Database Licence (ODbL 1.0). The data was downloaded once with OSMnx (`tools/fetch_osm.py`) through the public Overpass API. Libraries: PySide6 (LGPL), pyqtgraph (MIT), NumPy and SciPy (BSD).
