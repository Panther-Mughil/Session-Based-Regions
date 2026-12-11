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
import time
import xml.etree.ElementTree as ET
from pathlib import Path

SCHEMA = 1  # bump when the cached phase 1 payload changes shape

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
    "skipped_dependency_cycle",
    "skipped_no_assets_xml",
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
    return tuple(int(x) for x in re.findall(r"\d+", str(v))) or (0,)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def read_json_lenient(path: Path):
    """(data, lenient_flag).  Raises ValueError when it cannot be read at all."""
    raw = path.read_bytes().decode("utf-8-sig", "replace")
    try:
        return json.loads(raw), False
    except ValueError:
        pass
    fixed = re.sub(r",(\s*[}\]])", r"\1", raw)
    try:
        return json.loads(fixed, strict=False), True
    except ValueError as exc:
        raise ValueError(str(exc))


# --------------------------------------------------------------------------- annomod identity

def annomod_identity(binary: Path) -> dict:
    """Version text plus the sha256 of the real vendored binary behind the wrapper."""
    ident = {"wrapper": str(binary)}
    try:
        p = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=60)
        ident["version"] = (p.stdout + p.stderr).strip()
    except Exception as exc:  # noqa: BLE001
        ident["version"] = f"unavailable: {exc}"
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
            return None
        if part.lower() not in names:
            return None
        parts.append(names[part.lower()])
        cur = cur / names[part.lower()]
    return "/".join(parts) if cur.is_file() else None


def discover_units(library: Path) -> tuple[list[dict], list[str]]:
    manifest = load_manifest(library)
    units: list[dict] = []
    seen_top: set[str] = set()
    for top in sorted(os.listdir(library)):
        if top in SKIP_DIRS or top.startswith(".") or not (library / top).is_dir():
            continue
        seen_top.add(top)
        for root, dirs, files in os.walk(library / top):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            info_name = next((f for f in files if f.lower() == "modinfo.json"), None)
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
    no_unit = sorted(
        t for t in seen_top if not any(u["top_folder"] == t for u in units)
    )
    return units, no_unit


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


def resolve_dependencies(units: list[dict]) -> None:
    """Fill unit['chain'] (dependency-first order, deduplicated), ['missing'], ['cycle'], ['ambiguous']."""
    by_id: dict[str, list[dict]] = {}
    for u in units:
        if u["modinfo_error"] is None:
            by_id.setdefault(u["mod_id"], []).append(u)
    lower: dict[str, str] = {}
    for k in by_id:
        lower.setdefault(k.lower(), k)

    def pick(dep_id: str, dependent: dict) -> dict | None:
        """Several folders ship a copy of the same ModID.  Prefer a copy inside the dependent's own
        top folder (a pack's bundled copy), then the highest version, then the shortest path."""
        key = dep_id if dep_id in by_id else lower.get(dep_id.lower())
        if key is None:
            return None
        cands = [c for c in by_id[key] if c["relpath"] != dependent["relpath"]]
        if not cands:
            return None
        cands.sort(key=lambda c: (c["top_folder"] != dependent["top_folder"],
                                  tuple(-x for x in version_tuple(c["version"])), len(c["relpath"])))
        return cands[0]

    for u in units:
        chain: list[dict] = []
        missing: list[str] = []
        ambiguous: list[str] = []
        state: dict[str, int] = {}
        cycle = False

        def visit(unit: dict, stack: tuple) -> None:
            nonlocal cycle
            for dep_id in unit["deps"]:
                dep = pick(dep_id, unit)
                if dep is None:
                    if dep_id not in missing:
                        missing.append(dep_id)
                    continue
                if len(by_id[dep["mod_id"]]) > 1 and dep["mod_id"] not in ambiguous:
                    ambiguous.append(dep["mod_id"])
                if dep["relpath"] in stack or dep["relpath"] == u["relpath"]:
                    cycle = True
                    continue
                if state.get(dep["relpath"]) == 2:
                    continue
                state[dep["relpath"]] = 1
                visit(dep, stack + (dep["relpath"],))
                state[dep["relpath"]] = 2
                chain.append(dep)

        visit(u, (u["relpath"],))
        u["chain"] = chain
        u["missing"] = missing
        u["cycle"] = cycle
        u["ambiguous_dependencies"] = ambiguous


