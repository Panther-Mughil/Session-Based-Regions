#!/usr/bin/env python3
"""scan_annomod: find which build-menu items every library mod adds, removes or moves.

Run with:  python3 -I scan_annomod.py [options]

What it does (todo SBR-15).  scan.py guesses from regexes.  This scanner asks the mod loader.
For every mod unit (one modinfo.json = one unit, nested mods included) it runs the vendored
annomod binary (`Bin/annomod`, called as a subprocess, never ported or copied):

    annomod diff 1800 <patch> <patch> --rda <vanilla> -p <dependency> ... (cwd = the mod folder)

`diff` prints the assets the mod changed: first the state after the patch, then the state
before it (before = vanilla plus the dependency chain applied with -p).  From the changed
ConstructionCategory and ConstructionMenu assets the second phase works out, per region,
which menu leaf GUIDs the mod adds, removes or moves.

Two phases:
  phase 1 (slow, parallel, cached): run annomod, keep the changed menu assets and the log counts.
  phase 2 (fast, always recomputed): rebuild the menu graph and diff the leaf sets.

Never writes outside Source/cache/scan_annomod/ and Source/scan_annomod_out/.  Does not read or
write configs/mods/, does not call generate.py or emit.py, does not touch Mod/.  Not wired into
the SBR build.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

SCHEMA = 19  # include menu-target compatibility contexts

SOURCE_DIR = Path(__file__).resolve().parent
ANNO_ROOT = SOURCE_DIR.parents[2]
DEFAULT_LIBRARY = ANNO_ROOT / "Mod-Library"
DEFAULT_ANNOMOD = ANNO_ROOT / "Bin" / "annomod"
DEFAULT_VANILLA = ANNO_ROOT / "Extracted" / "vanilla"
DEFAULT_CACHE = SOURCE_DIR / "cache" / "scan_annomod"
DEFAULT_OUT = SOURCE_DIR / "scan_annomod_out"
PATCH_REL = "data/config/export/main/asset/assets.xml"
SKIP_DIRS = {"_archives", ".git", "__pycache__", "node_modules"}
MENU_GUID = "25000035"  # ConstructionMenu (25000035)

STATUS_ORDER = [
    "applied",
    "applied_unmatched",
    "skipped_missing_dependency",
    "skipped_no_assets_xml",
    "skipped_static_nonmenu",
    "skipped_invalid_xml",
    "skipped_invalid_modinfo",
    "annomod_error",
]

LOG_LINE = re.compile(r"^\[\d{4}-\d\d-\d\d [^\]]*\] \[(\w+)\] ")
ASSET_BLOCK = re.compile(r"^<Asset>\n(.*?)^</Asset>", re.M | re.S)
TEMPLATE_RE = re.compile(r"<Template>([^<]*)</Template>")
GUID_RE = re.compile(r"<GUID>(\d+)</GUID>")


# --------------------------------------------------------------------------- small helpers

def sha1(*parts: str) -> str:
    h = hashlib.sha1()
    for p in parts:
        h.update(p.encode("utf-8", "replace"))
        h.update(b"\0")
    return h.hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text).strip("_")[:120] or "unit"


def version_tuple(v: str) -> tuple:
    parts = [part for part in str(v).split(".") if part][:3]
    values = [int(m.group()) if (m := re.match(r"\d+", part)) else 0 for part in parts]
    return tuple((values + [0, 0, 0])[:3])


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def read_json_lenient(path: Path):
    """Match loader JSONC handling: UTF-8 BOM, comments and trailing commas."""
    raw = path.read_bytes().decode("utf-8-sig")
    original = raw
    chars = list(raw)
    i = 0
    quoted = escaped = False
    while i < len(chars):
        c = chars[i]
        if quoted:
            if escaped: escaped = False
            elif c == "\\": escaped = True
            elif c == '"': quoted = False
        elif c == '"': quoted = True
        elif c == "/" and i + 1 < len(chars) and chars[i + 1] in ("/", "*"):
            block = chars[i + 1] == "*"
            chars[i] = chars[i + 1] = " "
            i += 2
            closed = not block
            while i < len(chars):
                if block and chars[i] == "*" and i + 1 < len(chars) and chars[i + 1] == "/":
                    chars[i] = chars[i + 1] = " "
                    i += 1
                    closed = True
                    break
                if not block and chars[i] in "\r\n": break
                if chars[i] not in "\r\n": chars[i] = " "
                i += 1
            if not closed:
                raise ValueError("unterminated block comment")
        i += 1
    raw = "".join(chars)
    def parse(text: str):
        def reject(value: str):
            raise ValueError(f"invalid constant {value}")
        return json.loads(text, parse_constant=reject)
    try:
        return parse(raw), raw != original
    except ValueError:
        pass
    fixed_chars = list(raw)
    quoted = escaped = False
    for i, c in enumerate(fixed_chars):
        if quoted:
            if escaped: escaped = False
            elif c == "\\": escaped = True
            elif c == '"': quoted = False
        elif c == '"': quoted = True
        elif c == ",":
            nxt = next((x for x in fixed_chars[i + 1:] if not x.isspace()), "")
            prev = next((x for x in reversed(fixed_chars[:i]) if not x.isspace()), "")
            if nxt in "]}" and prev not in "[{,": fixed_chars[i] = " "
    fixed = "".join(fixed_chars)
    try:
        return parse(fixed), True
    except ValueError as exc:
        raise ValueError(str(exc))


# --------------------------------------------------------------------------- annomod identity

def annomod_identity(binary: Path, cache_dir: Path) -> dict:
    """Version text plus the sha256 of the real vendored binary behind the wrapper."""
    ident = {"wrapper": str(binary)}
    real = Path(os.path.realpath(binary))
    ident["wrapper_sha256"] = file_sha256(real)[:16]
    # the wrapper execs "$HERE/../vendor/annomod/<ver>/annomod": follow it
    try:
        text = real.read_text(errors="replace")
        m = re.search(r'exec\s+"\$HERE/([^"]+)"', text)
        if m:
            vend = (real.parent / m.group(1)).resolve()
            if vend.is_file():
                ident["binary"] = str(vend)
                ident["binary_sha256"] = file_sha256(vend)
    except (OSError, UnicodeDecodeError):
        pass
    if "binary_sha256" not in ident:
        ident["binary_sha256"] = ident["wrapper_sha256"]
    identity_file = cache_dir / "_annomod_identity.json"
    try:
        cached = json.loads(identity_file.read_text(encoding="utf-8"))
        if cached.get("binary_sha256") == ident["binary_sha256"]:
            return cached
    except (OSError, ValueError):
        pass
    try:
        p = subprocess.run(["nice", "-n", "19", str(binary), "--version"], capture_output=True, text=True, timeout=60)
        ident["version"] = (p.stdout + p.stderr).strip()
    except Exception as exc:  # noqa: BLE001
        ident["version"] = f"unavailable: {exc}"
    write_json(identity_file, ident)
    return ident


# --------------------------------------------------------------------------- discovery

def load_manifest(library: Path) -> dict[str, dict]:
    path = library / "_manifest.json"
    out: dict[str, dict] = {}
    if not path.is_file():
        return out
    data = json.loads(path.read_text(encoding="utf-8"))
    for entry in (data.get("mods") or {}).values():
        out[entry["folder"]] = entry
    return out


def deps_of(info: dict) -> list[str]:
    raw = info.get("ModDependencies")
    out: list[str] = []
    if not raw:
        return out
    if isinstance(raw, (str, dict)):
        raw = [raw]
    for item in raw:
        if isinstance(item, str):
            if item.strip() and item.strip().lower() not in ("null", "none"):
                out.append(item.strip())
        elif isinstance(item, dict):
            val = item.get("ModID") or item.get("Id") or item.get("ID")
            if val:
                out.append(str(val))
    return out


def find_patch(unit_dir: Path) -> str | None:
    """The unit's standard assets.xml, as a relative path (case-insensitive walk)."""
    if (unit_dir / PATCH_REL).is_file():
        return PATCH_REL
    cur = unit_dir
    parts = []
    for part in PATCH_REL.split("/"):
        try:
            names = {n.lower(): n for n in os.listdir(cur)}
        except OSError:
            break
        if part.lower() not in names:
            break
        parts.append(names[part.lower()])
        cur = cur / names[part.lower()]
    if len(parts) == len(PATCH_REL.split("/")) and cur.is_file():
        return "/".join(parts)
    asset_dir = case_resolve(unit_dir, unit_dir, "data/config/export/main/asset")
    if asset_dir is None:
        return None
    for candidate in sorted(asset_dir.iterdir()):
        if not candidate.is_file() or candidate.suffix.lower() != ".xml":
            continue
        if candidate.name.lower().startswith("assets") or candidate.stem.lower().endswith(".include"):
            return str(candidate.relative_to(unit_dir))
        try:
            if ET.parse(candidate).getroot().tag in ("Assets", "AssetList"):
                return str(candidate.relative_to(unit_dir))
        except (OSError, ET.ParseError):
            continue
    return None


def menu_patch_roots(unit_dir: Path) -> list[Path]:
    """Standalone assets XMLs; files reached through Include are not reapplied."""
    asset_dir = case_resolve(unit_dir, unit_dir, "data/config/export/main/asset")
    main = case_resolve(unit_dir, unit_dir, PATCH_REL)
    if asset_dir is None:
        first = find_patch(unit_dir)
        return [unit_dir / first] if first else []
    included: set[Path] = set()
    for xml in (p for p in asset_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".xml"):
        try:
            root = ET.parse(xml).getroot()
        except (OSError, ET.ParseError):
            continue
        for node in root.iter("Include"):
            name = (node.get("File") or "").replace("\\", "/")
            if name:
                target = case_resolve(unit_dir, xml.parent, name)
                if target is not None:
                    included.add(target.resolve())
    candidates = []
    for xml in (p for p in asset_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".xml"):
        if xml.name.lower().endswith(".include.xml"):
            continue
        try:
            root_tag = ET.parse(xml).getroot().tag
        except (OSError, ET.ParseError):
            continue
        if xml != main and not xml.name.lower().startswith("assets") and root_tag not in ("Assets", "AssetList"):
            continue
        if xml == main or xml.resolve() not in included:
            candidates.append(xml)
    if main is not None and main not in candidates:
        candidates.append(main)
    if not candidates:
        first = find_patch(unit_dir)
        return [unit_dir / first] if first else []
    return sorted(set(candidates), key=lambda p: p.relative_to(unit_dir).as_posix())


def case_resolve(root: Path, base: Path, name: str) -> Path | None:
    """Resolve a loader-relative path with Windows-style component matching."""
    rel = Path(name.replace("\\", "/").lstrip("/"))
    cur = root if name.startswith(("/", "\\")) else base
    try:
        for part in rel.parts:
            if part in ("", "."):
                continue
            if part == "..":
                cur = cur.parent
                continue
            match = next((p for p in cur.iterdir() if p.name.casefold() == part.casefold()), None)
            if match is None:
                return None
            cur = match
        return cur if cur.exists() else None
    except OSError:
        return None


