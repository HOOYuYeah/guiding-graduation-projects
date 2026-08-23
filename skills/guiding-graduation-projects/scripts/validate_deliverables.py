from __future__ import annotations

import argparse
from datetime import datetime
import json
import re
import sys
from pathlib import Path

from common import (
    ContainedPathError,
    directory_sha256,
    docx_package_error,
    file_sha256,
    is_readable_regular_file,
    load_data,
    resolve_contained_path,
    write_data,
)
from validate_intake import validate_project


STAGES = (
    "intake",
    "topic",
    "solution",
    "system",
    "word",
    "consistency",
    "delivery",
)
STAGE_RECORD_FIELDS = frozenset({"status", "confirmed_at", "notes"})
ARTIFACTS = ("formal_document", "system", "format_profile", "template")
ARTIFACT_FIELDS = frozenset({"path", "sha256", "version"})
MANIFEST_PATH = "qa/candidate-manifest.json"
FORMAL_DOCUMENT_PATH = "documents/论文正式版.docx"
FORMAT_PROFILE_PATH = "planning/word-format-profile.yaml"
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")
SOURCE_STATES = frozenset(
    {"verified", "unusable", "user-supplied-unverified"}
)
FINAL_CONFIRMATIONS = frozenset(
    {
        "topic_scope",
        "overall_solution",
        "requirements_database",
        "system_status",
        "formal_word",
        "final_delivery",
    }
)
CONFIRMATION_FIELDS = frozenset({"actor", "decision", "confirmed_at", "notes"})
CONFIRMED_DECISION = "confirmed"
SYSTEM_CATEGORIES = frozenset(
    {"database_initialization", "application_startup", "core_workflows"}
)
CONSISTENCY_DIMENSIONS = frozenset(
    {
        "research_questions",
        "methods",
        "roles",
        "functions",
        "entities",
        "screenshots",
        "tests",
        "results",
        "limitations",
        "conclusions",
    }
)


def issue(code: str, message: str) -> dict:
    return {"code": code, "message": message}


def non_empty(data: object) -> bool:
    return isinstance(data, str) and bool(data.strip())


def is_timestamp(data: object) -> bool:
    if not non_empty(data):
        return False
    try:
        parsed = datetime.fromisoformat(data.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def read_data(
    project_dir: Path,
    relative_path: str,
    errors: list[dict],
    malformed: list[bool],
) -> dict | None:
    try:
        path = resolve_contained_path(project_dir, relative_path)
    except ContainedPathError:
        errors.append(
            issue(
                "workspace_file_unsafe_path",
                f"required workspace file and its parents must not be symlinks: {relative_path}",
            )
        )
        malformed[0] = True
        return None
    if not path.is_file():
        errors.append(issue("workspace_file_missing", f"required workspace file is missing: {path}"))
        malformed[0] = True
        return None
    try:
        return load_data(path)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError):
        errors.append(issue("workspace_file_invalid", f"required workspace file is invalid: {path}"))
        malformed[0] = True
        return None


def required_evidence(
    project_dir: Path,
    name: str,
    errors: list[dict],
    malformed: list[bool],
    overrides: dict | None,
) -> dict | None:
    if name == "word-render.json" and overrides and "render_manifest" in overrides:
        return overrides["render_manifest"]

    try:
        path = resolve_contained_path(project_dir, f"qa/{name}")
    except ContainedPathError:
        errors.append(
            issue(
                "qa_evidence_unsafe_path",
                f"QA evidence and its project-relative parents must not be symlinks: {name}",
            )
        )
        malformed[0] = True
        return None
    if not path.is_file():
        errors.append(issue("qa_evidence_missing", f"required QA evidence is missing: {name}"))
        return None
    try:
        report = load_data(path)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError):
        errors.append(issue("qa_evidence_invalid", f"required QA evidence is invalid: {name}"))
        malformed[0] = True
        return None

    if name == "system-tests.json" and overrides and "system" in overrides:
        report = dict(report)
        report["status"] = overrides["system"]
    return report


def safe_hash(path: Path) -> str | None:
    try:
        return file_sha256(path)
    except OSError:
        return None