def unit_keys(units: list[dict], vanilla_id: str, annomod_id: str) -> None:
    """Cache key per unit: own identity + each chain member's own identity + vanilla + annomod."""
    for u in units:
        if u["manifest"]:
            own = f"manifest:{u['manifest']['md5']}:{u['manifest']['version']}:{u['relpath']}"
        else:
            own = f"files:{u['relpath']}:{fingerprint_files(Path(u['dir']))}"
        u["own_key"] = sha1(own, u["version"])
    for u in units:
        parts = [u["own_key"]]
        parts += [c["own_key"] for c in u.get("chain", [])]
        parts += ["missing:" + m for m in u.get("missing", [])]
        parts += [vanilla_id, annomod_id, f"schema{SCHEMA}"]
        u["key"] = sha1(*parts)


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


def run_unit(unit: dict, binary: str, vanilla: str, timeout: int) -> dict:
    """Phase 1 for one unit: returns the cacheable payload."""
    base = {"schema": SCHEMA, "key": unit["key"], "relpath": unit["relpath"], "mod_id": unit["mod_id"],
            "version": unit["version"], "chain": [c["relpath"] for c in unit["chain"]]}
    if unit["modinfo_error"]:
        return {**base, "status": "skipped_invalid_modinfo", "detail": unit["modinfo_error"], "secs": 0.0}
    if unit["cycle"]:
        return {**base, "status": "skipped_dependency_cycle", "detail": "dependency cycle", "secs": 0.0}
    if unit["missing"]:
        return {**base, "status": "skipped_missing_dependency",
                "detail": "missing: " + ", ".join(unit["missing"]), "secs": 0.0}
    if not unit["patch"]:
        extra = []
        asset_dir = Path(unit["dir"]) / "data/config/export/main/asset"
        if asset_dir.is_dir():
            extra = sorted(f for f in os.listdir(asset_dir) if f.lower().endswith(".xml"))[:8]
        return {**base, "status": "skipped_no_assets_xml",
                "detail": "no " + PATCH_REL + (" (other xml: " + ", ".join(extra) + ")" if extra else ""),
                "secs": 0.0}
    args = ["nice", "-n", "19", binary, "diff", "1800", PATCH_REL, unit["patch"], "--rda", vanilla]
    # annomod wants target first (vanilla path), then the mod's patch path
    for dep in unit["chain"]:
        if dep["patch"]:  # a -p folder without assets.xml makes annomod log a parse error
            args += ["-p", dep["dir"]]
    t0 = time.time()
    try:
        p = subprocess.run(args, cwd=unit["dir"], capture_output=True, text=True, errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return {**base, "status": "annomod_error", "detail": f"timeout after {timeout}s",
                "secs": round(time.time() - t0, 2)}
    secs = round(time.time() - t0, 2)
    out = p.stdout
    err = p.stderr
    pieces = out.split("##annodiff##")
    log_lines = [ln for ln in (pieces[0] + "\n" + err).splitlines() if LOG_LINE.match(ln)]
    errors = [ln for ln in log_lines if LOG_LINE.match(ln).group(1) in ("error", "critical", "fatal")]
    unmatched = sum(1 for ln in log_lines if "No matching node" in ln)
    other_warn = [ln for ln in log_lines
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
                "secs": secs}
    if own_errors:
        # annomod exits 0 and still prints a diff when a patch file is broken: do not trust it
        msg = own_errors[0][:300]
        return {**base, "status": classify_failure(msg), "detail": f"logged error: {msg}", "secs": secs}
    after_cats, after_menu, after_counts = extract_menu_assets(pieces[1])
    before_cats, before_menu, _ = extract_menu_assets(pieces[2]) if len(pieces) > 2 else ({}, None, {})
    status = "applied_unmatched" if unmatched else "applied"
    return {**base, "status": status, "detail": f"{unmatched} unmatched op(s)" if unmatched else "",
            "unmatched": unmatched, "other_warnings": len(other_warn),
            "other_warning_sample": [w[:200] for w in other_warn[:3]],
            "chain_errors": chain_errors[:3],
            "changed_assets": sum(after_counts.values()), "changed_by_template": after_counts,
            "after_categories": after_cats, "before_categories": before_cats,
            "after_menu": after_menu, "before_menu": before_menu, "secs": secs}


def cache_path(cache_dir: Path, unit: dict) -> Path:
    return cache_dir / (unit["slug"] + "_" + sha1(unit["relpath"])[:10] + ".json")


def phase1(unit: dict, binary: str, vanilla: str, cache_dir: Path, timeout: int, use_cache: bool) -> dict:
    path = cache_path(cache_dir, unit)
    if use_cache:
        legacy = cache_dir / (unit["slug"] + ".json")
        for candidate in (path, legacy):
            if not candidate.is_file():
                continue
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if data.get("relpath") == unit["relpath"] and data.get("key") == unit["key"]:
                    data["cached"] = True
                    if candidate != path:
                        write_json(path, data)
                    return data
            except (OSError, ValueError):
                pass
    data = run_unit(unit, binary, vanilla, timeout)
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
        "dependencies": [c["mod_id"] for c in unit["chain"]], "missing_dependencies": unit["missing"],
        "ambiguous_dependencies": unit["ambiguous_dependencies"], "modinfo_lenient": unit["modinfo_lenient"],
        "annomod_secs": payload.get("secs", 0.0), "cached": payload.get("cached", False),
        "unit_key": unit["key"],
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
        f"units: {len(results)}   workers: {workers}   ran annomod: {ran}   from cache: {cached}",
        f"total wall time: {wall:.1f} s",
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
    for s in ("annomod_error", "skipped_invalid_xml", "skipped_missing_dependency", "skipped_invalid_modinfo",
              "skipped_dependency_cycle"):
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


# --------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--library", default=str(DEFAULT_LIBRARY))
    ap.add_argument("--annomod", default=str(DEFAULT_ANNOMOD))
    ap.add_argument("--vanilla", default=str(DEFAULT_VANILLA))
    ap.add_argument("--cache-dir", default=str(DEFAULT_CACHE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--workers", type=int, default=4, help="parallel annomod processes (maximum 6)")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per annomod run")
    ap.add_argument("--no-cache", action="store_true", help="ignore cached results (still writes them)")
    ap.add_argument("--only", help="only units whose relpath or ModID contains this text (dependencies still run)")
    ap.add_argument("--limit", type=int, help="only the first N units (testing)")
    args = ap.parse_args(argv)
    if not 1 <= args.workers <= 6:
        ap.error("--workers must be between 1 and 6")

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

    ident = annomod_identity(binary)
    annomod_id = ident["version"] + "|" + ident["binary_sha256"]
    version_txt = vanilla / "VERSION.txt"
    vanilla_id = sha1(version_txt.read_text(errors="replace") if version_txt.is_file() else "",
                      str(vanilla_assets.stat().st_size))

    units, no_unit = discover_units(library)
    resolve_dependencies(units)
    unit_keys(units, vanilla_id, annomod_id)
    by_rel = {u["relpath"]: u for u in units}

    selected = units
    if args.only:
        needle = args.only.lower()
        wanted = {u["relpath"] for u in units if needle in u["relpath"].lower() or needle in u["mod_id"].lower()}
        selected = [u for u in units if u["relpath"] in wanted]
    if args.limit:
        selected = selected[: args.limit]
    # chain members must have a phase 1 result too, so phase 2 can overlay their menu changes
    need = {u["relpath"]: u for u in selected}
    for u in list(need.values()):
        for c in u["chain"]:
            need.setdefault(c["relpath"], c)
    work = list(need.values())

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
                            not args.no_cache): u for u in work}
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
    # chain overlays need chain payloads only; re-run phase2 above already used them via `payloads`

    wall = time.time() - t_start
    cached = sum(1 for u in work if payloads[u["relpath"]].get("cached"))
    ran = len(work) - cached

    per_mod = out_dir / "per_mod"
    per_mod.mkdir(parents=True, exist_ok=True)
    keep = set()
    for r in results:
        fname = slug(r["relpath"]) + ".json"
        keep.add(fname)
        write_json(per_mod / fname, r)
    totals = region_totals(results)
    summary = {
        "schema": SCHEMA, "annomod": ident, "vanilla_id": vanilla_id, "library": str(library),
        "units": len(results), "workers": args.workers, "ran_annomod": ran, "from_cache": cached,
        "wall_seconds": round(wall, 1),
        "status_counts": {s: sum(1 for r in results if r["status"] == s) for s in STATUS_ORDER},
        "unmatched_total": sum(r.get("unmatched", 0) for r in results),
        "folders_without_modinfo": no_unit,
        "region_totals": totals,
        "mods": [{k: r.get(k) for k in ("relpath", "mod_id", "version", "status", "detail", "unmatched",
                                         "annomod_secs", "cached", "dependencies")} for r in results],
    }
    write_json(out_dir / "summary.json", summary)
    report = coverage_report(results, no_unit, wall, cached, ran, ident, args.workers)
    (out_dir / "coverage.txt").write_text(report, encoding="utf-8")
    print(report)
    print("region totals (build menu):")
    for k, v in totals["regions"].items():
        print(f"  {k:10s} distinct_added={v['distinct_added']:5d} removed={v['distinct_removed']:4d} "
              f"moved={v['distinct_moved']:4d} mods_adding={v['mods_adding']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
