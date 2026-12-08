# Game Garden Studio

An early, supervised foundation for a system that helps plan, build, test, and package small games. The first milestone is intentionally modest: keep a local project catalog and record feedback before adding AI-generated code or automated Godot operations.

## Requirements

- Python 3.10 or newer
- No third-party runtime packages for the initial CLI
- Godot and Gemini are not connected yet

## Run from the repository

```bash
python3 --version
godot --version  # or: godot4 --version
python3 -m game_garden init
python3 -m game_garden project create "First Game" --description "A tiny arcade prototype"
python3 -m game_garden project list
```

If the `godot` command is not found, try `godot4 --version` or check how Godot was installed. The CLI currently records project information only; it does not launch Godot or run generated code.

## Install the command

Optional: install the package in an isolated virtual environment so `game-garden` is available as a command.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
game-garden init
game-garden project list
```

## Local data

By default, the SQLite database is stored at `.game_garden/studio.db` in the current working directory. Set `GAME_GARDEN_HOME` to use another directory:

```bash
export GAME_GARDEN_HOME="$HOME/.local/share/game-garden"
```

The database and generated project data are local and should not be committed. The `.gitignore` excludes the default data directory and common SQLite files.

## Current commands

```text
game-garden init
game-garden project create NAME [--description TEXT] [--path PATH]
game-garden project list
game-garden project show PROJECT_ID
game-garden feedback add PROJECT_ID TEXT [--category CATEGORY] [--for-future]
game-garden feedback list [PROJECT_ID]
```

Feedback is stored as data for later use; this version does not train a model or automatically apply preferences. AI provider integration, Godot project generation, testing, and Android export will be added only after the basic workflow is verified.

## Run tests

```bash
python3 -m unittest discover -s tests -v
```