def safe_contained_hash(project_dir: Path, relative_path: str) -> str | None:
    try:
        path = resolve_contained_path(project_dir, relative_path)
    except ContainedPathError:
        return None
    return safe_hash(path)


def validate_state(state: dict, errors: list[dict], evidence: dict, malformed: list[bool]) -> None:
    if type(state.get("schema_version")) is not int or state.get("schema_version") != 1:
        errors.append(
            issue("state_schema_version_unsupported", "state.json schema_version must be 1")
        )
        malformed[0] = True

    if type(state.get("current_stage")) is not int or state.get("current_stage") != 7:
        errors.append(
            issue("current_stage_not_delivery", "state.json current_stage must be 7")
        )
        malformed[0] = True

    stages = state.get("stages")
    if not isinstance(stages, dict):
        errors.append(issue("stage_state_invalid", "state.json must contain a stages object"))
        malformed[0] = True
        return

    if set(stages) != set(STAGES):
        errors.append(
            issue(
                "stage_state_invalid",
                "state.json stages must contain exactly intake through delivery",
            )
        )
        malformed[0] = True

    for stage in STAGES:
        record = stages.get(stage)
        if not isinstance(record, dict) or set(record) != STAGE_RECORD_FIELDS:
            errors.append(
                issue("stage_state_invalid", f"stage record is invalid: {stage}")
            )
            malformed[0] = True
            continue

        status = record.get("status")
        evidence[f"stage:{stage}"] = status
        confirmation = record.get("confirmed_at")
        metadata_is_valid = isinstance(status, str) and isinstance(record.get("notes"), str)
        if status == "passed":
            metadata_is_valid = metadata_is_valid and is_timestamp(confirmation)
        elif stage == "delivery" and status == "in_progress":
            metadata_is_valid = metadata_is_valid and (
                confirmation is None or is_timestamp(confirmation)
            )
        if not metadata_is_valid:
            errors.append(
                issue(
                    "stage_state_invalid",
                    f"stage status, confirmation time, or notes are invalid: {stage}",
                )
            )
            malformed[0] = True

        if stage == "delivery":
            if status not in ("in_progress", "passed"):
                errors.append(
                    issue(
                        "delivery_stage_not_ready",
                        "delivery stage must be in_progress or passed during final validation",
                    )
                )
        elif status != "passed":
            errors.append(issue("stage_not_passed", f"stage must be passed: {stage}"))


def expected_candidate_artifacts(project_dir: Path) -> tuple[dict, dict, dict[str, dict]] | None:
    try:
        project_path = resolve_contained_path(project_dir, "project.yaml")
        project = load_data(project_path)
        profile_path = resolve_contained_path(project_dir, FORMAT_PROFILE_PATH)
        profile = load_data(profile_path)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError):
        return None

    school = project.get("school")
    template_path = school.get("template") if isinstance(school, dict) else None
    if not non_empty(template_path):
        return None

    try:
        candidate_paths = {
            "formal_document": resolve_contained_path(project_dir, FORMAL_DOCUMENT_PATH),
            "system": resolve_contained_path(project_dir, "system"),
            "format_profile": profile_path,
            "template": resolve_contained_path(project_dir, template_path),
        }
        hashes = {
            "formal_document": file_sha256(candidate_paths["formal_document"]),
            "system": directory_sha256(candidate_paths["system"]),
            "format_profile": file_sha256(candidate_paths["format_profile"]),
            "template": file_sha256(candidate_paths["template"]),
        }
    except (OSError, ValueError):
        return None

    artifacts = {
        "formal_document": {"path": FORMAL_DOCUMENT_PATH, "sha256": hashes["formal_document"]},
        "system": {"path": "system", "sha256": hashes["system"]},
        "format_profile": {
            "path": FORMAT_PROFILE_PATH,
            "sha256": hashes["format_profile"],
            "version": profile.get("profile_version"),
        },
        "template": {
            "path": template_path,
            "sha256": hashes["template"],
            "version": profile.get("source_template_version"),
        },
    }
    return project, profile, artifacts


