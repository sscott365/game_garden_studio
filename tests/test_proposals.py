"""Tests for proposal persistence and GitHub issue publishing."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from game_garden import studio
from game_garden.github import create_issue


class ProposalWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_home = Path(self.temp_dir.name) / "data"
        self.project_home = Path(self.temp_dir.name) / "projects"
        self.env = patch.dict("os.environ", {"GAME_GARDEN_HOME": str(self.data_home)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.temp_dir.cleanup)
        self.project_id = studio.create_project("First Game", "A space game", str(self.project_home / "first"))

    def test_proposal_can_be_saved_listed_and_marked_as_issue_created(self):
        proposal_id = studio.save_proposal(self.project_id, "# Add a shield\n\nA small idea.")
        proposal = studio.get_proposal(proposal_id)
        self.assertEqual(proposal["project_name"], "First Game")
        self.assertEqual(proposal["status"], "pending")
        self.assertEqual(len(studio.list_proposals(self.project_id)), 1)

        issue_url = "https://github.com/example/game/issues/7"
        studio.mark_proposal_issue_created(proposal_id, issue_url)
        saved = studio.get_proposal(proposal_id)
        self.assertEqual(saved["status"], "issue_created")
        self.assertEqual(saved["issue_url"], issue_url)
        with self.assertRaisesRegex(ValueError, "already issue_created"):
            studio.mark_proposal_issue_created(proposal_id, issue_url)

    def test_saving_proposal_for_missing_project_fails(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            studio.save_proposal(999, "A proposal")


class GitHubIssueClientTests(unittest.TestCase):
    def test_create_issue_posts_expected_payload_and_returns_issue(self):
        payload = {"number": 7, "title": "Add a shield", "html_url": "https://github.com/example/game/issues/7"}

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(payload).encode("utf-8")

        with patch("game_garden.github.urllib.request.urlopen", return_value=Response()) as urlopen:
            result = create_issue("example/game", "test-token", "Add a shield", "Approved details")

        self.assertEqual(result["number"], 7)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(json.loads(request.data), {"title": "Add a shield", "body": "Approved details"})

    def test_invalid_repo_and_missing_token_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "owner/name"):
            create_issue("not/a/repo", "token", "Title", "Body")
        with self.assertRaisesRegex(ValueError, "token is required"):
            create_issue("owner/repo", " ", "Title", "Body")


if __name__ == "__main__":
    unittest.main()
