from __future__ import annotations

import argparse
from datetime import datetime
import json
import re
import sys
from pathlib import Path

from common import (
    ContainedPathError,
    SymlinkPathError,
    docx_package_error,
    file_sha256,
    is_readable_regular_file,
    load_data,
    resolve_contained_path,
    write_data,
)


RULE_GROUPS = (
    "page",
    "typography",
    "paragraphs",
    "headings",
    "sections",
    "headers_footers",
    "toc",
    "abstracts",
    "figures_tables_formulas",
    "citations",
    "references",
    "appendices",
)
SCOPE_FIELDS = frozenset({"school", "college", "major", "academic_year"})
RULE_ITEM_FIELDS = frozenset(
    {"field", "value", "source_path", "locator", "applicable_scope", "state"}
)
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")
PROJECT_FIELDS = frozenset(
    {
        "schema_version",
        "client",
        "timeline",
        "school",
        "topic",
        "research",
        "system",
        "generation",
        "confirmations",
    }
)
SOURCE_ITEM_FIELDS = frozenset({"id", "path", "reference", "state", "used_in_output"})
SOURCE_STATES = frozenset({"verified", "user-supplied-unverified", "unusable"})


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


def exact_value(data: object) -> bool:
    if data is None:
        return False
    if isinstance(data, str):
        return bool(data.strip())
    if isinstance(data, (dict, list, tuple, set)):
        return bool(data)
    return True


def valid_rule_item(data: object) -> bool:
    if not isinstance(data, dict) or not RULE_ITEM_FIELDS.issubset(data):
        return False
    return (
        data.get("state") == "verified"
        and non_empty(data.get("field"))
        and exact_value(data.get("value"))
        and non_empty(data.get("source_path"))
        and non_empty(data.get("locator"))
        and isinstance(data.get("applicable_scope"), dict)
        and bool(data["applicable_scope"])
    )


def valid_rule_group(data: object) -> bool:
    if not isinstance(data, dict) or not data:
        return False
    if data.get("state") == "unverified":
        return non_empty(data.get("reason"))
    if data.get("state") != "verified":
        return False
    items = data.get("items")
    return isinstance(items, list) and bool(items) and all(valid_rule_item(item) for item in items)


def verified_rule_source_error(project_dir: Path, group: dict) -> str | None:
    if group.get("state") != "verified":
        return None
    for item in group["items"]:
        try:
            source = resolve_contained_path(project_dir, item["source_path"])
        except ContainedPathError:
            return "invalid"
        if not is_readable_regular_file(source):
            return "invalid"
        expected_hash = item.get("source_sha256")
        if (
            not non_empty(expected_hash)
            or SHA256_PATTERN.fullmatch(expected_hash) is None
            or file_sha256(source) != expected_hash
        ):
            return "hash_invalid"
    return None


def valid_source_item(data: object) -> bool:
    if not isinstance(data, dict) or set(data) != SOURCE_ITEM_FIELDS:
        return False
    path = data.get("path")
    reference = data.get("reference")
    state = data.get("state")
    used = data.get("used_in_output")
    return (
        non_empty(data.get("id"))
        and isinstance(path, str)
        and isinstance(reference, str)
        and (non_empty(path) or non_empty(reference))
        and state in SOURCE_STATES
        and type(used) is bool
        and (state == "verified" or used is False)
    )


