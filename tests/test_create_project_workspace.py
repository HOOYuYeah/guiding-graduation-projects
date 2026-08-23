import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path("skills/guiding-graduation-projects/scripts/create_project_workspace.py")
sys.path.insert(0, str(SCRIPT.parent.resolve()))
spec = importlib.util.spec_from_file_location("workspace", SCRIPT)
workspace = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(workspace)


class CreateWorkspaceTests(unittest.TestCase):
    def test_creates_required_tree_and_resumable_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = workspace.create_workspace(Path(tmp), "QDZ-001")

            self.assertEqual(project.name, "QDZ-001")
            for name in (
                "sources/format-requirements",
                "sources/task-book",
                "sources/supervisor-feedback",
                "sources/literature",
                "sources/research-data",
                "sources/references",
                "planning",
                "system",
                "documents",
                "revisions",
                "qa",
                "delivery",
            ):
                self.assertTrue((project / name).is_dir())

            project_data = json.loads(
                (project / "project.yaml").read_text(encoding="utf-8")
            )
            self.assertEqual(project_data["schema_version"], 1)
            self.assertEqual(project_data["client"]["id"], "QDZ-001")
            self.assertEqual(
                project_data["system"]["default_stack"],
                ["Vue 3", "Spring Boot", "MySQL"],
            )

            state = json.loads((project / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["schema_version"], 1)
            self.assertEqual(state["current_stage"], 1)
            self.assertEqual(
                tuple(state["stages"]),
                (
                    "intake",
                    "topic",
                    "solution",
                    "system",
                    "word",
                    "consistency",
                    "delivery",
                ),
            )
            for stage in state["stages"].values():
                self.assertEqual(stage["status"], "pending")
                self.assertIsNone(stage["confirmed_at"])
                self.assertEqual(stage["notes"], "")

    def test_rejects_unsafe_client_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "client_id"):
                workspace.create_workspace(Path(tmp), "../outside")

    def test_refuses_to_overwrite_non_empty_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "QDZ-001"
            project.mkdir()
            (project / "existing.txt").write_text("keep", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                workspace.create_workspace(Path(tmp), "QDZ-001")

            self.assertEqual((project / "existing.txt").read_text(encoding="utf-8"), "keep")

    def test_rejects_client_path_that_is_a_regular_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "QDZ-001").write_text("not a workspace", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                workspace.create_workspace(Path(tmp), "QDZ-001")

    def test_rejects_client_path_that_is_a_symlink(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = Path(tmp)
            (root / "QDZ-001").symlink_to(Path(outside), target_is_directory=True)

            with self.assertRaisesRegex(ValueError, "symlink"):
                workspace.create_workspace(root, "QDZ-001")

            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_cli_creates_workspace_and_reports_validation_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            success = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT.resolve()),
                    "--root",
                    str(root),
                    "--client-id",
                    "QDZ-001",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(success.returncode, 0, success.stderr)
            self.assertEqual(
                Path(success.stdout.strip()).resolve(),
                (root / "QDZ-001").resolve(),
            )
            self.assertTrue((root / "QDZ-001" / "project.yaml").is_file())

            error = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT.resolve()),
                    "--root",
                    str(root),
                    "--client-id",
                    "../outside",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(error.returncode, 1)
            self.assertEqual(error.stdout, "")
            self.assertIn("client_id", error.stderr)


if __name__ == "__main__":
    unittest.main()
