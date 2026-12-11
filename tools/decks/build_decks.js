// Builds Presentation 1 (paradigms) and Presentation 2 (debugging & the IDE)
// into deliverables/. Run: node tools/decks/build_decks.js
// Figures come from deliverables/figures (tools/make_figures.py + app screenshots).
"use strict";
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

// The theme colours are written by an external helper (PPTX_SKILL_DIR). Without it the
// decks still build, but scheme colours fall back to Office's default palette.
const SKILL = process.env.PPTX_SKILL_DIR;
const applyTheme = SKILL
  ? require(path.join(SKILL, "scripts", "apply_theme.js")).applyTheme
  : async () => console.warn("PPTX_SKILL_DIR not set: theme colours not applied");

const ROOT = path.resolve(__dirname, "..", "..");
const FIG = (name) => path.join(ROOT, "deliverables", "figures", name);
const OUT = path.join(ROOT, "deliverables");

const THEME = {
  name: "NEXUS",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1D232A", lt1: "FFFFFF", dk2: "0E1217", lt2: "F2F4F7",
    accent1: "E5484D", accent2: "2F7FD0", accent3: "1FA37A", accent4: "D98A00",
    accent5: "5B6672", accent6: "8B97A6", hlink: "2F7FD0", folHlink: "6A4CE2",
  },
};
const HEX = THEME.colors;
const W = 13.333;

