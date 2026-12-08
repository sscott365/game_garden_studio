"""Gemini integration for generating supervised game design briefs."""

from __future__ import annotations

import os

from . import studio

DEFAULT_MODEL = "gemini-2.5-flash"


def generate_game_brief(project_id: int) -> tuple[int, str]:
    """Generate and persist a design brief; only text is generated, never executed."""
    project = studio.get_project(project_id)
    if project is None:
        raise ValueError(f"Project {project_id} does not exist.")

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

    preferences = studio.list_feedback(future_only=True)
    preference_text = "\n".join(f"- {item['category']}: {item['text']}" for item in preferences)
    prompt = f"""Create a concise, original mobile game design brief for the project below.
Return Markdown with these sections: One-sentence pitch, Core loop, Controls, Rules and win/loss, Visual direction, First playable scope, and Risks to test.
Keep the first playable small enough for one Godot developer to implement in a few days. Avoid copyrighted characters, brands, and copied game designs. Do not output code.

Project name: {project['name']}
Project description: {project['description'] or '(not provided)'}
Director preferences to consider:
{preference_text or '(none recorded yet)'}
"""
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL),
        contents=prompt,
    )
    text = (response.text or "").strip()
    if not text:
        raise RuntimeError("Gemini returned an empty brief; no result was saved.")
    brief_id = studio.save_brief(project_id, text)
    return brief_id, text
