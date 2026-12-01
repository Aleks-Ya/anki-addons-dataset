# Setup

## Install
The released command comes from PyPI:

```bash
pip install anki-addons-dataset
```

Or with [uv](https://docs.astral.sh/uv/):

```bash
uv tool install anki-addons-dataset   # install the command
uvx anki-addons-dataset info          # or run it once, without installing
```

Either way this provides the `anki-addons-dataset` command. To run the working sources instead, set
up the virtual environment below.

## Set up a Python virtual environment
The project is managed by [uv](https://docs.astral.sh/uv/).

1. Install uv: `brew install uv`
2. Create the virtual environment and install all dependencies: `uv sync`

`uv sync` creates `.venv/` using the Python version pinned in `.python-version` (downloading that
interpreter if needed), installs the project in editable mode, and installs the `dev` dependency
group — all resolved from the committed `uv.lock`, so every machine gets identical versions.

Prefix commands with `uv run` (e.g. `uv run pytest`) to use that environment without activating it,
or activate it the usual way with `source .venv/bin/activate`.

## Upgrade dependencies
Upgrade all dependencies to their latest allowed versions (refreshes `uv.lock`): `./uv_update.sh`