function setup(title) {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.title = title;
  pres.author = "NEXUS project";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  pres.defineSlideMaster({
    title: "DARK_TITLE",
    background: { color: HEX.dk2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 6.0, h: 2.0,
        fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 },
        text: "Title" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.2, w: 6.0, h: 1.3,
        fontSize: 18, color: "A9B6C4", valign: "top", align: "left", margin: 0 }, text: "Subtitle" } },
      { ellipse: { x: 0.8, y: 1.55, w: 0.22, h: 0.22, fill: { color: C.accent1 },
        line: { color: C.accent1, width: 0 } } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: HEX.lt1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { ellipse: { x: 0.6, y: 0.62, w: 0.18, h: 0.18, fill: { color: C.accent1 },
        line: { color: C.accent1, width: 0 } } },
      { placeholder: { options: { name: "title", type: "title", x: 0.95, y: 0.35, w: 11.8,
        h: 0.75, fontSize: 30, bold: true, color: C.text1, valign: "middle", align: "left", margin: 0 },
        text: "Title" } },
      { text: { text: "NEXUS · Unit 1 Programming", options: { x: 0.6, y: 7.0, w: 5, h: 0.3,
        fontSize: 10, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: HEX.accent5,
      align: "right" },
  });
  pres.defineSlideMaster({
    title: "DARK_CONTENT",
    background: { color: HEX.dk2 },
    objects: [
      { ellipse: { x: 0.6, y: 0.62, w: 0.18, h: 0.18, fill: { color: C.accent1 },
        line: { color: C.accent1, width: 0 } } },
      { placeholder: { options: { name: "title", type: "title", x: 0.95, y: 0.35, w: 11.8,
        h: 0.75, fontSize: 30, bold: true, color: C.background1, valign: "middle", align: "left", margin: 0 },
        text: "Title" } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: "A9B6C4",
      align: "right" },
  });
  return { pres, C };
}

// ------------------------------------------------------------------ building blocks
function text(slide, str, opts) {
  slide.addText(str, Object.assign({ isTextBox: true, margin: 0, fontSize: 15, valign: "top" },
    opts));
}

function bullets(slide, items, opts) {
  const runs = items.map((item, i) => {
    const t = typeof item === "string" ? { text: item } : item;
    return { text: t.text, options: Object.assign({ bullet: true, breakLine: i < items.length - 1,
      paraSpaceAfter: 8 }, t.options || {}) };
  });
  slide.addText(runs, Object.assign({ isTextBox: true, margin: 0, fontSize: 15, valign: "top" },
    opts));
}

function card(slide, C, x, y, w, h, title, body, opts = {}) {
  slide.addShape("roundRect", { x, y, w, h, rectRadius: 0.08,
    fill: { color: opts.fill || C.background2 }, line: { color: opts.fill || C.background2 },
    objectName: `card ${title}` });
  if (opts.tag) {
    slide.addShape("roundRect", { x: x + 0.25, y: y + 0.25, w: 1.6, h: 0.32, rectRadius: 0.16,
      fill: { color: opts.tagColor || C.accent2 }, line: { color: opts.tagColor || C.accent2 } });
    text(slide, opts.tag, { x: x + 0.25, y: y + 0.25, w: 1.6, h: 0.32, fontSize: 11, bold: true,
      color: C.background1, align: "center", valign: "middle" });
  }
  const top = opts.tag ? y + 0.72 : y + 0.25;
  text(slide, title, { x: x + 0.25, y: top, w: w - 0.5, h: 0.4, fontSize: 17, bold: true,
    color: C.text1 });
  text(slide, body, { x: x + 0.25, y: top + 0.45, w: w - 0.5, h: h - (top - y) - 0.6,
    fontSize: opts.bodySize || 13.5, color: C.text1 });
}

function code(slide, C, x, y, w, h, source, caption) {
  slide.addShape("roundRect", { x, y, w, h, rectRadius: 0.06, fill: { color: C.text2 },
    line: { color: C.text2 }, objectName: "code panel" });
  text(slide, source, { x: x + 0.25, y: y + 0.2, w: w - 0.5, h: h - 0.4, fontFace: "Consolas",
    fontSize: 12, color: "E6EDF3", lineSpacingMultiple: 1.05 });
  if (caption) {
    text(slide, caption, { x, y: y + h + 0.08, w, h: 0.3, fontSize: 11, color: C.accent5,
      italic: true });
  }
}

function image(slide, C, file, x, y, w, h, opts = {}) {
  if (opts.frame) {
    slide.addShape("roundRect", { x: x - 0.08, y: y - 0.08, w: w + 0.16, h: h + 0.16,
      rectRadius: 0.06, fill: { color: C.text2 }, line: { color: C.text2 } });
  }
  slide.addImage({ path: FIG(file), x, y, w, h, sizing: { type: "contain", w, h },
    altText: opts.alt || file });
}

function stat(slide, C, x, y, w, value, label, color) {
  text(slide, value, { x, y, w, h: 0.95, fontSize: 54, bold: true, color: color || C.accent1,
    valign: "bottom" });
  text(slide, label, { x, y: y + 1.0, w, h: 0.55, fontSize: 14, color: C.accent5 });
}

function steps(slide, C, x, y, items, opts = {}) {
  const gap = opts.gap || 2.05;
  items.forEach((item, i) => {
    const cx = x + i * gap;
    slide.addShape("ellipse", { x: cx, y, w: 0.62, h: 0.62, fill: { color: item.color || C.accent2 },
      line: { color: item.color || C.accent2 } });
    text(slide, String(i + 1), { x: cx, y, w: 0.62, h: 0.62, fontSize: 18, bold: true,
      color: C.background1, align: "center", valign: "middle" });
    if (i < items.length - 1) {
      slide.addShape("line", { x: cx + 0.72, y: y + 0.31, w: gap - 0.82, h: 0,
        line: { color: HEX.accent6, width: 1.5, endArrowType: "triangle" } });
    }
    if (item.tag) {
      text(slide, item.tag, { x: cx - 0.2, y: y + 0.75, w: gap - 0.15, h: 0.3, fontSize: 11,
        bold: true, color: item.color || C.accent2 });
    }
    text(slide, item.title, { x: cx - 0.2, y: y + 1.05, w: gap - 0.15, h: 0.65, fontSize: 14,
      bold: true, color: C.text1 });
    text(slide, item.body, { x: cx - 0.2, y: y + 1.7, w: gap - 0.15, h: 1.6, fontSize: 12.5,
      color: C.text1 });
  });
}

function placeholderShot(slide, C, x, y, w, h, label) {
  slide.addShape("roundRect", { x, y, w, h, rectRadius: 0.06, fill: { color: C.background2 },
    line: { color: HEX.accent6, width: 1.25, dashType: "dash" }, objectName: `insert ${label}` });
  text(slide, label, { x: x + 0.3, y: y + h / 2 - 0.45, w: w - 0.6, h: 0.9, fontSize: 13,
    color: C.accent5, align: "center", valign: "middle" });
}

function addSlide(pres, master, section, title) {
  const slide = pres.addSlide({ masterName: master, sectionTitle: section });
  if (title) slide.addText(title, { placeholder: "title" });
  return slide;
}

const REFS_COMMON = [
  "Gamma, E., Helm, R., Johnson, R. and Vlissides, J. (1994) Design Patterns: Elements of Reusable Object-Oriented Software. Reading, MA: Addison-Wesley.",
  "Hart, P.E., Nilsson, N.J. and Raphael, B. (1968) 'A formal basis for the heuristic determination of minimum cost paths', IEEE Transactions on Systems Science and Cybernetics, 4(2), pp. 100–107.",
  "Kuhn, H.W. (1955) 'The Hungarian method for the assignment problem', Naval Research Logistics Quarterly, 2(1–2), pp. 83–97.",
  "Dijkstra, E.W. (1959) 'A note on two problems in connexion with graphs', Numerische Mathematik, 1, pp. 269–271.",
];

// ================================================================== Presentation 1
async function deck1() {
  const { pres, C } = setup("NEXUS: programming paradigms");
  const S = { intro: "Introduction", par: "Paradigms in NEXUS", eval: "Evaluation" };

  pres.addSection({ title: S.intro });
  let s = addSlide(pres, "DARK_TITLE", S.intro);
  s.addText("NEXUS: programming paradigms in an emergency dispatch simulator", { placeholder: "title" });
  s.addText("Unit 1 Programming · Presentation 1\n[Your name] · [Student ID]", { placeholder: "body" });
  image(s, C, "app_command_centre.png", 7.3, 1.6, 5.4, 4.3, { alt: "NEXUS command centre on the Lahore map" });
  s.addNotes("Good morning. My project is NEXUS, a desktop command centre that simulates emergencies across a city and decides which ambulance, fire engine or police unit to send, by which route, and why. In this presentation I will show how three programming paradigms, procedural, object-oriented and event-driven, are used in the real source code, how they work together, and where each one helped or caused problems. (20 seconds)");

  s = addSlide(pres, "CONTENT", S.intro, "The problem: the right unit, by the right road, now");
  bullets(s, [
    "Emergencies happen at the same time in different parts of a city, and units are limited",
    "Sending the nearest unit is not always best: a critical call may need it more",
    "Roads close and traffic changes during the day, so routes must be recalculated",
    { text: "Objective: build a simulator that dispatches, routes and explains every decision, and compare six versions of the dispatch algorithm on identical incidents", options: { bold: true } },
  ], { x: 0.95, y: 1.55, w: 6.6, h: 4.8, fontSize: 17 });
  stat(s, C, 8.4, 1.4, 4.2, "6", "dispatch algorithm versions, each measured", C.accent1);
  stat(s, C, 8.4, 3.1, 4.2, "2,451", "junctions of real Lahore roads (OpenStreetMap)", C.accent2);
  stat(s, C, 8.4, 4.8, 4.2, "967", "automated tests passing", C.accent3);
  s.addNotes("The problem is a real one for services such as Rescue 1122. Several incidents happen at once, units are limited, and the nearest unit is not always the right choice. My objective was a simulator that dispatches, routes and explains every decision, and that lets me compare six versions of the dispatch algorithm fairly, on exactly the same incidents. It runs on a generated city or on 2,451 junctions of real Lahore roads from OpenStreetMap, and 967 automated tests check it. (35 seconds)");

  s = addSlide(pres, "CONTENT", S.intro, "The system running");
  image(s, C, "app_command_centre.png", 0.95, 1.45, 8.2, 4.95, { frame: true, alt: "Command centre screenshot" });
  const callouts = [
    ["Live map", "Units move along their routes on real Lahore roads; incidents are coloured by severity"],
    ["Priority queue", "Waiting incidents ranked by severity and waiting time"],
    ["Decision explanation", "Why this unit, its ETA, and which unit came second"],
    ["Interaction", "Close roads or report incidents with a click; undo and redo"],
  ];
  callouts.forEach(([t, b], i) => {
    const y = 1.45 + i * 1.27;
    s.addShape("ellipse", { x: 9.55, y, w: 0.42, h: 0.42, fill: { color: C.accent1 }, line: { color: C.accent1 } });
    text(s, String(i + 1), { x: 9.55, y, w: 0.42, h: 0.42, fontSize: 14, bold: true, color: C.background1, align: "center", valign: "middle" });
    text(s, t, { x: 10.15, y: y - 0.02, w: 2.7, h: 0.35, fontSize: 15, bold: true, color: C.text1 });
    text(s, b, { x: 10.15, y: y + 0.36, w: 2.7, h: 0.85, fontSize: 12.5, color: C.text1 });
  });
  s.addNotes("This is the command centre on the Lahore map. One: the live map, where units drive along real roads and incidents are coloured by severity. Two: the priority queue. Three: the decision explanation, which says in plain English why a unit was chosen, with its ETA and the runner-up. Four: I can close a road or report an incident by clicking, and undo it. Behind this screen there are three more tabs: an Algorithm Lab, a Replay tab and Analytics. I will run it live if time allows. (1 minute)");

  pres.addSection({ title: S.par });
  s = addSlide(pres, "CONTENT", S.par, "A paradigm is a way of organising a program");
  text(s, "A programming paradigm is a style of structuring code: what the basic building blocks are, and how control flows between them. Python supports several, so each part of NEXUS uses the one that fits.", { x: 0.95, y: 1.4, w: 11.6, h: 0.8, fontSize: 16, color: C.text1 });
  card(s, C, 0.95, 2.45, 3.75, 3.6, "Procedural", "Building block: the function.\nControl: top to bottom, with loops and conditions.\n\nIn NEXUS: route search, binary search, the Hungarian algorithm.", { tag: "FUNCTIONS", tagColor: C.accent2 });
  card(s, C, 4.85, 2.45, 3.75, 3.6, "Object-oriented", "Building block: the object (data + behaviour).\nControl: objects call each other's methods.\n\nIn NEXUS: the six dispatch strategies, units, incidents, undo commands.", { tag: "OBJECTS", tagColor: C.accent3 });
  card(s, C, 8.75, 2.45, 3.75, 3.6, "Event-driven", "Building block: the event and its handler.\nControl: the program waits and reacts.\n\nIn NEXUS: Qt signals in the interface, and the simulation's event queue.", { tag: "EVENTS", tagColor: C.accent4 });
  text(s, "Also used in support: functional style (pure functions, generators) and declarative code (SQL queries, the Qt stylesheet).", { x: 0.95, y: 6.25, w: 11.6, h: 0.45, fontSize: 13, italic: true, color: C.accent5 });
  s.addNotes("A paradigm is a way of organising a program: what the basic building blocks are and how control moves between them. Procedural code is built from functions and runs step by step. Object-oriented code is built from objects that hold data and behaviour together. Event-driven code waits for something to happen and then reacts. Python allows all three, so I chose per layer. I also used some functional and declarative style, which I will mention briefly. (30 seconds)");

  s = addSlide(pres, "CONTENT", S.par, "Procedural: the algorithms are plain functions");
  code(s, C, 0.95, 1.45, 6.9, 4.85,
    "def travel_times_to(network, goal, depart_s=0.0):\n" +
    "    \"\"\"Run Dijkstra backwards from goal.\"\"\"\n" +
    "    time = {goal: 0.0}\n" +
    "    next_hop = {}\n" +
    "    settled = set()\n" +
    "    heap = BinaryHeap()\n" +
    "    heap.push(goal, 0.0)\n" +
    "    factors = network.time_factors(depart_s)\n" +
    "    while heap:\n" +
    "        current, _ = heap.pop()\n" +
    "        settled.add(current)\n" +
    "        for prev, road in network.predecessors(current):\n" +
    "            if prev in settled:\n" +
    "                continue\n" +
    "            t = time[current] + road.free_flow_time_s \\\n" +
    "                * factors[road.road_class]\n" +
    "            if t < time.get(prev, inf):\n" +
    "                time[prev], next_hop[prev] = t, current\n" +
    "                heap.push(prev, t)\n" +
    "    return time, next_hop",
    "src/nexus/algorithms/routing.py (shortened)");
  [["Data in, result out", "The function reads the road network and returns travel times. It changes nothing outside itself."],
   ["Visible control flow", "A loop, a condition and an update: the same steps as the pseudocode in Report 1."],
   ["Easy to test", "Results are checked against the NetworkX library on 200 random graphs."],
  ].forEach(([t, b], i) => card(s, C, 8.2, 1.45 + i * 1.65, 4.55, 1.5, t, b, { bodySize: 14 }));
  s.addNotes("The algorithms are written procedurally. This function runs Dijkstra backwards from an incident, so one search gives every unit's travel time. Data goes in, a result comes out, and nothing else is changed. The control flow is visible: a loop, a condition, an update, matching the pseudocode in my report. Because it has no hidden state, I can test it against the NetworkX library on 200 random graphs. (45 seconds)");

  s = addSlide(pres, "CONTENT", S.par, "Object-oriented: six strategies behind one interface");
  image(s, C, "class_strategies.png", 0.95, 1.4, 7.3, 4.6, { alt: "Class diagram of the dispatch strategies" });
  const oop = [
    ["Encapsulation", "A Unit keeps its route and works out its own position (location_at)."],
    ["Inheritance", "V4 inherits V3's queue and loop; it only replaces how a travel time is estimated."],
    ["Polymorphism", "The engine calls strategy.allocate() without knowing which version it holds."],
    ["Design patterns", "Strategy (V1–V6 swap at run time) and Command (undoable road and incident actions)."],
  ];
  oop.forEach(([t, b], i) => card(s, C, 8.55, 1.4 + i * 1.33, 4.2, 1.2, t, b, { bodySize: 12.5 }));
  s.addNotes("The dispatch versions are object-oriented. DispatchStrategy is an abstract class, and each version is a subclass. Encapsulation: a unit stores its route and can work out where it is at any time. Inheritance: V4 reuses everything from V3 and only changes how travel time is estimated. Polymorphism: the engine just calls allocate, whichever version it holds. That is the Strategy pattern, so adding V6 needed one new subclass. Undo and redo use the Command pattern. (45 seconds)");

  s = addSlide(pres, "CONTENT", S.par, "Event-driven: two event loops, one program");
  code(s, C, 0.95, 1.45, 6.6, 2.1,
    "# map_view.py: a click becomes a signal\n" +
    "roadClicked = Signal(int, int)\n" +
    "self.roadClicked.emit(*road)\n\n" +
    "# main_window.py: the handler is connected once\n" +
    "centre.map.roadClicked.connect(c.toggle_road)", "Interface events: Qt signals and slots");
  code(s, C, 0.95, 4.1, 6.6, 2.35,
    "def _handle(self, event):\n" +
    "    handler = {\n" +
    "        EventKind.INCIDENT_REPORTED: self._on_incident_reported,\n" +
    "        EventKind.UNIT_ARRIVED: self._on_unit_arrived,\n" +
    "        EventKind.ROAD_CLOSED: self._on_road_closed,\n" +
    "    }[event.kind]\n" +
    "    handler(event)", "Simulation events: a time-ordered queue (binary heap)");
  card(s, C, 7.95, 1.45, 4.8, 2.4, "Interface", "Qt runs the event loop. The code only says what should happen when a click, timer tick or menu choice arrives. The map never changes the simulation itself; it only emits signals.");
  card(s, C, 7.95, 4.05, 4.8, 2.4, "Simulation", "Events (incident reported, unit arrived, road closed) wait in a priority queue ordered by time. The engine pops the next one and calls its handler. A sequence number keeps events at the same instant in a fixed order.");
  s.addNotes("NEXUS is event-driven twice. In the interface, Qt runs the event loop. A click on the map emits a signal, and the controller's handler is connected to it once. The map itself never changes the simulation. Inside the simulation there is a second event loop: incidents, arrivals and closures wait in a queue ordered by time, and the engine pops the next one and calls its handler. Events at the same instant are kept in a fixed order with a sequence number, which makes runs repeatable. (45 seconds)");

  s = addSlide(pres, "CONTENT", S.par, "Supporting styles: functional and declarative");
  const fx = [
    ["Pure functions", "live_frame(engine) -> Frame", "Turns the simulation state into drawing data without changing it. The live map and the replay share it, and it can be tested without a window."],
    ["Generators", "yield SearchStep(current, ...)", "Dijkstra and A* produce one step at a time. The Algorithm Lab animates them by calling next(), with no copy of the algorithm."],
    ["Declarative SQL", "SELECT type, AVG(arrival_s - reported_s)\nFROM incidents GROUP BY type", "States what result is needed; SQLite decides how to compute it."],
    ["Declarative styling", "QPushButton:disabled { color: #55606D; }", "The Qt stylesheet says what widgets look like; Qt works out how to paint them."],
  ];
  fx.forEach(([t, c, b], i) => {
    const x = 0.95 + (i % 2) * 6.0, y = 1.45 + Math.floor(i / 2) * 2.65;
    s.addShape("roundRect", { x, y, w: 5.75, h: 2.45, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2 } });
    text(s, t, { x: x + 0.25, y: y + 0.2, w: 5.25, h: 0.4, fontSize: 17, bold: true, color: C.text1 });
    text(s, c, { x: x + 0.25, y: y + 0.65, w: 5.25, h: 0.6, fontFace: "Consolas", fontSize: 11.5, color: C.accent2 });
    text(s, b, { x: x + 0.25, y: y + 1.3, w: 5.25, h: 1.05, fontSize: 13, color: C.text1 });
  });
  s.addNotes("Two supporting styles. Functional: live_frame is a pure function that turns the engine's state into drawing data, so the live view and the replay share it. The searches are generators that yield one step at a time, which is how the Algorithm Lab animates them without a second copy of the code. Declarative: the SQL says what result I want, and SQLite works out how. The stylesheet says what buttons look like, and Qt works out how to paint them. (30 seconds)");

  s = addSlide(pres, "CONTENT", S.par, "Architecture: each layer uses the paradigm that fits");
  image(s, C, "architecture.png", 0.95, 1.35, 7.6, 5.5, { alt: "Layered architecture diagram" });
  bullets(s, [
    { text: "Presentation is event-driven: Qt widgets, signals and command objects", options: {} },
    { text: "Simulation and dispatch are object-oriented: engine, strategies, entities", options: {} },
    { text: "Algorithms are procedural, with small classes where state belongs together (the heap)", options: {} },
    { text: "Rule: the core never imports Qt, and a test fails if it does, so the algorithms run without a GUI in tests and benchmarks", options: { bold: true } },
  ], { x: 8.85, y: 1.55, w: 3.9, h: 5.0, fontSize: 14.5 });
  s.addNotes("The architecture is layered. The presentation layer is event-driven, simulation and dispatch are object-oriented, and the algorithms are procedural. Each layer may only use the ones below it. One rule is enforced by a test: the core never imports Qt. That is why I can run the algorithms in tests and benchmarks with no window at all. (40 seconds)");

  s = addSlide(pres, "CONTENT", S.par, "One road closure, traced through every paradigm");
  steps(s, C, 0.95, 2.0, [
    { tag: "EVENT-DRIVEN", title: "Click on a road", body: "The map emits roadClicked(u, v); the controller's slot receives it.", color: C.accent4 },
    { tag: "OBJECT-ORIENTED", title: "Command object", body: "ToggleRoadCommand goes on the undo stack, so the action can be undone.", color: C.accent3 },
    { tag: "EVENT-DRIVEN", title: "Engine reacts", body: "The road is closed; units whose route used it are re-routed.", color: C.accent4 },
    { tag: "OBJECT-ORIENTED", title: "Strategy decides", body: "strategy.allocate() runs for waiting calls: polymorphism picks V1–V6.", color: C.accent3 },
    { tag: "PROCEDURAL", title: "Route search", body: "astar() or travel_times_to() finds new routes on open roads only.", color: C.accent2 },
    { tag: "FUNCTIONAL", title: "Redraw", body: "live_frame() builds the next picture; the map draws it on the next tick.", color: C.accent5 },
  ], { gap: 1.98 });
  text(s, "No single paradigm could do all six steps well: the boundaries between them are where the design is clearest.", { x: 0.95, y: 5.6, w: 11.6, h: 0.6, fontSize: 15, italic: true, color: C.accent5 });
  s.addNotes("Here is one action traced through the paradigms. I click a road: that is an event, and a Qt signal carries it to the controller. The controller wraps it in a command object so it can be undone. The engine reacts, closes the road and re-routes any unit that was using it. Waiting calls go to the strategy object, where polymorphism decides which version runs. The route search itself is a procedural function. Finally a pure function builds the next frame and the map redraws. Each paradigm does the part it is good at. (50 seconds)");

  pres.addSection({ title: S.eval });
  s = addSlide(pres, "CONTENT", S.eval, "Side by side: how the three paradigms differ");
  const rows = [
    ["", "Procedural", "Object-oriented", "Event-driven"],
    ["Organised around", "Functions and data passed between them", "Objects joining data with behaviour", "Events and the handlers that react to them"],
    ["State", "Passed in and returned", "Kept inside objects", "Held by the framework and handlers"],
    ["Control flow", "Explicit, top to bottom", "Method calls between objects", "Inverted: the loop calls your code"],
    ["Reuse by", "Calling functions", "Inheritance, composition, interfaces", "Connecting more handlers"],
    ["Testing in NEXUS", "Direct: 200 random graphs vs NetworkX", "Through the interface: same scenario, six strategies", "Off-screen with pytest-qt; signals waited on"],
    ["Used for", "Search, assignment, clustering", "Strategies, entities, commands", "GUI, timers, simulation events"],
  ];
  s.addTable(rows.map((r, i) => r.map((cell, j) => ({ text: cell, options: {
    bold: i === 0 || j === 0, color: i === 0 ? HEX.lt1 : HEX.dk1,
    fill: { color: i === 0 ? HEX.dk2 : (i % 2 ? HEX.lt2 : HEX.lt1) }, fontSize: 13,
    valign: "middle", margin: 0.08 } }))), { x: 0.95, y: 1.45, w: 11.8, colW: [2.2, 3.2, 3.2, 3.2],
    rowH: 0.62, border: { type: "none" } });
  s.addNotes("This table compares the three. Procedural code organises around functions and passes state in and out, so it is the easiest to test directly. Object-oriented code keeps state inside objects and reuses behaviour through inheritance and interfaces; I test it by running the same scenario through all six strategies. Event-driven code inverts control: the framework's loop calls my code, which makes it responsive but harder to trace, and I test it off-screen with pytest-qt. (50 seconds)");

  s = addSlide(pres, "CONTENT", S.eval, "Critical evaluation: what each paradigm cost and gave");
  card(s, C, 0.95, 1.45, 3.8, 4.9, "Procedural", "+ Fast and simple to verify; the differential tests found no routing errors.\n\n+ Algorithms can be timed in isolation (experiments E1, E2, E4).\n\n− Functions with many parameters; state that belongs together is easy to pass inconsistently, so the heap became a small class.", { tag: "FUNCTIONS", tagColor: C.accent2, bodySize: 13 });
  card(s, C, 4.9, 1.45, 3.8, 4.9, "Object-oriented", "+ Strategy pattern: V6 was one subclass, and every version runs on identical incidents.\n\n+ Command pattern made undo/redo almost free.\n\n− Inheritance can surprise: our reset() silently overrode Qt's own reset() and crashed the app (defect D-004).", { tag: "OBJECTS", tagColor: C.accent3, bodySize: 13 });
  card(s, C, 8.85, 1.45, 3.9, 4.9, "Event-driven", "+ The interface stays responsive; benchmarks run on a worker thread.\n\n+ The simulation can jump straight to the next event instead of ticking every second.\n\n− Harder to follow: the order of handlers is not visible in the code, and events at the same time needed a tie-breaker.", { tag: "EVENTS", tagColor: C.accent4, bodySize: 13 });
  s.addNotes("Evaluating them honestly. Procedural code was the easiest to verify, and I could time each algorithm on its own, but long parameter lists were a weakness, so the heap became a small class. Object-oriented design paid off most: V6 was a single subclass, and undo came almost free from the Command pattern. But inheritance bit me once: my reset method overrode Qt's own reset and crashed the program, which is defect D-004. Event-driven design keeps the interface responsive and the simulation efficient, but the flow is harder to follow, and events at the same moment needed a tie-breaker. (1 minute)");

  s = addSlide(pres, "DARK_CONTENT", S.eval, "Findings");
  const finds = [
    ["Fit, not fashion", "Each layer uses the paradigm that suits it: events at the edges, objects in the middle, functions at the core."],
    ["Boundaries matter", "Clear rules between layers (the core never imports Qt) made testing and benchmarking possible."],
    ["Measured, not assumed", "Because strategies share one interface, six algorithm versions were compared on identical incidents."],
  ];
  finds.forEach(([t, b], i) => {
    const x = 0.95 + i * 4.0;
    text(s, t, { x, y: 2.5, w: 3.6, h: 0.6, fontSize: 24, bold: true, color: C.background1 });
    text(s, b, { x, y: 3.25, w: 3.6, h: 2.0, fontSize: 16, color: "C9D3DD" });
  });
  text(s, "Next: Report 1 explains the algorithms in detail; Presentation 2 covers how they were debugged.", { x: 0.95, y: 5.6, w: 11.5, h: 0.5, fontSize: 15, italic: true, color: "A9B6C4" });
  s.addNotes("To finish: NEXUS uses each paradigm where it fits, events at the edges, objects in the middle and functions at the core. The boundaries between them, enforced by tests, are what made the system testable. And because every strategy shares one interface, I could measure six versions against each other instead of assuming one was better. Thank you; I am happy to take questions. (50 seconds)");

  s = addSlide(pres, "CONTENT", S.eval, "References");
  bullets(s, [
    ...REFS_COMMON,
    "Python Software Foundation (2024) Python 3 documentation: functional programming HOWTO. Available at: https://docs.python.org/3/howto/functional.html (Accessed: 11 December 2026).",
    "Qt Company (2024) Qt for Python: signals and slots. Available at: https://doc.qt.io/qtforpython-6/tutorials/basictutorial/signals_and_slots.html (Accessed: 11 December 2026).",
    "Sommerville, I. (2016) Software Engineering. 10th edn. Harlow: Pearson.",
    "Van Roy, P. and Haridi, S. (2004) Concepts, Techniques, and Models of Computer Programming. Cambridge, MA: MIT Press.",
    "OpenStreetMap contributors (2026) Lahore road data, available under the Open Database Licence. Available at: https://www.openstreetmap.org/copyright (Accessed: 11 December 2026).",
  ].map((r) => ({ text: r, options: { bullet: false } })), { x: 0.95, y: 1.4, w: 11.8, h: 5.4, fontSize: 12.5, paraSpaceAfter: 6 });
  s.addNotes("These are the sources I used for the paradigms, the design patterns and the algorithms, in Harvard style. (Leave on screen during questions.)");

  const file = path.join(OUT, "Presentation1_Programming_Paradigms.pptx");
  await pres.writeFile({ fileName: file });
  await applyTheme(file, THEME);
  return file;
}

