import importlib.util
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


SCRIPT = Path("skills/guiding-graduation-projects/scripts/validate_intake.py")
sys.path.insert(0, str(SCRIPT.parent.resolve()))
spec = importlib.util.spec_from_file_location("intake", SCRIPT)
intake = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(intake)


class IntakeValidationTests(unittest.TestCase):
    def copy_complete_fixture(self, destination: Path) -> Path:
        project = destination / "project"
        shutil.copytree("tests/fixtures/complete-project", project)
        return project

    def load_profile(self, project: Path) -> tuple[Path, dict]:
        path = project / "planning" / "word-format-profile.yaml"
        return path, json.loads(path.read_text(encoding="utf-8"))

    def write_profile(self, path: Path, data: dict) -> None:
        path.write_text(json.dumps(data), encoding="utf-8")

    def assert_error(self, report: dict, code: str) -> None:
        self.assertFalse(report["valid"])
        self.assertIn(code, [item["code"] for item in report["errors"]], report)

    def replace_template(self, project: Path, content: bytes) -> None:
        template = project / "sources" / "school-template.docx"
        template.write_bytes(content)
        path, profile = self.load_profile(project)
        profile["source_template_sha256"] = hashlib.sha256(content).hexdigest()
        self.write_profile(path, profile)

    def test_missing_school_template_blocks_formal_word(self):
        report = intake.validate_project(Path("tests/fixtures/missing-template"))

        self.assertFalse(report["valid"])
        self.assertIn("school_template_missing", [item["code"] for item in report["errors"]])

    def test_unconfirmed_client_format_profile_blocks_formal_word(self):
        report = intake.validate_project(Path("tests/fixtures/unconfirmed-format"))

        self.assertFalse(report["valid"])
        self.assertIn(
            "format_profile_unconfirmed", [item["code"] for item in report["errors"]]
        )

    def test_complete_intake_passes(self):
        report = intake.validate_project(Path("tests/fixtures/complete-project"))

        self.assertTrue(report["valid"], report)

    def test_project_requires_exact_schema_version_and_top_level_groups(self):
        required = {
            "client", "timeline", "school", "topic", "research",
            "system", "generation", "confirmations",
        }
        for mutation in ("boolean_schema", *sorted(required)):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "project.yaml"
                data = json.loads(path.read_text(encoding="utf-8"))
                data.update(
                    {
                        "research": {
                            "materials": [
                                {
                                    "id": "fixture-source",
                                    "path": "sources/format-requirements/fixture-rules.txt",
                                    "reference": "",
                                    "state": "verified",
                                    "used_in_output": True,
                                }
                            ],
                            "data_sources": [],
                        },
                        "system": {"requested_stack": [], "default_stack": ["Python"]},
                        "generation": {"language": "zh-CN", "track_changes": False},
                        "confirmations": {},
                    }
                )
                if mutation == "boolean_schema":
                    data["schema_version"] = True
                else:
                    data.pop(mutation)
                path.write_text(json.dumps(data), encoding="utf-8")

                self.assert_error(intake.validate_project(project), "project_schema_invalid")

    def test_research_inventory_requires_strict_sources(self):
        mutations = (
            {"materials": [], "data_sources": []},
            {"materials": [{"id": "x"}], "data_sources": []},
            {
                "materials": [
                    {
                        "id": "x", "path": "", "reference": "citation",
                        "state": "unverified", "used_in_output": False,
                    }
                ],
                "data_sources": [],
            },
            {
                "materials": [
                    {
                        "id": "x", "path": "", "reference": "citation",
                        "state": "unusable", "used_in_output": True,
                    }
                ],
                "data_sources": [],
            },
        )
        for research in mutations:
            with self.subTest(research=research), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "project.yaml"
                data = json.loads(path.read_text(encoding="utf-8"))
                data.update(
                    {
                        "research": research,
                        "system": {"requested_stack": [], "default_stack": ["Python"]},
                        "generation": {"language": "zh-CN", "track_changes": False},
                        "confirmations": {},
                    }
                )
                path.write_text(json.dumps(data), encoding="utf-8")

                self.assert_error(intake.validate_project(project), "research_inventory_invalid")

    def test_research_inventory_ids_are_globally_unique(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "project.yaml"
            data = json.loads(path.read_text(encoding="utf-8"))
            duplicate = dict(data["research"]["materials"][0])
            duplicate["reference"] = "https://example.invalid/duplicate"
            duplicate["path"] = ""
            data["research"]["data_sources"].append(duplicate)
            path.write_text(json.dumps(data), encoding="utf-8")

            self.assert_error(
                intake.validate_project(project), "research_inventory_invalid"
            )

    def test_project_and_state_symlinks_block_intake(self):
        for relative in ("project.yaml", "state.json"):
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / relative
                real = path.with_name(path.name + ".real")
                path.rename(real)
                path.symlink_to(real.name)

                self.assert_error(intake.validate_project(project), "workspace_file_unsafe_path")

    def test_symlink_workspace_root_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = self.copy_complete_fixture(root)
            link = root / "project-link"
            link.symlink_to(project.name, target_is_directory=True)

            self.assert_error(intake.validate_project(link), "workspace_file_unsafe_path")

    def test_boolean_profile_schema_version_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["schema_version"] = True
            self.write_profile(path, profile)

            self.assert_error(
                intake.validate_project(project),
                "format_profile_schema_version_unsupported",
            )

    def test_symlink_planning_directory_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            planning = project / "planning"
            real_planning = project / "planning-real"
            planning.rename(real_planning)
            planning.symlink_to(real_planning.name, target_is_directory=True)

            self.assert_error(
                intake.validate_project(project), "format_profile_unsafe_path"
            )

    def test_symlink_template_inside_project_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            template = project / "sources" / "school-template.docx"
            real_template = project / "sources" / "school-template-real.docx"
            template.rename(real_template)
            template.symlink_to(real_template.name)

            self.assert_error(
                intake.validate_project(project), "school_template_unsafe_path"
            )

    def test_missing_required_profile_metadata_blocks_intake(self):
        fields_and_codes = (
            ("schema_version", "format_profile_schema_version_unsupported"),
            ("profile_version", "format_profile_version_missing"),
            ("source_template_path", "format_profile_template_path_missing"),
            ("source_template_sha256", "format_profile_template_hash_missing"),
            ("source_template_version", "format_profile_template_version_missing"),
            ("applicable_scope", "format_profile_scope_invalid"),
            ("confirmed_by", "format_profile_confirmer_missing"),
            ("confirmed_at", "format_profile_confirmation_timestamp_missing"),
            (
                "conflict_resolutions",
                "format_profile_conflict_resolutions_invalid",
            ),
        )
        for field, code in fields_and_codes:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path, profile = self.load_profile(project)
                profile.pop(field)
                self.write_profile(path, profile)

                self.assert_error(intake.validate_project(project), code)

    def test_profile_template_path_must_match_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["source_template_path"] = "sources/other-template.docx"
            self.write_profile(path, profile)

            self.assert_error(
                intake.validate_project(project), "format_profile_template_path_mismatch"
            )

    def test_profile_hash_must_be_lowercase_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["source_template_sha256"] = "NOT-A-SHA256"
            self.write_profile(path, profile)

            self.assert_error(
                intake.validate_project(project), "format_profile_template_hash_invalid"
            )

    def test_profile_scope_requires_explicit_supported_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["applicable_scope"].pop("academic_year")
            self.write_profile(path, profile)

            self.assert_error(intake.validate_project(project), "format_profile_scope_invalid")

    def test_effectively_empty_rule_group_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["rules"]["page"] = {}
            self.write_profile(path, profile)

            self.assert_error(
                intake.validate_project(project), "format_profile_rule_group_invalid"
            )

    def test_verified_rule_group_requires_exact_rule_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["rules"]["page"] = {"state": "verified", "items": []}
            self.write_profile(path, profile)

            self.assert_error(
                intake.validate_project(project), "format_profile_rule_group_invalid"
            )

    def test_verified_rule_group_with_exact_evidence_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["rules"]["page"] = {
                "state": "verified",
                "items": [
                    {
                        "field": "paper_size",
                        "value": "A4",
                        "source_path": "sources/school-template.docx",
                        "source_sha256": hashlib.sha256(
                            (project / "sources/school-template.docx").read_bytes()
                        ).hexdigest(),
                        "locator": "section 1",
                        "applicable_scope": {"section": "whole document"},
                        "state": "verified",
                    }
                ],
            }
            self.write_profile(path, profile)

            self.assertTrue(intake.validate_project(project)["valid"])

    def test_verified_rule_source_must_be_a_contained_regular_file(self):
        source_paths = (
            "sources/missing-rule-source.txt",
            "sources/rule-source-link.txt",
            "../outside-rule-source.txt",
        )
        for source_path in source_paths:
            with self.subTest(source_path=source_path), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                project = self.copy_complete_fixture(root)
                outside = root / "outside-rule-source.txt"
                outside.write_text("outside", encoding="utf-8")
                if source_path.endswith("-link.txt"):
                    (project / source_path).symlink_to(outside)
                path, profile = self.load_profile(project)
                profile["rules"]["page"]["items"][0]["source_path"] = source_path
                self.write_profile(path, profile)

                self.assert_error(
                    intake.validate_project(project),
                    "format_profile_rule_source_invalid",
                )

    def test_verified_rule_source_hash_is_required_and_current(self):
        for mutation in ("missing", "changed"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                source = project / "sources/format-requirements/fixture-rules.txt"
                path, profile = self.load_profile(project)
                item = profile["rules"]["page"]["items"][0]
                if mutation == "missing":
                    item.pop("source_sha256", None)
                else:
                    item["source_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
                    source.write_text("changed rule evidence\n", encoding="utf-8")
                self.write_profile(path, profile)

                self.assert_error(
                    intake.validate_project(project),
                    "format_profile_rule_source_hash_invalid",
                )

    def test_unverified_rule_may_cite_a_missing_source_with_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["rules"]["page"] = {
                "state": "unverified",
                "reason": "The cited source has not been supplied.",
                "source_path": "sources/missing-rule-source.txt",
            }
            self.write_profile(path, profile)

            self.assertTrue(intake.validate_project(project)["valid"])

    def test_unverified_rule_group_requires_a_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path, profile = self.load_profile(project)
            profile["rules"]["page"] = {"state": "unverified", "reason": ""}
            self.write_profile(path, profile)

            self.assert_error(
                intake.validate_project(project), "format_profile_rule_group_invalid"
            )

    def test_corrupt_pk_template_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            self.replace_template(project, b"PK-not-a-zip")

            self.assert_error(intake.validate_project(project), "school_template_not_zip")

    def test_template_with_bad_crc_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            template = project / "sources" / "school-template.docx"
            content = template.read_bytes().replace(b"w:document", b"w:documenX", 1)
            self.replace_template(project, content)

            self.assert_error(intake.validate_project(project), "school_template_corrupt")

    def test_template_missing_required_ooxml_part_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            template = project / "sources" / "school-template.docx"
            with zipfile.ZipFile(template, "w") as archive:
                archive.writestr("[Content_Types].xml", "<Types/>")
            self.replace_template(project, template.read_bytes())

            self.assert_error(
                intake.validate_project(project), "school_template_parts_missing"
            )

    def test_blank_deadline_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "project.yaml"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["timeline"]["deadlines"] = {"submission": ""}
            path.write_text(json.dumps(data), encoding="utf-8")

            report = intake.validate_project(project)

            self.assertFalse(report["valid"])
            self.assertIn("deadline_missing", [item["code"] for item in report["errors"]])

    def test_template_outside_project_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = self.copy_complete_fixture(root)
            outside = root / "outside.docx"
            outside.write_bytes(
                (project / "sources" / "school-template.docx").read_bytes()
            )
            data_path = project / "project.yaml"
            data = json.loads(data_path.read_text(encoding="utf-8"))

            for template_path in ("../outside.docx", "sources/outside-link.docx"):
                with self.subTest(template_path=template_path):
                    if template_path.endswith("-link.docx"):
                        (project / template_path).symlink_to(outside)
                    data["school"]["template"] = template_path
                    data_path.write_text(json.dumps(data), encoding="utf-8")

                    report = intake.validate_project(project)

                    self.assertFalse(report["valid"])
                    self.assertIn(
                        "school_template_outside_project",
                        [item["code"] for item in report["errors"]],
                    )

    def test_template_hash_mismatch_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "planning" / "word-format-profile.yaml"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["source_template_sha256"] = "0" * 64
            path.write_text(json.dumps(data), encoding="utf-8")

            report = intake.validate_project(project)

            self.assertFalse(report["valid"])
            self.assertIn(
                "format_profile_template_hash_mismatch",
                [item["code"] for item in report["errors"]],
            )

    def test_missing_rule_group_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "planning" / "word-format-profile.yaml"
            data = json.loads(path.read_text(encoding="utf-8"))
            del data["rules"]["appendices"]
            path.write_text(json.dumps(data), encoding="utf-8")

            report = intake.validate_project(project)

            self.assertFalse(report["valid"])
            self.assertIn(
                "format_profile_rule_group_missing",
                [item["code"] for item in report["errors"]],
            )

    def test_unresolved_format_conflict_blocks_intake(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "planning" / "word-format-profile.yaml"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["conflicts"] = [{"field": "typography.body"}]
            path.write_text(json.dumps(data), encoding="utf-8")

            report = intake.validate_project(project)

            self.assertFalse(report["valid"])
            self.assertIn(
                "format_profile_conflicts_unresolved",
                [item["code"] for item in report["errors"]],
            )

    def test_cli_writes_json_report_and_uses_blocked_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            profile_path, profile = self.load_profile(project)
            profile["confirmed"] = False
            self.write_profile(profile_path, profile)
            output = project / "qa" / "report.json"
            blocked = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT.resolve()),
                    ".",
                    "--json-out",
                    "qa/report.json",
                ],
                capture_output=True,
                text=True,
                check=False,
                cwd=project,
            )

            self.assertEqual(blocked.returncode, 2, blocked.stderr)
            self.assertFalse(json.loads(blocked.stdout)["valid"])
            self.assertFalse(json.loads(output.read_text(encoding="utf-8"))["valid"])

    def test_cli_rejects_json_output_escape(self):
        for output_value in ("../outside.json", "absolute"):
            with self.subTest(output_value=output_value), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                outside = Path(tmp) / "outside.json"
                completed = subprocess.run(
                    [
                        sys.executable, str(SCRIPT.resolve()), ".",
                        "--json-out",
                        str(outside.resolve()) if output_value == "absolute" else output_value,
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                    cwd=project,
                )

                self.assertEqual(completed.returncode, 3, completed.stderr)
                self.assertFalse(outside.exists())


if __name__ == "__main__":
    unittest.main()
