# NEXUS walkthrough: narration script

The captions of `NEXUS_walkthrough.mp4`, with the time each one appears. Read them aloud at these times to record a voice-over.

## 1 of 6 · Getting started

- **00:15**  Open NEXUS by double-clicking NEXUS.exe in the dist\NEXUS folder. Nothing to install, no account, no internet needed. This is the Command Centre.
- **00:26**  Scenario picks the kind of day to simulate: a normal day, a major incident, a shortage of units, and more.
- **00:35**  City switches between a generated test city and the real road network of central Lahore. Let's use Lahore.
- **00:43**  Dispatch is the rule that decides which unit to send: from V1, first come first served, up to V6, which also moves idle units to where calls cluster.
- **00:55**  Speed sets how fast simulated time runs. We'll use ×64 so that things happen quickly.
- **01:02**  These five figures update live: open incidents, free units, average response time, resolved incidents, and the response time for critical calls.
- **01:12**  The map shows the city's roads. Squares are hospitals, fire stations and police stations; the legend in the corner explains every symbol.

## 2 of 6 · Running a simulation

- **01:22**  Press Start, or the Space bar, to run the simulation.
- **01:27**  Emergencies appear as diamonds coloured by severity. The unit sent to each one follows the blue route on the map.
- **01:35**  The priority queue lists every open call, most urgent first, with its status and how long it has waited.
- **01:43**  Units shows what every ambulance, fire engine and police car is doing right now.
- **01:50**  Activity is a running log of everything that happens.
- **01:54**  Press Pause at any time.
- **01:57**  Click any incident in the queue, or on the map, to see why that unit was sent.
- **02:03**  The explanation gives the unit's arrival time, the nearest alternative it beat, and the reason in plain English.

## 3 of 6 · Taking control

- **02:12**  To report an emergency yourself, choose Report incident and click the spot on the map.
- **02:20**  Choose the type and the severity, then press OK.
- **02:27**  NEXUS sends units straight away, and the explanation shows which ones and why.
- **02:33**  Roads can be closed too. Unit A-07 is on its way to a call; let's zoom in and close a road on its route.
- **02:45**  The closed road turns red, and the unit re-routes around it immediately. The Activity log records the new route.
- **02:53**  Undo and Redo, or Ctrl+Z and Ctrl+Y, reverse road closures and reported incidents. Undo now reopens the road.
- **03:03**  Fit, or the F key, shows the whole city again.
- **03:08**  Let's fast-forward one hour of simulated time.
- **03:12**  Heat map shows where incidents have clustered so far: useful for deciding where units should wait.

## 4 of 6 · Replay

- **03:23**  The Replay tab rewinds a run.
- **03:27**  Choose the current run or any saved run, then press Load.
- **03:32**  Drag the slider to any moment. The map shows where every unit was, and the list on the right shows the decisions made up to then.
- **03:41**  Each entry gives the time, the incident, the unit sent and the reason.

## 5 of 6 · Analytics

- **03:47**  Analytics keeps a history of runs and compares strategies.
- **03:52**  Save current run stores this run in the built-in database.
- **03:57**  Saved runs are listed here. Select one to see its average response time for each type of incident.
- **04:04**  Export report creates an after-action report as a web page you can share. Export CSV gives the incident table for Excel.
- **04:13**  Compare V1–V6 runs every dispatch rule on exactly the same incidents, so the comparison is fair.
- **04:21**  It runs in the background (shown sped up here), so the window stays usable.
- **04:27**  Shorter bars are better. On this scenario V6 had the lowest average response, 7.3 min, against 8.9 min for V1.
- **04:38**  The table gives the exact figures, including how much work each rule did.

## 6 of 6 · Algorithm Lab

- **04:44**  The Algorithm Lab shows how NEXUS finds routes, on a private copy of the city.
- **04:50**  Click two junctions to set a start and a goal, or press Random pair. Block road closes roads in this copy only.
- **05:02**  Choose BFS, Dijkstra or A*, then press Play to watch the search spread one junction at a time. Dijkstra spreads evenly in every direction.
- **05:14**  Dijkstra settled 1,347 junctions to find the fastest route, 26.9 min.
- **05:26**  A* also uses the straight-line distance to the goal, so the search leans towards it.
- **05:36**  Compare runs all three on the same trip. A* found the same 26.9 min route as Dijkstra while settling only 820 junctions instead of 1,347.
- **05:50**  Benchmarks repeat the measured experiments behind the project report, on a background thread.
