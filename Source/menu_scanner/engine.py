from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
import weakref
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

from xml.etree import ElementTree as ET

SRC = Path(__file__).resolve().parents[1]
ROOT = SRC.parents[2]
LIBRARY = ROOT / "Mod-Library"
VANILLA = ROOT / "Extracted/vanilla/data/config/export/main/asset/assets.xml"
OUT = SRC / "menu_scanner_out"
CACHE = OUT / "cache"
MENU_GUID = "25000035"
PATCH_REL = "data/config/export/main/asset/assets.xml"
SKIP_DIRS = {"_archives", "_untrusted", ".git", "__pycache__", "node_modules"}
ASSET_PATH = re.compile(r"(?:^|/)data/config/export/main/asset/assets\.xml$", re.I)
XML_MENU_SCAN_MARKERS = (b"include", b"modop", b"constructioncategory", b"constructionmenu",
                         b"regionmenu", b"buildinglist", b"ornamentsmode", b"baseassetguid")


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def json_write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def xml_fragment(node) -> str:
    """Serialize one XML element without its sibling text tail."""
    tail = node.tail
    node.tail = None
    try:
        return ET.tostring(node, encoding="unicode")
    finally:
        node.tail = tail


def same_cached_extraction(left, right):
    """True only when a changed source hash yields the same loader input record."""
    if left is None or right is None:
        return False
    keys = ("files", "unresolved", "metadata_updates", "operations")
    return all(left.get(key) == right.get(key) for key in keys)


@lru_cache(maxsize=4096)
def local(tag: str) -> str:
    # XML parsers reuse a very small set of tag spellings across millions of
    # nodes. Cache local-name normalization instead of scanning the same tag
    # string on every tree walk and XPath predicate.
    if tag and tag[0] == "{":
        _, separator, name = tag.partition("}")
        if separator:
            return name
    return tag


@lru_cache(maxsize=4096)
def local_lower(tag: str) -> str:
    """Normalize a parsed XML tag once; element names repeat millions of times."""
    return local(tag).lower()


def child(parent, name):
    wanted = name.lower()
    for node in parent:
        if local_lower(node.tag) == wanted:
            return node
    return None


@lru_cache(maxsize=4096)
def _compile_child_path(path: str):
    return tuple(path.split("/"))


def text(parent, path: str) -> str:
    cur = parent
    for part in _compile_child_path(path):
        cur = child(cur, part) if cur is not None else None
    return (cur.text or "").strip() if cur is not None else ""


def case_resolve(root: Path, base: Path, relative: str) -> Path | None:
    raw = relative.replace("\\", "/")
    cur = root if raw.startswith("/") else base
    parts = [p for p in raw.strip("/").split("/") if p not in ("", ".")]
    for part in parts:
        if part == "..":
            cur = cur.parent
            continue
        if not cur.is_dir():
            return None
        found = next((p for p in cur.iterdir() if p.name.casefold() == part.casefold()), None)
        if found is None:
            return None
        cur = found
    return cur if cur.is_file() else None


def lenient_json(path: Path):
    data = path.read_bytes()
    try: raw = data.decode("utf-8-sig")
    except UnicodeDecodeError: raw = data.decode("cp1252")
    # Preserve comment markers inside JSON strings.
    out, i, quoted, escaped = [], 0, False, False
    while i < len(raw):
        c = raw[i]
        if quoted:
            out.append(c)
            if escaped: escaped = False
            elif c == "\\": escaped = True
            elif c == '"': quoted = False
            i += 1
        elif c == '"': quoted = True; out.append(c); i += 1
        elif raw.startswith("//", i):
            while i < len(raw) and raw[i] not in "\r\n": out.append(" "); i += 1
        elif raw.startswith("/*", i):
            end = raw.find("*/", i + 2)
            if end < 0: raise ValueError("unterminated JSONC block comment")
            out.extend("\n" if x == "\n" else " " for x in raw[i:end + 2]); i = end + 2
        else: out.append(c); i += 1
    cleaned = re.sub(r",(\s*[}\]])", r"\1", "".join(out))
    try: return json.loads(cleaned)
    except json.JSONDecodeError:
        # Some legacy packages have invalid unrelated fields but readable loader identity fields.
        info = {}
        for key in ("ModID", "Mod_ID", "Version", "ModName", "Mod_Name"):
            match = re.search(r"['\"]" + key + r"['\"]\s*:\s*['\"]((?:\\.|[^'\"\\])*)['\"]", raw, re.S)
            if match: info[key] = match.group(1).replace(r"\\\"", '"').replace(r"\\\\", "\\")
        match = re.search(r"['\"]LoadAfterIds['\"]\s*:\s*(\[[^\]]*\]|['\"][^'\"]*['\"])", raw, re.S)
        if match:
            value = match.group(1)
            info["LoadAfterIds"] = re.findall(r"['\"]([^'\"]+)['\"]", value) if value.startswith("[") else value[1:-1]
        if not (info.get("ModID") or info.get("Mod_ID")):
            raise ValueError("malformed modinfo and no recoverable ModID")
        return info


def version_key(s):
    return tuple(int(x) if x.isdigit() else 0 for x in (list(re.findall(r"\d+", str(s))) + ["0"] * 4)[:4])


def find_assets(root: Path) -> Path | None:
    p = case_resolve(root, root, PATCH_REL)
    if p:
        return p
    # Loader tree may use a differently named root XML, keep this fallback constrained to its asset folder.
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x.casefold() not in SKIP_DIRS and not x.startswith(".")]
        if Path(d).as_posix().lower().endswith("/data/config/export/main/asset"):
            for f in sorted(files, key=str.casefold):
                if f.casefold() == "assets.xml": return Path(d) / f
    return None


def default_live_roots() -> list[Path]:
    """The game's live mod folders, where installed copies outrank the library.

    The library is a snapshot; the game loads the copy under mod.io or the
    Documents mods folder. Scanning both lets the live copy supply newer
    content than the library snapshot for the same ModID.
    """
    roots = []
    home = Path.home()
    candidates = []
    if os.name == "nt":
        candidates.append(Path(f"C:/users/Public/mod.io/{MODIO_APP_ID}/mods"))
    for drive_c in (home / "Games").glob("*/drive_c") if (home / "Games").is_dir() else ():
        candidates.append(drive_c / f"users/Public/mod.io/{MODIO_APP_ID}/mods")
        users = drive_c / "users"
        if users.is_dir():
            candidates.extend(path / "Documents/Anno 1800/mods"
                              for path in users.iterdir() if path.is_dir())
    candidates.append(home / "Documents/Anno 1800/mods")
    seen = set()
    for path in candidates:
        try:
            key = str(path.resolve())
        except OSError:
            key = str(path)
        if path.is_dir() and key not in seen:
            seen.add(key)
            roots.append(path)
    return roots


MODIO_APP_ID = 4169


def _discover_root(root: Path, priority: int, prefix: str = "") -> list[dict]:
    units = []
    for top in sorted(root.iterdir(), key=lambda p: p.name.casefold()):
        if not top.is_dir() or top.name.startswith((".", "-")) or top.name.casefold() in SKIP_DIRS: continue
        for d, dirs, files in os.walk(top):
            dirs[:] = sorted([x for x in dirs if x.casefold() not in SKIP_DIRS and not x.startswith(".")], key=str.casefold)
            info_name = next((x for x in files if x.casefold() == "modinfo.jsonc"), None) or next((x for x in files if x.casefold() == "modinfo.json"), None)
            if not info_name: continue
            p = Path(d); err = None
            try:
                info = lenient_json(p / info_name)
                if not isinstance(info, dict): raise ValueError("modinfo is not an object")
            except Exception as e:
                info, err = {}, str(e)[:160]
            mid = info.get("ModID") or info.get("Mod_ID") or p.name
            name = info.get("ModName") or info.get("Mod_Name") or p.name
            if isinstance(name, dict): name = name.get("English", p.name)
            rel = prefix + p.relative_to(root).as_posix()
            units.append({"dir": p.resolve(), "relpath": rel, "top": top.name,
                          "root": str(root), "priority": priority,
                          "mod_id": str(mid), "name": str(name), "version": str(info.get("Version", "0")),
                          "load_after": info.get("LoadAfterIds", []), "dependencies": info.get("ModDependencies", info.get("Dependencies", [])),
                          "modinfo_error": err})
    known = {u["relpath"] for u in units}
    for top in [p for p in sorted(root.iterdir(), key=lambda p: p.name.casefold())
                if p.is_dir() and not p.name.startswith((".", "-")) and p.name.casefold() not in SKIP_DIRS]:
        for d, dirs, _ in os.walk(top):
            dirs[:] = sorted([x for x in dirs if x.casefold() not in SKIP_DIRS and not x.startswith(".")], key=str.casefold)
            p = Path(d); rel = prefix + p.relative_to(root).as_posix()
            if rel not in known and case_resolve(p, p, PATCH_REL):
                units.append({"dir": p.resolve(), "relpath": rel, "top": top.name,
                              "root": str(root), "priority": priority,
                              "mod_id": p.name, "name": p.name,
                              "version": "0", "load_after": [], "dependencies": [], "modinfo_error": None,
                              "no_modinfo": True})
        # Metadata-free loader units are treated as explicit terminal outcomes.
    return units


def discover(library: Path, live_roots: list[Path] | tuple[Path, ...] = ()) -> list[dict]:
    units = _discover_root(Path(library), priority=0)
    used = {u["relpath"] for u in units}
    for index, raw_root in enumerate(live_roots or ()):
        root = Path(raw_root)
        if not root.is_dir():
            continue
        prefix = ""
        probe = _discover_root(root, priority=1)
        if any(u["relpath"] in used for u in probe):
            prefix = f"live{index}/"
            probe = _discover_root(root, priority=1, prefix=prefix)
        units.extend(probe)
        used.update(u["relpath"] for u in probe)
    byid = defaultdict(list)
    for u in units: byid[u["mod_id"].casefold()].append(u)
    # Duplicate IDs: the game loads the live installed copy, so a live-root
    # unit outranks the library snapshot even when the library copy is newer
    # or carries a higher version. Within one root, keep the highest version;
    # ties use the lexically later source path.
    selected = {}
    for mid, candidates in byid.items():
        selected[mid] = sorted(candidates, key=lambda u: (u.get("priority", 0), version_key(u["version"]), u["relpath"]))[-1]
        for c in candidates:
            c["duplicate_active"] = c is selected[mid]
            c["duplicate_selected_relpath"] = selected[mid]["relpath"]
    ordered = sorted(selected.values(), key=lambda u: (u["name"].casefold(), u["mod_id"].casefold(), u["relpath"]))
    # LoadAfterIds determines the order among selected units; '*' units load after ordinary units.
    bykey = {u["mod_id"].casefold(): u for u in ordered}; output = []; seen = set(); active = set()
    def visit(u):
        key = u["mod_id"].casefold()
        if key in seen or key in active: return
        active.add(key)
        after = u.get("load_after", [])
        if isinstance(after, str): after = [after]
        if not isinstance(after, list): after = []
        for mid in after:
            other = bykey.get(str(mid).casefold())
            if other and ("*" in (other.get("load_after") if isinstance(other.get("load_after"), list) else [other.get("load_after")])) == ("*" in after): visit(other)
        active.remove(key); seen.add(key); output.append(u)
    for late in (False, True):
        for u in ordered:
            after = u.get("load_after", []); after = [after] if isinstance(after, str) else after if isinstance(after, list) else []
            if ("*" in after) == late: visit(u)
    # Preserve duplicate ModID candidates as explicit inactive outcomes.
    active_paths = {u["relpath"] for u in ordered}
    return output + sorted([u for c in (x for vals in byid.values() for x in vals) if (u := c) and u["relpath"] not in active_paths], key=lambda u: u["relpath"])


def discover_one(library: Path, relpath: str) -> dict | None:
    """Resolve an explicit relative unit path without walking the whole library."""
    library = library.resolve()
    path = (library / relpath).resolve()
    if not path.is_relative_to(library) or not path.is_dir(): return None
    files = {p.name.casefold(): p for p in path.iterdir() if p.is_file()}
    info_path = files.get("modinfo.jsonc") or files.get("modinfo.json")
    err = None
    try:
        info = lenient_json(info_path) if info_path else {}
        if not isinstance(info, dict): raise ValueError("modinfo is not an object")
    except Exception as e:
        info, err = {}, str(e)[:160]
    no_modinfo = info_path is None
    if no_modinfo and find_assets(path) is None: return None
    mid = info.get("ModID") or info.get("Mod_ID") or path.name
    name = info.get("ModName") or info.get("Mod_Name") or path.name
    if isinstance(name, dict): name = name.get("English", path.name)
    return {"dir": path, "relpath": path.relative_to(library).as_posix(), "top": path.relative_to(library).parts[0],
            "mod_id": str(mid), "name": str(name), "version": str(info.get("Version", "0")),
            "load_after": info.get("LoadAfterIds", []), "dependencies": info.get("ModDependencies", info.get("Dependencies", [])),
            "modinfo_error": err, "no_modinfo": no_modinfo, "duplicate_active": True}


ASSET_META = {}
KNOWN_ASSET_GUIDS = set()
ASSET_INDEXES = weakref.WeakKeyDictionary()
PARENT_INDEXES = weakref.WeakKeyDictionary()
DESCENDANT_INDEXES = weakref.WeakKeyDictionary()
_ROOT_PARENT = object()


