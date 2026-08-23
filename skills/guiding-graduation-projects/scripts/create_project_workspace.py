from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from common import write_contained_data


PROJECT_DIRS = (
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
)

STAGES = (
    "intake",
    "topic",
    "solution",
    "system",
    "word",
    "consistency",
    "delivery",
)


def create_workspace(root: Path, client_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", client_id):
        raise ValueError("client_id must be 1-64 safe filename characters")

    resolved_root = root.resolve()
    client_path = resolved_root / client_id
    if client_path.is_symlink():
        raise ValueError("client workspace path must not be a symlink")

    project = client_path.resolve()
    try:
        project.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError("client workspace must remain inside the workspace root") from error

    if project.exists() and (not project.is_dir() or any(project.iterdir())):
        raise FileExistsError(f"workspace is not empty: {project}")

    for relative in PROJECT_DIRS:
        (project / relative).mkdir(parents=True, exist_ok=True)

    write_contained_data(
        project,
        "project.yaml",
        {
            "schema_version": 1,
            "client": {"id": client_id, "major": "", "school": ""},
            "timeline": {"deadlines": {}},
            "school": {
                "template": "sources/school-template.docx",
                "requirements": [],
            },
            "topic": {"title": "", "background": "", "objectives": [], "questions": []},
            "research": {"materials": [], "data_sources": []},
            "system": {
                "requested_stack": [],
                "default_stack": ["Vue 3", "Spring Boot", "MySQL"],
            },
            "generation": {"language": "zh-CN", "track_changes": False},
            "confirmations": {},
        },
    )
    write_contained_data(
        project,
        "state.json",
        {
            "schema_version": 1,
            "current_stage": 1,
            "stages": {
                name: {"status": "pending", "confirmed_at": None, "notes": ""}
                for name in STAGES
            },
        },
    )
    return project


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a graduation project workspace.")
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--client-id", required=True)
    args = parser.parse_args()

    try:
        project = create_workspace(args.root, args.client_id)
    except (FileExistsError, OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1

    print(project)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
