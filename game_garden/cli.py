"""User-facing CLI."""

from __future__ import annotations

import argparse
import sys

from .database import connect, database_path
from .gemini import generate_game_brief
from .studio import add_feedback, create_project, get_project, list_briefs, list_feedback, list_projects


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="game-garden", description="Manage Game Garden projects.")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="Create the local database and schema.")

    project = commands.add_parser("project", help="Create and inspect game projects.")
    project_commands = project.add_subparsers(dest="project_command", required=True)
    create = project_commands.add_parser("create", help="Create a project record and directory.")
    create.add_argument("name")
    create.add_argument("--description", default="")
    create.add_argument("--path", help="Project directory (default: projects/<slug>).")
    project_commands.add_parser("list", help="List projects.")
    show = project_commands.add_parser("show", help="Show one project by ID.")
    show.add_argument("project_id", type=int)

    feedback = commands.add_parser("feedback", help="Record and review director feedback.")
    feedback_commands = feedback.add_subparsers(dest="feedback_command", required=True)
    add = feedback_commands.add_parser("add", help="Store feedback for a project.")
    add.add_argument("project_id", type=int)
    add.add_argument("text")
    add.add_argument("--category", default="general")
    add.add_argument("--for-future", action="store_true", help="Mark as a preference to consider on future projects.")
    show_feedback = feedback_commands.add_parser("list", help="List feedback, optionally filtered by project ID.")
    show_feedback.add_argument("project_id", type=int, nargs="?")

    brief = commands.add_parser("brief", help="Generate and review AI design briefs.")
    brief_commands = brief.add_subparsers(dest="brief_command", required=True)
    generate = brief_commands.add_parser("generate", help="Generate a brief with Gemini (uses your API quota).")
    generate.add_argument("project_id", type=int)
    show_brief = brief_commands.add_parser("list", help="List saved briefs for a project.")
    show_brief.add_argument("project_id", type=int)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            with connect():
                pass
            print(f"Initialized database: {database_path()}")
        elif args.command == "project" and args.project_command == "create":
            project_id = create_project(args.name, args.description, args.path)
            print(f"Created project {project_id}: {args.name}")
        elif args.command == "project" and args.project_command == "list":
            projects = list_projects()
            if not projects:
                print("No projects yet. Create one with: game-garden project create NAME")
            for project in projects:
                print(f"#{project['id']}  {project['status']:<11} {project['name']} ({project['project_path']})")
        elif args.command == "project" and args.project_command == "show":
            project = get_project(args.project_id)
            if project is None:
                print(f"Project {args.project_id} was not found.", file=sys.stderr)
                return 1
            for key, value in project.items():
                print(f"{key}: {value}")
        elif args.command == "feedback" and args.feedback_command == "add":
            feedback_id = add_feedback(args.text, args.project_id, args.category, args.for_future)
            print(f"Recorded feedback {feedback_id} for project {args.project_id}.")
        elif args.command == "feedback" and args.feedback_command == "list":
            entries = list_feedback(args.project_id)
            if not entries:
                print("No feedback recorded.")
            for entry in entries:
                scope = entry["project_name"] or "general"
                future = " [future preference]" if entry["applies_to_future"] else ""
                print(f"#{entry['id']} {scope} / {entry['category']}{future}: {entry['text']}")
        elif args.command == "brief" and args.brief_command == "generate":
            brief_id, content = generate_game_brief(args.project_id)
            print(f"Saved Gemini brief #{brief_id} for project {args.project_id}:\n")
            print(content)
        elif args.command == "brief" and args.brief_command == "list":
            briefs = list_briefs(args.project_id)
            if not briefs:
                print(f"No briefs saved for project {args.project_id}.")
            for brief in briefs:
                print(f"--- Brief #{brief['id']} ({brief['model']}, {brief['created_at']}) ---")
                print(brief["content"])
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
