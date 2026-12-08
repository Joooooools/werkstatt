#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Verify a freshly extracted Werkstatt release using only the standard library."""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import os
import re
import stat
import unicodedata
from pathlib import Path, PurePosixPath


def portable_key(value: str) -> str:
    """Identity rule of macOS/Windows file systems: NFC plus casefold.

    The application keys portable names the same way; bare casefold() let two
    names that differ only in Unicode normalization pass as distinct although
    they collide on a normalizing file system.
    """
    return unicodedata.normalize("NFC", value).casefold()

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "MANIFEST.sha256"
ROOT_RUNTIME_DIRS = {
    "backups", "checks", "exports", "imports", "public", "trash", "themes-local",
    ".werkstatt-build-public.old", ".werkstatt-build-public.tmp",
    ".werkstatt-restore", ".werkstatt-starter", ".werkstatt-tmp",
}
RUNTIME_FILES = {".DS_Store", ".werkstatt-runtime.json", ".werkstatt-build.lock", ".werkstatt-instance.lock", ".werkstatt-settings-journal.json", ".werkstatt-starter-journal.json", ".werkstatt-trash-op-journal.json"}
# Kept identical to tools/update_manifest.py: what the manifest never records,
# the verifier must not report as an unexpected extra file either.
DEV_ARTIFACT_DIRS = {"__pycache__", ".pytest_cache", "htmlcov", ".mypy_cache", ".ruff_cache", ".tox", ".nox"}
DEV_ARTIFACT_FILES = {".coverage", "coverage.xml", "coverage.json", ".coverage.xml"}
QUARANTINED_JOURNAL_PATTERNS = (
    ".werkstatt-settings-journal.rejected-*.json",
    ".werkstatt-trash-op-journal.rejected-*.json",
    ".werkstatt-taxonomy-journal.rejected-*.json",
)
JOURNAL_RECOVERY_GUARDS = {
    ".werkstatt-settings-journal.recovery-guard.json",
    ".werkstatt-trash-op-journal.recovery-guard.json",
    ".werkstatt-taxonomy-journal.recovery-guard.json",
}
REQUIRED_PACKAGE_DIRS = {"content", "pages", "themes-local"}
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
# Windows st_mode does not represent POSIX owner/group/other permissions. A normal
# writable file may report all three write bits, which must not be interpreted as
# a world-writable package path. POSIX permission checks remain active elsewhere.
POSIX_MODE_BITS_MEANINGFUL = os.name != "nt"


def mode_is_world_writable(mode: int) -> bool:
    return POSIX_MODE_BITS_MEANINGFUL and bool(mode & stat.S_IWOTH)