def condition_mod_ids(root: Path) -> set[str]:
    """Collect ModIDs tested by ModOp or Group Condition attributes."""
    found = set()
    for current, dirs, files in os.walk(root):
        if Path(current) != root and any(f.casefold() in ("modinfo.json", "modinfo.jsonc") for f in files):
            dirs[:] = []
            continue
        for name in files:
            if not name.lower().endswith(".xml"):
                continue
            try:
                tree = ET.parse(Path(current) / name)
            except (OSError, ET.ParseError):
                continue
            for op in tree.iter("ModOp"):
                condition = (op.get("Condition") or "").strip()
                value = condition[1:] if condition.startswith("!") else condition
                if value.startswith("#") and value[1:]:
                    found.add(value[1:])
            for group in tree.iter("Group"):
                condition = (group.get("Condition") or "").strip()
                value = condition[1:] if condition.startswith("!") else condition
                if value.startswith("#") and value[1:]:
                    found.add(value[1:])
    return found


def has_menu_edits(unit: dict) -> bool:
    """Whether a component directly edits menu assets needed by a compatibility context."""
    if not unit.get("patch"):
        return False
    for path in Path(unit["dir"]).rglob("*.xml"):
        try:
            root = ET.parse(path).getroot()
        except (OSError, ET.ParseError):
            continue
        for op in root.iter("ModOp"):
            target = op.get("Path", "").casefold()
            if "/values/constructionmenu" in target or "/values/constructioncategory" in target:
                return True
    return False


def menu_target_provider_index(units: list[dict]) -> tuple[dict[str, set[str]], dict[str, dict[str, set[str]]]]:
    """Index units that define menu categories or insert leaves referenced by other menu ops."""
    providers: dict[str, set[str]] = {}
    refs_by_unit: dict[str, dict[str, set[str]]] = {}
    path_guid = re.compile(r"Asset\s*\[\s*Values/Standard/GUID\s*=\s*['\"]?(\d+)", re.I)
    building_guid = re.compile(r"Building\s*=\s*['\"](\d+)['\"]", re.I)
    for unit in units:
        relpath = unit["relpath"]
        refs_by_unit[relpath] = {"categories": set(), "buildings": set()}
        root = Path(unit["dir"])
        for current, dirs, files in os.walk(root):
            if Path(current) != root and any(f.casefold() in ("modinfo.json", "modinfo.jsonc") for f in files):
                dirs[:] = []
                continue
            for name in files:
                if not name.casefold().endswith(".xml"):
                    continue
                try:
                    doc = ET.parse(Path(current) / name).getroot()
                except (OSError, ET.ParseError):
                    continue
                for asset in doc.iter("Asset"):
                    guid = (asset.findtext("Values/Standard/GUID") or "").strip()
                    category = asset.find("Values/ConstructionCategory")
                    if guid.isdigit() and category is not None:
                        providers.setdefault(guid, set()).add(relpath)
                        for node in category.iter("Building"):
                            building = (node.text or "").strip()
                            if building.isdigit():
                                providers.setdefault(building, set()).add(relpath)
                for op in doc.iter("ModOp"):
                    target = " ".join((op.get("Path", ""), op.get("Content", "")))
                    if not any(token in target.casefold() for token in
                               ("constructioncategory", "constructionmenu", "buildinglist", "regionmenu")):
                        continue
                    refs_by_unit[relpath]["categories"].update(path_guid.findall(target))
                    # Some loader-compatible menu ops identify the category with
                    # a ModOp GUID attribute instead of an Asset[...] path.
                    refs_by_unit[relpath]["categories"].update(
                        guid.strip() for guid in (op.get("GUID") or "").split(",")
                        if guid.strip().isdigit()
                    )
                    refs_by_unit[relpath]["buildings"].update(building_guid.findall(target))
                    for node in op.iter("Building"):
                        guid = (node.text or "").strip()
                        if guid.isdigit():
                            providers.setdefault(guid, set()).add(relpath)
    return providers, refs_by_unit


def condition_scenarios(unit: dict) -> list[dict]:
    """Run each condition/target context with sibling components that directly edit menus."""
    scenarios = {}
    contexts = [*unit.get("condition_units", []), *unit.get("target_units", [])]
    for compat in contexts:
        active = {item["relpath"]: item for item in [compat, *compat.get("menu_context_units", [])]}
        active_units = [active[key] for key in sorted(active)]
        key = tuple(item["relpath"] for item in active_units)
        scenarios[key] = {"unit": unit, "compat": compat, "active_units": active_units}
    by_id = {}
    for compat in sorted(contexts, key=lambda item: (item["mod_id"], item["relpath"])):
        by_id.setdefault(compat["mod_id"], compat)
    if unit.get("target_units") and len(by_id) > 1:
        active = {}
        for compat in by_id.values():
            for item in [compat, *compat.get("menu_context_units", [])]:
                active[item["relpath"]] = item
        active_units = [active[key] for key in sorted(active)]
        key = tuple(item["relpath"] for item in active_units)
        scenarios[key] = {"unit": unit, "compat": {"mod_id": "compat_bundle",
            "relpath": "+".join(item["relpath"] for item in active_units)}, "active_units": active_units}
    return [scenarios[key] for key in sorted(scenarios)]


def conditional_phase1(scenario: dict, binary: str, vanilla: str, cache_dir: Path, timeout: int,
                      use_cache: bool, vanilla_id: str, annomod_id: str) -> dict:
    return phase1(scenario["unit"], binary, vanilla, cache_dir, timeout, use_cache,
                  vanilla_id, annomod_id, scenario["active_units"])


def build_template_index(vanilla_assets: Path, library: Path) -> dict[str, str]:
    templates: dict[str, str] = {}
    for match in ASSET_BLOCK.finditer(vanilla_assets.read_text(encoding="utf-8", errors="replace")):
        block = match.group(1)
        guid = re.search(r"<GUID>\s*(\d+)\s*</GUID>", block)
        template = TEMPLATE_RE.search(block)
        if guid and template:
            templates[guid.group(1)] = template.group(1)
    for asset_dir in library.rglob("asset"):
        if not asset_dir.is_dir() or asset_dir.name.casefold() != "asset":
            continue
        rel = asset_dir.relative_to(library).as_posix().lower()
        if "/data/config/export/main/asset" not in "/" + rel:
            continue
        for path in asset_dir.rglob("*.xml"):
            try:
                root = ET.parse(path).getroot()
            except (OSError, ET.ParseError):
                continue
            for asset in root.iter("Asset"):
                guid = (asset.findtext("Values/Standard/GUID") or "").strip()
                template = (asset.findtext("Template") or "").strip()
                if guid.isdigit() and template and guid not in templates:
                    templates[guid] = template
                elif guid.isdigit() and template and templates.get(guid) != template:
                    templates[guid] = ""
    return templates


def static_menu_filter(unit: dict, templates: dict[str, str]) -> str | None:
    """Return a proof string only when every parsed op has a known non-menu target."""
    root = Path(unit["dir"])
    asset_dir = case_resolve(root, root, "data/config/export/main/asset")
    if asset_dir is None:
        return None
    pending = sorted(p for p in asset_dir.rglob("*.xml") if p.is_file())
    seen: set[Path] = set()
    while pending:
        path = pending.pop().resolve()
        if path in seen:
            continue
        seen.add(path)
        try:
            doc = ET.parse(path).getroot()
        except (OSError, ET.ParseError):
            return None
        if doc.tag not in ("ModOps", "Group", "Assets", "AssetList"):
            return None
        def known_group(node: ET.Element) -> bool:
            return all(child.tag == "ModOp" or child.tag == "Include" or
                       (child.tag == "Group" and known_group(child)) for child in list(node))
        if doc.tag in ("ModOps", "Group") and not known_group(doc):
            return None
        if doc.tag in ("Assets", "AssetList") and any(child.tag != "Asset" for child in list(doc)):
            return None
        for include in doc.iter("Include"):
            name = (include.get("File") or "").replace("\\", "/")
            target = case_resolve(root, path.parent, name) if name else None
            if target is None or target.suffix.lower() != ".xml":
                return None
            pending.append(target)
        for asset in doc.iter("Asset"):
            template = (asset.findtext("Template") or "").strip()
            if not template:
                return None
            if template in ("ConstructionCategory", "ConstructionMenu") or asset.find(".//BuildingList") is not None:
                return None
        for op in doc.iter("ModOp"):
            selector = op.get("Path")
            guid_attr = op.get("GUID")
            if (not selector or not selector.startswith("/Values/") or
                    any(token in selector for token in ("//", "*", "?", "[", "ConstructionMenu", "ConstructionCategory", "BuildingList")) or
                    not guid_attr):
                return None
            guids = [part.strip() for part in guid_attr.split(",")]
            if not guids or any(not guid.isdigit() or guid not in templates or not templates[guid] for guid in guids):
                return None
            if any(templates.get(guid) in ("ConstructionCategory", "ConstructionMenu") for guid in guids):
                return None
            if any(node.tag in ("ConstructionMenu", "ConstructionCategory", "BuildingList")
                   for node in op.iter()):
                return None
    return "all ModOps target known non-menu templates through exact /Values paths"


def static_prefilter_approved(unit: dict, baseline_dir: Path) -> bool:
    """Apply the first filter only when the frozen v14 result proves this unit had no menu delta."""
    name = slug(unit["relpath"]) + "_" + sha1(unit["relpath"])[:10] + ".json"
    path = baseline_dir / name
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if result.get("unit_key") != unit.get("legacy_keys", {}).get(14):
        return False
    return not any(values.get(field) for kind in ("regions", "ornament_regions")
                   for values in result.get(kind, {}).values()
                   for field in ("added", "removed", "moved", "categories_attached", "categories_detached"))


def latest_mod_copies(candidates: list[dict]) -> list[dict]:
    if not candidates:
        return []
    ordered = sorted(candidates, key=lambda candidate: candidate["relpath"])
    version = max(version_tuple(candidate["version"]) for candidate in ordered)
    return [candidate for candidate in ordered if version_tuple(candidate["version"]) == version]


def merge_conditional_deltas(target: dict, scenario: dict) -> None:
    for field in ("regions", "ornament_regions"):
        merged = target.setdefault(field, {})
        for region, values in scenario.get(field, {}).items():
            delta = merged.setdefault(region, {"added": [], "removed": [], "moved": [],
                                               "categories_attached": [], "categories_detached": []})
            for key in ("added", "removed", "categories_attached", "categories_detached"):
                delta[key] = sorted(set(delta[key]) | set(values.get(key, [])), key=int)
            moved = {m["guid"]: m for m in delta["moved"]}
            moved.update({m["guid"]: m for m in values.get("moved", [])})
            delta["moved"] = [moved[g] for g in sorted(moved, key=int)]


def sort_conditional_scenarios(results: list[dict]) -> None:
    for result in results:
        result["conditional_scenarios"] = sorted(
            result.get("conditional_scenarios", []),
            key=lambda row: (tuple(row.get("active_modids", [])), tuple(row.get("active_relpaths", []))))


