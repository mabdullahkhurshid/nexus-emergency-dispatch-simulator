# NEXUS Coding Standards

These rules apply to every file in `src/nexus` and `tests`. Most of them are checked automatically, so they don't depend on someone remembering them.

| Area | Rule | Checked by |
|---|---|---|
| Layout | PEP 8; maximum line length 99; 4-space indents | `ruff check`, `ruff format` |
| Imports | standard library, then third-party, then `nexus`, sorted alphabetically; no wildcard imports | ruff `I`, `F403` |
| Naming | `snake_case` functions and variables · `PascalCase` classes · `UPPER_CASE` constants · `_leading_underscore` for private members · Qt slots start with `on_`. **Exception, UI only:** Qt signals use Qt's camelCase (`roadClicked`) and overridden Qt event handlers keep Qt's names (`mousePressEvent`), so code reads consistently with the Qt documentation | ruff `N` (N802/N815 relaxed in `ui/` only) + code review |
| Overriding | never give a method the same name as an inherited Qt method unless overriding it on purpose (see defect D-004: `reset`) | code review + GUI tests |
| Docstrings | PEP 257: every module, public class and public function has one. The first line is a one-sentence summary in the imperative mood | ruff `D` |
| Type hints | every function signature has full annotations; core packages pass `mypy --strict` | mypy |
| Comments | explain **why**, not what. Every algorithm states its complexity and cites its source | code review |
| Constants | no unexplained "magic numbers" in logic: business values live in `config.py` | code review |
| Layering | `algorithms`, `domain`, `simulation` and `dispatch` never import Qt. Only `ui/` imports PySide6 | test `test_architecture.py` |
| Errors | raise a subclass of `NexusError` with a `user_message`; never `except Exception: pass` | ruff `B`, code review |
| Logging | use `logging.getLogger(__name__)`; log counts and IDs, never full data dumps; no `print()` in `src/` | code review |
| Determinism | all randomness goes through a seeded `random.Random` passed in, never the global `random` module | code review + `SIM-03` |
| Tests | every bug fix comes with a regression test that is seen to fail before the fix | `DEFECT_LOG.md` |
| Version control | small commits; messages say *why* in the imperative mood (`Fix: ...`, `Add ...`); a tag at each phase gate | Git history |

**Before every commit:**

```
ruff check src tests  &&  ruff format --check src tests  &&  mypy  &&  pytest
```
