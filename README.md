# Game Garden Studio

An early, supervised foundation for a system that helps plan, build, test, and package small games. The first AI milestone generates and stores design briefs; it does not generate or execute game code.

## Requirements

- Python 3.10 or newer
- Godot 4.4.1 is currently verified on the developer's Debian 12 x86_64 environment
- Gemini API key for AI brief generation

## Setup

```bash
cd ~/game_garden_studio
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python3 -m unittest discover -s tests -v
python -m game_garden init
```

The Gemini SDK (`google-genai`) is installed with the package. Obtain an API key through Google AI Studio and set it in your shell; never paste it into source code or commit it:

```bash
export GEMINI_API_KEY='your-key-here'
# Optional override if the default model is unavailable for your account:
export GEMINI_MODEL='gemini-2.5-flash'
```

You may add the export lines to `~/.bashrc` for later terminals, but avoid putting the key into a tracked file. If you have enabled shell history, consider disabling history before typing a secret, or use a local untracked environment file and a tool such as `direnv`.

## First workflow

```bash
python -m game_garden project list
python -m game_garden feedback add 1 "Keep the first playable simple" --category scope --for-future
python -m game_garden brief generate 1
python -m game_garden brief list 1
```

`brief generate` makes an external Gemini API request and may use your account's quota. It sends the project name, description, and feedback marked `--for-future`. The response is stored in the local SQLite database. Review it before using it. This stage generates text only: it does not create files from model output, write game code, or execute anything.

If you have not created a project yet:

```bash
python -m game_garden project create "First Game" --description "A tiny arcade prototype"
```

## Local data

By default, the SQLite database is stored at `.game_garden/studio.db` in the current working directory. Set `GAME_GARDEN_HOME` to use another directory:

```bash
export GAME_GARDEN_HOME="$HOME/.local/share/game-garden"
```

Project directories default to `projects/<slug>`. The database and project data are local and excluded by `.gitignore`.

## Current commands

```text
game-garden init
game-garden project create NAME [--description TEXT] [--path PATH]
game-garden project list
game-garden project show PROJECT_ID
game-garden feedback add PROJECT_ID TEXT [--category CATEGORY] [--for-future]
game-garden feedback list [PROJECT_ID]
game-garden brief generate PROJECT_ID
game-garden brief list PROJECT_ID
```

Feedback is saved as guidance; this version does not train a model. Godot project generation, automated testing, and Android export are not implemented yet.

## Godot

Check your installation with `godot --version`. Godot is not yet invoked by the Python workflow.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
