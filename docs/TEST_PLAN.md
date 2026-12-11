# NEXUS: Test Plan (v2, full scope)

**134 test cases in 19 groups, plus 7 performance experiments.** Property and differential tests each run hundreds of generated inputs.

**Run:** `pytest` · **Coverage:** `pytest --cov=nexus --cov-report=html`
**Gates:** all tests pass · coverage ≥ 90% on `algorithms/`, `dispatch/`, `simulation/` · ruff 0 warnings · mypy 0 errors on core.

**Rule:** every defect in `DEFECT_LOG.md` gets a regression test, and that test must be seen to fail before the fix.

Types: **U** unit · **P** property-based (Hypothesis) · **D** differential (vs a reference library) · **I** integration · **G** GUI (pytest-qt) · **A** acceptance

---

## CITY: Road network and synthetic city (Phase 1)
| ID | Type | Case | Expected |
|---|---|---|---|
| CITY-01 | U | Same seed twice | identical nodes, edges, weights |
| CITY-02 | U | Different seeds | different graphs |
| CITY-03 | P | Connectivity | every station reaches every node |
| CITY-04 | P | Edge attributes | length > 0; speed within road-class limits |
| CITY-05 | U | Edge travel time | `length / speed × congestion` |
| CITY-06 | U | Close a road, then reopen it | not traversable while closed; restored after |
| CITY-07 | U | Close a road that doesn't exist | raises `UnknownRoadError` |
| CITY-08 | P | Congestion at every time of day | always ≥ 1.0 (keeps A* admissible) |
| CITY-09 | U | Station placement | valid nodes; at least one of each type |
| CITY-10 | D | `nearest_node(x, y)` | matches brute-force search |

## PQ: Own binary-heap priority queue (Phase 2)
| ID | Type | Case | Expected |
|---|---|---|---|
| PQ-01 | U | Push mixed priorities, pop all | highest priority first |
| PQ-02 | U | Equal priorities | first in, first out (stable) |
| PQ-03 | U | Pop from an empty queue | raises `IndexError` |
| PQ-04 | U | Peek | returns top without removing it |
| PQ-05 | U | `len()` after pushes and pops | correct count |
| PQ-06 | P | Push random values, pop all | equals `sorted()` |
| PQ-07 | U | Escalate an item's priority (aging) | item moves up correctly |
| PQ-08 | P | Random sequence of operations | heap invariant holds after each one |

## RT: Routing: BFS / Dijkstra / A* (Phase 2)
| ID | Type | Case | Expected |
|---|---|---|---|
| RT-01 | U | Dijkstra on a hand-built 6-node graph | known path and cost |
| RT-02 | U | A* on the same graph | same cost as Dijkstra |
| RT-03 | U | Start equals goal | path `[start]`, cost 0 |
| RT-04 | U | Goal unreachable | returns `NoRoute`, no crash |
| RT-05 | D | Dijkstra vs NetworkX, 200 random graphs | equal costs |
| RT-06 | D | A* vs Dijkstra, 200 random graphs | equal costs |
| RT-07 | P | Nodes explored on grid graphs | A* ≤ Dijkstra |
| RT-08 | D | BFS vs `networkx.shortest_path` (unweighted) | same hop count |
| RT-09 | U | Route with a road closed | closed road never used |
| RT-10 | P | Path validity | every consecutive pair is an open edge |
| RT-11 | P | Path cost | equals the sum of its edge weights |
| RT-12 | U | Step-generator version | final result equals the normal function's |
| RT-13 | U | Negative edge weight | raises `ValueError` |
| RT-14 | P | Heuristic admissibility | h(n) ≤ true cost to the goal |
| RT-15 | U | Re-route from the current node after a closure | valid new path avoiding the closure |

## HG: Hungarian assignment (Phase 4)
| ID | Type | Case | Expected |
|---|---|---|---|
| HG-01 | U | Known 3×3 matrix | known optimal assignment and cost |
| HG-02 | D | vs SciPy `linear_sum_assignment`, 500 random matrices | equal total cost |
| HG-03 | U | More units than requests | every request assigned, each to a different unit |
| HG-04 | U | Fewer units than requests | highest-severity requests served first |
| HG-05 | U | Ineligible pairs | never chosen while a valid option exists |
| HG-06 | U | A request no unit can serve | left unassigned, no crash |
| HG-07 | P | Any input | no unit assigned twice |
| HG-08 | U | 1×1 matrix | trivial assignment |
| HG-09 | U | Empty input | empty result |
| HG-10 | U | Ties, run twice | same output both times |
| HG-11 | P | Random cases | Hungarian total ≤ greedy total |

