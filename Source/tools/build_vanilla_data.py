#!/usr/bin/env python3
"""Regenerate Session Based Regions' shipped base-game data (SBR-31 step 6).

Reads an extracted vanilla game folder (required, no default path) and writes
the four files under Source/data/vanilla/:

  unlock_triggers.json          vanilla Trigger index (ported from
                                Scratch/sbr_issues_2026_12_14/trig_scan.py)
  default_locked.json           DefaultLockedState chain result for every
                                candidate menu GUID (region base_items and
                                curated, scanned mod additions, Enclave rows)
  default_unlocked_census.json  class a1 GUID list (no Locked block, no
                                unlock trigger; ported from the lane A census
                                Scratch/sbr_rule_audit_2026_12_14/laneA_census/
                                census.py)
  MANIFEST.json                 game version, row counts, SHA-256 per file,
                                and the command that regenerates them

Usage:
  python3 -I tools/build_vanilla_data.py <extracted-vanilla-folder>

The extracted folder is the one whose data/config/export/main/asset/assets.xml
is the vanilla asset corpus (for example Extracted/vanilla).  The census needs
the owner-side anno index and Mod-Library; when they sit at the workspace
paths beside this checkout they are picked up automatically, and both can be
overridden with --anno-index and --mod-library.

Exit codes: 0 success, 2 an argument or input error (stderr).
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
DEFAULT_OUT = SOURCE / "data" / "vanilla"
WORKSPACE = SOURCE.parents[2]
DEFAULT_ANNO_INDEX = WORKSPACE / "Bin" / "anno-mcp" / "index" / "anno_index.sqlite"
DEFAULT_MOD_LIBRARY = WORKSPACE / "Mod-Library"

REGENERATE_COMMAND = (
    "python3 -I tools/build_vanilla_data.py <extracted-vanilla-folder>"
)
VANILLA_REGIONS = ("Moderate", "Colony01", "Arctic", "Africa")
DATA_FILES = (
    "unlock_triggers.json",
    "default_locked.json",
    "default_unlocked_census.json",
)


class BuildError(Exception):
    """A problem the owner can fix."""


# --------------------------------------------------------------------------
# unlock_triggers.json: port of Scratch/sbr_issues_2026_12_14/trig_scan.py


def scan_unlock_triggers(assets_path: Path) -> dict:
    """Return {trigger_guid: info} exactly as trig_scan.py did."""
    out: dict = {}
    for _event, el in ET.iterparse(str(assets_path), events=("end",)):
        if el.tag != "Asset":
            continue
        template = el.find("Template")
        if template is None:
            continue
        if template.text != "Trigger":
            el.clear()
            continue
        guid = el.findtext("Values/Standard/GUID")
        name = el.findtext("Values/Standard/Name")
        trigger_condition = el.find("Values/Trigger/TriggerCondition")
        conds: list = []

        def walk(condition) -> None:
            info = {"t": condition.findtext("Template")}
            values = condition.find("Values")
            if values is not None:
                for child in values:
                    if child.tag not in ("Condition",) and len(child):
                        info["p"] = {
                            x.tag: (x.text if not len(x) else "..")
                            for x in child
                        }
            conds.append(info)

        if trigger_condition is not None:
            walk(trigger_condition)
        trigger = el.find("Values/Trigger")
        if trigger is not None:
            ctext = ET.tostring(trigger, encoding="unicode")
            ctext = ctext.split("<TriggerActions>")[0] + (
                ET.tostring(trigger.find("SubTriggers"), encoding="unicode")
                if trigger.find("SubTriggers") is not None
                else ""
            )
        else:
            ctext = ""
        condition_templates = re.findall(r"<Template>(\w+)</Template>", ctext)
        counters = re.findall(
            r"<PlayerCounter>(\w+)</PlayerCounter>\s*"
            r"<Context>(\d+)</Context>\s*"
            r"<CounterAmount>(\d+)</CounterAmount>",
            ctext,
        )
        reset = (
            ET.tostring(el.find("Values/Trigger/ResetTrigger"), encoding="unicode")
            if el.find("Values/Trigger/ResetTrigger") is not None
            else ""
        )
        reset_templates = re.findall(r"<Template>(\w+)</Template>", reset)
        unlock = [
            a.text
            for a in el.findall(
                ".//ActionUnlockAsset/UnlockAssets/Item/Asset"
            )
        ]
        unhide = [
            a.text
            for a in el.findall(
                ".//ActionUnlockAsset/UnhideAssets/Item/Asset"
            )
        ]
        lock = [
            a.text
            for a in el.findall(".//ActionLockAsset//Item/Asset")
        ]
        if unlock or unhide or lock:
            out[guid] = {
                "sub": trigger.find("SubTriggers") is not None,
                "cond_top": (
                    trigger_condition.findtext("Template")
                    if trigger_condition is not None
                    else None
                ),
                "name": name,
                "conds": condition_templates,
                "counters": counters,
                "reset": reset_templates,
                "unlock": unlock,
                "unhide": unhide,
                "lock": lock,
            }
        el.clear()
    return out


# --------------------------------------------------------------------------
# default_locked.json: same chain walk as emit.py's sentinel check


def _asset_spans(text: str) -> dict[str, tuple[int, int]]:
    spans: dict[str, tuple[int, int]] = {}
    for match in re.finditer(r"<Standard>\s*<GUID>(\d+)</GUID>", text):
        start = text.rfind("<Asset>", 0, match.start())
        end = text.find("</Asset>", match.end())
        if start >= 0 and end > start:
            spans.setdefault(match.group(1), (start, end))
    return spans


def _menu_candidate_guids(configs_dir: Path) -> set[str]:
    """Every GUID that can sit in a hide set.

    Region base_items and curated, the scanned per-mod additions, and the
    Enclave-owned rows (another Enclave in the same host hides them). The
    first version built the map from base_items and curated only, which
    dropped scanned vanilla GUIDs from the sentinel lists; the identity test
    caught it.
    """
    guids: set[str] = set()
    for path in sorted((configs_dir / "regions").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for field in ("base_items", "curated"):
            guids |= {str(g) for g in doc.get(field, [])}
    mods_dir = configs_dir / "mods"
    if mods_dir.is_dir():
        for path in sorted(mods_dir.glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            for values in (doc.get("regions") or {}).values():
                guids |= {str(g) for g in values}
    enclaves_dir = configs_dir / "enclaves"
    if enclaves_dir.is_dir():
        for path in sorted(enclaves_dir.glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            for section in ("tabs", "menu", "other"):
                guids |= {
                    str(row["guid"]) for row in doc.get(section, [])
                    if isinstance(row, dict) and "guid" in row
                }
    return guids


def build_default_locked(assets_path: Path, configs_dir: Path) -> dict[str, bool]:
    """Map every candidate menu GUID to its vanilla lock-chain state."""
    menu_guids = _menu_candidate_guids(configs_dir)

    text = assets_path.read_text(encoding="utf-8", errors="replace")
    spans = _asset_spans(text)
    blocks: dict[str, str] = {}

    def block_of(gid: str) -> str:
        if gid in blocks:
            return blocks[gid]
        span = spans.get(gid)
        if not span:
            blocks[gid] = ""
            return ""
        blocks[gid] = text[span[0]:span[1]]
        return blocks[gid]

    def chain_default_locked(gid: str, depth: int = 0) -> bool:
        block = block_of(gid)
        if not block:
            return True  # unknown asset: never trust it as a sentinel
        if "<DefaultLockedState>1</DefaultLockedState>" in block:
            return True
        if "<DefaultLockedState>0</DefaultLockedState>" in block:
            return False
        base = re.search(r"<BaseAssetGUID>(\d+)</BaseAssetGUID>", block[:800])
        if base and depth < 6:
            return chain_default_locked(base.group(1), depth + 1)
        return False

    ordered = sorted(menu_guids, key=lambda g: int(g))
    return {gid: chain_default_locked(gid) for gid in ordered}


# --------------------------------------------------------------------------
# default_unlocked_census.json: port of the lane A census class a1 rule


def census_universe(configs_dir: Path) -> set[int]:
    """The menu GUID universe the census classifies (hide sets + region menus)."""
    universe: set[int] = set()
    master_dir = SOURCE / "menu_scanner_out" / "master"
    if master_dir.is_dir():
        for key in ("Africa", "Arctic", "Colony01", "Moderate", "Mod2", "Mod3"):
            path = master_dir / f"{key}.json"
            if path.is_file():
                doc = json.loads(path.read_text(encoding="utf-8"))
                universe |= {int(g) for g in doc.get("hide_set", [])}
    regions_dir = configs_dir / "regions"
    for path in sorted(regions_dir.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for field in ("base_items", "curated"):
            universe |= {int(g) for g in doc.get(field, [])}
    if str(SOURCE) not in sys.path:
        sys.path.insert(0, str(SOURCE))
    import generate  # noqa: E402

    registry = generate.load_registry_data(configs_dir / "registry.json")
    policy = generate.build_policy(
        registry, source=str(configs_dir / "registry.json")
    )
    for session in policy.sessions:
        universe |= {int(g) for g in policy.hide_set(session)}
    return universe


def _scan_mod_library(mod_library: Path, universe: set[int]):
    """Port of census.py's library definition and UnlockAssets scans."""
    guid_re = re.compile(r"<GUID>\s*(\d+)\s*</GUID>")
    locked_guids: set[int] = set()
    dlc_guids: set[int] = set()
    unlock_guids: set[int] = set()
    stats = {"files": 0, "failed": 0}
    for path in mod_library.rglob("*.xml"):
        text_path = str(path)
        if (
            "/data/config/gui/" in text_path
            or "/data/graphics/" in text_path
            or "texts_" in path.name
        ):
            continue
        if (
            "/data/config/export/main/asset/" not in text_path
            and "/data/panther/" not in text_path
            and "/data/config/" not in text_path
            and "/data/hier0nimus/" not in text_path
            and "/panther/" not in text_path
        ):
            continue
        stats["files"] += 1
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except Exception:
            stats["failed"] += 1
            continue
        if "<Asset" in text and "<GUID>" in text:
            for match in re.finditer(r"<Asset\b[^>]*>(.*?)</Asset>", text, re.S):
                block = match.group(1)
                gm = re.search(
                    r"<Standard>.*?<GUID>\s*(\d+)\s*</GUID>", block, re.S
                )
                if not gm:
                    gm = guid_re.search(block)
                if not gm:
                    continue
                guid = int(gm.group(1))
                if guid not in universe:
                    continue
                lock_match = re.search(
                    r"<Locked\s*(/>|>(.*?)</Locked>)", block, re.S
                )
                if lock_match:
                    locked_guids.add(guid)
                    inner = lock_match.group(2) or ""
                    for dep in re.findall(
                        r"<DLCDependency>\s*(\d+)\s*</DLCDependency>", inner
                    ):
                        dlc_guids.add(guid)
        if "UnlockAssets" in text:
            # Patch-style adds: ModOp Path ends in UnlockAssets.
            for match in re.finditer(
                r"<ModOp\b[^>]*>(.*?)</ModOp>", text, re.S
            ):
                full = match.group(0)
                body = match.group(1)
                path_match = re.search(r'Path="([^"]*)"', full)
                if not path_match or "UnlockAssets" not in path_match.group(1):
                    continue
                for value in re.findall(r"<Asset>\s*(\d+)\s*</Asset>", body):
                    target = int(value)
                    if target in universe:
                        unlock_guids.add(target)
            # Trigger assets with an UnlockAssets list.
            for match in re.finditer(r"<Asset\b[^>]*>(.*?)</Asset>", text, re.S):
                block = match.group(1)
                if "UnlockAssets" not in block:
                    continue
                template_match = re.search(
                    r"<Template>\s*([^<]+?)\s*</Template>", block
                )
                template = template_match.group(1).strip() if template_match else ""
                if "Trigger" not in template:
                    continue
                for unlock_block in re.finditer(
                    r"<UnlockAssets>(.*?)</UnlockAssets>", block, re.S
                ):
                    for value in re.findall(
                        r"<Asset>\s*(\d+)\s*</Asset>", unlock_block.group(1)
                    ):
                        target = int(value)
                        if target in universe:
                            unlock_guids.add(target)
    return locked_guids, dlc_guids, unlock_guids, stats


