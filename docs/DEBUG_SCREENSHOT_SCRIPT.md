# Debugger screenshots for Presentation 2 (about 30 minutes)

> **Already in the deck:** Presentation 2 shows a real debugger session for D1, D2, D3 and D6, recorded with pdb on the same target and breakpoint (`python tools/capture_debug_session.py` writes `deliverables/figures/debug_D*.png`). If you save VS Code screenshots as described below and rebuild the deck (`node tools/decks/build_decks.js`), your screenshots replace them automatically.

These screenshots must be taken by you, on your own machine, in VS Code. Each one shows a debugging feature the presentation talks about. Save them as `deliverables/screenshots/D1.png` to `D8.png`. Slide numbers refer to Presentation 2.

**Setup (once)**
1. Open the `NEXUS` folder in VS Code and install the **Python** and **Python Debugger** extensions (Microsoft).
2. Press `Ctrl+Shift+P` → *Python: Select Interpreter* → choose `.venv`.
3. The debug configurations are already in `.vscode/launch.json`. Open the Run and Debug view (`Ctrl+Shift+D`) to see them.

---

### D1: Breakpoint and Variables panel (slide 5)
1. Open `src/nexus/dispatch/strategies.py`. Find `class HungarianDispatch` → method `allocate`.
2. Click in the gutter next to the line `batch = pending[: self.max_batch]` to set a **red breakpoint**.
3. Choose **NEXUS: debug one dispatch scenario (no GUI)** and press `F5`.
4. When it stops, expand `pending` and `units` in the **Variables** panel.
5. **Screenshot:** the editor with the highlighted line, plus the Variables panel showing the requests and units.

### D2: Watch expressions (slide 5)
1. Still stopped there, in the **Watch** panel add:
   - `len(pending)`
   - `[r.severity.label for r in pending]`
   - `[u.id for u in units]`
2. **Screenshot:** the Watch panel showing the values.

### D3: Step Over / Step Into and the Call Stack (slide 6)
1. Press `F10` (Step Over) until the line `plan = solve_with_unserved(cost, unserved)` is highlighted, then press `F11` (Step Into).
2. You are now inside `algorithms/assignment.py`.
3. **Screenshot:** the **Call Stack** panel showing `solve_with_unserved` ← `allocate` ← `_dispatch` ← `run_until` ← `main`, plus the debug toolbar.

### D4: Conditional breakpoint (slide 6)
1. Remove the breakpoints (`Ctrl+Shift+F9`). In `strategies.py`, find the line in `HungarianDispatch.allocate` where the reason text is built (`global_reason`).
2. Right-click the gutter → **Add Conditional Breakpoint** → expression: `request.severity.name == "CRITICAL"`.
3. Press `F5`. It now stops only for critical requests.
4. **Screenshot:** the breakpoint condition box, or the editor stopped with `request` expanded showing `CRITICAL`.

### D5: Logpoint, debugging without editing code (slide 7)
1. Right-click the gutter at the start of `SimulationEngine._send` (`simulation/engine.py`) → **Add Logpoint** → message: `send {assignment.unit.id} to {assignment.request.incident_id}`.
2. Run the same configuration. The messages appear in the **Debug Console** without any `print` in the code.
3. **Screenshot:** the Debug Console listing the logpoint messages.

### D6: Debug Console evaluation (slide 7)
1. Stop at the D1 breakpoint again and type these in the **Debug Console**:
   - `ctx.now / 60`
   - `routing.travel_times_to(ctx.network, pending[0].node, ctx.now)[0][units[0].current_node] / 60`
2. **Screenshot:** the evaluated answers. This is the ETA, in minutes, of the first unit to the first incident.

### D7: Debugging a failing test (slide 9)
1. Open `tests/integration/test_dispatch.py` and find a test named `test_d003...` (the aging regression test).
2. To show how the bug was caught, temporarily change `int(Severity.HIGH)` to `int(Severity.CRITICAL)` in the last line of `Request.effective_rank` in `domain/models.py`.
3. Right-click the test's green triangle in the gutter → **Debug Test**. It fails, and the debugger stops at the failing `assert`.
4. **Screenshot:** the failed assertion, with the local variables showing the wrong rank.
5. **Undo the change** (`Ctrl+Z`) and re-run, so the test passes again.

### D8: Exception breakpoint (slide 8)
1. In the Run and Debug view, under **Breakpoints**, tick **Raised Exceptions**.
2. Run **NEXUS: debug current test file** with `tests/unit/test_routing.py` open. It stops where a `ValidationError` is raised (the test deliberately gives the code an invalid value).
3. **Screenshot:** the editor stopped on the `raise` line, with the exception shown.
4. Untick **Raised Exceptions** afterwards.

---

**Optional, for the testing slide:** in the **Testing** view (beaker icon), click *Run All Tests* and take a screenshot of the green tree (over 960 tests).
