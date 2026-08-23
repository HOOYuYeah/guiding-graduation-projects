import importlib.util
import hashlib
import json
import shutil
import subprocess
import sys
import unittest
import tempfile
import zipfile
from pathlib import Path


SCRIPT = Path("skills/guiding-graduation-projects/scripts/validate_deliverables.py")
sys.path.insert(0, str(SCRIPT.parent.resolve()))
spec = importlib.util.spec_from_file_location("delivery", SCRIPT)
delivery = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(delivery)


class DeliveryValidationTests(unittest.TestCase):
    def copy_complete_fixture(self, destination: Path) -> Path:
        project = destination / "project"
        shutil.copytree("tests/fixtures/complete-project", project)
        return project

    def load_json(self, path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    def write_json(self, path: Path, data: dict) -> None:
        path.write_text(json.dumps(data), encoding="utf-8")

    def assert_error(self, report: dict, code: str) -> None:
        self.assertFalse(report["valid"])
        self.assertIn(code, [item["code"] for item in report["errors"]], report)

    def test_failed_system_gate_blocks_delivery(self):
        report = delivery.validate_delivery(
            Path("tests/fixtures/complete-project"), overrides={"system": "failed"}
        )

        self.assertFalse(report["valid"])
        self.assertIn("system_gate_not_passed", [item["code"] for item in report["errors"]])

    def test_missing_render_manifest_blocks_delivery(self):
        report = delivery.validate_delivery(
            Path("tests/fixtures/complete-project"),
            overrides={"render_manifest": None},
        )

        self.assertFalse(report["valid"])
        self.assertIn("word_render_not_verified", [item["code"] for item in report["errors"]])

    def test_all_confirmed_evidence_passes(self):
        report = delivery.validate_delivery(Path("tests/fixtures/complete-project"))
        completed = subprocess.run(
            [sys.executable, str(SCRIPT.resolve()), "tests/fixtures/complete-project"],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertTrue(report["valid"], report)
        self.assertIs(report["evidence"].get("candidate_manifest_current"), True)
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_final_gate_requires_all_project_confirmations_but_intake_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "project.yaml"
            data = self.load_json(path)
            data["confirmations"] = {}
            self.write_json(path, data)

            self.assertTrue(delivery.validate_project(project)["valid"])
            self.assert_error(
                delivery.validate_delivery(project), "project_confirmation_missing"
            )

    def test_final_confirmation_records_require_exact_typed_metadata(self):
        required = (
            "topic_scope", "overall_solution", "requirements_database",
            "system_status", "formal_word", "final_delivery",
        )
        for key in required:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "project.yaml"
                data = self.load_json(path)
                data["confirmations"] = {
                    name: {
                        "actor": "fixture-client",
                        "decision": "confirmed",
                        "confirmed_at": "2026-08-23T00:00:00+08:00",
                        "notes": "",
                    }
                    for name in required
                }
                data["confirmations"][key]["confirmed_at"] = "2026-08-23T00:00:00"
                self.write_json(path, data)

                self.assert_error(
                    delivery.validate_delivery(project), "project_confirmation_invalid"
                )

    def test_final_confirmation_decision_must_be_confirmed(self):
        for key in (
            "topic_scope",
            "overall_solution",
            "requirements_database",
            "system_status",
            "formal_word",
            "final_delivery",
        ):
            for decision in ("rejected", "declined", "approved"):
                with self.subTest(
                    key=key, decision=decision
                ), tempfile.TemporaryDirectory() as tmp:
                    project = self.copy_complete_fixture(Path(tmp))
                    path = project / "project.yaml"
                    data = self.load_json(path)
                    data["confirmations"][key]["decision"] = decision
                    self.write_json(path, data)

                    self.assert_error(
                        delivery.validate_delivery(project),
                        "project_confirmation_invalid",
                    )

    def test_candidate_artifact_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            (project / "documents" / "论文正式版.docx").unlink()

            report = delivery.validate_delivery(project)

            self.assert_error(report, "candidate_artifacts_unavailable")
            self.assertIs(report["evidence"].get("candidate_manifest_current"), False)

    def test_symlink_candidate_artifact_paths_are_rejected(self):
        mutations = {
            "system_root": ("system", True),
            "documents_directory": ("documents", True),
            "planning_directory": ("planning", True),
            "formal_document": ("documents/论文正式版.docx", False),
            "format_profile": ("planning/word-format-profile.yaml", False),
        }
        for name, (relative, is_directory) in mutations.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                artifact = project / relative
                real_artifact = artifact.with_name(artifact.name + "-real")
                artifact.rename(real_artifact)
                artifact.symlink_to(real_artifact.name, target_is_directory=is_directory)

                self.assert_error(
                    delivery.validate_delivery(project),
                    "candidate_artifacts_unavailable",
                )

    def test_symlink_qa_directory_or_report_is_rejected(self):
        for relative, is_directory in (
            ("qa", True),
            ("qa/system-tests.json", False),
        ):
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                artifact = project / relative
                real_artifact = artifact.with_name(artifact.name + "-real")
                artifact.rename(real_artifact)
                artifact.symlink_to(real_artifact.name, target_is_directory=is_directory)

                self.assert_error(
                    delivery.validate_delivery(project), "qa_evidence_unsafe_path"
                )

    def test_symlink_state_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            state = project / "state.json"
            real = project / "state.json.real"
            state.rename(real)
            state.symlink_to(real.name)

            report = delivery.validate_delivery(project)

            self.assert_error(report, "workspace_file_unsafe_path")
            self.assertTrue(report["malformed"])

    def test_first_six_passed_and_delivery_in_progress_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            state_path = project / "state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["stages"]["delivery"]["status"] = "in_progress"
            state_path.write_text(json.dumps(state), encoding="utf-8")

            report = delivery.validate_delivery(project)
            completed = subprocess.run(
                [sys.executable, str(SCRIPT.resolve()), str(project)],
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertTrue(report["valid"], report)
            self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_delivery_pending_blocks_final_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            state_path = project / "state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["stages"]["delivery"]["status"] = "pending"
            state_path.write_text(json.dumps(state), encoding="utf-8")

            report = delivery.validate_delivery(project)
            completed = subprocess.run(
                [sys.executable, str(SCRIPT.resolve()), str(project)],
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertFalse(report["valid"])
            self.assertIn(
                "delivery_stage_not_ready", [item["code"] for item in report["errors"]]
            )
            self.assertEqual(completed.returncode, 2, completed.stderr)

    def test_delivery_already_passed_remains_valid(self):
        report = delivery.validate_delivery(Path("tests/fixtures/complete-project"))

        self.assertTrue(report["valid"], report)

    def test_unsupported_state_schema_blocks_as_malformed(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "state.json"
            state = self.load_json(path)
            state["schema_version"] = 2
            self.write_json(path, state)

            report = delivery.validate_delivery(project)

            self.assert_error(report, "state_schema_version_unsupported")
            self.assertTrue(report["malformed"])

    def test_passed_stage_requires_timestamp_and_string_notes(self):
        mutations = (
            ("confirmed_at", None),
            ("confirmed_at", "2026-08-23T00:00:00"),
            ("notes", None),
        )
        for field, value in mutations:
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "state.json"
                state = self.load_json(path)
                state["stages"]["topic"][field] = value
                self.write_json(path, state)

                report = delivery.validate_delivery(project)

                self.assert_error(report, "stage_state_invalid")
                self.assertTrue(report["malformed"])

    def test_delivery_stage_confirmation_contract(self):
        for status, confirmed_at, expected_valid in (
            ("in_progress", None, True),
            ("passed", None, False),
            ("passed", "2026-08-23T00:00:00", False),
        ):
            with self.subTest(status=status, confirmed_at=confirmed_at), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "state.json"
                state = self.load_json(path)
                state["stages"]["delivery"]["status"] = status
                state["stages"]["delivery"]["confirmed_at"] = confirmed_at
                self.write_json(path, state)

                report = delivery.validate_delivery(project)

                self.assertEqual(report["valid"], expected_valid, report)
                if not expected_valid:
                    self.assertIn(
                        "stage_state_invalid",
                        [item["code"] for item in report["errors"]],
                    )

    def test_final_validation_requires_current_stage_seven(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "state.json"
            state = self.load_json(path)
            state["current_stage"] = 6
            self.write_json(path, state)

            self.assert_error(
                delivery.validate_delivery(project), "current_stage_not_delivery"
            )

    def test_current_stage_float_seven_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            state_path = project / "state.json"
            state = self.load_json(state_path)
            state["current_stage"] = 7.0
            self.write_json(state_path, state)

            report = delivery.validate_delivery(project)

            self.assert_error(report, "current_stage_not_delivery")
            self.assertTrue(report["malformed"])

    def test_final_validation_requires_exact_stage_names(self):
        for mutation in ("missing", "extra"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "state.json"
                state = self.load_json(path)
                if mutation == "missing":
                    state["stages"].pop("topic")
                else:
                    state["stages"]["unexpected"] = {
                        "status": "passed",
                        "confirmed_at": "2026-08-23T00:00:00+08:00",
                        "notes": "",
                    }
                self.write_json(path, state)

                report = delivery.validate_delivery(project)

                self.assert_error(report, "stage_state_invalid")
                self.assertTrue(report["malformed"])

    def test_final_validation_requires_exact_stage_record_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "state.json"
            state = self.load_json(path)
            state["stages"]["topic"]["unexpected"] = True
            self.write_json(path, state)

            report = delivery.validate_delivery(project)

            self.assert_error(report, "stage_state_invalid")
            self.assertTrue(report["malformed"])

    def test_final_validation_reruns_intake_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "planning" / "word-format-profile.yaml"
            profile = self.load_json(path)
            profile["rules"]["page"] = {}
            self.write_json(path, profile)

            report = delivery.validate_delivery(project)

            self.assert_error(report, "intake_validation_failed")
            self.assertIn(
                "format_profile_rule_group_invalid",
                [item["code"] for item in report["errors"]],
            )

    def test_corrupt_pk_final_document_blocks_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            (project / "documents" / "论文正式版.docx").write_bytes(b"PK-not-a-zip")

            self.assert_error(
                delivery.validate_delivery(project), "formal_word_document_not_zip"
            )

    def test_final_document_with_bad_crc_blocks_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            document = project / "documents" / "论文正式版.docx"
            document.write_bytes(
                document.read_bytes().replace(b"w:document", b"w:documenX", 1)
            )

            self.assert_error(
                delivery.validate_delivery(project), "formal_word_document_corrupt"
            )

    def test_final_document_missing_required_ooxml_part_blocks_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            document = project / "documents" / "论文正式版.docx"
            with zipfile.ZipFile(document, "w") as archive:
                archive.writestr("[Content_Types].xml", "<Types/>")

            self.assert_error(
                delivery.validate_delivery(project), "formal_word_document_parts_missing"
            )

    def test_candidate_manifest_rejects_stale_artifact_hashes(self):
        mutations = {
            "formal_document": lambda project: (
                project / "documents" / "论文正式版.docx"
            ).write_bytes(
                (project / "documents" / "论文正式版.docx").read_bytes() + b"stale"
            ),
            "system": lambda project: (project / "system" / "README.md").write_text(
                "# Changed system\n", encoding="utf-8"
            ),
            "format_profile": lambda project: (
                project / "planning" / "word-format-profile.yaml"
            ).write_text(
                (project / "planning" / "word-format-profile.yaml").read_text(
                    encoding="utf-8"
                )
                + " ",
                encoding="utf-8",
            ),
        }
        for artifact, mutate in mutations.items():
            with self.subTest(artifact=artifact), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                mutate(project)

                self.assert_error(
                    delivery.validate_delivery(project), "candidate_manifest_stale"
                )

    def test_candidate_manifest_rejects_stale_template_and_profile_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            template = project / "sources" / "school-template.docx"
            template.write_bytes(template.read_bytes() + b"changed-template")
            profile_path = project / "planning" / "word-format-profile.yaml"
            profile = self.load_json(profile_path)
            profile["source_template_sha256"] = hashlib.sha256(template.read_bytes()).hexdigest()
            self.write_json(profile_path, profile)

            self.assert_error(
                delivery.validate_delivery(project), "candidate_manifest_stale"
            )

    def test_qa_reports_must_bind_to_current_candidate_manifest(self):
        for filename in (
            "system-tests.json",
            "content-consistency.json",
            "source-check.json",
            "word-render.json",
        ):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "qa" / filename
                report_data = self.load_json(path)
                report_data["candidate_manifest_sha256"] = "0" * 64
                self.write_json(path, report_data)

                self.assert_error(
                    delivery.validate_delivery(project), "qa_candidate_binding_stale"
                )

    def test_changed_candidate_manifest_makes_existing_reports_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "qa" / "candidate-manifest.json"
            manifest = self.load_json(path)
            manifest["candidate_version"] = "v0.1.1"
            self.write_json(path, manifest)

            self.assert_error(
                delivery.validate_delivery(project), "qa_candidate_binding_stale"
            )

    def test_boolean_manifest_and_report_schema_versions_are_rejected(self):
        files_and_codes = (
            ("candidate-manifest.json", "candidate_manifest_invalid"),
            ("system-tests.json", "qa_candidate_binding_invalid"),
            ("content-consistency.json", "qa_candidate_binding_invalid"),
            ("source-check.json", "qa_candidate_binding_invalid"),
            ("word-render.json", "qa_candidate_binding_invalid"),
        )
        for filename, code in files_and_codes:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "qa" / filename
                data = self.load_json(path)
                data["schema_version"] = True
                self.write_json(path, data)

                self.assert_error(delivery.validate_delivery(project), code)

    def test_system_report_requires_substantive_executed_evidence(self):
        mutations = (
            ("commands", []),
            ("environment", {}),
            ("environment", {"runtime": ""}),
            ("system_version", ""),
            ("results", []),
            ("results", [{"name": "not run", "executed": False, "status": "passed"}]),
            ("evidence_references", []),
            ("known_limitations", "none"),
        )
        for field, value in mutations:
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "qa" / "system-tests.json"
                data = self.load_json(path)
                data[field] = value
                self.write_json(path, data)

                self.assert_error(
                    delivery.validate_delivery(project), "system_report_invalid"
                )

    def test_system_report_covers_required_executed_categories(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "qa/system-tests.json"
            report = self.load_json(path)
            report["results"] = [
                result
                for result in report["results"]
                if result.get("category") != "application_startup"
            ]
            self.write_json(path, report)

            self.assert_error(
                delivery.validate_delivery(project), "system_report_invalid"
            )

    def test_each_required_system_category_binds_retained_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "qa/system-tests.json"
            report = self.load_json(path)
            report["results"] = [
                {"category": category, "name": category, "executed": True, "status": "passed"}
                for category in (
                    "database_initialization", "application_startup", "core_workflows"
                )
            ]
            self.write_json(path, report)

            self.assert_error(
                delivery.validate_delivery(project), "system_report_invalid"
            )

    def test_system_evidence_content_hash_must_remain_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            (project / "qa/evidence/system-test.txt").write_text(
                "changed evidence\n", encoding="utf-8"
            )

            self.assert_error(
                delivery.validate_delivery(project), "system_report_invalid"
            )

    def test_content_report_requires_checked_mappings_issues_and_time(self):
        mutations = (
            ("checked_mappings", []),
            ("issues", "none"),
            ("issues", [{"description": "unresolved mismatch"}]),
            ("checked_at", "2026-08-23T00:00:00"),
        )
        for field, value in mutations:
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "qa" / "content-consistency.json"
                data = self.load_json(path)
                data[field] = value
                self.write_json(path, data)

                self.assert_error(
                    delivery.validate_delivery(project),
                    "content_consistency_report_invalid",
                )

    def test_content_report_covers_all_consistency_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "qa/content-consistency.json"
            report = self.load_json(path)
            report["checked_mappings"] = [
                mapping
                for mapping in report["checked_mappings"]
                if mapping.get("dimension") != "limitations"
            ]
            self.write_json(path, report)

            self.assert_error(
                delivery.validate_delivery(project),
                "content_consistency_report_invalid",
            )

    def test_source_report_requires_checked_sources_state_reference_and_time(self):
        mutations = (
            ("checked_sources", []),
            ("checked_sources", [{"source": "fixture", "state": "", "reference": "x"}]),
            (
                "checked_sources",
                [{"source": "fixture", "state": "unverified", "reference": "x"}],
            ),
            ("checked_sources", [{"source": "fixture", "state": "verified", "reference": ""}]),
            ("unusable_sources", "none"),
            ("checked_at", "2026-08-23T00:00:00"),
        )
        for field, value in mutations:
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "qa" / "source-check.json"
                data = self.load_json(path)
                data[field] = value
                self.write_json(path, data)

                self.assert_error(
                    delivery.validate_delivery(project), "source_check_report_invalid"
                )

    def test_unverified_source_cannot_be_used_in_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "qa/source-check.json"
            report = self.load_json(path)
            report["checked_sources"][0].update(
                {"state": "user-supplied-unverified", "used_in_output": True}
            )
            self.write_json(path, report)

            self.assert_error(
                delivery.validate_delivery(project), "source_check_report_invalid"
            )

    def test_source_report_requires_stable_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "qa/source-check.json"
            report = self.load_json(path)
            report["checked_sources"][0].pop("id", None)
            self.write_json(path, report)

            self.assert_error(
                delivery.validate_delivery(project), "source_check_report_invalid"
            )

    def test_source_report_rejects_unhashable_ids_without_crashing(self):
        for malformed_id in ({}, []):
            with self.subTest(malformed_id=malformed_id), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "qa/source-check.json"
                report = self.load_json(path)
                report["checked_sources"][0]["id"] = malformed_id
                self.write_json(path, report)

                self.assert_error(
                    delivery.validate_delivery(project), "source_check_report_invalid"
                )

    def test_source_report_must_cover_every_inventory_id(self):
        inventory_items = (
            {
                "id": "omitted-external",
                "path": "",
                "reference": "https://example.invalid/source",
                "state": "verified",
                "used_in_output": False,
            },
            {
                "id": "omitted-used-local",
                "path": "sources/missing-local-source.txt",
                "reference": "",
                "state": "verified",
                "used_in_output": True,
            },
        )
        for inventory_item in inventory_items:
            with self.subTest(inventory_item=inventory_item), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "project.yaml"
                data = self.load_json(path)
                data["research"]["materials"].append(inventory_item)
                self.write_json(path, data)

                self.assert_error(
                    delivery.validate_delivery(project), "source_check_report_invalid"
                )

    def test_source_report_must_match_inventory_reference_state_and_use(self):
        for mismatch in ("reference", "state", "used_in_output"):
            with self.subTest(mismatch=mismatch), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                project_path = project / "project.yaml"
                project_data = self.load_json(project_path)
                inventory = project_data["research"]["materials"][0]
                report_path = project / "qa/source-check.json"
                report = self.load_json(report_path)
                checked = report["checked_sources"][0]
                checked["id"] = inventory["id"]
                if mismatch == "reference":
                    checked["reference"] = "https://example.invalid/other"
                    checked["sha256"] = None
                elif mismatch == "state":
                    inventory["state"] = "user-supplied-unverified"
                    inventory["used_in_output"] = False
                else:
                    inventory["used_in_output"] = False
                self.write_json(project_path, project_data)
                self.write_json(report_path, report)

                self.assert_error(
                    delivery.validate_delivery(project), "source_check_report_invalid"
                )

    def test_local_source_reference_hash_must_remain_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            (project / "sources/format-requirements/fixture-rules.txt").write_text(
                "changed source evidence\n", encoding="utf-8"
            )

            self.assert_error(
                delivery.validate_delivery(project), "source_check_report_invalid"
            )

    def test_word_render_requires_complete_current_inspection_metadata(self):
        fields = (
            "document",
            "document_sha256",
            "format_profile_sha256",
            "profile_version",
            "zoom_percent",
            "checked_at",
            "issues",
        )
        for field in fields:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                project = self.copy_complete_fixture(Path(tmp))
                path = project / "qa" / "word-render.json"
                manifest = self.load_json(path)
                manifest.pop(field)
                self.write_json(path, manifest)

                self.assert_error(
                    delivery.validate_delivery(project), "word_render_not_verified"
                )

    def test_word_render_rejects_nonempty_issues(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            path = project / "qa" / "word-render.json"
            manifest = self.load_json(path)
            manifest["issues"] = [{"page": 1, "description": "overlap"}]
            self.write_json(path, manifest)

            self.assert_error(
                delivery.validate_delivery(project), "word_render_not_verified"
            )

    def test_cli_returns_malformed_exit_code_for_invalid_state_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            (project / "state.json").write_text("not JSON", encoding="utf-8")

            completed = subprocess.run(
                [sys.executable, str(SCRIPT.resolve()), str(project)],
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(completed.returncode, 3, completed.stderr)

    def test_cli_rejects_json_output_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            outside = Path(tmp) / "outside.json"
            completed = subprocess.run(
                [
                    sys.executable, str(SCRIPT.resolve()), ".",
                    "--json-out", "../outside.json",
                ],
                capture_output=True,
                text=True,
                check=False,
                cwd=project,
            )

            self.assertEqual(completed.returncode, 3, completed.stderr)
            self.assertFalse(outside.exists())

    def test_cli_does_not_write_through_symlinked_qa_parent(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside_tmp:
            project = self.copy_complete_fixture(Path(tmp))
            qa = project / "qa"
            qa.rename(project / "qa.real")
            outside = Path(outside_tmp)
            qa.symlink_to(outside, target_is_directory=True)
            completed = subprocess.run(
                [
                    sys.executable, str(SCRIPT.resolve()), ".",
                    "--json-out", "qa/result.json",
                ],
                capture_output=True,
                text=True,
                check=False,
                cwd=project,
            )

            self.assertEqual(completed.returncode, 3, completed.stderr)
            self.assertFalse((outside / "result.json").exists())

    def test_missing_qa_evidence_blocks_delivery_without_malformed_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            (project / "qa" / "source-check.json").unlink()

            report = delivery.validate_delivery(project)
            completed = subprocess.run(
                [sys.executable, str(SCRIPT.resolve()), str(project)],
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertFalse(report["valid"])
            self.assertIn(
                "source_check_not_passed", [item["code"] for item in report["errors"]]
            )
            self.assertFalse(report["malformed"])
            self.assertEqual(completed.returncode, 2, completed.stderr)

    def test_unpassed_stage_blocks_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            state_path = project / "state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["stages"]["word"]["status"] = "failed"
            state_path.write_text(json.dumps(state), encoding="utf-8")

            report = delivery.validate_delivery(project)

            self.assertFalse(report["valid"])
            self.assertIn("stage_not_passed", [item["code"] for item in report["errors"]])

    def test_incomplete_word_render_inspection_blocks_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = self.copy_complete_fixture(Path(tmp))
            manifest_path = project / "qa" / "word-render.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest.update({"page_count": 2, "inspected_pages": [1]})
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            report = delivery.validate_delivery(project)

            self.assertFalse(report["valid"])
            self.assertIn("word_render_not_verified", [item["code"] for item in report["errors"]])

    def test_boolean_page_count_blocks_delivery(self):
        report = delivery.validate_delivery(
            Path("tests/fixtures/complete-project"),
            overrides={
                "render_manifest": {
                    "status": "passed",
                    "page_count": True,
                    "inspected_pages": [1],
                }
            },
        )

        self.assertFalse(report["valid"])
        self.assertIn(
            "word_render_not_verified", [item["code"] for item in report["errors"]]
        )

    def test_boolean_inspected_page_blocks_delivery(self):
        report = delivery.validate_delivery(
            Path("tests/fixtures/complete-project"),
            overrides={
                "render_manifest": {
                    "status": "passed",
                    "page_count": 1,
                    "inspected_pages": [True],
                }
            },
        )

        self.assertFalse(report["valid"])
        self.assertIn(
            "word_render_not_verified", [item["code"] for item in report["errors"]]
        )


if __name__ == "__main__":
    unittest.main()
