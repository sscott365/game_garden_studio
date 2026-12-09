"""Safety and queue tests for the Gemini coding worker."""

import unittest
from unittest.mock import patch

from game_garden import automation


class ProjectPathTests(unittest.TestCase):
    def test_only_project_files_are_allowed(self):
        self.assertEqual(
            automation._safe_project_path("projects/new-game/main.gd"),
            "projects/new-game/main.gd",
        )
        for path in (
            "README.md",
            "../projects/game/main.gd",
            "projects/../README.md",
            "projects/game/",
            "projects\\..\\secrets.txt",
            "projects//main.gd",
            "projects/./main.gd",
            "/projects/game/main.gd",
        ):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    automation._safe_project_path(path)


class QueueTests(unittest.TestCase):
    def setUp(self):
        defaults = {
            "get_repository": {"default_branch": "main"},
            "get_ref_sha": "base-sha",
            "create_ref": {},
            "delete_ref": {},
        }
        self.github_mocks = {}
        for name, result in defaults.items():
            patcher = patch.object(automation.github, name, return_value=result)
            self.github_mocks[name] = patcher.start()
            self.addCleanup(patcher.stop)

    def test_lock_contention_starts_nothing(self):
        self.github_mocks["create_ref"].side_effect = RuntimeError(
            "GitHub API request failed (HTTP 422): Reference already exists"
        )
        with (
            patch.object(automation, "status") as queue_status,
            patch.object(automation, "generate_code_task") as generate,
        ):
            result = automation.run_issue("owner/repo", "token")

        self.assertEqual(result, {"started": False, "reason": "worker_locked"})
        queue_status.assert_not_called()
        generate.assert_not_called()
        self.github_mocks["delete_ref"].assert_not_called()

    def test_lock_is_released_after_run(self):
        with patch.object(
            automation,
            "status",
            return_value={"capacity_available": True, "ready_issues": []},
        ):
            result = automation.run_issue("owner/repo", "token")

        self.assertEqual(result["reason"], "no_ready_issue")
        self.github_mocks["delete_ref"].assert_called_once_with(
            "owner/repo", "token", automation.WORKER_LOCK_REF
        )

    def test_lock_is_released_when_worker_raises(self):
        with patch.object(automation, "status", side_effect=RuntimeError("test failure")):
            with self.assertRaisesRegex(RuntimeError, "test failure"):
                automation.run_issue("owner/repo", "token")

        self.github_mocks["delete_ref"].assert_called_once_with(
            "owner/repo", "token", automation.WORKER_LOCK_REF
        )

    def test_status_counts_active_worker_prs_and_only_ready_issues(self):
        pulls = [
            {"number": 10, "labels": [{"name": automation.ACTIVE_LABEL}]},
            {"number": 11, "labels": [{"name": "unrelated"}]},
        ]
        issues = [
            {"number": 1, "title": "Ready game", "labels": [{"name": automation.READY_LABEL}]},
            {"number": 2, "title": "Not ready", "labels": []},
            {"number": 3, "title": "A PR masquerading in issues", "pull_request": {"url": "example"}, "labels": [{"name": automation.READY_LABEL}]},
        ]
        with (
            patch.object(automation.github, "list_open_pull_requests", return_value=pulls),
            patch.object(automation.github, "list_ready_issues", return_value=issues),
        ):
            result = automation.status("owner/repo", "token", limit=1)

        self.assertEqual(result["active_count"], 1)
        self.assertEqual(result["ready_issue_count"], 1)
        self.assertFalse(result["capacity_available"])

    def test_run_does_not_start_when_queue_is_full(self):
        queue = {
            "limit": 1,
            "active_count": 1,
            "active_pull_requests": [{"number": 10}],
            "ready_issue_count": 1,
            "ready_issues": [{"number": 1}],
            "capacity_available": False,
        }
        with (
            patch.object(automation, "status", return_value=queue),
            patch.object(automation, "generate_code_task") as generate,
        ):
            result = automation.run_issue("owner/repo", "token")

        self.assertFalse(result["started"])
        self.assertEqual(result["reason"], "queue_full")
        generate.assert_not_called()

    def test_run_rejects_issue_without_ready_label(self):
        queue = {"capacity_available": True, "ready_issues": []}
        issue = {"number": 7, "title": "Not queued", "state": "open", "labels": []}
        with (
            patch.object(automation, "status", return_value=queue),
            patch.object(automation.github, "get_issue", return_value=issue),
            patch.object(automation, "generate_code_task") as generate,
        ):
            result = automation.run_issue("owner/repo", "token", issue_number=7)

        self.assertFalse(result["started"])
        self.assertEqual(result["reason"], "issue_not_ready")
        generate.assert_not_called()

    def test_success_creates_draft_pr_and_transfers_queue_label(self):
        queue = {"capacity_available": True, "ready_issues": []}
        issue = {
            "number": 7,
            "title": "A Small Game",
            "body": "Build a tiny game.",
            "state": "open",
            "labels": [{"name": automation.READY_LABEL}, {"name": "director-approved"}],
        }
        generated = {
            "summary": "Adds a first playable game.",
            "files": [{"path": "projects/a-small-game/main.gd", "content": "extends Node2D\n"}],
        }
        with (
            patch.object(automation, "status", return_value=queue),
            patch.object(automation.github, "get_issue", return_value=issue),
            patch.object(automation.github, "get_repository", return_value={"default_branch": "main"}),
            patch.object(automation.github, "get_default_branch_tree", return_value="existing context"),
            patch.object(automation, "generate_code_task", return_value=generated),
            patch.object(automation.github, "get_ref_sha", return_value="base-sha"),
            patch.object(automation.github, "create_ref") as create_ref,
            patch.object(automation.github, "get_contents", side_effect=RuntimeError("not found")),
            patch.object(automation.github, "put_file") as put_file,
            patch.object(
                automation.github,
                "create_pull_request",
                return_value={"number": 12, "title": "Gemini: A Small Game", "html_url": "https://example/pr/12"},
            ) as create_pr,
            patch.object(automation.github, "update_pull_request_labels") as label_pr,
            patch.object(automation.github, "update_issue_labels") as label_issue,
        ):
            result = automation.run_issue("owner/repo", "token", issue_number=7)

        self.assertTrue(result["started"])
        self.assertEqual(result["files_written"], 1)
        self.assertTrue(result["branch"].startswith("gemini/7-"))
        self.assertEqual(
            [call.args[2] for call in create_ref.call_args_list],
            [automation.WORKER_LOCK_REF, "gemini/7-a-small-game"],
        )
        put_file.assert_called_once()
        self.assertEqual(put_file.call_args.args[3], "projects/a-small-game/main.gd")
        self.assertTrue(create_pr.call_args.kwargs["draft"])
        self.assertEqual(create_pr.call_args.args[4:6], (result["branch"], "main"))
        label_pr.assert_called_once_with("owner/repo", "token", 12, [automation.ACTIVE_LABEL])
        self.assertEqual(
            label_issue.call_args.args[3],
            ["director-approved", automation.ACTIVE_LABEL],
        )


if __name__ == "__main__":
    unittest.main()
