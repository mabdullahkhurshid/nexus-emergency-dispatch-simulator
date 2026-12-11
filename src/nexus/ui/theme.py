"""Colours, fonts and the Qt stylesheet of the command centre.

A dark, low-glare palette (operations rooms are dimly lit) with colour reserved
for meaning: severity (red > orange > yellow > grey) and unit type. The QSS
stylesheet is the declarative part of the UI: it states *what* widgets look
like, and Qt works out how to paint them.
"""

from __future__ import annotations

# --------------------------------------------------------------- surfaces & text
BG = "#0E1217"
PANEL = "#151B22"
PANEL_ALT = "#1A222B"
BORDER = "#26303B"
TEXT = "#D8DEE6"
MUTED = "#8B97A6"
ACCENT = "#4FA3D1"  # interactive elements (selection, focus, primary button)

# --------------------------------------------------------------- map
MAP_BG = "#0B0F14"
ROAD = {"arterial": "#5A6879", "collector": "#3C4756", "local": "#2A333E"}
ROAD_WIDTH = {"arterial": 3.2, "collector": 2.1, "local": 1.2}
CLOSED = "#F04B4B"
SECTOR_LINE = "#1C242E"
SECTOR_LABEL = "#3A4655"
ROUTE = "#4FA3D1"

# --------------------------------------------------------------- meaning
SEVERITY = {1: "#F04B4B", 2: "#F5843B", 3: "#E8C547", 4: "#8B97A6"}
SEVERITY_NAME = {1: "Critical", 2: "High", 3: "Moderate", 4: "Low"}
UNIT = {"ambulance": "#34C3A0", "fire_engine": "#F59E3B", "police": "#6C8CF5"}
STATUS = {
    "available": "#34C3A0",
    "en_route": "#4FA3D1",
    "on_scene": "#F5843B",
    "returning": "#8B97A6",
}
STATUS_NAME = {
    "available": "Available",
    "en_route": "En route",
    "on_scene": "On scene",
    "returning": "Returning",
}

FONT_UI = "Segoe UI"
FONT_MONO = "Consolas"

STYLESHEET = f"""
QWidget {{
    background: {BG};
    color: {TEXT};
    font-family: "{FONT_UI}";
    font-size: 10pt;
}}
QMainWindow::separator {{ background: {BORDER}; width: 1px; height: 1px; }}
QFrame#Panel, QWidget#Panel {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 6px;
}}
QLabel#PanelTitle {{
    color: {TEXT};
    font-size: 10pt;
    font-weight: 600;
    background: transparent;
    padding: 2px 0;
}}
QLabel#Muted {{ color: {MUTED}; background: transparent; }}
QLabel#KpiValue {{
    font-family: "{FONT_MONO}";
    font-size: 19pt;
    font-weight: 600;
    background: transparent;
}}
QLabel#KpiLabel {{ color: {MUTED}; font-size: 9pt; background: transparent; }}
QLabel#Clock {{
    font-family: "{FONT_MONO}";
    font-size: 15pt;
    font-weight: 600;
    background: transparent;
}}
QLabel#Brand {{
    font-size: 15pt;
    font-weight: 700;
    letter-spacing: 3px;
    background: transparent;
}}
QPushButton {{
    background: {PANEL_ALT};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 5px 12px;
}}
QPushButton:hover {{ border-color: {MUTED}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled {{ color: #55606D; border-color: {BORDER}; }}
QPushButton:checked {{ border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {ACCENT}; }}
QPushButton#Primary {{
    background: {ACCENT}; color: #0B1520; border-color: {ACCENT}; font-weight: 600;
}}
QPushButton#Primary:hover {{ background: #67B3DC; }}
QPushButton#Primary:disabled {{
    background: {PANEL_ALT}; color: #55606D; border-color: {BORDER}; font-weight: 400;
}}
QComboBox, QSpinBox {{
    background: {PANEL_ALT};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 4px 8px;
    min-height: 20px;
}}
QComboBox QAbstractItemView {{
    background: {PANEL_ALT};
    border: 1px solid {BORDER};
    selection-background-color: #23384A;
}}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 8px 16px;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTableWidget, QTreeWidget, QListWidget, QTextBrowser {{
    background: {PANEL};
    border: none;
    gridline-color: {BORDER};
    selection-background-color: #23384A;
    selection-color: {TEXT};
    alternate-background-color: {PANEL_ALT};
}}
QTableView::item {{ border: none; padding: 0 4px; }}
QTableView::item:selected {{ background: #23384A; color: {TEXT}; }}
QHeaderView {{ background: {PANEL}; border: none; }}
QHeaderView::section {{
    background: {PANEL};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 4px 6px;
    font-size: 9pt;
}}
QScrollBar:vertical {{ background: {PANEL}; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: {PANEL}; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 4px; min-width: 24px; }}
QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: {ACCENT}; width: 14px; height: 14px; margin: -6px 0; border-radius: 7px;
}}
QProgressBar {{
    background: {PANEL_ALT}; border: 1px solid {BORDER}; border-radius: 4px;
    text-align: center; height: 14px;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QToolTip {{ background: {PANEL_ALT}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}
QSplitter::handle {{ background: {BG}; }}
QCheckBox {{ background: transparent; spacing: 6px; }}
QMessageBox {{ background: {PANEL}; }}
"""
