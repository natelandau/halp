# halp

CLI that indexes the aliases, functions, and exports in the user's dotfiles into SQLite and makes them searchable. PyPI package `halper`, import `halper`, command `halp`.

## Commands

- `uv run duty test`: all tests. `already passed` means they passed on this code; do not rerun.
- `uv run duty test -k PATTERN`: matching tests only.
- `uv run duty lint`: ruff, ty, typos, and the prek hooks.
- `uv run ruff format src tests duties.py`: format.
- `uv run halp`: run the CLI.

Run tests through `duty test`, not bare `pytest`. Before changing the test gate in `duties.py`, run `uv run gate-cache --skill`.
