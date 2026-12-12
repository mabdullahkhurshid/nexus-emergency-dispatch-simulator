// Builds Presentation 1 (paradigms) and Presentation 2 (debugging & the IDE)
// into deliverables/. Run: node tools/decks/build_decks.js
// Figures come from deliverables/figures (tools/make_figures.py, app screenshots and
// tools/capture_debug_session.py); the E5 chart is drawn natively from benchmarks/results.
//
// Design: a command-centre look. Bahnschrift (a DIN-style signage face) for titles and
// numbers, Segoe UI for text, near-black ink with one signal-red accent. Structure comes
// from a grid, hairline rules and type size rather than boxes; sequences are drawn as a
// route line with stations, the same visual language as the app's maps.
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
  name: "NEXUS Command",
  headFontFace: "Bahnschrift SemiBold",
  bodyFontFace: "Segoe UI",
  colors: {
    dk1: "111A24", lt1: "FFFFFF", dk2: "0C131B", lt2: "EEF1F4",
    accent1: "D1402A", accent2: "2F6690", accent3: "1F8A62", accent4: "D9921F",
    accent5: "5E6B78", accent6: "C9D0D8", hlink: "2F6690", folHlink: "5E6B78",
  },
};
const HEX = THEME.colors;
// Tints used only on dark slides (light enough for contrast on dk2).
const DARK = { text: "E8EDF2", muted: "9AA7B4", signal: "FF6E52", rule: "2A3542", amber: "F2B544",
  green: "4CC79A", blue: "7FB4EA" };
const F = { head: "Bahnschrift SemiBold", num: "Bahnschrift", light: "Bahnschrift Light",
  body: "Segoe UI", semi: "Segoe UI Semibold", mono: "Consolas" };
const W = 13.333;
const L = 0.8; // left margin
const R = 12.53; // right edge of the content
const CW = R - L; // content width