## DS: Dispatch strategies (Phases 3–4)
| ID | Type | Case | Expected |
|---|---|---|---|
| DS-01 | U | FIFO allocator | serves in order of arrival |
| DS-02 | U | Priority allocator | critical before low, whatever the arrival order |
| DS-03 | U | Unit type matching | fire → engine, medical → ambulance, crime → police |
| DS-04 | U | Busy units | never assigned |
| DS-05 | U | Fire needing engine + ambulance | both assigned |
| DS-06 | I | Unit finishes a job and returns | available again |
| DS-07 | I | Whole simulation | no unit ever on two incidents at once |
| DS-08 | I | No unit available | incident stays queued and is served later |
| DS-09 | U | Low-priority call waits past the threshold | escalated (aging) |
| DS-10 | I | Same scenario under every strategy V1–V6 | all run through the shared interface |

## EX: Explanation engine (Phase 4)
| ID | Type | Case | Expected |
|---|---|---|---|
| EX-01 | U | Normal dispatch | names chosen unit + ETA and runner-up + ETA |
| EX-02 | U | Hungarian skips the nearest unit | says it was reserved for a higher-priority incident |
| EX-03 | U | No unit available | explains why the incident is queued |
| EX-04 | U | ETA shown | matches the route cost, to 1 decimal place |

## SIM: Simulation engine (Phase 3)
| ID | Type | Case | Expected |
|---|---|---|---|
| SIM-01 | U | Events scheduled out of order | processed in time order |
| SIM-02 | U | Two events at the same time | deterministic tie-break by sequence |
| SIM-03 | I | Same seed + strategy, run twice | identical metrics |
| SIM-04 | P | Clock | never goes backwards |
| SIM-05 | I | Incident lifecycle | reported → dispatched → on scene → resolved; times increasing |
| SIM-06 | I | Unit lifecycle | available → en route → on scene → returning → available |
| SIM-07 | I | Road closed while a unit is en route | unit re-routes; arrives the same time or later |
| SIM-08 | I | Closure blocks the only route (hand-built graph) | incident flagged unreachable, no crash |
| SIM-09 | I | One large time step vs many small ones | same final state |
| SIM-10 | I | Pause and resume mid-run | same result as an uninterrupted run |
| SIM-11 | U | Response-time metric on a hand-built scenario | arrival − report time, exactly |
| SIM-12 | U | Congestion lookup by time (binary search) | correct band at boundaries |

## SCN: The six stress scenarios (Phases 4 and 9)
| ID | Type | Scenario | Pass criterion |
|---|---|---|---|
| SCN-01 | I | Single incident | correct unit, optimal route, explanation present |
| SCN-02 | I | Multiple simultaneous incidents | no unit assigned twice; Hungarian ≤ greedy cost |
| SCN-03 | I | Road closures | no unit drives through a closure; all arrive |
| SCN-04 | I | Resource shortage | critical incidents served first; all eventually resolved |
| SCN-05 | I | Large road network (5,000 nodes + real city) | finishes within the time budget set in Phase 9 |
| SCN-06 | I | Repeated events (10,000+) | no crash, deterministic, peak memory stays flat (tracemalloc) |

## CMD: Commands and undo/redo (Phase 5)
| ID | Type | Case | Expected |
|---|---|---|---|
| CMD-01 | U | Close a road, then undo | road open again; engine routes through it |
| CMD-02 | U | Undo, then redo | road closed again |
| CMD-03 | U | Add an incident, then undo before dispatch | incident removed from the queue |
| CMD-04 | U | Undo after the incident was dispatched | refused with a clear message; state unchanged |
| CMD-05 | U | New action after an undo | redo history cleared |

## KM: k-means pre-positioning (Phase 8)
| ID | Type | Case | Expected |
|---|---|---|---|
| KM-01 | U | Three obvious clusters | centroids found near the three centres |
| KM-02 | U | Same seed twice | identical centroids |
| KM-03 | U | k = 1 | centroid equals the mean |
| KM-04 | D | Small inputs vs brute-force best partition | same or near-equal cost (within tolerance) |
| KM-05 | U | A cluster becomes empty | handled (re-seeded); no crash |
| KM-06 | U | Centroids snapped to road nodes | every standby point is a valid, reachable node |

## OSM: Real-city mode (Phase 8)
| ID | Type | Case | Expected |
|---|---|---|---|
| OSM-01 | U | Load bundled `src/nexus/data/lahore.json` | node and edge counts match the file |
| OSM-02 | P | Real-city connectivity | only the largest strongly connected part is kept; every station reaches every node |
| OSM-03 | U | Coordinates projected to metres | edge lengths within 1% of the OSM values |
| OSM-04 | U | Missing or corrupt city file | `ScenarioError` with a friendly message; synthetic city still works |
| OSM-05 | I | Full scenario on the real city | runs end to end |

## DB: Persistence and analytics (Phase 7)
| ID | Type | Case | Expected |
|---|---|---|---|
| DB-01 | U | Fresh database | schema created |
| DB-02 | U | Save a run, load it back | equal to the original |
| DB-03 | D | SQL average response by incident type | matches the Python calculation |
| DB-04 | U | SQL-injection text in an incident note | stored literally (parameterised queries) |
| DB-05 | U | Write fails partway through | transaction rolled back; no half-saved run |

