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

## Real city: Lahore from OpenStreetMap (11 Dec 2026)
- **Source:** `tools/fetch_osm.py` downloads central Lahore (bounding box 31.47–31.59 N, 74.27–74.40 E: Walled City and Ravi in the north, Gulberg, Johar Town and Model Town in the south) through the free Overpass API with OSMnx. No key and no paid service is needed. OSMnx is a build-time tool only; the app reads the bundled `src/nexus/data/lahore.json` and works offline.
- **Size control:** only motorway to tertiary roads (plus link roads) are kept, giving **2,451 junctions and 5,013 one-way road segments** (≈12 × 13 km), inside the planned 1,000–3,000 nodes. Only the largest strongly connected part is kept, so every junction can be reached from every station and back (OSM-02).
- **Geometry:** coordinates are projected to UTM metres. A road length is never allowed to be shorter than the straight line between its ends, which keeps the A* heuristic admissible on real data.
- **Stations are real, named OSM amenities:** 4 hospitals, 3 Rescue 1122 stations, 5 police stations, chosen far apart (farthest-point sampling) and snapped to the nearest junction.
- **Defect found while checking the output:** only 1 of 3 fire stations survived, because all three are named "Rescue 1122" and stations were de-duplicated by name. Now they are de-duplicated by junction and labelled with their road name. One road name exists only in Urdu in OSM; it is kept as published (real data, ODbL attribution shown in the status bar).
- **First run on a network of this size:** a connection timeout to the Overpass server turned out to be transient. The endpoint can now be chosen with `OVERPASS_URL` if the main server is busy.
- **V1–V5 on Lahore (seed 2026):**
  - `standard`: mean response 8.5 → 8.0 min and critical mean 9.3 → 8.6 min from V2 → V3 (real road times instead of straight lines). V3, V4 and V5 decide identically. Explored junctions 566k → 325k → 113k, compute 6.0 s → 3.6 s → 1.0 s.
  - `shortage`: V5 cuts mean response 29.0 → 23.9 min, P95 86.9 → 60.8 min and low-severity wait 46.3 → 26.2 min against V4. Critical mean is slightly *worse* (21.4 → 22.7 min): on a large city with one unit per station, the global plan sometimes keeps a unit for a nearer queue instead of a far critical call. This is recorded as a finding, not hidden.
  - **V5 compute on Lahore `shortage` is 17 s per run** (1.76 million junctions explored), from re-running backwards searches for every waiting request every round. This is the main target for Phase 9 profiling.

## Phase 6: Algorithm Lab (11 Dec 2026)
- **Search visualiser:** a sandbox copy of the city (`RoadNetwork.copy()`), so closing roads in the Lab never touches the live simulation. Click two junctions or press *Random pair*, then step through BFS, Dijkstra or A* one settled junction at a time, play it at four speeds, or jump to the end. Settled junctions, the frontier and the final route are drawn as overlays. Thousands of dots are painted in one call, at a fixed pixel size, by a custom `QGraphicsItem`.
- **The step generators written in Phase 3 made this cheap:** the Lab just calls `next()` on the same generator the simulation uses. A test checks that stepping to the end gives exactly the same path and explored count as running the algorithm directly.
- **Demonstration on Lahore (one random pair):** BFS settled 1,419 junctions and found a 33.2-minute route (fewest roads, not fastest). Dijkstra settled 1,085 for 21.73 min. A* settled **499** for the same 21.73 min (−54%), with 88 KB peak memory against Dijkstra's 143 KB.
- **Benchmarks run on a `QThread`** with a progress bar and Cancel button, so the window stays responsive (GUI-10). Each experiment is a plain function in `analytics/benchmark.py`, reused by the command-line experiment runner. Time and memory are measured in *separate* runs, because `tracemalloc` slows code down and would distort timings.
- **Two honest early findings, to be confirmed by the full experiments:**
  - E2: the "sorted list" queue (bisect insertion) beats the binary heap up to at least 1,000 items. Its insertion is O(n), but done by C code (memmove), while the heap's O(log n) steps are interpreted Python. Big-O describes growth, not speed at a given size.
  - E6 (one seed only): under Hungarian dispatch, aging *increased* low-severity waiting (20.9 → 25.0 min) while improving critical response (10.8 → 9.3 min). Aging promotes moderate calls too, and they then compete with low ones. E6 over 8 seeds will decide whether this holds.
- **Charts:** pyqtgraph, using the first three slots of a colour-blind-checked categorical palette, validated on the panel colour (worst all-pairs CVD ΔE 12.8, normal-vision ΔE 19.4, contrast ≥ 3:1 for all three). Each chart has a legend, and a table of the numbers sits under it.
- **Gate:** 898 tests pass (GUI-08 to 10, OSM-01 to 05, benchmark units) · ruff clean · mypy clean.