def cross_mod_menu_union(results: list[dict], payloads: dict[str, dict], vanilla: dict,
                         library: Path) -> dict | None:
    """Catch leaves that appear only when independent mods' categories and menu roots meet."""
    cats = {g: list(c["children"]) for g, c in vanilla["categories"].items()}
    menu = {r: {k: list(v[k]) for k in ("build", "ornament")} for r, v in vanilla["menu"].items()}
    category_sources: dict[str, set[str]] = {}
    root_sources: dict[tuple[str, str, str], set[str]] = {}
    for relpath, payload in payloads.items():
        if payload.get("status") not in ("applied", "applied_unmatched"):
            continue
        for guid, category in (payload.get("after_categories") or {}).items():
            children = cats.setdefault(guid, [])
            children.extend(child for child in category["children"] if child not in children)
            category_sources.setdefault(guid, set()).add(relpath)
        for region, roots in (payload.get("after_menu") or {}).items():
            target = menu.setdefault(region, {"build": [], "ornament": []})
            for kind in ("build", "ornament"):
                for guid in roots.get(kind, []):
                    if guid not in target[kind]:
                        target[kind].append(guid)
                    root_sources.setdefault((region, kind, guid), set()).add(relpath)

    base = {kind: leaves_by_region(
        {g: c["children"] for g, c in vanilla["categories"].items()}, vanilla["menu"], kind)
            for kind in ("build", "ornament")}
    after = {kind: leaves_by_region(cats, menu, kind) for kind in ("build", "ornament")}
    existing_leaves: dict[tuple[str, str], set[str]] = {}
    existing_categories: dict[tuple[str, str], set[str]] = {}
    for result in results:
        for kind, field in (("build", "regions"), ("ornament", "ornament_regions")):
            for region, delta in result.get(field, {}).items():
                leaf_set = existing_leaves.setdefault((region, kind), set())
                leaf_set.update(delta.get("added", []))
                leaf_set.update(m["guid"] for m in delta.get("moved", []))
                existing_categories.setdefault((region, kind), set()).update(delta.get("categories_attached", []))

    extra: dict[str, dict] = {"regions": {}, "ornament_regions": {}}
    sources: dict[str, str] = {}
    for kind, field in (("build", "regions"), ("ornament", "ornament_regions")):
        for region in sorted(set(base[kind]) | set(after[kind])):
            before = base[kind].get(region, {"leaves": {}, "categories": set()})
            current = after[kind].get(region, {"leaves": {}, "categories": set()})
            new_leaves = set(current["leaves"]) - set(before["leaves"])
            new_leaves -= existing_leaves.get((region, kind), set())
            new_categories = current["categories"] - before["categories"]
            new_categories -= existing_categories.get((region, kind), set())
            if not new_leaves and not new_categories:
                continue
            extra[field][region] = {"added": sorted(new_leaves, key=int), "removed": [], "moved": [],
                                    "categories_attached": sorted(new_categories, key=int),
                                    "categories_detached": []}
            for guid in new_leaves:
                owners = {rel for parent in current["leaves"].get(guid, set())
                          for rel in category_sources.get(parent, set())}
                sources[guid] = "; ".join(str(Path(library / rel) / PATCH_REL) for rel in sorted(owners))
            for guid in new_categories:
                owners = set(category_sources.get(guid, set()))
                owners.update(rel for (r, k, root), rels in root_sources.items()
                              if r == region and k == kind and root == guid for rel in rels)
                sources[guid] = "; ".join(str(Path(library / rel) / PATCH_REL) for rel in sorted(owners))
    if not any(extra.values()):
        return None
    return {"mod_id": "cross_mod_menu_union", "source_name": "cross-mod menu union (conservative)",
            "version": "1", "name": "cross-mod menu union", "relpath": "_cross_mod_menu_union",
            "path": str(library), "status": "applied", "regions": extra["regions"],
            "ornament_regions": extra["ornament_regions"], "entry_sources": sources,
            "unmatched": 0, "unmatched_ops": [], "dependencies": []}


def case_correct_context(unit: dict, cache_dir: Path) -> Path:
    """Stage a mod view whose Include references use the real on-disk spelling."""
    root = Path(unit["dir"])
    source_key = unit.get("own_content_hash") or unit.get("own_key") or sha1(unit["relpath"], fingerprint_files(root))
    context = cache_dir / "_contexts" / (sha1(str(root), source_key, "case-correct-v4")[:16])
    if context.exists():
        return context
    context.parent.mkdir(parents=True, exist_ok=True)
    excluded = cache_dir.resolve()
    missing_includes = []
    for current, dirs, files in os.walk(root):
        source_dir = Path(current)
        dirs[:] = sorted(d for d in dirs if (source_dir / d).resolve() != excluded)
        staged_dir = context / source_dir.relative_to(root)
        staged_dir.mkdir(parents=True, exist_ok=True)
        for name in files:
            source = source_dir / name
            staged = staged_dir / name
            if source.suffix.lower() == ".xml":
                try:
                    tree = ET.parse(source)
                except (OSError, ET.ParseError):
                    staged.symlink_to(source.resolve())
                    continue
                changed = False
                parents = {child: parent for parent in tree.iter() for child in parent}
                for node in list(tree.iter("Include")):
                    ref = node.get("File") or ""
                    target = case_resolve(root, source.parent, ref)
                    if target is None:
                        missing_includes.append({"file": str(source.relative_to(root)), "include": ref})
                        parent = parents.get(node)
                        if parent is not None:
                            parent.remove(node)
                            changed = True
                        continue
                    fixed = ("/" + target.relative_to(root).as_posix() if ref.startswith(("/", "\\"))
                             else os.path.relpath(target, source.parent).replace(os.sep, "/"))
                    if fixed != ref:
                        node.set("File", fixed)
                        changed = True
                if changed:
                    tree.write(staged, encoding="utf-8", xml_declaration=False)
                else:
                    staged.symlink_to(source.resolve())
            else:
                staged.symlink_to(source.resolve())
        for name in dirs:
            (staged_dir / name).mkdir(exist_ok=True)
    metadata = next((p for p in root.iterdir() if p.name.casefold() == "modinfo.jsonc"), None)
    metadata = metadata or next((p for p in root.iterdir() if p.name.casefold() == "modinfo.json"), None)
    metadata_fallback = False
    metadata_normalized = False
    if metadata:
        try:
            info, metadata_normalized = read_json_lenient(metadata)
            if not isinstance(info, dict):
                raise ValueError("modinfo is not an object")
        except (OSError, ValueError):
            info = {"ModID": unit["mod_id"], "Version": unit["version"]}
            metadata_fallback = True
    else:
        info = {"ModID": unit["mod_id"], "Version": unit["version"]}
        metadata_fallback = True
    for child in context.iterdir():
        if child.name.casefold() in ("modinfo.json", "modinfo.jsonc"):
            child.unlink()
    output_name = "modinfo.jsonc" if metadata and metadata.suffix.lower() == ".jsonc" else "modinfo.json"
    (context / output_name).write_text(json.dumps(info), encoding="utf-8")
    write_json(context / "_scan_case_report.json", {"missing_includes": missing_includes,
                                                      "metadata_fallback": metadata_fallback,
                                                      "metadata_normalized": metadata_normalized})
    return context


def aggregate_patch_context(unit: dict, cache_dir: Path) -> Path:
    """Mirror one mod into cache and include standalone asset patches in loader path order."""
    root = case_correct_context(unit, cache_dir)
    source_key = unit.get("own_content_hash") or unit.get("own_key") or unit.get("key", "")
    context = cache_dir / "_contexts" / (sha1(str(root), source_key, "multi-patch-v2")[:16])
    asset_rel = Path(PATCH_REL).parent
    candidates = menu_patch_roots(root)
    candidate_set = {p.resolve() for p in candidates}

    def mirror(src: Path, dst: Path, rel: Path = Path()) -> None:
        if rel == asset_rel:
            dst.mkdir(parents=True, exist_ok=True)
            ordered = []
            for child in sorted(src.iterdir(), key=lambda p: p.name):
                if child.is_dir():
                    (dst / child.name).symlink_to(child.resolve(), target_is_directory=True)
                elif child.resolve() in candidate_set:
                    alias = "_scan_original_assets.xml" if child.name == "assets.xml" else child.name
                    (dst / alias).symlink_to(child.resolve())
                    ordered.append((child.relative_to(root).as_posix(), alias))
                else:
                    (dst / child.name).symlink_to(child.resolve())
            includes = "".join(f'<Include File="{alias}" />' for _, alias in sorted(ordered))
            (dst / "assets.xml").write_text(f"<ModOps>{includes}</ModOps>", encoding="utf-8")
            return
        if rel == asset_rel.parent or asset_rel.is_relative_to(rel) if rel != Path() else True:
            dst.mkdir(parents=True, exist_ok=True)
            for child in sorted(src.iterdir(), key=lambda p: p.name):
                child_rel = rel / child.name
                if child.is_dir() and asset_rel.is_relative_to(child_rel):
                    mirror(child, dst / child.name, child_rel)
                else:
                    target = dst / child.name
                    if not target.exists() and not target.is_symlink():
                        target.symlink_to(child.resolve(), target_is_directory=child.is_dir())
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            dst.symlink_to(src.resolve(), target_is_directory=True)
        else:
            dst.symlink_to(src.resolve())

    if not context.exists():
        context.mkdir(parents=True)
        for child in root.iterdir():
            if child.name.lower() in ("modinfo.json", "modinfo.jsonc", "data"):
                continue
            (context / child.name).symlink_to(child.resolve(), target_is_directory=child.is_dir())
        data = root / "data"
        if data.is_dir():
            mirror(data, context / "data", Path("data"))
        metadata = None if unit.get("no_modinfo") or unit.get("modinfo_error") else next(
            (p for p in (root / "modinfo.jsonc", root / "modinfo.json") if p.is_file()), None)
        if metadata:
            (context / metadata.name).symlink_to(metadata.resolve())
        else:
            (context / "modinfo.json").write_text(json.dumps({"ModID": unit["mod_id"], "Version": unit["version"]}))
    return context