def invalidate_descendant_index(root):
    # XPath can index any subtree as its root, so a mutation in one branch may
    # invalidate cached searches rooted at both the document and that subtree.
    DESCENDANT_INDEXES.clear()


def descendant_index(root):
    """Cache descendant candidates by exact tag name for repeated `//Tag` XPath steps."""
    index = DESCENDANT_INDEXES.get(root)
    if index is None:
        index = defaultdict(list)
        for node in root.iter():
            index[local(node.tag)].append(node)
        DESCENDANT_INDEXES[root] = index
    return index


def index_descendant_subtree(root, node):
    """Keep the document-root descendant index current after an insertion."""
    index = DESCENDANT_INDEXES.get(root)
    if index is not None:
        for item in node.iter():
            index[local(item.tag)].append(item)
    # A mutation can invalidate cached searches rooted at nested assets. Those
    # are uncommon; drop them while preserving the incrementally updated scan
    # root index used by the hot XPath path.
    for indexed_root in list(DESCENDANT_INDEXES):
        if indexed_root is not root:
            DESCENDANT_INDEXES.pop(indexed_root, None)


def unindex_descendant_subtree(root, node):
    """Remove deleted nodes from the document-root descendant index."""
    index = DESCENDANT_INDEXES.get(root)
    if index is not None:
        removed = defaultdict(set)
        for item in node.iter():
            removed[local(item.tag)].add(item)
        for tag, nodes in removed.items():
            index[tag] = [item for item in index.get(tag, ()) if item not in nodes]
    for indexed_root in list(DESCENDANT_INDEXES):
        if indexed_root is not root:
            DESCENDANT_INDEXES.pop(indexed_root, None)


def record_menu_metadata(root):
    updates = {}
    relevant = set()
    assets = [a for a in root.iter() if local_lower(a.tag) == "asset"]
    for a in assets:
        tpl = asset_template(a)
        if tpl == "ConstructionCategory": relevant.update(category_children(a))
        elif tpl == "ConstructionMenu":
            for row in menu_roots(a).values():
                relevant.update(row["build"]); relevant.update(row["ornament"])
    for a in assets:
        guid = asset_guid(a)
        if guid and (asset_template(a) in ("ConstructionCategory", "ConstructionMenu") or guid in relevant):
            updates[guid] = {"name": text(a, "Values/Standard/Name"), "template": asset_template(a)}
    ASSET_META.update(updates)
    return updates


def parse_assets(path: Path):
    assets = {}
    metadata = {}
    asset_orders = {}
    asset_first_order = {}
    asset_last_order = {}
    metadata_last_order = {}
    asset_depth = 0
    asset_sequence = 0
    # assets.xml is hundreds of megabytes. Keep at most one top-level Asset subtree
    # at a time instead of building a document-sized tree just to retain menu assets.
    for event, node in ET.iterparse(str(path), events=("start", "end")):
        if event == "start":
            if local_lower(node.tag) == "asset":
                asset_depth += 1
                asset_sequence += 1
                asset_orders[id(node)] = asset_sequence
            continue
        if local_lower(node.tag) == "asset":
            order = asset_orders.pop(id(node))
            guid = text(node, "Values/Standard/GUID")
            template = asset_template(node)
            if guid:
                KNOWN_ASSET_GUIDS.add(guid)
                if order > metadata_last_order.get(guid, -1):
                    metadata[guid] = {"name": text(node, "Values/Standard/Name"), "template": template}
                    metadata_last_order[guid] = order
                if template in ("ConstructionCategory", "ConstructionMenu"):
                    asset_first_order.setdefault(guid, order)
                    if order > asset_last_order.get(guid, -1):
                        assets[guid] = deepcopy(node)
                        asset_last_order[guid] = order
            asset_depth -= 1
            if asset_depth == 0:
                node.clear()

    assets = dict(sorted(assets.items(), key=lambda item: asset_first_order[item[0]]))
    relevant = set(assets)
    for asset in assets.values():
        if asset_template(asset) == "ConstructionCategory":
            relevant.update(category_children(asset))
        elif asset_template(asset) == "ConstructionMenu":
            for row in menu_roots(asset).values():
                relevant.update(row["build"]); relevant.update(row["ornament"])
    ASSET_META.update({guid: metadata[guid] for guid in relevant if guid in metadata})
    return assets


def _strip_xml_comments(raw: bytes) -> bytes:
    """Remove comments using pugixml's first-``-->`` termination rule.

    ElementTree rejects repeated ``--`` inside comments even though the loader's
    pugixml tokenizer scans to the first ``-->``. Comments do not affect menu
    operations, so remove them before strict structural parsing while retaining
    line breaks for useful parser diagnostics. A byte scan keeps the markup
    delimiters safe around non-UTF-8 comment text.
    """
    output = bytearray()
    cursor = 0
    while True:
        start = raw.find(b"<!--", cursor)
        cdata = raw.find(b"<![CDATA[", cursor)
        if cdata >= 0 and (start < 0 or cdata < start):
            end_cdata = raw.find(b"]]>", cdata + 9)
            if end_cdata < 0:
                output.extend(raw[cursor:])
                break
            output.extend(raw[cursor:end_cdata + 3])
            cursor = end_cdata + 3
            continue
        if start < 0:
            output.extend(raw[cursor:])
            break
        output.extend(raw[cursor:start])
        end = raw.find(b"-->", start + 4)
        if end < 0:
            # Preserve unterminated-comment failure as a real XML parse error.
            output.extend(raw[start:])
            break
        comment = raw[start:end + 3]
        output.extend(10 if byte == 10 else 13 if byte == 13 else 32 for byte in comment)
        cursor = end + 3
    return bytes(output)


_XML_ENTITY = re.compile(rb"&(amp|lt|gt|quot|apos);|&#(?:[0-9]+|x[0-9A-Fa-f]+);")


def _escape_unknown_entity_ampersands(raw: bytes) -> bytes:
    """Preserve literal ampersands that pugixml accepts in XML text/attributes."""
    output = bytearray()
    cursor = 0
    while cursor < len(raw):
        cdata = raw.find(b"<![CDATA[", cursor)
        amp = raw.find(b"&", cursor)
        if cdata >= 0 and (amp < 0 or cdata < amp):
            end = raw.find(b"]]>", cdata + 9)
            if end < 0:
                output.extend(raw[cursor:])
                break
            output.extend(raw[cursor:end + 3])
            cursor = end + 3
        elif amp < 0:
            output.extend(raw[cursor:])
            break
        else:
            output.extend(raw[cursor:amp])
            entity = _XML_ENTITY.match(raw, amp)
            if entity:
                output.extend(entity.group(0))
                cursor = entity.end()
            else:
                output.extend(b"&amp;")
                cursor = amp + 1
    return bytes(output)


def parse_xml_bytes(raw: bytes):
    """Parse loader XML, tolerating pugixml comments and invalid UTF-8 bytes."""
    raw = _escape_unknown_entity_ampersands(_strip_xml_comments(raw))
    try:
        return ET.fromstring(raw)
    except ET.ParseError as first_error:
        if "junk after document element" in str(first_error):
            # pugixml's document parser accepts multiple top-level element
            # siblings; ElementTree does not. Wrapping the XML fragment gives
            # us the same ordered sibling stream for include/ModOp traversal.
            fragment = re.sub(rb"^\s*<\?xml\s+[^?]*\?>", b"", raw, count=1)
            try:
                return ET.fromstring(b"<menu_scanner_fragment>" + fragment + b"</menu_scanner_fragment>")
            except ET.ParseError:
                raise first_error
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            # xmlops7 passes raw buffers to pugixml with its default encoding_auto;
            # its UTF-8 decoder skips malformed byte sequences. ElementTree rejects
            # them, so remove only invalid UTF-8 bytes and retry the XML structure.
            return ET.fromstring(raw.decode("utf-8", errors="ignore"))
        raise


def asset_template(asset): return text(asset, "Template")


def asset_guid(asset): return text(asset, "Values/Standard/GUID")


def category_children(asset):
    cat = asset
    for p in ("Values", "ConstructionCategory", "BuildingList"):
        cat = child(cat, p) if cat is not None else None
    if cat is None: return []
    out = []
    for item in cat:
        b = child(item, "Building")
        g = (b.text or "").strip() if b is not None else ""
        if g.isdigit() and int(g) > 0: out.append(g)
    return out


def menu_roots(asset):
    cm = asset
    for p in ("Values", "ConstructionMenu", "RegionMenu"): cm = child(cm, p) if cm is not None else None
    result = {}
    if cm is None: return result
    for region in cm:
        region_key = local(region.tag)
        row = result.setdefault(region_key, {"build": [], "ornament": []})
        for mode in region:
            kind = "ornament" if local_lower(mode.tag) == "ornamentsmode" else "build"
            for cat in mode.iter():
                if local_lower(cat.tag) == "category" and (cat.text or "").strip().isdigit():
                    guid = (cat.text or "").strip()
                    if guid not in row[kind]: row[kind].append(guid)
    return result


def clone_base_category(assets, root=None):
    # BaseAssetGUID inheritance is represented as a copy before applying explicit child data.
    changed = False
    for guid, asset in list(assets.items()):
        if asset_template(asset) != "ConstructionCategory": continue
        base = text(asset, "BaseAssetGUID")
        if base in assets:
            base_children = category_children(assets[base])
            current = category_children(asset)
            if base_children and not current:
                bl = child(child(child(asset, "Values"), "ConstructionCategory"), "BuildingList")
                if bl is not None:
                    for g in base_children:
                        item = ET.SubElement(bl, "Item"); ET.SubElement(item, "Building").text = g
                        changed = True
    # Cloning inherited BuildingList items mutates the composed XML tree. If its
    # parent index was already materialized, discard it so later ModOps and
    # removals see the new descendants and their correct parent relationships.
    if changed and root is not None:
        PARENT_INDEXES.pop(root, None)
        invalidate_descendant_index(root)


def collect_includes(unit: dict):
    root = unit["dir"]
    first = find_assets(root)
    if first is None:
        unit["content_hash"] = "no_assets_xml"
        return [], []
    found, operations, active, metadata_updates, unresolved = [], [], set(), [], []
    content_hash = hashlib.sha256()
    def visit(path, inherited=""):
        path = path.resolve()
        if path in active: return
        active.add(path)
        try:
            raw = path.read_bytes()
            content_hash.update(path.relative_to(root).as_posix().encode())
            content_hash.update(raw)
            lowered_raw = raw.lower()
            if not any(marker in lowered_raw for marker in XML_MENU_SCAN_MARKERS):
                # An included XML file with no Include, ModOp, menu template/root,
                # BuildingList, or inherited-category marker cannot affect menu
                # structure or the metadata harvested from menu-bearing XML files.
                # Keep its bytes in the unit hash and include list, but avoid a full
                # tree parse for ordinary asset definitions and text payloads.
                found.append(path)
                metadata_updates.append({})
                return
            docroot = parse_xml_bytes(raw)
        except (ET.ParseError, OSError): return
        found.append(path)
        metadata_updates.append(record_menu_metadata(docroot))
        def nested(parent, condition=""):
            for node in parent:
                cond = " ".join(x for x in (condition, node.get("Condition", "")) if x).strip()
                if node.get("Skip") is not None: continue
                tag = local_lower(node.tag)
                if tag == "include":
                    name = node.get("File") or node.get("file")
                    target = case_resolve(root, path.parent, name) if name else None
                    if target: visit(target, cond)
                    elif name: unresolved.append({"base": path.parent.relative_to(root).as_posix(), "file": name})
                elif tag == "modop":
                    operations.append((path, node, cond, "op"))
                elif tag == "asset":
                    operations.append((path, node, cond, "asset"))
                else:
                    nested(node, cond)
        nested(docroot, inherited)
    visit(first)
    unit["content_hash"] = content_hash.hexdigest()
    unit["metadata_updates"] = metadata_updates
    unit["unresolved_includes"] = unresolved
    return found, operations


def iter_ops(docroot, inherited=""):
    inherited = " ".join(x for x in (inherited, docroot.get("_menu_scanner_inherited_condition", "")) if x).strip()
    for n in docroot:
        tag = local_lower(n.tag)
        cond = " ".join(x for x in (inherited, n.get("Condition", "")) if x).strip()
        if n.get("Skip") is not None: continue
        if tag == "modop": yield n, cond
        elif tag in ("group", "modops", "asset"):
            yield from iter_ops(n, cond)
        elif tag == "include": continue


_PRED_OR = re.compile(r" or ", re.I)
_PRED_AND = re.compile(r" and ", re.I)
_PRED_TEXT_EQ = re.compile(r"([\w:-]+(?:/[\w:-]+)*)\s*=\s*['\"]([^'\"]*)['\"]")
_PRED_ATTR_EQ = re.compile(r"@([\w:-]+)\s*=\s*['\"]([^'\"]*)['\"]")
_PRED_NUM_EQ = re.compile(r"([\w:-]+(?:/[\w:-]+)*)\s*=\s*([-+]?[0-9.]+)")
_PRED_NUM_CMP = re.compile(r"([\w:-]+(?:/[\w:-]+)*)\s*(>=|<=|>|<)\s*([0-9.]+)")
_PRED_PRECEDING_EQ = re.compile(r"([\w:-]+(?:/[\w:-]+)*)=preceding-sibling::([\w:-]+)/([\w:-]+)")
_PRED_PATH = re.compile(r"[\w:-]+(?:/[\w:-]+)*")


