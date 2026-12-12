"""Record a captioned walkthrough video of NEXUS for clients.

The script opens the real application (without showing it on screen), drives it
through every tab with the same widgets and code paths a person would use, and
draws a pointer, highlights and captions over each captured frame. Simulated
time advances by a fixed step per frame, so the video is the same on every run.
Captions that quote numbers take them from the run itself.

Output (deliverables/walkthrough/):
  NEXUS_walkthrough.mp4         1920x1080, 30 fps, H.264, captions burned in, voice-over
  NEXUS_walkthrough.srt         the same captions as a subtitle file
  NEXUS_walkthrough_script.md   timed script, for recording a voice-over

The voice-over is spoken by a Microsoft neural voice through the edge-tts tool
(pip install edge-tts), which sends each caption's text to Microsoft's online speech
service. Each step is held until its narration has finished. Set NEXUS_TTS to the
edge-tts executable if it is not on PATH, NEXUS_VOICE to choose another voice, or
NEXUS_TTS=none for a silent video. Clips are cached between runs.

Run:  PYTHONPATH=src python tools/record_walkthrough.py     (needs ffmpeg on PATH)
"""

from __future__ import annotations

import hashlib
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "0")  # render at exactly 1 px per pixel
# Keep the walkthrough's saved run out of the user's real run history.
os.environ["NEXUS_DATA_DIR"] = tempfile.mkdtemp(prefix="nexus-walkthrough-")

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QComboBox,
    QDialogButtonBox,
    QMessageBox,
    QStyle,
    QStyleOptionSlider,
    QWidget,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "deliverables" / "walkthrough"
OUT_W, OUT_H = 1920, 1080
WIN_W, WIN_H = 2480, 1395  # the window needs ~2330 px of width (more while running)
S = OUT_W / WIN_W
FPS = 30
LIVE_EVERY = 3  # live footage is captured at 10 frames a second
READ_CPS = 16.0  # caption reading speed, characters per second
VOICE = os.environ.get("NEXUS_VOICE", "en-US-AvaNeural")
TTS = os.environ.get("NEXUS_TTS", "edge-tts")
VOICE_GAP_S = 0.7  # silence after each narration before the next step
VOICE_CACHE = Path(tempfile.gettempdir()) / "nexus-walkthrough-voice"
# How captions are read aloud: symbols spelled out the way a narrator would say them.
SPOKEN = [
    (r"NEXUS\.exe", "NEXUS dot exe"),
    (r"dist\\NEXUS folder", "dist, NEXUS folder"),
    (r"×64", "times sixty-four"),
    (r"V1–V6", "V1 to V6"),
    (r"Ctrl\+(\w)", r"Control \1"),
    (r"A\*", "A star"),
    (r"(\d) min route", r"\1-minute route"),
    (r"(\d) min\b", r"\1 minutes"),
    (r" \(([^)]*)\),", r", \1,"),
    (r"[()]", ""),
]

BG = QColor("#0E1217")
PANEL = QColor("#151B22")
BORDER = QColor("#26303B")
TEXT = QColor("#D8DEE6")
MUTED = QColor("#8B97A6")
ACCENT = QColor("#4FA3D1")

ERRORS: list[str] = []


def _fail_on_dialog(*args, **_kwargs):  # type: ignore[no-untyped-def]
    """A message box would block the recording: note it instead."""
    ERRORS.append(str(args[2] if len(args) > 2 else args))
    return QMessageBox.StandardButton.Ok


def panel_of(widget: QWidget) -> QWidget:
    """The titled panel a widget sits in (or the widget itself)."""
    w: QWidget | None = widget
    while w is not None:
        if w.objectName() == "Panel":
            return w
        w = w.parentWidget()
    return widget


def ease(t: float) -> float:
    """Smooth start and stop."""
    return t * t * (3 - 2 * t)


def stamp(frame: int, sep: str = ",") -> str:
    """Frame number as an SRT time stamp."""
    ms = round(frame * 1000 / FPS)
    hours, minutes, seconds = ms // 3_600_000, ms // 60_000 % 60, ms // 1000 % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{sep}{ms % 1000:03d}"


def spoken(text: str) -> str:
    """The caption as the narrator should say it."""
    for pattern, replacement in SPOKEN:
        text = re.sub(pattern, replacement, text)
    return text