def discover_units(library: Path) -> tuple[list[dict], list[str]]:
    manifest = load_manifest(library)
    units: list[dict] = []
    seen_top: set[str] = set()
    for top in sorted(os.listdir(library)):
        if top in SKIP_DIRS or top.startswith((".", "-")) or not (library / top).is_dir():
            continue
        seen_top.add(top)
        for root, dirs, files in os.walk(library / top):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            info_name = next((f for f in files if f.lower() in ("modinfo.json", "modinfo.jsonc")), None)
            if not info_name:
                continue
            unit_dir = Path(root)
            rel = str(unit_dir.relative_to(library))
            unit = {
                "relpath": rel,
                "dir": str(unit_dir),
                "top_folder": top,
                "slug": slug(rel),
                "mod_id": None,
                "version": "0",
                "name": None,
                "deps": [],
                "modinfo_error": None,
                "modinfo_lenient": False,
                "id_fallback": False,
            }
            try:
                # The loader prefers modinfo.jsonc, preserving the file's actual casing.
                info_name = next((f for f in files if f.lower() == "modinfo.jsonc"), info_name)
                info, lenient = read_json_lenient(unit_dir / info_name)
                if not isinstance(info, dict):
                    raise ValueError("modinfo is not an object")
                unit["modinfo_lenient"] = lenient
                mid = info.get("ModID") or info.get("Mod_ID")
                if not mid:
                    mid = unit_dir.name
                    unit["id_fallback"] = True
                unit["mod_id"] = str(mid)
                unit["version"] = str(info.get("Version", "0"))
                name = info.get("ModName") or info.get("Mod_Name")
                unit["name"] = name if isinstance(name, str) else (name or {}).get("English") if isinstance(name, dict) else None
                unit["deps"] = deps_of(info)
                after = info.get("LoadAfterIds") or []
                unit["load_after"] = [after] if isinstance(after, str) else list(after) if isinstance(after, list) else []
                deprecated = info.get("DeprecateIds") or []
                unit["deprecates"] = [deprecated] if isinstance(deprecated, str) else list(deprecated) if isinstance(deprecated, list) else []
            except ValueError as exc:
                unit["modinfo_error"] = str(exc)[:200]
                unit["mod_id"] = unit_dir.name
            entry = manifest.get(top)
            unit["manifest"] = (
                {"md5": entry.get("md5"), "version": entry.get("version"), "modio_id": entry.get("modio_id")}
                if entry else None
            )
            unit["patch"] = find_patch(unit_dir)
            units.append(unit)
    # Manual Anno 1800 mods may omit metadata, including inside collection folders.
    known = {u["relpath"] for u in units}
    for top in sorted(seen_top):
        for folder, dirs, _ in os.walk(library / top):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            root = Path(folder)
            data_dirs = [d for d in dirs if d.lower() == "data"]
            if not data_dirs:
                continue
            for data_dir in data_dirs:
                dirs.remove(data_dir)
            rel = str(root.relative_to(library))
            if rel in known or not find_patch(root):
                continue
            units.append({"relpath": rel, "dir": str(root), "top_folder": top, "slug": slug(rel),
                          "mod_id": root.name, "version": "0", "name": root.name, "deps": [],
                          "modinfo_error": None, "modinfo_lenient": False, "id_fallback": True,
                          "manifest": None, "patch": find_patch(root), "no_modinfo": True})
    no_unit = sorted(t for t in seen_top if not any(u["top_folder"] == t for u in units))
    return units, no_unit


def no_unit_inventory(library: Path, folders: list[str]) -> list[dict]:
    report = []
    for name in folders:
        root = library / name
        assets = []
        for current, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            for file in files:
                if file.lower().startswith("assets") and file.lower().endswith(".xml"):
                    assets.append(str((Path(current) / file).relative_to(root)))
        has_game_root_assets = any("data/config/export/main/asset/" in p.lower().replace("\\", "/")
                                   for p in assets)
        report.append({"folder": name, "asset_xml": sorted(assets),
                       "outcome": "missing_modinfo_and_game_data_path" if assets and not has_game_root_assets
                       else "no_asset_xml" if not assets else "review_required"})
    return report


def fingerprint_files(unit_dir: Path) -> str:
    """Stat based fingerprint for units that have no manifest md5 (never reads file bodies)."""
    h = hashlib.sha1()
    for root, dirs, files in os.walk(unit_dir):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            if f.lower().endswith((".xml", ".json", ".lua", ".txt")):
                p = Path(root) / f
                try:
                    st = p.stat()
                except OSError:
                    continue
                h.update(f"{p.relative_to(unit_dir)}|{st.st_size}|{st.st_mtime_ns}\n".encode())
    return h.hexdigest()


def annomod_input_fingerprint(unit_dir: Path) -> str:
    """Hash metadata and every loader asset XML that the selected asset patch can include."""
    h = hashlib.sha256()
    asset_dir = case_resolve(unit_dir, unit_dir, "data/config/export/main/asset")
    pending = list(asset_dir.rglob("*.xml")) if asset_dir else list(unit_dir.rglob("*.xml"))
    files: set[Path] = set()
    while pending:
        p = pending.pop().resolve()
        if p in files or not p.is_file():
            continue
        files.add(p)
        try:
            root = ET.parse(p).getroot()
        except (OSError, ET.ParseError):
            continue
        for include in root.iter("Include"):
            name = (include.get("File") or "").replace("\\", "/")
            target = case_resolve(unit_dir, p.parent, name) if name else None
            if target and target.suffix.lower() == ".xml":
                pending.append(target)
    for p in sorted(files, key=lambda f: f.relative_to(unit_dir).as_posix()):
        try:
            h.update(p.relative_to(unit_dir).as_posix().encode())
            h.update(b"\0")
            with p.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
        except OSError:
            h.update(b"<unreadable>")
    for name in ("modinfo.json", "modinfo.jsonc"):
        p = case_resolve(unit_dir, unit_dir, name)
        if p and p.is_file():
            h.update(name.encode() + b"\0")
            h.update(p.read_bytes())
    return h.hexdigest()


def resolve_dependencies(units: list[dict]) -> None:
    """Resolve shared IDs by loader version rules; cycles follow its visited-set order."""
    by_id: dict[str, list[dict]] = {}
    for u in units:
        by_id.setdefault(u["mod_id"], []).append(u)
    lower: dict[str, str] = {}
    for k in by_id:
        lower.setdefault(k.lower(), k)

    def pick(dep_id: str, dependent: dict) -> dict | None:
        """Keep the last discovered copy among those with the highest version."""
        key = dep_id if dep_id in by_id else lower.get(dep_id.lower())
        if key is None:
            return None
        cands = sorted(by_id[key], key=lambda candidate: candidate["relpath"])
        if not cands:
            return None
        # AddMod keeps the highest version; equal versions are replaced by the later copy.
        return max(enumerate(cands), key=lambda pair: (version_tuple(pair[1]["version"]), pair[0]))[1]

    for u in units:
        chain: list[dict] = []
        missing: list[str] = []
        ambiguous: list[str] = []
        visited: set[str] = {u["mod_id"]}

        def visit(unit: dict) -> None:
            for dep_id in unit["deps"]:
                if dep_id == "*":
                    continue
                dep = pick(dep_id, unit)
                if dep is None:
                    if dep_id not in missing:
                        missing.append(dep_id)
                    continue
                if len(by_id[dep["mod_id"]]) > 1:
                    if dep["mod_id"] not in ambiguous:
                        ambiguous.append(dep["mod_id"])
                    dep["duplicate_candidates"] = [x["relpath"] for x in by_id[dep["mod_id"]]]
                    dep["duplicate_selected_by_loader_rule"] = dep["relpath"]
                if dep["mod_id"] in visited:
                    continue
                visited.add(dep["mod_id"])
                visit(dep)
                chain.append(dep)

        visit(u)
        # Required dependencies choose the active set; LoadAfterIds orders that set.
        active = {c["mod_id"]: c for c in chain}
        active[u["mod_id"]] = u
        deprecated = {alias for c in active.values() for alias in c.get("deprecates", [])}
        active = {mid: c for mid, c in active.items() if mid not in deprecated or c is u}
        ordered: list[dict] = []
        pending: set[str] = set()
        finished: set[str] = set()
        order_cycle = False

        def order(c: dict) -> None:
            nonlocal order_cycle
            mid = c["mod_id"]
            if mid in pending:
                order_cycle = True
                return
            if mid in finished:
                return
            pending.add(mid)
            for dep_id in c.get("load_after", []):
                dep = active.get(dep_id)
                if dep is not None and (("*" in dep.get("load_after", [])) == ("*" in c.get("load_after", []))):
                    order(dep)
            pending.remove(mid)
            finished.add(mid)
            ordered.append(c)

        normal = sorted((c for c in active.values() if "*" not in c.get("load_after", [])),
                        key=lambda c: (c.get("name") or c["mod_id"], c["mod_id"]))
        late = sorted((c for c in active.values() if "*" in c.get("load_after", [])), key=lambda c: c["mod_id"])
        for phase in (normal, late):
            for c in phase:
                if c.get("load_after"):
                    order(c)
            for c in phase:
                order(c)
        position = ordered.index(u)
        u["chain"] = ordered[:position]
        u["active_after"] = ordered[position + 1:]
        u["load_order_cycle"] = order_cycle
        u["missing"] = missing
        u["cycle"] = False
        u["ambiguous_dependencies"] = ambiguous


def unit_keys(units: list[dict], vanilla_id: str, annomod_id: str, legacy_vanilla_id: str | None = None) -> None:
    """Cache key per unit: own identity + each chain member's own identity + vanilla + annomod."""
    for u in units:
        if u["manifest"]:
            own = f"manifest:{u['manifest']['md5']}:{u['manifest']['version']}:{u['relpath']}"
        else:
            own = f"files:{u['relpath']}:{fingerprint_files(Path(u['dir']))}"
        u["own_key"] = sha1(own, u["version"])
        u["own_content_hash"] = annomod_input_fingerprint(Path(u["dir"]))
    for u in units:
        parts = [u["own_key"]]
        parts += ["before:" + c["own_key"] for c in u.get("chain", [])]
        parts += ["after:" + c["own_key"] for c in u.get("active_after", [])]
        parts += ["missing:" + m for m in u.get("missing", [])]
        parts += [vanilla_id, annomod_id]
        legacy_parts = list(parts)
        legacy_parts[-2] = legacy_vanilla_id or vanilla_id
        u["legacy_keys"] = {schema: sha1(*legacy_parts, f"schema{schema}") for schema in range(14, SCHEMA + 1)}
        u["key"] = interpretation_key(sha1(*parts), SCHEMA)


def exact_units(units: list[dict], relpaths: list[str]) -> list[dict]:
    by_rel = {u["relpath"]: u for u in units}
    missing = set(relpaths) - by_rel.keys()
    if missing:
        raise ValueError("unknown unit relpath(s): " + ", ".join(sorted(missing)))
    return [by_rel[path] for path in dict.fromkeys(relpaths)]


def changed_since_selection(units: list[dict], current_manifest: dict[str, dict], snapshot_path: Path) -> tuple[list[dict], set[str]]:
    old = json.loads(snapshot_path.read_text(encoding="utf-8"))
    old_mods = {entry.get("folder"): entry for entry in (old.get("mods") or {}).values()
                if isinstance(entry, dict) and entry.get("folder")}
    old_units = old.get("units") or {}
    changed_folders = {name for name in set(old_mods) | set(current_manifest)
                       if old_mods.get(name) != current_manifest.get(name)}
    changed_relpaths = {u["relpath"] for u in units if u["relpath"] in old_units
                        and old_units[u["relpath"]] != u.get("own_content_hash")}
    changed_relpaths.update(u["relpath"] for u in units if u["top_folder"] in changed_folders)
    changed_ids = {u["mod_id"] for u in units if u["relpath"] in changed_relpaths}
    selected_paths = set(changed_relpaths)
    for u in units:
        if any(dep["relpath"] in changed_relpaths for dep in u.get("chain", [])):
            selected_paths.add(u["relpath"])
        if any(compat["relpath"] in changed_relpaths
               for compat in [*u.get("condition_units", []), *u.get("target_units", [])]):
            selected_paths.add(u["relpath"])
        if set(u.get("missing", [])) & changed_ids:
            selected_paths.add(u["relpath"])
    return [u for u in units if u["relpath"] in selected_paths], changed_folders


# --------------------------------------------------------------------------- menu parsing

def category_children(asset: ET.Element) -> list[str]:
    out = []
    for item in asset.findall("Values/ConstructionCategory/BuildingList/Item"):
        t = (item.findtext("Building") or "").strip()
        if t.isdigit():
            out.append(t)
    return out


