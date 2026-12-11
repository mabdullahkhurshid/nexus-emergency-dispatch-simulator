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
