"""Basic storage and workflow tests."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from game_garden import studio


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_home = Path(self.temp_dir.name) / "data"
        self.project_home = Path(self.temp_dir.name) / "projects"
        self.env = patch.dict(
            "os.environ",
            {
                "GAME_GARDEN_HOME": str(self.data_home),
                "GEMINI_MODEL": "gemini-2.5-flash",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.temp_dir.cleanup)

    def test_create_and_list_project(self):
        project_id = studio.create_project("First Game", "A prototype", str(self.project_home / "first"))
        project = studio.get_project(project_id)
        self.assertEqual(project["name"], "First Game")
        self.assertEqual(project["status"], "idea")
        self.assertTrue((self.project_home / "first").is_dir())
        self.assertEqual(len(studio.list_projects()), 1)

    def test_feedback_can_be_marked_for_future_projects(self):
        project_id = studio.create_project("First Game")
        feedback_id = studio.add_feedback("Use faster animations", project_id, "animation", True)
        feedback = studio.list_feedback(project_id)[0]
        self.assertEqual(feedback["id"], feedback_id)
        self.assertEqual(feedback["text"], "Use faster animations")
        self.assertEqual(feedback["applies_to_future"], 1)
        self.assertEqual(len(studio.list_feedback(future_only=True)), 1)

    def test_feedback_rejects_unknown_project(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            studio.add_feedback("Please revise", 12345)

    def test_project_name_must_not_be_blank(self):
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            studio.create_project("  ")

    def test_brief_is_saved_and_listed(self):
        project_id = studio.create_project("First Game")
        brief_id = studio.save_brief(project_id, "# Pitch\nA tiny game.")
        brief = studio.list_briefs(project_id)[0]
        self.assertEqual(brief["id"], brief_id)
        self.assertIn("tiny game", brief["content"])
        self.assertEqual(brief["model"], "gemini-2.5-flash")


if __name__ == "__main__":
    unittest.main()
