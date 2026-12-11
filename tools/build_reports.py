"""Build Report 1 and Report 2 as Word documents in deliverables/.

Run: .venv/Scripts/python tools/build_reports.py
Every number in the text comes from benchmarks/results/*.csv or docs/DEFECT_LOG.md.
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "deliverables" / "figures"
OUT = ROOT / "deliverables"
INK = RGBColor(0x1D, 0x23, 0x2A)
MUTED = RGBColor(0x5B, 0x66, 0x72)
ACCENT = RGBColor(0x2F, 0x7F, 0xD0)


class Report:
    """Small wrapper that keeps styling and counts body words."""

    def __init__(self, title: str, subtitle: str) -> None:
        self.doc = Document()
        self.words = 0
        self.figures = 0
        self.tables = 0
        self._styles()
        self._title_page(title, subtitle)

    # ------------------------------------------------------------ setup
    def _styles(self) -> None:
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
        for side in ("left_margin", "right_margin"):
            setattr(sec, side, Cm(2.3))
        sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)
        st = self.doc.styles
        normal = st["Normal"]
        normal.font.name = "Calibri"
        normal.font.size = Pt(11)
        normal.font.color.rgb = INK
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.15
        for name, size in (("Heading 1", 16), ("Heading 2", 13)):
            h = st[name]
            h.font.name = "Calibri"
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.color.rgb = INK
            h.element.rPr.rFonts.set(qn("w:asciiTheme"), "")
            h.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 10)
            h.paragraph_format.space_after = Pt(4)
            h.paragraph_format.keep_with_next = True
        cap = st["Caption"]
        cap.font.size = Pt(9.5)
        cap.font.italic = True
        cap.font.color.rgb = MUTED
        cap.font.bold = False

    def _title_page(self, title: str, subtitle: str) -> None:
        d = self.doc
        for _ in range(6):
            d.add_paragraph()
        p = d.add_paragraph()
        r = p.add_run(title)
        r.font.size, r.font.bold = Pt(26), True
        p = d.add_paragraph()
        r = p.add_run(subtitle)
        r.font.size, r.font.color.rgb = Pt(14), MUTED
        d.add_paragraph()
        for line in (
            "Pearson BTEC Higher National · Unit 1: Programming",
            "Project: NEXUS, emergency response simulation and dispatch optimisation",
            "Student: [Your name]    ·    Student ID: [Student ID]",
            "Date: December 2026",
            "Word count (body text, excluding title page, contents, tables, captions, "
            "code and references): {WORDS}",
        ):
            p = d.add_paragraph(line)
            p.runs[0].font.color.rgb = MUTED
        p = d.add_paragraph()
        p.add_run().add_break(WD_BREAK.PAGE)
        h = d.add_paragraph("Contents")
        h.runs[0].font.size, h.runs[0].font.bold = Pt(16), True
        self._field(d.add_paragraph(), 'TOC \\o "1-2" \\h \\z \\u', "Right-click and choose Update Field to build the contents.")
        d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        footer = d.sections[0].footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        footer.add_run("NEXUS · Unit 1 Programming · page ").font.color.rgb = MUTED
        self._field(footer, "PAGE", "1")

    @staticmethod
    def _field(paragraph, instr: str, placeholder: str) -> None:
        run = paragraph.add_run()
        for tag, text in (("begin", None), ("instr", instr), ("separate", None), ("text", placeholder), ("end", None)):
            if tag == "instr":
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = text
            elif tag == "text":
                el = OxmlElement("w:t")
                el.text = text
            else:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tag)
            run._r.append(el)

    # ------------------------------------------------------------ content
    def _count(self, text: str) -> None:
        self.words += len(re.findall(r"[A-Za-z0-9][\w'’.,%×→–-]*", text))

    def h1(self, text: str) -> None:
        self.doc.add_heading(text, level=1)

    def h2(self, text: str) -> None:
        self.doc.add_heading(text, level=2)

    def p(self, text: str) -> None:
        """Add a paragraph; **bold** and `code` spans are supported."""
        para = self.doc.add_paragraph()
        self._runs(para, text)
        self._count(re.sub(r"[*`]", "", text))

    def _runs(self, para, text: str) -> None:
        for part in re.split(r"(\*\*.+?\*\*|`[^`]+`)", text):
            if not part:
                continue
            if part.startswith("**"):
                para.add_run(part[2:-2]).bold = True
            elif part.startswith("`"):
                r = para.add_run(part[1:-1])
                r.font.name = "Consolas"
                r.font.size = Pt(10)
            else:
                para.add_run(part)

    def bullets(self, items: list[str]) -> None:
        for item in items:
            para = self.doc.add_paragraph(style="List Bullet")
            self._runs(para, item)
            self._count(re.sub(r"[*`]", "", item))

    def code(self, source: str, caption: str | None = None) -> None:
        table = self.doc.add_table(rows=1, cols=1)
        cell = table.rows[0].cells[0]
        self._shade(cell, "F2F4F7")
        cell.paragraphs[0].paragraph_format.space_after = Pt(0)
        lines = source.strip("\n").split("\n")
        for i, line in enumerate(lines):
            para = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = 1.0
            r = para.add_run(line)
            r.font.name, r.font.size = "Consolas", Pt(9)
        if caption:
            self.doc.add_paragraph(caption, style="Caption")
        else:
            self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def figure(self, name: str, caption: str, width_cm: float = 15.5) -> None:
        self.figures += 1
        self.doc.add_picture(str(FIG / name), width=Cm(width_cm))
        self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.doc.paragraphs[-1].paragraph_format.keep_with_next = True
        self.doc.add_paragraph(f"Figure {self.figures}: {caption}", style="Caption")

    def table(self, rows: list[list[str]], caption: str, widths: list[float] | None = None) -> None:
        self.tables += 1
        self.doc.add_paragraph(f"Table {self.tables}: {caption}", style="Caption").paragraph_format.keep_with_next = True
        t = self.doc.add_table(rows=len(rows), cols=len(rows[0]))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = t.cell(i, j)
                cell.text = ""
                para = cell.paragraphs[0]
                para.paragraph_format.space_after = Pt(0)
                run = para.add_run(val)
                run.font.size = Pt(9.5)
                if i == 0:
                    run.bold = True
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                    self._shade(cell, "1D232A")
                if widths:
                    cell.width = Cm(widths[j])
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    @staticmethod
    def _shade(cell, hex_fill: str) -> None:
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), hex_fill)
        cell._tc.get_or_add_tcPr().append(shd)

    def references(self, refs: list[str]) -> None:
        self.h1("References")
        for ref in sorted(refs, key=str.lower):
            para = self.doc.add_paragraph()
            para.paragraph_format.left_indent = Cm(1.0)
            para.paragraph_format.first_line_indent = Cm(-1.0)
            # italicise the title between the year and the next full stop for books
            m = re.match(r"^(.*?\(\d{4}[a-z]?\) )(.*)$", ref)
            if m and "'" not in m.group(2)[:2]:
                head, rest = m.groups()
                title, _, tail = rest.partition(". ")
                para.add_run(head)
                para.add_run(title).italic = True
                para.add_run(". " + tail if tail else ".")
            else:
                para.add_run(ref)

    def save(self, name: str) -> Path:
        for para in self.doc.paragraphs:
            for run in para.runs:
                if "{WORDS}" in run.text:
                    run.text = run.text.replace("{WORDS}", f"{self.words:,}")
        path = OUT / name
        self.doc.save(path)
        return path


ACCESSED = "(Accessed: 11 December 2026)"
R = {
    "cormen": "Cormen, T.H., Leiserson, C.E., Rivest, R.L. and Stein, C. (2022) Introduction to Algorithms. 4th edn. Cambridge, MA: MIT Press.",
    "knuth": "Knuth, D.E. (1997) The Art of Computer Programming, Volume 1: Fundamental Algorithms. 3rd edn. Reading, MA: Addison-Wesley.",
    "dijkstra": "Dijkstra, E.W. (1959) 'A note on two problems in connexion with graphs', Numerische Mathematik, 1(1), pp. 269–271.",
    "hart": "Hart, P.E., Nilsson, N.J. and Raphael, B. (1968) 'A formal basis for the heuristic determination of minimum cost paths', IEEE Transactions on Systems Science and Cybernetics, 4(2), pp. 100–107.",
    "kuhn": "Kuhn, H.W. (1955) 'The Hungarian method for the assignment problem', Naval Research Logistics Quarterly, 2(1–2), pp. 83–97.",
    "munkres": "Munkres, J. (1957) 'Algorithms for the assignment and transportation problems', Journal of the Society for Industrial and Applied Mathematics, 5(1), pp. 32–38.",
    "lloyd": "Lloyd, S.P. (1982) 'Least squares quantization in PCM', IEEE Transactions on Information Theory, 28(2), pp. 129–137.",
    "arthur": "Arthur, D. and Vassilvitskii, S. (2007) 'k-means++: the advantages of careful seeding', in Proceedings of the Eighteenth Annual ACM-SIAM Symposium on Discrete Algorithms. Philadelphia: SIAM, pp. 1027–1035.",
    "williams": "Williams, J.W.J. (1964) 'Algorithm 232: Heapsort', Communications of the ACM, 7(6), pp. 347–348.",
    "boeing": "Boeing, G. (2017) 'OSMnx: new methods for acquiring, constructing, analyzing, and visualizing complex street networks', Computers, Environment and Urban Systems, 65, pp. 126–139.",
    "brotcorne": "Brotcorne, L., Laporte, G. and Semet, F. (2003) 'Ambulance location and relocation models', European Journal of Operational Research, 147(3), pp. 451–463.",
    "law": "Law, A.M. (2015) Simulation Modeling and Analysis. 5th edn. New York: McGraw-Hill.",
    "pep8": f"van Rossum, G., Warsaw, B. and Coghlan, N. (2001) PEP 8 – Style Guide for Python Code. Available at: https://peps.python.org/pep-0008/ {ACCESSED}.",
    "pep257": f"Goodger, D. and van Rossum, G. (2001) PEP 257 – Docstring Conventions. Available at: https://peps.python.org/pep-0257/ {ACCESSED}.",
    "pep669": f"Shannon, M. (2022) PEP 669 – Low Impact Monitoring for CPython. Available at: https://peps.python.org/pep-0669/ {ACCESSED}.",
    "mcconnell": "McConnell, S. (2004) Code Complete. 2nd edn. Redmond, WA: Microsoft Press.",
    "martin": "Martin, R.C. (2008) Clean Code: A Handbook of Agile Software Craftsmanship. Upper Saddle River, NJ: Prentice Hall.",
    "zeller": "Zeller, A. (2009) Why Programs Fail: A Guide to Systematic Debugging. 2nd edn. Burlington, MA: Morgan Kaufmann.",
    "sommerville": "Sommerville, I. (2016) Software Engineering. 10th edn. Harlow: Pearson.",
    "bacchelli": "Bacchelli, A. and Bird, C. (2013) 'Expectations, outcomes, and challenges of modern code review', in Proceedings of the 35th International Conference on Software Engineering. San Francisco: IEEE, pp. 712–721.",
    "dap": f"Microsoft (2024a) Debug Adapter Protocol: specification. Available at: https://microsoft.github.io/debug-adapter-protocol/specification {ACCESSED}.",
    "vscode": f"Microsoft (2024b) Python debugging in VS Code. Available at: https://code.visualstudio.com/docs/python/debugging {ACCESSED}.",
    "ruff": f"Astral (2024) Ruff documentation. Available at: https://docs.astral.sh/ruff/ {ACCESSED}.",
    "osm": f"OpenStreetMap contributors (2026) OpenStreetMap: copyright and licence (ODbL 1.0). Available at: https://www.openstreetmap.org/copyright {ACCESSED}.",
    "fowler": "Fowler, M. (2018) Refactoring: Improving the Design of Existing Code. 2nd edn. Boston, MA: Addison-Wesley.",
}


# ====================================================================== Report 1
def report1() -> Report:
    r = Report("Report 1: Algorithms in NEXUS", "From problem to working code, and how the algorithm was enhanced through six versions")

    r.h1("1. Introduction")
    r.p("NEXUS is a desktop application, written in Python with the PySide6 interface library, that simulates emergencies across a city and decides which ambulance, fire engine or police unit should respond, by which road, and why. It runs either on a generated grid city or on 2,451 junctions and 5,013 road segments of central Lahore, taken from OpenStreetMap (OpenStreetMap contributors, 2026) using OSMnx (Boeing, 2017).")
    r.p("This report explains what an algorithm is and the steps I followed to turn the dispatch problem into working code. It then describes the algorithms the program uses, the challenges met while building them, the coding standards applied, and how the dispatch algorithm was improved through six measured versions, V1 to V6. All figures quoted come from the experiment files in `benchmarks/results`, which any reader can regenerate with `python benchmarks/run_experiments.py`.")

    r.h1("2. Algorithms and the route from problem to code")
    r.h2("2.1 What an algorithm is")
    r.p("An algorithm is a finite sequence of precise steps that turns an input into an output. Knuth (1997) gives five properties: it must finish (finiteness), every step must be unambiguous (definiteness), it takes inputs, produces outputs, and each step must be simple enough to be carried out (effectiveness). The same algorithm can be written in any language; the program is one implementation of it.")
    r.p("In NEXUS the inputs are the road network, the units with their positions, and the list of waiting incidents with their severity. The output is a set of decisions: unit A-02 goes to incident INC-004 by this route, arriving in 5.9 minutes. Because the output must be produced many times per simulated hour, and must be explainable to an operator, both the correctness and the speed of each algorithm matter.")
    r.p("An algorithm is also different from a heuristic. Dijkstra's algorithm always finds the fastest route; the straight-line estimate used by V1 to pick a unit is only a rule of thumb that is often right. Part of this project was replacing such rules of thumb with algorithms whose results can be proved, and then measuring whether the proof made a practical difference.")

    r.h2("2.2 The steps I followed")
    r.p("I used the same five steps for every algorithm, and each project phase ended with a gate (all tests passing, no lint or type errors) before the next began:")
    r.bullets([
        "**Define the problem precisely.** For dispatch: minimise the time until the first unit arrives, weighted by severity, without leaving low-severity calls waiting for ever.",
        "**Design on paper first.** Each algorithm was written as pseudocode and a flowchart (Figures 1, 4 and 5) before any code, which made the loop and stopping conditions explicit.",
        "**Implement in small, testable functions.** The algorithms live in `src/nexus/algorithms` and never import the interface, so they can be tested and timed alone.",
        "**Test against a trusted reference.** Dijkstra is checked against the NetworkX library on 200 random graphs, the Hungarian algorithm against SciPy, and k-means against brute force on small inputs.",
        "**Measure, then refine.** Each dispatch version was run on identical incidents and seeds, and only kept if it measurably improved something.",
    ])
    r.figure("flow_dispatch.png", "How one dispatch decision is made (flowchart)", 14.5)

    r.h1("3. The algorithms used")
    r.p("Table 1 lists the main algorithms. The rest of this section explains the four that carry the most weight.")
    r.table([
        ["Algorithm", "Used for", "Time complexity", "Source"],
        ["Indexed binary heap", "Ordering waiting incidents and the simulation's event queue", "O(log n) push, pop and change-priority", "Williams (1964)"],
        ["Binary search", "Finding the replay frame and the decisions up to a time", "O(log n)", "Cormen et al. (2022)"],
        ["Breadth-first search", "Baseline route: fewest junctions", "O(V + E)", "Cormen et al. (2022)"],
        ["Dijkstra", "Fastest route; reverse form gives every unit's time to one incident", "O((V + E) log V)", "Dijkstra (1959)"],
        ["A*", "Fastest route, searching fewer junctions", "O((V + E) log V) worst case", "Hart et al. (1968)"],
        ["Hungarian", "Assigning all units to all waiting requests at once", "O(n²m)", "Kuhn (1955); Munkres (1957)"],
        ["Weighted k-means", "Choosing standby positions from recent demand", "O(k·n) per iteration", "Lloyd (1982); Arthur and Vassilvitskii (2007)"],
    ], "Algorithms in NEXUS", [3.3, 6.0, 3.6, 3.5])

    r.h2("3.1 Priority queue: the indexed binary heap")
    r.p("Waiting incidents must be served most urgent first, so they are kept in a priority queue. I implemented a binary heap stored in a Python list, with a dictionary from each key to its position. The dictionary allows a priority to be changed in O(log n), which matters because incidents become more urgent the longer they wait (aging). The same structure orders the simulation's future events by time, with a sequence number so that two events at the same instant always come out in the same order and every run is repeatable.")
    r.p("Experiment E2 compared the heap with a sorted list. The sorted list was faster for small queues, because Python's `bisect.insort` runs in C, but the heap overtook it at about 10,000 items, and at 100,000 items it took 6.2 s against 49.8 s (Figure 2). A real dispatch queue is small, so this result is reported honestly: the heap was chosen for its guaranteed behaviour under heavy load and for change-priority, not because it is always faster.")
    r.figure("chart_e2_queues.png", "E2: binary heap against sorted list, time to push and pop n items", 13.5)

    r.h2("3.2 Routing: BFS, Dijkstra and A*")
    r.p("Dijkstra's algorithm grows a set of junctions whose fastest time from the start is known, always settling the unsettled junction with the smallest time next, which the heap provides. A* (Hart et al., 1968) adds an estimate of the remaining time to each junction's priority: the straight-line distance divided by the fastest speed on the map. Because that estimate never overestimates, A* returns the same route as Dijkstra while exploring fewer junctions. Travel times depend on the time of day, so each road's time is its free-flow time multiplied by a congestion factor for its road class and the current time band.")
    r.code('''function A_STAR(network, start, goal, depart):
    open <- heap containing (start, h(start));  g[start] <- 0
    while open is not empty:
        u <- open.pop()                              # smallest g + h
        if u = goal: return path rebuilt from previous[]
        for each open road (u -> v):
            t <- g[u] + free_flow_time(road) * congestion(class, depart)
            if t < g[v]:
                g[v] <- t;  previous[v] <- u
                open.push_or_update(v, t + h(v))   # h = straight-line / max speed
    return "unreachable"''', "Pseudocode: A* search as implemented in routing.py")
    r.p("On the Lahore map, averaged over 20 far-apart start and goal pairs (experiment E1), BFS was the quickest to compute (13 ms, since it needs no heap), but its routes were 24% slower, because it counts junctions, not minutes. Dijkstra explored 1,914 junctions in 71 ms; A* found identical routes after exploring 969 junctions in 39 ms, with a peak memory of 144 KB against 346 KB (Figure 3).")
    r.figure("chart_e1_routing.png", "E1: junctions settled and time per route for BFS, Dijkstra and A* as the grid city grows", 15.0)
    r.p("For dispatch, a further improvement was more important. Instead of one search from every unit to an incident, NEXUS runs Dijkstra once backwards from the incident along reversed roads (`travel_times_to`). One search then gives every unit's travel time, which turned dispatch from one search per unit into one per incident.")
    r.figure("flow_astar.png", "A* search (flowchart)", 12.5)

    r.h2("3.3 Global assignment: the Hungarian algorithm")
    r.p("Sending each incident its nearest free unit, one at a time, can leave a later and more serious incident with nobody close. The Hungarian algorithm (Kuhn, 1955) instead takes a cost matrix of every waiting request against every free unit and finds the assignment with the lowest total cost in polynomial time. In NEXUS the cost is the travel time multiplied by a weight that rises with severity. When there are more requests than units, extra \"unserved\" columns priced at the weight times one hour let the algorithm choose, explicitly, which requests should wait.")
    r.p("I implemented the shortest-augmenting-path form with potentials described by Cormen et al. (2022). Experiment E4 confirmed it returns the same optimal total as SciPy's `linear_sum_assignment` for every size tested. It is slower than SciPy's compiled code (114 ms against 2.3 ms for a 160 × 160 matrix), but a real dispatch round rarely exceeds 40 requests, where it takes about 3 ms.")
    r.figure("flow_hungarian.png", "Hungarian dispatch round with unserved columns (flowchart)", 12.5)

    r.h2("3.4 Pre-positioning: weighted k-means")
    r.p("The final version, V6, moves idle units before incidents happen. Every 30 simulated minutes it takes the incidents of the last three hours, weighted by severity, and runs k-means (Lloyd, 1982) for each unit type, with k equal to the number of units of that type. Starting centres are chosen with k-means++ (Arthur and Vassilvitskii, 2007). Each centre is snapped to the nearest junction, and the Hungarian algorithm then decides which unit goes to which standby point so that the total driving distance is smallest. This follows the idea of ambulance relocation models in operational research (Brotcorne, Laporte and Semet, 2003).")

    r.h2("3.5 Binary search in the replay")
    r.p("Every run stores its decisions in time order, so the replay tab can rewind to any moment. Finding the decisions made up to a chosen time is done with binary search (`upper_bound`), which halves the range at each step: for 10,000 stored decisions it needs about 14 comparisons instead of up to 10,000. The same search finds the frame to draw when the replay slider moves, keeping the slider smooth even for the five-day stress scenario, which produces more than 10,000 events.")

    r.h1("4. Implementation")
    r.p("Figure 6 shows how the algorithms fit together at run time. The simulation engine is a discrete-event simulator (Law, 2015). It does not tick every second; it pops the next event from the heap (an incident is reported, a unit arrives, a road closes) and calls that event's handler. When an incident arrives, the engine asks the current strategy object for decisions. Every strategy, V1 to V6, has the same `allocate` method, so the engine never needs to know which one it holds, and every version can be run on exactly the same incidents. Each decision is stored with a plain-English explanation, which the interface shows and the replay tab can rewind.")
    r.p("The code is arranged in layers (presentation, application, simulation and dispatch, algorithms, domain and persistence), and each layer may only use the ones below it. The algorithms therefore run unchanged inside the live interface, the Algorithm Lab's step-by-step animation, the automated tests and the benchmark scripts. Completed runs are saved to a SQLite database through parameterised queries, so results from different strategies can be compared later with SQL aggregates.")
    r.figure("sequence_incident.png", "Sequence of one incident, from report to arrival", 15.0)

    r.h1("5. Challenges and how they were solved")
    r.p("Every defect was recorded in `docs/DEFECT_LOG.md` with its symptom, how it was found, its cause, the fix and a regression test that failed before the fix. Four are summarised here.")
    r.bullets([
        "**The optimal algorithm gave a worse answer (D-002).** V5's first version had a mean response of 14.4 min in the simultaneous scenario, against V4's 12.7 min. A per-request trace showed an ambulance sent as support to a fire whose engine was already arriving, while a medical call with nobody coming waited 18.8 min. The algorithm was correct; the cost model was not, because response time counts the first unit to arrive. Support requests now count at half weight, and V5's mean fell to 11.8 min.",
        "**Aging overshoot (D-003).** Raising a call's priority by one level every 10 minutes with no limit meant old low-severity calls competed with genuine critical calls, doubling V5's critical response in the shortage scenario. Aging now stops at High.",
        "**Real data surprises (D-005).** The Lahore map kept only one of three fire stations, because all three are named \"Rescue 1122\" and I had removed duplicates by name. They are now de-duplicated by junction.",
        "**A local minimum (D-006).** A test comparing k-means with brute force failed: one result was 10.6% costlier than the best grouping. Lloyd's algorithm only guarantees a local minimum, so the fix is to run ten starts and keep the cheapest.",
    ])
    r.p("Performance was the other challenge. On Lahore, V5 took 16.6 s of computing per shortage run. Profiling showed 720 complete backwards searches, most repeated for incidents still waiting. Caching each search by junction, congestion band and a network version number, which changes whenever a road is closed or reopened so a stale result is never reused, cut this to 52 searches and 1.0 s, with decisions proved identical by a test.")

    r.h1("6. Coding standards")
    r.p("The project follows PEP 8 for layout and naming (van Rossum, Warsaw and Coghlan, 2001) and PEP 257 for docstrings (Goodger and van Rossum, 2001). The full rules are in `docs/CODING_STANDARDS.md`; Table 2 shows the main ones and how each is checked. Most are enforced by tools, so they do not depend on memory: Ruff (Astral, 2024) checks style, naming, imports and docstrings; mypy checks type hints in strict mode on the core; and pytest runs the 967 tests.")
    r.table([
        ["Rule", "Example in NEXUS", "Checked by"],
        ["PEP 8 layout and naming", "snake_case functions, PascalCase classes, line length 99", "Ruff"],
        ["PEP 257 docstrings", "Every public function has a one-line imperative summary", "Ruff (D rules)"],
        ["Full type hints", "def travel_times_to(network: RoadNetwork, goal: int, ...) -> ...", "mypy --strict"],
        ["Comments explain why", "Each algorithm states its complexity and cites its source", "Code review"],
        ["Layering", "algorithms, domain and simulation never import Qt", "A test fails if they do"],
        ["Determinism", "All randomness uses a seeded random.Random passed in", "Repeat-run test"],
        ["Errors", "Raise a NexusError with a message the user can act on", "Ruff (B rules), review"],
    ], "Main coding standards and their enforcement", [4.0, 8.4, 4.0])
    r.p("One rule was added because of a defect: never give a method the same name as an inherited Qt method by accident, after our `reset()` silently replaced Qt's own and crashed the program (D-004). The interface keeps Qt's camelCase names for signals, so it reads like the Qt documentation; this exception is written down rather than left inconsistent.")

    r.h1("7. Enhancing the algorithm: V1 to V6")
    r.p("The dispatch algorithm was improved in six versions. Each changed one idea, and each was kept only after it was measured against the previous one on the same scenarios and seeds (Table 3 and Figure 7). Results are medians over 10 seeds on the synthetic city.")
    r.table([
        ["Version", "Change", "What it fixed", "Evidence (median of 10 seeds)"],
        ["V1", "First come, first served; nearest by straight line", "Baseline", "Shortage: critical mean 28.1 min"],
        ["V2", "Priority queue by severity", "Critical calls waited behind minor ones", "Shortage critical 28.1 → 10.5 min, but low-severity wait 19.1 → 44.8 min"],
        ["V3", "Real road time (Dijkstra)", "Straight-line distance chose units cut off by blocks", "Standard critical 5.21 → 4.78 min (V1 → V3)"],
        ["V4", "A* search", "Search cost", "Identical decisions, 39–42% fewer junctions explored"],
        ["V5", "Hungarian global assignment and aging", "Greedy choices and starvation", "Shortage low-severity wait 42.6 → 22.9 min, P95 76.3 → 49.0 min"],
        ["V6", "k-means pre-positioning every 30 min", "Units idle in the wrong places", "Standard mean 4.71 → 4.05 min"],
    ], "Six versions of the dispatch algorithm", [1.4, 4.3, 4.3, 6.4])
    r.figure("chart_e3_strategies.png", "Mean and critical response for V1–V6 in four scenarios (synthetic city, median of 10 seeds)", 15.5)
    r.p("Two results show why measuring matters. First, V2 helped critical calls but more than doubled the wait for low-severity ones; aging in V5 repaired that. Experiment E6 tested the aging interval over 10 seeds: promoting a call every 5 minutes cut the low-severity wait from 43.3 to 18.6 min and also improved critical response, while slower aging helped less (Figure 8). Second, in the simultaneous scenario V1 had the lowest mean, because it served cheap minor calls first, but by far the worst critical response; a single average would have hidden that.")
    r.figure("chart_e6_aging.png", "E6: effect of the aging interval on low-severity wait and critical response (10 seeds)", 13.0)
    r.p("On the real Lahore map, V6 reduced mean response in the standard scenario from 8.41 to 7.32 min and critical response from 8.85 to 7.83 min (median of 3 seeds). Experiment E7 found that repositioning every 15 to 60 minutes gave similar gains, all clearly better than never; 30 minutes was kept as a balance between benefit and unit movement. In the shortage scenario pre-positioning gave little, because units are rarely idle, which is an honest limit of the method.")

    r.h1("8. Conclusion")
    r.p("NEXUS shows the full route from a real problem to measured code: precise definition, design in pseudocode and flowcharts, small functions tested against trusted references, and refinement driven by experiments rather than assumptions. The final version combines a heap, reverse Dijkstra, the Hungarian algorithm and weighted k-means, and on the Lahore map it reaches critical incidents about a minute faster than V3–V5. The most useful lesson was that an algorithm can be correct while the model it optimises is wrong, as defect D-002 showed; only measurement and tracing revealed it.")

    r.references([R[k] for k in ("knuth", "cormen", "dijkstra", "hart", "kuhn", "munkres", "lloyd", "arthur", "williams", "boeing", "brotcorne", "law", "pep8", "pep257", "ruff", "osm")])
    return r


# ====================================================================== Report 2
def report2() -> Report:
    r = Report("Report 2: Evaluation of NEXUS", "The algorithms, the IDE, and coding standards in a team")

    r.h1("1. Introduction")
    r.p("This report evaluates three aspects of the NEXUS project: how well the algorithms perform against their theory and against professional libraries, how the integrated development environment (IDE) shaped the development process compared with working without one, and why coding standards matter both for a team and for an individual developer. The evidence comes from the project's experiments (`benchmarks/results`), its defect log and its version history.")

    r.h1("2. Evaluating the algorithms")
    r.h2("2.1 Correctness")
    r.p("An algorithm that is fast but wrong is useless in dispatch, so correctness was tested first and against independent references. Dijkstra and A* were compared with NetworkX on 200 random graphs, and the Hungarian implementation with SciPy on random matrices up to 160 × 160; every result matched. K-means was compared with brute force on small inputs, and Hypothesis property tests generated thousands of random cases, for example checking that the binary search always agrees with Python's `bisect` module and that popping the heap always returns values in sorted order. At the end, 967 tests passed and they executed 97% of the core code.")
    r.h2("2.2 Efficiency against theory")
    r.p("The measured results agree with the complexity analysis, with some useful surprises.")
    r.bullets([
        "**A* against Dijkstra (E1).** On Lahore, A* explored about half as many junctions (969 against 1,914) and was 46% faster, with identical routes, because its straight-line estimate never overestimates (Hart et al., 1968). On the largest grid (5,041 junctions) the saving fell to a third, as the estimate is weaker on a uniform grid.",
        "**Heap against sorted list (E2).** Theory predicts O(log n) against O(n) per insertion, but the sorted list was faster up to about 10,000 items because its shifting is done in C. Beyond that, the theory won clearly: 6.2 s against 49.8 s at 100,000 items. Big-O describes growth, not speed at small sizes.",
        "**Our Hungarian against SciPy (E4).** Both give the same optimum; ours takes 114 ms for 160 × 160 where SciPy's compiled code takes 2.3 ms. Pure Python costs a constant factor, which is acceptable for teaching clarity and for the 40-request rounds NEXUS needs.",
    ])
    r.figure("chart_e1_routing.png", "E1: junctions settled and time per route as the grid city grows", 15.0)
    r.h2("2.3 Effectiveness and limits")
    r.p("Efficiency only matters if the decisions are good. Table 1 shows the trade-offs measured across the dispatch versions on the Lahore map.")
    r.table([
        ["Version", "Strength", "Weakness measured"],
        ["V1 FIFO, straight line", "Simple, predictable", "Critical mean 38.3 min under shortage"],
        ["V2–V4 severity queue", "Critical mean 15.7–16.0 min under shortage", "Low-severity calls wait 55.8 min (starvation)"],
        ["V5 Hungarian + aging", "Low-severity wait 21.3 min; P95 107.8 → 60.8 min", "Compute 16.6 s per run before caching"],
        ["V6 pre-positioning", "Standard critical mean 8.85 → 7.83 min", "Little gain when units are never idle"],
    ], "Measured trade-offs on the Lahore map (shortage and standard scenarios)", [4.2, 6.0, 6.2])
    r.p("Profiling with cProfile located V5's cost precisely: repeated reverse searches for incidents that were still waiting. A cache keyed by junction, time band and network version cut compute by 94% with identical decisions. The main remaining limitation is that each round is optimal only for the incidents known at that moment; it cannot plan for calls that have not yet arrived, which is what V6's pre-positioning partly addresses.")
    r.figure("chart_e5_profile.png", "E5: dispatch compute time before and after profiling-led optimisation", 13.0)
    r.h2("2.4 Scalability and robustness")
    r.p("Stress scenarios tested behaviour beyond normal use. A generated city of 5,041 junctions was built in 8.8 s and a two-hour simulation on it ran in 7.5 s, inside the 30 s limit set in the test plan. A five-day scenario processed about 10,700 events without failure, and tracemalloc showed memory growing only with the history kept for replay, not with time spent running. Road closures in the middle of a journey re-route the affected units at once, and a test confirms that no unit is ever routed over a closed road. These results suggest the design would handle a full city day, although a real control room would also need live traffic data, which is outside this project.")

    r.h1("3. Evaluating the IDE")
    r.h2("3.1 The IDE used and how it was configured")
    r.p("NEXUS was developed in Visual Studio Code with the Python and Python Debugger (debugpy) extensions (Microsoft, 2024b). The workspace selects the project's virtual environment as the interpreter and includes three launch configurations: running the application, debugging one dispatch scenario without the interface, and debugging the test file that is open. Ruff reports style problems as code is typed, the Testing view runs pytest, and Git is built in.")
    r.h2("3.2 How the IDE helped")
    r.bullets([
        "**Writing code.** Autocompletion and inline type information, driven by the type hints, showed each function's parameters and caught wrong types before running. Go to Definition and Find All References made it safe to rename methods across layers.",
        "**Debugging.** Conditional breakpoints were essential in a simulation that dispatches hundreds of times: a breakpoint on the Hungarian cost matrix with the condition `request.severity.name == \"CRITICAL\"` stopped only on the cases of interest. The call stack showed how a decision travelled from the engine into the solver, and the Debug Console evaluated a unit's travel time in the paused program. This was how the support-ambulance cause of defect D-002 was confirmed.",
        "**Testing and quality.** Tests could be run and debugged one at a time from the editor, which mattered for writing each regression test so that it failed before the fix.",
        "**Version control.** Viewing differences before each commit caught unintended changes, and tags at each phase made it possible to check out V3 and measure it again.",
    ])
    r.p("Underneath, the IDE does not control Python directly. It sends requests such as \"set a breakpoint\" using the Debug Adapter Protocol (Microsoft, 2024a), and debugpy, running inside the program, asks CPython to call it back on the relevant events. Since Python 3.12, PEP 669 lets a debugger subscribe only to the events it needs instead of tracing every line (Shannon, 2022), which keeps a breakpoint-heavy session fast.")
    r.h2("3.3 Development without an IDE")
    r.p("The same program could be written in a plain text editor using the command line, `print` statements and Python's built-in `pdb` debugger. Table 2 compares the two approaches as experienced in this project.")
    r.table([
        ["Task", "With VS Code", "Without an IDE"],
        ["Find why a unit was chosen", "Conditional breakpoint, inspect the cost matrix, step into the solver", "Add print statements, rerun, remove them; pdb commands typed by hand"],
        ["Rename a method across files", "Rename Symbol updates every reference", "Search and replace, with risk of missing or over-matching"],
        ["Style and type errors", "Shown while typing", "Found only when tools are run"],
        ["Run one failing test", "One click, also under the debugger", "Type the pytest command with the test path"],
        ["Review changes before commit", "Side-by-side diff", "git diff in the terminal"],
    ], "Development with and without an IDE", [4.0, 6.2, 6.2])
    r.p("Without an IDE the work is possible, and command-line tools are still needed for automation and for running experiments. However, each investigation takes several edit-run cycles instead of one paused session, and print statements change the code being investigated. Zeller (2009) describes debugging as a scientific process of forming and testing hypotheses; the IDE makes each test of a hypothesis much cheaper.")
    r.h2("3.4 Why VS Code rather than another IDE")
    r.p("PyCharm Community offers similar debugging and stronger built-in refactoring, and IDLE, which ships with Python, is simpler to start with. VS Code was chosen because it is free, starts quickly on a student laptop, handles Python, JSON, Markdown and JavaScript (used to build the presentations) in one window, and its launch configurations are plain files stored in the repository, so anyone who clones the project gets the same debugging setup. IDLE was ruled out because it has no conditional breakpoints, test runner or Git integration, which this project relied on daily.")

    r.h2("3.5 Limitations")
    r.p("The IDE was not a complete answer. Benchmarks run on Qt worker threads, where debugpy does not stop at breakpoints unless the thread first calls `debugpy.debug_this_thread()`, and timing measurements taken under the debugger are distorted, so all experiments were run from the command line. Logic errors such as D-002 and D-006 caused no crash or exception, so no IDE feature pointed to them: they were found by measurement and by differential tests, and the debugger was used only afterwards to confirm the cause.")

    r.h1("4. Coding standards in a team and for an individual")
    r.h2("4.1 Why a team needs them")
    r.p("Code is read far more often than it is written (Martin, 2008). In a team, a shared standard means any member can read any file without first learning its author's habits. NEXUS's standard covers layout and naming (van Rossum, Warsaw and Coghlan, 2001), docstrings (Goodger and van Rossum, 2001), full type hints, layering rules and error handling. Its main benefits for a team are:")
    r.bullets([
        "**Readability and onboarding.** A new developer can predict names and structure, and every algorithm's docstring gives its complexity and source.",
        "**Faster, fairer code review.** When formatting and naming are checked automatically, reviewers can concentrate on design and logic; Bacchelli and Bird (2013) found that understanding the change is the main difficulty in code review, and consistent code reduces it.",
        "**Fewer merge conflicts.** A single formatter means two people editing the same file do not create differences of spacing or quote style.",
        "**Protecting the architecture.** A rule enforced by a test, \"the core never imports Qt\", stops one person's shortcut from coupling the algorithms to the interface for everyone.",
        "**Shared decisions written down.** The interface keeps Qt's camelCase names for signals; recording that exception prevents arguments and inconsistent fixes.",
    ])
    r.h2("4.2 Why an individual needs them")
    r.p("Working alone, the \"team\" is the same developer a few weeks later. Type hints and docstrings meant I could return to the routing code after building the interface and use it correctly without rereading it. Strict typing caught real errors before running, such as treating a property as a method in the Algorithm Lab. A standard also teaches: the rule never to override a Qt method by accident came directly from defect D-004, and writing it down turned one mistake into a permanent check. McConnell (2004) argues that conventions free attention for the problems that matter, and in practice the automated checks removed a whole class of trivial decisions.")
    r.h2("4.3 Costs and how they were managed")
    r.p("Standards have costs: time to learn, occasional rules that do not fit, and the temptation to argue about style. NEXUS kept these small by automating everything that could be automated: Ruff (Astral, 2024), mypy and pytest run before each commit, and by allowing documented exceptions instead of silent ones. The process was not perfect: once, a commit went in with a lint error because a chained command continued after a failed check. The slip was recorded and fixed in the next commit, which is the standard working as intended, since the check made the error visible.")

    r.h1("5. Conclusion")
    r.p("The algorithms in NEXUS are correct against independent references and behave as their complexity predicts, while the experiments also showed where theory alone would mislead, such as the sorted list's advantage at small sizes. The IDE made debugging and refactoring far faster than a plain editor, but the hardest defects were found by measurement, not by the debugger. Coding standards, enforced by tools and extended when defects revealed gaps, kept the project readable and safe to change, and would let a team work on it without friction.")

    r.references([R[k] for k in ("hart", "zeller", "mcconnell", "martin", "bacchelli", "dap", "vscode", "pep669", "pep8", "pep257", "ruff")])
    return r


def main() -> None:
    for build, name in ((report1, "Report1_Algorithms.docx"), (report2, "Report2_Evaluation.docx")):
        rep = build()
        path = rep.save(name)
        print(f"{path.name}: {rep.words:,} body words, {rep.figures} figures, {rep.tables} tables")


if __name__ == "__main__":
    main()
