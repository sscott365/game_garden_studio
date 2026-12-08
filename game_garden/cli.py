"""User-facing CLI."""

from __future__ import annotations

import argparse
import os
import sys

from .database import connect, database_path
from .gemini import (
    generate_game_brief,
    generate_project_proposal,
    proposal_issue_body,
    proposal_issue_title,
)
from .github import create_issue
from .studio import (
    add_feedback,
    create_project,
    get_project,
    get_proposal,
    list_briefs,
    list_feedback,
    list_projects,
    list_proposals,
    mark_proposal_issue_created,
)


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

    proposal = commands.add_parser("proposal", help="Generate proposals and submit explicitly approved ideas.")
    proposal_commands = proposal.add_subparsers(dest="proposal_command", required=True)
    generate_proposal = proposal_commands.add_parser("generate", help="Ask Gemini for a game idea and implementation brief.")
    generate_proposal.add_argument("project_id", type=int)
    list_proposal = proposal_commands.add_parser("list", help="List saved proposals, optionally filtered by project.")
    list_proposal.add_argument("project_id", type=int, nargs="?")
    approve = proposal_commands.add_parser(
        "approve", help="Approve a proposal and automatically create a GitHub issue. This publishes it."
    )
    approve.add_argument("proposal_id", type=int)
    approve.add_argument("--repo", help="GitHub owner/name (default: GITHUB_REPOSITORY).")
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
        elif args.command == "proposal" and args.proposal_command == "generate":
            proposal_id, content = generate_project_proposal(args.project_id)
            print(f"Saved pending Gemini proposal #{proposal_id} for project {args.project_id}. Review it below.\n")
            print(content)
            print(f"\nWhen ready, explicitly approve it with: game-garden proposal approve {proposal_id}")
        elif args.command == "proposal" and args.proposal_command == "list":
            proposals = list_proposals(args.project_id)
            if not proposals:
                print("No proposals found.")
            for item in proposals:
                print(
                    f"--- Proposal #{item['id']} for {item['project_name']} "
                    f"({item['status']}, {item['created_at']}) ---"
                )
                if item["issue_url"]:
                    print(f"GitHub issue: {item['issue_url']}")
                print(item["content"])
        elif args.command == "proposal" and args.proposal_command == "approve":
            item = get_proposal(args.proposal_id)
            if item is None:
                raise ValueError(f"Proposal {args.proposal_id} does not exist.")
            if item["status"] != "pending":
                raise ValueError(f"Proposal {args.proposal_id} is already {item['status']}.")
            repository = args.repo or os.environ.get("GITHUB_REPOSITORY")
            if not repository:
                raise ValueError("Set GITHUB_REPOSITORY=owner/name or pass --repo owner/name.")
            token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
            if not token:
                raise ValueError("Set GH_TOKEN or GITHUB_TOKEN with permission to create repository issues.")
            project = get_project(item["project_id"])
            if project is None:
                raise ValueError(f"Project {item['project_id']} does not exist.")
            issue = create_issue(
                repository,
                token,
                proposal_issue_title(item["content"], item["project_name"]),
                proposal_issue_body(item),
            )
            mark_proposal_issue_created(item["id"], issue["html_url"])
            print(f"Approved proposal #{item['id']} and created issue #{issue['number']}: {issue['html_url']}")
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
