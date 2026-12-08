"""Gemini integration for supervised game proposals and design briefs."""

from __future__ import annotations

import os
import re

from . import studio

DEFAULT_MODEL = "gemini-2.5-flash"


def _generate_text(prompt: str) -> str:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError(
            "Gemini API key not found. Set GEMINI_API_KEY in your environment; "
            "do not put the key in source code or commit it."
        )

    try:
        from google import genai
    except ImportError as error:
        raise RuntimeError("Gemini SDK is missing. Install dependencies with: python3 -m pip install -e .") from error

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL),
        contents=prompt,
    )
    text = (response.text or "").strip()
    if not text:
        raise RuntimeError("Gemini returned an empty response; no result was saved.")
    return text


def _project_context(project_id: int) -> tuple[dict, str]:
    project = studio.get_project(project_id)
    if project is None:
        raise ValueError(f"Project {project_id} does not exist.")
    preferences = studio.list_feedback(future_only=True)
    project_feedback = studio.list_feedback(project_id=project_id)
    unique_feedback = {item["id"]: item for item in preferences + project_feedback}
    feedback_text = "\n".join(
        f"- {item['category']}: {item['text']}" for item in unique_feedback.values()
    )
    return project, feedback_text or "(none recorded yet)"


def generate_game_brief(project_id: int) -> tuple[int, str]:
    """Generate and persist a design brief; only text is generated, never executed."""
    project, feedback_text = _project_context(project_id)
    prompt = f"""Create a concise, original mobile game design brief for the project below.
Return Markdown with these sections: One-sentence pitch, Core loop, Controls, Rules and win/loss, Visual direction, First playable scope, and Risks to test.
Keep the first playable small enough for one Godot developer to implement in a few days. Avoid copyrighted characters, brands, and copied game designs. Do not output code.

Project name: {project['name']}
Project description: {project['description'] or '(not provided)'}
Director feedback and preferences:
{feedback_text}
"""
    text = _generate_text(prompt)
    brief_id = studio.save_brief(project_id, text)
    return brief_id, text


def generate_new_game_proposal() -> tuple[int, str]:
    """Generate a portfolio-aware proposal for a new, standalone game."""
    projects = studio.list_projects()
    preferences = studio.list_feedback(future_only=True)
    portfolio_text = "\n".join(
        f"- {project['name']} ({project['project_path']}): "
        f"{project['description'] or 'No description recorded'} [status: {project['status']}]"
        for project in projects
    ) or "(no existing projects)"
    feedback_text = "\n".join(
        f"- {item['category']}: {item['text']}" for item in preferences
    ) or "(none recorded yet)"

    prompt = f"""Act as a game design partner. Propose ONE original, self-contained game as a NEW project, then provide an implementation-ready design brief for its first playable version.
This is not a feature request, update, sequel, reskin, or expansion of an existing game. The proposed game must have a distinct premise and core gameplay loop from every game in the portfolio below. The implementation must live in a new directory named projects/<new-game-slug>; do not edit, replace, or add files to any existing project.
Return Markdown with exactly these top-level sections:
# <short new game title>
## New project
- Project name: <name>
- Project directory: projects/<new-game-slug>
## Idea
## Design brief
### Player experience
### Core loop and controls
### Visual/audio direction
### Scope and implementation notes
## Acceptance criteria
## Test plan
## Risks and open questions

Keep the first playable small enough for one Godot developer to implement in a few days. Make acceptance criteria observable; include practical automated checks and a manual playtest. Do not claim tests were run. Do not output code. Respect director preferences. Avoid copyrighted characters, brands, and copied game designs.

Existing portfolio (use this to avoid repetition; never target these directories for changes):
{portfolio_text}
Director preferences for future projects:
{feedback_text}
"""
    content = _generate_text(prompt)
    proposal_id = studio.save_proposal(None, content)
    return proposal_id, content


def proposal_issue_title(content: str, project_name: str | None = None) -> str:
    """Use Gemini's first heading as the issue title, with a safe fallback."""
    for line in content.splitlines():
        match = re.match(r"^#\s+(.+?)\s*#*\s*$", line)
        if match:
            title = re.sub(r"^(proposal|idea):\s*", "", match.group(1), flags=re.IGNORECASE).strip()
            if title:
                return title[:250]
    return f"{project_name or 'New standalone game'}: approved proposal"[:250]


def proposal_issue_body(proposal: dict) -> str:
    """Format an approved proposal as a GitHub issue without executing its contents."""
    if proposal.get("project_id") is None:
        heading = "## Approved proposal for a new standalone game"
        implementation_note = (
            "Implement this as a new, independent game under the project directory specified in the proposal. "
            "Do not modify or reuse files from any existing game project."
        )
    else:
        heading = (
            f"## Approved proposal for {proposal['project_name']} "
            f"(project #{proposal['project_id']})"
        )
        implementation_note = "Implement only the approved scope and preserve unrelated project files."
    return (
        f"{heading}\n\n{proposal['content'].strip()}\n\n"
        "---\n"
        "This proposal was generated with Gemini and explicitly approved by the project director. "
        f"{implementation_note} It is a request for implementation, not permission to merge or publish code. "
        "The coding agent should create a pull request and report tests honestly."
    )