def validate_candidate_manifest(
    manifest: dict,
    expected: tuple[dict, dict, dict[str, dict]] | None,
    errors: list[dict],
    malformed: list[bool],
) -> bool:
    if (
        set(manifest) != {"schema_version", "candidate_version", "artifacts"}
        or type(manifest.get("schema_version")) is not int
        or manifest.get("schema_version") != 1
        or not non_empty(manifest.get("candidate_version"))
        or not isinstance(manifest.get("artifacts"), dict)
        or set(manifest["artifacts"]) != set(ARTIFACTS)
    ):
        errors.append(
            issue("candidate_manifest_invalid", "candidate manifest has an invalid schema")
        )
        malformed[0] = True
        return False

    artifacts = manifest["artifacts"]
    for name in ARTIFACTS:
        binding = artifacts[name]
        if (
            not isinstance(binding, dict)
            or set(binding) != ARTIFACT_FIELDS
            or not non_empty(binding.get("path"))
            or not non_empty(binding.get("version"))
            or not non_empty(binding.get("sha256"))
            or SHA256_PATTERN.fullmatch(binding["sha256"]) is None
        ):
            errors.append(
                issue(
                    "candidate_manifest_invalid",
                    f"candidate manifest artifact binding is invalid: {name}",
                )
            )
            malformed[0] = True
            return False

    if expected is None:
        return False

    _, _, current = expected
    candidate_version = manifest["candidate_version"]
    current["formal_document"]["version"] = candidate_version
    current["system"]["version"] = candidate_version
    if any(artifacts[name] != current[name] for name in ARTIFACTS):
        errors.append(
            issue(
                "candidate_manifest_stale",
                "candidate manifest does not match the current delivery artifacts",
            )
        )
        return False
    return True


def validate_report_binding(
    report: dict,
    name: str,
    candidate_manifest_sha256: str | None,
    errors: list[dict],
    malformed: list[bool],
) -> None:
    binding_hash = report.get("candidate_manifest_sha256")
    if (
        type(report.get("schema_version")) is not int
        or report.get("schema_version") != 1
        or report.get("candidate_manifest_path") != MANIFEST_PATH
        or not non_empty(binding_hash)
        or SHA256_PATTERN.fullmatch(binding_hash) is None
    ):
        errors.append(
            issue(
                "qa_candidate_binding_invalid",
                f"QA report has an invalid candidate binding: {name}",
            )
        )
        malformed[0] = True
    elif candidate_manifest_sha256 is not None and binding_hash != candidate_manifest_sha256:
        errors.append(
            issue(
                "qa_candidate_binding_stale",
                f"QA report is bound to a stale candidate manifest: {name}",
            )
        )


def valid_reference_files(project_dir: Path, references: object) -> set[str] | None:
    if not isinstance(references, list) or not references:
        return None
    retained: set[str] = set()
    for reference in references:
        if (
            not isinstance(reference, dict)
            or set(reference) != {"path", "sha256"}
            or not non_empty(reference.get("path"))
            or not non_empty(reference.get("sha256"))
            or SHA256_PATTERN.fullmatch(reference["sha256"]) is None
        ):
            return None
        try:
            path = resolve_contained_path(project_dir, reference["path"])
        except ContainedPathError:
            return None
        if not is_readable_regular_file(path) or file_sha256(path) != reference["sha256"]:
            return None
        retained.add(reference["path"])
    return retained


def validate_system_report(
    project_dir: Path,
    report: dict,
    expected_system_version: object,
    errors: list[dict],
    malformed: list[bool],
) -> None:
    commands = report.get("commands")
    environment = report.get("environment")
    results = report.get("results")
    retained = valid_reference_files(project_dir, report.get("evidence_references"))
    results_are_valid = (
        isinstance(results, list)
        and bool(results)
        and all(
            isinstance(result, dict)
            and non_empty(result.get("category"))
            and non_empty(result.get("name"))
            and result.get("executed") is True
            and result.get("status") == "passed"
            and isinstance(result.get("evidence_references"), list)
            and bool(result["evidence_references"])
            and all(
                non_empty(reference)
                and retained is not None
                and reference in retained
                for reference in result["evidence_references"]
            )
            for result in results
        )
        and SYSTEM_CATEGORIES.issubset({result["category"] for result in results})
    )
    valid = (
        isinstance(commands, list)
        and bool(commands)
        and all(non_empty(command) for command in commands)
        and isinstance(environment, dict)
        and bool(environment)
        and all(non_empty(key) and non_empty(value) for key, value in environment.items())
        and non_empty(report.get("system_version"))
        and report.get("system_version") == expected_system_version
        and results_are_valid
        and retained is not None
        and isinstance(report.get("known_limitations"), list)
    )
    if not valid:
        errors.append(
            issue(
                "system_report_invalid",
                "system test report must contain executed commands, environment, current version, passed results, evidence references, and known limitations",
            )
        )
        malformed[0] = True