@lru_cache(maxsize=2048)
def _compile_predicate(pred):
    pred = pred.strip()
    for operator, pattern in (("or", _PRED_OR), ("and", _PRED_AND)):
        parts = pattern.split(pred)
        if len(parts) > 1:
            return (operator, tuple(_compile_predicate(part) for part in parts))
    compact = pred.replace(" ", "")
    if compact.startswith("self::"): return ("self", compact[len("self::"):])
    if compact == "last()": return ("position", "last")
    if compact.isdigit(): return ("position", int(compact))
    if compact == "position()<last()": return ("position_cmp", "<")
    if compact == "position()<=last()": return ("position_cmp", "<=")
    if compact == "position()=last()": return ("position_cmp", "=")
    if compact == "position()=1": return ("position_cmp", "first")
    # The prior evaluator removed literal spaces before matching all non-logical
    # forms, including spaces inside quoted values. Preserve that behavior.
    match = _PRED_TEXT_EQ.fullmatch(compact)
    if match: return ("text_eq", match.group(1), match.group(2))
    match = _PRED_ATTR_EQ.fullmatch(compact)
    if match: return ("attr_eq", match.group(1), match.group(2))
    match = _PRED_NUM_EQ.fullmatch(compact)
    if match: return ("num_eq", match.group(1), match.group(2))
    match = _PRED_NUM_CMP.fullmatch(compact)
    if match: return ("num_cmp", match.group(1), match.group(2), match.group(3))
    match = _PRED_PRECEDING_EQ.fullmatch(compact)
    if match: return ("preceding_eq", match.group(1), match.group(2), match.group(3))
    if compact.startswith("not(") and compact.endswith(")"):
        return ("not", _compile_predicate(compact[4:-1]))
    if _PRED_PATH.fullmatch(compact): return ("exists", compact)
    return ("unsupported",)


def _evaluate_predicate(node, compiled, position, last, root=None):
    kind = compiled[0]
    if kind == "self": return compiled[1] == "*" or local(node.tag) == compiled[1]
    if kind == "or": return any(_evaluate_predicate(node, part, position, last, root) for part in compiled[1])
    if kind == "and": return all(_evaluate_predicate(node, part, position, last, root) for part in compiled[1])
    if kind == "position": return position == (last if compiled[1] == "last" else compiled[1])
    if kind == "position_cmp":
        return {"<": position < last, "<=": position <= last, "=": position == last,
                "first": position == 1}[compiled[1]]
    if kind == "text_eq": return text(node, compiled[1]) == compiled[2]
    if kind == "attr_eq": return node.get(compiled[1]) == compiled[2]
    if kind == "num_eq":
        try: return float(text(node, compiled[1])) == float(compiled[2])
        except ValueError: return False
    if kind == "num_cmp":
        try: left, right = float(text(node, compiled[1])), float(compiled[3])
        except ValueError: return False
        return {">": left > right, "<": left < right, ">=": left >= right, "<=": left <= right}[compiled[2]]
    if kind == "preceding_eq":
        parent = parent_of(root, node) if root is not None else None
        if parent is None: return False
        siblings = list(parent)
        try: node_position = next(i for i, sibling in enumerate(siblings) if sibling is node)
        except StopIteration: return False
        value = text(node, compiled[1])
        return any(local(sibling.tag) == compiled[2] and text(sibling, compiled[3]) == value
                   for sibling in siblings[:node_position])
    if kind == "not": return not _evaluate_predicate(node, compiled[1], position, last, root)
    if kind == "exists": return child_path_exists(node, compiled[1])
    return True


def _predicate(node, pred, position=1, last=1, root=None):
    return _evaluate_predicate(node, _compile_predicate(pred), position, last, root)


def child_path_exists(node, path):
    cur = [node]
    for part in path.split("/"):
        cur = [c for p in cur for c in list(p) if local(c.tag) == part]
    return bool(cur)


@lru_cache(maxsize=8192)
def _compile_xpath(path):
    """Compile path syntax once; a mod library repeats the same short selectors."""
    unions = []
    for union in path.split("|"):
        union = union.strip(); desc = union.startswith("//"); absolute = union.startswith("/")
        raw = union[2:] if desc else union[1:] if absolute else union
        initial_axis = "descendant" if desc else "child"
        steps, buf, depth, quote = [], "", 0, None
        index = 0
        while index < len(raw):
            c = raw[index]
            if quote:
                buf += c
                if c == quote: quote = None
            elif c in "'\"": quote = c; buf += c
            elif c == "[": depth += 1; buf += c
            elif c == "]": depth -= 1; buf += c
            elif c == "/" and depth == 0:
                if buf:
                    steps.append((buf, initial_axis)); buf = ""
                slash_end = index + 1
                while slash_end < len(raw) and raw[slash_end] == "/": slash_end += 1
                initial_axis = "descendant" if slash_end - index > 1 else "child"
                index = slash_end - 1
            else: buf += c
            index += 1
        if buf: steps.append((buf, initial_axis))
        compiled_steps = []
        for step, axis in steps:
            name = step.split("[", 1)[0]
            predicates = tuple(_compile_predicate(pred) for pred in re.findall(r"\[([^\]]*)\]", step))
            compiled_steps.append((name, axis, predicates))
        unions.append((absolute, tuple(compiled_steps)))
    return tuple(unions)


def xpath(root, path):
    """Small XPath subset for loader asset paths; unsupported predicates fail open."""
    out = []
    for absolute, steps in _compile_xpath(path):
        nodes = [root]
        for step_index, (name, axis, predicates) in enumerate(steps):
            if not name or name == ".": continue
            candidates = []
            if name.startswith("self::"):
                axis_name = name[len("self::"):]
                candidates = [n for n in nodes if axis_name == "*" or local(n.tag) == axis_name]
            else:
                for n in nodes:
                    if step_index == 0 and absolute and axis == "child" and local(n.tag) == name:
                        candidates.append(n)
                    elif axis == "descendant":
                        if name == "*": candidates.extend(n.iter())
                        else: candidates.extend(descendant_index(n).get(name, ()))
                    else: candidates.extend(x for x in list(n) if name == "*" or local(x.tag) == name)
            for pred in predicates:
                length = len(candidates)
                candidates = [x for pos, x in enumerate(candidates, 1)
                              if _evaluate_predicate(x, pred, pos, length, root)]
            nodes = candidates
        out.extend(nodes)
    return list(dict.fromkeys(out))


def parent_of(root, target):
    return next((p for p in root.iter() if target in list(p)), None)


def resolve_path(root, unitroot, path):
    # GUID shortcuts select an Asset; ordinary XPath paths use the local evaluator.
    if path.startswith("@"):
        g, _, tail = path[1:].partition("/")
        path = f"//Asset[Values/Standard/GUID='{g}']" + (f"/{tail}" if tail else "")
    path = re.sub(r"(?<![A-Za-z0-9_])GUID=(\d+)", r"//Asset[Values/Standard/GUID='\1']", path)
    exact_asset = re.fullmatch(r"//Asset\[Values/Standard/GUID=['\"]([^'\"]+)['\"]\](?:/(.*))?", path)
    if exact_asset:
        matches = list(asset_guid_index(root).get(exact_asset.group(1), ()))
        tail = exact_asset.group(2)
        return [node for asset in matches for node in xpath(asset, "./" + tail)] if tail else matches
    if path == "//Asset":
        return [node for group in asset_guid_index(root).values() for node in group]
    try: return xpath(root, path)
    except (ValueError, TypeError):
        # Conservative generic-path handling: evaluate against all menu assets with a relaxed suffix.
        suffix = path.strip("/").split("/")
        candidate = suffix[-1] if suffix else "*"
        return [x for x in root.iter() if candidate in ("", "*") or local(x.tag) == candidate]


def select_content(root, op):
    """Select dynamic ModOp Content from the current document before mutation."""
    selector = (op.get("Content") or "").strip()
    if not selector: return None
    scalar = selector.endswith("/text()")
    path = selector[:-7] if scalar else selector
    shortcut = re.match(r"^@(\d+)(.*)$", path)
    if shortcut:
        nodes = []
        tail = shortcut.group(2) or "/"
        for asset in asset_guid_index(root).get(shortcut.group(1), ()):
            values = child(asset, "Values")
            if values is not None:
                nodes.extend(xpath(values, "." + (tail if tail.startswith("/") else "/" + tail)))
        if scalar: return [node.text or "" for node in nodes if node.text is not None]
        return nodes
    # XmlLookup treats a single-leading-slash Content path as relative to the
    # operation GUID. The `@GUID` shortcut is handled as a Values-rooted path above.
    if path.startswith("~/"):
        path = path[2:]
        relative = True
    else:
        relative = path.startswith("/") and not path.startswith("//")
    if relative and (op.get("GUID") or "").strip():
        nodes = []
        for guid in (g.strip() for g in op.get("GUID", "").split(",")):
            for asset in asset_guid_index(root).get(guid, ()):
                nodes.extend(xpath(asset, "." + (path if path.startswith("/") else "/" + path)))
    else:
        nodes = resolve_path(root, None, path)
    if scalar:
        return [node.text or "" for node in nodes if node.text is not None]
    return nodes


def content_payload(root, op):
    """Return loader-like copies for a ModOp Content selector, or None if absent/unmatched."""
    selected = select_content(root, op)
    if selected is None: return None
    if not selected: return []
    wrappers = [deepcopy(node) for node in op if local_lower(node.tag) != "modopcontent"]
    if not wrappers:
        marker = op.find("ModOpContent")
        if marker is not None: wrappers = [deepcopy(marker)]
    if not wrappers:
        return [deepcopy(node) if not isinstance(node, str) else node for node in selected]
    result = []
    for item in selected:
        for wrapper in wrappers:
            marker = next((node for node in wrapper.iter() if local_lower(node.tag) == "modopcontent"), None)
            if marker is None: return []
            if isinstance(item, str):
                parent = parent_of(wrapper, marker)
                if parent is None: wrapper.text = (wrapper.text or "") + item
                else:
                    marker.tail = item + (marker.tail or "")
                    parent.remove(marker)
            else:
                parent = parent_of(wrapper, marker)
                if parent is None: return []
                children = list(parent); index = children.index(marker)
                copied = deepcopy(item); copied.tail = marker.tail
                parent.remove(marker); parent.insert(index, copied)
            result.append(wrapper)
    return result


def asset_payload_nodes(op):
    """Return top-level Asset definitions carried as ModOp content."""
    result = []
    def visit(parent):
        for node in parent:
            if local_lower(node.tag) == "asset":
                result.append(node)
            else:
                visit(node)
    visit(op)
    return result


def apply_asset_collection_add(root, op, cond, unit_id, provenance, source_file=""):
    """Project an add into a loader Assets collection into the menu-only document."""
    typ = (op.get("Type") or "add").casefold()
    path = op.get("Path") or op.get("Add") or ""
    if typ != "add" or not is_asset_collection_path(path):
        return None
    payload = asset_payload_nodes(op)
    if not payload:
        return None
    # Record whether the selector anchor is visible in the projected universe.
    # If it is not, keep the payload anyway: a non-menu asset from another
    # loader unit may be the anchor, and dropping it could hide a real menu leaf.
    anchors = set(re.findall(r"GUID\s*=\s*['\"]?(\d+)", path, re.I))
    selector_unresolved = bool(anchors) and not any(
        g in KNOWN_ASSET_GUIDS or asset_guid_index(root).get(g) for g in anchors)
    inserted = []
    affected = set()
    for source in payload:
        node = deepcopy(source)
        for descendant in node.iter():
            descendant.set("_menu_scanner_owner", unit_id)
            if source_file: descendant.set("_menu_scanner_source", source_file)
            if local_lower(descendant.tag) in ("building", "category", "guid"):
                value = (descendant.text or "").strip()
                if value.isdigit(): affected.add(value)
        append_root_asset(root, node)
        inserted.append(asset_guid(node))
    if inserted:
        provenance.append({"unit_id": unit_id, "condition": cond or None,
                           "conditional": bool(cond), "type": "add", "matches": 1,
                           "path": path, "affected_guids": sorted(affected | {g for g in inserted if g}, key=int),
                           "asset_collection_projection": True,
                           "selector_anchor_guids": sorted(anchors, key=int),
                           "selector_unresolved": selector_unresolved,
                           **({"file": source_file} if source_file else {})})
    return len(inserted)


def append_content(target, op, unit_id, sources=None):
    if sources is None:
        sources = [deepcopy(x) for x in op if local_lower(x.tag) not in ("modopcontent",)]
        if not sources:
            content = op.find("ModOpContent")
            if content is not None: sources = [deepcopy(x) for x in content]
    for node in sources:
        if isinstance(node, str):
            target.text = (target.text or "") + node
            continue
        if local_lower(node.tag) == "asset":
            g = asset_guid(node)
            if g: node.set("_menu_scanner_owner", unit_id)
        target.append(node)


def asset_guid_index(root):
    index = ASSET_INDEXES.get(root)
    if index is None:
        index = defaultdict(list)
        for node in root.iter():
            if local_lower(node.tag) == "asset":
                guid = asset_guid(node)
                if guid: index[guid].append(node)
        ASSET_INDEXES[root] = index
    return index