def project_schema_is_valid(project: dict) -> bool:
    client = project.get("client")
    timeline = project.get("timeline")
    school = project.get("school")
    topic = project.get("topic")
    research = project.get("research")
    system = project.get("system")
    generation = project.get("generation")
    if (
        set(project) != PROJECT_FIELDS
        or type(project.get("schema_version")) is not int
        or project.get("schema_version") != 1
        or not isinstance(client, dict)
        or set(client) != {"id", "major", "school"}
        or not isinstance(timeline, dict)
        or set(timeline) != {"deadlines"}
        or not isinstance(school, dict)
        or set(school) != {"template", "requirements"}
        or not isinstance(school.get("requirements"), list)
        or not isinstance(topic, dict)
        or set(topic) != {"title", "background", "objectives", "questions"}
        or not isinstance(topic.get("background"), str)
        or not isinstance(topic.get("objectives"), list)
        or not isinstance(topic.get("questions"), list)
        or not isinstance(research, dict)
        or set(research) != {"materials", "data_sources"}
        or not isinstance(system, dict)
        or set(system) != {"requested_stack", "default_stack"}
        or not isinstance(system.get("requested_stack"), list)
        or not isinstance(system.get("default_stack"), list)
        or not isinstance(generation, dict)
        or set(generation) != {"language", "track_changes"}
        or not non_empty(generation.get("language"))
        or type(generation.get("track_changes")) is not bool
        or not isinstance(project.get("confirmations"), dict)
    ):
        return False
    return True


def research_inventory_is_valid(project: dict) -> bool:
    research = project.get("research")
    if not isinstance(research, dict):
        return False
    materials = research.get("materials")
    data_sources = research.get("data_sources")
    if not isinstance(materials, list) or not isinstance(data_sources, list):
        return False
    sources = materials + data_sources
    return (
        bool(sources)
        and all(valid_source_item(source) for source in sources)
        and len({source["id"] for source in sources}) == len(sources)
    )


def read_required_data(path: Path, missing_code: str, invalid_code: str, errors: list[dict]) -> dict | None:
    if not path.is_file():
        errors.append(issue(missing_code, f"required file is missing: {path.name}"))
        return None
    try:
        return load_data(path)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError):
        errors.append(issue(invalid_code, f"required file is invalid: {path.name}"))
        return None


def project_template_path(project_dir: Path, project: dict, errors: list[dict]) -> Path | None:
    school = project.get("school")
    template_value = school.get("template") if isinstance(school, dict) else None
    if not non_empty(template_value):
        errors.append(issue("school_template_path_missing", "school.template must be set"))
        return None

    try:
        return resolve_contained_path(project_dir, template_value)
    except SymlinkPathError:
        resolved = (project_dir / template_value).resolve(strict=False)
        try:
            resolved.relative_to(project_dir)
        except ValueError:
            code = "school_template_outside_project"
            message = "school.template must remain inside the project"
        else:
            code = "school_template_unsafe_path"
            message = "school.template and its project-relative parents must not be symlinks"
        errors.append(issue(code, message))
        return None
    except ContainedPathError:
        errors.append(
            issue("school_template_outside_project", "school.template must remain inside the project")
        )
        return None


