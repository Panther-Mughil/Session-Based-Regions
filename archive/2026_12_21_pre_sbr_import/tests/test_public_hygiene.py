"""Repository-wide checks for paths, credentials, and private workspace data."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT_SUFFIXES = {".md", ".py", ".json", ".xml", ".lua", ".yml", ".yaml", ".txt", ".toml"}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules"}
LOCAL_PATH_MARKERS = ("/" + "mnt/", "/" + "home/")
DRIVE_PATH = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/][A-Za-z0-9_.~-]+(?:[\\/]|$)")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
TOKEN_PREFIXES = ("gh" + "p_", "github" + "_pat_", "s" + "k-")
TOKEN_PATTERNS = [
    re.compile(r"\b" + re.escape(prefix) + r"[A-Za-z0-9_-]{20,}")
    for prefix in TOKEN_PREFIXES
]
TOKEN_PATTERNS.extend((
    re.compile(r"\b" + "AK" + r"IA[A-Z0-9]{16}\b"),
    re.compile(r"\b" + "AIza" + r"[A-Za-z0-9_-]{30,}\b"),
    re.compile(r"(?i)\b(?:api[_-]?key|access[_-]?token)\s*[:=]\s*['\"][^'\"\s]{12,}"),
))


def text_files() -> list[Path]:
    return [
        path for path in ROOT.rglob("*")
        if path.is_file()
        and path.suffix.lower() in TEXT_SUFFIXES
        and not any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts)
    ]


def test_repository_has_no_absolute_local_paths() -> None:
    offenders = []
    for path in text_files():
        if path.relative_to(ROOT).as_posix() == "tests/test_repo_hygiene.py":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(marker in text for marker in LOCAL_PATH_MARKERS) or DRIVE_PATH.search(text):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


def test_repository_has_no_secrets_or_non_noreply_emails() -> None:
    offenders = []
    for path in text_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(pattern.search(text) for pattern in TOKEN_PATTERNS):
            offenders.append(f"{path.relative_to(ROOT)}: token")
        for address in EMAIL.findall(text):
            if not address.lower().endswith("@users.noreply.github.com"):
                offenders.append(f"{path.relative_to(ROOT)}: email")
    assert offenders == []


def test_installable_mod_has_no_private_workspace_paths() -> None:
    markers = ("Projects/" + "Anno" + "-Forge", "Projects/" + "Session Based Regions")
    offenders = []
    for path in (ROOT / "Mod").rglob("*"):
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            text = path.read_text(encoding="utf-8", errors="ignore")
            if any(marker in text for marker in markers):
                offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []
