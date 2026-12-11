"""Layering rule from CODING_STANDARDS.md: only nexus.ui may import Qt."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "nexus"
CORE_PACKAGES = ["algorithms", "domain", "simulation", "dispatch", "persistence", "analytics"]
FORBIDDEN = ("PySide6", "pyqtgraph")


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_core_packages_never_import_qt():
    offenders = []
    for package in CORE_PACKAGES:
        for file in (SRC / package).rglob("*.py"):
            bad = [m for m in _imports(file) if m.split(".")[0] in FORBIDDEN]
            if bad:
                offenders.append(f"{file.name}: {bad}")
    assert offenders == []


def test_no_print_in_source():
    offenders = []
    for file in SRC.rglob("*.py"):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "print"
            ):
                offenders.append(f"{file.name}:{node.lineno}")
    assert offenders == []
