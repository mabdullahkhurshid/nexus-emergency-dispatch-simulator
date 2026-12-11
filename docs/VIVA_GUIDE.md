# Viva guide: questions you are likely to be asked

Read this with the app open. For each answer, try to point at the screen or at the file mentioned. Don't memorise the wording. You should be able to say each answer in your own words.

## 1. The project in 30 seconds
"NEXUS simulates emergencies in a city, real Lahore roads or a generated city, and decides which unit to send, by which route, and why. I built six versions of the dispatch algorithm, each fixing a weakness of the one before, and measured every improvement on identical incidents."

**Show:** Command Centre → Start. Point at a decision in the *Decision explanation* panel.

## 2. Algorithms (Report 1)

**What is an algorithm?** A finite, unambiguous sequence of steps that turns an input into an output and always stops. Example: Dijkstra takes a road graph, a start and a goal, and returns the quickest route.

**Why Dijkstra and not BFS?** BFS counts roads, not time, so its route has the fewest turns but can be slow. In the Lab, BFS found a 33-minute route where Dijkstra found 21.7 minutes on the same Lahore start and goal.

**Why is A* as good as Dijkstra but faster?** It adds an estimate of the time still to go (straight-line distance ÷ top speed). That estimate never overestimates, so the first route it finds to the goal is optimal, but it looks at fewer junctions. In the Lab it settled 499 junctions instead of 1,085 for the same route. **Show:** Lab → Compare.

**What is the binary heap for?** It always gives the most urgent item in O(log n). It is used for the incident queue (V2+) and inside Dijkstra and A*. Decrease-key lets an item's priority improve without a duplicate entry.

**What does the Hungarian algorithm do?** It solves the assignment problem: given a table of cost(unit, incident), it finds the matching with the lowest total cost. V5 uses cost = severity weight × ETA, so it may send a slightly further unit to one call to keep the nearest unit for a critical one. **Show:** a decision that says "reserved for INC-…".

**What is aging?** A waiting call is promoted one severity level every 10 minutes, so low-priority calls cannot wait forever (starvation). It stops at High (defect D-003).

**What is k-means used for?** V6 groups recent incident locations into k clusters (k = number of units of a type) and moves idle units to the cluster centres. Lloyd's algorithm only finds a local minimum, so it runs 10 starts and keeps the best (defect D-006).

**Where is binary search used?** To find where a moving unit is at time t (its route stores the arrival time at each junction), in the replay slider, and to find the congestion band for an hour of the day.

**Complexity (just know these):** binary heap push/pop O(log n). Dijkstra O((V+E) log V). Hungarian O(n²m). k-means O(n·k·iterations). Binary search O(log n).

## 3. Steps and challenges (Report 1)
- **Steps:** plan and test plan first, then phases with a gate at each (tests, ruff, mypy must pass), Git commit and tag per version (`v0.3-baseline` … `v0.9-preposition`).
- **Code to execution:** Python source → CPython compiles to bytecode (`.pyc`) → the interpreter runs the bytecode. PyInstaller bundles the interpreter, bytecode, Qt and the map into `NEXUS.exe`.
- **Challenges you can describe:** floating-point comparison (D-001); events at the same time (sequence numbers keep the order stable); the GUI must not freeze (benchmarks run on a QThread); real OSM data quirks (D-005); performance on the real city (E5).

## 4. Enhancement V1 → V6 (the strongest part: know two numbers)
- V1 → V2: critical response under shortage **26.8 → 11.0 min**, but low-priority calls waited longer, which aging fixed in V5.
- V3 → V4: same decisions, **39% fewer** junctions explored.
- V5 → V6 (standard day): mean response **−19%** synthetic, **−15%** Lahore.
- E5 profiling: V5 on Lahore shortage **16.6 s → 1.0 s** with identical decisions, by caching backwards searches.

## 5. Paradigms (Presentation 1)
- **Procedural:** `algorithms/routing.py`, plain functions that take data and return results.
- **Object-oriented:** `DispatchStrategy` is an abstract class with six subclasses (Strategy pattern), and undo/redo uses command objects (Command pattern).
- **Event-driven:** the simulation is a queue of timed events, and the GUI reacts to Qt signals (a click emits `roadClicked`, and the controller handles it).
- **They work together:** a click (event-driven) becomes a command object (OOP), which calls the engine, which calls `astar()` (procedural).

## 6. Debugging and the IDE (Presentation 2, Report 2)
- **Breakpoints, stepping, watch, call stack, conditional breakpoints, logpoints:** show your screenshots D1–D8.
- **How the IDE does it:** VS Code talks to **debugpy** through the *Debug Adapter Protocol*. Since Python 3.12, debugpy can use **PEP 669 `sys.monitoring`** to stop at breakpoints with little slowdown.
- **A real bug you fixed:** D-002. V5 was worse than V4 at first. A per-request trace showed an ambulance sent as *support* to a fire while a medical call had nobody. The fix was to weight support requests at half. A regression test failed before the fix and passes now.
- **IDE vs no IDE:** with an IDE you get integrated debugging, test runner, Git, linting on save and refactoring. Without one you rely on print statements and separate tools, which is slower and easier to miss things.

## 7. Coding standards (Report 1, Report 2)
PEP 8 (layout, names) and PEP 257 (docstrings), checked automatically by **ruff**. Type hints are checked by **mypy** in strict mode on the core. Rules that are project-specific (in `docs/CODING_STANDARDS.md`) include: the core never imports Qt (a test enforces it), don't override Qt methods by accident (D-004), and no exact float comparison. In a team, standards make code readable by anyone, make review faster, and let tools catch mistakes before they are merged.

## 8. Questions to expect about honesty and limits
- **"Did everything work first time?"** No. The defect log lists seven real defects and how each was found.
- **"What are the limitations?"** Travel times use congestion bands, not live traffic. The city is a 12 × 13 km part of Lahore. Units are interchangeable within a type. Incidents are generated, not historical.
- **"Is the Lahore map real?"** Yes. It comes from OpenStreetMap (credited in the status bar), and the stations are real named hospitals, Rescue 1122 stations and police stations.
