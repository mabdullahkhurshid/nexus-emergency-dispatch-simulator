"""Run a real debugger session on the V5 dispatcher and save it as images for Presentation 2.

The session is Python's own debugger (pdb) driven by a fixed list of commands, on the
same target and breakpoint as docs/DEBUG_SCREENSHOT_SCRIPT.md (D1, D2, D3, D6). Every
value in the images is what the program printed; the only change is that absolute
paths are shown relative to the project folder so the lines fit on a slide.

Output: deliverables/figures/debug_D1.png, debug_D2.png, debug_D3.png, debug_D6.png.
VS Code screenshots saved as deliverables/screenshots/D1.png (etc.) replace these in
the deck automatically (tools/decks/build_decks.js).

Run:  python tools/capture_debug_session.py      (development tool; needs Pillow)
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables" / "figures"
FONT_DIR = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"

PROMPT = "(Pdb) "
# Stop at the round where all ten requests from the 'simultaneous' scenario wait together.
COMMANDS = [
    "b nexus/dispatch/strategies.py:317, len(pending) >= 8",  # 0  conditional breakpoint
    "c",  # 1
    "l 315,323",  # 2
    "p len(pending), len(units)",  # 3
    "p pending[0].incident_id, pending[0].severity, pending[0].node",  # 4
    "p units[1].id, units[1].status, units[1].current_node",  # 5
    "display len(pending)",  # 6  watch expressions
    "display [r.severity.label for r in pending]",  # 7
    "display [u.id for u in units]",  # 8
    "display len(batch)",  # 9
    "n",  # 10
    "p ctx.now / 60",  # 11 console evaluation
    "p pending[0].incident_id, units[1].id",  # 12
    # 13: unit A-02's ETA to incident INC-002, in minutes, from the program's own routing
    "p routing.travel_times_to(ctx.network, pending[0].node, ctx.now)[0]"
    "[units[1].current_node] / 60",
    "until 336",  # 14 step to the solver call
    "s",  # 15 step into
    "w",  # 16 call stack
    "q",  # 17
]

# Which commands each picture shows (indices into COMMANDS), and its title bar.
SHOTS = {
    "D1": ("Conditional breakpoint in HungarianDispatch.allocate", [0, 1, 2, 3, 4, 5]),
    "D2": ("Watch expressions (pdb display)", [6, 7, 8, 9, 10]),
    "D6": ("Evaluating expressions while paused", [11, 12, 13]),
    "D3": ("Step into the solver, then the call stack", [14, 15, 16]),
}


def run_session() -> tuple[str, list[str]]:
    """Run pdb on tools/debug_scenario.py; return the start text and each command's output."""
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONIOENCODING="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "pdb", str(ROOT / "tools" / "debug_scenario.py")],
        input="\n".join(COMMANDS) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        env=env,
        timeout=120,
        check=False,
    )
    chunks = proc.stdout.split(PROMPT)
    start, outputs = chunks[0], chunks[1:]
    if len(outputs) < len(COMMANDS):
        raise SystemExit(f"pdb stopped early:\n{proc.stdout}\n{proc.stderr}")
    return start, outputs[: len(COMMANDS)]


def shorten(text: str) -> str:
    """Show paths relative to the project (pdb prints them lower-case and absolute)."""
    project = str(ROOT).lower() + os.sep
    text = text.replace(project, "")
    lib = (Path(sys.base_prefix) / "Lib").as_posix().lower().replace("/", os.sep) + os.sep
    return text.replace(lib, "<python>" + os.sep + "lib" + os.sep)


# ------------------------------------------------------------------ rendering
BG = (14, 18, 23)
BAR = (29, 35, 42)
TEXT = (201, 211, 221)
DIM = (139, 151, 166)
WHITE = (240, 244, 248)
BLUE = (110, 168, 230)
AMBER = (240, 177, 60)
RED = (240, 110, 114)
TEAL = (80, 200, 160)
BP_ROW = (70, 30, 34)


@dataclass
class Line:
    text: str
    kind: str  # cmd | cmd+ | out | here | loc | err | disp | bp | head


def classify(line: str) -> str:
    if line.startswith("->"):
        return "here"
    if line.startswith("> ") or re.match(r"^\s{2}\S.*\(\d+\)\S*\(\)$", line):
        return "loc"
    if line.startswith("***"):
        return "err"
    if line.startswith("display "):
        return "disp"
    if re.match(r"^\d+\s+B->", line):
        return "bp"
    return "out"


def transcript(start: str, outputs: list[str], picks: list[int]) -> list[Line]:
    lines: list[Line] = []
    if picks[0] == 0:
        lines.append(Line("$ python -m pdb tools/debug_scenario.py", "head"))
        lines += [Line(t, classify(t)) for t in shorten(start).rstrip("\n").splitlines()]
    else:
        lines.append(Line("…  (same session, continued)", "head"))
    for i in picks:
        lines.append(Line(PROMPT + COMMANDS[i], "cmd"))
        body = shorten(outputs[i]).rstrip("\n")
        lines += [Line(t, classify(t)) for t in body.splitlines()]
    return lines


def wrap(lines: list[Line], cols: int) -> list[Line]:
    """Break long lines; continuation lines are indented by four spaces."""
    out: list[Line] = []
    for ln in lines:
        text = ln.text.expandtabs(4)
        out.append(Line(text[:cols], ln.kind))
        text = text[cols:]
        kind = "cmd+" if ln.kind == "cmd" else ln.kind  # a wrapped command has one prompt
        while text:
            out.append(Line("    " + text[: cols - 4], kind))
            text = text[cols - 4 :]
    return out


def render(title: str, lines: list[Line], path: Path, cols: int, scale: int = 2) -> None:
    font = ImageFont.truetype(str(FONT_DIR / "consola.ttf"), 15 * scale)
    bold = ImageFont.truetype(str(FONT_DIR / "consolab.ttf"), 15 * scale)
    head = ImageFont.truetype(str(FONT_DIR / "segoeui.ttf"), 14 * scale)
    char_w = font.getlength("M")
    line_h = int(21 * scale)
    pad = 22 * scale
    bar_h = 38 * scale
    lines = wrap(lines, cols)
    width = int(pad * 2 + char_w * cols)
    height = bar_h + pad + line_h * len(lines) + pad
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, width, bar_h], fill=BAR)
    d.text((pad, bar_h / 2), "pdb  ·  " + title, font=head, fill=TEXT, anchor="lm")
    d.text((width - pad, bar_h / 2), "real session output", font=head, fill=DIM, anchor="rm")
    y = bar_h + pad
    colour = {
        "cmd+": WHITE,
        "out": TEXT,
        "here": AMBER,
        "loc": BLUE,
        "err": RED,
        "disp": TEAL,
        "bp": WHITE,
        "head": DIM,
    }
    for ln in lines:
        if ln.kind == "bp":
            d.rectangle(
                [pad - 8 * scale, y - 2 * scale, width - pad + 8 * scale, y + line_h - 4 * scale],
                fill=BP_ROW,
            )
        if ln.kind == "cmd":
            d.text((pad, y), PROMPT, font=font, fill=DIM)
            d.text((pad + char_w * len(PROMPT), y), ln.text[len(PROMPT) :], font=bold, fill=WHITE)
        else:
            face = bold if ln.kind == "cmd+" else font
            d.text((pad, y), ln.text, font=face, fill=colour[ln.kind])
        y += line_h
    img.save(path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    start, outputs = run_session()
    for name, (title, picks) in SHOTS.items():
        path = OUT / f"debug_{name}.png"
        render(title, transcript(start, outputs, picks), path, cols=92)
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