def parent_index(root):
    index = PARENT_INDEXES.get(root)
    if index is None:
        index = {}
        for parent in root.iter():
            marker = _ROOT_PARENT if parent is root else parent
            for child_node in list(parent): index[id(child_node)] = marker
        PARENT_INDEXES[root] = index
    return index


def reindex_parent_subtree(root, node):
    index = parent_index(root)
    marker = index.get(id(node), _ROOT_PARENT if node is root else None)
    for parent in node.iter():
        child_marker = _ROOT_PARENT if parent is root else parent
        for child_node in list(parent): index[id(child_node)] = child_marker
    return marker


def remove_parent_subtree(root, node):
    index = parent_index(root)
    index.pop(id(node), None)
    for child_node in node.iter():
        if child_node is node: continue
        index.pop(id(child_node), None)


def target_parents(root, targets):
    index = parent_index(root)
    grouped = defaultdict(set)
    for target in targets:
        parent = index.get(id(target))
        if parent is None:
            parent = parent_of(root, target)
        elif parent is _ROOT_PARENT:
            parent = root
        if parent is not None: grouped[parent].add(target)
    return grouped


def index_asset_subtree(root, node):
    index = asset_guid_index(root)
    for asset in node.iter():
        if local_lower(asset.tag) != "asset": continue
        guid = asset_guid(asset)
        if guid and asset not in index[guid]: index[guid].append(asset)
    reindex_parent_subtree(root, node)
    index_descendant_subtree(root, node)


def append_root_asset(root, node):
    root.append(node)
    parent_index(root)[id(node)] = _ROOT_PARENT
    index_asset_subtree(root, node)


def sync_asset_maps(assets, menu_assets, root, changed_guids=None):
    """Refresh the asset dictionaries from changed GUIDs, or all assets for ambiguous ops."""
    if changed_guids is None:
        assets.clear()
        for node in root:
            guid = asset_guid(node)
            if guid and not node.get("_menu_scanner_placeholder"):
                assets[guid] = node
        menu_assets.clear()
        menu_assets.update({g: a for g, a in assets.items()
                            if asset_template(a) in ("ConstructionCategory", "ConstructionMenu")})
        return
    guid_index = asset_guid_index(root)
    parents = parent_index(root)
    duplicate_guids = {guid for guid in changed_guids if len(guid_index.get(guid, ())) > 1}
    if duplicate_guids:
        ordered = defaultdict(list)
        for node in root:
            guid = asset_guid(node)
            if guid in duplicate_guids and not node.get("_menu_scanner_placeholder"):
                ordered[guid].append(node)
        for guid in duplicate_guids:
            if ordered.get(guid): guid_index[guid] = ordered[guid]
    for guid in changed_guids:
        top_level = [node for node in guid_index.get(guid, ())
                     if parents.get(id(node)) is _ROOT_PARENT and not node.get("_menu_scanner_placeholder")]
        if top_level:
            assets[guid] = top_level[-1]
        else:
            assets.pop(guid, None)
        asset = assets.get(guid)
        if asset is not None and asset_template(asset) in ("ConstructionCategory", "ConstructionMenu"):
            menu_assets[guid] = asset
        else:
            menu_assets.pop(guid, None)
    # `changed_guids` is a set. Rebuild insertion order from the composed XML so
    # downstream traversal (including provenance selection) is deterministic.
    root_order = {id(node): position for position, node in enumerate(root)}
    assets_ordered = sorted(assets.items(), key=lambda item: root_order.get(id(item[1]), len(root_order)))
    assets.clear(); assets.update(assets_ordered)
    menu_assets_ordered = [(guid, asset) for guid, asset in assets_ordered
                           if asset_template(asset) in ("ConstructionCategory", "ConstructionMenu")]
    menu_assets.clear(); menu_assets.update(menu_assets_ordered)


def unindex_asset_subtree(root, node):
    index = asset_guid_index(root)
    for asset in node.iter():
        if local_lower(asset.tag) != "asset": continue
        guid = asset_guid(asset)
        if guid and guid in index:
            index[guid] = [x for x in index[guid] if x is not asset]
            if not index[guid]: del index[guid]
    unindex_descendant_subtree(root, node)
    remove_parent_subtree(root, node)


def recursive_merge(target, patch_node):
    """Apply loader-style merge, matching element names by occurrence order."""
    sources = [patch_node] if isinstance(patch_node, ET.Element) else list(patch_node)
    if len(sources) == 1 and local(sources[0].tag) == local(target.tag):
        sources = list(sources[0])
    counts = defaultdict(int)
    for source in sources:
        tag = local(source.tag)
        index = counts[tag]
        counts[tag] += 1
        matches = [x for x in list(target) if local(x.tag) == tag]
        if index < len(matches):
            current = matches[index]
            current.attrib.update(source.attrib)
            if len(source):
                recursive_merge(current, list(source))
            elif source.text is not None:
                current.text = source.text
        else:
            target.append(deepcopy(source))


MENU_PATH_MARKERS = ("constructionmenu", "constructioncategory", "regionmenu", "buildinglist", "ornamentsmode")
ASSET_COLLECTION_PATH = re.compile(r"(?:^|/)Assets(?:\[|/|$)", re.I)


def is_asset_collection_path(path):
    return ASSET_COLLECTION_PATH.search(path.strip()) is not None


def operation_may_touch_menu(op, menu_guids, unit_asset_guids=(), current_asset_guids=()):
    """Skip only explicitly GUID-scoped operations proven to target non-menu assets."""
    path = op.get("Path") or op.get("Add") or op.get("Remove") or op.get("Replace") or op.get("Merge") or "."
    lowered = path.casefold()
    if any(marker in lowered for marker in MENU_PATH_MARKERS): return True
    typ = (op.get("Type") or "").casefold()
    content_assets = [node for node in op.iter() if local_lower(node.tag) == "asset"]
    # Global asset-list imports may carry category definitions and leaves even
    # when their selector names only an Assets collection and a vanilla anchor.
    if typ in ("", "add") and is_asset_collection_path(path) and content_assets:
        return True
    if any(asset_template(node) in ("ConstructionCategory", "ConstructionMenu") or text(node, "BaseAssetGUID")
           for node in content_assets): return True
    if content_assets and typ in ("replace", "addprevsibling", "addnextsibling"): return True
    attr_guids = {g.strip() for g in (op.get("GUID") or "").split(",") if g.strip()}
    if path.startswith("//Asset"):
        path_guids = set(re.findall(r"GUID\s*=\s*['\"]?(\d+)", path, re.I))
        if path_guids: return any(g in menu_guids or g in unit_asset_guids or g in current_asset_guids for g in path_guids)
        return True
    if attr_guids:
        return any(g in menu_guids or g in unit_asset_guids or g in current_asset_guids for g in attr_guids)
    # No explicit non-menu asset anchor: generic and ambiguous operations must be evaluated.
    return True


def dynamic_menu_anchor_guids(unit_operations):
    """GUID targets of menu-path operations, including categories declared by ModOps."""
    anchors = set()
    for _, op, _, kind in unit_operations:
        if kind != "op": continue
        path = (op.get("Path") or op.get("Add") or "").casefold()
        has_menu_asset = any(local_lower(node.tag) == "asset" and
                             (asset_template(node) in ("ConstructionCategory", "ConstructionMenu") or text(node, "BaseAssetGUID"))
                             for node in op.iter())
        if any(marker in path for marker in MENU_PATH_MARKERS) or has_menu_asset:
            anchors.update(g.strip() for g in (op.get("GUID") or "").split(",") if g.strip())
            anchors.update(re.findall(r"building\s*=\s*['\"](\d+)", path, re.I))
            for node in op.iter():
                if local_lower(node.tag) == "asset" and (guid := asset_guid(node)):
                    anchors.add(guid)
                elif local_lower(node.tag) == "building" and (node.text or "").strip().isdigit():
                    anchors.add((node.text or "").strip())
    return anchors


def menu_referenced_guids(menu_assets):
    guids = set(menu_assets)
    for asset in menu_assets.values():
        if asset_template(asset) == "ConstructionCategory":
            guids.update(category_children(asset))
    return guids


def asset_is_menu_candidate(asset, menu_guids, anchor_guids, operation_target_guids=()):
    return (asset_template(asset) in ("ConstructionCategory", "ConstructionMenu") or
            asset_guid(asset) in menu_guids or asset_guid(asset) in anchor_guids or
            asset_guid(asset) in operation_target_guids)


def operation_target_guids(unit_operations):
    targets = set()
    for _, op, _, kind in unit_operations:
        if kind != "op": continue
        targets.update(g.strip() for g in (op.get("GUID") or "").split(",") if g.strip())
        for attr in ("Path", "Add", "Remove", "Replace", "Merge"):
            targets.update(re.findall(r"GUID\s*=\s*['\"]?(\d+)", op.get(attr, ""), re.I))
    return targets


def apply_op(root, op, cond, unit_id, provenance, source_file="", anchor_guids=()):
    typ = (op.get("Type") or ("add" if "Add" in op.attrib else "remove" if "Remove" in op.attrib else "replace" if "Replace" in op.attrib else "merge" if "Merge" in op.attrib else "add")).lower()
    path = op.get("Path") or op.get("Add") or op.get("Remove") or op.get("Replace") or op.get("Merge") or "."
    if typ == "group": return
    if op.get("Skip") is not None: return
    guid = (op.get("GUID") or "").strip()
    content = content_payload(root, op) if op.get("Content") and typ != "remove" else None
    # Loader returns without applying the operation when its Content XPath has
    # no matches. This matters for conditional category-copy operations.
    if content == []: return 0
    has_menu_asset_content = any(
        local_lower(node.tag) == "asset" and
        (asset_template(node) in ("ConstructionCategory", "ConstructionMenu") or text(node, "BaseAssetGUID"))
        for node in op.iter()
    )
    def guid_assets(one_guid):
        found = list(asset_guid_index(root).get(one_guid, ()))
        if not found and has_menu_asset_content and (one_guid in KNOWN_ASSET_GUIDS or one_guid in anchor_guids):
            # Preserve a vanilla non-menu anchor's identity so an inserted menu Asset is evaluated.
            placeholder = ET.SubElement(root, "Asset")
            values = ET.SubElement(placeholder, "Values")
            standard = ET.SubElement(values, "Standard")
            ET.SubElement(standard, "GUID").text = one_guid
            placeholder.set("_menu_scanner_placeholder", "1")
            found = [placeholder]
            index_asset_subtree(root, placeholder)
        return found
    if guid and path in ("", "."):
        targets = []
        for one_guid in [x.strip() for x in guid.split(",") if x.strip()]:
            targets.extend(guid_assets(one_guid))
    elif guid and not path.startswith("//Asset"):
        try:
            targets = []
            for one_guid in [x.strip() for x in guid.split(",") if x.strip()]:
                for asset in guid_assets(one_guid):
                    targets.extend(xpath(asset, "./" + path.lstrip("/")))
        except (ValueError, TypeError):
            targets = []
    else:
        targets = resolve_path(root, None, path)
    changes = []
    if typ == "remove" and targets:
        target_set = set(targets)
        grouped = target_parents(root, targets)
        for target in targets: unindex_asset_subtree(root, target)
        for parent, siblings in grouped.items():
            parent[:] = [c for c in list(parent) if c not in siblings]
        changes.extend(("remove", t) for t in targets)
        targets = []
    if typ in ("replace", "addprevsibling", "addnextsibling") and targets:
        target_set = set(targets)
        payload = content if content is not None else [deepcopy(x) for x in op]
        grouped = target_parents(root, targets)
        for parent, siblings in grouped.items():
            children = list(parent)
            rebuilt = []; inserted_nodes = []
            for node in children:
                if node not in siblings:
                    rebuilt.append(node); continue
                inserted = [deepcopy(x) if not isinstance(x, str) else x for x in payload]
                if typ == "replace": unindex_asset_subtree(root, node)
                for new in inserted:
                    new.set("_menu_scanner_owner", unit_id)
                    if source_file: new.set("_menu_scanner_source", source_file)
                    index_asset_subtree(root, new)
                if typ == "addprevsibling": rebuilt.extend(inserted); rebuilt.append(node)
                elif typ == "addnextsibling": rebuilt.append(node); rebuilt.extend(inserted)
                else: rebuilt.extend(inserted)
                inserted_nodes.extend(inserted)
                changes.append((typ, node))
            parent[:] = rebuilt
            index = parent_index(root)
            for new in inserted_nodes:
                index[id(new)] = _ROOT_PARENT if parent is root else parent
                reindex_parent_subtree(root, new)
        targets = []
    for target in list(targets):
        if typ in ("add", "merge"):
            before = set(target.iter())
            if typ == "merge":
                source = content if content is not None else [x for x in op if local_lower(x.tag) != "modopcontent"]
                if source: recursive_merge(target, source[0])
            else: append_content(target, op, unit_id, content)
            reindex_parent_subtree(root, target)
            new_nodes = [e for e in target.iter() if e not in before]
            new_roots = [e for e in new_nodes
                         if parent_index(root).get(id(e)) in before]
            for e in new_roots:
                index_asset_subtree(root, e)
            for e in new_nodes:
                e.set("_menu_scanner_owner", unit_id)
                if source_file: e.set("_menu_scanner_source", source_file)
            changes.append((typ, target))
    if changes:
        affected = set()
        for node in op.iter():
            if local_lower(node.tag) in ("building", "category", "guid") and (node.text or "").strip().isdigit(): affected.add((node.text or "").strip())
        if content is not None:
            for node in content:
                if isinstance(node, str): continue
                for descendant in node.iter():
                    if local_lower(descendant.tag) in ("building", "category", "guid") and (descendant.text or "").strip().isdigit():
                        affected.add((descendant.text or "").strip())
        provenance.append({"unit_id": unit_id, "condition": cond or None, "type": typ, "path": path,
                           "matches": len(changes), "affected_guids": sorted(affected, key=int),
                           "conditional": bool(cond)})
    return len(changes)


