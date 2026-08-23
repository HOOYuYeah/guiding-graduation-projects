from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path


FIXTURES = Path(__file__).parent / "fixtures"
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


def write_data(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def write_template(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, content in (
            (
                "[Content_Types].xml",
                b'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
            ),
            (
                "word/document.xml",
                b'<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>',
            ),
        ):
            entry = zipfile.ZipInfo(name, date_time=(2026, 8, 23, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_STORED
            archive.writestr(entry, content)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def directory_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    files = sorted(candidate for candidate in path.rglob("*") if candidate.is_file())
    for candidate in files:
        relative = candidate.relative_to(path).as_posix().encode("utf-8")
        digest.update(relative)
        digest.update(b"\0")
        digest.update(file_sha256(candidate).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def build_fixture(root: Path, mode: str) -> None:
    if mode not in {"complete-project", "missing-template", "unconfirmed-format"}:
        raise ValueError(f"unknown fixture mode: {mode}")

    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)

    template = root / "sources" / "school-template.docx"
    write_template(template)
    template_hash = file_sha256(template)
    rule_source = root / "sources" / "format-requirements" / "fixture-rules.txt"
    rule_source.parent.mkdir(parents=True)
    rule_source.write_text(
        "Synthetic verified rule evidence for all fixture profile groups.\n",
        encoding="utf-8",
    )
    rule_source_hash = file_sha256(rule_source)

    write_data(
        root / "project.yaml",
        {
            "schema_version": 1,
            "client": {
                "id": "QDZ-001",
                "major": "Information Management",
                "school": "Qingdao University",
            },
            "timeline": {"deadlines": {"submission": "2026-12-31"}},
            "school": {
                "template": "sources/school-template.docx",
                "requirements": [],
            },
            "topic": {
                "title": "Graduation Project Management System",
                "background": "",
                "objectives": [],
                "questions": [],
            },
            "research": {
                "materials": [
                    {
                        "id": "fixture-format-rules",
                        "path": "sources/format-requirements/fixture-rules.txt",
                        "reference": "",
                        "state": "verified",
                        "used_in_output": True,
                    }
                ],
                "data_sources": [],
            },
            "system": {
                "requested_stack": [],
                "default_stack": ["Vue 3", "Spring Boot", "MySQL"],
            },
            "generation": {"language": "zh-CN", "track_changes": False},
            "confirmations": (
                {
                    name: {
                        "actor": "fixture-client",
                        "decision": "confirmed",
                        "confirmed_at": "2026-08-23T00:00:00+08:00",
                        "notes": "Synthetic fixture confirmation.",
                    }
                    for name in (
                        "topic_scope",
                        "overall_solution",
                        "requirements_database",
                        "system_status",
                        "formal_word",
                        "final_delivery",
                    )
                }
                if mode == "complete-project"
                else {}
            ),
        },
    )
    write_data(
        root / "state.json",
        {
            "schema_version": 1,
            "current_stage": 7 if mode == "complete-project" else 1,
            "stages": (
                {
                    stage: {
                        "status": "passed",
                        "confirmed_at": "2026-08-23T00:00:00+08:00",
                        "notes": "",
                    }
                    for stage in (
                        "intake",
                        "topic",
                        "solution",
                        "system",
                        "word",
                        "consistency",
                        "delivery",
                    )
                }
                if mode == "complete-project"
                else {
                    "intake": {
                        "status": "pending",
                        "confirmed_at": None,
                        "notes": "",
                    }
                }
            ),
        },
    )
    write_data(
        root / "planning" / "word-format-profile.yaml",
        {
            "schema_version": 1,
            "profile_version": "v0.1.0",
            "source_template_path": "sources/school-template.docx",
            "source_template_sha256": template_hash,
            "source_template_version": "fixture-2026-08-23",
            "applicable_scope": {
                "school": "Qingdao University",
                "college": None,
                "major": "Information Management",
                "academic_year": "2026",
            },
            "confirmed": mode != "unconfirmed-format",
            "confirmed_at": (
                "2026-08-23T00:00:00+08:00"
                if mode != "unconfirmed-format"
                else None
            ),
            "confirmed_by": "fixture-client" if mode != "unconfirmed-format" else None,
            "rules": {
                group: {
                    "state": "verified",
                    "items": [
                        {
                            "field": f"{group}.fixture_rule",
                            "value": "synthetic verified fixture value",
                            "source_path": "sources/format-requirements/fixture-rules.txt",
                            "source_sha256": rule_source_hash,
                            "locator": group,
                            "applicable_scope": {"section": group},
                            "state": "verified",
                        }
                    ],
                }
                for group in RULE_GROUPS
            },
            "conflicts": [],
            "conflict_resolutions": [],
        },
    )

    if mode == "missing-template":
        template.unlink()
        return

    if mode == "complete-project":
        (root / "documents").mkdir()
        (root / "documents" / "论文正式版.docx").write_bytes(template.read_bytes())
        (root / "system").mkdir()
        (root / "system" / "README.md").write_text("# System\n", encoding="utf-8")
        evidence_log = root / "qa" / "evidence" / "system-test.txt"
        evidence_log.parent.mkdir(parents=True)
        evidence_log.write_text("fixture smoke test passed\n", encoding="utf-8")
        profile = root / "planning" / "word-format-profile.yaml"
        document = root / "documents" / "论文正式版.docx"
        candidate_manifest = {
            "schema_version": 1,
            "candidate_version": "v0.1.0",
            "artifacts": {
                "formal_document": {
                    "path": "documents/论文正式版.docx",
                    "sha256": file_sha256(document),
                    "version": "v0.1.0",
                },
                "system": {
                    "path": "system",
                    "sha256": directory_sha256(root / "system"),
                    "version": "v0.1.0",
                },
                "format_profile": {
                    "path": "planning/word-format-profile.yaml",
                    "sha256": file_sha256(profile),
                    "version": "v0.1.0",
                },
                "template": {
                    "path": "sources/school-template.docx",
                    "sha256": template_hash,
                    "version": "fixture-2026-08-23",
                },
            },
        }
        manifest_path = root / "qa" / "candidate-manifest.json"
        write_data(manifest_path, candidate_manifest)
        manifest_binding = {
            "candidate_manifest_path": "qa/candidate-manifest.json",
            "candidate_manifest_sha256": file_sha256(manifest_path),
        }
        for name, data in (
            (
                "system-tests.json",
                {
                    "schema_version": 1,
                    "status": "passed",
                    **manifest_binding,
                    "commands": ["python3 -m unittest discover -s tests"],
                    "environment": {"runtime": "synthetic fixture"},
                    "system_version": "v0.1.0",
                    "results": [
                        {
                            "category": category,
                            "name": f"fixture {category}",
                            "executed": True,
                            "status": "passed",
                            "evidence_references": ["qa/evidence/system-test.txt"],
                        }
                        for category in (
                            "database_initialization",
                            "application_startup",
                            "core_workflows",
                        )
                    ],
                    "evidence_references": [
                        {
                            "path": "qa/evidence/system-test.txt",
                            "sha256": file_sha256(evidence_log),
                        }
                    ],
                    "known_limitations": [],
                },
            ),
            (
                "content-consistency.json",
                {
                    "schema_version": 1,
                    "status": "passed",
                    **manifest_binding,
                    "checked_mappings": [
                        {
                            "dimension": dimension,
                            "name": f"fixture {dimension} mapping",
                            "status": "matched",
                        }
                        for dimension in (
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
                        )
                    ],
                    "issues": [],
                    "checked_at": "2026-08-23T00:00:00+08:00",
                },
            ),
            (
                "source-check.json",
                {
                    "schema_version": 1,
                    "status": "passed",
                    **manifest_binding,
                    "checked_sources": [
                        {
                            "id": "fixture-format-rules",
                            "source": "fixture format rules",
                            "state": "verified",
                            "reference": "sources/format-requirements/fixture-rules.txt",
                            "used_in_output": True,
                            "sha256": rule_source_hash,
                        }
                    ],
                    "unusable_sources": [],
                    "checked_at": "2026-08-23T00:00:00+08:00",
                },
            ),
            (
                "word-render.json",
                {
                    "schema_version": 1,
                    "status": "passed",
                    **manifest_binding,
                    "document": "documents/论文正式版.docx",
                    "document_sha256": file_sha256(document),
                    "format_profile_sha256": file_sha256(profile),
                    "profile_version": "v0.1.0",
                    "page_count": 1,
                    "inspected_pages": [1],
                    "zoom_percent": 100,
                    "checked_at": "2026-08-23T00:00:00+08:00",
                    "issues": [],
                },
            ),
        ):
            write_data(root / "qa" / name, data)


def main() -> int:
    for mode in ("complete-project", "missing-template", "unconfirmed-format"):
        build_fixture(FIXTURES / mode, mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