def parse_category(block_xml: str) -> dict | None:
    try:
        el = ET.fromstring("<Asset>\n" + block_xml + "</Asset>")
    except ET.ParseError:
        return None
    guid = (el.findtext("Values/Standard/GUID") or "").strip()
    if not guid.isdigit():
        return None
    return {"guid": guid, "name": (el.findtext("Values/Standard/Name") or "").strip(),
            "children": category_children(el)}


def parse_menu(block_xml: str) -> dict[str, dict] | None:
    """{region_key: {"build": [category guids], "ornament": [category guids]}}"""
    try:
        el = ET.fromstring("<Asset>\n" + block_xml + "</Asset>")
    except ET.ParseError:
        return None
    rm = el.find("Values/ConstructionMenu/RegionMenu")
    if rm is None:
        return {}
    out: dict[str, dict] = {}
    for node in list(rm):
        build: list[str] = []
        orn: list[str] = []
        for child in list(node):
            target = orn if child.tag == "OrnamentsMode" else build
            for cat in child.iter("Category"):
                t = (cat.text or "").strip()
                if t.isdigit() and t not in target:
                    target.append(t)
        out[node.tag] = {"build": build, "ornament": orn}
    return out


def extract_menu_assets(text: str) -> tuple[dict[str, dict], dict | None, dict[str, int]]:
    """From one half of a diff: categories by guid, the menu asset (or None), template counts."""
    cats: dict[str, dict] = {}
    menu = None
    counts: dict[str, int] = {}
    for m in ASSET_BLOCK.finditer(text):
        body = m.group(1)
        tm = TEMPLATE_RE.search(body)
        tpl = tm.group(1) if tm else "?"
        counts[tpl] = counts.get(tpl, 0) + 1
        if tpl == "ConstructionCategory":
            c = parse_category(body)
            if c:
                cats[c["guid"]] = c
        elif tpl == "ConstructionMenu":
            gm = GUID_RE.search(body)
            if gm and gm.group(1) == MENU_GUID:
                menu = parse_menu(body)
    return cats, menu, counts


def build_vanilla_graph(vanilla_assets: Path, cache_file: Path, vanilla_id: str) -> dict:
    if cache_file.is_file():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            if data.get("vanilla_id") == vanilla_id and data.get("schema") == SCHEMA:
                return data
        except ValueError:
            pass
    text = vanilla_assets.read_text(encoding="utf-8", errors="replace")
    cats: dict[str, dict] = {}
    menu = None
    for m in re.finditer(r"<Template>(ConstructionCategory|ConstructionMenu)</Template>", text):
        start = text.rfind("<Asset>", 0, m.start())
        end = text.find("</Asset>", m.end())
        body = text[start + len("<Asset>"): end]
        if m.group(1) == "ConstructionCategory":
            c = parse_category(body)
            if c:
                cats[c["guid"]] = c
        else:
            gm = GUID_RE.search(body)
            if gm and gm.group(1) == MENU_GUID:
                menu = parse_menu(body)
    data = {"schema": SCHEMA, "vanilla_id": vanilla_id, "categories": cats, "menu": menu or {}}
    write_json(cache_file, data)
    return data


# --------------------------------------------------------------------------- phase 1

def classify_failure(text: str) -> str:
    low = text.lower()
    if "modinfo.json" in low or "modinfo" in low and "parse" in low:
        return "skipped_invalid_modinfo"
    if re.search(r"failed to parse|no document element|xml parse|parse_error|not well|unexpected end|mismatch", low):
        return "skipped_invalid_xml"
    return "annomod_error"


_context_lock = threading.Lock()


def unit_context(unit: dict, cache_dir: Path) -> Path:
    with _context_lock:
        return _unit_context(unit, cache_dir)


def _unit_context(unit: dict, cache_dir: Path) -> Path:
    root = Path(unit["dir"])
    if len(menu_patch_roots(root)) > 1:
        return aggregate_patch_context(unit, cache_dir)
    return case_correct_context(unit, cache_dir)


def annomod_command(unit: dict, binary: str, vanilla: str, cache_dir: Path,
                    condition_units: list[dict] | None = None) -> tuple[Path, list[str]]:
    run_dir = unit_context(unit, cache_dir)
    patch_path = PATCH_REL if (run_dir / PATCH_REL).is_file() and unit["patch"] != PATCH_REL else unit["patch"]
    args = ["nice", "-n", "19", binary, "diff", "1800", PATCH_REL, patch_path, "--rda", vanilla, "-m", str(run_dir)]
    for dep in unit.get("active_after", []):
        args += ["-m", str(unit_context(dep, cache_dir))]
    for dep in unit["chain"]:
        args += ["-p" if dep["patch"] else "-m", str(unit_context(dep, cache_dir))]
    active_ids = {u["mod_id"] for u in unit["chain"] + unit.get("active_after", [])} | {unit["mod_id"]}
    for compat in condition_units or []:
        for dep in compat["chain"]:
            if dep["mod_id"] not in active_ids:
                args += ["-p" if dep["patch"] else "-m", str(unit_context(dep, cache_dir))]
                active_ids.add(dep["mod_id"])
        if compat["mod_id"] not in active_ids:
            args += ["-p" if compat["patch"] else "-m", str(unit_context(compat, cache_dir))]
            active_ids.add(compat["mod_id"])
    return run_dir, args


def interpretation_key(raw_key: str, schema: int = SCHEMA) -> str:
    return sha1(raw_key, f"schema{schema}")


def raw_cache_key(unit: dict, binary: str, vanilla: str, cache_dir: Path,
                  vanilla_id: str, annomod_id: str, condition_units: list[dict] | None = None) -> str:
    _, args = annomod_command(unit, binary, vanilla, cache_dir, condition_units)
    active = [u["relpath"] for u in unit.get("chain", []) + unit.get("active_after", [])]
    compat = [u["relpath"] for u in (condition_units or [])]
    inputs = [unit.get("own_content_hash") or annomod_input_fingerprint(Path(unit["dir"]))]
    inputs += [u.get("own_content_hash") or annomod_input_fingerprint(Path(u["dir"]))
               for u in unit.get("chain", []) + unit.get("active_after", [])]
    inputs += [u.get("own_content_hash") or annomod_input_fingerprint(Path(u["dir"]))
               for compat_unit in (condition_units or [])
               for u in compat_unit.get("chain", []) + [compat_unit]]
    return sha1(vanilla_id, annomod_id, json.dumps(args, ensure_ascii=False),
                json.dumps(active), json.dumps(compat), *inputs)


