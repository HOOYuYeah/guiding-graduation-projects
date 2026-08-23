from __future__ import annotations

import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path


REQUIRED_DOCX_PARTS = frozenset({"[Content_Types].xml", "word/document.xml"})


class ContainedPathError(ValueError):
    pass


class SymlinkPathError(ContainedPathError):
    pass


def load_data(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"expected object in {path}")
    return data


def write_data(path: Path, data: dict) -> None:
    if path.is_symlink():
        raise SymlinkPathError(f"output path must not be a symlink: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise SymlinkPathError(f"output parent must not be a symlink: {path.parent}")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def resolve_contained_path(project_dir: Path, relative_path: str | Path) -> Path:
    if project_dir.is_symlink():
        raise SymlinkPathError(f"project workspace must not be a symlink: {project_dir}")
    root = project_dir.resolve()
    relative = Path(relative_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise ContainedPathError("path must be project-relative and contained")

    candidate = root
    for part in relative.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise SymlinkPathError(f"path contains a symlink: {candidate}")

    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise ContainedPathError("resolved path is outside the project") from error
    return resolved


def write_contained_data(project_dir: Path, relative_path: str | Path, data: dict) -> Path:
    path = resolve_contained_path(project_dir, relative_path)
    write_data(path, data)
    return path


def is_readable_regular_file(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        with path.open("rb") as source:
            source.read(1)
    except OSError:
        return False
    return True


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def directory_sha256(path: Path) -> str:
    if not path.is_dir():
        raise OSError(f"directory does not exist: {path}")

    digest = hashlib.sha256()
    candidates = sorted(path.rglob("*"), key=lambda item: item.relative_to(path).as_posix())
    for candidate in candidates:
        if candidate.is_symlink():
            raise ValueError(f"candidate directory contains a symlink: {candidate}")
        if not candidate.is_file():
            continue
        relative = candidate.relative_to(path).as_posix().encode("utf-8")
        digest.update(relative)
        digest.update(b"\0")
        digest.update(file_sha256(candidate).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def docx_package_error(path: Path) -> str | None:
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile):
        return "not_zip"

    with archive:
        try:
            corrupt_member = archive.testzip()
        except (OSError, RuntimeError, zipfile.BadZipFile):
            return "corrupt"
        if corrupt_member is not None:
            return "corrupt"
        if not REQUIRED_DOCX_PARTS.issubset(archive.namelist()):
            return "parts_missing"
    return None