def ignored_runtime_path(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    if rel.parts and rel.parts[0] in ROOT_RUNTIME_DIRS:
        return True
    # Importing any module writes bytecode caches, so a plain test run would
    # otherwise make the package check fail on files that are not part of the
    # package. tools/update_manifest.py skips the same two names.
    if any(part in DEV_ARTIFACT_DIRS for part in rel.parts):
        return True
    name = path.name
    if name in DEV_ARTIFACT_FILES or name.startswith(".coverage."):
        return True
    if len(rel.parts) == 1 and (name in RUNTIME_FILES or name.endswith((".tmp", ".log"))):
        return True
    # Only the three recovery quarantine names are runtime state. A broad
    # ``.werkstatt-*rejected-*`` exception would hide unrelated extra files.
    if len(rel.parts) == 1 and (
        name in JOURNAL_RECOVERY_GUARDS
        or any(fnmatch.fnmatchcase(name, pattern) for pattern in QUARANTINED_JOURNAL_PATTERNS)
    ):
        return True
    return False


def read_manifest() -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    expected: dict[str, str] = {}
    try:
        lines = MANIFEST.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return {}, [f"MANIFEST.sha256 kann nicht gelesen werden / cannot be read: {exc}"]
    folded: dict[str, str] = {}
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        if "  " not in line:
            errors.append(f"Manifestzeile {number} hat kein gültiges Format / invalid format.")
            continue
        digest, rel = line.split("  ", 1)
        posix = PurePosixPath(rel)
        if not HASH_RE.fullmatch(digest) or not rel or posix.is_absolute() or ".." in posix.parts or "\\" in rel:
            errors.append(f"Manifestzeile {number} ist unsicher oder ungültig / unsafe or invalid: {rel!r}")
            continue
        if rel in expected:
            errors.append(f"Doppelter Manifestpfad / duplicate manifest path: {rel}")
            continue
        folded_key = portable_key(rel)
        if folded_key in folded:
            errors.append(f"Nur durch Groß-/Kleinschreibung oder Unicode-Normalisierung verschiedener Manifestpfad / case- or normalization-only duplicate: {folded[folded_key]} / {rel}")
            continue
        folded[folded_key] = rel
        expected[rel] = digest
    return expected, errors


def actual_release_files() -> tuple[set[str], list[str]]:
    files: set[str] = set()
    errors: list[str] = []
    folded: dict[str, str] = {}
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT).as_posix()
        if path.is_symlink():
            errors.append(f"Symbolischer Link im Paket / symlink in package: {rel}")
            continue
        if ignored_runtime_path(path):
            continue
        try:
            mode = path.stat().st_mode
        except OSError as exc:
            errors.append(f"Dateityp nicht lesbar / cannot read file type: {rel}: {exc}")
            continue
        if mode_is_world_writable(mode):
            errors.append(f"Weltbeschreibbarer Pfad / world-writable path: {rel}")
        if path.is_file():
            folded_key = portable_key(rel)
            if folded_key in folded:
                errors.append(f"Nur durch Groß-/Kleinschreibung oder Unicode-Normalisierung verschiedene Datei / case- or normalization-only duplicate: {folded[folded_key]} / {rel}")
            else:
                folded[folded_key] = rel
            files.add(rel)
        elif not path.is_dir():
            errors.append(f"Sonderdatei im Paket / special file in package: {rel}")
    return files, errors


def verify() -> list[str]:
    expected, errors = read_manifest()
    actual, actual_errors = actual_release_files()
    errors.extend(actual_errors)
    expected_with_manifest = set(expected) | {"MANIFEST.sha256"}
    for rel in sorted(REQUIRED_PACKAGE_DIRS):
        path = ROOT / rel
        if not path.is_dir() or path.is_symlink():
            errors.append(f"Erforderlicher Paketordner fehlt / required package directory missing: {rel}")
    for rel in sorted(set(expected) - actual):
        errors.append(f"Datei fehlt / missing file: {rel}")
    for rel in sorted(actual - expected_with_manifest):
        errors.append(f"Unerwartete Datei / unexpected file: {rel}")
    for rel, wanted in sorted(expected.items()):
        path = ROOT / Path(*PurePosixPath(rel).parts)
        if not path.is_file() or path.is_symlink():
            continue
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != wanted:
            errors.append(f"Prüfsumme falsch / checksum mismatch: {rel}")
        try:
            mode = path.stat().st_mode
        except OSError as exc:
            errors.append(f"Dateirechte nicht lesbar / cannot read mode: {rel}: {exc}")
            continue
        if mode_is_world_writable(mode):
            errors.append(f"Weltbeschreibbare Datei / world-writable file: {rel}")
    if POSIX_MODE_BITS_MEANINGFUL:
        for rel in ("Werkstatt starten.desktop", "start-linux.sh", "start-macos.command"):
            path = ROOT / rel
            if path.is_file() and not os.access(path, os.X_OK):
                errors.append(f"Starter ist nicht ausführbar / starter is not executable: {rel}")
    batch = ROOT / "start-windows.bat"
    if batch.is_file():
        data = batch.read_bytes()
        if b"\n" in data.replace(b"\r\n", b""):
            errors.append("Windows-Starter hat keine reinen CRLF-Zeilenenden / does not use CRLF only.")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="verify_release.py",
        description="Verify the extracted Werkstatt package against MANIFEST.sha256.",
    )
    parser.parse_args(argv)
    errors = verify()
    if errors:
        print("Releaseprüfung fehlgeschlagen / release verification failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    expected, _ = read_manifest()
    print(f"OK: {len(expected) + 1} Paketdateien geprüft / package files verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
