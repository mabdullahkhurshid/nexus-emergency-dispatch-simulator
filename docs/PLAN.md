# NEXUS: Build Plan (v2, full scope)

**Intelligent Emergency Response, Resource Optimisation & Crisis Simulation System**
Pearson Unit 1 Programming submission. Desktop app in Python 3.14 + PySide6. Costs Rs 0 and makes no network calls at run time.

---

## 0. What changed from v1

- **Nothing from the pasted proposal has been dropped.** SQLite, binary search, BFS, NumPy, SciPy, NetworkX, OpenStreetMap, the KPI bar, logging, error handling, the Command pattern, memory measurement, all six stress scenarios, slide timings, word targets per section, day estimates, the reference list and the "Why it stands out" table are all **core** now.
- **Upgrades added on top:**
  - A **real-city mode** using an OpenStreetMap map of Lahore, bundled with the app so it works offline
  - **Incident heat-map** (NumPy)
  - **Pre-positioning idle units with k-means**, which becomes algorithm version V6
  - **Undo/redo** for actions taken in the command centre
  - **Replay** of past runs
  - **After-action report** export in HTML
  - **Multi-unit incidents**
  - **Priority aging**, so low-priority calls aren't left waiting forever
- **Quality rules kept from v1, because they are what earn distinctions:**
  1. We write the algorithms ourselves. SciPy and NetworkX are used as **reference answers** in the Lab and in tests, never as replacements.
  2. Presentation 2 uses only **real** defects from the log.
  3. Every number in the reports comes from a **measured** benchmark.

**Feasibility:** everything below runs on a normal laptop. Every library is free and open source (section 9). The only network access is a one-off download of the OSM map while we build; the finished app never goes online.

---

## 1. Concept

A virtual city (generated from a seed, or real Lahore roads from OSM) contains hospitals, fire stations, police stations, roads and response vehicles. Emergencies happen at the same time across the city. For each one, NEXUS works out:

- **Which incident gets priority?** Own binary-heap queue, with aging.
- **Which unit is most suitable?** Eligibility rules, then greedy or Hungarian assignment.
- **What is the fastest route?** BFS → Dijkstra → A*.
- **What happens when a road is blocked?** Live re-routing.
- **How should resources be shared when several emergencies happen at once?** Global assignment, plus k-means pre-positioning of idle units.
- **Which algorithm performs best?** The Algorithm Lab measures time, nodes explored, path cost and memory.

It shows each decision live and explains why it was made. It is an **educational decision-support simulator**, not a validated real-world dispatch system.

---

## 2. Modules and features (all core)

| # | Module | Features |
|---|---|---|
| 1 | **City simulation engine** | Seeded synthetic city (≈150–400 nodes, 16 sectors, road classes, time-of-day congestion). **Real-city mode** with a bundled Lahore district from OSM (≈1,000–3,000 nodes). Virtual clock, discrete-event queue |
| 2 | **Incident management** | 4 types (medical, fire, traffic accident, crime) × 4 severities (Critical / High / Moderate / Low). Multi-unit needs (fire = engine + ambulance). Lifecycle tracking. Manual incident placement by clicking the map |
| 3 | **Intelligent dispatch** | Three swappable strategies (FIFO-nearest, Priority-greedy, Hungarian). Eligibility rules. Priority aging |
| 4 | **Dynamic routing** | BFS, Dijkstra, A* (all hand-written). Road closures and reopenings. Re-routing while a unit is driving |
| 5 | **Resource optimisation** | Hungarian global assignment weighted by severity. **k-means pre-positioning** of idle units near incident hot-spots |
| 6 | **Decision explanation** | Plain-English reason for every dispatch: chosen unit + ETA, runner-up + ETA, rule applied, and why the nearest unit was skipped when Hungarian chooses differently |
| 7 | **Algorithm laboratory** | Step-by-step pathfinding visualiser (Reset / Next step / Complete search, toggle obstacles, Dijkstra vs A* vs BFS side by side). Benchmark runner with time, nodes explored, path cost and **memory** (tracemalloc). Our Hungarian vs the SciPy reference, live |
| 8 | **Analytics & history** | SQLite run history. Analytics written in SQL. **Replay** with timeline scrubbing (binary search). **Incident heat-map** (NumPy). **After-action report** (HTML export). CSV export for the reports |

### Command-centre interface
- **Top bar:** ● SIMULATION ACTIVE / PAUSED · clock · speed ×1–×32 · scenario picker · city picker (Synthetic / Lahore) · Undo / Redo
- **KPI bar:** active incidents · available units · average response time · resolved incidents · critical P95
- **Centre:** live map with sector grid 01–16, animated units, route lines, closures, legend, heat-map toggle
- **Right panels:** incident priority queue · unit status list · decision explanation
- **Tabs:** Command Centre · Algorithm Lab · Analytics · Replay
- **Interaction:** click a road to close or reopen it · click the map to add an incident · select an incident to see its explanation · every action can be undone (Command pattern via QUndoStack)

---

## 3. Algorithms (all hand-written; references used only for checking)

| Algorithm | Used for | Complexity | Checked against |
|---|---|---|---|
| Breadth-first search (BFS) | route with fewest hops; Lab contrast; connectivity check in the generator | O(V + E) | NetworkX |
| Dijkstra | shortest travel time on weighted roads | O((V + E) log V) | NetworkX |
| A* search | Dijkstra guided by a heuristic (straight-line distance ÷ top speed, which never overestimates) | depends on the heuristic; ≤ Dijkstra's work | NetworkX / Dijkstra |
| Binary heap priority queue | incident queue + the open sets of Dijkstra/A* | O(log n) push/pop | `heapq` / `sorted` |
| Greedy allocation | baseline dispatch | O(r · u) | — |
| Hungarian (Kuhn–Munkres) | minimum-cost assignment of units to requests | O(n³) | SciPy `linear_sum_assignment` |
| Binary search | replay scrubbing; congestion lookup by time of day | O(log n) | `bisect` |
| Discrete-event simulation | ordering everything that happens over simulated time | O(log n) per event | — |
| k-means (Lloyd's algorithm) | pre-positioning idle units at incident hot-spots | O(n · k · iterations) | brute force on small inputs |
| Kernel density grid (NumPy) | heat-map | O(n · cells) | hand-calculated grid |

---

## 4. How the algorithms evolve (each step is a Git tag and stays selectable in the app)

| Ver | Tag | Queue | Routing | Allocation | Improvement measured |
|---|---|---|---|---|---|
| V1 | `v0.3-baseline` | first in, first out | straight-line | nearest free unit, one incident at a time | baseline |
| V2 | `v0.4-priority` | own heap | straight-line | priority-greedy | critical response time |
| V3 | `v0.5-network` | heap | Dijkstra (real travel time) | priority-greedy | ETA accuracy, mean response |
| V4 | `v0.6-astar` | heap | A* | priority-greedy | nodes explored, routing ms, memory |
| V5 | `v0.7-hungarian` | heap + aging | A* | Hungarian, batched each dispatch cycle | mean / P95 / critical response, low-priority wait |
| V6 | `v0.9-preposition` | heap + aging | A* | Hungarian + k-means pre-positioning | mean response, coverage |

---

## 5. Experiments (results saved as CSV, charted in the Lab and the reports)

| ID | Question | Method |
|---|---|---|
| E1 | BFS vs Dijkstra vs A* | time, nodes explored, path cost, **peak memory**; graphs of 100 → 5,000 nodes plus the real city; 20 runs each |
| E2 | Heap vs sorted list for the queue | push/pop time and memory, n = 10 → 100,000 |
| E3 | V1 → V6 dispatch performance | 30 seeds × 6 scenarios; mean, P95, critical and low-priority wait |
| E4 | Does Hungarian scale as O(n³)? Ours vs SciPy | runtime vs n |
| E5 | Effect of the profiling-driven optimisation | before/after timing of the hot spot cProfile finds |
| E6 | Aging threshold vs starvation | low-priority wait vs critical response |
| E7 | Does pre-positioning help? | response time with/without k-means; choice of k |

Rules: fixed seeds; record the computer's specs and Python version; report the median and spread, not single runs.

---

## 6. Stress-test scenarios (all six, selectable in the app and run in tests)

| Scenario | Purpose | Pass criterion |
|---|---|---|
| Single incident | basic correctness | correct unit, optimal route, explanation shown |
| Multiple simultaneous incidents | allocation quality | no unit assigned twice; Hungarian ≤ greedy cost |
| Road closures | re-routing | no unit drives through a closed road; all arrive |
| Resource shortage | prioritisation | critical incidents served first; every incident eventually resolved |
| Large road network | scalability | real-city / 5,000-node runs stay responsive (target set in Phase 9) |
| Repeated simulation events | stability | long run (10,000+ events) with no crash, no memory growth, deterministic |

---

## 7. Paradigms

| Paradigm | Where in the code | What we critically evaluate |
|---|---|---|
| Procedural | `algorithms/` functions | simplicity, flow of execution, testability |
| Object-oriented | `domain/`, Strategy hierarchy, Command classes, Qt widget subclasses | encapsulation, abstraction, polymorphism, maintainability |
| Event-driven | **two kinds**: Qt signals/slots (driven by the user) and the simulation event queue (driven by time) | responsiveness, event ordering, debugging difficulty |
| Functional | `dispatch/costs.py` pure functions, frozen dataclasses, generator-based search steps, NumPy vector operations | predictability, no side effects, deterministic testing |
| Declarative | SQL analytics, QSS stylesheet | expressiveness, hidden implementation detail |

Presentation 1 is built around the three required paradigms. Functional and declarative add comparative depth.

---

## 8. Architecture

A modular monolith with 6 layers plus cross-cutting services:

```
Presentation layer    Dashboard · City map · Algorithm Lab · Analytics · Replay   (PySide6)
Application control   Event handling · Commands (QUndoStack) · State management · QTimer
Simulation engine     Virtual clock · Event queue · Incidents · Units · Scenarios
Optimisation engine   Routing · Priority queue · Assignment · Pre-positioning
Domain & services     Entities · Validation · Business rules · Decision explanations
Persistence           SQLite · Repositories · Run history · CSV/HTML export
Cross-cutting         Logging · Error handling · Testing · Profiling
```

**Design patterns:** Strategy (allocators, routers) · Command (undoable actions) · Observer (Qt signals) · Repository (SQLite) · Factory (scenarios / city sources).

**Rules:**
- The engine imports **no Qt code**, so it runs headless and gives the same result every time for the same seed.
- Long-running jobs (benchmarks, large replays) run in a **QThread worker**, so the UI never freezes.
- **Logging:** rotating log file with levels; logs record counts and IDs, never full data dumps.
- **Error handling:** custom exception hierarchy (`NexusError` → `ValidationError`, `NoRouteError`, `ScenarioError`, `PersistenceError`). A global exception hook logs the error, shows a friendly dialog, and keeps the app running. Database writes use transactions.

### Folder layout
```
NEXUS/
  pyproject.toml  README.md  run_nexus.bat  build_exe.bat
  tools/fetch_osm.py           one-off: OSMnx → src/nexus/data/lahore.json (not bundled into the exe)
  src/nexus/data/lahore.json  bundled real-city graph (© OpenStreetMap contributors, ODbL)
  src/nexus/
    __main__.py  config.py  logging_setup.py  errors.py
    domain/       models.py  network.py  city_sources.py
    algorithms/   priority_queue.py  routing.py  heuristics.py  assignment.py
                  search.py  clustering.py  density.py
    simulation/   events.py  engine.py  generator.py  scenarios.py
    dispatch/     strategies.py  costs.py  explain.py  preposition.py
    persistence/  schema.sql  db.py  repository.py  export.py
    analytics/    metrics.py  benchmark.py  memory.py
    ui/           main_window.py  controller.py  commands.py  map_view.py  kpi_bar.py
                  lab_view.py  analytics_view.py  replay_view.py  panels/  theme.qss
  tests/          unit/  property/  differential/  integration/  gui/  conftest.py
  benchmarks/     run_experiments.py  results/
  docs/           PLAN.md  TEST_PLAN.md  CODING_STANDARDS.md  DEFECT_LOG.md  DEV_JOURNAL.md
                  VIVA_GUIDE.md  DEBUG_SCREENSHOT_SCRIPT.md  diagrams/
  deliverables/   Presentation1.pptx  Presentation2.pptx  Report1.docx  Report2.docx  NEXUS.exe
```

---

## 9. Technology stack (all free and open source)

| Technology | Purpose | Licence | Ships in the exe? |
|---|---|---|---|
| Python 3.14 | language | PSF | yes |
| PySide6 6.12 (Qt Graphics View, QUndoStack, QThread) | desktop UI, map, undo, workers | LGPL | yes |
| PyQtGraph | live performance charts | MIT | yes |
| NumPy | heat-map density grid, k-means vectors, benchmark statistics | BSD | yes |
| SciPy | reference Hungarian solver shown in the Lab and used in tests | BSD | yes |
| NetworkX | reference graph algorithms in tests; OSM conversion | BSD | dev only |
| OSMnx | one-off download of Lahore roads (free Overpass API, no key needed) | MIT | no (build tool) |
| SQLite (`sqlite3`) | run history, analytics | public domain / standard library | yes |
| pytest · pytest-qt · Hypothesis · coverage.py | testing | MIT / MIT / MPL / Apache | dev |
| Ruff · mypy · pre-commit | coding standards, type checking, hooks | MIT | dev |
| cProfile · tracemalloc · snakeviz | time and memory profiling | standard library / BSD | dev |
| VS Code + Python/debugpy | IDE, debugger | free / MIT | — |
| Git | version history | GPL | — |
| PyInstaller | builds the Windows exe | GPL with bundling exception | — |
| draw.io desktop | diagrams | Apache | — |
| python-pptx · python-docx | presentations and reports | MIT | — |

**Data:** synthetic scenarios are generated from seeds, so no private or real emergency records are used. The real-city map comes from OpenStreetMap (free, ODbL; attribution shown in the app and the reports). No paid APIs, no keys, no live feeds.

---

## 10. Phases (sequential; each one must pass its gate before the next starts)

**Gate for every phase:** tests green · ruff/mypy clean · Git tag · `DEV_JOURNAL.md` entry · any defects logged in `DEFECT_LOG.md`.

| # | Phase | Builds | Est. days | Exit criteria | Evidence for the reports |
|---|---|---|---|---|---|
| 0 | Setup | venv, pyproject, Git, ruff/mypy/pytest/coverage, pre-commit, logging, error hierarchy, `CODING_STANDARDS.md`, skeleton | 0.5 | `pytest` runs; lint clean | IDE config screenshots |
| 1 | Domain + synthetic city | dataclasses, enums, `RoadNetwork`, seeded generator, minimal map | 1.5 | CITY tests; static map renders | class diagram, generator flowchart |
| 2 | Routing core | own heap, BFS, Dijkstra, A*, step generators, closures | 2 | PQ + RT tests incl. NetworkX differential | E1, E2; tag `v0.2` |
| 3 | Simulation + V1 | events, clock, incident generator, unit lifecycle, FIFO-nearest, metrics | 1.5 | SIM tests; deterministic headless runs | tag `v0.3-baseline` |
| 4 | Dispatch V2→V5 | priority-greedy, network ETA, A*, Hungarian, multi-unit, aging, re-routing, explanations | 2.5 | DS, HG, EX tests; SciPy differential | E3 (part), E4, E6; tags `v0.4`→`v0.7` |
| 5 | Command-centre GUI | main window, KPI bar, animated map, panels, controls, road clicks, manual incidents, undo/redo, theme | 3 | GUI + CMD tests; walkthrough of all 6 scenarios | app screenshots |
| 6 | Algorithm Lab | step visualiser with obstacles, benchmark runner (QThread), memory metrics, SciPy comparison, charts | 1.5 | GUI-lab tests; UI responsive during benchmarks | Lab screenshots, E1 final |
| 7 | Analytics & history | SQLite repository, SQL analytics, replay with binary-search scrubbing, heat-map, HTML after-action report | 1.5 | DB, BS, HEAT, REP tests | analytics screenshots |
| 8 | Real city + V6 | fetch & bundle Lahore, loader, k-means pre-positioning | 1.5 | OSM, KM tests | E7; tag `v0.9-preposition` |
| 9 | Hardening + release | all 6 stress scenarios, cProfile → optimise, memory-growth check, coverage, PyInstaller exe, clean-machine test | 1.5 | ACC tests; coverage ≥ 90% core; **freeze `v1.0`** | E5, profiler and coverage output |
| 10 | Diagrams + debugging evidence | draw.io flowcharts, UML, sequence and architecture diagrams; screenshot script; **client captures the VS Code debugger screenshots** | 1 | every listed figure exists; ≥ 6 real defects documented | figures for all deliverables |
| 11 | Report 1 + Presentation 1 | written with real code, data and figures | 1.5 | word counts, references checked, requirement checklist | — |
| 12 | Report 2 + Presentation 2 | same | 1.5 | same | — |
| 13 | Final QA + viva prep | requirement audit, 10-minute timing rehearsals, `VIVA_GUIDE.md`, walkthrough with the client | 1 | every row in section 15 ticked | — |

**Total ≈ 22 working days.** I write the code quickly; the timeline mostly allows for review checkpoints and the client's screenshot step. It can be compressed if the deadline is close.

**Kept up to date during the build, never written afterwards from memory:**
- `DEFECT_LOG.md`: symptom → how it was found (test / breakpoint / watch / profiler) → root cause → fix commit → regression test
- `DEV_JOURNAL.md`: decisions, challenges, alternatives rejected

---

## 11. Quality targets

| Target | Value |
|---|---|
| Automated test cases | **130+** (plus hundreds of generated property/differential inputs) |
| Coverage of core algorithms, dispatch and simulation | **≥ 90%** |
| Controlled experiments | **7** (E1–E7) |
| Real debugging cases documented | **≥ 6** |
| Stress scenarios | **6** |
| Algorithm versions with measured improvement | **6** (V1–V6) |
| Requirement coverage | **100%** (section 15) |
| API cost | **Rs 0** |
| Presentations | **2 × 10 min**, with speaker notes on every slide |
| Report words | **≈ 4,250** (2,400 + 1,850) |

These are targets. Real results get reported as measured.

---

## 12. Deliverable outlines

### Presentation 1: Programming Paradigms (14 slides, 10 min)
| # | Slide | Time |
|---|---|---|
| 1 | Project introduction | 0:20 |
| 2 | Problem statement and objectives | 0:35 |
| 3 | System demonstration (screens / short clip) | 1:00 |
| 4 | What a programming paradigm is | 0:30 |
| 5 | Procedural: `routing.py` | 0:45 |
| 6 | Object-oriented: Strategy and Command hierarchies | 0:45 |
| 7 | Event-driven: Qt signals and the simulation event queue | 0:45 |
| 8 | Functional and declarative support | 0:30 |
| 9 | System architecture | 0:40 |
| 10 | How the paradigms interact: one dispatch traced through every layer | 0:50 |
| 11 | Side-by-side source code comparison | 0:50 |
| 12 | Critical evaluation and trade-offs | 1:00 |
| 13 | Findings and conclusion | 0:50 |
| 14 | References | 0:40 |
| | **Total** | **10:00** |

### Report 1: Algorithm Design & Development (≈ 2,400 words)
| Section | Words |
|---|---|
| Introduction and problem definition | 150 |
| What an algorithm is and its characteristics | 200 |
| Algorithm design: definitions, pseudocode, flowcharts, complexity | 450 |
| Development method and steps taken (phases, Git, gates) | 250 |
| From code to execution (source → bytecode → CPython; PyInstaller); how the written algorithms map to the code | 250 |
| Development challenges (data types, data structures, control structures, event ordering, floating-point ETAs, UI threading) | 300 |
| Coding standards used | 250 |
| How the algorithms were enhanced V1 → V6, with measured results | 400 |
| Conclusion | 150 |
| **Total** | **2,400** |

Plus: flowcharts, UML, code extracts, benchmark tables, Harvard references, and an appendix of key source code.

### Presentation 2: Debugging & the IDE (15 slides, 10 min)
| # | Slide | Time |
|---|---|---|
| 1 | Introduction | 0:20 |
| 2 | Choosing and configuring the IDE (VS Code, debugpy, launch.json) | 0:35 |
| 3 | Debugging basics: syntax, runtime and logic errors | 0:35 |
| 4 | A systematic method: reproduce → isolate → inspect → fix → regression-test | 0:40 |
| 5 | Breakpoints: line, conditional, hit-count, logpoints | 0:40 |
| 6 | Stepping and the call stack | 0:40 |
| 7 | Variable inspection, watch expressions, debug console | 0:40 |
| 8 | **How the IDE implements debugging**: Debug Adapter Protocol, debugpy, PEP 669 `sys.monitoring` | 0:45 |
| 9 | Case study: routing defect (real, from the log) | 0:45 |
| 10 | Case study: simulation event-ordering defect (real) | 0:45 |
| 11 | Case study: resource allocation defect (real) | 0:45 |
| 12 | Profiling and performance debugging (cProfile, tracemalloc) | 0:40 |
| 13 | Regression testing and version control | 0:40 |
| 14 | Debugging for robustness and security | 0:40 |
| 15 | Conclusion and references | 0:30 |
| | **Total** | **10:00** |

Slides 9–11 are filled from `DEFECT_LOG.md`. If no real defect happens in one of those areas, that slide uses the closest real defect instead. Nothing is staged.

### Report 2: Critical Evaluation (≈ 1,850 words)
| Section | Words |
|---|---|
| Introduction | 100 |
| Correctness of the algorithms (tests, differential checks) | 250 |
| Comparative performance (E1–E7) | 350 |
| Limitations and trade-offs | 250 |
| Evaluation of the IDE features as actually used | 250 |
| Development with vs without an IDE | 200 |
| Coding standards for individuals and teams | 350 |
| Conclusion | 100 |
| **Total** | **1,850** |

---

## 13. Research and Harvard references (starting list; each one checked before use)

- Banks, J., Carson, J.S., Nelson, B.L. and Nicol, D.M. (2010) *Discrete-Event System Simulation*. 5th edn. Pearson.
- Boeing, G. (2017) 'OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks', *Computers, Environment and Urban Systems*, 65, pp. 126–139.
- Cormen, T.H., Leiserson, C.E., Rivest, R.L. and Stein, C. (2022) *Introduction to Algorithms*. 4th edn. MIT Press.
- Dijkstra, E.W. (1959) 'A note on two problems in connexion with graphs', *Numerische Mathematik*, 1, pp. 269–271.
- Gamma, E., Helm, R., Johnson, R. and Vlissides, J. (1994) *Design Patterns*. Addison-Wesley.
- Hart, P.E., Nilsson, N.J. and Raphael, B. (1968) 'A formal basis for the heuristic determination of minimum cost paths', *IEEE Transactions on Systems Science and Cybernetics*, 4(2), pp. 100–107.
- Kuhn, H.W. (1955) 'The Hungarian method for the assignment problem', *Naval Research Logistics Quarterly*, 2(1–2), pp. 83–97.
- Lloyd, S.P. (1982) 'Least squares quantization in PCM', *IEEE Transactions on Information Theory*, 28(2), pp. 129–137.
- MacIver, D.R., Hatfield-Dodds, Z. et al. (2019) 'Hypothesis: A new approach to property-based testing', *Journal of Open Source Software*, 4(43), 1891.
- McConnell, S. (2004) *Code Complete*. 2nd edn. Microsoft Press.
- Munkres, J. (1957) 'Algorithms for the assignment and transportation problems', *Journal of the SIAM*, 5(1), pp. 32–38.
- Sommerville, I. (2016) *Software Engineering*. 10th edn. Pearson.
- Zeller, A. (2009) *Why Programs Fail*. 2nd edn. Morgan Kaufmann.
- Official documentation: PEP 8, PEP 257, PEP 669 · VS Code Python debugging docs · Debug Adapter Protocol specification · Qt for Python docs · Python `logging`, `cProfile`, `tracemalloc` docs · OpenStreetMap copyright/ODbL page.

---

## 14. Why NEXUS stands out

| Typical student project | NEXUS |
|---|---|
| Static data-entry forms | Interactive real-time simulation of a real city |
| Basic arithmetic | Graph theory, optimal assignment, clustering |
| Basic database operations | SQL analytics, replay, after-action reports |
| One algorithm | 10 algorithms, with competing versions compared |
| Complexity discussed only in theory | Measured time, memory and work on real data |
| Simple error handling | Systematic debugging, regression tests, global error handling |
| Standard dashboard | Command-centre interface with KPIs, heat-map, undo/redo |
| Fixed behaviour | Six stress scenarios, synthetic and real cities |
| Descriptive report | Experiments and critical evaluation |

---

## 15. Requirement coverage

### Brief → deliverable
| Requirement | Where it is met |
|---|---|
| Presentation 1: explain, compare, evaluate the paradigms in the application | Pres 1 slides 4–13, using real code |
| Annotated source code | `src/nexus/**/*.py`: docstrings, type hints, comments |
| Working program | `NEXUS.exe` + `run_nexus.bat` + source project |
| Report 1: identify and define algorithms | Report 1 algorithm design section + flowcharts |
| Report 1: steps taken and challenges | method and challenges sections, from `DEV_JOURNAL.md` |
| Report 1: coding standards | coding standards section + `CODING_STANDARDS.md` + ruff/mypy config |
| Report 1: algorithm enhancement | V1 → V6 section, with Git tags and E3/E7 data |
| Presentation 2: debugging process, how the IDE implements it, applied to development | Pres 2, including internals and real defects |
| Report 2: evaluate algorithms | correctness, performance and limitations sections |
| Report 2: evaluate the IDE | IDE sections |
| Report 2: coding standards in teams | coding standards section |
| Headings, subsections, Harvard referencing | all reports; references checked in Phase 13 |

### Usual Pearson Unit 1 criteria (check against the client's actual rubric)
| Criterion | Covered by |
|---|---|
| P1 Define an algorithm; process of building an application | Report 1 |
| M1 Steps from writing code to execution | Report 1, code-to-execution section |
| D1 Evaluate the implementation; written algorithm vs code | Report 1 + Report 2 |
| P2 Procedural / OOP / event-driven and how they relate | Pres 1 |
| M2 Features available in an IDE | Pres 2 slides 2–8 |
| D2 Critically evaluate source code that implements the paradigms | Pres 1 slides 11–12 |
| P3 Program implementing an algorithm using an IDE | the app |
| M3 Use the IDE to manage development | Git, test runner, tasks, debugger evidence |
| D3 IDE vs no IDE | Report 2 |
| P4 Debugging process and IDE facilities | Pres 2 |
| P5 Coding standard used | Report 1 |
| M4 Debugging for secure, robust applications | Pres 2 slide 14 |
| D4 Why coding standards matter for teams and individuals | Report 2 |

---

## 16. Risks

| Risk | Mitigation |
|---|---|
| University requires a set scenario ("a specified application") | **Confirm before Phase 1** |
| Client can't explain the work in the viva | `VIVA_GUIDE.md`; walkthroughs after Phases 2, 4, 7 and 9; plain-English docstrings |
| Large scope | Strict phase gates; the build stays shippable at every tag |
| Real-city graph too large to animate smoothly | Crop to one district (≈1,000–3,000 nodes); bundle as JSON |
| OSMnx/geopandas install problems on Python 3.14 | It's a build-time tool only; run it in a separate 3.13 venv if needed |
| PyInstaller / Python 3.14 issues | Fall back to 3.13; source + `.bat` are also submitted |
| Antivirus flags the PyInstaller exe | Offer a `--onedir` build; submit the source project too |
| Large exe (≈150–250 MB with Qt + SciPy) | Acceptable; `--onedir` option as well |
| Similarity to the classmate's work | Different domain, architecture and code; nothing reused |
| Debugger screenshots need the client's machine | `DEBUG_SCREENSHOT_SCRIPT.md`, step-by-step |

---

## 17. Before Phase 0
1. Client confirms the topic can be self-chosen.
2. Submission deadline.
3. Client's name/ID for the title pages.
4. The official grading rubric, if available.