def run_unit(unit: dict, binary: str, vanilla: str, timeout: int, cache_dir: Path = DEFAULT_CACHE,
             condition_units: list[dict] | None = None) -> dict:
    """Phase 1 for one unit: returns the cacheable payload."""
    base = {"schema": SCHEMA, "key": unit["key"], "relpath": unit["relpath"], "mod_id": unit["mod_id"],
            "version": unit["version"], "chain": [c["relpath"] for c in unit["chain"]]}
    if not unit["patch"]:
        extra = []
        asset_dir = Path(unit["dir"]) / "data/config/export/main/asset"
        if asset_dir.is_dir():
            extra = sorted(f for f in os.listdir(asset_dir) if f.lower().endswith(".xml"))[:8]
        return {**base, "status": "skipped_no_assets_xml",
                "detail": "no " + PATCH_REL + (" (other xml: " + ", ".join(extra) + ")" if extra else ""),
                "annomod_invoked": False, "secs": 0.0}
    run_dir = unit_context(unit, cache_dir)
    try:
        case_report = json.loads((run_dir / "_scan_case_report.json").read_text())
        base["missing_includes"] = case_report.get("missing_includes", [])
        base["metadata_normalized"] = case_report.get("metadata_normalized", False)
        if case_report.get("metadata_fallback"):
            base["metadata_fallback"] = {"used": True, "reason": unit.get("modinfo_error") or "metadata missing or unreadable",
                                      "mod_id": unit["mod_id"],
                                      "assumption": "scan assets under folder-name identity in case the loader treats malformed metadata as absent"}
    except (OSError, ValueError):
        base["missing_includes"] = []
    run_dir, args = annomod_command(unit, binary, vanilla, cache_dir, condition_units)
    t0 = time.time()
    try:
        p = subprocess.run(args, cwd=run_dir, capture_output=True, text=True, errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return {**base, "status": "annomod_error", "detail": f"timeout after {timeout}s",
                "annomod_invoked": True, "returncode": None, "raw_log_lines": [],
                "secs": round(time.time() - t0, 2)}
    secs = round(time.time() - t0, 2)
    out = p.stdout
    err = p.stderr
    pieces = out.split("##annodiff##")
    log_lines = [ln for ln in (pieces[0] + "\n" + err).splitlines() if LOG_LINE.match(ln)]
    normalize_log = lambda ln: re.sub(r"^\[\d{4}-\d\d-\d\d [^\]]*\] ", "", ln)
    errors = [normalize_log(ln) for ln in log_lines if LOG_LINE.match(ln).group(1) in ("error", "critical", "fatal")]
    loader_diagnostics = [e for e in errors if
                          'Type="add" with Path="//Assets"' in e or
                          "refusing to modify more than 5000 targets" in e]
    errors = [e for e in errors if e not in loader_diagnostics]
    unmatched_ops = [normalize_log(ln) for ln in log_lines if "No matching node" in ln]
    unmatched = len(unmatched_ops)
    other_warn = [normalize_log(ln) for ln in log_lines
                  if LOG_LINE.match(ln).group(1) == "warning" and "No matching node" not in ln]
    chain_names = {Path(d["dir"]).name for d in unit["chain"]} | {d["mod_id"] for d in unit["chain"]}
    own_names = {Path(unit["dir"]).name, unit["mod_id"]}
    own_errors, chain_errors = [], []
    for ln in errors:
        m = re.search(r"\[(?:error|critical|fatal)\] (?:annomod: )?([^:]+): ", ln)
        prefix = m.group(1).strip() if m else ""
        if prefix in chain_names and prefix not in own_names:
            chain_errors.append(ln[:200])
        else:
            own_errors.append(ln)
    if len(pieces) < 2 or p.returncode != 0:
        msg = (own_errors[0] if own_errors else (err.strip() or pieces[0].strip())[-300:])[:300]
        return {**base, "status": classify_failure(msg), "detail": f"rc={p.returncode}: {msg}",
                "annomod_invoked": True, "returncode": p.returncode, "raw_log_lines": log_lines,
                "secs": secs}
    if own_errors:
        # annomod exits 0 and still prints a diff when a patch file is broken: do not trust it
        msg = own_errors[0][:300]
        return {**base, "status": classify_failure(msg), "detail": f"logged error: {msg}",
                "annomod_invoked": True, "returncode": p.returncode, "raw_log_lines": log_lines, "secs": secs}
    after_cats, after_menu, after_counts = extract_menu_assets(pieces[1])
    before_cats, before_menu, _ = extract_menu_assets(pieces[2]) if len(pieces) > 2 else ({}, None, {})
    status = "applied_unmatched" if unmatched else "applied"
    return {**base, "status": status,
            "detail": "; ".join(filter(None, [f"{unmatched} unmatched op(s)" if unmatched else "",
                                               f"{len(loader_diagnostics)} loader-rejected operation(s)" if loader_diagnostics else ""])),
            "loader_diagnostics": loader_diagnostics,
            "annomod_invoked": True, "returncode": p.returncode, "raw_log_lines": log_lines,
            "unmatched": unmatched, "unmatched_ops": unmatched_ops, "other_warnings": len(other_warn),
            "other_warning_sample": [w[:200] for w in other_warn[:3]],
            "chain_errors": chain_errors[:3],
            "changed_assets": sum(after_counts.values()), "changed_by_template": after_counts,
            "after_categories": after_cats, "before_categories": before_cats,
            "after_menu": after_menu, "before_menu": before_menu, "secs": secs}


def cache_path(cache_dir: Path, unit: dict) -> Path:
    """Pre-layer cache path retained only to import earlier phase-one results."""
    return cache_dir / (unit["slug"] + "_" + sha1(unit["relpath"])[:10] + ".json")


def raw_cache_path(cache_dir: Path, key: str) -> Path:
    return cache_dir / "raw" / (key + ".json")


def phase1(unit: dict, binary: str, vanilla: str, cache_dir: Path, timeout: int, use_cache: bool,
           vanilla_id: str = "", annomod_id: str = "", condition_units: list[dict] | None = None) -> dict:
    if not unit["patch"]:
        return run_unit(unit, binary, vanilla, timeout, cache_dir, condition_units)
    if unit.get("static_nonmenu"):
        return {"schema": SCHEMA, "key": unit["key"], "relpath": unit["relpath"],
                "mod_id": unit["mod_id"], "version": unit["version"],
                "status": "skipped_static_nonmenu", "detail": unit["static_nonmenu"],
                "static_filter": unit["static_nonmenu"], "unmatched": 0, "unmatched_ops": [],
                "after_categories": {}, "after_menu": None, "cached": False, "secs": 0.0}
    raw_key = raw_cache_key(unit, binary, vanilla, cache_dir, vanilla_id, annomod_id, condition_units)
    path = raw_cache_path(cache_dir, raw_key)
    if use_cache and path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("raw_key") == raw_key:
                data["key"] = unit["key"]
                data["cached"] = True
                data["annomod_invoked"] = False
                return data
        except (OSError, ValueError):
            pass
    if use_cache and not condition_units:
        for candidate in (cache_path(cache_dir, unit), cache_dir / (unit["slug"] + ".json")):
            if not candidate.is_file():
                continue
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                schema = data.get("schema")
                if (data.get("relpath") == unit["relpath"] and
                        data.get("key") == unit.get("legacy_keys", {}).get(schema)):
                    data.update(raw_key=raw_key, key=unit["key"], cache_imported_from=schema,
                                cached=True, annomod_invoked=False)
                    write_json(path, data)
                    return data
            except (OSError, ValueError):
                pass
    data = run_unit(unit, binary, vanilla, timeout, cache_dir, condition_units)
    data.update(raw_key=raw_key, key=unit["key"])
    write_json(path, data)
    data["cached"] = False
    return data


# --------------------------------------------------------------------------- phase 2

def leaves_by_region(cats: dict[str, list[str]], menu: dict[str, dict], kind: str
                     ) -> dict[str, dict[str, set]]:
    """{region: {leaf_guid: {parent category guids}}} expanding BuildingList until no child is a category."""
    result: dict[str, dict[str, set]] = {}
    for region, roots in menu.items():
        leaves: dict[str, set] = {}
        visited: set[str] = set()
        stack = list(roots.get(kind, []))
        while stack:
            cat = stack.pop()
            if cat in visited or cat not in cats:
                continue
            visited.add(cat)
            for child in cats[cat]:
                if child in cats:
                    stack.append(child)
                else:
                    leaves.setdefault(child, set()).add(cat)
        result[region] = {"leaves": leaves, "categories": visited}
    return result


def merged_graph(vanilla: dict, overlays: list[dict]) -> tuple[dict[str, list[str]], dict[str, dict], dict[str, str]]:
    cats = {g: c["children"] for g, c in vanilla["categories"].items()}
    names = {g: c["name"] for g, c in vanilla["categories"].items()}
    menu = {k: {"build": list(v["build"]), "ornament": list(v["ornament"])} for k, v in vanilla["menu"].items()}
    for ov in overlays:
        for g, c in (ov.get("after_categories") or {}).items():
            cats[g] = c["children"]
            names[g] = c["name"]
        if ov.get("after_menu"):
            menu = {k: {"build": list(v["build"]), "ornament": list(v["ornament"])}
                    for k, v in ov["after_menu"].items()}
    return cats, menu, names


def phase2(unit: dict, payload: dict, vanilla: dict, by_rel: dict[str, dict]) -> dict:
    res = {
        "mod_id": unit["mod_id"], "version": unit["version"], "name": unit["name"], "relpath": unit["relpath"],
        "path": unit["dir"], "status": payload["status"], "detail": payload.get("detail", ""),
        "unmatched": payload.get("unmatched", 0), "other_warnings": payload.get("other_warnings", 0),
        "unmatched_ops": payload.get("unmatched_ops", []),
        "dependencies": [c["mod_id"] for c in unit["chain"]], "missing_dependencies": unit["missing"],
        "ambiguous_dependencies": unit["ambiguous_dependencies"], "modinfo_lenient": unit["modinfo_lenient"],
        "unit_key": unit["key"], "missing_includes": payload.get("missing_includes", []),
        "loader_diagnostics": payload.get("loader_diagnostics", []),
        "metadata_normalized": payload.get("metadata_normalized", False),
        "metadata_fallback": payload.get("metadata_fallback"),
        "static_filter": payload.get("static_filter"),
    }
    if payload["status"] not in ("applied", "applied_unmatched"):
        return res
    overlays = [by_rel[c["relpath"]] for c in unit["chain"]
                if c["relpath"] in by_rel and by_rel[c["relpath"]]["status"] in ("applied", "applied_unmatched")]
    res["chain_members_without_result"] = [
        c["mod_id"] for c in unit["chain"]
        if c["patch"] and (c["relpath"] not in by_rel
                           or by_rel[c["relpath"]]["status"] not in ("applied", "applied_unmatched"))]
    base_cats, base_menu, names = merged_graph(vanilla, overlays)
    after_cats = dict(base_cats)
    for g, c in (payload.get("after_categories") or {}).items():
        after_cats[g] = c["children"]
        names[g] = c["name"]
    after_menu = payload["after_menu"] if payload.get("after_menu") else base_menu
    res["changed_assets"] = payload.get("changed_assets", 0)
    res["changed_categories"] = len(payload.get("after_categories") or {})
    res["changes_menu_roots"] = bool(payload.get("after_menu"))
    out_regions: dict[str, dict] = {}
    out_orn: dict[str, dict] = {}
    for kind, sink in (("build", out_regions), ("ornament", out_orn)):
        before = leaves_by_region(base_cats, base_menu, kind)
        after = leaves_by_region(after_cats, after_menu, kind)
        for region in sorted(set(before) | set(after)):
            b = before.get(region, {"leaves": {}, "categories": set()})
            a = after.get(region, {"leaves": {}, "categories": set()})
            added = sorted(set(a["leaves"]) - set(b["leaves"]), key=int)
            removed = sorted(set(b["leaves"]) - set(a["leaves"]), key=int)
            moved = []
            for g in sorted(set(a["leaves"]) & set(b["leaves"]), key=int):
                if a["leaves"][g] != b["leaves"][g]:
                    moved.append({"guid": g, "parents_added": sorted(a["leaves"][g] - b["leaves"][g], key=int),
                                  "parents_removed": sorted(b["leaves"][g] - a["leaves"][g], key=int)})
            new_cats = sorted(a["categories"] - b["categories"], key=int)
            lost_cats = sorted(b["categories"] - a["categories"], key=int)
            if added or removed or moved or new_cats or lost_cats:
                sink[region] = {"added": added, "removed": removed, "moved": moved,
                                "categories_attached": new_cats, "categories_detached": lost_cats}
    res["regions"] = out_regions
    res["ornament_regions"] = out_orn
    # categories the mod defines that no region reaches (may be linked from another mod)
    reached = {c for r in out_regions.values() for c in r["categories_attached"]}
    reached |= {c for r in out_orn.values() for c in r["categories_attached"]}
    new_defs = [g for g in (payload.get("after_categories") or {}) if g not in base_cats]
    res["new_categories"] = [{"guid": g, "name": names.get(g, ""), "reached": g in reached,
                              "children": len(after_cats.get(g, []))} for g in sorted(new_defs, key=int)]
    return res


# --------------------------------------------------------------------------- report

def coverage_report(results: list[dict], no_unit: list[str], wall: float, cached: int, ran: int,
                    ident: dict, workers: int) -> str:
    counts = {s: 0 for s in STATUS_ORDER}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    lines = [
        "scan_annomod coverage report",
        f"annomod: {ident.get('version')}  binary sha256 {ident.get('binary_sha256', '')[:16]}",
        f"units: {len(results)}",
        "",
    ]
    for s in STATUS_ORDER:
        if counts.get(s):
            lines.append(f"  {s:32s} {counts[s]:5d}")
    lines.append(f"  {'TOTAL':32s} {sum(counts.values()):5d}")
    unm = sum(r.get("unmatched", 0) for r in results)
    lines.append(f"\nunmatched ModOp targets over all applied mods: {unm}")
    lines.append(f"library folders with no modinfo.json anywhere: {len(no_unit)}"
                 + (" (" + ", ".join(no_unit[:10]) + (" ..." if len(no_unit) > 10 else "") + ")" if no_unit else ""))
    for s in ("annomod_error", "skipped_invalid_xml", "skipped_missing_dependency", "skipped_invalid_modinfo"):
        rows = [r for r in results if r["status"] == s]
        if rows:
            lines.append(f"\n{s} ({len(rows)}):")
            for r in rows[:40]:
                lines.append(f"  {r['relpath']}  [{r['mod_id']}]  {r['detail'][:160]}")
            if len(rows) > 40:
                lines.append(f"  ... {len(rows) - 40} more (see summary.json)")
    return "\n".join(lines) + "\n"


def region_totals(results: list[dict]) -> dict:
    totals: dict[str, dict] = {}
    for kind in ("regions", "ornament_regions"):
        agg: dict[str, dict] = {}
        for r in results:
            for region, d in r.get(kind, {}).items():
                a = agg.setdefault(region, {"added": set(), "removed": set(), "moved": set(),
                                            "added_with_repeats": 0, "mods_adding": 0, "mods_touching": 0})
                a["added"] |= set(d["added"])
                a["removed"] |= set(d["removed"])
                a["moved"] |= {m["guid"] for m in d["moved"]}
                a["added_with_repeats"] += len(d["added"])
                a["mods_touching"] += 1
                if d["added"]:
                    a["mods_adding"] += 1
        totals[kind] = {k: {"distinct_added": len(v["added"]), "distinct_removed": len(v["removed"]),
                            "distinct_moved": len(v["moved"]), "added_with_repeats": v["added_with_repeats"],
                            "mods_adding": v["mods_adding"], "mods_touching": v["mods_touching"]}
                        for k, v in sorted(agg.items())}
    return totals


def menu_entry_sources(unit_dir: Path) -> dict[str, str]:
    """Map category Building references to the loaded XML file that contains them."""
    pending = menu_patch_roots(unit_dir)
    seen: set[Path] = set()
    sources: dict[str, str] = {}
    while pending:
        path = pending.pop(0).resolve()
        if path in seen:
            continue
        seen.add(path)
        try:
            root = ET.parse(path).getroot()
        except (OSError, ET.ParseError):
            continue
        for node in root.iter("Building"):
            guid = (node.text or "").strip()
            if guid.isdigit():
                sources.setdefault(guid, str(path))
        for node in root.iter("Include"):
            name = (node.get("File") or "").replace("\\", "/")
            if not name:
                continue
            include = (unit_dir / name.lstrip("/")) if name.startswith("/") else (path.parent / name)
            pending.append(include)
    return sources


def export_configs_mods(results: list[dict], out_dir: Path) -> None:
    """Write generator-compatible additive contributions with annomod provenance."""
    rows = [r for r in results if r["status"] in ("applied", "applied_unmatched")]
    used: set[str] = set()
    seen: dict[str, set[str]] = {}
    target = out_dir / "configs_mods"
    target.mkdir(parents=True, exist_ok=True)
    for r in rows:
        regions = {}
        for region, data in sorted(r.get("regions", {}).items()):
            new = sorted((set(data["added"]) | set(data.get("categories_attached", []))) - seen.setdefault(region, set()), key=int)
            if new:
                regions[region] = new
                seen[region].update(new)
        if not regions:
            continue
        entry_sources = r.get("entry_sources") or menu_entry_sources(Path(r["path"]))
        source = r["mod_id"]
        mod_id = re.sub(r"[^A-Za-z0-9_]+", "_", source.strip()).strip("_") or "mod"
        base, n = mod_id, 2
        while mod_id in used:
            mod_id = f"{base}_{n}"; n += 1
        used.add(mod_id)
        provenance = {}
        for values in regions.values():
            for guid in values:
                provenance[guid] = entry_sources.get(guid, str(Path(r["path"]) / PATCH_REL))
        write_json(target / (mod_id + ".json"), {
            "mod_id": mod_id, "source_name": source, "version": r["version"],
            "regions": regions, "provenance": dict(sorted(provenance.items(), key=lambda x: int(x[0]))),
        })


def export_combined(old_mods: list[dict], results: list[dict], out_dir: Path) -> dict:
    """Union old and new entries, retaining all uncertain items and categories."""
    items: dict[tuple[str, str], dict[str, set[str]]] = {}
    for mod in old_mods:
        for region, guids in mod.get("regions", {}).items():
            for guid in guids:
                guid = str(guid)
                entry = items.setdefault((region, guid), {"old": set(), "new": set()})
                entry["old"].add(str(mod.get("provenance", {}).get(guid) or mod.get("source_name") or mod["mod_id"]))
    for result in results:
        if result.get("status") not in ("applied", "applied_unmatched"):
            continue
        for region, data in result.get("regions", {}).items():
            for guid in set(data.get("added", [])) | set(data.get("categories_attached", [])):
                entry = items.setdefault((region, str(guid)), {"old": set(), "new": set()})
                entry["new"].add(str(Path(result["path"]) / PATCH_REL))
    regions: dict[str, list[str]] = {}
    provenance: dict[str, dict] = {}
    counts = {"both": 0, "old_only": 0, "new_only": 0}
    for (region, guid), entry in sorted(items.items(), key=lambda row: (row[0][0], int(row[0][1]))):
        kind = "both" if entry["old"] and entry["new"] else "old_only" if entry["old"] else "new_only"
        counts[kind] += 1
        regions.setdefault(region, []).append(guid)
        provenance.setdefault(guid, {})[region] = {"classification": kind, "old_sources": sorted(entry["old"]), "new_sources": sorted(entry["new"])}
    target = out_dir / "configs_mods_combined"
    write_json(target / "combined_scan.json", {"mod_id": "combined_scan", "source_name": "old and annomod scanner union", "version": "1",
        "regions": regions, "provenance": {g: json.dumps(p, sort_keys=True, ensure_ascii=False) for g, p in provenance.items()}})
    write_json(out_dir / "combined_provenance.json", {"counts": counts, "items": provenance})
    write_json(out_dir / "combined_drops.json", {"drops": [], "reason": "No items were removed; uncertain items and categories are retained."})
    return counts


def classify_old_only(old_file: Path, results: list[dict], library: Path, out_file: Path,
                      payloads: dict[str, dict] | None = None) -> dict:
    """Attribute old non-vanilla menu candidates absent from the annomod contribution union."""
    if not old_file.is_file():
        return {"error": f"old scanner output missing: {old_file}"}
    old = json.loads(old_file.read_text(encoding="utf-8"))
    vanilla = json.loads((DEFAULT_CACHE / "_vanilla_menu_graph.json").read_text(encoding="utf-8"))
    by_path = {r["relpath"]: r for r in results}
    region_new: dict[str, set[str]] = {}
    for r in results:
        if r["status"] not in ("applied", "applied_unmatched"):
            continue
        for region, data in r.get("regions", {}).items():
            region_new.setdefault(region, set()).update(data["added"])
            region_new[region].update(data.get("categories_attached", []))
            region_new[region].update(m["guid"] for m in data["moved"])
    details = [d for d in old.get("details", [])
               if d.get("owner_kind") == "region" and not d.get("ornament") and str(d.get("guid", "")).isdigit()]
    groups: dict[tuple[str, str], list[dict]] = {}
    for d in details:
        groups.setdefault((d["owner"], d["guid"]), []).append(d)
    classifications = {k: [] for k in ("a_modop_not_applied", "b_skipped_or_error", "c_scanner_miss", "d_not_build_leaf", "unexplained")}
    cache_payloads: dict[str, dict] = {}
    def payload_for(relpath: str) -> dict:
        if relpath not in cache_payloads:
            if payloads and relpath in payloads:
                cache_payloads[relpath] = payloads[relpath]
            else:
                cache_payloads[relpath] = json.loads(cache_path(DEFAULT_CACHE, {
                    "slug": slug(relpath), "relpath": relpath}).read_text(encoding="utf-8"))
        return cache_payloads[relpath]
    vanilla_leaves = leaves_by_region(
        {g: c["children"] for g, c in vanilla["categories"].items()}, vanilla["menu"], "build")
    candidates: set[tuple[str, str]] = set()
    for region, data in old.get("regions", {}).items():
        old_items = set(map(str, data.get("menu_items", [])))
        old_items -= set(map(str, data.get("from_preset", [])))
        old_items -= set(vanilla_leaves.get(region, {}).get("leaves", {}))
        candidates.update((region, guid) for guid in old_items)
    for region, guid in sorted(candidates):
        if guid in region_new.get(region, set()):
            continue
        entries = groups.get((region, guid), [])
        entry = entries[0] if entries else {}
        source_path = Path(entry.get("source_file", ""))
        try:
            rel = source_path.resolve().relative_to(library.resolve())
            candidates = [r for path, r in by_path.items() if str(rel).startswith(path + "/") or str(rel) == path]
            source = max(candidates, key=lambda r: len(r["relpath"])) if candidates else None
        except (OSError, ValueError):
            source = None
        if source is None:
            label = "unexplained"; reason = "source file has no discovered mod unit; establish installation root and rerun annomod"
        elif source["status"] not in ("applied", "applied_unmatched"):
            label = "b_skipped_or_error"; reason = source["status"] + ": " + source.get("detail", "")
        else:
            payload = payload_for(source["relpath"])
            if guid in vanilla["categories"] or guid in (payload.get("after_categories") or {}):
                label = "d_not_build_leaf"; reason = "GUID is a category, not a menu leaf"
            else:
                chain = [payload_for(rel) for rel in payload.get("chain", [])]
                overlays = [p for p in chain if p.get("status") in ("applied", "applied_unmatched")]
                base_cats, base_menu, _ = merged_graph(vanilla, overlays)
                after_cats = dict(base_cats)
                after_cats.update({g: c["children"] for g, c in (payload.get("after_categories") or {}).items()})
                after_menu = payload.get("after_menu") or base_menu
                before_leaves = leaves_by_region(base_cats, base_menu, "build").get(region, {}).get("leaves", {})
                after_leaves = leaves_by_region(after_cats, after_menu, "build").get(region, {}).get("leaves", {})
                if guid in after_leaves and guid not in before_leaves:
                    label = "c_scanner_miss"; reason = "annomod after-state has a new region leaf omitted from scanner diff"
                elif guid in {child for c in after_cats.values() for child in c}:
                    label = "unexplained"; reason = "category child does not reach this region as a new leaf; inspect source operation and raw diff in the intended active-mod context"
                else:
                    label = "unexplained"; reason = "not present in annomod's resulting menu graph; inspect source operation, conditions and raw diff in the intended active-mod context"
        classifications[label].append({"region": region, "guid": guid, "source_mod": entry.get("source_mod"),
                                       "source_file": entry.get("source_file"), "reason": reason})
    report = {"method": "old menu_items minus vanilla build leaves and curated presets; absent from annomod additions/moves",
              "old_only_total": sum(len(v) for v in classifications.values()),
              "counts": {k: len(v) for k, v in classifications.items()}, "items": classifications,
              "unexplained": len(classifications["unexplained"])}
    write_json(out_file, report)
    return report


# --------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--library", default=str(DEFAULT_LIBRARY))
    ap.add_argument("--annomod", default=str(DEFAULT_ANNOMOD))
    ap.add_argument("--vanilla", default=str(DEFAULT_VANILLA))
    ap.add_argument("--cache-dir", default=str(DEFAULT_CACHE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--workers", type=int, default=4, help="parallel annomod processes (maximum 4)")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per annomod run")
    ap.add_argument("--no-cache", action="store_true", help="ignore cached results (still writes them)")
    ap.add_argument("--only", help="only units whose relpath or ModID contains this text (dependencies still run)")
    ap.add_argument("--unit", action="append", default=[], help="exact unit relpath to scan; may be repeated (dependencies still run)")
    ap.add_argument("--changed-since", type=Path, help="scan changed manifest units, their dependents, and compat scenarios")
    ap.add_argument("--limit", type=int, help="only the first N units (testing)")
    args = ap.parse_args(argv)
    if not 1 <= args.workers <= 4:
        ap.error("--workers must be between 1 and 4")

    t_start = time.time()
    library = Path(args.library)
    cache_dir = Path(args.cache_dir)
    out_dir = Path(args.out)
    vanilla = Path(args.vanilla)
    vanilla_assets = vanilla / PATCH_REL
    binary = Path(args.annomod)
    if not binary.exists():
        print(f"annomod not found: {binary}", file=sys.stderr)
        return 2

    ident = annomod_identity(binary, cache_dir)
    annomod_id = ident["version"] + "|" + ident["binary_sha256"]
    version_txt = vanilla / "VERSION.txt"
    vanilla_version = version_txt.read_text(errors="replace") if version_txt.is_file() else ""
    legacy_vanilla_id = sha1(vanilla_version, str(vanilla_assets.stat().st_size))
    vanilla_id = sha1(vanilla_version, file_sha256(vanilla_assets))

    units, no_unit = discover_units(library)
    resolve_dependencies(units)
    template_index = build_template_index(vanilla_assets, library)
    static_candidates = {u["relpath"]: reason for u in units if u["patch"]
                         if (reason := static_menu_filter(u, template_index))}
    installed_by_id: dict[str, list[dict]] = {}
    menu_context_by_top: dict[str, list[dict]] = {}
    for candidate in units:
        installed_by_id.setdefault(candidate["mod_id"], []).append(candidate)
        if "[component]" in candidate["relpath"].casefold() and has_menu_edits(candidate):
            menu_context_by_top.setdefault(candidate["top_folder"], []).append(candidate)
    unit_by_rel = {unit["relpath"]: unit for unit in units}
    menu_target_providers, menu_target_refs = menu_target_provider_index(units)
    condition_inventory = []
    for u in units:
        referenced = condition_mod_ids(Path(u["dir"]))
        already_active = {u["mod_id"]} | {c["mod_id"] for c in u["chain"] + u["active_after"]}
        compat_units = []
        for mid in sorted(referenced - already_active):
            for compat in latest_mod_copies(installed_by_id.get(mid, [])):
                compat["menu_context_units"] = [peer for peer in menu_context_by_top.get(compat["top_folder"], [])
                                                if peer["relpath"] != compat["relpath"]]
                compat_units.append(compat)
        u["condition_units"] = compat_units
        target_relpaths = set()
        refs = menu_target_refs.get(u["relpath"], {"categories": set(), "buildings": set()})
        for guid in refs["categories"] | refs["buildings"]:
            target_relpaths.update(menu_target_providers.get(guid, set()))
        target_by_id: dict[str, list[dict]] = {}
        for relpath in sorted(target_relpaths):
            provider = unit_by_rel.get(relpath)
            if provider and provider["mod_id"] not in already_active and provider["relpath"] != u["relpath"]:
                target_by_id.setdefault(provider["mod_id"], []).append(provider)
        target_units = []
        for mid in sorted(target_by_id):
            for provider in latest_mod_copies(target_by_id[mid]):
                provider["menu_context_units"] = [peer for peer in menu_context_by_top.get(provider["top_folder"], [])
                                                   if peer["relpath"] != provider["relpath"]]
                target_units.append(provider)
        u["target_units"] = target_units
        u["unresolved_condition_modids"] = sorted(mid for mid in referenced if mid not in installed_by_id)
        if referenced or target_units:
            active_contexts = compat_units + target_units
            condition_inventory.append({"relpath": u["relpath"], "mod_id": u["mod_id"],
                                        "active_modids": [c["mod_id"] for c in active_contexts],
                                        "active_relpaths": [c["relpath"] for c in active_contexts],
                                        "unresolved_modids": u["unresolved_condition_modids"]})
    write_json(out_dir / "condition_inventory.json", {"units": condition_inventory,
                                                        "unit_count": len(condition_inventory),
                                                        "active_pair_count": sum(len(x["active_modids"]) for x in condition_inventory),
                                                        "unresolved_reference_count": sum(len(x["unresolved_modids"]) for x in condition_inventory)})
    write_json(out_dir / "no_unit_inventory.json", no_unit_inventory(library, no_unit))
    unit_keys(units, vanilla_id, annomod_id, legacy_vanilla_id)
    static_skips = []
    baseline = DEFAULT_OUT / "final_v14_run1" / "per_mod"
    for u in units:
        reason = static_candidates.get(u["relpath"])
        approved = bool(reason and static_prefilter_approved(u, baseline))
        u["static_nonmenu"] = reason if approved else None
        if reason:
            static_skips.append({"relpath": u["relpath"], "mod_id": u["mod_id"], "reason": reason,
                                 "applied": approved})
    write_json(out_dir / "static_prefilter.json", {
        "candidate_count": len(static_candidates), "skipped_count": sum(row["applied"] for row in static_skips),
        "units": static_skips})
    by_rel = {u["relpath"]: u for u in units}

    if sum(bool(x) for x in (args.only, args.unit, args.changed_since)) > 1:
        ap.error("--only, --unit and --changed-since cannot be combined")
    selected = units
    changed_folders: set[str] = set()
    if args.unit:
        try:
            selected = exact_units(units, args.unit)
        except ValueError as exc:
            ap.error(str(exc))
    elif args.only:
        needle = args.only.lower()
        wanted = {u["relpath"] for u in units if needle in u["relpath"].lower() or needle in u["mod_id"].lower()}
        selected = [u for u in units if u["relpath"] in wanted]
    elif args.changed_since:
        try:
            selected, changed_folders = changed_since_selection(units, load_manifest(library), args.changed_since)
        except (OSError, ValueError, TypeError) as exc:
            ap.error(f"cannot compare changed-since snapshot: {exc}")
    if args.limit:
        selected = selected[: args.limit]
    # chain members must have a phase 1 result too, so phase 2 can overlay their menu changes
    need = {u["relpath"]: u for u in selected}
    for u in list(need.values()):
        for c in u["chain"]:
            need.setdefault(c["relpath"], c)
    work = list(need.values())
    write_json(out_dir / "incremental_selection.json", {
        "changed_folders": sorted(changed_folders), "selected_units": sorted(u["relpath"] for u in selected),
        "phase1_units_including_dependencies": sorted(u["relpath"] for u in work),
        "conditional_scenarios": sum(len(condition_scenarios(u)) for u in selected if not u.get("static_nonmenu")),
    })

    print(f"[scan_annomod] {len(units)} units found, {len(work)} to process, {args.workers} workers, "
          f"annomod {ident['version'].splitlines()[0] if ident['version'] else '?'}", file=sys.stderr)

    # biggest assets.xml first so the long jobs do not end up last
    def weight(u):
        try:
            return -(Path(u["dir"]) / u["patch"]).stat().st_size if u["patch"] else 0
        except OSError:
            return 0

    work.sort(key=weight)
    payloads: dict[str, dict] = {}
    done = 0
    with cf.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(phase1, u, str(binary), str(vanilla), cache_dir, args.timeout,
                            not args.no_cache, vanilla_id, annomod_id): u for u in work}
        for fut in cf.as_completed(futs):
            u = futs[fut]
            try:
                payloads[u["relpath"]] = fut.result()
            except Exception as exc:  # noqa: BLE001
                payloads[u["relpath"]] = {"schema": SCHEMA, "key": u["key"], "relpath": u["relpath"],
                                          "mod_id": u["mod_id"], "version": u["version"],
                                          "status": "annomod_error", "detail": f"scanner exception: {exc}",
                                          "secs": 0.0, "cached": False, "chain": []}
            done += 1
            if done % 50 == 0:
                print(f"[scan_annomod] {done}/{len(work)}  {time.time() - t_start:.0f}s", file=sys.stderr)

    graph = build_vanilla_graph(vanilla_assets, cache_dir / "_vanilla_menu_graph.json", vanilla_id)

    results = []
    for u in sorted(selected, key=lambda x: x["relpath"]):
        results.append(phase2(u, payloads[u["relpath"]], graph, payloads))
    conditional_work = sorted((scenario for u in selected if not u.get("static_nonmenu")
                               for scenario in condition_scenarios(u)),
            key=lambda s: (s["unit"]["relpath"], s["compat"]["mod_id"], s["compat"]["relpath"],
                           tuple(x["relpath"] for x in s["active_units"])))
    conditional_cached = conditional_ran = 0
    if conditional_work:
        print(f"[scan_annomod] {len(conditional_work)} isolated conditional configurations", file=sys.stderr)
        by_result = {r["relpath"]: r for r in results}
        with cf.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futs = {pool.submit(conditional_phase1, s, str(binary), str(vanilla), cache_dir,
                                args.timeout, not args.no_cache, vanilla_id, annomod_id): s
                    for s in conditional_work}
            for fut in cf.as_completed(futs):
                scenario_spec = futs[fut]
                u, compat = scenario_spec["unit"], scenario_spec["compat"]
                payload = fut.result()
                conditional_cached += bool(payload.get("cached"))
                conditional_ran += bool(payload.get("annomod_invoked"))
                scenario = phase2(u, payload, graph, payloads)
                record = {"active_modids": [x["mod_id"] for x in scenario_spec["active_units"]],
                          "active_relpaths": [x["relpath"] for x in scenario_spec["active_units"]],
                          "status": scenario["status"],
                          "unmatched": scenario.get("unmatched", 0),
                          "unmatched_ops": scenario.get("unmatched_ops", []),
                          "regions": scenario.get("regions", {}),
                          "ornament_regions": scenario.get("ornament_regions", {})}
                result = by_result[u["relpath"]]
                result.setdefault("conditional_scenarios", []).append(record)
                if scenario["status"] not in ("applied", "applied_unmatched"):
                    continue
                merge_conditional_deltas(result, scenario)
    sort_conditional_scenarios(results)
    union_result = cross_mod_menu_union(results, payloads, graph, library)
    report_results = results + ([union_result] if union_result else [])
    # chain overlays need chain payloads only; re-run phase2 above already used them via `payloads`

    wall = time.time() - t_start
    cached = sum(bool(payloads[u["relpath"]].get("cached")) for u in work) + conditional_cached
    ran = sum(bool(payloads[u["relpath"]].get("annomod_invoked")) for u in work) + conditional_ran

    per_mod = out_dir / "per_mod"
    per_mod.mkdir(parents=True, exist_ok=True)
    keep = set()
    for r in results:
        fname = slug(r["relpath"]) + "_" + sha1(r["relpath"])[:10] + ".json"
        keep.add(fname)
        write_json(per_mod / fname, r)
    totals = region_totals(report_results)
    summary = {
        "schema": SCHEMA, "scanner_sha256": file_sha256(Path(__file__)), "annomod": ident, "vanilla_id": vanilla_id, "library": str(library),
        "units": len(results),
        "status_counts": {s: sum(1 for r in results if r["status"] == s) for s in STATUS_ORDER},
        "unmatched_total": sum(r.get("unmatched", 0) for r in results),
        "annomod_processes": {"base": sum(bool(payloads[u["relpath"]].get("annomod_invoked")) for u in work),
                              "conditional": conditional_ran, "cached_raw_results": cached},
        "cross_mod_union": ({"added": sum(len(d["added"]) for d in union_result["regions"].values()),
                             "categories_attached": sum(len(d["categories_attached"]) for d in union_result["regions"].values())}
                            if union_result else {"added": 0, "categories_attached": 0}),
        "folders_without_modinfo": no_unit,
        "region_totals": totals,
        "mods": [{k: r.get(k) for k in ("relpath", "mod_id", "version", "status", "detail", "unmatched",
                                         "dependencies")} for r in results],
    }
    write_json(out_dir / "summary.json", summary)
    report = coverage_report(results, no_unit, wall, cached, ran, ident, args.workers)
    (out_dir / "coverage.txt").write_text(report, encoding="utf-8")
    export_configs_mods(report_results, out_dir)
    classify_old_only(ANNO_ROOT / "Scratch" / "sbr_scanner_design_2026_12_11" / "scan_py_output.json",
                      report_results, library, out_dir / "old_only_classification.json", payloads)
    if union_result:
        write_json(out_dir / "cross_mod_menu_union.json", union_result)
    print(f"[scan_annomod] wall={wall:.1f}s ran={ran} cached={cached} workers={args.workers}", file=sys.stderr)
    print(report)
    print("region totals (build menu):")
    for k, v in totals["regions"].items():
        print(f"  {k:10s} distinct_added={v['distinct_added']:5d} removed={v['distinct_removed']:4d} "
              f"moved={v['distinct_moved']:4d} mods_adding={v['mods_adding']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