def _scan_anno_index(anno_index: Path, universe: set[int]):
    """Return (unlock_targets, locked_guids, dlc_guids) from the anno index."""
    connection = sqlite3.connect(f"file:{anno_index}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    files = {
        row["id"]: row["path"]
        for row in connection.execute("SELECT id, path FROM files")
    }
    unlock_ids = [
        row["id"]
        for row in connection.execute(
            "SELECT id, path FROM paths "
            "WHERE path LIKE '%ActionUnlockAsset/UnlockAssets/Item/Asset'"
        )
    ]
    unlock_guids: set[int] = set()
    if unlock_ids:
        marks = ",".join("?" * len(unlock_ids))
        for row in connection.execute(
            f"SELECT DISTINCT ref_guid FROM refs WHERE path_id IN ({marks})",
            unlock_ids,
        ):
            unlock_guids.add(int(row["ref_guid"]))
    locked_guids: set[int] = set()
    dlc_guids: set[int] = set()
    for row in connection.execute(
        "SELECT guid, file_id, byte_start, byte_end, in_modop "
        "FROM assets WHERE guid IS NOT NULL"
    ):
        guid = int(row["guid"])
        if guid not in universe or row["in_modop"]:
            continue
        with open(files[row["file_id"]], "rb") as handle:
            handle.seek(row["byte_start"])
            text = handle.read(
                row["byte_end"] - row["byte_start"]
            ).decode("utf-8", "replace")
        lock_match = re.search(r"<Locked\s*(/>|>(.*?)</Locked>)", text, re.S)
        if not lock_match:
            continue
        locked_guids.add(guid)
        inner = lock_match.group(2) or ""
        if re.search(r"<DLCDependency>\s*\d+\s*</DLCDependency>", inner):
            dlc_guids.add(guid)
    connection.close()
    return unlock_guids, locked_guids, dlc_guids