def validate_project(project_dir: Path) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []
    if project_dir.is_symlink():
        errors.append(
            issue(
                "workspace_file_unsafe_path",
                "project workspace and required files must not use symlinks",
            )
        )
        return {
            "valid": False,
            "errors": errors,
            "warnings": warnings,
            "next_action": "Resolve intake blockers before generating a formal Word document.",
        }
    project_dir = project_dir.resolve()

    workspace_data: dict[str, dict | None] = {}
    for relative, missing_code, invalid_code in (
        ("project.yaml", "project_file_missing", "project_file_invalid"),
        ("state.json", "state_file_missing", "state_file_invalid"),
    ):
        try:
            path = resolve_contained_path(project_dir, relative)
        except ContainedPathError:
            errors.append(
                issue(
                    "workspace_file_unsafe_path",
                    f"required workspace file and its parents must not be symlinks: {relative}",
                )
            )
            workspace_data[relative] = None
        else:
            workspace_data[relative] = read_required_data(
                path, missing_code, invalid_code, errors
            )
    project = workspace_data["project.yaml"]
    try:
        profile_path = resolve_contained_path(
            project_dir, "planning/word-format-profile.yaml"
        )
    except ContainedPathError:
        errors.append(
            issue(
                "format_profile_unsafe_path",
                "format profile and its project-relative parents must not be symlinks",
            )
        )
        profile = None
    else:
        profile = read_required_data(
            profile_path,
            "format_profile_missing",
            "format_profile_invalid",
            errors,
        )

    template: Path | None = None
    template_value: str | None = None
    client: dict | None = None
    if project is not None:
        if not project_schema_is_valid(project):
            errors.append(
                issue(
                    "project_schema_invalid",
                    "project.yaml must contain the exact supported top-level and group schemas",
                )
            )
        if not research_inventory_is_valid(project):
            errors.append(
                issue(
                    "research_inventory_invalid",
                    "research materials and data_sources must contain a strict non-empty source inventory",
                )
            )
        client = project.get("client")
        for field, code in (
            (client.get("id") if isinstance(client, dict) else None, "client_id_missing"),
            (client.get("major") if isinstance(client, dict) else None, "client_major_missing"),
            (client.get("school") if isinstance(client, dict) else None, "client_school_missing"),
            (
                project.get("topic", {}).get("title")
                if isinstance(project.get("topic"), dict)
                else None,
                "topic_missing",
            ),
        ):
            if not non_empty(field):
                errors.append(issue(code, "required intake value is missing"))

        timeline = project.get("timeline")
        deadlines = timeline.get("deadlines") if isinstance(timeline, dict) else None
        if (
            not isinstance(deadlines, dict)
            or not deadlines
            or any(
                not non_empty(name) or not non_empty(value)
                for name, value in deadlines.items()
            )
        ):
            errors.append(issue("deadline_missing", "timeline.deadlines must contain a deadline"))

        template = project_template_path(project_dir, project, errors)
        school = project.get("school")
        configured_template = school.get("template") if isinstance(school, dict) else None
        template_value = configured_template if non_empty(configured_template) else None

    if template is not None:
        if not template.is_file():
            errors.append(issue("school_template_missing", "school template DOCX is missing"))
        else:
            try:
                template_bytes = template.read_bytes()
            except OSError:
                errors.append(issue("school_template_unreadable", "school template cannot be read"))
            else:
                package_error = docx_package_error(template)
                if package_error == "not_zip":
                    errors.append(
                        issue("school_template_not_zip", "school template must be a valid DOCX ZIP")
                    )
                elif package_error == "corrupt":
                    errors.append(
                        issue("school_template_corrupt", "school template ZIP has corrupt members")
                    )
                elif package_error == "parts_missing":
                    errors.append(
                        issue(
                            "school_template_parts_missing",
                            "school template must contain [Content_Types].xml and word/document.xml",
                        )
                    )
                if profile is not None:
                    expected_hash = profile.get("source_template_sha256")
                    actual_hash = file_sha256(template)
                    if not non_empty(expected_hash):
                        errors.append(
                            issue(
                                "format_profile_template_hash_missing",
                                "format profile must record the template SHA-256",
                            )
                        )
                    elif SHA256_PATTERN.fullmatch(expected_hash) is None:
                        errors.append(
                            issue(
                                "format_profile_template_hash_invalid",
                                "format profile template SHA-256 must be 64 lowercase hex characters",
                            )
                        )
                    elif expected_hash != actual_hash:
                        errors.append(
                            issue(
                                "format_profile_template_hash_mismatch",
                                "format profile does not match the supplied school template",
                            )
                        )

    if profile is not None:
        if type(profile.get("schema_version")) is not int or profile.get("schema_version") != 1:
            errors.append(
                issue(
                    "format_profile_schema_version_unsupported",
                    "format profile schema_version must be 1",
                )
            )
        if not non_empty(profile.get("profile_version")):
            errors.append(
                issue("format_profile_version_missing", "format profile must record profile_version")
            )

        profile_template_path = profile.get("source_template_path")
        if not non_empty(profile_template_path):
            errors.append(
                issue(
                    "format_profile_template_path_missing",
                    "format profile must record source_template_path",
                )
            )
        elif template_value is not None and profile_template_path != template_value:
            errors.append(
                issue(
                    "format_profile_template_path_mismatch",
                    "format profile source_template_path must match school.template",
                )
            )

        expected_hash = profile.get("source_template_sha256")
        if not non_empty(expected_hash):
            if template is None or not template.is_file():
                errors.append(
                    issue(
                        "format_profile_template_hash_missing",
                        "format profile must record the template SHA-256",
                    )
                )
        elif SHA256_PATTERN.fullmatch(expected_hash) is None:
            if not any(
                item["code"] == "format_profile_template_hash_invalid" for item in errors
            ):
                errors.append(
                    issue(
                        "format_profile_template_hash_invalid",
                        "format profile template SHA-256 must be 64 lowercase hex characters",
                    )
                )

        if not non_empty(profile.get("source_template_version")):
            errors.append(
                issue(
                    "format_profile_template_version_missing",
                    "format profile must record source_template_version",
                )
            )

        scope = profile.get("applicable_scope")
        scope_is_valid = (
            isinstance(scope, dict)
            and set(scope) == SCOPE_FIELDS
            and non_empty(scope.get("school"))
            and non_empty(scope.get("major"))
            and all(
                value is None or non_empty(value)
                for value in (scope.get("college"), scope.get("academic_year"))
            )
        )
        if scope_is_valid and isinstance(client, dict):
            scope_is_valid = (
                scope.get("school") == client.get("school")
                and scope.get("major") == client.get("major")
            )
        if not scope_is_valid:
            errors.append(
                issue(
                    "format_profile_scope_invalid",
                    "format profile applicable_scope must explicitly match the client school and major",
                )
            )

        rules = profile.get("rules")
        if not isinstance(rules, dict):
            errors.append(issue("format_profile_rules_missing", "format profile rules are missing"))
        else:
            for group in RULE_GROUPS:
                if group not in rules:
                    errors.append(
                        issue(
                            "format_profile_rule_group_missing",
                            f"format profile rule group is missing: {group}",
                        )
                    )
                elif not valid_rule_group(rules[group]):
                    errors.append(
                        issue(
                            "format_profile_rule_group_invalid",
                            f"format profile rule group needs exact verified rules or an unverified reason: {group}",
                        )
                    )
                else:
                    source_error = verified_rule_source_error(project_dir, rules[group])
                    if source_error == "invalid":
                        errors.append(
                            issue(
                                "format_profile_rule_source_invalid",
                                f"verified format rule source must be a readable contained regular file: {group}",
                            )
                        )
                    elif source_error == "hash_invalid":
                        errors.append(
                            issue(
                                "format_profile_rule_source_hash_invalid",
                                f"verified format rule source SHA-256 is missing, malformed, or stale: {group}",
                            )
                        )

        if profile.get("confirmed") is not True:
            errors.append(
                issue(
                    "format_profile_unconfirmed",
                    "client-specific format profile must be explicitly confirmed",
                )
            )
        if not is_timestamp(profile.get("confirmed_at")):
            errors.append(
                issue(
                    "format_profile_confirmation_timestamp_missing",
                    "confirmed format profile must record confirmed_at",
                )
            )
        if not non_empty(profile.get("confirmed_by")):
            errors.append(
                issue(
                    "format_profile_confirmer_missing",
                    "confirmed format profile must record confirmed_by",
                )
            )

        conflicts = profile.get("conflicts")
        if not isinstance(conflicts, list):
            errors.append(
                issue("format_profile_conflicts_invalid", "format profile conflicts must be a list")
            )
        elif conflicts:
            errors.append(
                issue(
                    "format_profile_conflicts_unresolved",
                    "format profile conflicts must be resolved before formal Word output",
                )
            )

        if not isinstance(profile.get("conflict_resolutions"), list):
            errors.append(
                issue(
                    "format_profile_conflict_resolutions_invalid",
                    "format profile conflict_resolutions must be a list",
                )
            )

    valid = not errors
    return {
        "valid": valid,
        "errors": errors,
        "warnings": warnings,
        "next_action": (
            "Proceed with the next project stage."
            if valid
            else "Resolve intake blockers before generating a formal Word document."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate graduation project intake.")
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

    report = validate_project(args.project_dir)
    output = json.dumps(report, ensure_ascii=False, indent=2)
    print(output)
    if output_path is not None:
        try:
            write_data(output_path, report)
        except (OSError, ValueError) as error:
            print(f"cannot write --json-out: {error}", file=sys.stderr)
            return 3
    return 0 if report["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