def media_seconds(path: Path) -> float:
    """Length of an audio or video file."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
         str(path)], capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


class Voice:
    """Turns caption text into narration clips with edge-tts (cached on disk)."""

    def __init__(self, command: str) -> None:
        found = shutil.which(command) or (command if Path(command).exists() else None)
        if found is None:
            sys.exit(f"edge-tts was not found ({command}); install it or set NEXUS_TTS.")
        self.command = found
        VOICE_CACHE.mkdir(parents=True, exist_ok=True)

    def clip(self, text: str) -> tuple[Path, float]:
        """The narration of ``text`` and its length in seconds."""
        speech = spoken(text)
        key = hashlib.sha1(f"{VOICE}|{speech}".encode()).hexdigest()[:16]
        path = VOICE_CACHE / f"{key}.mp3"
        if not path.exists():
            part = path.with_suffix(".part.mp3")
            for attempt in range(3):
                try:
                    subprocess.run(
                        [self.command, "--voice", VOICE, "--text", speech,
                         "--write-media", str(part)],
                        check=True, timeout=120, capture_output=True,
                    )
                    break
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    if attempt == 2:
                        raise
                    time.sleep(2)
            part.replace(path)
        return path, media_seconds(path)


class Director:
    """Captures the window, draws the overlays and feeds frames to ffmpeg."""

    def __init__(self, app: QApplication, win: QWidget, out: Path) -> None:
        self.app, self.win = app, win
        self.frame = 0
        self.base = QImage(OUT_W, OUT_H, QImage.Format.Format_RGB32)
        self.base.fill(BG)
        self.card: Callable[[QPainter], None] | None = None
        self.cursor = QPointF(OUT_W * 0.62, OUT_H * 0.55)
        self.cursor_on = False
        self.ripple: tuple[QPointF, float] | None = None
        self.focus: QRectF | None = None
        self.dropdown: tuple[QRectF, list[str], int] | None = None
        self.dialog: QWidget | None = None
        self.dialog_pos = QPoint(0, 0)
        self.live: Callable[[], None] | None = None
        self.chapter = ""
        self.cue: list | None = None
        self.cues: list[tuple[int, int, str, str]] = []
        self.voice = None if TTS.lower() == "none" else Voice(TTS)
        self.clips: list[tuple[int, Path]] = []  # (start frame, narration file)
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            sys.exit("ffmpeg was not found on PATH.")
        self.ff = subprocess.Popen(
            [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
             "-s", f"{OUT_W}x{OUT_H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
             "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(out)],
            stdin=subprocess.PIPE,
        )

    # ------------------------------------------------------------ geometry
    def rect_of(self, w: QWidget, pad: float = 6) -> QRectF:
        """A widget's rectangle in video coordinates."""
        top = w.window()
        tl = w.mapTo(top, QPoint(0, 0))
        if top is not self.win:
            tl += self.dialog_pos
        return QRectF(
            (tl.x() - pad) * S, (tl.y() - pad) * S, (w.width() + 2 * pad) * S,
            (w.height() + 2 * pad) * S,
        )

    def union(self, *widgets: QWidget, pad: float = 6) -> QRectF:
        """The rectangle around several widgets."""
        r = self.rect_of(widgets[0], pad)
        for w in widgets[1:]:
            r = r.united(self.rect_of(w, pad))
        return r

    def map_point(self, view, x: float, y: float) -> QPointF:  # type: ignore[no-untyped-def]
        """A city coordinate on a CityMapView, in video coordinates."""
        vp = view.mapFromScene(QPointF(x, -y))
        p = view.viewport().mapTo(self.win, vp)
        return QPointF(p.x() * S, p.y() * S)

    def child_point(self, widget: QWidget, local: QPoint) -> QPointF:
        """A point inside a widget, in video coordinates."""
        p = widget.mapTo(self.win, local)
        return QPointF(p.x() * S, p.y() * S)

    # ------------------------------------------------------------ frames
    def capture(self) -> None:
        """Grab the window (and any open dialog) as the new background."""
        self.app.processEvents()
        img = self.win.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
        if (img.width(), img.height()) != (WIN_W, WIN_H):
            raise RuntimeError(f"window rendered at {img.width()}x{img.height()}")
        if self.dialog is not None:
            p = QPainter(img)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            d = self.dialog.grab().toImage()
            x, y = self.dialog_pos.x(), self.dialog_pos.y()
            p.fillRect(QRect(0, 0, WIN_W, WIN_H), QColor(0, 0, 0, 90))
            frame = QRectF(x - 1, y - 38, d.width() + 2, d.height() + 39)
            p.setPen(QPen(BORDER, 1))
            p.setBrush(PANEL)
            p.drawRoundedRect(frame, 6, 6)
            p.setPen(TEXT)
            f = QFont("Segoe UI")
            f.setPixelSize(15)
            p.setFont(f)
            p.drawText(QRectF(x + 12, y - 38, d.width(), 38), Qt.AlignmentFlag.AlignVCenter,
                       self.dialog.windowTitle())
            p.drawImage(x, y, d)
            p.end()
        self.base = img.scaled(
            OUT_W, OUT_H, Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def compose(self) -> QImage:
        """Background plus overlays."""
        canvas = QImage(OUT_W, OUT_H, QImage.Format.Format_RGB32)
        p = QPainter(canvas)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        if self.card is not None:
            self.card(p)
        else:
            p.drawImage(0, 0, self.base)
            if self.focus is not None:
                dim = QPainterPath()
                dim.addRect(QRectF(0, 0, OUT_W, OUT_H))
                hole = QPainterPath()
                hole.addRoundedRect(self.focus, 8, 8)
                p.fillPath(dim.subtracted(hole), QColor(0, 0, 0, 105))
                p.setPen(QPen(ACCENT, 3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(self.focus, 8, 8)
            if self.dropdown is not None:
                self._draw_dropdown(p)
        if self.cue is not None:
            self._draw_caption(p, self.cue[2], self.cue[3])
        if self.cursor_on and self.card is None:
            self._draw_cursor(p)
        p.end()
        return canvas

    def write(self) -> None:
        """Compose one frame and send it to the encoder."""
        canvas = self.compose()
        assert self.ff.stdin is not None
        self.ff.stdin.write(bytes(canvas.constBits()))
        self.frame += 1

    def tick(self, i: int) -> None:
        """Advance live footage on every LIVE_EVERY-th frame, then write the frame."""
        if self.live is not None and i % LIVE_EVERY == 0:
            self.live()
            self.capture()
        self.write()

    # ------------------------------------------------------------ overlays
    def _draw_caption(self, p: QPainter, chapter: str, text: str) -> None:
        font = QFont("Segoe UI")
        font.setPixelSize(29)
        small = QFont("Segoe UI")
        small.setPixelSize(19)
        small.setWeight(QFont.Weight.DemiBold)
        fm = QFontMetrics(font)
        flags = int(Qt.TextFlag.TextWordWrap)
        body = fm.boundingRect(QRect(0, 0, 1320, 2000), flags, text)
        w = max(body.width(), QFontMetrics(small).horizontalAdvance(chapter)) + 56
        h = body.height() + (34 if chapter else 0) + 40
        x = (OUT_W - w) / 2
        bottom = QRectF(x, OUT_H - h - 34, w, h)
        top = QRectF(x, 34, w, h)
        box = bottom
        if self.focus is not None or self.cursor_on:
            def clash(r: QRectF) -> float:
                area = 0.0
                if self.focus is not None:
                    i = r.intersected(self.focus)
                    area += i.width() * i.height()
                if self.cursor_on and r.adjusted(-40, -40, 40, 40).contains(self.cursor):
                    area += 1e6
                return area
            if clash(bottom) > clash(top):
                box = top
        p.setPen(QPen(QColor(79, 163, 209, 150), 1.5))
        p.setBrush(QColor(11, 15, 20, 238))
        p.drawRoundedRect(box, 12, 12)
        y = box.top() + 20
        if chapter:
            p.setFont(small)
            p.setPen(ACCENT)
            p.drawText(QRectF(box.left() + 28, y, w - 56, 30), Qt.AlignmentFlag.AlignLeft, chapter)
            y += 34
        p.setFont(font)
        p.setPen(QColor("#F2F5F8"))
        p.drawText(QRectF(box.left() + 28, y, w - 56, body.height() + 6), flags, text)

    def _draw_cursor(self, p: QPainter) -> None:
        if self.ripple is not None:
            pos, t = self.ripple
            color = QColor(ACCENT)
            color.setAlphaF(max(0.0, 0.85 * (1 - t)))
            p.setPen(QPen(color, 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            r = 10 + 34 * t
            p.drawEllipse(pos, r, r)
        c = self.cursor
        pts = [(0, 0), (0, 30), (7, 23), (12.5, 35), (17, 33), (11.5, 21.5), (21, 21.5)]
        poly = QPolygonF([QPointF(c.x() + a, c.y() + b) for a, b in pts])
        shadow = QPolygonF([QPointF(pt.x() + 2, pt.y() + 3) for pt in poly])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 110))
        p.drawPolygon(shadow)
        p.setPen(QPen(QColor("#0B0F14"), 2))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPolygon(poly)

    def _draw_dropdown(self, p: QPainter) -> None:
        assert self.dropdown is not None
        rect, items, hover = self.dropdown
        p.setPen(QPen(BORDER, 1.5))
        p.setBrush(PANEL)
        p.drawRoundedRect(rect, 6, 6)
        font = QFont("Segoe UI")
        font.setPixelSize(17)
        p.setFont(font)
        row_h = rect.height() / len(items)
        for i, text in enumerate(items):
            r = QRectF(rect.left() + 4, rect.top() + i * row_h + 2, rect.width() - 8, row_h - 4)
            if i == hover:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(79, 163, 209, 70))
                p.drawRoundedRect(r, 4, 4)
            p.setPen(TEXT)
            p.drawText(r.adjusted(10, 0, -10, 0), Qt.AlignmentFlag.AlignVCenter, text)

    # ------------------------------------------------------------ actions
    def hold(self, seconds: float) -> None:
        """Keep the scene (live footage keeps running)."""
        for i in range(round(seconds * FPS)):
            self.tick(i)

    def say(self, text: str | None, chapter: str | None = None) -> None:
        """Show a new caption, after the previous one has been up long enough to read."""
        if chapter is not None:
            self.chapter = chapter
        self.pad_caption()
        if self.cue is not None:
            self.cues.append((self.cue[0], self.frame, self.cue[2], self.cue[3]))
        self.cue = None
        if text:
            self.cue = [self.frame, self.narrate(text), self.chapter, text]

    def narrate(self, text: str) -> float:
        """Start the narration of ``text`` now; return its length (0 without a voice)."""
        if self.voice is None:
            return 0.0
        path, seconds = self.voice.clip(text)
        self.clips.append((self.frame, path))
        return seconds

    def pad_caption(self) -> None:
        """Hold until the current caption has been read, and its narration spoken."""
        if self.cue is not None:
            read = len(self.cue[3]) / READ_CPS + 1.4
            need = round(max(read, self.cue[1] + VOICE_GAP_S if self.cue[1] else 0) * FPS)
            if self.frame - self.cue[0] < need:
                self.hold((need - (self.frame - self.cue[0])) / FPS)

    def show(self, target: QWidget | QRectF | None, pad: float = 6) -> None:
        """Highlight a widget or rectangle (None removes the highlight).

        The highlight belongs to the caption shown with it, so the current caption is
        given its reading time first.
        """
        self.pad_caption()
        self.focus = self.rect_of(target, pad) if isinstance(target, QWidget) else target

    def move_to(self, target: QWidget | QPointF, seconds: float = 0.8,
                on_frame: Callable[[float], None] | None = None) -> None:
        """Glide the pointer to a widget's centre or a point."""
        end = self.rect_of(target, 0).center() if isinstance(target, QWidget) else target
        self.cursor_on = True
        start = QPointF(self.cursor)
        n = max(1, round(seconds * FPS))
        for i in range(n):
            t = ease((i + 1) / n)
            self.cursor = start + (end - start) * t
            if on_frame is not None:
                on_frame(t)
            self.tick(i)

    def click(self, action: Callable[[], None] | None = None) -> None:
        """Show a click at the pointer, then perform the action."""
        n = round(0.4 * FPS)
        for i in range(n):
            self.ripple = (QPointF(self.cursor), i / n)
            if i == 2 and action is not None:
                action()
                self.capture()
            self.tick(i)
        self.ripple = None

    def pick(self, combo: QComboBox, index: int, linger: float = 0.4) -> None:
        """Open a combo box (drawn as an overlay), move to an item and choose it."""
        self.move_to(combo)
        r = self.rect_of(combo, 0)
        fm = QFontMetrics(QFont("Segoe UI", 13))
        items = [combo.itemText(i) for i in range(combo.count())]
        width = max(r.width(), max(fm.horizontalAdvance(t) for t in items) + 40)
        row_h = 32.0
        drop = QRectF(r.left(), r.bottom() + 3, width, row_h * len(items))
        if drop.bottom() > OUT_H - 10:
            drop.moveBottom(r.top() - 3)
        current = combo.currentIndex()
        self.click(lambda: setattr(self, "dropdown", (drop, items, current)))
        target = QPointF(drop.left() + min(width - 30, 120), drop.top() + row_h * (index + 0.5))

        def hover(_t: float) -> None:
            row = int((self.cursor.y() - drop.top()) // row_h)
            self.dropdown = (drop, items, row if 0 <= row < len(items) else -1)

        self.hold(linger)
        self.move_to(target, 0.7, hover)
        self.hold(0.25)

        def choose() -> None:
            self.dropdown = None
            combo.setCurrentIndex(index)

        self.click(choose)

    def wait_for(self, done: Callable[[], bool], limit_s: float = 600) -> float:
        """Wait for background work; show it sped up (0.1 s of video per 0.4 s)."""
        started = time.perf_counter()
        while not done():
            if time.perf_counter() - started > limit_s:
                raise TimeoutError("background job took too long")
            end = time.perf_counter() + 0.4
            while time.perf_counter() < end:
                self.app.processEvents()
                time.sleep(0.01)
            self.capture()
            for _ in range(3):
                self.write()
        self.app.processEvents()
        self.capture()
        return time.perf_counter() - started

    def title_card(self, painter: Callable[[QPainter], None], seconds: float,
                   narration: str | None = None) -> None:
        """Show a full-screen card, long enough for its narration."""
        self.card = painter
        if narration:
            self.hold(0.5)
            seconds = max(seconds - 0.5, self.narrate(narration) + 1.0)
        self.hold(seconds)
        self.card = None

    def finish(self, *, failed: bool = False) -> None:
        """Close the last caption and the encoder."""
        self.live = None
        if failed:
            self.cue = None
        self.say(None)
        assert self.ff.stdin is not None
        self.ff.stdin.close()
        if self.ff.wait() != 0:
            raise RuntimeError("ffmpeg failed")


# ---------------------------------------------------------------- cards


def _font(px: int, weight: QFont.Weight = QFont.Weight.Normal, family: str = "Segoe UI") -> QFont:
    f = QFont(family)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


def intro_card(p: QPainter) -> None:
    """Opening card."""
    p.fillRect(QRect(0, 0, OUT_W, OUT_H), BG)
    p.setPen(QPen(ACCENT, 4))
    p.drawLine(QPointF(160, 470), QPointF(260, 470))
    brand = _font(110, QFont.Weight.Bold)
    brand.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 12)
    p.setFont(brand)
    p.setPen(QColor("#F2F5F8"))
    p.drawText(QPointF(152, 610), "NEXUS")
    p.setFont(_font(40))
    p.setPen(TEXT)
    p.drawText(QPointF(160, 680), "Emergency Operations Command Centre")
    p.setFont(_font(28))
    p.setPen(MUTED)
    p.drawText(QPointF(160, 760),
               "A guided walkthrough: run a simulated day, see why each unit is sent,")
    p.drawText(QPointF(160, 800), "take control of the city, and compare dispatch strategies.")


def outro_card(p: QPainter) -> None:
    """Closing card."""
    p.fillRect(QRect(0, 0, OUT_W, OUT_H), BG)
    p.setFont(_font(64, QFont.Weight.Bold))
    p.setPen(QColor("#F2F5F8"))
    p.drawText(QPointF(160, 300), "That's NEXUS")
    rows = [
        ("Command Centre", "run a simulated day and see the reason behind every dispatch"),
        ("Taking control", "report incidents, close roads, undo and redo"),
        ("Replay", "rewind any run to any moment"),
        ("Analytics", "save runs, export reports, compare V1 to V6 on the same incidents"),
        ("Algorithm Lab", "watch BFS, Dijkstra and A* find a route"),
    ]
    y = 410
    for name, text in rows:
        p.setFont(_font(32, QFont.Weight.DemiBold))
        p.setPen(ACCENT)
        p.drawText(QPointF(160, y), name)
        p.setFont(_font(32))
        p.setPen(TEXT)
        p.drawText(QPointF(470, y), text)
        y += 70
    p.setFont(_font(24))
    p.setPen(MUTED)
    p.drawText(QPointF(160, 900), "Runs fully offline. Open dist\\NEXUS\\NEXUS.exe to start.")
    p.drawText(QPointF(160, 940), "Lahore road data © OpenStreetMap contributors (ODbL 1.0).")


# ---------------------------------------------------------------- the walkthrough


def record(d: Director, win) -> None:  # type: ignore[no-untyped-def]  # noqa: C901, PLR0915
    """The walkthrough itself."""
    from nexus.algorithms.search import lower_bound
    from nexus.analytics import benchmark
    from nexus.domain.models import IncidentType, Severity, UnitStatus
    from nexus.ui.main_window import IncidentDialog
    from nexus.ui.map_view import MODE_INCIDENT, MODE_ROAD, MODE_SELECT

    c = win.controller
    centre = win.centre
    tabs = win.tabs

    def tab_point(index: int) -> QPointF:
        bar = tabs.tabBar()
        return d.child_point(bar, bar.tabRect(index).center())

    def run_sim(seconds_per_capture: float) -> Callable[[], None]:
        return lambda: c.advance(seconds_per_capture)

    def set_running(on: bool, step: float = 0.0) -> None:
        win._on_run_state(on)  # the pill and button, exactly as the real Start shows them
        d.live = run_sim(step) if on else None

    # ---------------------------------------------------------- intro
    d.title_card(intro_card, 5.5, "Welcome to NEXUS, an emergency operations command centre. "
                 "In the next few minutes you'll see how to run a simulated day, why each unit "
                 "is sent, how to take control of the city, and how to compare dispatch "
                 "strategies.")
    d.capture()

    # ---------------------------------------------------------- 1. getting started
    ch = "1 of 6 · Getting started"
    d.say("Open NEXUS by double-clicking NEXUS.exe in the dist\\NEXUS folder. "
          "Nothing to install, no account, no internet needed. This is the Command Centre.", ch)
    d.hold(1.0)
    d.show(win.scenario_box)
    d.say("Scenario picks the kind of day to simulate: a normal day, a major incident, "
          "a shortage of units, and more.")
    d.move_to(win.scenario_box)
    d.show(win.city_box)
    d.say("City switches between a generated test city and the real road network of "
          "central Lahore. Let's use Lahore.")
    d.pick(win.city_box, win.city_box.findData("lahore"))
    assert c.city == "lahore", "the city did not switch to Lahore"
    d.show(win.strategy_box)
    d.say("Dispatch is the rule that decides which unit to send: from V1, first come first "
          "served, up to V6, which also moves idle units to where calls cluster.")
    d.pick(win.strategy_box, win.strategy_box.currentIndex(), linger=1.8)
    d.show(win.speed_box)
    d.say("Speed sets how fast simulated time runs. We'll use ×64 so that things happen quickly.")
    d.pick(win.speed_box, win.speed_box.findData(64))
    assert c.speed == 64
    d.show(win.kpis)
    d.say("These five figures update live: open incidents, free units, average response time, "
          "resolved incidents, and the response time for critical calls.")
    d.move_to(QPointF(OUT_W * 0.5, d.rect_of(win.kpis).bottom() + 40))
    d.show(panel_of(centre.map))
    d.say("The map shows the city's roads. Squares are hospitals, fire stations and police "
          "stations; the legend in the corner explains every symbol.")
    d.move_to(d.rect_of(centre.map.legend, 0).center() if centre.map.legend else centre.map)

    # ---------------------------------------------------------- 2. running a simulation
    ch = "2 of 6 · Running a simulation"
    d.show(win.play_button)
    d.say("Press Start, or the Space bar, to run the simulation.", ch)
    d.move_to(win.play_button)
    d.click(lambda: set_running(True, 0.1 * c.speed))
    d.show(None)
    d.say("Emergencies appear as diamonds coloured by severity. The unit sent to each one "
          "follows the blue route on the map.")
    d.move_to(QPointF(OUT_W * 0.45, OUT_H * 0.55), 1.2)
    d.show(panel_of(centre.queue))
    d.say("The priority queue lists every open call, most urgent first, with its status "
          "and how long it has waited.")
    d.move_to(centre.queue)
    d.show(panel_of(centre.units))
    d.say("Units shows what every ambulance, fire engine and police car is doing right now.")
    d.move_to(centre.units)
    d.show(panel_of(centre.feed))
    d.say("Activity is a running log of everything that happens.")
    d.move_to(centre.feed)
    d.show(win.play_button)
    d.say("Press Pause at any time.")
    d.move_to(win.play_button)
    d.click(lambda: set_running(False))

    engine = c.engine
    ids = centre.queue._ids
    chosen = next(
        (i for i in ids if engine.incidents[i].requests
         and engine.incidents[i].requests[0].assigned_unit
         and int(engine.incidents[i].severity) <= 2),
        next((i for i in ids if engine.incidents[i].requests[0].assigned_unit), ids[0]),
    )
    row = ids.index(chosen)
    q = centre.queue
    cell = q.visualRect(q.model().index(row, 1))
    d.show(panel_of(q))
    d.say("Click any incident in the queue, or on the map, to see why that unit was sent.")
    d.move_to(d.child_point(q.viewport(), cell.center()))
    d.click(lambda: q.selectRow(row))
    d.show(panel_of(centre.explanation))
    d.say("The explanation gives the unit's arrival time, the nearest alternative it beat, "
          "and the reason in plain English.")
    d.move_to(centre.explanation, 1.0)
    d.hold(1.0)

    # ---------------------------------------------------------- 3. taking control
    ch = "3 of 6 · Taking control"
    report = centre.mode_buttons[MODE_INCIDENT]
    d.show(report)
    d.say("To report an emergency yourself, choose Report incident and click the spot "
          "on the map.", ch)
    d.move_to(report)
    d.click(report.click)
    net = engine.network
    min_x, min_y, max_x, max_y = net.bounds()
    node = net.nearest_node(min_x + 0.42 * (max_x - min_x), min_y + 0.58 * (max_y - min_y))
    n = net.nodes[node]
    d.show(centre.map)
    d.move_to(d.map_point(centre.map, n.x, n.y), 1.0)
    dialog = IncidentDialog(net.sector_of(node), win)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    dialog.setMinimumWidth(380)

    def open_dialog() -> None:
        dialog.show()
        dialog.adjustSize()
        mr = centre.map.geometry()
        mid = centre.map.mapTo(win, QPoint(mr.width() // 2, mr.height() // 2))
        d.dialog_pos = QPoint(mid.x() - dialog.width() // 2, mid.y() - dialog.height() // 2)
        d.dialog = dialog

    d.click(open_dialog)
    d.show(None)
    d.say("Choose the type and the severity, then press OK.")
    d.pick(dialog.kind, dialog.kind.findData(IncidentType.FIRE))
    d.pick(dialog.severity, dialog.severity.findData(Severity.CRITICAL))
    ok = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
    d.move_to(ok)
    before = set(engine.incidents)

    def accept() -> None:
        # Qt hands the StrEnum back as a plain str, so convert it (as
        # MainWindow._report_incident_at does).
        kind = IncidentType(dialog.kind.currentData())
        sev = Severity(dialog.severity.currentData())
        dialog.close()
        d.dialog = None
        c.add_incident(node, kind, sev)
        new_id = next(i for i in engine.incidents if i not in before)
        win._select_incident(new_id)

    d.click(accept)
    d.show(panel_of(centre.explanation))
    d.say("NEXUS sends units straight away, and the explanation shows which ones and why.")
    d.move_to(centre.explanation)
    d.hold(0.8)

    # a road on the remaining route of a unit that is on its way
    now = engine.now
    best = None
    for unit in sorted(engine.units.values(), key=lambda u: u.id):
        if unit.status is not UnitStatus.EN_ROUTE or len(unit.route) < 6:
            continue
        i = lower_bound(unit.route_times, now)
        ahead = len(unit.route) - i
        if ahead < 5:
            continue
        j = i + ahead // 2
        if best is None or ahead > best[3]:
            best = (unit, unit.route[j], unit.route[j + 1], ahead)
    assert best is not None, "no unit is en route with a long enough trip"
    unit, ru, rv, _ = best
    a, b = net.nodes[ru], net.nodes[rv]
    mid_x, mid_y = (a.x + b.x) / 2, (a.y + b.y) / 2
    ux, uy = net.nodes[unit.location_at(now)[0]].x, net.nodes[unit.location_at(now)[0]].y

    road_button = centre.mode_buttons[MODE_ROAD]
    d.show(road_button)
    d.say(f"Roads can be closed too. Unit {unit.id} is on its way to a call; let's zoom in "
          "and close a road on its route.", ch)
    d.move_to(road_button)
    d.click(road_button.click)
    view = centre.map
    s0 = view.transform().m11()
    cx0 = view.mapToScene(view.viewport().rect().center())
    target = QPointF((mid_x + ux) / 2, -(mid_y + uy) / 2)
    d.show(None)
    frames = round(1.4 * FPS)
    for k in range(frames):
        t = ease((k + 1) / frames)
        view.resetTransform()
        sc = s0 * (1 + 2.2 * t)
        view.scale(sc, sc)
        view.centerOn(cx0 + (target - cx0) * t)
        view._auto_fit = False
        d.capture()
        d.write()
    d.move_to(d.map_point(view, mid_x, mid_y), 1.0)
    log_before = len(engine.log)
    d.click(lambda: view.roadClicked.emit(ru, rv))
    assert not net.is_open(ru, rv) or not net.is_open(rv, ru), "the road did not close"
    rerouted = [e.text for e in engine.log[log_before:] if e.kind == "reroute"]
    print("closure log:", [e.text for e in engine.log[log_before:]])
    d.say("The closed road turns red, and the unit re-routes around it immediately. "
          "The Activity log records the new route." if rerouted else
          "The closed road turns red. Units plan their routes around it from now on.")
    d.cursor_on = False
    set_running(True, 0.05 * c.speed)
    d.hold(4.0)
    set_running(False)
    d.cursor_on = True

    d.show(win.undo_button)
    d.say("Undo and Redo, or Ctrl+Z and Ctrl+Y, reverse road closures and reported incidents. "
          "Undo now reopens the road.")
    d.move_to(win.undo_button)
    d.click(win.undo_button.click)
    assert net.is_open(ru, rv), "undo did not reopen the road"
    d.show(centre.fit_button)
    d.say("Fit, or the F key, shows the whole city again.")
    d.move_to(centre.fit_button)
    d.click(centre.fit_button.click)
    select = centre.mode_buttons[MODE_SELECT]
    select.click()

    d.show(None)
    d.say("Let's fast-forward one hour of simulated time.")
    d.cursor_on = False
    set_running(True, 120.0)
    d.hold(3.0)
    set_running(False)
    d.cursor_on = True
    d.show(centre.heat_button)
    d.say("Heat map shows where incidents have clustered so far: useful for deciding where "
          "units should wait.")
    d.move_to(centre.heat_button)
    d.click(centre.heat_button.click)
    d.show(centre.map)
    d.move_to(QPointF(OUT_W * 0.42, OUT_H * 0.5), 1.0)
    d.hold(1.5)
    d.move_to(centre.heat_button)
    d.click(centre.heat_button.click)

    # ---------------------------------------------------------- 4. replay
    ch = "4 of 6 · Replay"
    replay = win.replay
    replay.refresh_sources()
    d.show(None)
    d.say("The Replay tab rewinds a run.", ch)
    d.move_to(tab_point(2))
    d.click(lambda: tabs.setCurrentIndex(2))
    d.show(d.union(replay.source_box, replay.load_button))
    d.say("Choose the current run or any saved run, then press Load.")
    d.move_to(replay.load_button)
    d.click(replay.load_button.click)
    assert replay.data is not None

    slider = replay.slider

    def handle_point() -> QPointF:
        opt = QStyleOptionSlider()
        slider.initStyleOption(opt)
        r = slider.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, slider
        )
        return d.child_point(slider, r.center())

    d.show(panel_of(replay.map))
    d.say("Drag the slider to any moment. The map shows where every unit was, and the list "
          "on the right shows the decisions made up to then.")
    d.move_to(handle_point())
    top = slider.maximum()
    frames = round(7 * FPS)
    for k in range(frames):
        if k % LIVE_EVERY == 0:
            slider.setValue(int(top * ease((k + 1) / frames) * 0.85))
            d.capture()
            d.cursor = handle_point()
        d.write()
    d.show(panel_of(replay.decision_list))
    d.say("Each entry gives the time, the incident, the unit sent and the reason.")
    d.move_to(replay.decision_list)

    # ---------------------------------------------------------- 5. analytics
    ch = "5 of 6 · Analytics"
    an = win.analytics
    d.show(None)
    d.say("Analytics keeps a history of runs and compares strategies.", ch)
    d.move_to(tab_point(3))
    d.click(lambda: tabs.setCurrentIndex(3))
    d.show(an.save_button)
    d.say("Save current run stores this run in the built-in database.")
    d.move_to(an.save_button)
    d.click(an.save_button.click)
    assert an.runs_table.rowCount() >= 1, "the run was not saved"
    d.show(d.union(an.runs_table, an.type_table))
    d.say("Saved runs are listed here. Select one to see its average response time for each "
          "type of incident.")
    d.move_to(an.type_table)
    d.show(d.union(an.html_button, an.csv_button))
    d.say("Export report creates an after-action report as a web page you can share. "
          "Export CSV gives the incident table for Excel.")
    d.move_to(an.html_button)
    d.show(panel_of(an.plot))
    d.say("Compare V1–V6 runs every dispatch rule on exactly the same incidents, so the "
          "comparison is fair.")
    d.move_to(an.compare_button)
    d.click(an.compare_button.click)
    d.say("It runs in the background (shown sped up here), so the window stays usable.")
    d.cursor_on = False
    took = d.wait_for(lambda: not an.comparison_running() and bool(an.last_comparison))
    print(f"comparison took {took:.0f} s")
    rows = {r["strategy"]: r for r in an.last_comparison}
    best_key = min(rows, key=lambda k: rows[k]["mean_response_min"])
    crit_key = min(rows, key=lambda k: rows[k]["critical_mean_min"])
    print({k: (round(r["mean_response_min"], 2), round(r["critical_mean_min"], 2))
           for k, r in rows.items()})
    d.cursor_on = True
    d.show(d.union(an.plot, an.compare_table))
    text = (
        f"Shorter bars are better. On this scenario {best_key.upper()} had the lowest average "
        f"response, {rows[best_key]['mean_response_min']:.1f} min, against "
        f"{rows['v1']['mean_response_min']:.1f} min for V1."
    )
    if crit_key != best_key:
        text += (f" {crit_key.upper()} reached critical calls fastest "
                 f"({rows[crit_key]['critical_mean_min']:.1f} min).")
    d.say(text)
    d.move_to(an.plot, 1.0)
    d.say("The table gives the exact figures, including how much work each rule did.")
    d.move_to(an.compare_table)

    # ---------------------------------------------------------- 6. algorithm lab
    ch = "6 of 6 · Algorithm Lab"
    lab = win.lab
    d.show(None)
    d.say("The Algorithm Lab shows how NEXUS finds routes, on a private copy of the city.", ch)
    d.move_to(tab_point(1))
    d.click(lambda: tabs.setCurrentIndex(1))
    d.show(d.union(lab.pick_button, lab.hint))
    d.say("Click two junctions to set a start and a goal, or press Random pair. "
          "Block road closes roads in this copy only.")
    d.move_to(lab.random_button)
    d.click(lab.random_button.click)
    compare = {r["algorithm"]: r for r in benchmark.compare_routing(lab.network, lab.source,
                                                                    lab.goal)}
    print({k: (v["explored"], round(v["cost_min"], 3)) for k, v in compare.items()})
    per_capture = max(1, math.ceil(compare["Dijkstra"]["explored"] / 75))

    def play_search(index_name: str, caption: str) -> None:
        d.show(d.union(lab.algorithm_box, lab.reset_button))
        d.pick(lab.algorithm_box, lab.algorithm_box.findData(index_name))
        d.say(caption)
        d.move_to(lab.play_button)

        def start() -> None:
            lab.play_button.setText("Pause")
            d.live = lambda: lab.step(per_capture)

        d.click(start)
        d.show(panel_of(lab.map))
        d.move_to(QPointF(d.rect_of(lab.map).center().x(), d.rect_of(lab.map).bottom() - 60))
        guard = 0
        while lab.result is None and guard < 400:
            d.hold(LIVE_EVERY / FPS)
            guard += 1
        d.live = None
        lab.pause()
        d.capture()
        d.hold(1.2)

    play_search("Dijkstra", "Choose BFS, Dijkstra or A*, then press Play to watch the search "
                "spread one junction at a time. Dijkstra spreads evenly in every direction.")
    d.show(d.union(*lab.stat_labels.values()))
    d.say(f"Dijkstra settled {compare['Dijkstra']['explored']:,} junctions to find the "
          f"fastest route, {compare['Dijkstra']['cost_min']:.1f} min.")
    d.move_to(lab.stat_labels["cost"])
    play_search("A*", "A* also uses the straight-line distance to the goal, so the search "
                "leans towards it.")
    same = abs(compare["A*"]["cost_min"] - compare["Dijkstra"]["cost_min"]) < 1e-6
    d.show(lab.compare_table)
    d.move_to(lab.compare_button)
    d.click(lab.compare_button.click)
    d.say(
        f"Compare runs all three on the same trip. A* found "
        f"{'the same' if same else 'a'} {compare['A*']['cost_min']:.1f} min route "
        f"{'as Dijkstra ' if same else ''}while settling only "
        f"{compare['A*']['explored']:,} junctions instead of "
        f"{compare['Dijkstra']['explored']:,}."
    )
    d.move_to(lab.compare_table)
    d.show(panel_of(lab.plot))
    d.say("Benchmarks repeat the measured experiments behind the project report, on a "
          "background thread.")
    d.pick(lab.experiment_box, lab.experiment_box.findData("e4"))
    d.move_to(lab.run_button)
    d.click(lab.run_button.click)
    d.wait_for(lambda: not lab.benchmark_running() and bool(lab.last_rows))
    d.move_to(lab.plot)
    d.hold(1.5)

    # ---------------------------------------------------------- outro
    d.say(None)
    d.focus = None
    d.title_card(outro_card, 7.0, "That's NEXUS. It runs fully offline: just open NEXUS.exe "
                 "to start.")


def add_voice_over(video: Path, clips: list[tuple[int, Path]], out: Path) -> None:
    """Place each narration clip at its start time and mux the track with the video."""
    args = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video)]
    parts, labels = [], ""
    for k, (frame, path) in enumerate(clips, 1):
        args += ["-i", str(path)]
        ms = round(frame * 1000 / FPS)
        parts.append(f"[{k}:a]aresample=48000,adelay={ms}:all=1[a{k}]")
        labels += f"[a{k}]"
    parts.append(f"{labels}amix=inputs={len(clips)}:normalize=0:dropout_transition=0,apad[aout]")
    args += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
             "-movflags", "+faststart", str(out)]
    subprocess.run(args, check=True)


def write_sidecars(d: Director) -> None:
    """Subtitles and a timed script for a voice-over."""
    srt = []
    for n, (start, end, _chapter, text) in enumerate(d.cues, 1):
        srt.append(f"{n}\n{stamp(start)} --> {stamp(end)}\n{text}\n")
    (OUT_DIR / "NEXUS_walkthrough.srt").write_text("\n".join(srt), encoding="utf-8")
    lines = [
        "# NEXUS walkthrough: narration script",
        "",
        "The captions of `NEXUS_walkthrough.mp4`, with the time each one appears. "
        "Read them aloud at these times to record a voice-over.",
        "",
    ]
    chapter = None
    chapter_seen = False
    for start, _end, ch, text in d.cues:
        if ch != chapter:
            chapter = ch
            lines += ([""] if chapter_seen else []) + [f"## {ch}", ""]
            chapter_seen = True
        lines.append(f"- **{stamp(start, '.')[3:8]}**  {text}")
    lines.append("")
    (OUT_DIR / "NEXUS_walkthrough_script.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    """Build the window, record the walkthrough and write the files."""
    random.seed(7)
    sys.path.insert(0, str(ROOT / "src"))
    app = QApplication(sys.argv)
    from nexus.ui import theme
    from nexus.ui.main_window import MainWindow

    app.setStyleSheet(theme.STYLESHEET)
    for name in ("warning", "critical", "information"):
        setattr(QMessageBox, name, staticmethod(_fail_on_dialog))
    win = MainWindow()
    win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    win.resize(WIN_W, WIN_H)
    win.show()
    app.processEvents()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "NEXUS_walkthrough.mp4"
    silent = OUT_DIR / "NEXUS_walkthrough.silent.mp4"
    d = Director(app, win, silent)
    started = time.perf_counter()
    try:
        record(d, win)
    except BaseException:
        d.finish(failed=True)
        silent.unlink(missing_ok=True)
        raise
    d.finish()
    assert not win.controller.timer.isActive(), "the real clock was started"
    if d.clips:
        add_voice_over(silent, d.clips, out)
        silent.unlink()
    else:
        silent.replace(out)
    write_sidecars(d)
    win.close()
    print(f"{out} · {d.frame} frames · {d.frame / FPS:.1f} s of video · "
          f"rendered in {time.perf_counter() - started:.0f} s")
    if ERRORS:
        print("Message boxes raised during recording:", *ERRORS, sep="\n  ")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
