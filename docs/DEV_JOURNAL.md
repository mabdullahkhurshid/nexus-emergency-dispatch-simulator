# NEXUS Development Journal

Decisions, challenges and rejected alternatives, recorded phase by phase as the work happened.

## Phase 0: Setup (11 Dec 2026)
- **Language: Python 3.14 with PySide6 (Qt 6).** Python lets the algorithms read almost like pseudocode, which matters because they have to be explained and evaluated. Qt provides a professional event-driven GUI toolkit, with Graphics View for the map and QUndoStack for undo/redo.
- **Layered "modular monolith".** The algorithms, domain, simulation and dispatch packages never import Qt. This keeps the core testable without a window and lets benchmarks run headless.
- **Standards are checked by tools:** ruff (PEP 8 and PEP 257), mypy in strict mode on the core, pytest with coverage. See `CODING_STANDARDS.md`.
- **Error hierarchy:** everything the app raises on purpose derives from `NexusError` and carries a `user_message`, so the GUI can show a friendly dialog and keep running.
- **Logging:** a rotating file (1 MB × 3) in the user's AppData folder, recording counts and IDs only.

## Phase 1: Domain model and synthetic city (11 Dec 2026)
- **Entities:** frozen dataclasses for values that never change (`Node`, `Road`, `Station`, `Decision`); ordinary dataclasses for entities the engine updates (`Unit`, `Incident`, `Request`). Enums hold the business vocabulary: incident types, severities, unit types, road classes.
- **Road network as adjacency maps in both directions.** Edge look-up is O(1), and the reverse map allows a "backwards" Dijkstra from an incident later on.
- **Synthetic city:** a jittered 16×16 grid with a road hierarchy (arterial / collector / local). Each road is 0–15% longer than the straight line, never shorter, so the A* heuristic stays admissible. About 12% of local streets are removed, but only if the city stays connected (checked with BFS). Stations are spread out using farthest-point sampling.
- **Congestion:** Lahore-style time-of-day bands looked up with a hand-written binary search. Every multiplier is ≥ 1.
- **Challenge, floating-point comparison (D-001):** the first test run failed because 60 / 3.6 × 3.6 ≠ 60 exactly. Floats are now compared with a tolerance.

## Phase 2: Routing core (11 Dec 2026)
- **Indexed binary heap** written by hand. A dictionary of key positions allows O(log n) priority updates (decrease-key), which Dijkstra and priority aging both need. Ties are broken by insertion order, which makes the heap stable and the output deterministic.
- **One implementation per search, written as a generator.** BFS, Dijkstra and A* each yield a step every time they settle a junction. The Lab will animate those steps, and the dispatcher runs the same generator to the end, so the two can never disagree (RT-12).
- **A\* = Dijkstra + admissible heuristic** (straight-line distance ÷ top speed). The two share `_best_first`, so the only difference between them is h(n). That makes the comparison fair and easy to explain.
- **Many-to-one Dijkstra** (`travel_times_to`) runs backwards from an incident and gives every unit's ETA in a single search. It's prepared for the Hungarian dispatcher, which needs a full cost matrix.
- **Verification:** 200 random graphs, including one-way streets, compared against NetworkX; the heuristic's admissibility is checked against true travel times; property-based tests check path validity.
- **Coding-standard decisions:** `itertools.pairwise` replaces `zip(path, path[1:])` (clearer, and satisfies ruff B905). `math.hypot` replaces `** 0.5` (clearer, and mypy can type it).
- **Gate:** 263 tests pass · ruff clean · mypy strict clean.

## Phase 3: Simulation engine and V1 baseline (11 Dec 2026)
- **Discrete-event engine.** The clock jumps to the next event instead of ticking every second. Events are incident reported, unit arrived, service complete, unit returned, road closed and road reopened, held in our heap keyed by time with insertion order as the tie-break.
- **Design decision: dispatch once per instant, not once per event.** Every event at the same timestamp is handled first, then one dispatch round runs. Without this, eight simultaneous emergencies would be dispatched one by one, and no strategy could plan them together (needed for the Hungarian version).
- **Stale events.** Each unit has a `trip_id`. When a trip changes (re-route, new job), its old arrival event stays in the queue but is ignored because its `trip_id` no longer matches. This is simpler and cheaper than deleting events from the heap.
- **Moving units can be dispatched.** A unit's position is the next junction on its route plus the time left to reach it, found by binary search over its arrival times. A unit heading home can be sent straight to a new incident.
- **Road closures.** Every moving unit whose route *ahead* uses the closed road is re-planned with A* from its next junction. If no route exists, the job goes back to the queue. If no unit of that type can reach the incident at all, the request is marked unreachable, and it's re-queued if the road reopens.
- **Observer pattern.** The engine has no GUI code. It publishes log entries to `listeners`, and the GUI will subscribe to them.
- **V1 baseline (`FifoNearest`):** a first-in-first-out queue, with the nearest unit chosen by straight-line distance at an assumed 40 km/h.
- **Seven scenarios** (standard + the six stress tests), each buildable on any city. The incident stream is generated up front from a seed, so every strategy faces identical emergencies.
- **Smoke-run observation (V1, seed 2026):** the straight-line estimate was off by 96–259 s on average versus the real road travel time. That's the weakness V3 will address. The shortage scenario at 22 calls/h saturated the system (P95 169 min), so its rate was lowered to 16/h to stay demanding but meaningful.
- **mypy finding:** a redundant `route = ()` reset before starting a return trip made mypy treat the route as permanently empty. The redundant line was removed, rather than silencing the checker.
- **Gate:** 288 tests pass · ruff clean · mypy strict clean.

## Phase 4: Dispatch evolution (11 Dec 2026)

