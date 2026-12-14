"""File and validation logic for the offline Enclave builder."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse_guids(value: str) -> list[str]:
    return [part for part in value.replace(",", " ").split() if part]


def parse_thresholds(value: str) -> list[dict]:
    rows = []
    for line in value.splitlines():
        if line.strip():
            item, level, count = line.split()
            rows.append({"item": item, "level": level, "count": int(count)})
    return rows


def make_fragment(fields: dict[str, str], region: str, categories: str,
                  buildings: str, content: str, thresholds: str) -> dict:
    rows = parse_thresholds(thresholds)
    return {
        "mod_id": fields["Mod ID"], "mod_name": fields["Mod name"],
        "session_name": fields["Session name"], "session_guid": fields["Session GUID"],
        "guid_range": {"start": fields["GUID band start"], "end": fields["GUID band end"]},
        "region": region, "script_prefix": fields["Script prefix"],
        "categories": parse_guids(categories), "items": parse_guids(buildings),
        "content_items": parse_guids(content),
        "progression_items": [row["item"] for row in rows],
        "progression_thresholds": rows,
    }


def build_project(fragment: dict, output: str | Path) -> Path:
    """Write one session fragment and its policy plan to a new project folder."""
    output = Path(output)
    if output.is_symlink():
        raise ValueError("Output folder must not be a symlink")
    output = output.resolve()
    mod_id = fragment.get("mod_id", "") if isinstance(fragment, dict) else ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", str(mod_id)):
        raise ValueError("mod_id must contain only letters, digits, and underscores")
    if output.exists():
        raise FileExistsError(f"Output folder already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{mod_id}_", dir=output.parent) as temp:
        stage = Path(temp)
        config = stage / "configs"
        config.mkdir()
        for name in ("registry.json", "vanilla-index.json",
                     "vanilla_entry_defaults.json", "vanilla_unlock_triggers.json"):
            shutil.copy2(ROOT / "configs" / name, config / name)
        for name in ("regions", "mods"):
            shutil.copytree(ROOT / "configs" / name, config / name)
        sessions = config / "sessions"
        sessions.mkdir()
        (sessions / f"{mod_id}.json").write_text(
            json.dumps(fragment, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        result = subprocess.run(
            [sys.executable, "-I", str(ROOT / "src" / "generate.py"),
             "--registry", str(config / "registry.json"), "--json"],
            capture_output=True, text=True, check=False,
        )
        if result.returncode:
            raise ValueError(result.stderr.strip() or "Generator failed")
        generated = stage / "generated"
        generated.mkdir()
        (generated / "policy.json").write_text(result.stdout, encoding="utf-8")
        emitted = subprocess.run(
            [sys.executable, "-I", str(ROOT / "src" / "emit.py"),
             "--registry", str(config / "registry.json"),
             "--out", str(stage / "Mod"),
             "--vanilla-index", str(config / "vanilla-index.json"),
             "--no-write-registry"],
            capture_output=True, text=True, check=False,
        )
        if emitted.returncode:
            raise ValueError(emitted.stderr.strip() or "Mod emission failed")
        stage.rename(output)
    return output