## Phase 7: Persistence, replay, heat map, reports, analytics (11 Dec 2026)
- **SQLite run history** (`persistence/repository.py`, standard-library `sqlite3`): tables `runs`, `units`, `incidents`, `decisions` and `trips`, with foreign keys and `ON DELETE CASCADE`. Each save is **one transaction**: a test makes the trips insert fail and checks that no half-saved run remains (DB-05). **Every query is parameterised**: an incident note containing `'); DROP TABLE runs; --` is stored literally (DB-04). The average response per incident type is worked out in SQL with `GROUP BY` and checked against the Python calculation (DB-03).
- **Replay tab:** a time slider rebuilds the map for any moment from the recorded journeys. For each unit a binary search (`floor_index`) finds its latest journey, and `upper_bound` finds the decisions made so far. Nothing is re-simulated, so scrubbing backwards is as fast as forwards. Saved runs rebuild their city from the stored seed, so the database holds journeys, not the map. A test compares the replay at the last moment with the live engine's state (GUI-11).
- **Heat map:** `algorithms/density.py` counts incidents into a grid with NumPy (`np.add.at`) and smooths it with a 5-tap binomial kernel, using reflected edges so no incident is lost at the border (HEAT-01: the total is preserved). It is toggled from the map toolbar.
- **After-action report:** a self-contained HTML file (KPIs, incident table, last decisions), plus a CSV export of the incident table. All text is HTML-escaped. An unwritable folder gives a friendly message instead of a crash (REP-03).
- **Analytics tab:** save, delete and export runs, a SQL breakdown for the selected run, and a V1–V5 comparison on identical incidents for 1–10 seeds, run on a worker thread and shown as grouped bars with a table.
- **Gate:** 923 tests pass · ruff clean · mypy clean.

## Phase 8: V6, k-means pre-positioning (11 Dec 2026)
- **Idea:** V1–V5 always send idle units back to their station. V6 lets idle units wait where incidents have recently been happening.
- **How:** every 30 simulated minutes, for each unit type, the incidents of the last 3 hours that needed that type are clustered with **weighted k-means** (weight = severity, k = number of units of that type). Each centre is snapped to the nearest junction that every station can reach and return from. Units are matched to the standby points with the **Hungarian algorithm**, minimising the distance they move. With fewer than 2 recent incidents per unit, nothing moves. Dispatch itself is identical to V5; a test checks the decisions match V5 until the first re-planning.
- **Defect found by the brute-force test (KM-04):** on one random 8-point case, k-means returned a partition 10.6% worse than the true optimum. Five restarts from different seeds all fell into the same local minimum. Lloyd's algorithm only guarantees a *local* minimum, so the implementation now runs 10 k-means++ starts and keeps the cheapest (the standard remedy). A test documents that single starts reach different minima.
- **Measured (median of seeds 2026–2028), V5 → V6:**
  - synthetic `standard`: mean response **4.82 → 3.89 min (−19%)**, critical mean **5.02 → 3.65 min (−27%)**, P95 11.8 → 11.0 min.
  - Lahore `standard`: mean **8.41 → 7.12 min (−15%)**, critical mean **8.85 → 6.95 min (−21%)**, P95 15.4 → 13.7 min.
  - `shortage` (one unit per station, rarely idle): small gains only (mean 23.2 → 22.6 synthetic, 23.5 → 22.5 Lahore). Pre-positioning needs idle time to work.
- **Cost:** on Lahore `shortage`, V6 compute rose to 64 s per run: units moving to standby count as available, so there are more dispatch rounds, each repeating backwards searches. Added to the Phase 9 profiling list together with V5's 22 s.
- **Gate:** all tests pass · ruff clean · mypy clean. Tag `v0.9-preposition`.

## Phase 9: Profiling, optimisation, stress tests, packaging (11 Dec 2026)
- **Profiling (cProfile)** of V5 on Lahore `shortage` showed almost all the time in `travel_times_to`: 720 complete backwards searches over 2,451 junctions in 115 dispatch rounds. The same waiting incident was searched again every round. Inside each search, `travel_time` recomputed the congestion factor (a binary search over the bands) and the road's free-flow time for every road examined.
- **Optimisation 1, caching:** a backwards search depends only on the incident junction, which roads are open, and the congestion band. Results are cached under the key `(junction, band, network.version)`, where `RoadNetwork.version` goes up whenever a road is added, removed, closed or reopened, so a stale result can never be used. The cache is bounded (256 entries).
- **Optimisation 2, constant work out of the inner loop:** congestion multipliers are precomputed per (band, road class), looked up once per search, and each road's free-flow time is calculated once when the road is created.
- **E5 results** (`benchmarks/results/e5_profile.csv`, dispatch compute time, seed 2026):

  | Case | Before | After | Change |
  |---|---|---|---|
  | V5 Lahore shortage | 16.56 s (720 searches) | 0.99 s (52) | −94% |
  | V6 Lahore shortage | 16.58 s | 0.98 s | −94% |
  | V5 synthetic shortage | 1.35 s | 0.08 s | −94% |
  | V5 Lahore standard | 1.16 s | 0.88 s | −24% |
  | V4 Lahore standard | 3.59 s | 3.03 s | −16% (inner-loop change only) |

  Mean response times are **identical** before and after in every case. A test runs V5 with and without the cache on three scenarios and checks every decision is the same.