### V2: priority queue (`PriorityNearest`)
- The FIFO queue is replaced by the binary heap ordered by (severity, report time). Unit choice is still by straight-line distance.
- **Measured (seed 2026, `shortage` scenario):** mean critical response fell from **26.8 → 11.0 min** (critical P95 70.6 → 26.6). But the mean queue wait of low-severity calls **doubled, 21.8 → 45.0 min**: low-priority calls get pushed back again and again (starvation). In the `standard` scenario the results were identical, because when units are plentiful the queue order never matters.
- **Lesson:** prioritisation helps the urgent calls only by delaying the others. This motivated priority *aging* (V5).

### V3: real travel times (`PriorityDijkstra`)
- Each candidate unit's arrival time is now found with Dijkstra on the road graph, including congestion and closures, instead of straight-line distance.
- **Measured (seed 2026, `standard`):** the mean ETA error at dispatch fell from **96.4 s to 0.0 s**. Mean response **4.36 → 3.96 min**, P95 **12.0 → 9.3 min**, critical mean **4.31 → 3.39 min**. Straight-line distance had been picking units that looked close but had to drive around blocks.
- **Cost:** junctions explored **2,032 → 36,013** and dispatch computation **0.7 ms → 262 ms** over the run, because one full search runs per candidate unit. In `closures` and `simultaneous` the choices happened to be the same as V2.
- **Lesson:** better information gave better decisions, but the search cost grows with (units × requests). That motivated V4 (A*) and the many-to-one search in V5.

### V4: A* search (`PriorityAStar`)
- Same as V3, but every travel time is found with A* (heuristic: straight-line distance ÷ top speed).
- **Measured (seed 2026, `standard`):** decisions and response times were **identical** to V3 (A* is optimal because the heuristic is admissible). Junctions explored **36,013 → 21,838 (−39%)**, compute **251 → 171 ms (−32%)**. On `shortage`: explored 12,069 → 7,046 (−42%).
- **Lesson:** A* doesn't improve *what* is decided, only how cheaply. The number of searches is still units × requests, which the Hungarian version reduces by searching once per incident.

### V5: Hungarian global assignment + aging (`HungarianDispatch`)
- Every waiting request (up to the 40 most urgent) and every available unit is put into one cost matrix: weight × ETA, where the weight grows with severity. The Hungarian algorithm finds the minimum total. Requests that can't be served this round are handled with "unserved" dummy columns priced at weight × 1 h, so the least important ones are left waiting.
- **ETAs come from one *backwards* Dijkstra per incident** (`travel_times_to`) instead of one search per unit.
- **The first measurement was disappointing.** V5 was worse than V4 in two scenarios. Investigating it, rather than tuning blindly, found two real logic defects:
  - **D-002, cost model vs measure mismatch.** A support unit for an incident that already had a unit coming was weighted like a first responder. Fix: each incident type has a primary unit type, and support requests count at half weight.
  - **D-003, aging overshoot.** Old low-severity calls were promoted all the way to Critical. Fix: aging stops at High.
  - Both have regression tests that failed before the fix.
- **Measured after the fixes (seed 2026):**
  - `shortage`: critical mean **10.9 → 9.3 min**, critical P95 **26.6 → 17.9 min**, overall P95 **60.3 → 53.7 min**, low-severity wait **45.3 → 25.0 min**. Aging and optimal assignment together reduced starvation *and* improved critical response.
  - `simultaneous`: mean **12.7 → 11.8 min**, P95 **29.2 → 25.9 min**.
  - `standard` / `closures`: identical outcomes to V4, with dispatch compute down from 163 → 60 ms (one backwards search per incident instead of one per unit).
- **Open issue for profiling (Phase 9):** in `shortage`, compute is about 1 s per run versus 55 ms for V4, because every round re-runs the backwards search for every waiting request.

## Phase 5: Command-centre GUI (11 Dec 2026)
- **Layout:** a top bar (brand, ACTIVE/PAUSED status, simulation clock, scenario / city / dispatch / speed selectors, Start, Reset, Undo, Redo), a KPI bar (active incidents, available units, average response, resolved, critical P95) and a tabbed workspace. The command-centre tab holds the live map, the incident priority queue, decision explanations, unit status and the activity feed.
- **Visual design:** a dark, low-glare palette, with colour used only for meaning: severity (red, orange, yellow, grey) and unit type (teal, amber, blue). Markers don't scale with zoom, so they stay readable; roads are drawn as three large paths (one per road class), so even the Lahore network stays smooth.
- **Event-driven structure:** the map turns clicks into Qt signals (`roadClicked`, `nodeClicked`, `incidentClicked`). The controller turns those into undoable commands (`QUndoStack`); a `QTimer` advances the engine every 50 ms. Tables refresh every 4th tick, while the map updates on every tick.
- **Frames:** a pure function (`live_frame`) turns engine state into plain drawing data. The live view and the replay use the same drawing code, and frames can be tested without a window.
- **Undo safety:** an incident can only be undone while no unit has been sent to it. Otherwise the undo is refused with an explanation (CMD-04), using a `can_undo()` check before calling `QUndoStack.undo()`.
- **Defect D-004:** the first launch crashed with infinite recursion, because the activity feed's `reset()` method overrode Qt's own virtual `reset()`, which `clear()` calls. The method was renamed and a coding-standard rule added.
- **Polish from reviewing screenshots:** the map now re-fits when the window resizes (until the user zooms), incident markers draw above units on scene, table columns size to their contents, and the selectors stay in sync with the controller.
- **Coding-standard decision:** Qt's camelCase signal names and event-handler names are allowed in `ui/` only, so the code matches the Qt documentation. ruff enforces snake_case everywhere else.
- **Gate:** all tests pass (incl. 16 GUI tests run off-screen with pytest-qt) · ruff clean · mypy clean.
