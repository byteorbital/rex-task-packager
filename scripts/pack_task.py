"""Build the ReX delivery ZIP from a prepared Harbor task. Requires Python 3.11+."""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import stat
import tempfile
import tomllib
import zipfile
from pathlib import Path, PurePosixPath


TASK_ROOT = "task_package"
SUPPLEMENT = "补充材料"
REQUIRED_TASK_FILES = ("instruction.md", "task.toml", "environment/Dockerfile", "tests/test.sh")
RUNTIME_DIRECTORIES = {
    ".git", ".hg", ".svn", ".runtime", ".cache", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", "__pycache__", ".venv", "node_modules",
}
CREDENTIAL_FILES = {
    ".netrc", ".pypirc", "auth.json", "credentials.json", "secrets.env",
    "id_rsa", "id_ed25519", "id_ecdsa",
}
TEXT_SUFFIXES = {".md", ".txt", ".json", ".jsonl", ".toml", ".yaml", ".yml", ".py", ".sh", ".ps1", ".env"}
SECRET_SIGNATURE = re.compile(
    rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|"
    rb"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{24,}|"
    rb"(?i:Bearer)\s+(?:eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)"
)


def checked_stat(path: Path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Link or reparse point selected: {path}. Supply a regular local copy or exclude it.")
    return info


def load_excludes(args: argparse.Namespace) -> tuple[str, ...]:
    patterns = list(args.exclude)
    if args.exclude_file:
        patterns.extend(
            line for line in args.exclude_file.read_text(encoding="utf-8-sig").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        )
    normalized = []
    for pattern in patterns:
        pattern = pattern.strip().replace("\\", "/").rstrip("/")
        path = PurePosixPath(pattern)
        if not pattern or path.is_absolute() or path == PurePosixPath(".") or ".." in path.parts or ":" in pattern:
            raise ValueError(f"Invalid ZIP-relative exclusion: {pattern!r}")
        normalized.append(path.as_posix())
    return tuple(normalized)


def check_file(path: Path, info, member: str) -> None:
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Expected a regular file: {path}")
    name = path.name.casefold()
    env_template = name.endswith((".example", ".sample", ".template"))
    if name in CREDENTIAL_FILES or name == ".env" or (name.startswith(".env.") and not env_template):
        raise ValueError(f"Credential file selected: {member}. Exclude it before packaging.")
    if info.st_size <= 2_000_000 and (path.suffix.casefold() in TEXT_SUFFIXES or name == "dockerfile"):
        if SECRET_SIGNATURE.search(path.read_bytes()):
            raise ValueError(f"Possible secret in {member}. Remove the secret from the delivery copy or exclude the file.")


def gather(source: Path, readme: Path | None, supplement: Path | None, patterns: tuple[str, ...]):
    if not source.is_dir():
        raise ValueError(f"Source directory not found: {source}")
    task = source / TASK_ROOT
    if not os.path.lexists(task):
        task = source
    readme = readme or source / "README.md"
    members = {}
    skipped = []
    spellings = {}

    def excluded(member):
        return any(fnmatch.fnmatchcase(member, pattern) for pattern in patterns)

    def add_file(path, member):
        if excluded(member):
            skipped.append(member)
            return
        info = checked_stat(path)
        check_file(path, info, member)
        for part in (PurePosixPath(member), *PurePosixPath(member).parents):
            name = part.as_posix()
            previous = spellings.setdefault(name.casefold(), name)
            if previous != name:
                raise ValueError(f"Case-insensitive ZIP path collision: {previous} and {name}")
        members[member] = (path, info.st_size)

    def walk(folder, prefix, skip_root_names=()):
        if not stat.S_ISDIR(checked_stat(folder).st_mode):
            raise ValueError(f"Expected a directory: {folder}")
        for path in sorted(folder.iterdir(), key=lambda item: item.name):
            if path.name in skip_root_names:
                continue
            member = f"{prefix}/{path.name}"
            name = path.name.casefold()
            if (excluded(member) or name in RUNTIME_DIRECTORIES or name.startswith(".venv-")
                    or name in {".ds_store", "thumbs.db"} or name.endswith((".pyc", ".pyo"))):
                skipped.append(member)
                continue
            if stat.S_ISDIR(checked_stat(path).st_mode):
                walk(path, member)
            else:
                add_file(path, member)

    default_supplement = source / SUPPLEMENT
    if supplement is None and os.path.lexists(default_supplement):
        supplement = default_supplement
    if not readme.is_file():
        raise ValueError(f"Delivery README.md is missing. Supply --readme or create {readme}")
    add_file(readme, "README.md")
    skip_root_names = ("README.md", SUPPLEMENT) if task == source else ()
    walk(task, TASK_ROOT, skip_root_names)
    if supplement is not None:
        walk(supplement, SUPPLEMENT)

    required = {"README.md", *(f"{TASK_ROOT}/{name}" for name in REQUIRED_TASK_FILES)}
    missing = sorted(required - members.keys())
    if missing:
        raise ValueError("Missing required delivery files: " + ", ".join(missing))
    empty = sorted(name for name in required if not members[name][1])
    if empty:
        raise ValueError("Empty required delivery files: " + ", ".join(empty))
    with members[f"{TASK_ROOT}/task.toml"][0].open("rb") as handle:
        tomllib.load(handle)
    return members, skipped


def sidecar_path(output: Path) -> Path:
    return output.with_name(output.name + ".sha256")


def publish(artifacts) -> None:
    reserved = []
    try:
        for _, dest in artifacts:
            with dest.open("xb"):
                reserved.append(dest)
        for staged, dest in artifacts:
            staged.replace(dest)
    except BaseException:
        for dest in reserved:
            dest.unlink(missing_ok=True)
        raise


def build(output: Path, members, max_bytes: int) -> dict:
    sidecar = sidecar_path(output)
    with tempfile.TemporaryDirectory(prefix=".rex-package-", dir=output.parent) as temp_dir:
        archive = Path(temp_dir) / "delivery.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4,
                             strict_timestamps=False) as bundle:
            for name, (path, original_size) in sorted(members.items()):
                if checked_stat(path).st_size != original_size:
                    raise ValueError(f"Source size changed during packaging: {name}")
                bundle.write(path, name)
        size = archive.stat().st_size
        if size > max_bytes:
            raise ValueError(f"ZIP is {size:,} bytes, exceeding the {max_bytes:,}-byte limit.")
        with zipfile.ZipFile(archive) as bundle:
            if bundle.namelist() != sorted(members):
                raise ValueError("ZIP verification failed: archive file list differs from the plan")
            if bad_member := bundle.testzip():
                raise ValueError(f"ZIP verification failed for {bad_member}")
        with archive.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        staged_checksum = Path(temp_dir) / "delivery.sha256"
        staged_checksum.write_text(f"{digest}  {output.name}\n", encoding="utf-8", newline="\n")
        publish(((archive, output), (staged_checksum, sidecar)))
    return {"archive": str(output), "bytes": size, "sha256_file": str(sidecar), "sha256": digest}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Delivery root or direct Harbor task directory")
    parser.add_argument("--output", type=Path, help="ZIP path, defaulting to a sibling of the source directory")
    parser.add_argument("--readme", type=Path, help="Alternate delivery README")
    parser.add_argument("--supplement", type=Path, help="Directory to archive as 补充材料/")
    parser.add_argument("--exclude", action="append", default=[], help="ZIP-relative path or glob; repeatable")
    parser.add_argument("--exclude-file", type=Path, help="UTF-8 file with one exclusion per line")
    parser.add_argument("--max-bytes", type=int, default=600_000_000, help="Limit on compressed ZIP bytes")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report the plan without creating a ZIP")
    args = parser.parse_args()
    try:
        source = args.source.resolve(strict=True)
        output = (args.output or source.with_name(source.name + ".zip")).absolute()
        if output.suffix.lower() != ".zip" or args.max_bytes < 1:
            raise ValueError("Use a .zip output and a positive byte limit.")
        if os.path.lexists(output) or os.path.lexists(sidecar_path(output)):
            raise ValueError(f"ZIP or checksum already exists at {output}. Select a new output path.")
        members, skipped = gather(source, args.readme, args.supplement, load_excludes(args))
        report = {
            "source": str(source), "planned_zip": str(output), "file_count": len(members),
            "input_bytes": sum(size for _, size in members.values()),
            "largest_files": dict(sorted(
                ((name, size) for name, (_, size) in members.items()),
                key=lambda item: (-item[1], item[0]),
            )[:8]),
            "max_zip_bytes": args.max_bytes, "excluded": skipped, "dry_run": args.dry_run,
        }
        if not args.dry_run:
            output.parent.mkdir(parents=True, exist_ok=True)
            report.update(build(output, members, args.max_bytes))
        print(json.dumps(report, indent=2))
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Packaging failed: {exc}\n")


if __name__ == "__main__":
    main()
