# Game Garden Studio

An early, supervised foundation for a system that helps plan, build, test, and package small games. Gemini can generate design briefs and development proposals; approved proposals can be published as GitHub issues. The issue is a handoff for a coding agent, not an instruction to merge unreviewed code.

## Requirements

- Python 3.10 or newer
- Godot 4.4.1 is currently verified on the developer's Debian 12 x86_64 environment
- Gemini API key for AI brief/proposal generation
- GitHub token with Issues: write permission to publish approved proposals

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

For GitHub issue publishing, create a fine-grained personal access token limited to the target repository with **Issues: Read and write** permission (and metadata access), then configure it locally. Do not commit the token:

```bash
export GH_TOKEN='your-token-here'
export GITHUB_REPOSITORY='sscott365/game_garden_studio'
```

You may add the export lines to `~/.bashrc` for later terminals, but avoid putting secrets into tracked files. If shell history is enabled, consider disabling history before typing a secret.

## First workflow

```bash
python -m game_garden project list
python -m game_garden feedback add 1 "Keep the first playable simple" --category scope --for-future
python -m game_garden brief generate 1
python -m game_garden brief list 1
```

`brief generate` makes an external Gemini API request and may use your account's quota. It sends the project name, description, and feedback marked `--for-future`, plus feedback specific to the project. The response is stored in the local database.

## Proposal approval and GitHub handoff

Gemini can propose both a new gameplay idea and its design/implementation brief. It saves the output locally as **pending**; generation never publishes an issue. Review the saved proposal and explicitly approve it to create the GitHub issue:

```bash
python -m game_garden proposal generate 1
python -m game_garden proposal list 1
# Read the proposal above, then approve that exact proposal ID:
python -m game_garden proposal approve 1
```

The approval command is the explicit human approval step. It automatically creates one GitHub issue using `GH_TOKEN` (or `GITHUB_TOKEN`) and `GITHUB_REPOSITORY` (or `--repo owner/name`), then records the issue URL locally. An already-submitted proposal cannot be approved a second time through the CLI. If issue creation succeeds but the local database update fails, check the repository's issues before retrying to avoid a duplicate.

The issue includes the idea, design brief, acceptance criteria, test plan, and a reminder that a coding agent should create a pull request and report test results honestly. This CLI does not start a coding agent, run Godot, or merge a pull request yet; those are separate future integrations.

## If you have not created a project yet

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
game-garden proposal generate PROJECT_ID
game-garden proposal list [PROJECT_ID]
game-garden proposal approve PROPOSAL_ID [--repo OWNER/NAME]
```

Feedback is saved as guidance; it does not train a model. Proposal generation makes an external Gemini request and may consume API quota. Review the generated content before publishing it. Godot project generation, automated gameplay testing, and Android export are not implemented yet.

## Godot

Check your installation with `godot --version`. Godot is not yet invoked by the Python workflow.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
