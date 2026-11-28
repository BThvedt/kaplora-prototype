---
paths:
  - "pipeline/**/*.py"
  - "api/**/*.py"
---

# Python conventions

## Environment
- Python 3.11+, managed with uv. Run tests from `pipeline/` with `pytest`
  (venv active) or `uv run pytest`.
- Dependencies go in `pyproject.toml`; ask before adding one. No runtime
  dependency may be added to `kaplora/rules/` or `kaplora/diseases/`; those
  stay pure Python.

## Structure
- `kaplora/timeline.py`: the `Event` dataclass. Rules and disease modules
  take `list[Event]` or plain values; never pandas, never a DB cursor.
- `kaplora/rules/`: one module per rule, each with a `*_RULE_VERSION`
  constant and the numbered rule in the module docstring, mirrored in
  `docs/rules/`.
- `kaplora/diseases/`: one module per disease, reached only through
  `diseases.get(name)`. Nothing outside this package imports a disease
  module directly.
- `kaplora/genie/`: source-specific column maps and transforms. Column names
  appear only in `columns.py`.
- Tests live in `kaplora/tests/`, one file per module under test, named
  `test_<module>.py`.

## Style
- Type hints on every function signature. `X | None`, not `Optional[X]`.
- Dataclasses for records; `frozen=True` unless mutation during construction
  is needed, and then say so in a comment.
- Pure functions raise `ValueError` on malformed input rather than guessing.
- Days are `int` offsets from index diagnosis. Never introduce a `date` or
  `datetime` into a rule or disease module.
- No print statements in library code; loaders use `click.echo` or logging.
- Keep modules under ~150 lines; propose a split before exceeding it.

## Tests
- Test first for any pure function. Use `pytest.mark.parametrize` for rule
  tables so a failure names the case.
- Use real source strings from GENIE ("Score of 1+", "Positive") as inputs
  so tests document the data.
- Each clinical decision in a test gets a one-line comment saying why.
- A test that fails after an implementation change is a finding about the
  implementation; do not edit the test to pass without raising it first.