- **Two test mistakes of my own, caught by the suite:** the first version of the cache test assumed fewer searches in *every* scenario. In `closures`, the frequent road changes mean the cache never gets reused, so that assumption was wrong. The other test closed roads on a shared fixture and broke later tests; tests now work on a copy.
- **Stress scenarios (SCN-01 to 06):** all six scenarios run end to end. These include: an optimal route check for a single incident; no double booking in simultaneous incidents; no unit driving through a closed road; critical calls dispatched sooner than low ones under shortage; a 5,041-junction city within the 30 s budget; and a 5-day run (over 10,000 events) that is deterministic and whose memory grows at a steady rate per incident (tracemalloc), i.e. only with the history kept for replay. The `repeated` scenario was extended from 3 to 5 days to exceed 10,000 events.
- **Coverage:** 97% of the core packages (UI excluded; it is tested through pytest-qt).
- **Packaging:** `run_nexus.bat` (creates the virtual environment on first run) and `build_exe.bat` (PyInstaller, one folder, no console, bundles the Lahore map). `.bat` files are kept with Windows line endings via `.gitattributes`.
- **Process slip:** one commit went in with a lint error because a command chain continued after the lint step failed. It was fixed in the next commit; the lesson is to run the gate as its own step before committing.

## Phase 10: Experiments, figures and debugging material (11 Dec 2026)
- **Full experiment run** (`benchmarks/run_experiments.py`, results in `benchmarks/results/`): E1 routing (grid sizes up to 5,041 junctions and Lahore, 20 pairs each), E2 queues (up to 100,000 items), E3 strategies (10 seeds × 4 scenarios synthetic, 3 seeds × 2 scenarios Lahore), E4 Hungarian vs SciPy, E6 aging, E7 repositioning interval.
- **E2 surprise:** the sorted list beat the binary heap up to about 10,000 items, because `bisect.insort` shifts memory in C. The heap won clearly beyond that (6.2 s against 49.8 s at 100,000). Recorded as a finding: Big-O predicts growth, not speed at small sizes.
- **E6 corrects an earlier single-seed impression.** Over 10 seeds, aging every 5 min gives the lowest low-severity wait (43.3 → 18.6 min) and slightly better critical response (9.93 → 9.06 min); longer intervals help less.
- **E7:** repositioning every 15, 30 or 60 min gives similar gains, all better than never (Lahore mean 8.63 → 7.72–7.90 min). 30 min kept.
- **Final E3 figures supersede the Phase 8 numbers** (which came before k-means restarts and the cache): Lahore `standard` V6 mean 7.32 min, critical 7.83 min (V3–V5: 8.41 / 8.85).
- **E3 chart redrawn** with a second row for critical response: in `simultaneous`, V1 has the *lowest* mean (it serves cheap minor calls first) but the worst critical response, so a mean-only chart was misleading.
- **Debugging setup:** `.vscode/launch.json` (run app, debug one scenario without the GUI, debug current test file), `tools/debug_scenario.py`, and `docs/DEBUG_SCREENSHOT_SCRIPT.md` with the eight debugger screenshots to take.
- **`--city`, `--scenario`, `--strategy` start-up options** added so the exe can open straight on Lahore.

## Phases 11–12: Presentations and reports (11 Dec 2026)
- Both decks are generated by `tools/decks/build_decks.js` (pptxgenjs, theme applied afterwards) and both reports by `tools/build_reports.py` (python-docx), so every number can be traced to a CSV or the defect log and regenerated if the code changes.
- QA: decks pass the OOXML validator and were rendered slide by slide through PowerPoint; reports were rendered through Word. Fixes made after review: titles were centred by default (now left-aligned), an awkward bullet layout on the procedural slide, a bold span broken by the `*` in "A*", the E1 chart's overlapping labels (now two panels: work and time), and figure numbers in Report 1 that did not match the figures present.
- Word counts (body text): Report 1 2,163 · Report 2 1,593.
- Test count is now 967.