def conservative_recover_removed_anchor(root, op, cond, unit_id, provenance, source_file,
                                        prior_target_assets, vanilla_assets):
    """Retain menu adds whose selector anchor existed before an earlier remove/replace.

    The hide-set is a superset across optional mod combinations. If an earlier
    selected mod removes an anchor, that does not make a later add impossible
    in combinations where the remover is absent. Reattach only the add payload
    to the same reachable menu list, and mark it as a potential addition.
    """
    typ = (op.get("Type") or "add").casefold()
    if typ not in ("add", "addprevsibling", "addnextsibling", "replace") or op.get("Skip") is not None:
        return 0
    if op.get("Content"):
        return 0
    path = op.get("Path") or ""
    if not path.startswith("/") or "|" in path:
        return 0
    if not any(marker in path.casefold() for marker in MENU_PATH_MARKERS):
        return 0
    relative = "./" + path.lstrip("/")
    # The operation is a sibling insertion. Its original selector's parent is
    # the list to which the payload belongs; append there because the selected
    # anchor no longer exists and ordering is irrelevant to a GUID hide-set.
    parent_path = path.rsplit("/", 1)[0]
    if not parent_path:
        return 0
    payload = [deepcopy(node) for node in op if local_lower(node.tag) != "modopcontent"]
    if not payload:
        return 0
    affected = set()
    for node in payload:
        for descendant in node.iter():
            if local_lower(descendant.tag) in ("building", "category", "guid") and (descendant.text or "").strip().isdigit():
                affected.add((descendant.text or "").strip())
    recovered = 0
    for target_guid in [g.strip() for g in (op.get("GUID") or "").split(",") if g.strip()]:
        current_assets = asset_guid_index(root).get(target_guid, ())
        current = next((a for a in current_assets
                        if asset_template(a) in ("ConstructionCategory", "ConstructionMenu")), None)
        if current is None:
            continue
        try:
            if xpath(current, relative):
                continue
        except (ValueError, TypeError):
            continue
        snapshots = list(prior_target_assets.get(target_guid, ()))
        vanilla = vanilla_assets.get(target_guid)
        if vanilla is not None:
            snapshots.append(vanilla)
        matched_snapshot = None
        for snapshot in reversed(snapshots):
            try:
                if xpath(snapshot, relative):
                    matched_snapshot = snapshot
                    break
            except (ValueError, TypeError):
                continue
        if matched_snapshot is None:
            continue
        try:
            parents = xpath(current, "./" + parent_path.lstrip("/"))
        except (ValueError, TypeError):
            parents = []
        if not parents:
            # A preceding mod may remove a menu list node while leaving its
            # ConstructionCategory asset in place. Recreate only the empty
            # parent path from its prior snapshot, not the old list contents.
            parts = [part for part in parent_path.strip("/").split("/") if part and part != "."]
            if not parts or any("[" in part or "]" in part for part in parts):
                continue
            current_nodes = [current]
            snapshot_nodes = [matched_snapshot]
            valid = True
            for part in parts:
                source_matches = [child_node for source_node in snapshot_nodes
                                  for child_node in list(source_node) if local(child_node.tag) == part]
                if not source_matches:
                    valid = False
                    break
                next_current = []
                for current_node in current_nodes:
                    matches = [child_node for child_node in list(current_node)
                               if local(child_node.tag) == part]
                    if matches:
                        next_current.extend(matches)
                    else:
                        for source_node in source_matches:
                            empty_parent = ET.Element(source_node.tag, dict(source_node.attrib))
                            current_node.append(empty_parent)
                            parent_index(root)[id(empty_parent)] = current_node
                            index_descendant_subtree(root, empty_parent)
                            next_current.append(empty_parent)
                current_nodes = next_current
                snapshot_nodes = source_matches
            parents = current_nodes if valid else []
        for parent in parents:
            for node in payload:
                copied = deepcopy(node)
                copied.set("_menu_scanner_owner", unit_id)
                if source_file:
                    copied.set("_menu_scanner_source", source_file)
                parent.append(copied)
                index_asset_subtree(root, copied)
                parent_index(root)[id(copied)] = parent
                reindex_parent_subtree(root, copied)
                recovered += 1
    if not recovered:
        return 0
    provenance.append({
        "unit_id": unit_id, "condition": cond or None, "type": typ, "path": path,
        "matches": recovered, "affected_guids": sorted(affected, key=int),
        "conditional": bool(cond), "conservative_removed_anchor": True,
        "reason": "selector matched a prior menu state but its anchor or parent path was removed; retained as a hide-set superset",
    })
    return recovered


def merge_menu_root_history(history, menu):
    """Union roots seen so optional mod contexts cannot hide menu additions."""
    for region, modes in menu.items():
        target_modes = history.setdefault(region, {})
        for kind, roots in modes.items():
            target = target_modes.setdefault(kind, [])
            for guid in roots:
                if guid not in target:
                    target.append(guid)


def merge_category_history(history, categories):
    """Union category children seen during load order for optional-mod coverage."""
    for guid, children in categories.items():
        target = history.setdefault(guid, [])
        for child_guid in children:
            if child_guid not in target:
                target.append(child_guid)


def category_asset_with_history(asset, children):
    """Copy a category while restoring child memberships seen in optional contexts."""
    copied = deepcopy(asset)
    values = child(copied, "Values")
    category = child(values, "ConstructionCategory") if values is not None else None
    building_list = child(category, "BuildingList") if category is not None else None
    if category is not None and building_list is None:
        building_list = ET.SubElement(category, "BuildingList")
    if building_list is None:
        return copied
    present = set(category_children(copied))
    for guid in children:
        if guid in present:
            continue
        item = ET.SubElement(building_list, "Item")
        ET.SubElement(item, "Building").text = guid
    return copied


def flatten(assets, root_history=None, category_history=None):
    categories = {g: category_children(a) for g, a in assets.items() if asset_template(a) == "ConstructionCategory"}
    if category_history is not None:
        for guid, history_children in category_history.items():
            children = categories.setdefault(guid, [])
            for child_guid in history_children:
                if child_guid not in children:
                    children.append(child_guid)
    menu = menu_roots(assets.get(MENU_GUID)) if MENU_GUID in assets else {}
    if root_history is not None:
        menu = deepcopy(menu)
        merge_menu_root_history(menu, root_history)
    names = {g: text(a, "Values/Standard/Name") for g, a in assets.items() if asset_template(a) == "ConstructionCategory"}
    return categories, menu, names


def leaves(categories, menu, kind):
    out = {}
    for region, modes in menu.items():
        ls, cats, parent_map, full_paths, category_paths = set(), set(), defaultdict(set), defaultdict(list), defaultdict(list)
        stack = list(modes.get(kind, [])); visited = set()
        while stack:
            g = stack.pop()
            if g in visited: continue
            visited.add(g); cats.add(g)
            for c in categories.get(g, []):
                if c in categories: stack.append(c)
                else: ls.add(c); parent_map[c].add(g)
        walked = set()
        def walk(g, path, seen_path):
            if g in seen_path or g in walked: return
            walked.add(g)
            next_path = path + [g]
            if path not in category_paths[g]: category_paths[g].append(path)
            for c in categories.get(g, []):
                if c in categories: walk(c, next_path, seen_path | {g})
                else:
                    if next_path not in full_paths[c]: full_paths[c].append(next_path)
        for root in modes.get(kind, []): walk(root, [], set())
        out[region] = {"leaves": ls, "categories": cats, "parents": parent_map,
                       "paths": full_paths, "category_paths": category_paths}
    return out


def new_combined_accumulator():
    return {"build": defaultdict(dict), "ornament": defaultdict(dict)}


def observe_combined_graph(accumulator, graph):
    """Union every reachable menu item seen during load order, including later-removed entries."""
    categories, menu, names = graph
    for mode in ("build", "ornament"):
        for region, row in leaves(categories, menu, mode).items():
            entries = accumulator[mode][region]
            for guid in row["leaves"]:
                paths = row["paths"].get(guid, [])
                paths = [list(path) for path in paths]
                entry = entries.setdefault(guid, {
                    "GUID": guid,
                    **ASSET_META.get(guid, {"name": names.get(guid, ""), "template": ""}),
                    "category_path": paths[0] if paths else [],
                    "category_paths": [],
                })
                for path in paths:
                    if path not in entry["category_paths"]:
                        entry["category_paths"].append(path)
            for guid in row["categories"]:
                parent_paths = row.get("category_paths", {}).get(guid, [])
                parent_paths = [list(path) for path in parent_paths]
                entry = entries.setdefault(guid, {
                    "GUID": guid,
                    **ASSET_META.get(guid, {"name": names.get(guid, ""), "template": "ConstructionCategory"}),
                    "category_path": parent_paths[0] if parent_paths else [],
                    "category_paths": [],
                })
                for path in parent_paths:
                    if path not in entry["category_paths"]:
                        entry["category_paths"].append(path)


def combined_rows(accumulator):
    result = {}
    for mode, regions in accumulator.items():
        result[mode] = {
            region: sorted(entries.values(), key=lambda x: (
                x.get("name", "").casefold(), tuple(x.get("category_path", [])), int(x["GUID"])))
            for region, entries in sorted(regions.items())
        }
    return result


def diff_graph(before, after):
    result = {}
    for kind in ("build", "ornament"):
        b = leaves(*before[:2], kind); a = leaves(*after[:2], kind)
        rows = {}
        for region in sorted(set(b) | set(a)):
            x, y = b.get(region, {"leaves": set(), "categories": set(), "parents": {}}), a.get(region, {"leaves": set(), "categories": set(), "parents": {}})
            added = sorted(y["leaves"] - x["leaves"], key=int); removed = sorted(x["leaves"] - y["leaves"], key=int)
            moved = [{"guid": g, "parents_added": sorted(y["parents"][g] - x["parents"][g], key=int), "parents_removed": sorted(x["parents"][g] - y["parents"][g], key=int)} for g in sorted(x["leaves"] & y["leaves"], key=int) if x["parents"][g] != y["parents"][g]]
            attached = sorted(y["categories"] - x["categories"], key=int); detached = sorted(x["categories"] - y["categories"], key=int)
            if added or removed or moved or attached or detached: rows[region] = {"added": added, "removed": removed, "moved": moved, "categories_attached": attached, "categories_detached": detached}
        result["regions" if kind == "build" else "ornament_regions"] = rows
    return result