function setup(title, footer) {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.title = title;
  pres.author = "NEXUS project";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  const footerText = { text: { text: footer, options: { x: L, y: 7.0, w: 7, h: 0.25,
    fontFace: F.body, fontSize: 9, color: C.accent5, margin: 0 } } };

  pres.defineSlideMaster({
    title: "TITLE",
    background: { color: HEX.dk2 },
    objects: [
      { placeholder: { options: { name: "kicker", type: "body", x: L, y: 1.75, w: 5.6, h: 0.35,
        fontFace: F.semi, fontSize: 13, color: DARK.signal, margin: 0, valign: "top" },
        text: "Kicker" } },
      { placeholder: { options: { name: "title", type: "title", x: L, y: 2.15, w: 5.7, h: 2.6,
        fontFace: F.head, fontSize: 42, color: C.background1, valign: "top", align: "left",
        margin: 0, lineSpacingMultiple: 0.95 }, text: "Title" } },
      { placeholder: { options: { name: "body", type: "body", x: L, y: 5.35, w: 5.6, h: 1.0,
        fontFace: F.body, fontSize: 15, color: DARK.muted, valign: "top", margin: 0 },
        text: "Subtitle" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: HEX.lt1 },
    margin: [0.5, 0.8, 0.6, 0.8],
    objects: [
      { placeholder: { options: { name: "kicker", type: "body", x: L, y: 0.5, w: CW, h: 0.3,
        fontFace: F.semi, fontSize: 12, color: C.accent1, margin: 0, valign: "top" },
        text: "Kicker" } },
      { placeholder: { options: { name: "title", type: "title", x: L, y: 0.82, w: CW, h: 0.7,
        fontFace: F.head, fontSize: 30, color: C.text1, valign: "top", align: "left",
        margin: 0 }, text: "Title" } },
      footerText,
    ],
    slideNumber: { x: R - 0.6, y: 7.0, w: 0.6, h: 0.25, fontFace: F.num, fontSize: 10,
      color: HEX.accent5, align: "right" },
  });
  // Content with a full-height mist panel on the right (results, key figures).
  pres.defineSlideMaster({
    title: "CONTENT_PANEL",
    background: { color: HEX.lt1 },
    objects: [
      { rect: { x: 9.15, y: 0, w: W - 9.15, h: 7.5, fill: { color: C.background2 },
        line: { color: C.background2, width: 0 } } },
      { placeholder: { options: { name: "kicker", type: "body", x: L, y: 0.5, w: 8.0, h: 0.3,
        fontFace: F.semi, fontSize: 12, color: C.accent1, margin: 0, valign: "top" },
        text: "Kicker" } },
      { placeholder: { options: { name: "title", type: "title", x: L, y: 0.82, w: 8.0, h: 0.7,
        fontFace: F.head, fontSize: 30, color: C.text1, valign: "top", align: "left",
        margin: 0 }, text: "Title" } },
      footerText,
    ],
    slideNumber: { x: R - 0.6, y: 7.0, w: 0.6, h: 0.25, fontFace: F.num, fontSize: 10,
      color: HEX.accent5, align: "right" },
  });
  pres.defineSlideMaster({
    title: "DARK",
    background: { color: HEX.dk2 },
    objects: [
      { placeholder: { options: { name: "kicker", type: "body", x: L, y: 0.5, w: CW, h: 0.3,
        fontFace: F.semi, fontSize: 12, color: DARK.signal, margin: 0, valign: "top" },
        text: "Kicker" } },
      { placeholder: { options: { name: "title", type: "title", x: L, y: 0.82, w: CW, h: 0.7,
        fontFace: F.head, fontSize: 30, color: C.background1, valign: "top", align: "left",
        margin: 0 }, text: "Title" } },
    ],
    slideNumber: { x: R - 0.6, y: 7.0, w: 0.6, h: 0.25, fontFace: F.num, fontSize: 10,
      color: DARK.muted, align: "right" },
  });
  return { pres, C };
}

// ------------------------------------------------------------------ building blocks
function t(slide, str, opts) {
  slide.addText(str, Object.assign({ isTextBox: true, margin: 0, fontFace: F.body, fontSize: 15,
    color: HEX.dk1, valign: "top" }, opts));
}

function hrule(slide, x, y, w, color, width) {
  slide.addShape("line", { x, y, w, h: 0, line: { color: color || HEX.accent6, width: width || 0.75 } });
}

function vrule(slide, x, y, h, color) {
  slide.addShape("line", { x, y, w: 0, h, line: { color: color || HEX.accent6, width: 0.75 } });
}

// A station on a route line: a filled dot with a ring in the background colour.
function station(slide, cx, cy, color, d, ring) {
  const r = (d || 0.26) / 2;
  slide.addShape("ellipse", { x: cx - r, y: cy - r, w: r * 2, h: r * 2, fill: { color },
    line: { color: ring || HEX.lt1, width: 2.5 }, objectName: "station" });
}

function route(slide, x1, y1, x2, y2, color, width) {
  slide.addShape("line", { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1),
    h: Math.abs(y2 - y1), line: { color: color || HEX.dk1, width: width || 2.5 } });
}

function codePanel(slide, x, y, w, h, source, caption, size) {
  slide.addShape("rect", { x, y, w, h, fill: { color: HEX.dk1 }, line: { color: HEX.dk1, width: 0 },
    objectName: "code panel" });
  t(slide, source, { x: x + 0.3, y: y + 0.25, w: w - 0.6, h: h - 0.5, fontFace: F.mono,
    fontSize: size || 12.5, color: "DCE3EA", lineSpacingMultiple: 1.08 });
  if (caption) t(slide, caption, { x, y: y + h + 0.1, w, h: 0.28, fontSize: 10.5, color: HEX.accent5 });
}

function picture(slide, file, x, y, w, h, alt, sizing) {
  slide.addImage({ path: file, x, y, w, h, sizing: { type: sizing || "contain", w, h }, altText: alt });
}

function caption(slide, str, x, y, w, color) {
  t(slide, str, { x, y, w, h: 0.28, fontSize: 10.5, color: color || HEX.accent5 });
}

// Label + body item; used in lists separated by hairlines.
function item(slide, x, y, w, title, body, opts = {}) {
  t(slide, title, { x, y, w, h: 0.36, fontFace: F.semi, fontSize: opts.titleSize || 16,
    color: opts.color || HEX.dk1 });
  t(slide, body, { x, y: y + (opts.gap || 0.38), w, h: opts.h || 0.8, fontSize: opts.size || 14,
    color: opts.bodyColor || HEX.accent5 });
}

function bigNumber(slide, str, x, y, w, color, size, font) {
  t(slide, str, { x, y, w, h: (size || 60) / 60, fontFace: font || F.num, fontSize: size || 60,
    color: color || HEX.dk1, valign: "bottom" });
}

function addSlide(pres, master, section, kicker, title) {
  const slide = pres.addSlide({ masterName: master, sectionTitle: section });
  if (kicker) slide.addText(kicker, { placeholder: "kicker" });
  if (title) slide.addText(title, { placeholder: "title" });
  return slide;
}

const REFS_COMMON = [
  "Gamma, E., Helm, R., Johnson, R. and Vlissides, J. (1994) Design Patterns: Elements of Reusable Object-Oriented Software. Reading, MA: Addison-Wesley.",
  "Hart, P.E., Nilsson, N.J. and Raphael, B. (1968) 'A formal basis for the heuristic determination of minimum cost paths', IEEE Transactions on Systems Science and Cybernetics, 4(2), pp. 100–107.",
  "Kuhn, H.W. (1955) 'The Hungarian method for the assignment problem', Naval Research Logistics Quarterly, 2(1–2), pp. 83–97.",
  "Dijkstra, E.W. (1959) 'A note on two problems in connexion with graphs', Numerische Mathematik, 1, pp. 269–271.",
];

// Title slide shared by both decks: text on the left, the app bleeding off the right edge.
function titleSlide(pres, section, kicker, title, shotFile, alt, captionText) {
  const s = addSlide(pres, "TITLE", section, kicker, title);
  s.addText("[Your name] · [Student ID]\nUnit 1 Programming", { placeholder: "body" });
  picture(s, shotFile, 7.0, 0, W - 7.0, 7.5, alt, "cover");
  s.addShape("rect", { x: 7.0, y: 6.75, w: W - 7.0, h: 0.75, fill: { color: HEX.dk2, transparency: 15 },
    line: { color: HEX.dk2, width: 0 } });
  t(s, captionText, { x: 7.3, y: 6.75, w: 5.7, h: 0.75, fontSize: 11, color: DARK.muted, valign: "middle" });
  return s;
}

// Three numbered takeaways on a dark slide (findings, conclusion).
function findings(s, items) {
  const cw = CW / items.length;
  const cols = [DARK.signal, DARK.amber, DARK.green];
  items.forEach(([h, b], i) => {
    const x = L + i * cw, ix = x + (i ? 0.4 : 0), iw = cw - 0.7;
    if (i) vrule(s, x, 2.1, 3.4, DARK.rule);
    t(s, String(i + 1).padStart(2, "0"), { x: ix, y: 2.0, w: iw, h: 1.0, fontFace: F.light, fontSize: 54, color: cols[i] });
    t(s, h, { x: ix, y: 3.15, w: iw, h: 0.45, fontFace: F.head, fontSize: 22, color: DARK.text, fit: "shrink" });
    t(s, b, { x: ix, y: 3.75, w: iw, h: 1.75, fontSize: 16, color: DARK.muted });
  });
}

// ================================================================== Presentation 1
async function deck1() {
  const { pres, C } = setup("NEXUS: programming paradigms", "NEXUS  ·  Presentation 1  ·  Programming paradigms");
  const S = { intro: "Introduction", par: "Paradigms in NEXUS", eval: "Evaluation" };
  const P = { proc: HEX.accent2, oo: HEX.accent3, ev: HEX.accent4, fn: HEX.accent5 };

  pres.addSection({ title: S.intro });
  let s = titleSlide(pres, S.intro, "Presentation 1", "NEXUS: programming paradigms in an emergency dispatch simulator",
    FIG("app_command_centre.png"), "NEXUS command centre on the Lahore map",
    "The command centre on 2,451 junctions of real Lahore roads");
  s.addNotes("Good morning. My project is NEXUS, a desktop command centre that simulates emergencies across a city and decides which ambulance, fire engine or police unit to send, by which route, and why. In this presentation I will show how three programming paradigms, procedural, object-oriented and event-driven, are used in the real source code, how they work together, and where each one helped or caused problems. (20 seconds)");

  // ---------------------------------------------------------------- problem
  s = addSlide(pres, "CONTENT_PANEL", S.intro, "01  The problem", "The right unit, by the right road, now");
  const probs = [
    ["Simultaneous", "Emergencies happen at the same time in different parts of a city, and units are limited."],
    ["Competing needs", "Sending the nearest unit is not always best: a critical call may need it more."],
    ["Changing roads", "Roads close and traffic changes during the day, so routes must be recalculated."],
  ];
  probs.forEach(([h, b], i) => {
    const y = 1.95 + i * 1.08;
    if (i) hrule(s, L, y - 0.18, 7.9);
    item(s, L, y, 7.9, h, b, { size: 15 });
  });
  t(s, "Objective: a simulator that dispatches, routes and explains every decision, and compares six versions of the dispatch algorithm on identical incidents.",
    { x: L, y: 5.35, w: 7.9, h: 1.2, fontFace: F.head, fontSize: 19, color: HEX.dk1 });
  [["6", "dispatch algorithm versions, each measured", HEX.accent1],
   ["2,451", "junctions of real Lahore roads (OpenStreetMap)", HEX.dk1],
   ["967", "automated tests passing", HEX.dk1]].forEach(([n, lab, col], i) => {
    const y = 1.55 + i * 1.75;
    if (i) hrule(s, 9.65, y - 0.1, 2.9);
    bigNumber(s, n, 9.65, y, 3.2, col, 54);
    t(s, lab, { x: 9.65, y: y + 0.95, w: 2.9, h: 0.6, fontSize: 13, color: HEX.accent5 });
  });
  s.addNotes("The problem is a real one for services such as Rescue 1122. Several incidents happen at once, units are limited, and the nearest unit is not always the right choice. My objective was a simulator that dispatches, routes and explains every decision, and that lets me compare six versions of the dispatch algorithm fairly, on exactly the same incidents. It runs on a generated city or on 2,451 junctions of real Lahore roads from OpenStreetMap, and 967 automated tests check it. (35 seconds)");

  // ---------------------------------------------------------------- system running
  s = addSlide(pres, "CONTENT", S.intro, "01  The system", "The command centre running on Lahore");
  picture(s, FIG("app_command_centre.png"), L, 1.85, 8.3, 4.24, "Command centre screenshot");
  caption(s, "NEXUS command centre, V5 dispatcher, Lahore road network", L, 6.2, 8.3);
  const callouts = [
    ["Live map", "Units move along their routes on real roads; incidents are coloured by severity."],
    ["Priority queue", "Waiting incidents ranked by severity and waiting time."],
    ["Decision explanation", "Why this unit, its ETA, and which unit came second."],
    ["Interaction", "Close roads or report incidents with a click; undo and redo."],
  ];
  callouts.forEach(([h, b], i) => {
    const y = 1.85 + i * 1.12;
    if (i) hrule(s, 9.55, y - 0.14, 2.98);
    t(s, String(i + 1).padStart(2, "0"), { x: 9.55, y, w: 0.55, h: 0.4, fontFace: F.num, fontSize: 18, color: HEX.accent1 });
    item(s, 10.15, y + 0.02, 2.38, h, b, { size: 12.5, titleSize: 15, gap: 0.34 });
  });
  s.addNotes("This is the command centre on the Lahore map. One: the live map, where units drive along real roads and incidents are coloured by severity. Two: the priority queue. Three: the decision explanation, which says in plain English why a unit was chosen, with its ETA and the runner-up. Four: I can close a road or report an incident by clicking, and undo it. Behind this screen there are three more tabs: an Algorithm Lab, a Replay tab and Analytics. I will run it live if time allows. (1 minute)");

  // ---------------------------------------------------------------- what a paradigm is
  pres.addSection({ title: S.par });
  s = addSlide(pres, "CONTENT", S.par, "02  Paradigms", "A paradigm is a way of organising a program");
  t(s, "A programming paradigm is a style of structuring code: what the basic building blocks are, and how control flows between them. Python supports several, so each part of NEXUS uses the one that fits.",
    { x: L, y: 1.75, w: 10.5, h: 0.9, fontSize: 17, color: HEX.dk1 });
  const pars = [
    ["Procedural", P.proc, "Functions", "Top to bottom, with loops and conditions.", "Route search, binary search, the Hungarian algorithm."],
    ["Object-oriented", P.oo, "Objects (data + behaviour)", "Objects call each other's methods.", "The six dispatch strategies, units, incidents, undo commands."],
    ["Event-driven", P.ev, "Events and handlers", "The program waits and reacts.", "Qt signals in the interface, and the simulation's event queue."],
  ];
  const pw = CW / 3;
  pars.forEach(([name, col, block, ctrl, ex], i) => {
    const x = L + i * pw, ix = x + (i ? 0.35 : 0), iw = pw - 0.6;
    if (i) vrule(s, x, 3.0, 3.55);
    station(s, ix + 0.13, 3.2, col, 0.26);
    t(s, name, { x: ix + 0.45, y: 3.0, w: iw - 0.45, h: 0.42, fontFace: F.head, fontSize: 22 });
    t(s, "Building block", { x: ix, y: 3.75, w: iw, h: 0.28, fontFace: F.semi, fontSize: 11, color: HEX.accent5 });
    t(s, block, { x: ix, y: 4.02, w: iw, h: 0.35, fontSize: 15 });
    t(s, "Control", { x: ix, y: 4.55, w: iw, h: 0.28, fontFace: F.semi, fontSize: 11, color: HEX.accent5 });
    t(s, ctrl, { x: ix, y: 4.82, w: iw, h: 0.6, fontSize: 15 });
    t(s, "In NEXUS", { x: ix, y: 5.6, w: iw, h: 0.28, fontFace: F.semi, fontSize: 11, color: HEX.accent5 });
    t(s, ex, { x: ix, y: 5.87, w: iw, h: 0.65, fontSize: 15 });
  });
  caption(s, "Also used in support: functional style (pure functions, generators) and declarative code (SQL queries, the Qt stylesheet).", L, 6.7, CW);
  s.addNotes("A paradigm is a way of organising a program: what the basic building blocks are and how control moves between them. Procedural code is built from functions and runs step by step. Object-oriented code is built from objects that hold data and behaviour together. Event-driven code waits for something to happen and then reacts. Python allows all three, so I chose per layer. I also used some functional and declarative style, which I will mention briefly. (30 seconds)");

  // ---------------------------------------------------------------- procedural
  s = addSlide(pres, "CONTENT", S.par, "02  Procedural", "The algorithms are plain functions");
  codePanel(s, L, 1.85, 6.9, 4.75,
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
    "src/nexus/algorithms/routing.py (shortened)", 11.5);
  [["Data in, result out", "The function reads the road network and returns travel times. It changes nothing outside itself."],
   ["Visible control flow", "A loop, a condition and an update: the same steps as the pseudocode in Report 1."],
   ["Easy to test", "Results are checked against the NetworkX library on 200 random graphs."],
  ].forEach(([h, b], i) => {
    const y = 1.9 + i * 1.6;
    if (i) hrule(s, 8.15, y - 0.22, 4.38);
    t(s, String(i + 1).padStart(2, "0"), { x: 8.15, y, w: 0.6, h: 0.4, fontFace: F.num, fontSize: 18, color: P.proc });
    item(s, 8.8, y + 0.02, 3.73, h, b, { size: 14, h: 1.0 });
  });
  s.addNotes("The algorithms are written procedurally. This function runs Dijkstra backwards from an incident, so one search gives every unit's travel time. Data goes in, a result comes out, and nothing else is changed. The control flow is visible: a loop, a condition, an update, matching the pseudocode in my report. Because it has no hidden state, I can test it against the NetworkX library on 200 random graphs. (45 seconds)");

  // ---------------------------------------------------------------- object-oriented
  s = addSlide(pres, "CONTENT", S.par, "02  Object-oriented", "Six strategies behind one interface");
  picture(s, FIG("class_strategies.png"), L, 1.8, 7.3, 4.62, "Class diagram of the dispatch strategies");
  const oop = [
    ["Encapsulation", "A Unit keeps its route and works out its own position (location_at)."],
    ["Inheritance", "V4 inherits V3's queue and loop; it only replaces how a travel time is estimated."],
    ["Polymorphism", "The engine calls strategy.allocate() without knowing which version it holds."],
    ["Design patterns", "Strategy (V1–V6 swap at run time) and Command (undoable road and incident actions)."],
  ];
  oop.forEach(([h, b], i) => {
    const y = 1.85 + i * 1.2;
    if (i) hrule(s, 8.55, y - 0.15, 3.98);
    item(s, 8.55, y, 3.98, h, b, { size: 13.5 });
  });
  s.addNotes("The dispatch versions are object-oriented. DispatchStrategy is an abstract class, and each version is a subclass. Encapsulation: a unit stores its route and can work out where it is at any time. Inheritance: V4 reuses everything from V3 and only changes how travel time is estimated. Polymorphism: the engine just calls allocate, whichever version it holds. That is the Strategy pattern, so adding V6 needed one new subclass. Undo and redo use the Command pattern. (45 seconds)");

  // ---------------------------------------------------------------- event-driven
  s = addSlide(pres, "CONTENT", S.par, "02  Event-driven", "Two event loops, one program");
  codePanel(s, L, 1.85, 6.7, 2.05,
    "# map_view.py: a click becomes a signal\n" +
    "roadClicked = Signal(int, int)\n" +
    "self.roadClicked.emit(*road)\n\n" +
    "# main_window.py: the handler is connected once\n" +
    "centre.map.roadClicked.connect(c.toggle_road)", null, 12);
  codePanel(s, L, 4.3, 6.7, 2.3,
    "def _handle(self, event):\n" +
    "    handler = {\n" +
    "        EventKind.INCIDENT_REPORTED: self._on_incident_reported,\n" +
    "        EventKind.UNIT_ARRIVED: self._on_unit_arrived,\n" +
    "        EventKind.ROAD_CLOSED: self._on_road_closed,\n" +
    "    }[event.kind]\n" +
    "    handler(event)", null, 12);
  [[1.85, "Interface events", "Qt signals and slots", "Qt runs the event loop. The code only says what should happen when a click, timer tick or menu choice arrives. The map never changes the simulation itself; it only emits signals."],
   [4.3, "Simulation events", "A time-ordered queue (binary heap)", "Incident reported, unit arrived, road closed: events wait in a priority queue ordered by time. The engine pops the next one and calls its handler. A sequence number keeps events at the same instant in a fixed order."],
  ].forEach(([y, h, sub, b]) => {
    station(s, 7.95, y + 0.17, P.ev, 0.22);
    t(s, h, { x: 8.25, y, w: 4.28, h: 0.36, fontFace: F.head, fontSize: 19 });
    t(s, sub, { x: 8.25, y: y + 0.4, w: 4.28, h: 0.3, fontFace: F.semi, fontSize: 12, color: HEX.accent5 });
    t(s, b, { x: 8.25, y: y + 0.78, w: 4.28, h: 1.5, fontSize: 13.5 });
  });
  s.addNotes("NEXUS is event-driven twice. In the interface, Qt runs the event loop. A click on the map emits a signal, and the controller's handler is connected to it once. The map itself never changes the simulation. Inside the simulation there is a second event loop: incidents, arrivals and closures wait in a queue ordered by time, and the engine pops the next one and calls its handler. Events at the same instant are kept in a fixed order with a sequence number, which makes runs repeatable. (45 seconds)");

  // ---------------------------------------------------------------- supporting styles
  s = addSlide(pres, "CONTENT", S.par, "02  Supporting styles", "Functional and declarative, where they help");
  const fx = [
    ["Pure functions", "live_frame(engine) -> Frame", "Turns the simulation state into drawing data without changing it. The live map and the replay share it, and it can be tested without a window."],
    ["Generators", "yield SearchStep(current, ...)", "Dijkstra and A* produce one step at a time. The Algorithm Lab animates them by calling next(), with no copy of the algorithm."],
    ["Declarative SQL", "SELECT type, AVG(arrival_s - reported_s)\nFROM incidents GROUP BY type", "States what result is needed; SQLite decides how to compute it."],
    ["Declarative styling", "QPushButton:disabled { color: #55606D; }", "The Qt stylesheet says what widgets look like; Qt works out how to paint them."],
  ];
  vrule(s, L + CW / 2, 1.9, 4.75);
  hrule(s, L, 4.27, CW);
  fx.forEach(([h, c, b], i) => {
    const x = L + (i % 2) * (CW / 2) + (i % 2 ? 0.4 : 0), y = 1.9 + Math.floor(i / 2) * 2.55;
    const w = CW / 2 - 0.4;
    t(s, h, { x, y, w, h: 0.4, fontFace: F.head, fontSize: 19 });
    t(s, c, { x, y: y + 0.48, w, h: 0.55, fontFace: F.mono, fontSize: 12, color: HEX.accent2 });
    t(s, b, { x, y: y + 1.1, w, h: 1.1, fontSize: 14 });
  });
  s.addNotes("Two supporting styles. Functional: live_frame is a pure function that turns the engine's state into drawing data, so the live view and the replay share it. The searches are generators that yield one step at a time, which is how the Algorithm Lab animates them without a second copy of the code. Declarative: the SQL says what result I want, and SQLite works out how. The stylesheet says what buttons look like, and Qt works out how to paint them. (30 seconds)");

  // ---------------------------------------------------------------- architecture
  s = addSlide(pres, "CONTENT", S.par, "02  Architecture", "Each layer uses the paradigm that fits");
  picture(s, FIG("architecture.png"), L, 1.75, 6.9, 5.0, "Layered architecture diagram");
  [["Presentation", P.ev, "Event-driven: Qt widgets, signals and command objects."],
   ["Simulation and dispatch", P.oo, "Object-oriented: engine, strategies, entities."],
   ["Algorithms", P.proc, "Procedural, with small classes where state belongs together (the heap)."],
  ].forEach(([h, col, b], i) => {
    const y = 1.9 + i * 1.05;
    station(s, 8.3, y + 0.17, col, 0.22);
    item(s, 8.6, y, 3.93, h, b, { size: 13.5, h: 0.6, gap: 0.36 });
  });
  hrule(s, 8.15, 5.15, 4.38);
  t(s, "Rule: the core never imports Qt, and a test fails if it does, so the algorithms run without a GUI in tests and benchmarks.",
    { x: 8.15, y: 5.35, w: 4.38, h: 1.2, fontFace: F.head, fontSize: 16, color: HEX.dk1 });
  s.addNotes("The architecture is layered. The presentation layer is event-driven, simulation and dispatch are object-oriented, and the algorithms are procedural. Each layer may only use the ones below it. One rule is enforced by a test: the core never imports Qt. That is why I can run the algorithms in tests and benchmarks with no window at all. (40 seconds)");

  // ---------------------------------------------------------------- trace
  s = addSlide(pres, "CONTENT", S.par, "02  Working together", "One road closure, traced through every paradigm");
  const trace = [
    ["Event-driven", P.ev, "Click on a road", "The map emits roadClicked(u, v); the controller's slot receives it."],
    ["Object-oriented", P.oo, "Command object", "A toggle-road command goes on the undo stack, so it can be undone."],
    ["Event-driven", P.ev, "Engine reacts", "The road is closed; units whose route used it are re-routed."],
    ["Object-oriented", P.oo, "Strategy decides", "strategy.allocate() runs for waiting calls: polymorphism picks V1–V6."],
    ["Procedural", P.proc, "Route search", "astar() or travel_times_to() finds new routes on open roads only."],
    ["Functional", P.fn, "Redraw", "live_frame() builds the next picture; the map draws it on the next tick."],
  ];
  const tg = CW / trace.length, ty = 2.35;
  route(s, L + 0.13, ty, L + (trace.length - 1) * tg + 0.13, ty, HEX.dk1, 3);
  trace.forEach(([tag, col, h, b], i) => {
    const x = L + i * tg;
    station(s, x + 0.13, ty, col, 0.34);
    t(s, tag, { x, y: ty + 0.4, w: tg - 0.2, h: 0.3, fontFace: F.semi, fontSize: 11, color: HEX.accent5 });
    t(s, h, { x, y: ty + 0.72, w: tg - 0.05, h: 0.4, fontFace: F.head, fontSize: 16 });
    t(s, b, { x, y: ty + 1.2, w: tg - 0.25, h: 1.9, fontSize: 13.5 });
  });
  hrule(s, L, 5.6, CW);
  t(s, "No single paradigm could do all six steps well: the boundaries between them are where the design is clearest.",
    { x: L, y: 5.8, w: 10.5, h: 0.7, fontFace: F.head, fontSize: 18 });
  s.addNotes("Here is one action traced through the paradigms. I click a road: that is an event, and a Qt signal carries it to the controller. The controller wraps it in a command object so it can be undone. The engine reacts, closes the road and re-routes any unit that was using it. Waiting calls go to the strategy object, where polymorphism decides which version runs. The route search itself is a procedural function. Finally a pure function builds the next frame and the map redraws. Each paradigm does the part it is good at. (50 seconds)");

  // ---------------------------------------------------------------- comparison table
  pres.addSection({ title: S.eval });
  s = addSlide(pres, "CONTENT", S.eval, "03  Comparison", "How the three paradigms differ");
  const rows = [
    ["", "Procedural", "Object-oriented", "Event-driven"],
    ["Organised around", "Functions and data passed between them", "Objects joining data with behaviour", "Events and the handlers that react to them"],
    ["State", "Passed in and returned", "Kept inside objects", "Held by the framework and handlers"],
    ["Control flow", "Explicit, top to bottom", "Method calls between objects", "Inverted: the loop calls your code"],
    ["Reuse by", "Calling functions", "Inheritance, composition, interfaces", "Connecting more handlers"],
    ["Testing in NEXUS", "Direct: 200 random graphs vs NetworkX", "Through the interface: same scenario, six strategies", "Off-screen with pytest-qt; signals waited on"],
    ["Used for", "Search, assignment, clustering", "Strategies, entities, commands", "GUI, timers, simulation events"],
  ];
  const none = { type: "none" };
  s.addTable(rows.map((r, i) => r.map((cell, j) => ({ text: cell, options: {
    fontFace: i === 0 ? F.head : (j === 0 ? F.semi : F.body), fontSize: i === 0 ? 16 : 13.5,
    color: i === 0 ? HEX.dk1 : (j === 0 ? HEX.accent5 : HEX.dk1), valign: "middle",
    margin: [0.06, 0.12, 0.06, j === 0 ? 0 : (i === 0 ? 0.42 : 0.12)],
    border: [none, none, i === 0 ? { type: "solid", pt: 1.5, color: HEX.dk1 } : { type: "solid", pt: 0.75, color: HEX.accent6 }, none],
  } }))), { x: L, y: 1.85, w: CW, colW: [2.3, 3.14, 3.14, 3.15], rowH: [0.55, 0.68, 0.6, 0.6, 0.6, 0.68, 0.6] });
  [P.proc, P.oo, P.ev].forEach((col, i) => station(s, L + 2.3 + i * 3.14 + 0.24, 1.85 + 0.275, col, 0.18));
  s.addNotes("This table compares the three. Procedural code organises around functions and passes state in and out, so it is the easiest to test directly. Object-oriented code keeps state inside objects and reuses behaviour through inheritance and interfaces; I test it by running the same scenario through all six strategies. Event-driven code inverts control: the framework's loop calls my code, which makes it responsive but harder to trace, and I test it off-screen with pytest-qt. (50 seconds)");

  // ---------------------------------------------------------------- critical evaluation
  s = addSlide(pres, "CONTENT", S.eval, "03  Critical evaluation", "What each paradigm cost, and what it gave");
  const evals = [
    ["Procedural", P.proc, ["Fast and simple to verify; the differential tests found no routing errors.", "Algorithms can be timed in isolation (experiments E1, E2, E4)."], "Functions with many parameters; state that belongs together is easy to pass inconsistently, so the heap became a small class."],
    ["Object-oriented", P.oo, ["Strategy pattern: V6 was one subclass, and every version runs on identical incidents.", "Command pattern made undo and redo almost free."], "Inheritance can surprise: our reset() silently overrode Qt's own reset() and crashed the app (defect D-004)."],
    ["Event-driven", P.ev, ["The interface stays responsive; benchmarks run on a worker thread.", "The simulation jumps straight to the next event instead of ticking every second."], "Harder to follow: the order of handlers is not visible in the code, and events at the same time needed a tie-breaker."],
  ];
  evals.forEach(([name, col, pros, con], i) => {
    const x = L + i * pw, ix = x + (i ? 0.35 : 0), iw = pw - 0.6;
    if (i) vrule(s, x, 1.85, 4.85);
    station(s, ix + 0.12, 2.07, col, 0.24);
    t(s, name, { x: ix + 0.4, y: 1.85, w: iw - 0.4, h: 0.42, fontFace: F.head, fontSize: 21 });
    t(s, "Gave", { x: ix, y: 2.55, w: iw, h: 0.28, fontFace: F.semi, fontSize: 11, color: HEX.accent3 });
    t(s, pros.map((p, k) => ({ text: p, options: { bullet: { code: "002B" }, breakLine: k < pros.length - 1, paraSpaceAfter: 6 } })),
      { x: ix, y: 2.85, w: iw, h: 2.0, fontSize: 13.5 });
    hrule(s, ix, 4.9, iw);
    t(s, "Cost", { x: ix, y: 5.05, w: iw, h: 0.28, fontFace: F.semi, fontSize: 11, color: HEX.accent1 });
    t(s, con, { x: ix, y: 5.35, w: iw, h: 1.35, fontSize: 13.5 });
  });
  s.addNotes("Evaluating them honestly. Procedural code was the easiest to verify, and I could time each algorithm on its own, but long parameter lists were a weakness, so the heap became a small class. Object-oriented design paid off most: V6 was a single subclass, and undo came almost free from the Command pattern. But inheritance bit me once: my reset method overrode Qt's own reset and crashed the program, which is defect D-004. Event-driven design keeps the interface responsive and the simulation efficient, but the flow is harder to follow, and events at the same moment needed a tie-breaker. (1 minute)");

  // ---------------------------------------------------------------- findings
  s = addSlide(pres, "DARK", S.eval, "03  Findings", "What this project showed");
  findings(s, [
    ["Fit, not fashion", "Each layer uses the paradigm that suits it: events at the edges, objects in the middle, functions at the core."],
    ["Boundaries matter", "Clear rules between layers (the core never imports Qt) made testing and benchmarking possible."],
    ["Measure, don't assume", "Because strategies share one interface, six algorithm versions were compared on identical incidents."],
  ]);
  hrule(s, L, 5.95, CW, DARK.rule);
  t(s, "Next: Report 1 explains the algorithms in detail; Presentation 2 covers how they were debugged.",
    { x: L, y: 6.1, w: CW, h: 0.4, fontSize: 14, color: DARK.muted });
  s.addNotes("To finish: NEXUS uses each paradigm where it fits, events at the edges, objects in the middle and functions at the core. The boundaries between them, enforced by tests, are what made the system testable. And because every strategy shares one interface, I could measure six versions against each other instead of assuming one was better. Thank you; I am happy to take questions. (50 seconds)");

  // ---------------------------------------------------------------- references
  s = addSlide(pres, "CONTENT", S.eval, "References", "Sources");
  const refs = [
    ...REFS_COMMON,
    "OpenStreetMap contributors (2026) Lahore road data, available under the Open Database Licence. Available at: https://www.openstreetmap.org/copyright (Accessed: 11 December 2026).",
    "Python Software Foundation (2024) Python 3 documentation: functional programming HOWTO. Available at: https://docs.python.org/3/howto/functional.html (Accessed: 11 December 2026).",
    "Qt Company (2024) Qt for Python: signals and slots. Available at: https://doc.qt.io/qtforpython-6/tutorials/basictutorial/signals_and_slots.html (Accessed: 11 December 2026).",
    "Sommerville, I. (2016) Software Engineering. 10th edn. Harlow: Pearson.",
    "Van Roy, P. and Haridi, S. (2004) Concepts, Techniques, and Models of Computer Programming. Cambridge, MA: MIT Press.",
  ].sort();
  const half = Math.ceil(refs.length / 2);
  [refs.slice(0, half), refs.slice(half)].forEach((col, c) => {
    t(s, col.map((r, k) => ({ text: r, options: { breakLine: k < col.length - 1, paraSpaceAfter: 10 } })),
      { x: L + c * (CW / 2 + 0.2), y: 1.85, w: CW / 2 - 0.2, h: 4.9, fontSize: 13.5, color: HEX.dk1 });
  });
  vrule(s, L + CW / 2, 1.9, 4.7);
  s.addNotes("These are the sources I used for the paradigms, the design patterns and the algorithms, in Harvard style. (Leave on screen during questions.)");

  const file = path.join(OUT, "Presentation1_Programming_Paradigms.pptx");
  await pres.writeFile({ fileName: file });
  await applyTheme(file, THEME);
  return file;
}

// ================================================================== Presentation 2
// Debugger captures: a VS Code screenshot in deliverables/screenshots/D1.png (etc., see
// docs/DEBUG_SCREENSHOT_SCRIPT.md) is used when present; otherwise the real pdb session
// drawn by tools/capture_debug_session.py (deliverables/figures/debug_D1.png etc.).
function debugShot(id) {
  const vscode = path.join(ROOT, "deliverables", "screenshots", `${id}.png`);
  if (fs.existsSync(vscode)) return { file: vscode, source: "VS Code" };
  return { file: FIG(`debug_${id}.png`), source: "pdb" };
}

function shot(slide, id, x, y, w, h, alt) {
  const s = debugShot(id);
  picture(slide, s.file, x, y, w, h, `${alt} (${s.source} debugger, real session)`);
  return s.source;
}

function readE5() {
  const csv = fs.readFileSync(path.join(ROOT, "benchmarks", "results", "e5_profile.csv"), "utf8")
    .trim().split(/\r?\n/).map((l) => l.split(","));
  const head = csv[0];
  const rows = csv.slice(1).map((r) => Object.fromEntries(head.map((h, i) => [h, r[i]])));
  const cases = [["lahore", "shortage", "v5"], ["synthetic", "shortage", "v5"],
    ["lahore", "standard", "v5"], ["lahore", "standard", "v4"]];
  const pick = (label, [city, sc, st]) => Number(rows.filter((r) => r.label === label &&
    r.city === city && r.scenario === sc && r.strategy === st).pop().compute_s);
  const name = ([city, sc, st]) => `${st.toUpperCase()}, ${city[0].toUpperCase() + city.slice(1)} ${sc}`;
  return { labels: cases.map(name), before: cases.map((c) => pick("before", c)),
    after: cases.map((c) => pick("after", c)) };
}

async function deck2() {
  const { pres, C } = setup("NEXUS: debugging and the IDE", "NEXUS  ·  Presentation 2  ·  Debugging and the IDE");
  const S = { intro: "Introduction", tools: "IDE debugging", cases: "Real defects", quality: "Quality" };

  // ---------------------------------------------------------------- 1 title
  pres.addSection({ title: S.intro });
  let s = titleSlide(pres, S.intro, "Presentation 2", "Debugging NEXUS: process, IDE tools and real defects",
    FIG("app_lab.png"), "NEXUS Algorithm Lab screenshot",
    "The Algorithm Lab: Dijkstra and A* stepping through a search, one generator step at a time");
  s.addNotes("This presentation is about debugging: the process I followed, how the IDE supports it and how it works underneath, and three real defects from my project's defect log, with how each was found and fixed. (20 seconds)");

  // ---------------------------------------------------------------- 2 IDE
  s = addSlide(pres, "CONTENT", S.intro, "01  The IDE", "Visual Studio Code, set up for this project");
  const tools = [
    ["Python Debugger (debugpy)", "Breakpoints, stepping, watches and a console; the project's .venv is the interpreter."],
    ["Testing view", "All 967 pytest tests in one tree; any test can be run or debugged from the gutter."],
    ["Ruff and mypy", "Style and type problems are underlined as I type, before the code runs."],
    ["Source control", "A commit per change and a tag per algorithm version, without leaving the editor."],
  ];
  tools.forEach(([h, b], i) => {
    const y = 1.8 + i * 1.03;
    if (i) hrule(s, L, y - 0.13, 6.4);
    t(s, String(i + 1).padStart(2, "0"), { x: L, y, w: 0.6, h: 0.4, fontFace: F.num, fontSize: 18, color: HEX.accent1 });
    item(s, L + 0.65, y + 0.02, 5.75, h, b, { size: 13.5, gap: 0.34, h: 0.5 });
  });
  hrule(s, L, 5.88, 6.4, HEX.dk1, 1.25);
  t(s, "Why VS Code: free, light, strong Python debugging, and the same tools a team would use.",
    { x: L, y: 6.02, w: 6.4, h: 0.7, fontFace: F.head, fontSize: 16 });
  codePanel(s, 7.75, 1.85, 4.78, 4.5,
    "{\n  \"name\": \"NEXUS: debug one dispatch\n           scenario (no GUI)\",\n  \"type\": \"debugpy\",\n  \"request\": \"launch\",\n  \"program\": \"${workspaceFolder}/\n              tools/debug_scenario.py\",\n  \"env\": {\"PYTHONPATH\": \"src\"},\n  \"justMyCode\": true\n}\n\n// also: \"run the app\" and\n//       \"debug current test file\"",
    ".vscode/launch.json: three ready configurations", 12.5);
  s.addNotes("I used Visual Studio Code with the Python and Python Debugger extensions. The project's virtual environment is the interpreter. In launch.json I set up three configurations: one runs the app, one runs a dispatch scenario without the interface, which is the easiest target for the debugger, and one debugs whichever test file is open. The Testing view runs all the tests, Ruff and mypy underline problems as I type, and Git is built in. (35 seconds)");

  // ---------------------------------------------------------------- 3 error kinds
  s = addSlide(pres, "CONTENT", S.intro, "01  Kinds of error", "Three kinds of error, all met in this project");
  const kinds = [
    ["{ }", HEX.accent5, HEX.accent5, "Syntax errors", "Parse time", "The code cannot be parsed, so it never runs. The editor and Ruff catch it at once.", "A missing bracket while editing, underlined in red before saving."],
    ["!", HEX.accent1, HEX.accent1, "Runtime errors", "Exception", "The program starts, then stops with an exception and a traceback.", "D-004: the first launch crashed with RecursionError (case study 2)."],
    ["≠", HEX.accent4, "9A6510", "Logic errors", "Wrong result", "The program runs but the answer is wrong. Nothing crashes, so they are the hardest to see.", "D-002: the 'optimal' V5 dispatcher was slower than V4 (case study 1)."],
  ];
  const kw = CW / 3;
  kinds.forEach(([glyph, col, textCol, h, when, b, ex], i) => {
    const x = L + i * kw, ix = x + (i ? 0.4 : 0), iw = kw - 0.7;
    if (i) vrule(s, x, 1.9, 4.85);
    t(s, glyph, { x: ix, y: 1.8, w: iw, h: 1.0, fontFace: F.num, fontSize: 54, color: col });
    t(s, when, { x: ix, y: 2.95, w: iw, h: 0.28, fontFace: F.semi, fontSize: 11, color: HEX.accent5 });
    t(s, h, { x: ix, y: 3.22, w: iw, h: 0.45, fontFace: F.head, fontSize: 22 });
    t(s, b, { x: ix, y: 3.8, w: iw, h: 1.3, fontSize: 15, color: HEX.dk1 });
    hrule(s, ix, 5.05, iw);
    t(s, "In NEXUS", { x: ix, y: 5.2, w: iw, h: 0.28, fontFace: F.semi, fontSize: 11, color: textCol });
    t(s, ex, { x: ix, y: 5.5, w: iw, h: 0.9, fontSize: 15, color: HEX.accent5 });
  });
  s.addNotes("There are three kinds of error. Syntax errors stop the code being parsed; the editor and Ruff catch them immediately. Runtime errors stop the program with an exception; my first launch crashed with a recursion error, which I will come back to. Logic errors are the hardest: the program runs but the answer is wrong. My V5 dispatcher, which is supposed to be optimal, was at first worse than V4, and nothing crashed. Only measuring it showed the problem. (35 seconds)");

  // ---------------------------------------------------------------- 4 method
  s = addSlide(pres, "CONTENT", S.intro, "01  Method", "A systematic method instead of guessing");
  const method = [
    ["Reproduce", "Find the scenario and seed that show the problem every time.", "Scenario 'simultaneous', seed 2026"],
    ["Isolate", "Shrink it to one scenario, one round, one function.", "One dispatch round: 10 requests, 10 units"],
    ["Inspect", "Breakpoints, watches and traces: where does reality differ from what I expected?", "Conditional breakpoint in allocate()"],
    ["Fix the cause", "Change the cause, not the symptom; one change at a time.", "Support requests at half weight"],
    ["Regression test", "A test that fails before the fix and passes after.", "test_d002 now guards it"],
  ];
  const mg = CW / method.length, my = 2.2;
  route(s, L + 0.15, my, L + (method.length - 1) * mg + 0.15, my, HEX.dk1, 3);
  method.forEach(([h, b], i) => {
    const x = L + i * mg;
    station(s, x + 0.15, my, i === method.length - 1 ? HEX.accent3 : HEX.accent1, 0.34);
    t(s, String(i + 1).padStart(2, "0"), { x, y: my + 0.4, w: 1, h: 0.3, fontFace: F.num, fontSize: 13, color: HEX.accent5 });
    t(s, h, { x, y: my + 0.72, w: mg - 0.2, h: 0.42, fontFace: F.head, fontSize: 19 });
    t(s, b, { x, y: my + 1.2, w: mg - 0.3, h: 1.3, fontSize: 14 });
  });
  s.addShape("rect", { x: 0, y: 4.95, w: W, h: 1.6, fill: { color: C.background2 }, line: { color: C.background2, width: 0 }, objectName: "applied band" });
  t(s, "Applied to defect D-002 (case study 1)", { x: L, y: 5.1, w: 6, h: 0.3, fontFace: F.semi, fontSize: 11, color: HEX.accent1 });
  method.forEach(([, , ex], i) => {
    t(s, ex, { x: L + i * mg, y: 5.45, w: mg - 0.3, h: 0.9, fontSize: 14, color: HEX.dk1 });
  });
  t(s, "Fixed seeds make every run repeatable, which is what makes step 1 possible in a simulation full of random incidents.",
    { x: L, y: 6.62, w: CW, h: 0.32, fontSize: 12, color: HEX.accent5 });
  s.addNotes("I followed the same five steps every time; the band at the bottom shows them applied to my first case study. Reproduce: find a scenario and seed that show the problem every time. Because every random choice in NEXUS comes from a seed, runs are repeatable. Isolate: shrink it to one dispatch round or one function. Inspect with the debugger. Fix the cause, not the symptom. And finally write a regression test that fails before the fix and passes after, so the bug cannot come back unnoticed. (40 seconds)");

  // ---------------------------------------------------------------- 5 breakpoints (D1)
  pres.addSection({ title: S.tools });
  s = addSlide(pres, "CONTENT", S.tools, "02  Breakpoints", "Stop exactly where it matters");
  const src1 = shot(s, "D1", L, 1.8, 6.85, 4.86, "Conditional breakpoint in HungarianDispatch.allocate, with the code and the paused values");
  caption(s, src1 === "pdb" ? "Real debugger session on tools/debug_scenario.py (pdb; paths shortened)"
    : "VS Code: breakpoint in HungarianDispatch.allocate and the Variables panel", L, 6.73, 6.85);
  const bp = [
    ["Line breakpoint", "Pause before a line runs: line 317, where V5 starts building its cost matrix.", true],
    ["Conditional", "Pause only when an expression is true: len(pending) >= 8 skips the quiet rounds.", true],
    ["Logpoint", "Print 'send {unit} to {incident}' on every dispatch without editing the code.", false],
    ["Exception", "Pause where an exception is raised, even if something later catches it.", false],
  ];
  bp.forEach(([h, b, used], i) => {
    const y = 1.85 + i * 1.22;
    if (i) hrule(s, 8.4, y - 0.15, 4.13);
    station(s, 8.52, y + 0.18, used ? HEX.accent1 : HEX.accent6, 0.22);
    t(s, h, { x: 8.8, y, w: 2.4, h: 0.36, fontFace: F.semi, fontSize: 16 });
    if (used) t(s, "used here", { x: 11.33, y: y + 0.04, w: 1.2, h: 0.3, fontFace: F.semi, fontSize: 11, color: HEX.accent1, align: "right" });
    t(s, b, { x: 8.8, y: y + 0.38, w: 3.73, h: 0.7, fontSize: 13.5, color: HEX.accent5 });
  });
  s.addNotes("Breakpoints pause the program at a chosen line. On the left is a real session on my dispatch scenario. I set a conditional breakpoint on line 317 of the V5 dispatcher that only stops when eight or more requests are waiting, so it skips the quiet rounds and stops exactly when the simultaneous incidents arrive: ten requests, ten units, and the first request is a critical ambulance call, INC-002. The two marked in red are the kinds used here. A logpoint prints a message without editing the code, and an exception breakpoint stops where an error is raised. VS Code shows the same values in its Variables panel. (40 seconds)");

  // ---------------------------------------------------------------- 6 stepping (D3)
  s = addSlide(pres, "CONTENT", S.tools, "02  Stepping", "Stepping and the call stack: how did we get here?");
  const src3 = shot(s, "D3", L, 1.8, 6.85, 4.86, "Step Into solve_with_unserved, then the call stack");
  caption(s, src3 === "pdb" ? "Same session: until 336, step into the solver, then w prints the call stack"
    : "VS Code: Call Stack panel inside solve_with_unserved", L, 6.73, 6.85);
  [["F10", "n", "Step Over", "run this line"], ["F11", "s", "Step Into", "enter the call"], ["⇧F11", "r", "Step Out", "back to the caller"]]
    .forEach(([k, p, h, b], i) => {
      const y = 1.85 + i * 0.62;
      s.addShape("roundRect", { x: 8.4, y, w: 0.85, h: 0.42, rectRadius: 0.06, fill: { color: HEX.lt1 }, line: { color: HEX.dk1, width: 1 }, objectName: `key ${k}` });
      t(s, k, { x: 8.4, y, w: 0.85, h: 0.42, fontFace: F.num, fontSize: 13, align: "center", valign: "middle" });
      t(s, p, { x: 9.35, y, w: 0.4, h: 0.42, fontFace: F.mono, fontSize: 14, color: HEX.accent5, valign: "middle" });
      t(s, [{ text: h + "   ", options: { fontFace: F.semi } }, { text: b, options: { color: HEX.accent5 } }],
        { x: 9.8, y, w: 2.73, h: 0.42, fontSize: 14, valign: "middle" });
    });
  t(s, "Call stack, newest first", { x: 8.4, y: 3.85, w: 4.1, h: 0.3, fontFace: F.semi, fontSize: 11, color: HEX.accent5 });
  const frames = [["solve_with_unserved()", "assignment.py"], ["allocate()", "strategies.py"], ["_dispatch()", "engine.py"], ["run_until()", "engine.py"], ["main()", "debug_scenario.py"]];
  const fy = 4.35, fstep = 0.47;
  route(s, 8.53, fy, 8.53, fy + fstep * (frames.length - 1), HEX.accent6, 2);
  frames.forEach(([f, file], i) => {
    const y = fy + i * fstep;
    station(s, 8.53, y, i === 0 ? HEX.accent1 : HEX.dk1, i === 0 ? 0.24 : 0.16);
    t(s, f, { x: 8.8, y: y - 0.17, w: 2.4, h: 0.34, fontFace: F.mono, fontSize: 13, color: HEX.dk1, bold: i === 0, valign: "middle" });
    t(s, file, { x: 11.0, y: y - 0.17, w: 1.53, h: 0.34, fontSize: 11, color: HEX.accent5, align: "right", valign: "middle" });
  });
  s.addNotes("Stepping moves one line at a time. Step Over runs a line, Step Into follows a call, and Step Out returns to the caller; the keys are F10, F11 and Shift F11 in VS Code, and n, s and r in pdb. In this session I ran to line 336 and stepped into the Hungarian solver. The call stack, printed with w, shows how execution got there: from main, through the engine's run_until and dispatch, into the strategy's allocate, into the solver. Selecting a frame shows that function's variables as they were. (40 seconds)");

  // ---------------------------------------------------------------- 7 inspecting (D2 + D6)
  s = addSlide(pres, "CONTENT_PANEL", S.tools, "02  Inspecting state", "Watches and the debug console");
  const src2 = shot(s, "D2", L, 1.8, 7.95, 3.1, "Watch expressions re-evaluated at each stop");
  shot(s, "D6", L, 5.05, 7.95, 1.75, "Evaluating a unit's ETA in the debug console");
  t(s, "Watch expressions", { x: 9.6, y: 1.8, w: 3.2, h: 0.4, fontFace: F.head, fontSize: 19 });
  t(s, src2 === "pdb"
    ? "Re-evaluated every time the program stops (pdb's display, VS Code's Watch panel). After one step, len(batch) changed from NameError to 10."
    : "Re-evaluated every time the program stops: the number of pending requests, their severities and the unit ids.",
    { x: 9.6, y: 2.25, w: 3.2, h: 1.6, fontSize: 13.5, color: HEX.accent5 });
  hrule(s, 9.6, 4.0, 3.2);
  t(s, "Debug console", { x: 9.6, y: 4.15, w: 3.2, h: 0.4, fontFace: F.head, fontSize: 19 });
  t(s, "Runs any Python while paused.", { x: 9.6, y: 4.58, w: 3.2, h: 0.35, fontSize: 13.5, color: HEX.accent5 });
  t(s, [{ text: "6.78", options: { fontSize: 48 } }, { text: " min", options: { fontSize: 20 } }],
    { x: 9.6, y: 4.95, w: 3.2, h: 0.85, fontFace: F.num, color: HEX.accent3, valign: "bottom" });
  t(s, "A-02's ETA to INC-002 from the routing code; the app's explanation said 6.8 min.",
    { x: 9.6, y: 5.9, w: 3.2, h: 0.85, fontSize: 13, color: HEX.dk1 });
  s.addNotes("While paused I can watch expressions and type Python into the debug console. Watches are re-evaluated every time the program stops: here the number of waiting requests, their severities and the unit ids, and after one step the batch appears with ten requests. In the console I asked for unit A-02's travel time to incident INC-002, in minutes, using the same routing function the program uses. It gave 6.78 minutes, and the explanation panel had said 6.8, so the ETA it shows the user is right. (40 seconds)");

  // ---------------------------------------------------------------- 8 DAP
  s = addSlide(pres, "CONTENT", S.tools, "02  Under the hood", "How the IDE does it: the Debug Adapter Protocol");
  const layers = [
    ["VS Code", "Editor, breakpoints, panels", HEX.accent2],
    ["Debug Adapter Protocol", "JSON messages: setBreakpoints, stopped, stackTrace, variables, evaluate", HEX.accent5],
    ["debugpy", "Python's debug adapter, running inside the program", HEX.accent3],
    ["CPython", "sys.monitoring (PEP 669) or sys.settrace calls back on lines, calls and exceptions", HEX.accent4],
  ];
  const lg = CW / layers.length, ly = 2.25;
  route(s, L + 0.15, ly, L + (layers.length - 1) * lg + 0.15, ly, HEX.dk1, 3);
  layers.forEach(([h, b, col], i) => {
    const x = L + i * lg;
    station(s, x + 0.15, ly, col, 0.34);
    t(s, h, { x, y: ly + 0.4, w: lg - 0.3, h: 0.75, fontFace: F.head, fontSize: 19, valign: "top" });
    t(s, b, { x, y: ly + 1.15, w: lg - 0.35, h: 1.1, fontSize: 14, color: HEX.accent5 });
  });
  hrule(s, L, 4.75, CW);
  [["One-way control", "The editor never touches Python directly: it sends requests (\"set a breakpoint at line 317\") and receives events (\"stopped\", with a reason)."],
   ["Any language", "The same protocol serves many languages, so one editor can debug Python, JavaScript or C++."],
   ["Cheaper breakpoints", "Since Python 3.12, PEP 669 sys.monitoring lets a debugger watch only the events it needs, instead of a trace function on every line."],
  ].forEach(([h, b], i) => item(s, L + i * (CW / 3) + (i ? 0.3 : 0), 4.95, CW / 3 - 0.5, h, b, { size: 13.5, h: 1.2 }));
  s.addNotes("How does the IDE actually stop a Python program? VS Code does not talk to Python directly. It speaks the Debug Adapter Protocol: JSON messages such as setBreakpoints, stackTrace and variables. On the other side, debugpy runs inside my program, receives those messages and asks CPython to call it back on certain events. Older debuggers used a trace function that ran on every line, which is slow. Since Python 3.12, PEP 669 sys.monitoring lets the debugger subscribe only to the events it needs, so breakpoints cost far less. (45 seconds)");

  // ---------------------------------------------------------------- 9-11 case studies
  pres.addSection({ title: S.cases });
  const caseSlide = (kicker, title, rows, panel, notes) => {
    const sl = addSlide(pres, "CONTENT_PANEL", S.cases, kicker, title);
    const top = 1.95, step = 0.95;
    route(sl, L + 0.13, top + 0.13, L + 0.13, top + 0.13 + step * (rows.length - 1), HEX.dk1, 2.5);
    rows.forEach(([label, body], i) => {
      const y = top + i * step;
      station(sl, L + 0.13, y + 0.13, i === rows.length - 1 ? HEX.accent3 : HEX.accent1, 0.26);
      t(sl, label, { x: L + 0.5, y: y - 0.02, w: 1.5, h: 0.35, fontFace: F.semi, fontSize: 15 });
      t(sl, body, { x: L + 2.05, y: y - 0.02, w: 5.95, h: step - 0.1, fontSize: 14, color: HEX.dk1 });
    });
    panel(sl);
    sl.addNotes(notes);
  };
  const panelHead = (sl, str) => t(sl, str, { x: 9.6, y: 1.9, w: 3.2, h: 0.3, fontFace: F.semi, fontSize: 11, color: HEX.accent5 });
  const bars = (sl, y0, data, fmt) => {
    const max = Math.max(...data.map((d) => d[1]));
    data.forEach(([lab, v, col], i) => {
      const y = y0 + i * 0.72;
      t(sl, lab, { x: 9.6, y, w: 2.6, h: 0.28, fontSize: 12, color: HEX.accent5 });
      sl.addShape("rect", { x: 9.6, y: y + 0.32, w: 2.45 * (v / max), h: 0.22, fill: { color: col }, line: { color: col, width: 0 }, objectName: `bar ${lab}` });
      t(sl, fmt(v), { x: 12.1, y: y + 0.24, w: 0.7, h: 0.38, fontFace: F.num, fontSize: 15, align: "right", valign: "middle" });
    });
  };
  caseSlide("03  Case study 1  ·  D-002, logic error", "The ‘optimal’ dispatcher that was worse", [
    ["Symptom", "V5 (Hungarian) gave a mean response of 14.4 min against V4's 12.7 min in the simultaneous scenario."],
    ["Reproduce", "Scenario 'simultaneous', seed 2026: eight incidents at the same second, one unit per station."],
    ["Inspect", "A per-request trace: an ambulance sent as support to a fire whose engine was already arriving, while a medical call with nobody coming waited 18.8 min."],
    ["Cause", "The cost model weighted every request equally, but response time counts the first unit to arrive."],
    ["Fix + test", "Support requests count at half weight. test_d002 failed before the fix and passes after."],
  ], (sl) => {
    panelHead(sl, "V5 mean response, minutes");
    bigNumber(sl, "11.8", 9.6, 2.2, 3.2, HEX.accent3, 66);
    t(sl, "after the fix, down from 14.4", { x: 9.6, y: 3.35, w: 3.2, h: 0.35, fontSize: 14 });
    bars(sl, 3.95, [["V5 before the fix", 14.4, HEX.accent1], ["V4 (A* travel times)", 12.7, HEX.accent6], ["V5 after the fix", 11.8, HEX.accent3]], (v) => v.toFixed(1));
    t(sl, "Now ahead of V4, as an optimal assignment should be.", { x: 9.6, y: 6.2, w: 3.2, h: 0.6, fontSize: 13, color: HEX.accent5 });
  }, "My first case is a logic error. The optimal Hungarian dispatcher was worse than the simpler V4. I reproduced it with a fixed scenario and seed, then traced every request. An ambulance had been sent as support to a fire whose fire engine was already arriving, while a medical call with nobody coming waited almost nineteen minutes. The cause was my cost model: it weighted every request equally. Support requests now count at half weight. The regression test failed before the fix and passes after, and V5's mean fell from 14.4 to 11.8 minutes, better than V4. (45 seconds)");
  caseSlide("03  Case study 2  ·  D-004, runtime error", "A crash caused by an inherited method", [
    ["Symptom", "The first launch of the interface crashed with RecursionError: stack overflow."],
    ["Inspect", "The traceback repeated the same frames: ActivityFeed.reset → clear → reset, again and again."],
    ["Cause", "Our ActivityFeed (a QListWidget) defined reset() for its own use, overriding Qt's virtual reset(), which Qt's clear() calls."],
    ["Fix", "Renamed our method to restart(). The framework calls methods we did not write, so names must not clash."],
    ["Prevention", "test_d004 clears the feed (RecursionError before the fix); a coding-standard rule now bans accidental Qt overrides."],
  ], (sl) => {
    panelHead(sl, "The traceback, repeating");
    const fr = ["ActivityFeed.reset()", "QListWidget.clear()", "ActivityFeed.reset()", "QListWidget.clear()", "ActivityFeed.reset()"];
    route(sl, 9.73, 2.55, 9.73, 2.55 + 0.52 * (fr.length - 1), HEX.accent1, 2);
    fr.forEach((f, i) => {
      const y = 2.55 + i * 0.52;
      station(sl, 9.73, y, i % 2 ? HEX.dk1 : HEX.accent1, 0.18, HEX.lt2);
      t(sl, f, { x: 9.98, y: y - 0.17, w: 2.85, h: 0.34, fontFace: F.mono, fontSize: 13, color: HEX.dk1, valign: "middle" });
    });
    t(sl, "…", { x: 9.98, y: 5.05, w: 1, h: 0.3, fontFace: F.mono, fontSize: 14, color: HEX.accent5 });
    hrule(sl, 9.6, 5.55, 3.2);
    t(sl, "RecursionError: maximum recursion depth exceeded", { x: 9.6, y: 5.7, w: 3.2, h: 0.7, fontFace: F.mono, fontSize: 12.5, color: HEX.accent1 });
  }, "The second case is a runtime error in the event-driven layer. The interface crashed on the first launch with a recursion error. The traceback showed the same frames repeating: reset, clear, reset. My activity feed had a method called reset, but Qt's list widget already has a reset, and Qt's own clear method calls it. So I had overridden part of the framework by accident. Renaming the method fixed it, a test now guards it, and I added a coding-standard rule. (45 seconds)");
  caseSlide("03  Case study 3  ·  D-006, algorithmic limit", "k-means stuck in a local minimum", [
    ["Symptom", "Test KM-04 failed: on one random 8-point case, k-means returned a grouping 10.6% costlier than the true best."],
    ["How found", "A differential test compares k-means with brute force (every possible grouping) on small inputs."],
    ["Inspect", "Five different starting seeds all fell into the same local minimum; with 60 starts the true optimum was found."],
    ["Cause", "Not a coding slip: Lloyd's algorithm only guarantees a local minimum, so one start can be unlucky."],
    ["Fix + test", "Run 10 k-means++ starts and keep the cheapest. A second test documents that single starts differ."],
  ], (sl) => {
    panelHead(sl, "One k-means start");
    bigNumber(sl, "+10.6%", 9.6, 2.2, 3.2, HEX.accent2, 60);
    t(sl, "cost above the best grouping that brute force found on the same 8 points", { x: 9.6, y: 3.3, w: 3.2, h: 0.75, fontSize: 14 });
    bars(sl, 4.3, [["Seeds tried, all stuck", 5, HEX.accent6], ["Starts to reach the optimum", 60, HEX.accent2]], (v) => String(v));
    t(sl, "Fix: best of 10 k-means++ starts.", { x: 9.6, y: 6.0, w: 3.2, h: 0.6, fontSize: 13, color: HEX.accent5 });
  }, "The third case was found by a differential test, which compares my k-means clustering against brute force on small inputs. One case was 10.6 percent worse than the true best grouping. Debugging it showed this was not a typo: Lloyd's algorithm only guarantees a local minimum, and several starting points fell into the same one. The fix is the standard one: run ten starts and keep the best. A test now documents why. (45 seconds)");

  // ---------------------------------------------------------------- 12 performance (native chart)
  pres.addSection({ title: S.quality });
  s = addSlide(pres, "CONTENT_PANEL", S.quality, "04  Performance", "Profile first, then optimise");
  const e5 = readE5();
  s.addChart(pres.charts.BAR, [
    { name: "Before", labels: e5.labels, values: e5.before },
    { name: "After", labels: e5.labels, values: e5.after },
  ], {
    x: L - 0.1, y: 1.8, w: 8.1, h: 4.75, barDir: "bar", barGrouping: "clustered", barGapWidthPct: 60,
    chartColors: [HEX.accent6, HEX.accent1], catAxisOrientation: "maxMin",
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", dataLabelFontSize: 11,
    dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", catAxisLineShow: false,
    valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: "+mn-lt", legendColor: HEX.accent5,
    showTitle: true, title: "Dispatch compute per run, seconds (same decisions before and after)",
    titleFontSize: 13, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
  });
  t(s, "V5, Lahore shortage: compute saved", { x: 9.6, y: 1.9, w: 3.2, h: 0.3, fontFace: F.semi, fontSize: 11, color: HEX.accent5 });
  bigNumber(s, "94%", 9.6, 2.2, 3.2, HEX.accent1, 66);
  t(s, "16.6 s → 1.0 s per run, with identical decisions, checked by a test", { x: 9.6, y: 3.3, w: 3.2, h: 0.75, fontSize: 14 });
  [["Profile", "cProfile: 720 complete backwards searches in one run, most repeated for the same waiting incident."],
   ["Fix", "Cache each search by junction, congestion band and road-network version."],
   ["Memory", "tracemalloc: grows only with the replay history (5-day stress test)."],
  ].forEach(([h, b], i) => {
    const y = 4.25 + i * 0.85;
    hrule(s, 9.6, y - 0.1, 3.2);
    t(s, [{ text: h + "  ", options: { fontFace: F.semi, color: HEX.dk1 } }, { text: b }], { x: 9.6, y, w: 3.2, h: 0.75, fontSize: 12, color: HEX.accent5 });
  });
  s.addNotes("Debugging is also about performance. On the real Lahore map, V5 took sixteen seconds per run. Instead of guessing, I profiled it with cProfile: it was running 720 full searches, most of them repeated for the same waiting incident. I cached each search, keyed by the incident's junction, the time-of-day band and a version number that changes whenever a road changes, so a stale result can never be used. It went from 16.6 seconds to 1 second, and a test proves every decision is identical. tracemalloc confirmed memory only grows with the replay history. (40 seconds)");

  // ---------------------------------------------------------------- 13 regression
  s = addSlide(pres, "CONTENT", S.quality, "04  Regression testing", "Regression testing and version control");
  const reg = [
    ["967", "automated tests: unit, differential, integration, stress and GUI", HEX.dk1, "Quality gate", "Every phase ended with all tests passing, Ruff clean and mypy finding no type errors."],
    ["97%", "of the core code executed by the tests", HEX.dk1, "Tag per version", "v0.3-baseline … v0.9-preposition: any algorithm version can be checked out and re-measured."],
    ["7", "real defects logged, each with a test that failed first", HEX.accent1, "An honest slip", "One commit went in with a lint error after a failed check; it was logged and fixed in the next commit."],
  ];
  const rw = CW / 3;
  reg.forEach(([n, lab, col, h, b], i) => {
    const x = L + i * rw, ix = x + (i ? 0.4 : 0), iw = rw - 0.7;
    if (i) vrule(s, x, 1.9, 4.8);
    bigNumber(s, n, ix, 1.95, iw, col, 80, F.light);
    t(s, lab, { x: ix, y: 3.4, w: iw, h: 0.65, fontSize: 14, color: HEX.accent5 });
    hrule(s, ix, 4.35, iw);
    t(s, h, { x: ix, y: 4.55, w: iw, h: 0.4, fontFace: F.head, fontSize: 20 });
    t(s, b, { x: ix, y: 5.05, w: iw, h: 1.5, fontSize: 15 });
  });
  s.addNotes("Regression testing is what stops old bugs returning. NEXUS has 967 tests covering 97 percent of the core code, and every one of the seven logged defects has a test that failed before its fix. Each phase ended with a gate: tests, Ruff and mypy all clean. Git gave me a commit per change and a tag per algorithm version, so I can check out V3 and measure it again. I also logged my own process slip honestly. (40 seconds)");

  // ---------------------------------------------------------------- 14 security
  s = addSlide(pres, "CONTENT", S.quality, "04  Robustness and security", "Debugging for robustness and security");
  const sec = [
    ["Parameterised SQL", "Test DB-04", "An incident note containing '); DROP TABLE runs; -- is stored as plain text: values never become part of the SQL."],
    ["All-or-nothing saves", "Test DB-05", "A save runs in one transaction; a test forces a failure halfway and checks no half-saved run remains."],
    ["Escaped output", "HTML report", "The report escapes every value, so a note cannot inject script into the page."],
    ["Friendly failures", "Error handler", "Bad files, unwritable folders and invalid input raise NEXUS errors with a clear message; anything unexpected is logged, not swallowed."],
  ];
  vrule(s, L + CW / 2, 1.9, 4.8);
  hrule(s, L, 4.3, CW);
  sec.forEach(([h, tag, b], i) => {
    const x = L + (i % 2) * (CW / 2) + (i % 2 ? 0.4 : 0), y = 1.9 + Math.floor(i / 2) * 2.6;
    const w = CW / 2 - 0.4;
    t(s, tag, { x, y, w, h: 0.28, fontFace: F.semi, fontSize: 11, color: HEX.accent1 });
    t(s, h, { x, y: y + 0.3, w, h: 0.45, fontFace: F.head, fontSize: 21 });
    t(s, b, { x, y: y + 0.9, w, h: 1.4, fontSize: 16, color: HEX.accent5 });
  });
  s.addNotes("Debugging also means making the program robust and secure. Database queries are parameterised, so an injection attempt in an incident note is stored as harmless text, and a test proves it. Saves are transactions, so a failure halfway leaves nothing half-written. The HTML report escapes every value. And errors that a user can cause, such as a corrupt city file or a folder they cannot write to, produce a clear message instead of a crash, while a global handler logs anything unexpected. (40 seconds)");

  // ---------------------------------------------------------------- 15 conclusion
  s = addSlide(pres, "DARK", S.quality, "Conclusion", "What debugging NEXUS taught me");
  findings(s, [
    ["Method beats luck", "Reproduce, isolate, inspect, fix, regression-test: every defect followed the same path."],
    ["The IDE multiplies it", "Conditional breakpoints, the call stack and the console turned hours of print statements into minutes."],
    ["Measure everything", "Two of the worst bugs crashed nothing; only measurement and differential tests revealed them."],
  ]);
  hrule(s, L, 5.95, CW, DARK.rule);
  t(s, "References: Zeller (2009) Why Programs Fail · McConnell (2004) Code Complete · Microsoft (2024) Debug Adapter Protocol specification · Python Software Foundation (2023) PEP 669 · Microsoft (2024) Python debugging in VS Code. Full Harvard list in Report 2.",
    { x: L, y: 6.1, w: CW, h: 0.6, fontSize: 11, color: DARK.muted });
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
