# Game Garden Studio

An early, supervised foundation for planning and developing small games. Gemini can generate design briefs and portfolio-aware proposals for **new standalone games**; only explicitly approved proposals are published as GitHub issues. The issue is an implementation handoff, not permission to merge unreviewed code.

## Requirements and setup

- Python 3.10 or newer
- Godot 4.4.1 (verified on Debian 12 x86_64; Godot is not yet invoked by the Python workflow)
- Gemini API key for AI brief/proposal generation
- GitHub token with Issues: write permission to publish approved proposals

```bash
cd ~/game_garden_studio
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python3 -m unittest discover -s tests -v
python -m game_garden init
```

Configure Gemini locally; never put API keys in source or commit them:

```bash
export GEMINI_API_KEY='your-key-here'
export GEMINI_MODEL='gemini-2.5-flash' # optional override
```

For GitHub issue publishing, configure a fine-grained token with Issues: Read and write permission for the target repository:

```bash
export GH_TOKEN='your-token-here'
export GITHUB_REPOSITORY='sscott365/game_garden_studio'
```

## Workflow

List the portfolio and optionally save preferences that should apply to future games:

```bash
python -m game_garden project list
python -m game_garden feedback add 1 "Keep new games distinct from the existing space-rescue game" --category direction --for-future
```

Generate a new-game proposal without a project ID. The portfolio is sent as context so the proposal can avoid repeating existing games. The proposal must name a new project and directory under `projects/<slug>`; it is not an update to an existing game.

```bash
python -m game_garden proposal generate
python -m game_garden proposal list
```

Review the proposal before approving that exact ID. Approval publishes a GitHub issue whose instructions explicitly require a new independent project and prohibit editing existing game folders:

```bash
python -m game_garden proposal approve PROPOSAL_ID
```

Proposal generation uses Gemini API quota. Generation does not publish an issue. Approval publishes the selected proposal as an issue using `GH_TOKEN` (or `GITHUB_TOKEN`) and `GITHUB_REPOSITORY` (or `--repo owner/name`). The coding agent should create a pull request and report tests honestly.

Existing project-specific design briefs remain available:

```bash
python -m game_garden brief generate PROJECT_ID
python -m game_garden brief list PROJECT_ID
```

## Project and feedback commands

```text
game-garden init
game-garden project create NAME [--description TEXT] [--path PATH]
game-garden project list
game-garden project show PROJECT_ID
game-garden feedback add PROJECT_ID TEXT [--category CATEGORY] [--for-future]
game-garden feedback list [PROJECT_ID]
game-garden brief generate PROJECT_ID
game-garden brief list PROJECT_ID
game-garden proposal generate
game-garden proposal list [PROJECT_ID]
game-garden proposal approve PROPOSAL_ID [--repo OWNER/NAME]
```

By default, the SQLite database is stored at `.game_garden/studio.db` in the current working directory. Set `GAME_GARDEN_HOME` to use another directory. Project directories default to `projects/<slug>`. Local database data is excluded by `.gitignore`.

```bash
export GAME_GARDEN_HOME="$HOME/.local/share/game-garden"
```

Run tests with `python3 -m unittest discover -s tests -v`. This workflow generates and reviews text only; it does not generate Godot projects, run gameplay tests, or export Android builds.
