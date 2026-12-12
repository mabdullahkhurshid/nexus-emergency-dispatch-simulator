# NEXUS: Emergency Response Simulation and Dispatch Optimization in Python

**An emergency dispatch simulator and optimization system for ambulances, fire engines and police.** NEXUS is a Python desktop command centre (PySide6 / Qt 6) that simulates emergencies across a city and decides which unit to send, by which route, and why. It runs on a generated city or on the **real road network of central Lahore from OpenStreetMap**, and compares six dispatch algorithms on identical incidents: FIFO, a priority queue, **Dijkstra**, **A\* search**, the **Hungarian algorithm** and **k-means** pre-positioning.

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![PySide6 Qt 6](https://img.shields.io/badge/GUI-PySide6%20%2F%20Qt%206-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Tests: 974 passing](https://img.shields.io/badge/tests-974%20passing-success)](#13-testing-and-code-quality)
[![Ruff](https://img.shields.io/badge/lint-ruff-D7FF64)](https://docs.astral.sh/ruff/)
[![mypy strict](https://img.shields.io/badge/types-mypy%20strict-2A6DB2)](https://mypy-lang.org/)
[![OpenStreetMap](https://img.shields.io/badge/map-OpenStreetMap-7EBC6F?logo=openstreetmap&logoColor=white)](https://www.openstreetmap.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

![NEXUS emergency operations command centre: live map of Lahore roads with ambulances, fire engines and police units, incident priority queue and a plain-English dispatch decision explanation](deliverables/figures/app_command_centre.png)

**Highlights**

- Emergency response simulation on a real city road graph (Lahore, 2,451 junctions, 2,503 roads, 12 stations, 24 units) or a generated one
- Six dispatch strategies (V1–V6), each fixing a measured weakness of the previous one
- Shortest path routing with BFS, Dijkstra and A\*, with time-of-day traffic congestion
- Globally optimal unit-to-incident assignment with the Hungarian algorithm, plus aging to prevent starvation
- Idle units pre-positioned where incidents cluster, using weighted k-means
- Every dispatch decision explained in plain English
- Algorithm Lab that steps through BFS, Dijkstra and A\* one junction at a time
- Replay, SQLite run history, incident heat map, HTML after-action reports and CSV export
- Works fully offline. Windows executable included through PyInstaller
- 974 automated tests (unit, property-based with Hypothesis, differential, integration, stress and GUI)

---

## Contents

1. [Why NEXUS](#1-why-nexus)
2. [Screenshots](#2-screenshots)
3. [Features](#3-features)
4. [Dispatch algorithms V1–V6](#4-dispatch-algorithms-v1v6)
5. [Measured results](#5-measured-results)
6. [Architecture](#6-architecture)
7. [Technology stack](#7-technology-stack)
8. [Install the tools](#8-install-the-tools)
9. [Getting started](#9-getting-started)
10. [Using the app](#10-using-the-app)
11. [Project structure](#11-project-structure)
12. [Experiments and benchmarks](#12-experiments-and-benchmarks)
13. [Testing and code quality](#13-testing-and-code-quality)
14. [Debugging in VS Code](#14-debugging-in-vs-code)
15. [Building the Windows executable](#15-building-the-windows-executable)
16. [Assignment deliverables](#16-assignment-deliverables)
17. [FAQ](#17-faq)
18. [Roadmap](#18-roadmap)
19. [Documentation](#19-documentation)
20. [Data, credits and license](#20-data-credits-and-license)
21. [Author](#21-author)

---

## 1. Why NEXUS

When several emergencies happen at once, the closest unit is not always the right one. Sending the nearest ambulance to a minor call can leave a cardiac arrest a few minutes later with nobody close by. Straight-line distance ignores one-way roads, rivers and rush-hour traffic. And a dispatcher needs to trust a recommendation before acting on it.

NEXUS models that problem end to end:

- **Real roads:** routes are computed on a road graph, with travel times that change with the hour of the day.
- **Priorities:** critical incidents are served first, and waiting low-priority calls are promoted over time so they are never forgotten.
- **Global planning:** all waiting calls and free units are matched at once, so one assignment does not ruin the next.
- **Readiness:** idle units move to where incidents tend to happen.
- **Transparency:** each decision states why that unit was chosen, and the Algorithm Lab shows how each route was found.

Because every version runs on the same seeded incidents, each improvement can be measured rather than claimed.

---

## 2. Screenshots

| Command Centre | Algorithm Lab |
|---|---|
| ![NEXUS command centre with live emergency dispatch map, KPIs and incident queue](deliverables/figures/app_command_centre.png) | ![Algorithm Lab stepping through Dijkstra and A* shortest path search on the Lahore road network](deliverables/figures/app_lab.png) |
| **Incident heat map** | **Replay** |
| ![Heat map of emergency incident density over the city road network](deliverables/figures/app_heatmap.png) | ![Replay of a saved emergency simulation run with a time slider](deliverables/figures/app_replay.png) |
| **Analytics** | **Architecture** |
| ![Analytics tab comparing dispatch strategies V1 to V6 with SQL breakdowns](deliverables/figures/app_analytics.png) | ![NEXUS layered architecture: UI, simulation, dispatch, algorithms, domain, persistence](deliverables/figures/architecture.png) |

A narrated video walkthrough of the app was recorded for the assignment. It isn't stored in this repository because of its size; its script and subtitles are in [deliverables/walkthrough/](deliverables/walkthrough/).

---

## 3. Features

**Command Centre**
- Live city map with incidents, units and their response routes as the simulation runs
- Incident priority queue, unit status table and activity log
- KPIs: active incidents, available units, average response time, resolved incidents, critical response P95
- Close or reopen roads and report incidents by clicking the map, with undo and redo (Qt `QUndoStack`)
- Heat-map toggle showing where incidents cluster
- Seven scenarios (standard day, single incident, simultaneous incidents, road closures, resource shortage, large road network, five-day repeated run), city choice, dispatch version and speed control (×1 to ×64)

**Explainable dispatch**
- Each decision lists the unit, its ETA and the reason, for example "the nearest eligible unit and the global plan agrees" or "reserved for a more critical incident"
- Support units (for example an ambulance at a fire) are shown with their own status

**Algorithm Lab**
- Step through BFS, Dijkstra and A\* one junction at a time on a sandbox copy of the city
- Block roads and watch the search adapt
- Compare the three searches side by side: junctions explored, route cost, time
- Benchmarks run on a background thread so the window stays responsive

**Replay and analytics**
- Scrub through the current run or any saved run with a time slider
- Save runs to SQLite and see SQL breakdowns (for example mean response by incident type)
- Compare V1–V6 on the same incidents
- Export an HTML after-action report or CSV

**Engineering**
- Discrete-event simulation engine with a seeded incident generator, so every run can be repeated exactly
- Core packages never import Qt, so the algorithms and the simulation run and test without a window
- Friendly error dialogs (every intentional error derives from `NexusError`) and a rotating log file

---

## 4. Dispatch algorithms V1–V6

| Version | Dispatch rule | Key algorithms and data structures |
|---|---|---|
| V1 | First come, first served; nearest unit by straight line | FIFO queue |
| V2 | Most severe first | Indexed binary heap with decrease-key |
| V3 | Real travel time on roads | Dijkstra's algorithm, time-of-day congestion |
| V4 | Same decisions as V3 with less work | A\* search with an admissible straight-line heuristic |
| V5 | All waiting calls planned together | Hungarian algorithm (assignment problem), reverse Dijkstra, aging |
| V6 | Idle units wait where incidents cluster | Weighted k-means (Lloyd's algorithm, 10 restarts) |

Also used: binary search (unit positions along a route, the replay slider, congestion bands), BFS reachability checks, a NumPy density grid for the heat map and SQL aggregation for analytics.

| Algorithm | Time complexity |
|---|---|
| Binary heap push / pop / decrease-key | O(log n) |
| BFS | O(V + E) |
| Dijkstra and A\* (binary heap) | O((V + E) log V) |
| Hungarian algorithm | O(n²m) |
| k-means | O(n · k · iterations) |
| Binary search | O(log n) |

Flowcharts for [dispatch](deliverables/figures/flow_dispatch.png), [A\*](deliverables/figures/flow_astar.png) and the [Hungarian algorithm](deliverables/figures/flow_hungarian.png), the [strategy class diagram](deliverables/figures/class_strategies.png) and the [incident sequence diagram](deliverables/figures/sequence_incident.png) are in `deliverables/figures/`.

---

## 5. Measured results

From the experiments in `benchmarks/` (data in [benchmarks/results/](benchmarks/results/)):

| Finding | Result |
|---|---|
| A\* vs Dijkstra on Lahore (E1) | A\* explores **49% fewer junctions** (969 vs 1,914) and finds the same 20.1-minute route |
| BFS vs Dijkstra on Lahore (E1) | BFS finds the route with the fewest roads, which is **24% slower** to drive (24.9 vs 20.1 min) |
| Binary heap vs sorted list, 100,000 items (E2) | Heap is **8× faster** (6.2 s vs 49.8 s) |
| V4 vs V3 on Lahore (E3) | Identical decisions with **40% fewer junctions explored** |
| V6 vs V1, standard day on Lahore (E3) | Mean response time **7.3 vs 8.9 minutes (18% faster)** |
| V5 vs V1, unit shortage on Lahore (E3) | Mean response **23.4 vs 33.4 minutes (30% faster)**, P95 60.8 vs 82.2 minutes |

![Dispatch strategy comparison chart: mean and P95 response times for V1 to V6 on the Lahore OpenStreetMap road network](deliverables/figures/chart_e3_lahore.png)

---

## 6. Architecture

NEXUS is a layered modular monolith. Only the `ui` package imports Qt; everything below it is plain Python that the tests and benchmarks use directly.

```mermaid
flowchart TD
    UI["ui<br/>PySide6 / Qt 6 windows, map, Lab, Replay, Analytics"]
    PER["persistence<br/>SQLite run history"]
    ANA["analytics<br/>metrics, benchmarks, memory, HTML reports"]
    SIM["simulation<br/>discrete-event engine, incident generator, scenarios, frames"]
    DIS["dispatch<br/>strategies V1–V6, pre-positioning, explanations"]
    ALG["algorithms<br/>priority queues, BFS, Dijkstra, A*, Hungarian, k-means, density"]
    DOM["domain<br/>road network, incidents, units, city loaders (synthetic, Lahore OSM)"]

    UI --> PER
    UI --> ANA
    UI --> SIM
    PER --> ANA
    ANA --> SIM
    SIM --> DIS
    DIS --> ALG
    ALG --> DOM
    SIM --> DOM
    DIS --> DOM
```

---

## 7. Technology stack

| Layer | Technologies |
|---|---|
| Language | Python 3.12+ (developed on 3.14), type-checked with mypy in strict mode |
| GUI | PySide6 (Qt 6): Graphics View for the map, `QUndoStack` for undo and redo, background threads for benchmarks |
| Charts | pyqtgraph |
| Numerics | NumPy (density grid), SciPy (reference for the Hungarian benchmark) |
| Storage | SQLite (Python standard library) |
| Map data | OpenStreetMap, downloaded once with OSMnx through the Overpass API |
| Testing | pytest, pytest-qt, Hypothesis (property-based), NetworkX (differential checks), pytest-cov |
| Code quality | Ruff (PEP 8, PEP 257, import order, bugbear), mypy |
| Packaging | PyInstaller (Windows one-folder executable) |
| Deliverables | Node.js with PptxGenJS (presentations), python-docx (reports), ffmpeg and edge-tts (walkthrough video) |
| IDE | Visual Studio Code with the Python, debugpy and Ruff extensions |

---

## 8. Install the tools

You need Git and Python to run NEXUS. VS Code, Node.js, ffmpeg and PyInstaller are only needed for development, the slide decks, the video and the executable.

| Tool | Needed for | Windows (winget) | macOS (Homebrew) | Ubuntu / Debian |
|---|---|---|---|---|
| [Git](https://git-scm.com/downloads) | Cloning the repository | `winget install Git.Git` | `brew install git` | `sudo apt install git` |
| [Python 3.12+](https://www.python.org/downloads/) | Running NEXUS | `winget install Python.Python.3.12` | `brew install python@3.12` | `sudo apt install python3 python3-venv` |
| [Visual Studio Code](https://code.visualstudio.com/) | Editing and debugging (optional) | `winget install Microsoft.VisualStudioCode` | `brew install --cask visual-studio-code` | [.deb package](https://code.visualstudio.com/docs/setup/linux) |
| [Node.js LTS](https://nodejs.org/) | Rebuilding the presentations (optional) | `winget install OpenJS.NodeJS.LTS` | `brew install node` | `sudo apt install nodejs npm` |
| [ffmpeg](https://ffmpeg.org/download.html) | Recording the walkthrough video (optional) | `winget install Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt install ffmpeg` |

On Windows, tick **"Add python.exe to PATH"** if you use the python.org installer. On Ubuntu, Qt 6 also needs `sudo apt install libxcb-cursor0`.

VS Code extensions (the workspace settings in `.vscode/` already point them at the project):

```bash
code --install-extension ms-python.python
code --install-extension ms-python.debugpy
code --install-extension charliermarsh.ruff
```

Python packages are installed into a virtual environment in the next step: the four runtime packages from `requirements.txt` (PySide6, pyqtgraph, NumPy, SciPy), and for development `requirements-dev.txt` (pytest, pytest-qt, pytest-cov, Hypothesis, NetworkX, Ruff, mypy, PyInstaller).

---

## 9. Getting started

```bash
git clone https://github.com/mabdullahkhurshid/nexus-emergency-dispatch-simulator.git
cd nexus-emergency-dispatch-simulator
```

**Windows, quickest:** double-click `run_nexus.bat`. The first run creates `.venv` and installs the runtime packages; later runs start straight away.

**Windows, PowerShell:**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt          # or requirements-dev.txt for tests and tools
$env:PYTHONPATH = "src"
python -m nexus
```

**macOS and Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt          # or requirements-dev.txt for tests and tools
PYTHONPATH=src python -m nexus
```

Everything works offline. The Lahore map is bundled in `src/nexus/data/lahore.json`, and no account, API key or paid service is used.

---

## 10. Using the app

1. **Command Centre:** choose a scenario, a city (Lahore or synthetic) and a dispatch version, then press **Start**. Click an incident to read its decision explanation. Use **Close / reopen road** or **Report incident** on the map, and **Heat map** to see where incidents cluster.
2. **Algorithm Lab:** pick a start and a goal, choose BFS, Dijkstra or A\*, and step through the search. Block roads, then press **Compare** to see junctions explored and route cost for all three.
3. **Replay:** load the current run or a saved one and drag the time slider.
4. **Analytics:** save the run, view the SQL breakdowns, compare V1–V6 on the same incidents, and export an HTML report or CSV.

---

## 11. Project structure

```text
.
├─ src/nexus/
│  ├─ algorithms/      priority queues, BFS, Dijkstra, A*, Hungarian assignment, k-means, density grid
│  ├─ domain/          road network, incidents, units, city loaders (synthetic, Lahore OSM)
│  ├─ simulation/      event queue, incident generator, engine, scenarios, frames
│  ├─ dispatch/        strategies V1–V6, pre-positioning, decision explanations
│  ├─ analytics/       metrics, benchmarks, memory measurement, HTML reports
│  ├─ persistence/     SQLite repository
│  ├─ ui/              PySide6 interface (the only package that imports Qt)
│  └─ data/            lahore.json (© OpenStreetMap contributors, ODbL)
├─ tests/              unit, property, differential, integration, stress and GUI tests
├─ benchmarks/         experiments E1–E7, profiling, CSV results
├─ tools/              OSM download, figures, reports, decks, debug scenario, screenshot and walkthrough capture
├─ docs/               plan, test plan, coding standards, development journal, defect log, viva guide
├─ deliverables/       presentations, reports, figures and screenshots
├─ packaging/          PyInstaller launcher
├─ .vscode/            launch configurations and settings
├─ run_nexus.bat       run from source on Windows
├─ build_exe.bat       build dist/NEXUS/NEXUS.exe
├─ pyproject.toml      project metadata, pytest, coverage, Ruff and mypy settings
└─ requirements*.txt   runtime and development packages
```

---

## 12. Experiments and benchmarks

```bash
python benchmarks/run_experiments.py       # E1–E7, writes CSVs to benchmarks/results/
python benchmarks/profile_dispatch.py      # cProfile of one dispatch run
python tools/make_figures.py               # charts and diagrams in deliverables/figures/
```

| Experiment | Question |
|---|---|
| E1 | BFS vs Dijkstra vs A\*: junctions explored, time, memory and route cost on grids up to 5,041 junctions and on Lahore |
| E2 | Binary heap vs sorted list as the incident queue, up to 100,000 items |
| E3 | V1–V6 on the standard, simultaneous, road-closure and shortage scenarios, synthetic and Lahore |
| E4 | Hungarian algorithm runtime as n grows, checked against SciPy's `linear_sum_assignment` |
| E5 | Profiling the dispatch loop before and after optimization |
| E6 | Aging: how long low-priority calls wait with and without it |
| E7 | V6 pre-positioning: how often idle units should be re-planned |

The machine and library versions behind the numbers are recorded in `benchmarks/results/environment.json`.

---

## 13. Testing and code quality

```bash
pip install -r requirements-dev.txt
python -m pytest                     # 974 tests; GUI tests run off-screen
python -m pytest --cov=nexus         # coverage of the core packages
ruff check src tests                 # PEP 8 and PEP 257
mypy                                 # strict typing on the core
```

| Suite | What it checks |
|---|---|
| `tests/unit` | Each algorithm, data structure and domain rule, including Hypothesis property-based tests on generated graphs, queues and cost tables |
| `tests/differential` | Results compared with NetworkX and SciPy reference implementations |
| `tests/integration` | Whole simulations, the Lahore OSM city, SQLite persistence and reports |
| `tests/stress` | Large cities and long runs (marked `slow`) |
| `tests/gui` | The PySide6 windows, driven with pytest-qt |

Standards, the test plan and every recorded defect are in [docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md), [docs/TEST_PLAN.md](docs/TEST_PLAN.md) and [docs/DEFECT_LOG.md](docs/DEFECT_LOG.md).

---

## 14. Debugging in VS Code

Open the folder in VS Code and press F5. `.vscode/launch.json` provides three configurations:

- **NEXUS: run the app**
- **NEXUS: debug one dispatch scenario (no GUI)**: runs `tools/debug_scenario.py`, a small, repeatable scenario for breakpoints
- **NEXUS: debug current test file**

Screenshots of the debugging session (breakpoints, call stack, watch expressions) are in `deliverables/figures/debug_D*.png`, and the steps to reproduce them are in [docs/DEBUG_SCREENSHOT_SCRIPT.md](docs/DEBUG_SCREENSHOT_SCRIPT.md).

---

## 15. Building the Windows executable

```bat
build_exe.bat
```

PyInstaller writes `dist/NEXUS/NEXUS.exe`: one folder, no console window, map data bundled, no Python needed on the target PC. Zip the `dist/NEXUS` folder to share it.

---

## 16. Assignment deliverables

All in `deliverables/`, generated from the code and the measured results so they stay consistent:

| File | Contents | Rebuild with |
|---|---|---|
| `Presentation1_Programming_Paradigms.pptx` | Presentation 1: programming paradigms (14 slides, speaker notes) | `node tools/decks/build_decks.js` |
| `Report1_Algorithms.docx` | Report 1: algorithms, steps, challenges, standards, enhancement | `python tools/build_reports.py` |
| `Presentation2_Debugging_and_IDE.pptx` | Presentation 2: debugging and the IDE (15 slides, speaker notes, debugging screenshots) | `node tools/decks/build_decks.js` |
| `Report2_Evaluation.docx` | Report 2: algorithms, IDE, coding standards in teams | `python tools/build_reports.py` |
| `figures/` | App screenshots, charts and diagrams used in all four | `python tools/make_figures.py` |
| `walkthrough/` | Video walkthrough script and subtitles | `python tools/record_walkthrough.py` |

Rebuilding the decks needs `npm install` in `tools/decks` (and the optional `PPTX_SKILL_DIR` theme helper for the colour theme). The reports need `pip install python-docx`. The walkthrough video needs ffmpeg on `PATH` and `pip install edge-tts` for the voice-over (`NEXUS_TTS=none` for a silent video). Viva preparation is in [docs/VIVA_GUIDE.md](docs/VIVA_GUIDE.md).

---

## 17. FAQ

**What is NEXUS?**
An open-source emergency response simulation and dispatch optimization system written in Python. It decides which ambulance, fire engine or police unit to send to each incident and shows why.

**Which algorithms does it use?**
FIFO and priority queues (binary heap), BFS, Dijkstra's algorithm, A\* search, the Hungarian algorithm for optimal assignment, aging against starvation, weighted k-means clustering and binary search.

**Does it use real maps?**
Yes. It ships with the road network of central Lahore, Pakistan from OpenStreetMap, and can also generate a synthetic city. `tools/fetch_osm.py` shows how the map was downloaded.

**Why is A\* faster than Dijkstra if both find the same route?**
A\* adds an estimate of the remaining travel time (straight-line distance divided by top speed). The estimate never overestimates, so the first route A\* finds is still optimal, but it explores about half as many junctions.

**Do I need internet, an API key or a GPU?**
No. Everything runs offline on an ordinary laptop.

**Can I use it to learn or teach algorithms?**
Yes. The Algorithm Lab steps through BFS, Dijkstra and A\* junction by junction, and the docs explain each design decision.

---

## 18. Roadmap

- Load any city from OpenStreetMap from inside the app
- Live traffic data instead of time-of-day congestion bands
- Hospital capacity and patient transport in the dispatch decision
- Multi-day scenarios with shift changes
- Linux and macOS builds of the executable

---

## 19. Documentation

| Document | Contents |
|---|---|
| [docs/PLAN.md](docs/PLAN.md) | Project plan and requirements |
| [docs/DEV_JOURNAL.md](docs/DEV_JOURNAL.md) | Decisions, challenges and rejected alternatives, phase by phase |
| [docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md) | Coding standards and how they are enforced |
| [docs/TEST_PLAN.md](docs/TEST_PLAN.md) | Test strategy and coverage |
| [docs/DEFECT_LOG.md](docs/DEFECT_LOG.md) | Defects found, their causes and fixes |
| [docs/DEBUG_SCREENSHOT_SCRIPT.md](docs/DEBUG_SCREENSHOT_SCRIPT.md) | Steps for the debugging screenshots |
| [docs/VIVA_GUIDE.md](docs/VIVA_GUIDE.md) | Likely viva questions and answers |

---

## 20. Data, credits and license

- Lahore road data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the Open Database Licence (ODbL 1.0). It was downloaded once with OSMnx (`tools/fetch_osm.py`) through the public Overpass API.
- Libraries: PySide6 (LGPL), pyqtgraph (MIT), NumPy and SciPy (BSD).
- NEXUS source code is released under the [MIT License](LICENSE).

---

## 21. Author

**Muhammad Abdullah** ([@mabdullahkhurshid](https://github.com/mabdullahkhurshid))

If NEXUS helps you learn about dispatch algorithms, routing or simulation, please give the repository a ⭐. Issues and suggestions are welcome.