def build_census(
    anno_index: Path,
    mod_library: Path,
    configs_dir: Path,
) -> list[int]:
    """Class a1: no Locked block, no DLC dependency and no unlock trigger."""
    universe = census_universe(configs_dir)
    anno_unlock, anno_locked, anno_dlc = _scan_anno_index(anno_index, universe)
    lib_locked, lib_dlc, lib_unlock, _stats = _scan_mod_library(
        mod_library, universe
    )
    a1 = sorted(
        guid
        for guid in universe
        if guid not in anno_unlock
        and guid not in lib_unlock
        and guid not in anno_locked
        and guid not in lib_locked
        and guid not in anno_dlc
        and guid not in lib_dlc
    )
    return a1


# --------------------------------------------------------------------------
# Manifest and writing


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _game_version(vanilla_dir: Path) -> str:
    version_file = vanilla_dir / "VERSION.txt"
    if version_file.is_file():
        match = re.search(
            r"v(\d+\.\d+\.\d+\.\d+)", version_file.read_text(encoding="utf-8")
        )
        if match:
            return match.group(1)
    return "unknown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "vanilla_dir",
        help="extracted vanilla folder (contains "
             "data/config/export/main/asset/assets.xml); required, no default",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT),
        help=f"output folder (default: {DEFAULT_OUT})",
    )
    parser.add_argument(
        "--anno-index",
        default=str(DEFAULT_ANNO_INDEX),
        help=f"anno MCP index sqlite (default: {DEFAULT_ANNO_INDEX})",
    )
    parser.add_argument(
        "--mod-library",
        default=str(DEFAULT_MOD_LIBRARY),
        help=f"Mod-Library folder (default: {DEFAULT_MOD_LIBRARY})",
    )
    args = parser.parse_args(argv)

    vanilla_dir = Path(args.vanilla_dir)
    assets_path = (
        vanilla_dir / "data" / "config" / "export" / "main" / "asset"
        / "assets.xml"
    )
    if not assets_path.is_file():
        raise BuildError(f"extracted vanilla assets.xml not found at {assets_path}")
    anno_index = Path(args.anno_index)
    if not anno_index.is_file():
        raise BuildError(f"anno index not found at {anno_index}")
    mod_library = Path(args.mod_library)
    if not mod_library.is_dir():
        raise BuildError(f"Mod-Library not found at {mod_library}")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    configs_dir = SOURCE / "configs"

    triggers = scan_unlock_triggers(assets_path)
    locked = build_default_locked(assets_path, configs_dir)
    census_guids = build_census(anno_index, mod_library, configs_dir)

    documents = {
        "unlock_triggers.json": triggers,
        "default_locked.json": locked,
        "default_unlocked_census.json": {"guids": census_guids},
    }
    counts = {
        "unlock_triggers.json": len(triggers),
        "default_locked.json": len(locked),
        "default_unlocked_census.json": len(census_guids),
    }
    manifest_files: dict[str, dict] = {}
    for name in DATA_FILES:
        if name == "unlock_triggers.json":
            text = json.dumps(documents[name])
        else:
            text = json.dumps(documents[name], indent=2) + "\n"
        raw = text.encode("utf-8")
        (out_dir / name).write_bytes(raw)
        manifest_files[name] = {
            "count": counts[name],
            "sha256": _sha256(raw),
        }
    manifest = {
        "format_version": 1,
        "game_version": _game_version(vanilla_dir),
        "regenerate": REGENERATE_COMMAND,
        "files": manifest_files,
    }
    manifest_raw = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    (out_dir / "MANIFEST.json").write_bytes(manifest_raw)
    print(f"wrote {len(DATA_FILES) + 1} files to {out_dir}")
    for name in DATA_FILES:
        print(
            f"  {name}: {counts[name]} entries, "
            f"sha256 {manifest_files[name]['sha256']}"
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BuildError as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(2)