def validate_content_report(
    report: dict, errors: list[dict], malformed: list[bool]
) -> None:
    mappings = report.get("checked_mappings")
    valid = (
        isinstance(mappings, list)
        and bool(mappings)
        and all(
            isinstance(mapping, dict)
            and mapping.get("dimension") in CONSISTENCY_DIMENSIONS
            and non_empty(mapping.get("name"))
            and mapping.get("status") == "matched"
            for mapping in mappings
        )
        and CONSISTENCY_DIMENSIONS.issubset(
            {mapping["dimension"] for mapping in mappings}
        )
        and report.get("issues") == []
        and is_timestamp(report.get("checked_at"))
    )
    if not valid:
        errors.append(
            issue(
                "content_consistency_report_invalid",
                "content consistency report must contain checked mappings, an empty issues list, and checked_at",
            )
        )
        malformed[0] = True


def project_source_inventory(project_dir: Path) -> dict[str, dict] | None:
    try:
        project_path = resolve_contained_path(project_dir, "project.yaml")
        project = load_data(project_path)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError):
        return None
    research = project.get("research")
    if not isinstance(research, dict):
        return None
    materials = research.get("materials")
    data_sources = research.get("data_sources")
    if not isinstance(materials, list) or not isinstance(data_sources, list):
        return None
    inventory: dict[str, dict] = {}
    for item in materials + data_sources:
        if not isinstance(item, dict) or not non_empty(item.get("id")):
            return None
        source_id = item["id"]
        if source_id in inventory:
            return None
        path = item.get("path")
        reference = item.get("reference")
        canonical_reference = path if non_empty(path) else reference
        if (
            not non_empty(canonical_reference)
            or item.get("state") not in SOURCE_STATES
            or type(item.get("used_in_output")) is not bool
        ):
            return None
        inventory[source_id] = {
            "reference": canonical_reference,
            "state": item["state"],
            "used_in_output": item["used_in_output"],
        }
    return inventory


def valid_checked_source(
    project_dir: Path, source: object, inventory_item: dict
) -> bool:
    if (
        not isinstance(source, dict)
        or set(source)
        != {"id", "source", "state", "reference", "used_in_output", "sha256"}
    ):
        return False
    state = source.get("state")
    used = source.get("used_in_output")
    reference = source.get("reference")
    if (
        not non_empty(source.get("id"))
        or not non_empty(source.get("source"))
        or state not in SOURCE_STATES
        or not non_empty(reference)
        or type(used) is not bool
        or (state != "verified" and used)
        or reference != inventory_item["reference"]
        or state != inventory_item["state"]
        or used != inventory_item["used_in_output"]
    ):
        return False

    is_external = reference.startswith(("http://", "https://", "doi:", "10."))
    source_hash = source.get("sha256")
    if is_external:
        return source_hash is None
    if (
        not non_empty(source_hash)
        or SHA256_PATTERN.fullmatch(source_hash) is None
    ):
        return False
    try:
        path = resolve_contained_path(project_dir, reference)
    except ContainedPathError:
        return False
    return is_readable_regular_file(path) and file_sha256(path) == source_hash


def validate_source_report(
    project_dir: Path, report: dict, errors: list[dict], malformed: list[bool]
) -> None:
    sources = report.get("checked_sources")
    inventory = project_source_inventory(project_dir)
    source_ids = (
        [source.get("id") for source in sources]
        if isinstance(sources, list) and all(isinstance(source, dict) for source in sources)
        else []
    )
    valid = (
        isinstance(sources, list)
        and bool(sources)
        and inventory is not None
        and all(non_empty(source_id) for source_id in source_ids)
        and len(source_ids) == len(set(source_ids))
        and set(source_ids) == set(inventory)
        and all(
            valid_checked_source(project_dir, source, inventory[source["id"]])
            for source in sources
        )
        and isinstance(report.get("unusable_sources"), list)
        and is_timestamp(report.get("checked_at"))
    )
    if not valid:
        errors.append(
            issue(
                "source_check_report_invalid",
                "source report must contain checked sources with states/references, unusable_sources, and checked_at",
            )
        )
        malformed[0] = True


def validate_project_confirmations(
    project_dir: Path, errors: list[dict], malformed: list[bool]
) -> None:
    try:
        project_path = resolve_contained_path(project_dir, "project.yaml")
        project = load_data(project_path)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError):
        return
    confirmations = project.get("confirmations")
    if not isinstance(confirmations, dict) or not FINAL_CONFIRMATIONS.issubset(confirmations):
        errors.append(
            issue(
                "project_confirmation_missing",
                "final validation requires all six project confirmation records",
            )
        )
        return
    for name in FINAL_CONFIRMATIONS:
        record = confirmations[name]
        if (
            not isinstance(record, dict)
            or set(record) != CONFIRMATION_FIELDS
            or not non_empty(record.get("actor"))
            or record.get("decision") != CONFIRMED_DECISION
            or not is_timestamp(record.get("confirmed_at"))
            or not isinstance(record.get("notes"), str)
        ):
            errors.append(
                issue(
                    "project_confirmation_invalid",
                    f"project confirmation metadata is invalid: {name}",
                )
            )
            malformed[0] = True


def validate_delivery(project_dir: Path, overrides: dict | None = None) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []
    malformed = [False]
    evidence: dict[str, object] = {}

    intake_report = validate_project(project_dir)
    evidence["intake"] = intake_report["valid"]
    if not intake_report["valid"]:
        errors.append(
            issue("intake_validation_failed", "current project intake validation must pass")
        )
        errors.extend(intake_report["errors"])

    validate_project_confirmations(project_dir, errors, malformed)

    state = read_data(project_dir, "state.json", errors, malformed)
    if state is not None:
        validate_state(state, errors, evidence, malformed)

    try:
        document = resolve_contained_path(project_dir, FORMAL_DOCUMENT_PATH)
    except ContainedPathError:
        document = None
        errors.append(
            issue(
                "formal_word_document_unsafe_path",
                "final Word document and its project-relative parents must not be symlinks",
            )
        )
        malformed[0] = True
    evidence["formal_word_document"] = document is not None and document.is_file()
    if document is None:
        pass
    elif not document.is_file():
        errors.append(issue("formal_word_document_missing", "final Word document is missing"))
    else:
        package_error = docx_package_error(document)
        package_codes = {
            "not_zip": (
                "formal_word_document_not_zip",
                "final Word document must be a valid DOCX ZIP",
            ),
            "corrupt": (
                "formal_word_document_corrupt",
                "final Word document ZIP has corrupt members",
            ),
            "parts_missing": (
                "formal_word_document_parts_missing",
                "final Word document must contain [Content_Types].xml and word/document.xml",
            ),
        }
        if package_error in package_codes:
            code, message = package_codes[package_error]
            errors.append(issue(code, message))

    try:
        resolve_contained_path(project_dir, "system")
        readme = resolve_contained_path(project_dir, "system/README.md")
    except ContainedPathError:
        readme = None
        errors.append(
            issue(
                "system_candidate_unsafe_path",
                "system candidate and its project-relative parents must not be symlinks",
            )
        )
        malformed[0] = True
    try:
        readme_is_non_empty = (
            readme is not None
            and readme.is_file()
            and bool(readme.read_text(encoding="utf-8").strip())
        )
    except (OSError, UnicodeDecodeError):
        readme_is_non_empty = False
    evidence["system_readme"] = readme_is_non_empty
    if not readme_is_non_empty:
        errors.append(issue("system_readme_missing", "system README must be non-empty"))

    candidate_manifest = required_evidence(
        project_dir, "candidate-manifest.json", errors, malformed, overrides
    )
    candidate_manifest_sha256 = safe_contained_hash(project_dir, MANIFEST_PATH)
    expected = expected_candidate_artifacts(project_dir)
    if expected is None:
        errors.append(
            issue(
                "candidate_artifacts_unavailable",
                "current candidate artifacts could not be resolved and hashed",
            )
        )
    evidence["candidate_manifest"] = candidate_manifest
    candidate_manifest_current = False
    if isinstance(candidate_manifest, dict):
        candidate_manifest_current = validate_candidate_manifest(
            candidate_manifest, expected, errors, malformed
        )
    evidence["candidate_manifest_current"] = candidate_manifest_current

    expected_system_version = None
    if isinstance(candidate_manifest, dict):
        artifacts = candidate_manifest.get("artifacts")
        system_binding = artifacts.get("system") if isinstance(artifacts, dict) else None
        if isinstance(system_binding, dict):
            expected_system_version = system_binding.get("version")

    reports = {
        "system": ("system-tests.json", "system_gate_not_passed"),
        "consistency": ("content-consistency.json", "content_consistency_not_passed"),
        "sources": ("source-check.json", "source_check_not_passed"),
    }
    for key, (filename, code) in reports.items():
        report = required_evidence(project_dir, filename, errors, malformed, overrides)
        status = report.get("status") if isinstance(report, dict) else None
        evidence[key] = status
        if status != "passed":
            errors.append(issue(code, f"QA evidence must be passed: {filename}"))
        if isinstance(report, dict):
            validate_report_binding(
                report, filename, candidate_manifest_sha256, errors, malformed
            )
            if key == "system":
                validate_system_report(
                    project_dir,
                    report,
                    expected_system_version,
                    errors,
                    malformed,
                )
            elif key == "consistency":
                validate_content_report(report, errors, malformed)
            else:
                validate_source_report(project_dir, report, errors, malformed)

    render_manifest = required_evidence(
        project_dir, "word-render.json", errors, malformed, overrides
    )
    evidence["word_render"] = render_manifest
    if not isinstance(render_manifest, dict):
        errors.append(issue("word_render_not_verified", "Word render evidence is missing"))
    else:
        validate_report_binding(
            render_manifest,
            "word-render.json",
            candidate_manifest_sha256,
            errors,
            malformed,
        )
        page_count = render_manifest.get("page_count")
        inspected_pages = render_manifest.get("inspected_pages")
        page_count_is_valid = type(page_count) is int and page_count > 0
        expected_pages = list(range(1, page_count + 1)) if page_count_is_valid else []
        inspected_pages_are_integers = isinstance(inspected_pages, list) and all(
            type(page) is int for page in inspected_pages
        )

        current_document_hash = None
        current_profile_hash = None
        profile_version = None
        if expected is not None:
            current_document_hash = expected[2]["formal_document"]["sha256"]
            current_profile_hash = expected[2]["format_profile"]["sha256"]
            profile_version = expected[1].get("profile_version")

        render_is_current = (
            render_manifest.get("status") == "passed"
            and render_manifest.get("document") == FORMAL_DOCUMENT_PATH
            and render_manifest.get("document_sha256") == current_document_hash
            and render_manifest.get("format_profile_sha256") == current_profile_hash
            and render_manifest.get("profile_version") == profile_version
            and render_manifest.get("zoom_percent") == 100
            and is_timestamp(render_manifest.get("checked_at"))
            and render_manifest.get("issues") == []
            and page_count_is_valid
            and inspected_pages_are_integers
            and inspected_pages == expected_pages
        )
        if not render_is_current:
            errors.append(
                issue(
                    "word_render_not_verified",
                    "Word render evidence must bind current artifacts and inspect every page at 100% zoom",
                )
            )

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "evidence": evidence,
        "malformed": malformed[0],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate graduation project delivery.")
    parser.add_argument("project_dir", type=Path)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    output_path = None
    if args.json_out is not None:
        try:
            output_path = resolve_contained_path(args.project_dir, args.json_out)
        except ContainedPathError as error:
            print(f"unsafe --json-out: {error}", file=sys.stderr)
            return 3

    report = validate_delivery(args.project_dir)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if output_path is not None:
        try:
            write_data(output_path, report)
        except (OSError, ValueError) as error:
            print(f"cannot write --json-out: {error}", file=sys.stderr)
            return 3
    if report["valid"]:
        return 0
    return 3 if report["malformed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