// ================================================================== Presentation 2
async function deck2() {
  const { pres, C } = setup("NEXUS: debugging and the IDE");
  const S = { intro: "Introduction", tools: "IDE debugging", cases: "Real defects", quality: "Quality" };

  pres.addSection({ title: S.intro });
  let s = addSlide(pres, "DARK_TITLE", S.intro);
  s.addText("Debugging NEXUS: process, IDE tools and real defects", { placeholder: "title" });
  s.addText("Unit 1 Programming · Presentation 2\n[Your name] · [Student ID]", { placeholder: "body" });
  image(s, C, "app_lab.png", 7.3, 1.6, 5.4, 4.3, { alt: "Algorithm Lab screenshot" });
  s.addNotes("This presentation is about debugging: the process I followed, how the IDE supports it and how it works underneath, and four real defects from my project's defect log, with how each was found and fixed. (20 seconds)");

  s = addSlide(pres, "CONTENT", S.intro, "The IDE: Visual Studio Code, configured for this project");
  bullets(s, [
    "Python and Python Debugger (debugpy) extensions; the project's .venv selected as interpreter",
    "launch.json: three ready configurations (run the app, debug one scenario without the GUI, debug the current test file)",
    "Testing view runs all 967 pytest tests; Ruff flags style problems as you type; Git built in",
    { text: "Why VS Code: free, light, strong Python debugging, and the same tools a team would use", options: { bold: true } },
  ], { x: 0.95, y: 1.5, w: 6.2, h: 4.8, fontSize: 16 });
  code(s, C, 7.5, 1.5, 5.25, 3.6,
    "{\n  \"name\": \"NEXUS: debug one dispatch\n           scenario (no GUI)\",\n  \"type\": \"debugpy\",\n  \"request\": \"launch\",\n  \"program\": \"${workspaceFolder}/\n              tools/debug_scenario.py\",\n  \"env\": {\"PYTHONPATH\": \"src\"},\n  \"justMyCode\": true\n}", ".vscode/launch.json (one of three configurations)");
  s.addNotes("I used Visual Studio Code with the Python and Python Debugger extensions. The project's virtual environment is the interpreter. In launch.json I set up three configurations: one runs the app, one runs a dispatch scenario without the interface, which is the easiest target for the debugger, and one debugs whichever test file is open. The Testing view runs all the tests, Ruff underlines style problems as I type, and Git is built in. (35 seconds)");

  s = addSlide(pres, "CONTENT", S.intro, "Three kinds of error, all met in this project");
  card(s, C, 0.95, 1.45, 3.8, 4.6, "Syntax errors", "The code cannot be parsed. Caught at once by the editor and by Ruff before the program runs.\n\nExample: a missing bracket while editing; underlined in red before saving.", { tag: "PARSE TIME", tagColor: C.accent5 });
  card(s, C, 4.9, 1.45, 3.8, 4.6, "Runtime errors", "The program stops with an exception.\n\nExample (D-004): the first launch crashed with RecursionError. Our ActivityFeed.reset() overrode Qt's own reset(), which clear() calls, so each call triggered the next.", { tag: "EXCEPTION", tagColor: C.accent1 });
  card(s, C, 8.85, 1.45, 3.9, 4.6, "Logic errors", "The program runs but gives wrong answers: the hardest kind.\n\nExample (D-002): V5, the 'optimal' dispatcher, gave a worse mean response than V4. Nothing crashed; only measurement showed it.", { tag: "WRONG RESULT", tagColor: C.accent4 });
  s.addNotes("There are three kinds of error. Syntax errors stop the code being parsed; the editor and Ruff catch them immediately. Runtime errors stop the program with an exception; my first launch crashed with a recursion error, which I will come back to. Logic errors are the hardest: the program runs but the answer is wrong. My V5 dispatcher, which is supposed to be optimal, was at first worse than V4, and nothing crashed. Only measuring it showed the problem. (35 seconds)");

  s = addSlide(pres, "CONTENT", S.intro, "A systematic method instead of guessing");
  steps(s, C, 0.95, 2.0, [
    { title: "Reproduce", body: "Find the scenario and seed that show the problem every time.", color: C.accent1 },
    { title: "Isolate", body: "Shrink it: one scenario, one incident, one function.", color: C.accent4 },
    { title: "Inspect", body: "Breakpoints, watches and traces: find where reality differs from expectation.", color: C.accent2 },
    { title: "Fix the cause", body: "Change the cause, not the symptom; one change at a time.", color: C.accent3 },
    { title: "Regression test", body: "Write a test that fails before the fix and passes after, so it never returns.", color: C.accent5 },
  ], { gap: 2.4 });
  text(s, "Fixed seeds make every run repeatable, which is what makes step 1 possible in a simulation full of random incidents.", { x: 0.95, y: 5.4, w: 11.6, h: 0.6, fontSize: 15, italic: true, color: C.accent5 });
  s.addNotes("I followed the same five steps every time. Reproduce: find a scenario and seed that show the problem every time. Because every random choice in NEXUS comes from a seed, runs are repeatable. Isolate: shrink it to one scenario or one function. Inspect with the debugger. Fix the cause, not the symptom. And finally write a regression test that fails before the fix and passes after, so the bug cannot come back unnoticed. (40 seconds)");

  pres.addSection({ title: S.tools });
  s = addSlide(pres, "CONTENT", S.tools, "Breakpoints: stop exactly where it matters");
  placeholderShot(s, C, 0.95, 1.45, 7.2, 4.9, "Insert screenshot D1: breakpoint in HungarianDispatch.allocate with the Variables panel\n(steps in docs/DEBUG_SCREENSHOT_SCRIPT.md)");
  const bp = [
    ["Line breakpoint", "Pause before a line runs: used on the cost-matrix line of the V5 dispatcher."],
    ["Conditional", "Pause only when an expression is true, e.g. request.severity.name == \"CRITICAL\"."],
    ["Logpoint", "Print a message without editing code: 'send {unit} to {incident}' on every dispatch."],
    ["Exception", "Pause where an exception is raised, even if something later catches it."],
  ];
  bp.forEach(([t, b], i) => card(s, C, 8.45, 1.45 + i * 1.25, 4.3, 1.12, t, b, { bodySize: 12.5 }));
  s.addNotes("Breakpoints pause the program at a chosen line. A conditional breakpoint pauses only when an expression is true, which is essential in a simulation that dispatches hundreds of times: I can stop only for critical calls. A logpoint prints a message without editing the code. An exception breakpoint stops where an error is raised. The screenshot shows a breakpoint in the V5 dispatcher with the variables panel. (40 seconds)");

  s = addSlide(pres, "CONTENT", S.tools, "Stepping and the call stack: how did we get here?");
  placeholderShot(s, C, 0.95, 1.45, 7.2, 4.9, "Insert screenshot D3: Call Stack panel inside solve_with_unserved\n(after Step Into from allocate)");
  bullets(s, [
    { text: "Step Over (F10): run the line, stay in this function" },
    { text: "Step Into (F11): follow the call, here into the Hungarian algorithm" },
    { text: "Step Out (Shift+F11): finish this function, return to the caller" },
    { text: "The call stack shows the chain: main → run_until → _dispatch → allocate → solve_with_unserved", options: { bold: true } },
    { text: "Clicking a frame shows that function's variables at that moment" },
  ], { x: 8.45, y: 1.55, w: 4.3, h: 4.8, fontSize: 14.5 });
  s.addNotes("Stepping lets me move one line at a time. Step Over runs a line, Step Into follows a call, here into the Hungarian algorithm, and Step Out returns to the caller. The call stack shows how execution got here: from main, through the engine's dispatch, into the strategy, into the solver. Clicking a frame shows that function's variables as they were. (40 seconds)");

  s = addSlide(pres, "CONTENT", S.tools, "Inspecting state: variables, watches and the debug console");
  placeholderShot(s, C, 0.95, 1.45, 5.75, 4.9, "Insert screenshot D2: Watch panel\nlen(pending), severities, unit ids");
  placeholderShot(s, C, 6.95, 1.45, 5.8, 4.9, "Insert screenshot D6: Debug Console\nevaluating a unit's ETA in minutes");
  s.addNotes("While paused I can look at any variable, add watch expressions such as the number of pending requests or their severities, and type Python in the debug console. Here I asked the console for one unit's travel time to an incident, in minutes, using the same routing function the program uses. That is how I checked by hand that an ETA in the explanation panel was right. (40 seconds)");

  s = addSlide(pres, "CONTENT", S.tools, "How the IDE does it: the Debug Adapter Protocol");
  const boxes = [
    ["VS Code", "Editor, breakpoints, panels", C.accent2],
    ["Debug Adapter Protocol", "JSON messages: setBreakpoints, stopped, stackTrace, variables, evaluate", C.accent5],
    ["debugpy", "Python's debug adapter, running inside the program", C.accent3],
    ["CPython", "sys.monitoring (PEP 669) or sys.settrace calls back on lines, calls and exceptions", C.accent4],
  ];
  boxes.forEach(([t, b, col], i) => {
    const x = 0.95 + i * 3.0;
    s.addShape("roundRect", { x, y: 1.7, w: 2.7, h: 2.3, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: col, width: 1.5 } });
    text(s, t, { x: x + 0.2, y: 1.9, w: 2.3, h: 0.7, fontSize: 16, bold: true, color: C.text1 });
    text(s, b, { x: x + 0.2, y: 2.65, w: 2.3, h: 1.3, fontSize: 12.5, color: C.text1 });
    if (i < boxes.length - 1) {
      s.addShape("line", { x: x + 2.75, y: 2.85, w: 0.2, h: 0, line: { color: HEX.accent6, width: 2, beginArrowType: "triangle", endArrowType: "triangle" } });
    }
  });
  bullets(s, [
    "The editor never touches Python directly: it sends requests (\"set a breakpoint at line 317\") and receives events (\"stopped\", with a reason)",
    "The same protocol serves many languages, so one editor can debug Python, JavaScript or C++",
    "Since Python 3.12, PEP 669 sys.monitoring lets a debugger watch only the events it needs, so a breakpoint costs far less than the older line-by-line trace function",
  ], { x: 0.95, y: 4.4, w: 11.8, h: 2.3, fontSize: 14.5 });
  s.addNotes("How does the IDE actually stop a Python program? VS Code does not talk to Python directly. It speaks the Debug Adapter Protocol: JSON messages such as setBreakpoints, stackTrace and variables. On the other side, debugpy runs inside my program, receives those messages and asks CPython to call it back on certain events. Older debuggers used a trace function that ran on every line, which is slow. Since Python 3.12, PEP 669 sys.monitoring lets the debugger subscribe only to the events it needs, so breakpoints cost far less. (45 seconds)");

  pres.addSection({ title: S.cases });
  const caseSlide = (title, rows, notes, tag, tagColor) => {
    const sl = addSlide(pres, "CONTENT", S.cases, title);
    sl.addShape("roundRect", { x: 0.95, y: 1.35, w: 2.0, h: 0.38, rectRadius: 0.19, fill: { color: tagColor }, line: { color: tagColor } });
    text(sl, tag, { x: 0.95, y: 1.35, w: 2.0, h: 0.38, fontSize: 12, bold: true, color: C.background1, align: "center", valign: "middle" });
    rows.forEach(([label, body], i) => {
      const y = 2.0 + i * 0.92;
      text(sl, label, { x: 0.95, y, w: 2.2, h: 0.8, fontSize: 15, bold: true, color: C.text1 });
      text(sl, body, { x: 3.25, y, w: 9.5, h: 0.85, fontSize: 14.5, color: C.text1 });
    });
    sl.addNotes(notes);
    return sl;
  };
  caseSlide("Case study 1: the 'optimal' dispatcher that was worse", [
    ["Symptom", "V5 (Hungarian) gave a mean response of 14.4 min against V4's 12.7 min in the simultaneous scenario."],
    ["Reproduce", "Scenario 'simultaneous', seed 2026: eight incidents at the same second, one unit per station."],
    ["Inspect", "A per-request trace showed an ambulance sent as support to a fire whose engine was already arriving, while a medical call with nobody coming waited 18.8 min."],
    ["Cause", "Logic error in the cost model: every request was weighted equally, but response time counts the first unit to arrive."],
    ["Fix + test", "Support requests count at half weight. test_d002 failed before the fix; afterwards V5's mean fell to 11.8 min."],
  ], "My first case is a logic error. The optimal Hungarian dispatcher was worse than the simpler V4. I reproduced it with a fixed scenario and seed, then traced every request. An ambulance had been sent as support to a fire whose fire engine was already arriving, while a medical call with nobody coming waited almost nineteen minutes. The cause was my cost model: it weighted every request equally. Support requests now count at half weight. The regression test failed before the fix and passes after, and V5 is now better than V4. (45 seconds)", "D-002 · LOGIC", C.accent4);
  caseSlide("Case study 2: a crash caused by an inherited method", [
    ["Symptom", "The first launch of the interface crashed with RecursionError: stack overflow."],
    ["Inspect", "The traceback repeated three frames: ActivityFeed.reset → clear → reset, again and again."],
    ["Cause", "Our ActivityFeed (a QListWidget) defined reset() for its own use, silently overriding Qt's virtual reset(), which Qt's clear() calls internally."],
    ["Fix", "Renamed our method to restart(). The event-driven framework calls methods we did not write, so names must not clash."],
    ["Prevention", "test_d004 clears the feed (RecursionError before the fix), and a new coding-standard rule bans overriding Qt methods by accident."],
  ], "The second case is a runtime error in the event-driven layer. The interface crashed on the first launch with a recursion error. The traceback showed the same three frames repeating: reset, clear, reset. My activity feed had a method called reset, but Qt's list widget already has a reset, and Qt's own clear method calls it. So I had overridden part of the framework by accident. Renaming the method fixed it, a test now guards it, and I added a coding-standard rule. (45 seconds)", "D-004 · RUNTIME", C.accent1);
  caseSlide("Case study 3: k-means stuck in a local minimum", [
    ["Symptom", "Test KM-04 failed: on one random 8-point case, k-means returned a grouping 10.6% costlier than the true best."],
    ["How found", "A differential test compares k-means with brute force (every possible grouping) on small inputs."],
    ["Inspect", "Five different starting seeds all fell into the same local minimum; with 60 starts the true optimum was found."],
    ["Cause", "Not a coding slip: Lloyd's algorithm only guarantees a local minimum, so one start can be unlucky."],
    ["Fix + test", "Run 10 k-means++ starts and keep the cheapest. A second test documents that single starts reach different answers."],
  ], "The third case was found by a differential test, which compares my k-means clustering against brute force on small inputs. One case was 10.6 percent worse than the true best grouping. Debugging it showed this was not a typo: Lloyd's algorithm only guarantees a local minimum, and several starting points fell into the same one. The fix is the standard one: run ten starts and keep the best. A test now documents why. (45 seconds)", "D-006 · ALGORITHM", C.accent2);

  pres.addSection({ title: S.quality });
  s = addSlide(pres, "CONTENT", S.quality, "Performance debugging: profile first, then optimise");
  image(s, C, "chart_e5_profile.png", 0.95, 1.4, 7.0, 4.3, { alt: "E5 chart: compute time before and after" });
  bullets(s, [
    { text: "cProfile showed 720 complete backwards searches in one Lahore run, most of them repeated for the same waiting incident" },
    { text: "Fix: cache each search by (junction, congestion band, road-network version); move constant work out of the inner loop" },
    { text: "V5, Lahore shortage: 16.6 s → 1.0 s (−94%), with identical decisions, checked by a test", options: { bold: true } },
    { text: "tracemalloc confirmed memory grows only with the history kept for replay (5-day stress test)" },
  ], { x: 8.25, y: 1.5, w: 4.5, h: 5.0, fontSize: 14 });
  s.addNotes("Debugging is also about performance. On the real Lahore map, V5 took sixteen seconds per run. Instead of guessing, I profiled it with cProfile: it was running 720 full searches, most of them repeated for the same waiting incident. I cached each search, keyed by the incident's junction, the time-of-day band and a version number that changes whenever a road changes, so a stale result can never be used. It went from 16.6 seconds to 1 second, and a test proves every decision is identical. tracemalloc confirmed memory only grows with the replay history. (40 seconds)");

  s = addSlide(pres, "CONTENT", S.quality, "Regression testing and version control");
  stat(s, C, 0.95, 1.4, 3.6, "967", "automated tests: unit, differential, integration, stress and GUI", C.accent3);
  stat(s, C, 4.85, 1.4, 3.6, "97%", "of the core code executed by the tests", C.accent2);
  stat(s, C, 8.75, 1.4, 3.8, "7", "real defects logged, each with a test that failed first", C.accent1);
  bullets(s, [
    "Every phase ended with a gate: all tests pass, Ruff reports no problems, mypy finds no type errors",
    "Git commit per change and a tag per algorithm version (v0.3-baseline … v0.9-preposition), so any version can be checked out and re-measured",
    "One slip was itself recorded: a commit went in with a lint error because a command chain carried on after a failed check; it was fixed in the next commit",
  ], { x: 0.95, y: 3.6, w: 11.8, h: 3.0, fontSize: 15 });
  s.addNotes("Regression testing is what stops old bugs returning. NEXUS has 967 tests covering 97 percent of the core code, and every one of the seven logged defects has a test that failed before its fix. Each phase ended with a gate: tests, Ruff and mypy all clean. Git gave me a commit per change and a tag per algorithm version, so I can check out V3 and measure it again. I also logged my own process slip honestly. (40 seconds)");

  s = addSlide(pres, "CONTENT", S.quality, "Debugging for robustness and security");
  const sec = [
    ["Parameterised SQL", "An incident note containing '); DROP TABLE runs; -- is stored as plain text, because values never become part of the SQL (test DB-04)."],
    ["All-or-nothing saves", "A save runs in one transaction; a test forces a failure halfway and checks no half-saved run remains (DB-05)."],
    ["Escaped output", "The HTML report escapes every value, so a note cannot inject script into the report."],
    ["Friendly failures", "Bad files, unwritable folders and invalid input raise NEXUS errors with a message for the user; a global handler logs anything unexpected instead of crashing silently."],
  ];
  sec.forEach(([t, b], i) => card(s, C, 0.95 + (i % 2) * 6.0, 1.45 + Math.floor(i / 2) * 2.6, 5.75, 2.35, t, b, { bodySize: 13.5 }));
  s.addNotes("Debugging also means making the program robust and secure. Database queries are parameterised, so an injection attempt in an incident note is stored as harmless text, and a test proves it. Saves are transactions, so a failure halfway leaves nothing half-written. The HTML report escapes every value. And errors that a user can cause, such as a corrupt city file or a folder they cannot write to, produce a clear message instead of a crash, while a global handler logs anything unexpected. (40 seconds)");

  s = addSlide(pres, "DARK_CONTENT", S.quality, "Conclusion");
  const concl = [
    ["Method beats luck", "Reproduce, isolate, inspect, fix, regression-test: every defect followed the same path."],
    ["The IDE multiplies it", "Conditional breakpoints, the call stack and the console turned hours of print statements into minutes."],
    ["Measure everything", "Two of the worst bugs crashed nothing; only measurement and differential tests revealed them."],
  ];
  concl.forEach(([t, b], i) => {
    const x = 0.95 + i * 4.0;
    text(s, t, { x, y: 2.3, w: 3.6, h: 0.6, fontSize: 24, bold: true, color: C.background1 });
    text(s, b, { x, y: 3.05, w: 3.6, h: 1.8, fontSize: 16, color: "C9D3DD" });
  });
  text(s, "References: Zeller (2009) Why Programs Fail · McConnell (2004) Code Complete · Microsoft (2024) Debug Adapter Protocol specification · Python Software Foundation (2023) PEP 669 · Microsoft (2024) Python debugging in VS Code. Full Harvard list in Report 2.", { x: 0.95, y: 5.9, w: 11.6, h: 0.8, fontSize: 12, color: "A9B6C4" });
  s.addNotes("To conclude: a fixed method beats luck; the IDE makes that method fast; and measurement matters, because two of my worst bugs never crashed anything. Thank you; I am happy to answer questions. (30 seconds)");

  const file = path.join(OUT, "Presentation2_Debugging_and_IDE.pptx");
  await pres.writeFile({ fileName: file });
  await applyTheme(file, THEME);
  return file;
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  console.log(await deck1());
  console.log(await deck2());
})().catch((e) => { console.error(e); process.exit(1); });