class MenuScanner:
    def __init__(self, library=LIBRARY, vanilla=VANILLA, out=OUT, cache=CACHE, workers=1,
                 live_roots=None):
        self.library, self.vanilla, self.out, self.cache = map(Path, (library, vanilla, out, cache))
        self.live_roots = [Path(path) for path in (live_roots or [])]
        self.workers = max(1, min(int(workers), 4))

    def base(self):
        vh = digest(self.vanilla)
        cached = self.cache / f"vanilla_{vh}.json"
        if cached.exists():
            data = json.loads(cached.read_text())
            if data.get("schema") == 3:
                for entries in data.get("entries", {}).values():
                    entries.sort(key=lambda row: int(row["GUID"]))
                global ASSET_META, KNOWN_ASSET_GUIDS
                ASSET_META = data["asset_meta"]
                KNOWN_ASSET_GUIDS = set(data["known_asset_guids"])
                root = ET.fromstring(data["assets_xml"])
                self._vanilla_assets = {asset_guid(a): a for a in root if asset_guid(a)}
                return data
        assets = parse_assets(self.vanilla); clone_base_category(assets)
        self._vanilla_assets = assets
        cat, menu, names = flatten(assets)
        entries = {}
        for kind in ("build", "ornament"):
            for reg, row in leaves(cat, menu, kind).items():
                # `leaves` is a set for membership/diff speed; persisted base
                # lists must not inherit per-process hash-seed iteration order.
                for guid in sorted(row["leaves"], key=int):
                    paths = row["paths"].get(guid, [])
                    entries.setdefault((kind, reg), []).append({"GUID": guid, **ASSET_META.get(guid, {"name": "", "template": ""}), "category_path": paths[0] if paths else []})
        root = ET.Element("AssetList")
        for asset in assets.values(): root.append(deepcopy(asset))
        data = {"schema": 3, "vanilla_sha256": vh, "categories": cat, "menu": menu, "names": names,
                "entries": {f"{k[0]}:{k[1]}": v for k, v in entries.items()}, "category_guids": sorted(cat, key=int),
                "assets_xml": ET.tostring(root, encoding="unicode"), "asset_meta": ASSET_META,
                "known_asset_guids": sorted(KNOWN_ASSET_GUIDS, key=lambda x: (not x.isdigit(), int(x) if x.isdigit() else x))}
        json_write(cached, data); return data

    def unit_extraction(self, unit, materialize=True):
        """Load a content-verified operation cache or parse the unit once and cache it."""
        cache_dir = self.cache / "units"
        key = hashlib.sha1(unit["relpath"].encode()).hexdigest()
        cache_path = cache_dir / f"{key}.json"
        cached = None
        if cache_path.exists():
            try: cached = json.loads(cache_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError): cached = None
        first = find_assets(unit["dir"])
        if cached is not None and first is not None:
            try:
                expected_files = cached["files"]
                if not expected_files or expected_files[0] != first.relative_to(unit["dir"]).as_posix():
                    raise ValueError("asset root changed")
                h = hashlib.sha256(); files = []
                for relative in expected_files:
                    path = case_resolve(unit["dir"], unit["dir"], relative)
                    if path is None: raise ValueError("cached include missing")
                    raw = path.read_bytes()
                    h.update(path.relative_to(unit["dir"]).as_posix().encode()); h.update(raw)
                    files.append(path)
                for missing in cached.get("unresolved", []):
                    base = unit["dir"] / missing.get("base", "")
                    if case_resolve(unit["dir"], base, missing.get("file", "")) is not None:
                        raise ValueError("previously missing include now resolves")
                if h.hexdigest() != cached.get("content_hash"):
                    raise ValueError("content changed")
                files_by_rel = {p.relative_to(unit["dir"]).as_posix(): p for p in files}
                operations = None
                if materialize:
                    operations = [(files_by_rel[item["file"]], ET.fromstring(item["xml"]), item["condition"], item["kind"])
                                  for item in cached["operations"]]
                    for updates in cached.get("metadata_updates", []): ASSET_META.update(updates)
                unit["content_hash"] = cached["content_hash"]
                unit["metadata_updates"] = cached.get("metadata_updates", [])
                unit["unresolved_includes"] = cached.get("unresolved", [])
                return files, operations
            except (KeyError, OSError, ValueError, ET.ParseError):
                pass
        files, operations = collect_includes(unit)
        if unit.get("content_hash") == "no_assets_xml": return files, operations
        records = []
        for file, op, condition, kind in operations:
            records.append({"file": file.relative_to(unit["dir"]).as_posix(), "xml": xml_fragment(op),
                            "condition": condition, "kind": kind})
        json_write(cache_path, {"content_hash": unit["content_hash"],
                                "files": [p.relative_to(unit["dir"]).as_posix() for p in files],
                                "unresolved": unit.get("unresolved_includes", []),
                                "metadata_updates": unit.get("metadata_updates", []), "operations": records})
        return files, operations

    def cached_operations(self, unit, files):
        """Materialize a previously hash-validated cache without rereading source XML."""
        key = hashlib.sha1(unit["relpath"].encode()).hexdigest()
        cached = json.loads((self.cache / "units" / f"{key}.json").read_text(encoding="utf-8"))
        if cached.get("content_hash") != unit.get("content_hash"):
            raise ValueError(f"operation cache changed during incremental scan: {unit['relpath']}")
        files_by_rel = {p.relative_to(unit["dir"]).as_posix(): p for p in files}
        operations = [(files_by_rel[item["file"]], ET.fromstring(item["xml"]), item["condition"], item["kind"])
                      for item in cached["operations"]]
        for updates in cached.get("metadata_updates", []): ASSET_META.update(updates)
        unit["metadata_updates"] = cached.get("metadata_updates", [])
        unit["unresolved_includes"] = cached.get("unresolved", [])
        return operations

    def run(self, only=None, incremental=False, unit=None):
        started = time.monotonic(); base = self.base()
        json_write(self.out / "roots.json", {
            "library": str(self.library),
            "live_roots": [str(path) for path in self.live_roots],
        })
        if unit:
            selected_unit = discover_one(self.library, unit)
            if selected_unit is None:
                for root in self.live_roots:
                    selected_unit = discover_one(root, unit)
                    if selected_unit is not None:
                        break
            units = [selected_unit] if selected_unit else []
            selected = units
        else:
            units = discover(self.library, self.live_roots)
        if not unit and only:
            wanted = set(only)
            selected = [u for u in units if u["mod_id"] in wanted or u["relpath"] in wanted or u["name"] in wanted]
        elif not unit:
            selected = units
        hashes = {}; extracted = {}; semantically_unchanged = set()
        snapshot = self.cache / "unit_hashes.json"
        snapshot_data = json.loads(snapshot.read_text()) if snapshot.exists() else {}
        if isinstance(snapshot_data, dict) and snapshot_data.get("schema") == 1:
            old = snapshot_data.get("unit_hashes", {})
            old_vanilla_sha256 = snapshot_data.get("vanilla_sha256")
        else:
            # Older snapshots contain only the unit hash mapping. They cannot
            # prove that their composed output used the current vanilla menu.
            old = snapshot_data if isinstance(snapshot_data, dict) else {}
            old_vanilla_sha256 = None
        vanilla_changed = old_vanilla_sha256 != base["vanilla_sha256"]
        if incremental:
            for u in units:
                if not u.get("duplicate_active", True):
                    # The loader selects one package per ModID. Inactive duplicate
                    # inputs are not part of the applied XML graph, so avoid parsing
                    # their assets.xml/includes; a null hash denotes this non-input.
                    u["content_hash"] = None
                    hashes[u["relpath"]] = None
                    extracted[u["relpath"]] = ([], [])
                    continue
                cache_key = hashlib.sha1(u["relpath"].encode()).hexdigest()
                cache_path = self.cache / "units" / f"{cache_key}.json"
                try:
                    old_extraction = json.loads(cache_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    old_extraction = None
                files, ops = self.unit_extraction(u, materialize=False)
                hashes[u["relpath"]] = u["content_hash"]
                extracted[u["relpath"]] = (files, ops)
                if old.get(u["relpath"]) != u["content_hash"]:
                    try:
                        new_extraction = json.loads(cache_path.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        new_extraction = None
                    if same_cached_extraction(old_extraction, new_extraction):
                        semantically_unchanged.add(u["relpath"])
            changed = {r for r, h in hashes.items() if old.get(r) != h}
            if not changed and not vanilla_changed:
                report = {"scanner": "menu_scanner", "units_discovered": len(units), "units_processed": 0,
                          "units_changed": 0, "outcomes": {"unchanged_cached": len(units)},
                          "vanilla_changed": False, "elapsed_seconds": round(time.monotonic() - started, 3),
                          "vanilla_sha256": base["vanilla_sha256"], "final_outcomes": []}
                json_write(self.out / "coverage.json", {k: v for k, v in report.items() if k != "elapsed_seconds"})
                self._handoff(report)
                return report
            if changed and not vanilla_changed and changed <= semantically_unchanged:
                # The content hash changed, but parsing proved every loader input
                # and menu-relevant metadata record identical. Preserve the
                # ordered graph and update only the affected source hashes.
                units_by_relpath = {u["relpath"]: u for u in units}
                outputs = {}
                safe = True
                for relpath in changed:
                    unit = units_by_relpath[relpath]
                    output_path = self._unit_output_path(relpath)
                    try:
                        result = json.loads(output_path.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        safe = False
                        break
                    if (result.get("relpath") != relpath or
                        result.get("mod_id") != unit["mod_id"] or
                        result.get("source_name") != unit["name"] or
                        result.get("version") != unit["version"] or
                        result.get("outcome") not in ("applied", "applied_no_menu_delta", "skipped_nonmenu_no_resolved_operations")):
                        safe = False
                        break
                    outputs[relpath] = (output_path, result)
                if safe:
                    for relpath, (output_path, result) in outputs.items():
                        result["content_hash"] = hashes[relpath]
                        json_write(output_path, result)
                    json_write(snapshot, {"schema": 1, "vanilla_sha256": base["vanilla_sha256"], "unit_hashes": hashes})
                    report = {"scanner": "menu_scanner", "units_discovered": len(units), "units_processed": 0,
                              "units_changed": len(changed),
                              "outcomes": {"semantic_noop_cached": len(changed), "unchanged_cached": len(units) - len(changed)},
                              "vanilla_changed": False, "elapsed_seconds": round(time.monotonic() - started, 3),
                              "vanilla_sha256": base["vanilla_sha256"], "final_outcomes": []}
                    json_write(self.out / "coverage.json", {k: v for k, v in report.items() if k != "elapsed_seconds"})
                    self._handoff(report)
                    return report
            # Reapply cached operations in loader order so downstream state and combined lists stay exact.
            # Unchanged units reuse their content-verified parsed-operation cache.
            selected = units
            for u in selected:
                files, ops = extracted[u["relpath"]]
                if ops is None:
                    extracted[u["relpath"]] = (files, self.cached_operations(u, files))
        # Compose the menu in deterministic library order. Conditions are recorded and conservatively applied.
        assets = deepcopy(self._vanilla_assets)
        menu_assets = {g: a for g, a in assets.items() if asset_template(a) in ("ConstructionCategory", "ConstructionMenu")}
        # Most loader units do not alter the construction menu. Keep the current
        # GUID reference set across those units instead of walking every vanilla
        # category's BuildingList for each unit. Any unit with candidate operations
        # invalidates it after its complete operation batch and asset-map refresh.
        cached_menu_guids = menu_referenced_guids(menu_assets)
        baseline = flatten(menu_assets)
        # The menu graph at one unit's end is the next unit's start. Reuse that
        # immutable snapshot instead of flattening the same menu twice per unit.
        current_graph = baseline
        possible_menu_roots = deepcopy(baseline[1])
        possible_roots_diverged = False
        possible_category_children = deepcopy(baseline[0])
        possible_menu_asset_history = {
            guid: category_asset_with_history(asset, possible_category_children.get(guid, []))
            if asset_template(asset) == "ConstructionCategory" else deepcopy(asset)
            for guid, asset in menu_assets.items()
        }
        possible_graph_diverged = False
        current_possible_graph = baseline
        combined = new_combined_accumulator()
        observe_combined_graph(combined, baseline)
        root = ET.Element("AssetList")
        for asset in assets.values(): root.append(asset)
        unit_results = []; cache_dir = self.cache / "units"
        pending_menu_adds = []
        prior_menu_target_assets = defaultdict(list)
        prefetch_executor = None
        prefetch_futures = {}
        next_prefetch = 0
        if self.workers > 1 and not incremental:
            prefetch_executor = ProcessPoolExecutor(
                max_workers=self.workers, mp_context=get_context("fork"),
                initializer=_lower_worker_priority)

            def top_up_prefetch():
                nonlocal next_prefetch
                while len(prefetch_futures) < self.workers * 2 and next_prefetch < len(selected):
                    candidate = selected[next_prefetch]
                    next_prefetch += 1
                    if not candidate.get("duplicate_active", True):
                        continue
                    payload = {key: candidate[key] for key in ("dir", "relpath", "mod_id", "name", "version")}
                    prefetch_futures[candidate["relpath"]] = prefetch_executor.submit(
                        _unit_extraction_worker,
                        (str(self.library), str(self.vanilla), str(self.out), str(self.cache), payload))

            top_up_prefetch()
        for u in selected:
            files, unit_operations = extracted.pop(u["relpath"], (None, None))
            if files is None:
                if not u.get("duplicate_active", True):
                    u["content_hash"] = None
                    files, unit_operations = [], []
                else:
                    future = prefetch_futures.pop(u["relpath"], None)
                    if future is None:
                        files, unit_operations = self.unit_extraction(u)
                    else:
                        result = future.result()
                        u["content_hash"] = result["content_hash"]
                        u["metadata_updates"] = result["metadata_updates"]
                        u["unresolved_includes"] = result["unresolved_includes"]
                        for updates in result["metadata_updates"]: ASSET_META.update(updates)
                        files, unit_operations = result["files"], result["operations"]
                    if prefetch_executor is not None: top_up_prefetch()
            hashes[u["relpath"]] = u["content_hash"]
            if not u.get("duplicate_active", True):
                result = {"mod_id": u["mod_id"], "source_name": u["name"], "version": u["version"],
                          "relpath": u["relpath"], "content_hash": u["content_hash"], "regions": {},
                          "ornament_regions": {}, "changes": {"regions": {}, "ornament_regions": {}},
                          "removed_entries": {}, "moved_entries": {}, "category_paths": {},
                          "conditional_changes": [], "operations": [], "provenance": {},
                          "outcome": "skipped_inactive_duplicate",
                          "reason": f"Duplicate ModID is provided by active unit {u.get('duplicate_selected_relpath', '')}"}
                unit_results.append(result); self._write_unit(result)
                del files, unit_operations
                continue
            outcome = "applied"
            if u["modinfo_error"]: outcome = "skipped_invalid_modinfo"
            elif not files: outcome = "skipped_no_assets_xml"
            else:
                # Preserve every extant asset GUID as a possible menu anchor. Some mods
                # introduce custom menu anchors through ModOps rather than raw Asset
                # blocks, so template-only indexing would discard later valid merges.
                # The live asset map is passed separately as current_asset_guids to
                # operation_may_touch_menu. Do not copy all vanilla GUIDs into this
                # per-unit menu-reference set; menu refs plus current assets and this
                # unit's declared assets cover the same target cases.
                if cached_menu_guids is None:
                    cached_menu_guids = menu_referenced_guids(menu_assets)
                unit_menu_guids = set(cached_menu_guids)
                unit_asset_guids = set()
                unit_anchor_guids = set()
                unit_target_guids = operation_target_guids(unit_operations)
                # Dynamic menu categories can be introduced by an operation before a
                # later GUID-scoped merge refers to them. Keep those targets in the
                # candidate set even when no source Asset block declares the GUID.
                unit_menu_guids.update(dynamic_menu_anchor_guids(unit_operations))
                for _, candidate, _, kind in unit_operations:
                    candidate_assets = [candidate] if kind == "asset" else [x for x in candidate.iter() if local_lower(x.tag) == "asset"]
                    for candidate_asset in candidate_assets:
                        candidate_guid = asset_guid(candidate_asset)
                        if not candidate_guid: continue
                        unit_asset_guids.add(candidate_guid)
                        if asset_template(candidate_asset) in ("ConstructionCategory", "ConstructionMenu"):
                            unit_menu_guids.add(candidate_guid)
                    if kind == "op" and candidate_assets and (candidate.get("Type") or "").casefold() in ("replace", "addprevsibling", "addnextsibling"):
                        unit_anchor_guids.update(g.strip() for g in (candidate.get("GUID") or "").split(",") if g.strip())
                        unit_anchor_guids.update(re.findall(r"GUID\s*=\s*['\"]?(\d+)", candidate.get("Path", ""), re.I))
                candidate_operations = []
                for operation in unit_operations:
                    file, op, cond, kind = operation
                    if kind == "asset":
                        if asset_is_menu_candidate(op, unit_menu_guids, unit_anchor_guids, unit_target_guids):
                            candidate_operations.append(operation)
                    elif operation_may_touch_menu(op, unit_menu_guids, unit_asset_guids, assets):
                        candidate_operations.append(operation)
                if not candidate_operations:
                    empty = {"mod_id": u["mod_id"], "source_name": u["name"], "version": u["version"],
                             "relpath": u["relpath"], "content_hash": u["content_hash"], "regions": {},
                             "ornament_regions": {}, "changes": {"regions": {}, "ornament_regions": {}},
                             "removed_entries": {}, "moved_entries": {}, "category_paths": {},
                             "conditional_changes": [], "operations": [], "provenance": {},
                             "outcome": "skipped_nonmenu_no_resolved_operations"}
                    unit_results.append(empty); self._write_unit(empty)
                    del files, unit_operations
                    continue
                ownstart = current_graph; prov = []
                possible_start = current_possible_graph
                refresh_guids = set()
                needs_full_refresh = False
                for _, candidate, _, kind in candidate_operations:
                    if kind == "asset":
                        guid = asset_guid(candidate)
                        if guid: refresh_guids.add(guid)
                        continue
                    targets = {g.strip() for g in (candidate.get("GUID") or "").split(",") if g.strip()}
                    candidate_path = candidate.get("Path") or candidate.get("Add") or candidate.get("Remove") or candidate.get("Replace") or candidate.get("Merge") or ""
                    targets.update(re.findall(r"GUID\s*=\s*['\"]?(\d+)", candidate_path, re.I))
                    targets.update(g for node in candidate.iter()
                                   if local_lower(node.tag) == "asset" and (g := asset_guid(node)))
                    if targets:
                        refresh_guids.update(targets)
                    else:
                        needs_full_refresh = True
                for file, op, cond, kind in candidate_operations:
                    if kind == "asset":
                        if asset_template(op) in ("ConstructionCategory", "ConstructionMenu"):
                            copied = deepcopy(op); g = asset_guid(copied)
                            if g:
                                copied.set("_menu_scanner_owner", u["mod_id"])
                                copied.set("_menu_scanner_source", file.relative_to(u["dir"]).as_posix())
                                assets[g] = copied; clone_base_category(assets); append_root_asset(root, copied)
                        elif asset_guid(op) in unit_anchor_guids:
                            placeholder = ET.Element("Asset")
                            values = ET.SubElement(placeholder, "Values")
                            standard = ET.SubElement(values, "Standard")
                            ET.SubElement(standard, "GUID").text = asset_guid(op)
                            placeholder.set("_menu_scanner_placeholder", "1")
                            append_root_asset(root, placeholder)
                        continue
                    else:
                        # Candidate selection above already includes all vanilla GUIDs,
                        # all assets declared anywhere in this unit, and every dynamic
                        # menu anchor. Rechecking the same operation against the growing
                        # document repeats XPath/content scans without adding targets.
                        path = op.get("Path") or op.get("Add") or op.get("Merge") or ""
                        guid = op.get("GUID")
                        if guid and not path: path = f"//Asset[Values/Standard/GUID='{guid}']"
                        if not path: path = "//Asset"
                        if os.environ.get("MENU_SCANNER_TRACE"):
                            print(f"{u['relpath']} | {file.relative_to(u['dir']).as_posix()} | {op.get('Type','add')} | {path}", file=sys.stderr, flush=True)
                        operation_type = (op.get("Type") or "add").casefold()
                        operation_targets = [g.strip() for g in (op.get("GUID") or "").split(",") if g.strip()]
                        history_path = (op.get("Path") or op.get("Add") or op.get("Remove") or
                                        op.get("Replace") or op.get("Merge") or "").casefold()
                        history_payload = any(local_lower(node.tag) in ("constructioncategory", "buildinglist", "building", "category")
                                              for node in op.iter())
                        history_sensitive = (not history_path or history_path in (".", "/", "/values") or
                                             any(marker in history_path for marker in ("constructioncategory", "buildinglist")) or
                                             history_payload)
                        if history_sensitive:
                            for target_guid in operation_targets:
                                for target_asset in asset_guid_index(root).get(target_guid, ()):
                                    if asset_template(target_asset) != "ConstructionCategory": continue
                                    merge_category_history(possible_category_children,
                                                           {target_guid: category_children(target_asset)})
                                    possible_menu_asset_history[target_guid] = category_asset_with_history(
                                        target_asset, possible_category_children[target_guid])
                        if operation_type in ("remove", "replace"):
                            for target_guid in operation_targets:
                                for target_asset in asset_guid_index(root).get(target_guid, ()):
                                    if asset_template(target_asset) in ("ConstructionCategory", "ConstructionMenu"):
                                        prior_menu_target_assets[target_guid].append(deepcopy(target_asset))
                        n_before = len(prov)
                        try:
                            projected = apply_asset_collection_add(
                                root, op, cond, u["mod_id"], prov,
                                file.relative_to(u["dir"]).as_posix())
                            if projected is None:
                                applied = apply_op(root, op, cond, u["mod_id"], prov,
                                                   file.relative_to(u["dir"]).as_posix(), unit_anchor_guids)
                            else:
                                applied = projected
                            operation_path = (op.get("Path") or op.get("Add") or "").casefold()
                            recovered = conservative_recover_removed_anchor(
                                root, op, cond, u["mod_id"], prov,
                                file.relative_to(u["dir"]).as_posix(),
                                prior_menu_target_assets, getattr(self, "_vanilla_assets", {}))
                            applied += recovered
                            if history_sensitive and operation_type in ("add", "addprevsibling", "addnextsibling", "replace", "merge"):
                                shadow_path = (op.get("Path") or op.get("Add") or op.get("Merge") or ".")
                                for target_guid in operation_targets:
                                    current_targets = [a for a in asset_guid_index(root).get(target_guid, ())
                                                       if asset_template(a) == "ConstructionCategory"]
                                    for current_target in current_targets:
                                        merge_category_history(possible_category_children,
                                                               {target_guid: category_children(current_target)})
                                        possible_menu_asset_history[target_guid] = category_asset_with_history(
                                            current_target, possible_category_children[target_guid])
                                    historical_target = possible_menu_asset_history.get(target_guid)
                                    if historical_target is None or asset_template(historical_target) != "ConstructionCategory":
                                        continue
                                    relative_path = "./" + shadow_path.lstrip("/") if shadow_path not in ("", ".") else "."
                                    live_matches = []
                                    if current_targets:
                                        try: live_matches = xpath(current_targets[0], relative_path)
                                        except (ValueError, TypeError): live_matches = []
                                    if live_matches:
                                        continue
                                    try: historical_matches = xpath(historical_target, relative_path)
                                    except (ValueError, TypeError): historical_matches = []
                                    if not historical_matches:
                                        continue
                                    shadow_root = ET.Element("AssetList")
                                    shadow_root.append(deepcopy(historical_target))
                                    shadow_op = deepcopy(op)
                                    shadow_op.set("GUID", target_guid)
                                    shadow_records = []
                                    shadow_applied = apply_op(shadow_root, shadow_op, cond, u["mod_id"], shadow_records,
                                                              file.relative_to(u["dir"]).as_posix(), unit_anchor_guids)
                                    shadow_asset = next(iter(asset_guid_index(shadow_root).get(target_guid, ())), None)
                                    if shadow_applied and shadow_asset is not None:
                                        merge_category_history(possible_category_children,
                                                               {target_guid: category_children(shadow_asset)})
                                        possible_menu_asset_history[target_guid] = category_asset_with_history(
                                            shadow_asset, possible_category_children[target_guid])
                            payload_has_menu_item = any(
                                local_lower(node.tag) in ("building", "category") and
                                (node.text or "").strip().isdigit()
                                for node in op.iter())
                            missing_targets = [g for g in operation_targets if g not in asset_guid_index(root)]
                            if (applied == 0 and len(prov) == n_before and missing_targets and
                                operation_type in ("add", "addprevsibling", "addnextsibling") and
                                any(marker in operation_path for marker in MENU_PATH_MARKERS) and
                                payload_has_menu_item):
                                # A menu add can precede its category provider when a
                                # LoadAfter cycle leaves order undefined. Preserve that
                                # candidate and re-evaluate it after composition; this
                                # intentional superset is safe for hide-set consumers.
                                pending_menu_adds.append({
                                    "unit_id": u["mod_id"], "relpath": u["relpath"],
                                    "unit_name": u["name"], "unit_version": u["version"],
                                    "file": file.relative_to(u["dir"]).as_posix(),
                                    "condition": cond, "op": deepcopy(op),
                                    "targets": operation_targets,
                                })
                        except Exception as exc: prov.append({"unit_id": u["mod_id"], "outcome": "operation_error", "detail": str(exc)[:160], "path": path})
                        if len(prov) > n_before: prov[-1]["file"] = file.relative_to(u["dir"]).as_posix()
                sync_asset_maps(assets, menu_assets, root, None if needs_full_refresh else refresh_guids)
                clone_base_category(assets, root)
                # Candidate operations are conservatively selected, so even a
                # no-delta batch may have changed a menu asset's referenced GUIDs.
                # Defer the rebuild until a later unit actually needs the set.
                cached_menu_guids = None
                after = flatten(menu_assets)
                merge_menu_root_history(possible_menu_roots, after[1])
                history_refresh_guids = None if needs_full_refresh else refresh_guids
                if history_refresh_guids is None:
                    merge_category_history(possible_category_children, after[0])
                else:
                    merge_category_history(possible_category_children,
                                           {guid: after[0][guid] for guid in history_refresh_guids
                                            if guid in after[0]})
                history_assets = (menu_assets.items() if history_refresh_guids is None else
                                  ((guid, menu_assets[guid]) for guid in history_refresh_guids
                                   if guid in menu_assets))
                for historical_guid, historical_asset in history_assets:
                    if asset_template(historical_asset) == "ConstructionCategory":
                        possible_menu_asset_history[historical_guid] = category_asset_with_history(
                            historical_asset, possible_category_children.get(historical_guid, []))
                    elif asset_template(historical_asset) == "ConstructionMenu":
                        possible_menu_asset_history[historical_guid] = deepcopy(historical_asset)
                possible_roots_diverged = possible_menu_roots != after[1]
                possible_graph_diverged = (possible_roots_diverged or
                                           possible_category_children != after[0])
                possible_after = (flatten(menu_assets, possible_menu_roots, possible_category_children)
                                  if possible_graph_diverged else after)
                current_graph = after
                current_possible_graph = possible_after
                delta = diff_graph(ownstart, after)
                possible_delta = (diff_graph(possible_start, possible_after)
                                  if possible_graph_diverged or possible_start is not ownstart else delta)
                prior_root_additions = {"regions": {}, "ornament_regions": {}}
                for change_key in ("regions", "ornament_regions"):
                    for region, possible_changes in possible_delta[change_key].items():
                        actual_changes = delta[change_key].get(region, {})
                        extra_added = sorted(set(possible_changes["added"]) - set(actual_changes.get("added", ())), key=int)
                        extra_categories = sorted(set(possible_changes["categories_attached"]) -
                                                  set(actual_changes.get("categories_attached", ())), key=int)
                        if extra_added or extra_categories:
                            prior_root_additions[change_key][region] = {
                                "added": extra_added, "categories_attached": extra_categories,
                            }
                        existing = delta[change_key].setdefault(region, {
                            "added": [], "removed": [], "moved": [], "categories_attached": [], "categories_detached": []})
                        for field in ("added", "categories_attached"):
                            existing[field] = sorted(set(existing[field]) | set(possible_changes[field]), key=int)
                observe_combined_graph(combined, possible_after)
                if not any(delta[k] for k in delta) and prov: outcome = "applied_no_menu_delta"
                if not prov and not any(delta[k] for k in delta): outcome = "skipped_nonmenu_no_resolved_operations"
                regions = {r: sorted(set(v["added"] + v["categories_attached"]), key=int) for r, v in delta["regions"].items()}
                ornaments = {r: sorted(set(v["added"] + v["categories_attached"]), key=int) for r, v in delta["ornament_regions"].items()}
                category_paths = {}
                for kind, sink in (("build", delta["regions"]), ("ornament", delta["ornament_regions"])):
                    for region, change in sink.items():
                        graph = leaves(possible_after[0], possible_after[1], kind).get(region, {})
                        for guid in change["added"] + change["categories_attached"]:
                            category_paths[f"{region}:{guid}"] = graph.get("paths", {}).get(guid, [])
                added_guids = {g for group in (delta["regions"], delta["ornament_regions"]) for v in group.values() for g in v["added"]}
                prov_map = {}
                if added_guids:
                    for category in menu_assets.values():
                        if asset_template(category) != "ConstructionCategory": continue
                        for item in category.iter():
                            if local_lower(item.tag) != "item": continue
                            building = child(item, "Building")
                            guid = (building.text or "").strip() if building is not None else ""
                            source = item.get("_menu_scanner_source") or building.get("_menu_scanner_source") if building is not None else None
                            if guid in added_guids and source: prov_map[guid] = source
                result = {"mod_id": u["mod_id"], "source_name": u["name"], "version": u["version"],
                          "relpath": u["relpath"], "content_hash": u["content_hash"], "regions": regions,
                          "ornament_regions": ornaments, "changes": delta,
                          "removed_entries": {r: v["removed"] for r, v in delta["regions"].items() if v["removed"]},
                          "moved_entries": {r: v["moved"] for r, v in delta["regions"].items() if v["moved"]},
                          "category_paths": category_paths, "conditional_changes": [p for p in prov if p.get("condition")],
                          "operations": prov, "provenance": prov_map, "outcome": outcome}
                if any(prior_root_additions.values()):
                    result["possible_additions_from_prior_menu_roots"] = {
                        "by_mode": prior_root_additions,
                        "reason": "menu roots or category children appeared earlier in selected loader order and were later removed; retained for optional-mod hide-set coverage",
                    }
                unit_results.append(result); self._write_unit(result)
                del files, unit_operations
                continue
            reason = u["modinfo_error"] if outcome == "skipped_invalid_modinfo" else "No loader assets.xml found"
            unit_results.append({"mod_id": u["mod_id"], "source_name": u["name"], "version": u["version"], "relpath": u["relpath"], "content_hash": u["content_hash"], "regions": {}, "ornament_regions": {}, "changes": {"regions": {}, "ornament_regions": {}}, "removed_entries": {}, "moved_entries": {}, "category_paths": {}, "conditional_changes": [], "operations": [], "provenance": {}, "outcome": outcome, "reason": reason})
            self._write_unit(unit_results[-1])
            del files, unit_operations
        if prefetch_executor is not None:
            prefetch_executor.shutdown(wait=True)
        # Keep additions whose explicit menu-category target is defined only by
        # a later provider. This is a conservative hide-set superset for loader
        # dependency cycles (documented as undefined ordering), not a claim that
        # the loader applied the operation in this exact order.
        results_by_relpath = {result["relpath"]: result for result in unit_results}
        for pending in pending_menu_adds:
            if not any(g in menu_assets and asset_template(menu_assets[g]) == "ConstructionCategory"
                       for g in pending["targets"]):
                continue
            before = flatten(menu_assets)
            possible_before = current_possible_graph
            deferred_prov = []
            applied = apply_op(root, pending["op"], pending["condition"], pending["unit_id"],
                               deferred_prov, pending["file"])
            if not applied or not deferred_prov:
                continue
            sync_asset_maps(assets, menu_assets, root)
            clone_base_category(assets, root)
            after = flatten(menu_assets)
            merge_menu_root_history(possible_menu_roots, after[1])
            merge_category_history(possible_category_children, after[0])
            possible_roots_diverged = possible_menu_roots != after[1]
            possible_graph_diverged = (possible_roots_diverged or
                                       possible_category_children != after[0])
            possible_after = (flatten(menu_assets, possible_menu_roots, possible_category_children)
                              if possible_graph_diverged else after)
            current_graph = after
            current_possible_graph = possible_after
            delta = diff_graph(before, after)
            possible_delta = (diff_graph(possible_before, possible_after)
                              if possible_graph_diverged or possible_before is not before else delta)
            for change_key in ("regions", "ornament_regions"):
                for region, possible_changes in possible_delta[change_key].items():
                    existing = delta[change_key].setdefault(region, {
                        "added": [], "removed": [], "moved": [], "categories_attached": [], "categories_detached": []})
                    for field in ("added", "categories_attached"):
                        existing[field] = sorted(set(existing[field]) | set(possible_changes[field]), key=int)
            if not any(delta[k] for k in delta):
                continue
            source_result = results_by_relpath[pending["relpath"]]
            record = deferred_prov[-1]
            record["conservative_loader_order"] = True
            record["reason"] = "menu target appeared later; retained because LoadAfter cycle ordering is undefined"
            source_result["operations"].append(record)
            source_result.setdefault("possible_menu_additions", []).append({
                "target_guids": pending["targets"], "condition": pending["condition"] or None,
                "reason": record["reason"],
            })
            if pending["condition"]:
                source_result["conditional_changes"].append(record)
            for change_key, region_key in (("regions", "regions"), ("ornament_regions", "ornament_regions")):
                for region, changes in delta[change_key].items():
                    existing = source_result["changes"][region_key].setdefault(region, {
                        "added": [], "removed": [], "moved": [], "categories_attached": [], "categories_detached": []})
                    for field in ("added", "removed", "moved", "categories_attached", "categories_detached"):
                        existing[field] = list(existing[field]) + [item for item in changes[field] if item not in existing[field]]
                        if field in ("added", "removed", "categories_attached", "categories_detached"):
                            existing[field].sort(key=int)
                    if change_key == "regions":
                        source_result["regions"][region] = sorted(
                            set(source_result["regions"].get(region, [])) |
                            set(changes["added"]) | set(changes["categories_attached"]), key=int)
                    else:
                        source_result["ornament_regions"][region] = sorted(
                            set(source_result["ornament_regions"].get(region, [])) |
                            set(changes["added"]) | set(changes["categories_attached"]), key=int)
                    graph = leaves(possible_after[0], possible_after[1], "build" if change_key == "regions" else "ornament").get(region, {})
                    for guid in changes["added"] + changes["categories_attached"]:
                        source_result["category_paths"][f"{region}:{guid}"] = graph.get("paths", {}).get(guid, [])
                    if changes["removed"]:
                        source_result["removed_entries"].setdefault(region, []).extend(changes["removed"])
                    if changes["moved"]:
                        source_result["moved_entries"].setdefault(region, []).extend(changes["moved"])
            source_result["outcome"] = "applied_conservatively_possible_menu_addition"
            self._write_unit(source_result)
            observe_combined_graph(combined, possible_after)
        # Always form the combined live graph from the whole source library when doing a full scan.
        if not only and not incremental:
            final = flatten(menu_assets, possible_menu_roots, possible_category_children)
            self._combined(base, final, combined)
            json_write(snapshot, {"schema": 1, "vanilla_sha256": base["vanilla_sha256"], "unit_hashes": hashes})
        else:
            # selected mode still writes complete base lists; aggregate only available selected deltas.
            self._combined(base, flatten(menu_assets, possible_menu_roots, possible_category_children), combined)
            if incremental:
                json_write(snapshot, {"schema": 1, "vanilla_sha256": base["vanilla_sha256"], "unit_hashes": hashes})
        statuses = defaultdict(int)
        for x in unit_results: statuses[x["outcome"]] += 1
        report = {"scanner": "menu_scanner", "units_discovered": len(units), "units_processed": len(selected),
                  "units_changed": len(changed) if incremental else len(selected),
                  "vanilla_changed": vanilla_changed if incremental else False,
                  "outcomes": dict(sorted(statuses.items())), "elapsed_seconds": round(time.monotonic() - started, 3),
                  "vanilla_sha256": base["vanilla_sha256"], "final_outcomes": [{"relpath": x["relpath"], "outcome": x["outcome"], "reason": x.get("reason", "completed menu extraction")} for x in unit_results]}
        # Wall-clock timing is returned/printed for measurement, not persisted in
        # the deterministic result tree used by the full-run byte comparison.
        json_write(self.out / "coverage.json", {k: v for k, v in report.items() if k != "elapsed_seconds"})
        self._handoff(report)
        return report

    def _apply_unit(self, assets, unit, files, operations=None):
        prov = []; root = ET.Element("AssetList")
        for a in assets.values(): root.append(a)
        if operations is None: _, operations = collect_includes(unit)
        for file, op, cond, kind in operations:
            source = file.relative_to(unit["dir"]).as_posix()
            if kind == "asset":
                if asset_template(op) in ("ConstructionCategory", "ConstructionMenu"):
                    c = deepcopy(op); g = asset_guid(c)
                    if g:
                        c.set("_menu_scanner_owner", unit["mod_id"]); c.set("_menu_scanner_source", source)
                        assets[g] = c; clone_base_category(assets); append_root_asset(root, c)
            else:
                apply_op(root, op, cond, unit["mod_id"], prov, source)
        assets.clear(); assets.update({asset_guid(a): a for a in root if asset_guid(a)})

    def _write_unit(self, result):
        json_write(self._unit_output_path(result["relpath"]), result)

    def _unit_output_path(self, relpath):
        name = re.sub(r"[^A-Za-z0-9_.-]+", "_", relpath).strip("_")[:130]
        key = hashlib.sha1(relpath.encode()).hexdigest()[:10]
        return self.out / "mods" / f"{name}_{key}.json"

    def _combined(self, base, final, accumulated=None):
        categories, menu, names = final
        if accumulated is None:
            accumulated = new_combined_accumulator()
            observe_combined_graph(accumulated, final)
        rows = combined_rows(accumulated)
        for mode in ("build", "ornament"):
            json_write(self.out / "combined" / f"{mode}_regions.json", rows[mode])
        json_write(self.out / "combined" / "categories.json", {
            "guids": sorted(categories, key=int), "names": names, "menu": menu,
            "menu_root_scope": "union of roots observed during this scan; conservative hide-set superset",
            "category_membership_scope": "union of category children observed during this scan; conservative optional-mod hide-set superset",
        })
        json_write(self.out / "combined" / "vanilla_base.json", {"vanilla_sha256": base["vanilla_sha256"], "menu": base["menu"], "entries": base["entries"], "category_guids": base["category_guids"]})

    def _handoff(self, report):
        p = self.out / "run_summary.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# Menu scanner handoff\n\n"
                     "All status statements below are **CONFIRMED** by this run's `coverage.json`.\n\n"
                     f"- Units discovered: {report['units_discovered']}\n"
                     f"- Units processed: {report['units_processed']}\n"
                     f"- Outcomes: `{json.dumps(report['outcomes'], sort_keys=True)}`\n"
                     f"- Vanilla SHA-256: `{report['vanilla_sha256']}`\n\n"
                     "Engine limitations and answer-key comparison are recorded as pending until separately measured.\n", encoding="utf-8")


def _lower_worker_priority():
    """Keep extraction workers within the owner's low-priority CPU budget."""
    try:
        os.nice(19)
    except OSError:
        pass


def _unit_extraction_worker(payload):
    library, vanilla, out, cache, unit_data = payload
    unit = dict(unit_data)
    unit["dir"] = Path(unit["dir"])
    scanner = MenuScanner(library=library, vanilla=vanilla, out=out, cache=cache, workers=1)
    files, operations = scanner.unit_extraction(unit)
    return {"content_hash": unit.get("content_hash"),
            "metadata_updates": unit.get("metadata_updates", []),
            "unresolved_includes": unit.get("unresolved_includes", []),
            "files": files, "operations": operations}


def scan_cli(argv=None):
    p = argparse.ArgumentParser(description="Fast menu-only ModOp scanner")
    p.add_argument("--library", type=Path, default=LIBRARY); p.add_argument("--vanilla", type=Path, default=VANILLA)
    p.add_argument("--out", type=Path, default=OUT); p.add_argument("--cache", type=Path, default=CACHE)
    p.add_argument("--live-root", type=Path, action="append", default=[],
                   help="extra live mod folder whose copies outrank the library snapshot; repeatable")
    p.add_argument("--no-live-roots", action="store_true",
                   help="do not auto-detect the game's live mod.io/Documents mod folders")
    p.add_argument("--only", action="append", help="ModID, source name or relpath; repeatable")
    p.add_argument("--unit", help="one ModID, source name or relpath")
    p.add_argument("--incremental", action="store_true")
    p.add_argument("--workers", type=int, default=4, help="1-4 low-priority extraction workers (default: 4)")
    a = p.parse_args(argv)
    live_roots = list(a.live_root)
    if not live_roots and not a.no_live_roots and a.library.resolve() == LIBRARY.resolve():
        live_roots = default_live_roots()
    report = MenuScanner(a.library, a.vanilla, a.out, a.cache, workers=a.workers,
                         live_roots=live_roots).run(a.only, a.incremental, a.unit)
    print(json.dumps(report, indent=2, sort_keys=True)); return 0


if __name__ == "__main__": sys.exit(scan_cli())