## BS: Binary search / replay (Phase 7)
| ID | Type | Case | Expected |
|---|---|---|---|
| BS-01 | U | Exact timestamp | correct index |
| BS-02 | U | Time between two events | correct insertion point |
| BS-03 | U | Empty list | returns 0 |
| BS-04 | D | Random sorted lists vs `bisect` | same results |

## HEAT: Heat-map (Phase 7)
| ID | Type | Case | Expected |
|---|---|---|---|
| HEAT-01 | U | Density grid | totals the incident count (within tolerance) |
| HEAT-02 | U | No incidents | all-zero grid, no error |
| HEAT-03 | U | One incident | peak in the cell containing it |

## REP: After-action report and CSV export (Phase 7)
| ID | Type | Case | Expected |
|---|---|---|---|
| REP-01 | U | Export HTML report for a finished run | contains the KPIs, the incident table and the strategy name |
| REP-02 | U | Export CSV | columns and row count correct |
| REP-03 | U | Destination folder not writable | friendly error; app keeps running |

## VAL: Input validation (Phases 5–7)
| ID | Type | Case | Expected |
|---|---|---|---|
| VAL-01 | U | Simulation speed out of range | rejected with a message |
| VAL-02 | U | Scenario file missing fields | error naming the field |
| VAL-03 | U | Non-integer seed | rejected |
| VAL-04 | U | Manual incident placed off the road network | snapped to the nearest node |

## ERR: Logging and error handling (Phases 0 and 9)
| ID | Type | Case | Expected |
|---|---|---|---|
| ERR-01 | U | Logging set-up | log file created; rotates at the size limit |
| ERR-02 | U | Unexpected exception in a slot | logged with a traceback; friendly dialog; app keeps running |
| ERR-03 | U | Every custom exception | subclass of `NexusError`, with a user-readable message |
| ERR-04 | U | Log content | counts and IDs only, never full data dumps |
| ERR-05 | U | Debug vs info log levels | debug lines hidden at INFO |

## GUI: Interface (Phases 5–6)
| ID | Type | Case | Expected |
|---|---|---|---|
| GUI-01 | G | Launch | main window, correct title, all four tabs |
| GUI-02 | G | Start / pause | status changes to ACTIVE / PAUSED; clock stops and starts |
| GUI-03 | G | KPI bar during a run | values equal the engine's metrics |
| GUI-04 | G | Click a road | closure signal sent; engine updated; road drawn as closed |
| GUI-05 | G | Add a manual incident | appears in the priority queue panel |
| GUI-06 | G | Select an incident | explanation panel shows its decision |
| GUI-07 | G | Undo / redo buttons | enabled and disabled correctly; state reverts |
| GUI-08 | G | Lab: Next step | explored-node count goes up by one step |
| GUI-09 | G | Lab: toggle obstacles, then Complete search | path avoids the obstacles; cost and nodes shown |
| GUI-10 | G | Lab: benchmark running | runs in a worker thread; UI keeps responding |
| GUI-11 | G | Replay slider | map state matches the chosen time |
| GUI-12 | G | Close the window mid-simulation | timers and threads stop cleanly |

## ACC: Acceptance (Phase 9)
| ID | Type | Case | Expected |
|---|---|---|---|
| ACC-01 | A | Run `NEXUS.exe` on a Windows PC without Python | launches; runs both city types |
| ACC-02 | A | `run_nexus.bat` from source | launches |
| ACC-03 | A | All 6 scenarios from the UI | no errors; KPIs shown |
| ACC-04 | A | `ruff check` and `mypy` | 0 warnings, 0 errors |
| ACC-05 | A | Coverage report | ≥ 90% on core packages |
| ACC-06 | A | No network during a run (firewall blocked) | app works fully offline |

---

## Performance experiments (evidence, not pass/fail)
Each one writes `benchmarks/results/E*.csv` and a chart.

| ID | Question | Method |
|---|---|---|
| E1 | BFS vs Dijkstra vs A* | time, nodes explored, path cost, peak memory; graphs of 100 → 5,000 nodes + real city; 20 runs each |
| E2 | Heap vs sorted list for the queue | push/pop time and memory, n = 10 → 100,000 |
| E3 | V1 → V6 dispatch performance | 30 seeds × 6 scenarios; mean, P95, critical, low-priority wait |
| E4 | Hungarian scaling, ours vs SciPy | runtime vs n |
| E5 | Profiling-driven optimisation | before/after timing of the hot spot cProfile finds |
| E6 | Aging threshold vs starvation | low-priority wait vs critical response |
| E7 | k-means pre-positioning | response time with/without; effect of k |

Rules: fixed seeds; record the computer's specs and Python version; report the median and spread, not single runs.
