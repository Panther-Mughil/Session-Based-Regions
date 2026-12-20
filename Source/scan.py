"""Session Based Regions - installed-mod construction-menu scanner.

Reads mod folders offline and attributes every construction-menu addition to
either a registered session or the region's menu:

  * an addition inside a registered session's category, or a new tab anchored
    on one, belongs to that session (`session_additions`);
  * an addition inside a region's tier tab, or a new tab in the region menu,
    belongs to the region (its `from_scan` contribution);
  * an item explicitly inserted into a region tab's `BuildingList` belongs to
    that region even when the same GUID is also in another region's menu.

Provenance lives in `configs/mods/<mod_id>.json`: one file per source mod,
holding that mod's per-region contribution and the GUID - source path map.
The region's hand-maintained `base_items` and `curated` stay in
`configs/regions/<key>.json`; the generator derives `menu_items` from all
three. The scanner never writes the registry or the region files.

Nested categories are expanded to their leaves, once per owning region: a GUID
may belong to every region whose tab it is inserted into, so a chain that sits
in both a modded region's menu and a vanilla tab is recorded in both. A GUID
declared by a session (its `categories` or `items`) always wins, so a scanned
base tab can never hide a session's own content.

The library is standalone. It does not import the reference scanner in
Projects/Public/Anno_Session_Regions; its discovery, ModOp reading and category
expansion are copied and adapted here. It reads mod folders and vanilla
assets.xml only. It writes no XML or Lua and allocates no GUIDs.

Usage:
  python3 -I scan.py --registry configs/registry.json \
      --game-dir "<Anno 1800 install>" \
      --assets "<extracted vanilla>/data/config/export/main/asset/assets.xml"

  python3 -I scan.py ... --json     # machine-readable report
  python3 -I scan.py ... --write    # write configs/mods/*.json (offline)

The scanner-output folder defaults to `configs/mods/` beside the registry.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# -I keeps the script directory off sys.path, so add our own sibling module
# explicitly. This is project code, not untrusted input.
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import generate  # noqa: E402

SCHEMA_VERSION = 1
ADD_TYPES = {"add", "addnextsibling", "addprevsibling", "insert", "merge"}
REPLACE_TYPES = {"replace"}
REMOVE_TYPES = {"remove"}
# An op that can put a new item into a menu: the add family plus `replace`,
# which swaps one BuildingList entry for another (a mod category, usually).
MENU_WRITE_TYPES = ADD_TYPES | REPLACE_TYPES
SKIP_DIRS = {"_untrusted", ".git", "__pycache__", "node_modules", ".pytest_cache"}
MODIO_APP_ID = "4169"
STEAM_APP_ID = "916440"

DEFAULT_REGISTRY = Path(__file__).resolve().parent / "configs" / "registry.json"

SELECTOR_RE = re.compile(r"(?:Category|Building)\s*=\s*['\"]?(\d+)", re.I)
# A selector element that names a parent list entry: `Item[Building='1234']`.
# Used to find the owning category of a ModOp that carries no GUID anchor.
ITEM_SELECTOR_RE = re.compile(
    r"Item\s*\[\s*(Building|Category)\s*=\s*['\"]?(\d+)", re.I
)
MODOP_TAG_RE = re.compile(r"<ModOp\b")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def region_path_re(keys: list[str] | tuple[str, ...]):
    """A `RegionMenu/<key>` matcher built from the registry's declared keys.

    Longest key first so a prefix key cannot swallow a longer one.
    """
    ordered = sorted(keys, key=len, reverse=True)
    alternation = "|".join(re.escape(key) for key in ordered)
    return re.compile(rf"RegionMenu/({alternation})(?:/|$)", re.I)


class ScanError(Exception):
    """A problem the owner can fix."""


# ---------------------------------------------------------------------------
# Mod roots - copied from the reference scanner and kept standalone.


def wine_drive_c_roots() -> list[Path]:
    home = Path.home()
    roots: list[Path] = []
    for prefix in (
        home / ".steam/steam/steamapps/compatdata" / STEAM_APP_ID / "pfx",
        home / ".local/share/Steam/steamapps/compatdata" / STEAM_APP_ID / "pfx",
        home
        / ".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/compatdata"
        / STEAM_APP_ID
        / "pfx",
    ):
        drive_c = prefix / "drive_c"
        if drive_c.is_dir():
            roots.append(drive_c)
    for drive_c in (home / ".wine/drive_c",):
        if drive_c.is_dir():
            roots.append(drive_c)
    games = home / "Games"
    if games.is_dir():
        roots.extend(path for path in games.glob("*/drive_c") if path.is_dir())
    return roots


def documents_roots() -> list[Path]:
    home = Path.home()
    candidates: list[Path] = []
    if os.name == "nt":
        candidates.append(
            Path(os.environ.get("USERPROFILE", home)) / "Documents/Anno 1800/mods"
        )
    else:
        candidates.append(home / "Documents/Anno 1800/mods")
        for drive_c in wine_drive_c_roots():
            users = drive_c / "users"
            if users.is_dir():
                candidates.extend(
                    path / "Documents/Anno 1800/mods"
                    for path in users.iterdir()
                    if path.is_dir()
                )
    return [path for path in candidates if path.is_dir()]


def modio_roots() -> list[Path]:
    candidates: list[Path] = []
    if os.name == "nt":
        candidates.append(Path(f"C:/users/Public/mod.io/{MODIO_APP_ID}/mods"))
    for drive_c in wine_drive_c_roots():
        candidates.append(drive_c / f"users/Public/mod.io/{MODIO_APP_ID}/mods")
    return [path for path in candidates if path.is_dir()]


def install_roots(game_dir: str | None) -> list[Path]:
    candidates: list[Path] = []
    if game_dir:
        candidates.append(Path(game_dir) / "mods")
    env = os.environ.get("ANNO_GAME_DIR")
    if env:
        candidates.append(Path(env) / "mods")
    return [path for path in candidates if path.is_dir()]


def resolve_roots(
    game_dir: str | None,
    mods_root: list[str] | None = None,
    documents: str | None = None,
    modio: str | None = None,
    autodetect: bool = True,
) -> tuple[list[Path], list[Path]]:
    explicit: list[Path] = []
    for raw in mods_root or []:
        explicit.append(Path(raw))
    if documents:
        explicit.append(Path(documents))
    if modio:
        explicit.append(Path(modio))
    if game_dir:
        explicit.append(Path(game_dir) / "mods")

    candidates = list(explicit)
    if autodetect:
        candidates.extend(documents_roots())
        candidates.extend(modio_roots())
        candidates.extend(install_roots(game_dir))

    found: list[Path] = []
    missing: list[Path] = []
    seen: set[str] = set()
    for path in candidates:
        try:
            key = str(path.resolve()) if path.exists() else str(path)
        except OSError:
            key = str(path)
        if key in seen:
            continue
        seen.add(key)
        (found if path.is_dir() else missing).append(path)
    return found, missing


def read_activations(root: Path) -> set[str]:
    path = root / "activations.json"
    if not path.exists():
        return set()
    try:
        data = json.loads(read_json_text(path))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return set()
    values = data.get("disabledIds", []) if isinstance(data, dict) else []
    return {str(value) for value in values}


def mod_name(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("English") or next(iter(value.values()), "") or "")
    return ""


def version_key(version: str) -> tuple:
    parts = re.split(r"[^0-9]+", version)
    return tuple(int(part) for part in parts if part.isdigit())


def read_json_text(path: Path) -> str:
    """Decode a mod manifest that is not guaranteed to be UTF-8.

    Mod authors on Windows routinely save `modinfo.json` as cp1252, so a strict
    UTF-8 read raises `UnicodeDecodeError` before any menu op is seen. Try UTF-8
    first, then fall back to cp1252 (a superset of latin-1) so the folder is
    still discovered; an unparseable result is handled by the JSON catch.
    """
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def discover_mods(roots: list[Path]) -> tuple[list[dict], list[str]]:
    mods: list[dict] = []
    warnings: list[str] = []
    queue = list(roots)
    seen_roots: set[str] = set()
    while queue:
        root = queue.pop(0)
        try:
            resolved = str(root.resolve())
        except OSError:
            resolved = str(root)
        if resolved in seen_roots:
            continue
        seen_roots.add(resolved)
        disabled = read_activations(root)
        seen_dirs: set[str] = set()
        manifest_dirs: list[str] = []
        asset_roots: list[tuple[Path, str]] = []
        for dirpath, dirnames, filenames in os.walk(root, followlinks=True):
            current = Path(dirpath)
            try:
                resolved_dir = str(current.resolve())
            except OSError:
                resolved_dir = str(current)
            if resolved_dir in seen_dirs:
                dirnames[:] = []
                continue
            seen_dirs.add(resolved_dir)
            dirnames[:] = sorted(name for name in dirnames if name not in SKIP_DIRS)
            # Windows ignores filename case, so a mod shipped as `modinfo.Json`
            # or `Modinfo.json` loads in game but would be skipped here on Linux.
            manifest = next(
                (name for name in filenames if name.lower() == "modinfo.json"),
                None,
            )
            if manifest is not None:
                manifest_dirs.append(resolved_dir)
                try:
                    data = json.loads(read_json_text(current / manifest))
                except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
                    warnings.append(f"could not read {current / manifest}: {error}")
                    continue
                if not isinstance(data, dict):
                    warnings.append(f"{current / manifest} is not an object")
                    continue
                mod_id = str(data.get("ModID") or current.name)
                if not data.get("ModID"):
                    warnings.append(f"{current} has no ModID; using the folder name")
                mods.append(
                    {
                        "path": current,
                        "root": root,
                        "mod_id": mod_id,
                        "version": str(data.get("Version", "0")),
                        "name": mod_name(data.get("ModName")) or mod_id,
                        "disabled": current.name.startswith("-") or mod_id in disabled,
                    }
                )
            asset_dir = current / "data" / "config" / "export" / "main" / "asset"
            if asset_dir.is_dir():
                asset_roots.append((current, resolved_dir))
            for name in filenames:
                if name.lower().endswith(".lnk"):
                    try:
                        target = (current / name).read_text(
                            encoding="utf-8", errors="ignore"
                        ).strip()
                    except OSError:
                        continue
                    if target:
                        link = Path(target)
                        if not link.is_absolute():
                            link = (current / link).resolve()
                        if link.is_dir():
                            queue.append(link)
                elif name.lower().endswith(".zip") and current == root:
                    warnings.append(
                        f"{current / name}: zip mods are not scanned; extract the folder"
                    )
        # A manual-install bundle ships `data/...` trees with no manifest, so the
        # loader would ignore it; the library still holds menu content there.
        # Register the topmost manifest-less asset root per tree once, using its
        # folder name as the mod id (the same fallback used for a ModID-less
        # manifest). An inner candidate is skipped: the outer walk already reads
        # it, because `xml_files` stops only at a nested manifest.
        registered: list[str] = []
        for candidate, cand_resolved in sorted(
            asset_roots, key=lambda item: len(item[1])
        ):
            if cand_resolved in registered:
                continue
            if any(
                cand_resolved == m or cand_resolved.startswith(m + os.sep)
                for m in manifest_dirs
            ):
                continue
            if any(
                cand_resolved != r and cand_resolved.startswith(r + os.sep)
                for r in registered
            ):
                continue
            registered.append(cand_resolved)
            mod_id = candidate.name
            mods.append(
                {
                    "path": candidate,
                    "root": root,
                    "mod_id": mod_id,
                    "version": "0",
                    "name": mod_id,
                    "disabled": candidate.name.startswith("-") or mod_id in disabled,
                }
            )
    return mods, warnings


def dedupe_mods(mods: list[dict]) -> tuple[list[dict], list[str]]:
    warnings: list[str] = []
    chosen: dict[str, dict] = {}
    order: list[str] = []
    for mod in mods:
        mod_id = mod["mod_id"]
        if mod_id not in chosen:
            chosen[mod_id] = mod
            order.append(mod_id)
            continue
        old = chosen[mod_id]
        old_key = version_key(old["version"])
        new_key = version_key(mod["version"])
        if new_key > old_key:
            warnings.append(
                f"{mod_id}: using version {mod['version']} from {mod['root']} "
                f"instead of {old['version']} from {old['root']}"
            )
            chosen[mod_id] = mod
        elif new_key == old_key:
            warnings.append(
                f"{mod_id}: version {mod['version']} appears in more than one "
                f"folder; last scanned wins ({mod['root']})"
            )
            chosen[mod_id] = mod
        else:
            warnings.append(
                f"{mod_id}: ignoring older version {mod['version']} from {mod['root']}"
            )
    return [chosen[mod_id] for mod_id in order], warnings


# ---------------------------------------------------------------------------
# XML reading


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def text_of(element: ET.Element, path: str) -> str:
    return (element.findtext(path) or "").strip()


def as_digits(value: object) -> str | None:
    """A real asset GUID. Zero is a sentinel some mods use for empty slots,
    not an asset, so it is rejected here."""
    text = str(value).strip()
    if not text.isdigit():
        return None
    number = int(text)
    return str(number) if number > 0 else None


def xml_files(mod_path: Path) -> list[Path]:
    files: list[Path] = []
    seen_dirs: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(mod_path, followlinks=True):
        current = Path(dirpath)
        try:
            resolved_dir = str(current.resolve())
        except OSError:
            resolved_dir = str(current)
        if resolved_dir in seen_dirs:
            dirnames[:] = []
            continue
        seen_dirs.add(resolved_dir)
        if current != mod_path and any(
            name.lower() == "modinfo.json" for name in filenames
        ):
            dirnames[:] = []
            continue
        dirnames[:] = sorted(name for name in dirnames if name not in SKIP_DIRS)
        files.extend(
            current / name
            for name in sorted(filenames)
            if name.lower().endswith(".xml")
        )
    return files


def category_children(asset: ET.Element) -> list[str]:
    children: list[str] = []
    for node in asset.iter():
        if local_name(node.tag) not in ("Building", "Category"):
            continue
        value = as_digits(node.text)
        if value:
            children.append(value)
    return list(dict.fromkeys(children))


def parse_construction_asset(asset: ET.Element, source_mod: str) -> dict | None:
    if text_of(asset, "Template") != "ConstructionCategory":
        return None
    standard = asset.find("Values/Standard")
    if standard is None:
        return None
    guid = as_digits(standard.findtext("GUID"))
    if not guid:
        return None
    return {
        "guid": guid,
        "name": (standard.findtext("Name") or "").strip(),
        "children": category_children(asset),
        "source_mod": source_mod,
    }


def parse_menu_regions(menu_asset: ET.Element) -> dict[str, dict]:
    regions: dict[str, dict] = {}
    region_menu = menu_asset.find("Values/ConstructionMenu/RegionMenu")
    if region_menu is None:
        return regions
    for node in list(region_menu):
        key = local_name(node.tag)
        if not key:
            continue
        categories: set[str] = set()
        for item in node.iter():
            if local_name(item.tag) == "Category":
                value = as_digits(item.text)
                if value:
                    categories.add(value)
        tier_tabs: set[str] = set()
        tier = node.find("CategoryMode/Tier/Categories")
        if tier is not None:
            for item in tier.findall("Item"):
                value = as_digits(item.findtext("Category"))
                if value:
                    tier_tabs.add(value)
        # Decoration lives under OrnamentsMode, not the building tiers. Collect
        # its categories separately so the scanner can keep ornament content
        # out of a region's build menu (the owner's ornament ruling).
        ornament_categories: set[str] = set()
        ornament = node.find("OrnamentsMode")
        if ornament is not None:
            for item in ornament.iter():
                if local_name(item.tag) != "Category":
                    continue
                value = as_digits(item.text)
                if value:
                    ornament_categories.add(value)
        regions[key] = {
            "tier_tabs": frozenset(tier_tabs),
            "categories": frozenset(categories),
            "ornament_categories": frozenset(ornament_categories),
        }
    return regions


def load_vanilla(assets_path: Path) -> tuple[dict[str, dict], dict[str, str], dict[str, dict]]:
    """Return (ConstructionCategory definitions, GUID -> name, menu regions)."""
    categories: dict[str, dict] = {}
    names: dict[str, str] = {}
    menu_regions: dict[str, dict] = {}
    for _event, element in ET.iterparse(assets_path, events=("end",)):
        if local_name(element.tag) != "Asset":
            continue
        template = text_of(element, "Template")
        standard = element.find("Values/Standard")
        guid = as_digits(standard.findtext("GUID")) if standard is not None else None
        if guid:
            name = (standard.findtext("Name") or "").strip()
            if name:
                names[guid] = name
            if template == "ConstructionCategory":
                categories[guid] = {
                    "guid": guid,
                    "name": name,
                    "children": category_children(element),
                    "source_mod": "vanilla",
                }
            elif template == "ConstructionMenu":
                parsed = parse_menu_regions(element)
                if parsed:
                    menu_regions = parsed
        element.clear()
    return categories, names, menu_regions


def op_menu_categories(element: ET.Element, path: str) -> dict[str, dict]:
    """Region-menu subtrees carried by one ModOp, keyed by region key.

    Two shapes are legal and both are read:
      * the region key is an element under a `<RegionMenu>` element
        (Return to the Orient's `merge` op);
      * the path already points at `.../RegionMenu` and the region key is a
        direct child of the ModOp (New Horizons' `add` op).

    Each region entry separates `categories` (a construction tab) from
    `ornaments` (an entry under `OrnamentsMode`). The distinction matters: a
    vanilla ornament category can still be a construction tab in a modded
    region, and the reverse must never put decoration into a hide set. Only
    `<Category>` GUIDs are collected; pin buttons carry buildings and are
    ignored.
    """
    found: dict[str, dict[str, set[str]]] = {}

    def collect(node: ET.Element, key: str) -> None:
        bucket = found.setdefault(
            key, {"categories": set(), "ornaments": set()})
        for child in list(node):
            target = (
                "ornaments"
                if local_name(child.tag) == "OrnamentsMode"
                else "categories"
            )
            for item in child.iter():
                if local_name(item.tag) != "Category":
                    continue
                value = as_digits(item.text)
                if value:
                    bucket[target].add(value)

    for node in element.iter():
        if local_name(node.tag) != "RegionMenu":
            continue
        for child in list(node):
            collect(child, local_name(child.tag))
    if path.rstrip("/").lower().endswith("regionmenu"):
        for child in list(element):
            key = local_name(child.tag)
            if key in ("Item", "Config", "Values"):
                continue
            collect(child, key)
    return {
        key: {
            "categories": sorted(bucket["categories"], key=int),
            "ornaments": sorted(bucket["ornaments"], key=int),
        }
        for key, bucket in found.items()
        if bucket["categories"] or bucket["ornaments"]
    }


def parse_op(element: ET.Element, mod: dict, file_path: Path) -> dict:
    op = {
        "mod_id": mod["mod_id"],
        "package_mod": mod.get("package_mod", mod["mod_id"]),
        "file": str(file_path),
        "type": (element.get("Type") or "").strip().lower(),
        "guid": (element.get("GUID") or "").strip(),
        "path": (element.get("Path") or "").replace("\\", "/"),
        # A load-time condition is not evaluated here: the scanner assumes
        # every op applies, which can only hide an item that is not present,
        # never leave a present one unhidden. The attribute is recorded so the
        # inventory can say how many menu ops are conditional.
        "condition": (element.get("Condition") or "").strip(),
        "items": [],
        "assets": [],
    }
    # The GUID attribute is a comma-separated anchor list; the loader applies
    # the op once per anchor. Keep the raw string for reporting and the split
    # list for ownership resolution.
    op["guids"] = [part.strip() for part in op["guid"].split(",") if part.strip()]
    op["menu_categories"] = op_menu_categories(element, op["path"])
    # A bulk menu addition carries whole subtrees: `add` into `RegionMenu/<key>`
    # with `<OrnamentsMode>`/`<CategoryMode>` children. ElementTree sees them,
    # but they are not <Item> children, so they need their own field.
    op["menu_tree"] = {}
    for child in list(element):
        tag = local_name(child.tag)
        if tag not in ("OrnamentsMode", "CategoryMode"):
            continue
        values = []
        for node in child.iter():
            if local_name(node.tag) != "Category":
                continue
            value = as_digits(node.text)
            if value and value not in values:
                values.append(value)
        if values:
            op["menu_tree"][tag] = values
    for child in list(element):
        tag = local_name(child.tag)
        if tag == "Item":
            for node in child.iter():
                name = local_name(node.tag)
                if name not in ("Building", "Category"):
                    continue
                value = as_digits(node.text)
                if value:
                    op["items"].append({"kind": name.lower(), "guid": value})
        elif tag in ("Building", "Category"):
            # A `merge` may carry the list value directly, without an <Item>
            # wrapper (for example appending a category to an ornament menu
            # entry). The loader merges the child in place, so it is a menu
            # membership statement and must be read like one.
            value = as_digits(child.text)
            if value:
                op["items"].append({"kind": tag.lower(), "guid": value})
    for node in element.iter():
        if local_name(node.tag) != "Asset":
            continue
        asset = parse_construction_asset(node, mod["mod_id"])
        if asset is not None:
            op["assets"].append(asset)
    return op


def _modop_lines(text: str) -> list[int]:
    """Line number of every live `<ModOp` start tag, in document order.

    ElementTree drops comments, so a commented-out ModOp is never an element;
    mask comments first (keeping their newlines) so the line list stays aligned
    with the elements the tree actually produced.
    """
    masked = COMMENT_RE.sub(
        lambda match: re.sub(r"[^\n]", " ", match.group(0)), text
    )
    return [masked.count("\n", 0, match.start()) + 1
            for match in MODOP_TAG_RE.finditer(masked)]


def collect_ops(mods: list[dict]) -> tuple[list[dict], list[str]]:
    ops: list[dict] = []
    warnings: list[str] = []
    for mod in mods:
        for path in xml_files(mod["path"]):
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError as error:
                warnings.append(f"{path}: not valid XML ({error})")
                continue
            try:
                lines = _modop_lines(path.read_text(
                    encoding="utf-8", errors="replace"))
            except OSError:
                lines = []
            index = 0
            for element in root.iter():
                if local_name(element.tag) != "ModOp":
                    continue
                op = parse_op(element, mod, path)
                op["line"] = lines[index] if index < len(lines) else 0
                index += 1
                ops.append(op)
    return ops, warnings


def selector_guids(path: str) -> list[str]:
    return [str(int(value)) for value in SELECTOR_RE.findall(path)]


def item_selector_guids(path: str) -> list[str]:
    """GUIDs named inside an `Item[...]` predicate, in either role."""
    return [str(int(guid)) for _kind, guid in ITEM_SELECTOR_RE.findall(path)]


def build_child_index(category_defs: dict[str, dict]) -> dict[str, list[str]]:
    """Reverse the category tree: child GUID -> every category that lists it.

    Built once per scan and kept in the context. Without it the parent lookup
    walks every category definition for every selector, which made a full
    Mod-Library scan take tens of minutes.
    """
    index: dict[str, list[str]] = {}
    for parent, definition in category_defs.items():
        for child in definition.get("children", ()):
            bucket = index.setdefault(child, [])
            if parent not in bucket:
                bucket.append(parent)
    return index


def parent_categories(op: dict, ctx: dict) -> list[str]:
    """The categories an unanchored path's selector points into.

    A ModOp may target a list entry with no GUID attribute at all, for example
    `//ConstructionCategory/BuildingList/Item[Building='500004']`. The loader
    finds the entry wherever it is; the scanner has to name the list that holds
    it. The predicate GUID is a list member, so every category (vanilla or
    defined by a scanned mod) whose children include it is a parent of this op.
    """
    index = ctx.get("child_index")
    if index is None:
        index = build_child_index(ctx.get("category_defs") or {})
        ctx["child_index"] = index
    parents: list[str] = []
    for guid in item_selector_guids(op["path"]):
        for parent in index.get(guid, ()):
            if parent not in parents:
                parents.append(parent)
    return parents


def path_region(path: str, region_keys: list[str] | tuple[str, ...]) -> str | None:
    match = region_path_re(region_keys).search(path)
    if not match:
        return None
    wanted = match.group(1).lower()
    for key in region_keys:
        if key.lower() == wanted:
            return key
    return None


# ---------------------------------------------------------------------------
# Ownership


def build_context(
    registry: dict,
    menu_regions: dict[str, dict],
    vanilla_categories: dict[str, dict] | None = None,
    cache: dict | None = None,
) -> dict:
    sessions: list[dict] = []
    for raw in registry.get("sessions", []):
        if not isinstance(raw, dict):
            continue
        guid = as_digits(raw.get("session_guid"))
        if not guid:
            continue
        sessions.append(
            {
                "session_guid": guid,
                "session_name": str(raw.get("session_name", guid)),
                "mod_id": str(raw.get("mod_id", "")),
                "region": str(raw.get("region", "")),
                "categories": frozenset(
                    value
                    for value in (as_digits(g) for g in raw.get("categories", []))
                    if value
                ),
                "items": frozenset(
                    value
                    for value in (as_digits(g) for g in raw.get("items", []))
                    if value
                ),
                "session_additions": frozenset(
                    value
                    for value in (as_digits(g) for g in raw.get("session_additions", []))
                    if value
                ),
                "content_items": frozenset(
                    value
                    for value in (as_digits(g) for g in raw.get("content_items", []))
                    if value
                ),
            }
        )

    session_by_guid = {session["session_guid"]: session for session in sessions}
    session_categories: dict[str, dict] = {}
    session_owned: dict[str, dict] = {}
    for session in sessions:
        for guid in session["categories"]:
            session_categories[guid] = session
        for guid in session["categories"] | session["items"]:
            session_owned[guid] = session

    raw_regions = registry.get("regions", {})
    menu_asset = registry.get("menu_asset", {})
    declared = menu_asset.get("region_keys") if isinstance(menu_asset, dict) else None
    if isinstance(declared, list) and declared:
        region_keys = [
            str(key) for key in declared if str(key) in raw_regions
        ]
    else:
        region_keys = [str(key) for key in raw_regions]

    cache_regions = cache.get("regions") if isinstance(cache, dict) else None
    if not isinstance(cache_regions, dict):
        cache_regions = {}

    regions: dict[str, dict] = {}
    for key in region_keys:
        raw = raw_regions.get(key)
        if not isinstance(raw, dict):
            continue
        cached = cache_regions.get(key)
        if not isinstance(cached, dict):
            # No provenance for this region: treat the registry's merged menu
            # as the preset, so subtraction still works for a bare registry.
            cached = {
                "from_preset": list(raw.get("menu_items", []) or []),
                "from_scan": [],
                "curated": [],
            }
        preset_items = frozenset(
            value
            for value in (as_digits(g) for g in cached.get("from_preset", []) or [])
            if value
        )
        curated_items = frozenset(
            value
            for value in (as_digits(g) for g in cached.get("curated", []) or [])
            if value
        )
        menu_items = frozenset(
            value
            for value in (as_digits(g) for g in raw.get("menu_items", []) or [])
            if value
        )
        kind = str(raw.get("kind", "vanilla")).strip() or "vanilla"
        source_mod = raw.get("source_mod")
        regions[key] = {
            "menu_key": str(raw.get("menu_key", key)),
            "display_name": str(raw.get("display_name", key)),
            "kind": kind,
            "region_asset": str(raw.get("region_asset", "")),
            "source_mod": str(source_mod) if source_mod else None,
            "menu_items": menu_items,
            "preset_items": preset_items,
            "curated_items": curated_items,
            "menu_items_complete": bool(raw.get("menu_items_complete", True)),
        }

    conflicts = generate.ownership_conflicts(sessions, regions)
    if conflicts:
        raise ScanError("\n".join(conflicts))

    cat_region: dict[str, str] = {}
    ambiguous: set[str] = set()
    tier_tabs: dict[str, frozenset[str]] = {}
    for region, info in menu_regions.items():
        tier_tabs[region] = info["tier_tabs"]
        # Ornament entries live under OrnamentsMode, not the building tiers.
        # Keep them out of `cat_region` so an anchor on an ornament category is
        # never mistaken for a construction tab; they are mapped separately in
        # `ornament_region` below.
        for guid in set(info["categories"]) - set(info["ornament_categories"]):
            if guid in cat_region and cat_region[guid] != region:
                ambiguous.add(guid)
            else:
                cat_region[guid] = region
    # A container category (for example PostServiceModerate (2015)) lives
    # inside a tier tab's BuildingList, not directly under RegionMenu, so the
    # menu tree alone cannot place it. The region's completed base list names
    # it, and vanilla tells us which of those GUIDs are ConstructionCategory
    # assets. Map only those; leaves are not categories and are ignored here.
    known_categories = set(vanilla_categories or {})
    vanilla_ornament_roots = set()
    for info in menu_regions.values():
        vanilla_ornament_roots.update(info.get("ornament_categories", ()))
    for region, info in regions.items():
        # Only a vanilla region's registry list is vanilla membership. A
        # modded region's list is mod-authored, and feeding it back here would
        # let one scan change the next scan's attribution.
        if info.get("kind", "vanilla") != "vanilla":
            continue
        for guid in (info["preset_items"] & known_categories) - vanilla_ornament_roots:
            if guid in cat_region and cat_region[guid] != region:
                ambiguous.add(guid)
            else:
                cat_region[guid] = region
    for region, tabs in tier_tabs.items():
        for guid in tabs:
            cat_region[guid] = region
            ambiguous.discard(guid)

    # A tab is a tree, not a flat list: vanilla nests sub-categories inside a
    # tier tab's `BuildingList` (Moderate ornament menus, the Hacienda menu).
    # Walking the definition children is the only way to know that a
    # sub-category belongs to a region; without it a mod adding a building to
    # that sub-category looks unattributable, which is how a leaked item reaches
    # a tester's screenshot instead of the hide set. `ornament_region` is kept
    # apart: decoration is deliberately usable in Marudia (owner ruling), so its
    # leaves must never enter a hide set, but the item still needs an owner to
    # be reported as "ornament" rather than "unknown".
    categories = vanilla_categories or {}
    ornament_region: dict[str, str] = {}
    ornament_ambiguous: set[str] = set()

    def walk(roots: set[str]) -> set[str]:
        found: set[str] = set()
        stack = [guid for guid in roots if guid in categories]
        while stack:
            guid = stack.pop()
            if guid in found:
                continue
            found.add(guid)
            for child in categories[guid]["children"]:
                if child in categories and child not in found:
                    stack.append(child)
        return found

    for region, info in menu_regions.items():
        ornament_roots = set(info.get("ornament_categories", ()))
        build_roots = set(info.get("categories", ())) - ornament_roots
        build_roots |= set(info.get("tier_tabs", ()))
        for guid in walk(ornament_roots):
            if guid in ornament_region and ornament_region[guid] != region:
                ornament_ambiguous.add(guid)
            else:
                ornament_region[guid] = region
        for guid in walk(build_roots):
            if guid in cat_region and cat_region[guid] != region:
                ambiguous.add(guid)
            else:
                cat_region[guid] = region
    for guid in ornament_ambiguous:
        ornament_region.pop(guid, None)

    return {
        "sessions": sessions,
        "session_by_guid": session_by_guid,
        "session_categories": session_categories,
        "session_owned": session_owned,
        "cat_region": cat_region,
        "ambiguous": ambiguous,
        "tier_tabs": tier_tabs,
        # Every category reachable from an OrnamentsMode root, and the region
        # whose ornament menu names it. Recorded but never hidden.
        "ornament_region": ornament_region,
        "vanilla_categories": vanilla_categories or {},
        # Vanilla ornament categories per region; extended by
        # collect_ornament_categories() with the mods' own ornament tabs.
        "ornament_categories": {
            key: set(info.get("ornament_categories", ()))
            for key, info in menu_regions.items()
        },
        "regions": regions,
        "region_keys": region_keys,
        # Filled by attach_modded_menus() from the defining mod's own ModOps.
        "modded_menu_categories": {},
        "menu_category_owner": {},
    }


def attach_modded_menus(ops: list[dict], ctx: dict) -> dict[str, frozenset[str]]:
    """Find each modded region's own menu in its defining mod's ModOps.

    The defining mod is matched by package: its root mod and every nested
    component mod under that root count as the same author. A region's menu is
    the `<RegionMenu>/<key>` subtree it adds to `ConstructionMenu (25000035)`,
    plus any category it appends directly under `RegionMenu/<key>`.

    The category GUIDs are registered as owned by the region, so the same
    categories' definition ModOps (which are often anchored on a vanilla
    building) cannot pull them into that vanilla region instead.
    """
    categories: dict[str, frozenset[str]] = {}
    owner: dict[str, str] = {}
    for key, info in ctx["regions"].items():
        if info.get("kind") != "modded" or not info.get("source_mod"):
            continue
        found: set[str] = set()
        found_ornaments: set[str] = set()
        for op in ops:
            if op.get("package_mod") != info["source_mod"]:
                continue
            if op["type"] not in ADD_TYPES and op["type"] not in REMOVE_TYPES:
                continue
            menu = op.get("menu_categories", {}).get(key) or {}
            menu_categories = menu.get("categories", [])
            menu_ornaments = menu.get("ornaments", [])
            if menu_categories or menu_ornaments:
                ctx.setdefault("modded_menu_files", {}).setdefault(
                    key, op["file"]
                )
            found.update(menu_categories)
            found_ornaments.update(menu_ornaments)
            if (
                op["type"] in ADD_TYPES
                and "constructionmenu" in op["path"].lower()
                and path_region(op["path"], ctx["region_keys"]) == key
            ):
                ctx.setdefault("modded_menu_files", {}).setdefault(
                    key, op["file"]
                )
                for item in op["items"]:
                    if item["kind"] == "category":
                        if "ornamentsmode" in op["path"].lower():
                            found_ornaments.add(item["guid"])
                        else:
                            found.add(item["guid"])
        categories[key] = frozenset(sorted(found, key=int))
        for guid in categories[key]:
            owner[guid] = key
        # A modded region's own ornament tabs are decoration, exactly like a
        # vanilla region's: recorded with an owner so a later op can be
        # attributed, but never expanded into the construction menu.
        for guid in found_ornaments:
            if guid not in categories[key]:
                ctx["ornament_region"][guid] = key
    ctx["modded_menu_categories"] = categories
    ctx["menu_category_owner"] = owner
    for guid, key in owner.items():
        ctx["cat_region"][guid] = key
        ctx["ambiguous"].discard(guid)
    return categories


def resolve_region(op: dict, ctx: dict) -> str | None:
    region = path_region(op["path"], ctx["region_keys"])
    if region:
        return region
    owner = anchor_owner(op, ctx)
    if owner:
        if owner[0] == "session":
            return ctx["session_by_guid"][owner[1]]["region"]
        return owner[1]
    return None


def anchor_owners(op: dict, ctx: dict) -> list[tuple[str, str]]:
    """Every owner the op's anchors resolve to, in anchor order.

    The GUID attribute may name several tabs (`GUID="25000194,500137"`); the
    loader applies the op once per anchor, so an explicit item insertion lands
    in every one of those tabs' menus. Resolving them all lets a single op feed
    more than one region without losing the others.
    """
    candidates = list(op.get("guids") or ([op["guid"]] if op["guid"] else []))
    candidates.extend(selector_guids(op["path"]))
    owners: list[tuple[str, str]] = []
    for guid in candidates:
        if not guid:
            continue
        if guid in ctx["session_categories"]:
            owner = ("session", ctx["session_categories"][guid]["session_guid"])
        elif guid in ctx["cat_region"] and guid not in ctx["ambiguous"]:
            owner = ("region", ctx["cat_region"][guid])
        elif guid in ctx.get("ornament_region", {}):
            owner = ("region", ctx["ornament_region"][guid])
        else:
            continue
        if owner not in owners:
            owners.append(owner)
    if not owners:
        # No GUID anchor: the path's `Item[...]` predicate names a list member,
        # so the categories that hold it are this op's real parents.
        for guid in parent_categories(op, ctx):
            if guid in ctx["session_categories"]:
                owner = ("session", ctx["session_categories"][guid]["session_guid"])
            elif guid in ctx["cat_region"] and guid not in ctx["ambiguous"]:
                owner = ("region", ctx["cat_region"][guid])
            elif guid in ctx.get("ornament_region", {}):
                owner = ("region", ctx["ornament_region"][guid])
            else:
                continue
            if owner not in owners:
                owners.append(owner)
    return owners


def anchor_owner(op: dict, ctx: dict) -> tuple[str, str] | None:
    owners = anchor_owners(op, ctx)
    return owners[0] if owners else None


def touches_menu(op: dict, ctx: dict) -> bool:
    """True when the ModOp can affect a construction menu at all.

    Without this guard, unrelated ModOps that happen to wrap a <Building> in
    <Item> (upgrade lists, recipes, pools) would be reported as unplaceable
    menu additions. Only a construction-category target, a RegionMenu path or a
    ConstructionCategory definition counts.
    """
    if op["assets"]:
        return True
    path = op["path"].lower()
    if "constructionmenu" in path or "constructioncategory" in path:
        return True
    if "categorymode/tier/categories" in path:
        return True
    if path_region(op["path"], ctx["region_keys"]):
        return True
    return anchor_owner(op, ctx) is not None


def owner_for_new_tab(
    guid: str, anchor: tuple[str, str] | None, region: str | None, ctx: dict
) -> tuple[str, str] | None:
    if guid in ctx["session_categories"]:
        return ("session", ctx["session_categories"][guid]["session_guid"])
    if anchor is not None:
        return anchor
    if region is not None:
        return ("region", region)
    return None


def collect_ornament_categories(ops: list[dict], ctx: dict) -> set[str]:
    """Every ConstructionCategory GUID that belongs to an ornament menu.

    Starts from the vanilla ``OrnamentsMode`` categories and grows over the
    mods' own ModOps: a category inserted under ``OrnamentsMode`` is decoration,
    and so is a category inserted into an already-known ornament category
    (for example a mod adding its own ornament tab under vanilla ``6621``).
    That makes the test "what the asset is" rather than a hand-curated list,
    and it keeps the owner's closed ruling: decoration stays usable in Marudia.

    A category added to a *building* tier is not ornament even when the same
    GUID also appears in an ornament menu, because the tier insertion is a
    construction-menu statement; only paths and anchors under ``OrnamentsMode``
    or reachable from an ornament root count.
    """
    ornament: set[str] = set()
    for guids in ctx.get("ornament_categories", {}).values():
        ornament.update(guids)
    # The sub-categories of an ornament tab are decoration too. The closure in
    # build_context already walked them; include the whole subtree so a mod
    # adding a fence to a vanilla ornament sub-tab is recognised as ornament.
    ornament.update(ctx.get("ornament_region", {}))

    changed = True
    while changed:
        changed = False
        for op in ops:
            if op["type"] not in MENU_WRITE_TYPES:
                continue
            path = op["path"].lower()
            candidates = list(op.get("guids") or ([op["guid"]] if op["guid"] else []))
            candidates.extend(selector_guids(op["path"]))
            under_ornament = "ornamentsmode" in path or any(
                guid in ornament for guid in candidates
            )
            if not under_ornament:
                continue
            for asset in op["assets"]:
                if asset["guid"] not in ornament:
                    ornament.add(asset["guid"])
                    changed = True
            for item in op["items"]:
                if item["kind"] != "category":
                    continue
                if item["guid"] not in ornament:
                    ornament.add(item["guid"])
                    changed = True
    changed = True
    while changed:
        changed = False
        for guid in list(ornament):
            for child in (ctx.get("vanilla_categories", {}).get(guid) or {}).get(
                "children", ()
            ):
                if child in ctx.get("vanilla_categories", {}) and child not in ornament:
                    ornament.add(child)
                    changed = True
    ctx["ornament_all"] = ornament
    return ornament


def inherit_nested_category_owners(
    owners: dict[str, list[tuple[str, str]]],
    definitions: dict[str, dict],
    vanilla_categories: dict[str, dict],
) -> None:
    """Give a nested sub-category the owners of its parent category.

    The Hacienda overhaul defines its building tab (1999002020) in one ModOp,
    then lists its farm and brewery sub-categories (1999002021/23/25) in that
    tab's ``BuildingList``, then appends buildings to those sub-categories in
    later ModOps anchored on the sub-category GUID. Without this pass the later
    ops have no region owner and their leaves render in Marudia: the parent is
    hidden but its leaves are not. A child that is itself a ConstructionCategory
    inherits the parent's owners; an ordinary building leaf does not.
    """
    categories = {}
    categories.update(vanilla_categories or {})
    categories.update(definitions or {})
    changed = True
    while changed:
        changed = False
        for guid in list(owners):
            definition = categories.get(guid)
            if definition is None:
                continue
            for child in definition.get("children", []):
                if child not in categories:
                    continue
                bucket = owners.setdefault(child, [])
                for owner in owners[guid]:
                    if owner not in bucket:
                        bucket.append(owner)
                        changed = True


def collect_category_owners(
    ops: list[dict], ctx: dict,
    definitions: dict[str, dict] | None = None,
    vanilla_categories: dict[str, dict] | None = None,
) -> dict[str, list[tuple[str, str]]]:
    """Map every construction category GUID to the owners its menu edges name.

    A mod often defines a ``ConstructionCategory`` in one op anchored on a
    vanilla tab, then appends buildings to that category in a later op whose
    anchor is the category GUID itself. The category GUID is not a vanilla tab,
    so ``anchor_owner`` cannot place the later op. This map records the owner
    of every category as it is defined or inserted, so that later op inherits
    it. Owners are a list because one category may be added to several menus.
    """
    owners: dict[str, list[tuple[str, str]]] = {}

    def add(guid: str, owner: tuple[str, str]) -> None:
        bucket = owners.setdefault(guid, [])
        if owner not in bucket:
            bucket.append(owner)

    for key, guids in ctx.get("modded_menu_categories", {}).items():
        for guid in guids:
            add(guid, ("region", key))

    for op in ops:
        if op["type"] not in MENU_WRITE_TYPES:
            continue
        if not touches_menu(op, ctx):
            continue
        region = resolve_region(op, ctx)
        anchor = anchor_owner(op, ctx)
        for asset in op["assets"]:
            menu_region = ctx["menu_category_owner"].get(asset["guid"])
            if menu_region is not None:
                add(asset["guid"], ("region", menu_region))
                continue
            owner = owner_for_new_tab(asset["guid"], anchor, region, ctx)
            if owner is not None:
                add(asset["guid"], owner)
        tier_level = "categorymode/tier/categories" in op["path"].lower()
        if tier_level:
            for item in op["items"]:
                if item["kind"] != "category":
                    continue
                owner = owner_for_new_tab(item["guid"], anchor, region, ctx)
                if owner is not None:
                    add(item["guid"], owner)
            continue
        item_owners = anchor_owners(op, ctx)
        if not item_owners and region is not None:
            item_owners = [("region", region)]
        for item in op["items"]:
            for owner in item_owners:
                add(item["guid"], owner)
    inherit_nested_category_owners(owners, definitions or {}, vanilla_categories or {})
    return owners


def _owner_label(owner: tuple[str, str]) -> str:
    """A readable owner for a report reason: its kind and GUID/key."""
    return f"session {owner[1]}" if owner[0] == "session" else f"region {owner[1]}"


# Every cause a menu addition can end up unattributed with, and why it is not
# a miss. `unknown` and `non_category_anchor` are *not* here: they mean the
# scanner could not explain the addition, so the coverage test fails on them.
EXCLUDED_CAUSES = {
    "ornament": (
        "decoration; the owner's ruling keeps ornaments usable in every region, "
        "so it is recorded but never hidden"
    ),
    "unreferenced_category": (
        "a ConstructionCategory asset that no ModOp inserts into any menu, so it "
        "renders nowhere (often a residence skin category)"
    ),
    "dead_anchor": (
        "the ModOp's GUID anchor and path predicates name no asset in vanilla or "
        "in any scanned mod, so the loader's op does nothing"
    ),
    "category_outside_menu": (
        "the target category exists but is not reachable from any region's "
        "ConstructionMenu (for example the Industrial Zone menu), so it is not a "
        "region build tab"
    ),
    "orphaned_category": (
        "the target category is defined by a scanned mod but its own insertion "
        "names a parent that does not exist, so neither it nor its leaves render"
    ),
    "conditional": (
        "the op carries a load-time Condition; the scanner assumes it applies, "
        "and a condition can only add an over-hide, never a miss"
    ),
}


def coverage_violations(result: dict, allowed: set[str] | None = None) -> list[dict]:
    """Unattributable construction-menu additions the scanner cannot explain.

    This is the coverage guarantee the test suite enforces: every entry in
    `unattributed` must name a cause in `EXCLUDED_CAUSES` (a miss the scanner
    deliberately does not model, with a written reason). Anything else is a
    scanner gap and must fail the suite, not reach a tester as a screenshot.
    """
    allowed = set(EXCLUDED_CAUSES) if allowed is None else set(allowed)
    return [
        record
        for record in result.get("unattributed", [])
        if record["cause"] not in allowed
    ]


def _classify_miss(op: dict, guid: str, kind: str, ctx: dict) -> str:
    """Name the cause of one unattributed construction-menu addition."""
    candidates = list(op.get("guids") or ([op["guid"]] if op["guid"] else []))
    if not candidates:
        candidates = selector_guids(op["path"])
    parents = parent_categories(op, ctx)
    ornament = ctx.get("ornament_all", set())
    if guid in ornament or any(c in ornament for c in candidates + parents):
        return "ornament"
    if op.get("condition"):
        return "conditional"
    # A category definition is a menu addition only when another op actually
    # puts it into a menu. Nothing does for an unreferenced one.
    if kind == "category" and guid not in ctx.get("mentioned_guids", ()):
        return "unreferenced_category"
    known = ctx.get("known_guids", set())
    if not (set(candidates) & known):
        return "dead_anchor"
    definitions = ctx.get("category_defs") or {}
    mod_defs = ctx.get("mod_categories", {})
    if any(candidate in mod_defs for candidate in candidates):
        return "orphaned_category"
    if any(
        candidate in definitions or candidate in ctx.get("vanilla_categories", {})
        for candidate in candidates
    ):
        return "category_outside_menu"
    return "non_category_anchor"


def _menu_addition_reason(op: dict, owner: tuple[str, str]) -> str:
    """A reason that names the target tab and the region it belongs to.

    `op['guid']` is the ModOp's anchor, which for a menu insertion is the tab
    being edited. When an op predicates its anchor in the path instead, the
    first path selector names the same tab.
    """
    tab = op["guid"]
    if not tab:
        selectors = selector_guids(op["path"])
        tab = selectors[0] if selectors else ""
    target = f"tab {tab}" if tab else "a construction category"
    return f"added inside {target} of {_owner_label(owner)}"


def _inserts_into_building_list(op: dict) -> bool:
    """True when an op inserts an item into a tab's `BuildingList`.

    Only a real building tab can receive the same GUID in two regions. An
    ornament menu (`OrnamentsMode/.../Categories`) also lives under a region
    path, but it is not a construction tab: a category listed there must not
    expand its building tree into that region's base menu.
    """
    return "constructioncategory/buildinglist" in op["path"].lower()


def expand_and_attribute(seeds: list[dict], definitions: dict[str, dict],
                         vanilla_categories: dict[str, dict], names: dict[str, str],
                         ctx: dict) -> tuple[dict[str, dict], dict[str, dict], list[dict]]:
    """Expand seeds to their leaves.

    Two dedupe modes are carried on each seed:

    * ``global`` (the default) expands a category once, wherever it is first
      reached. A category definition is anchored in exactly one place, so its
      leaves belong to that owner and re-expanding it under a second owner
      would duplicate unrelated content into a menu it never enters.
    * ``owner`` expands a category once per owner. An explicit ``<Item>``
      insertion targets a real tab, so the same building or category inserted
      into two regions' tabs belongs to both. The category's ``BuildingList``
      is therefore expanded into every region whose tab received it.

    A GUID declared by a session is forced to that session's owner before the
    key is built, so it can never also land in a region's base list.
    """
    session_sets: dict[str, dict[str, dict]] = {
        session["session_guid"]: {} for session in ctx["sessions"]
    }
    base_sets: dict[str, dict[str, dict]] = {region: {} for region in ctx["regions"]}
    details: list[dict] = []
    seen: set[tuple] = set()
    stack = list(reversed(seeds))
    while stack:
        entry = stack.pop()
        guid = entry["guid"]

        owner = entry["owner"]
        forced = guid in ctx["session_owned"]
        if forced:
            owner = ("session", ctx["session_owned"][guid]["session_guid"])

        # An explicit menu insertion is attributed per owner; every other
        # seed keeps the global first-wins rule that stops a shared category
        # from leaking into a region it is not inserted into.
        if forced or entry.get("dedupe") == "owner":
            key = ("owner", owner[0], owner[1], guid)
        else:
            key = ("global", guid)
        if key in seen:
            continue
        seen.add(key)

        definition = definitions.get(guid) or vanilla_categories.get(guid)
        name = (definition or {}).get("name") or names.get(guid, "")
        record = {
            "guid": guid,
            "name": name,
            "owner_kind": owner[0],
            "owner": owner[1],
            "source_mod": entry["source_mod"],
            "source_file": entry.get("source_file", ""),
            "ornament": bool(entry.get("ornament")),
            "reason": entry["reason"],
        }
        details.append(record)

        if owner[0] == "session":
            bucket = session_sets.setdefault(owner[1], {})
        else:
            bucket = base_sets.setdefault(owner[1], {})
        # Decoration is out of the construction menu. Record it in details for
        # diagnostics, but never in a region's scanned contribution, so it can
        # never reach a hide set or the restore relock (owner ornament ruling).
        if not entry.get("ornament"):
            # Keep the first attribution for a region. A modded region's own
            # menu is expanded first, so its defining mod claims the leaf
            # before a patch component's later insertion of the same GUID can
            # overwrite the source and move the leaf out of the region's scan
            # contribution.
            bucket.setdefault(guid, record)

        if definition is not None:
            for child in definition.get("children", []):
                stack.append(
                    {
                        "guid": child,
                        "owner": owner,
                        "source_mod": entry["source_mod"],
                        "source_file": entry.get("source_file", ""),
                        "dedupe": entry.get("dedupe", "global"),
                        "ornament": entry.get("ornament", False),
                        "reason": (
                            f"inside {guid} of {_owner_label(owner)}"
                        ),
                    }
                )
    return session_sets, base_sets, details


def resolve_category_graph(ops: list[dict], definitions: dict[str, dict],
                           ctx: dict) -> None:
    """Make category ownership and category children follow the mods' own ops.

    A category definition asset lists only what the author wrote inline. Real
    menus grow afterwards: an op adds a tab to `RegionMenu/<key>/OrnamentsMode`,
    a later op adds a sub-category to that tab's `BuildingList`, and a third op
    fills the sub-category with buildings. The scanner used to know only the
    definition asset, so the sub-category and everything below it looked
    unattributable - the leak that reaches a tester's screenshot.

    This pass walks every menu-writing op to a fixpoint:

      * an item that is a known `ConstructionCategory` is added as a child of
        the list it is inserted into, so expansion reaches its leaves;
      * that item inherits the list's owner (a region, or a session), and its
        decoration status when the list is an ornament menu.

    Only a list whose owner is already known propagates an owner, so a
    third-party mod with a dead parent stays visibly unattributed instead of
    being guessed into a region.
    """
    category_defs = ctx["category_defs"]
    child_index = ctx.setdefault("child_index", build_child_index(category_defs))
    child_sets: dict[str, set[str]] = {
        parent: set(definition.get("children", ()))
        for parent, definition in category_defs.items()
    }
    cat_region = ctx["cat_region"]
    ornament_region = ctx["ornament_region"]
    ambiguous = ctx["ambiguous"]

    def owner_of(guid: str) -> tuple[str, str] | None:
        if guid in ctx["session_categories"]:
            return ("session", ctx["session_categories"][guid]["session_guid"])
        if guid in cat_region and guid not in ambiguous:
            return ("region", cat_region[guid])
        if guid in ornament_region:
            return ("region", ornament_region[guid])
        return None

    # A category two menus claim is never assigned again. Popping the first
    # claim and letting the next op re-add it made the fixpoint oscillate for
    # thousands of passes; a blocked set is monotone and terminates.
    blocked: set[str] = set()

    def assign(guid: str, owner: tuple[str, str], ornament: bool) -> bool:
        if owner[0] != "region" or guid in blocked:
            return False
        region = owner[1]
        if ornament:
            if guid in cat_region and cat_region[guid] != region:
                blocked.add(guid)
                return False
            if guid in ornament_region and ornament_region[guid] != region:
                blocked.add(guid)
                return False
            if guid not in ornament_region:
                ornament_region[guid] = region
                return True
            return False
        if guid in cat_region and cat_region[guid] != region:
            ambiguous.add(guid)
            blocked.add(guid)
            return False
        if guid in ornament_region:
            return False
        if guid not in cat_region:
            cat_region[guid] = region
            return True
        return False

    changed = True
    while changed:
        changed = False
        for op in ops:
            if op["type"] not in MENU_WRITE_TYPES:
                continue
            path = op["path"].lower()
            if not (
                "constructioncategory" in path
                or "categorymode" in path
                or "ornamentsmode" in path
                or "regionmenu" in path
            ):
                continue
            # A bulk `RegionMenu/<key>` addition names the tab categories
            # directly in its subtree; those tabs are region roots.
            tree = op.get("menu_tree") or {}
            if tree:
                tree_region = path_region(op["path"], ctx["region_keys"])
                if tree_region:
                    for mode, guids in tree.items():
                        for guid in guids:
                            if guid not in category_defs:
                                continue
                            if assign(
                                guid,
                                ("region", tree_region),
                                mode == "OrnamentsMode",
                            ):
                                changed = True
            targets: list[str] = []
            for guid in op.get("guids") or []:
                if guid in category_defs and guid not in targets:
                    targets.append(guid)
            if not targets:
                # Only an unanchored path is positioned by its selector; the
                # selector's parent list is the real destination.
                for guid in selector_guids(op["path"]):
                    if guid in category_defs and guid not in targets:
                        targets.append(guid)
            if not targets:
                for guid in parent_categories(op, ctx):
                    if guid not in targets:
                        targets.append(guid)
            if not targets:
                continue
            ornament = "ornamentsmode" in path or any(
                guid in ornament_region for guid in targets
            )
            owner = None
            for guid in targets:
                owner = owner_of(guid)
                if owner is not None:
                    break
            if owner is None:
                continue
            for item in op["items"]:
                guid = item["guid"]
                if guid not in category_defs or guid in targets:
                    continue
                for parent in targets:
                    definition = category_defs.get(parent)
                    if definition is None:
                        continue
                    known = child_sets.setdefault(
                        parent, set(definition.get("children", ())))
                    if guid not in known:
                        definition["children"].append(guid)
                        known.add(guid)
                        bucket = child_index.setdefault(guid, [])
                        if parent not in bucket:
                            bucket.append(parent)
                        changed = True
                if owner_of(guid) is None and assign(guid, owner, ornament):
                    changed = True


def attribute(ops: list[dict], definitions: dict[str, dict],
              vanilla_categories: dict[str, dict], names: dict[str, str],
              ctx: dict) -> tuple[dict, dict, list, list]:
    seeds: list[dict] = []
    removed: list[dict] = []
    warnings: list[str] = []
    ornament = collect_ornament_categories(ops, ctx)
    ctx["ornament_set"] = ornament
    category_owners = collect_category_owners(
        ops, ctx, definitions, vanilla_categories)
    # Definitions are often anchored on a vanilla building the scanner cannot
    # map to a region, while a separate ModOp adds the same category to a
    # region menu. Defer those warnings and keep only the ones that no other
    # ModOp placed.
    deferred: list[tuple[dict, str, str]] = []

    # A modded region's own menu is the strongest ownership statement. Seed it
    # first so a building listed in two menus resolves to the region that
    # declares it, not whichever definition ModOp the file walk reached first.
    for key, guids in ctx.get("modded_menu_categories", {}).items():
        source = ctx["regions"][key]["source_mod"]
        source_file = ctx.get("modded_menu_files", {}).get(key, "")
        for guid in guids:
            seeds.append(
                {
                    "guid": guid,
                    "owner": ("region", key),
                    "source_mod": source,
                    "source_file": source_file,
                    "reason": "defined the region's construction menu",
                }
            )

    for op in ops:
        if op["type"] not in MENU_WRITE_TYPES and op["type"] not in REMOVE_TYPES:
            continue
        if not touches_menu(op, ctx):
            continue
        region = resolve_region(op, ctx)
        anchor = anchor_owner(op, ctx)
        path_ornament = "ornamentsmode" in op["path"].lower()
        candidates = list(
            op.get("guids") or ([op["guid"]] if op["guid"] else []))
        candidates.extend(selector_guids(op["path"]))
        # Decoration is decided by where the thing ends up, not by what it sits
        # next to. A category inserted into a building tier is a construction
        # tab even when its definition asset was anchored on an ornament entry;
        # an item added inside an ornament-only category is decoration.
        def ornament_flag(guid: str) -> bool:
            return path_ornament or (
                guid in ornament and guid not in ctx["cat_region"]
            )

        # A GUID anchor names the destination list, so it decides. Only an op
        # with no anchor (a bare selector path) falls back to the selector: a
        # post office inserted next to `sa obrero architecture` is still in the
        # New World tier tab, and the selector must not taint it.
        anchors = [g for g in (op.get("guids") or []) if g]
        if anchors:
            op_ornament = path_ornament or any(
                ornament_flag(g) for g in anchors)
        else:
            op_ornament = path_ornament or any(
                ornament_flag(g) for g in parent_categories(op, ctx))

        if op["type"] in REMOVE_TYPES:
            if anchor is not None or region is not None:
                removed.append(
                    {
                        "guid": op["guid"] or (anchor[1] if anchor else ""),
                        "source_mod": op["package_mod"],
                        "file": op["file"],
                        "reason": "removed a construction-menu entry",
                    }
                )
            continue

        # A bulk menu addition lists its new tabs inside the subtree, not as
        # <Item> children. Seed them so the tab's definition expands and, for
        # OrnamentsMode, so its leaves stay recorded as decoration.
        for mode, guids in (op.get("menu_tree") or {}).items():
            tree_owner = region
            if tree_owner is None:
                continue
            for guid in guids:
                seeds.append(
                    {
                        "guid": guid,
                        "owner": ("region", tree_owner),
                        "source_mod": op["package_mod"],
                        "source_file": op["file"],
                        "dedupe": "owner",
                        "ornament": mode == "OrnamentsMode",
                        "reason": (
                            f"added a new tab to the menu of "
                            f"{_owner_label(('region', tree_owner))}"
                        ),
                    }
                )

        for asset in op["assets"]:
            menu_region = ctx["menu_category_owner"].get(asset["guid"])
            if menu_region is not None:
                owner = ("region", menu_region)
            else:
                owner = owner_for_new_tab(asset["guid"], anchor, region, ctx)
            if owner is None:
                deferred.append((op, asset["guid"], "category"))
                continue
            seeds.append(
                {
                    "guid": asset["guid"],
                    "owner": owner,
                    "source_mod": op["package_mod"],
                    "source_file": op["file"],
                    "ornament": ornament_flag(asset["guid"]),
                    "reason": (
                        f"defined a new construction category in {_owner_label(owner)}"
                    ),
                }
            )

        tier_level = "categorymode/tier/categories" in op["path"].lower()
        categories = [item for item in op["items"] if item["kind"] == "category"]
        buildings = [item for item in op["items"] if item["kind"] == "building"]

        if tier_level:
            for item in categories:
                owner = owner_for_new_tab(item["guid"], anchor, region, ctx)
                if owner is None:
                    deferred.append((op, item["guid"], "tab"))
                    continue
                seeds.append(
                    {
                        "guid": item["guid"],
                        "owner": owner,
                        "source_mod": op["package_mod"],
                        "source_file": op["file"],
                        # A new tab explicitly added to a region's own tier
                        # list belongs to that region even when the same
                        # category is also defined in another region's menu
                        # (a category can be appended to two tier lists).
                        "dedupe": "owner",
                        "ornament": op_ornament or ornament_flag(item["guid"]),
                        "reason": (
                            f"added a new tab to the menu of {_owner_label(owner)}"
                        ),
                    }
                )
            if buildings:
                warnings.append(
                    f"{op['file']}: a Building was added at the tier list level; "
                    "the scanner could not place it"
                )
            continue

        owners = anchor_owners(op, ctx)
        if not owners and region is not None:
            owners = [("region", region)]
        if not owners:
            # The anchor may be a category the mod itself defines (for example
            # an `add` into its own BuildingList). Inherit that category's
            # owners so its extra leaves reach the same region(s).
            for anchor_guid in op.get("guids") or (
                [op["guid"]] if op["guid"] else []
            ):
                for owner in category_owners.get(anchor_guid, []):
                    if owner not in owners:
                        owners.append(owner)
        if not owners:
            for item in op["items"]:
                deferred.append((op, item["guid"], "item"))
            continue
        for item in op["items"]:
            for owner in owners:
                seeds.append(
                    {
                        "guid": item["guid"],
                        "owner": owner,
                        "source_mod": op["package_mod"],
                        "source_file": op["file"],
                        # An explicit <Item> insertion into a tab's BuildingList
                        # names a real tab, so the same GUID may legitimately
                        # belong to every region whose tab it is inserted into.
                        # Any other item insertion keeps the global first-wins rule.
                        "dedupe": (
                            "owner" if _inserts_into_building_list(op) else "global"
                        ),
                        "ornament": op_ornament or ornament_flag(item["guid"]),
                        "reason": _menu_addition_reason(op, owner),
                    }
                )

    result = seed_result(seeds, definitions, vanilla_categories, names, ctx)
    attributed = {record["guid"] for record in result[2]}
    unattributed: list[dict] = []
    for op, guid, kind in deferred:
        if guid in attributed:
            continue
        if kind == "category" and guid in ctx.get("inserted_categories", ()):
            # The op that inserts this category into a menu is the record that
            # matters; reporting the definition too would double-count one
            # asset under two causes.
            continue
        cause = _classify_miss(op, guid, kind, ctx)
        definition = definitions.get(guid) or vanilla_categories.get(guid) or {}
        unattributed.append(
            {
                "cause": cause,
                "guid": guid,
                "name": definition.get("name") or names.get(guid, ""),
                "kind": kind,
                "mod_id": op["package_mod"],
                "file": op["file"],
                "line": op.get("line", 0),
                "op_type": op["type"],
                "path": op["path"],
                "condition": op.get("condition", ""),
            }
        )
        if cause in EXCLUDED_CAUSES:
            continue
        where = op["path"] or "(no path)"
        a = f"{op['file']}:{op.get('line', 0)}"
        if kind == "category":
            warnings.append(
                f"{a}: could not place new category {guid} from "
                f"{op['mod_id']} (anchor {op['guid'] or '-'}, path {where})"
            )
        elif kind == "tab":
            warnings.append(
                f"{a}: could not place new tab {guid} from "
                f"{op['mod_id']} (anchor {op['guid'] or '-'}, path {where})"
            )
        else:
            warnings.append(
                f"{a}: item {guid} added by {op['mod_id']} could not be "
                f"attributed to a registered session or region "
                f"(cause {cause}, path {where})"
            )
    return result, removed, warnings, unattributed


def seed_result(seeds, definitions, vanilla_categories, names, ctx):
    return expand_and_attribute(seeds, definitions, vanilla_categories, names, ctx)


# ---------------------------------------------------------------------------
# Scan


def assign_packages(mods: list[dict], registry: dict) -> None:
    """Tag every discovered mod with the package that authors it.

    A Panther package is a root mod plus nested component mods, each with its
    own ModID. New Horizons' menu lives in a `new_horizons_buildmenu` component
    inside the `NewHorizons` package, so matching the source mod by ModID alone
    would miss it. Any mod folder under the source mod's folder inherits the
    source ModID as `package_mod`.
    """
    sources = {
        str(entry.get("source_mod"))
        for entry in registry.get("regions", {}).values()
        if isinstance(entry, dict)
        and entry.get("kind") == "modded"
        and entry.get("source_mod")
    }
    roots: dict[str, str] = {}
    for mod in mods:
        if mod["mod_id"] in sources:
            roots[mod["mod_id"]] = str(mod["path"]).rstrip(os.sep)
    ordered = sorted(roots.items(), key=lambda item: len(item[1]), reverse=True)

    for mod in mods:
        path = str(mod["path"])
        package = mod["mod_id"]
        for source, root in ordered:
            if path == root or path.startswith(root + os.sep):
                package = source
                break
        mod["package_mod"] = package


def scan(
    registry: dict,
    assets_path: str | Path,
    roots: list[str | Path],
    include_disabled: bool = False,
    cache: dict | None = None,
) -> dict:
    assets_path = Path(assets_path)
    if not assets_path.is_file():
        raise ScanError(f"vanilla assets.xml not found: {assets_path}")
    root_paths = [Path(root) for root in roots]
    if not root_paths:
        raise ScanError("no mod folders to scan")

    vanilla_categories, names, menu_regions = load_vanilla(assets_path)
    if not menu_regions:
        raise ScanError(
            f"{assets_path} has no ConstructionMenu (25000035); is it the vanilla assets.xml?"
        )

    mods, discover_warnings = discover_mods(root_paths)
    mods, dedupe_warnings = dedupe_mods(mods)
    selected = mods if include_disabled else [mod for mod in mods if not mod["disabled"]]
    assign_packages(selected, registry)
    ops, parse_warnings = collect_ops(selected)

    definitions: dict[str, dict] = {}
    for op in ops:
        for asset in op["assets"]:
            definitions.setdefault(asset["guid"], asset)

    ctx = build_context(registry, menu_regions, vanilla_categories, cache)
    attach_modded_menus(ops, ctx)
    # Everything a ModOp can legitimately name, for the miss classifier: the
    # vanilla asset index, every category a scanned mod defines, and every
    # category already placed in a menu. `mentioned_guids` is what op content
    # (not an anchor) points at, so a category no op ever inserts is known to
    # be unreferenced rather than misplaced.
    ctx["category_defs"] = dict(vanilla_categories)
    ctx["category_defs"].update(definitions)
    ctx["mod_categories"] = set(definitions)
    ctx["child_index"] = build_child_index(ctx["category_defs"])
    mentioned: set[str] = set()
    inserted_categories: set[str] = set()
    for op in ops:
        for item in op["items"]:
            mentioned.add(item["guid"])
            # A category is often referenced with a <Building> tag inside a
            # `BuildingList` (vanilla does exactly this), so membership is
            # decided by what the GUID is, not by the tag that names it.
            if item["guid"] in definitions:
                inserted_categories.add(item["guid"])
    ctx["mentioned_guids"] = mentioned
    ctx["inserted_categories"] = inserted_categories
    # Grow ownership and the category tree through the mods' own menu ops
    # before anything is anchored, so a nested tab reaches its leaves.
    resolve_category_graph(ops, definitions, ctx)
    ctx["known_guids"] = (
        set(names)
        | set(definitions)
        | set(ctx["cat_region"])
        | set(ctx.get("ornament_region", {}))
        | set(ctx["session_categories"])
    )
    (session_sets, base_sets, details), removed, attribute_warnings, unattributed = attribute(
        ops, definitions, vanilla_categories, names, ctx
    )

    warnings = (
        discover_warnings
        + dedupe_warnings
        + parse_warnings
        + attribute_warnings
    )

    regions_out: dict[str, dict] = {}
    for key in ctx["region_keys"]:
        info = ctx["regions"][key]
        preset = info["preset_items"]
        curated = info["curated_items"]
        scanned = base_sets.get(key, {})
        kind = info["kind"]
        source = info["source_mod"]

        # The scan contributes everything it attributes to this region that
        # the preset membership does not already enumerate. A curated GUID the
        # scan can now see is pruned from `curated` on write, so each GUID is
        # enumerated once per region.
        contribution = {
            guid: rec for guid, rec in scanned.items() if guid not in preset
        }
        already_in_preset = {
            guid: rec for guid, rec in scanned.items() if guid in preset
        }
        from_scan = sorted(contribution, key=int)
        menu_items = sorted(set(preset) | set(from_scan) | set(curated), key=int)

        if kind == "modded":
            # The defining mod's own menu fills a modded region. When it is not
            # in the scanned roots the prior completeness state stands.
            defining_seen = any(
                rec["source_mod"] == source for rec in scanned.values()
            )
            if defining_seen:
                menu_items_complete = True
            else:
                menu_items_complete = info["menu_items_complete"] and bool(menu_items)
        else:
            menu_items_complete = info["menu_items_complete"]

        regions_out[key] = {
            "menu_key": info["menu_key"],
            "display_name": info["display_name"],
            "kind": kind,
            "region_asset": info["region_asset"],
            "source_mod": source,
            "has_sessions": any(s["region"] == key for s in ctx["sessions"]),
            "menu_items": menu_items,
            "menu_items_count": len(menu_items),
            "menu_items_complete": menu_items_complete,
            "from_preset": sorted(preset, key=int),
            "from_scan": from_scan,
            "from_scan_count": len(from_scan),
            "from_preset_count": len(preset),
            "curated": sorted(curated, key=int),
            "curated_count": len(curated),
            "from_scan_detail": [contribution[g] for g in from_scan],
            "already_in_preset": sorted(already_in_preset, key=int),
            "by_mod": _by_mod(contribution),
        }

    sessions_out: dict[str, dict] = {}
    for session in ctx["sessions"]:
        guid = session["session_guid"]
        declared = session["categories"] | session["items"]
        scanned = session_sets.get(guid, {})
        additions = {g: rec for g, rec in scanned.items() if g not in declared}
        declared_seen = {g: rec for g, rec in scanned.items() if g in declared}
        sessions_out[guid] = {
            "session_name": session["session_name"],
            "mod_id": session["mod_id"],
            "region": session["region"],
            "session_additions": sorted(additions, key=int),
            "session_additions_detail": [additions[g] for g in sorted(additions, key=int)],
            "already_declared": sorted(declared_seen, key=int),
            "by_mod": _by_mod(additions),
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "assets": str(assets_path),
        "roots": [str(root) for root in root_paths],
        "region_keys": list(ctx["region_keys"]),
        "mods": [
            {
                "mod_id": mod["mod_id"],
                "version": mod["version"],
                "name": mod["name"],
                "path": str(mod["path"]),
                "root": str(mod["root"]),
                "enabled": not mod["disabled"],
            }
            for mod in mods
        ],
        "regions": regions_out,
        "sessions": sessions_out,
        "removed": removed,
        "unattributed": unattributed,
        "warnings": warnings,
        "details": details,
    }


def _by_mod(records: dict[str, dict]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for guid, record in records.items():
        grouped.setdefault(record["source_mod"], []).append(guid)
    return {
        mod: sorted(guids, key=int) for mod, guids in sorted(grouped.items())
    }


# ---------------------------------------------------------------------------
# Region presets and scanner output


REGIONS_DIR_NAME = "regions"
MODS_DIR_NAME = "mods"


def default_regions_dir(registry_path: str | Path) -> Path:
    """The hand-maintained per-region files beside a registry."""
    return Path(registry_path).parent / REGIONS_DIR_NAME


def default_mods_dir(registry_path: str | Path) -> Path:
    """The scanner-output files beside a registry."""
    return Path(registry_path).parent / MODS_DIR_NAME


def _as_guid_list(raw: object) -> list[str]:
    values: set[str] = set()
    if isinstance(raw, list):
        for item in raw:
            text = as_digits(item)
            if text:
                values.add(text)
    return sorted(values, key=int)


def load_region_presets(regions_dir: object) -> dict:
    """A cache-shaped view of the region files for `scan()`.

    `scan()` only needs each region's `from_preset` (the hand-maintained
    `base_items`) and `curated` so it can subtract them from the scanned
    contribution. Region metadata and sessions come from the merged registry.
    """
    cache = {"schema_version": SCHEMA_VERSION, "regions": {}}
    folders = (
        regions_dir
        if isinstance(regions_dir, (list, tuple))
        else [regions_dir]
    )
    for folder in folders:
        path_dir = Path(folder)
        if not path_dir.is_dir():
            continue
        for path in sorted(path_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(data, dict):
                continue
            key = str(data.get("menu_key") or path.stem).strip()
            cache["regions"][key] = {
                "from_preset": _as_guid_list(data.get("base_items", [])),
                "from_scan": [],
                "curated": _as_guid_list(data.get("curated", [])),
            }
    return cache


def build_mod_files(result: dict) -> dict[str, dict]:
    """Group each region's scanned contribution by its source mod.

    `from_scan_detail` already excludes the region's preset and carries the
    per-item `source_mod` and `source_file`, so this is a straight regroup.
    The session-owned items are not here at all: `scan()` attributed them to
    a session, never to a region.
    """
    metadata = {mod["mod_id"]: mod for mod in result.get("mods", [])}
    region_order = list(result.get("region_keys", []))
    files: dict[str, dict] = {}
    for key in region_order:
        region = result["regions"].get(key, {})
        for record in region.get("from_scan_detail", []):
            guid = as_digits(record.get("guid"))
            mod_id = str(record.get("source_mod") or "").strip()
            if not guid or not mod_id:
                continue
            meta = metadata.get(mod_id, {})
            entry = files.setdefault(
                mod_id,
                {
                    "mod_id": mod_id,
                    "version": str(meta.get("version", "0")),
                    "regions": {},
                    "provenance": {},
                },
            )
            region_list = entry["regions"].setdefault(key, [])
            if guid not in region_list:
                region_list.append(guid)
            entry["provenance"][guid] = str(
                record.get("source_file")
                or meta.get("path")
                or mod_id
            )
    for entry in files.values():
        ordered_regions: dict[str, list[str]] = {}
        for key in region_order:
            if key in entry["regions"]:
                ordered_regions[key] = sorted(entry["regions"][key], key=int)
        for key in sorted(entry["regions"]):
            if key not in ordered_regions:
                ordered_regions[key] = sorted(entry["regions"][key], key=int)
        entry["regions"] = ordered_regions
        entry["provenance"] = dict(
            sorted(entry["provenance"].items(), key=lambda item: int(item[0]))
        )
    return dict(sorted(files.items()))


def _mod_file_name(mod_id: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_]", "_", mod_id).strip("_") or "mod"
    return f"{safe}.json"


def sanitize_mod_id(mod_id: str) -> str:
    """Turn a third-party ModID into an identifier the generator accepts.

    The generator rejects a `mod_id` containing whitespace (generate.py). A
    library ModID may read "Cheat Menu" or "[Maug] Das Windkraftwerk"; collapse
    every run of disallowed characters to one underscore. The original spelling
    is kept beside it as `source_name`.
    """
    clean = re.sub(r"[^A-Za-z0-9_]+", "_", mod_id.strip())
    return clean.strip("_") or "mod"


def render_mod_files(result: dict) -> dict[str, str]:
    """Serialise one scanner file per source mod, deterministically.

    The output `mod_id` is a generator-valid identifier; the untouched ModID is
    written as `source_name`. Two distinct ModIDs that sanitise to the same
    identifier get a numeric suffix so neither file is lost.
    """
    rendered: dict[str, str] = {}
    used: dict[str, str] = {}
    for entry in build_mod_files(result).values():
        source_name = entry["mod_id"]
        mod_id = sanitize_mod_id(source_name)
        if mod_id in used and used[mod_id] != source_name:
            suffix = 2
            while f"{mod_id}_{suffix}" in used:
                suffix += 1
            mod_id = f"{mod_id}_{suffix}"
        used[mod_id] = source_name
        data = {
            "mod_id": mod_id,
            "source_name": source_name,
            "version": entry["version"],
            "regions": entry["regions"],
            "provenance": entry["provenance"],
        }
        rendered[_mod_file_name(mod_id)] = (
            json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        )
    return rendered


def write_mod_files(
    mods_dir: str | Path, result: dict, prune: bool = True
) -> list[str]:
    """Write `configs/mods/*.json`, one file per source mod.

    A file that no longer appears in the attribution is removed when it looks
    scanner-generated (it carries a `mod_id`), so a removed provider drops its
    items. Hand-authored files without a `mod_id` are never touched.
    """
    folder = Path(mods_dir)
    folder.mkdir(parents=True, exist_ok=True)
    rendered = render_mod_files(result)
    messages: list[str] = []
    for name in sorted(rendered):
        path = folder / name
        text = rendered[name]
        try:
            previous = path.read_text(encoding="utf-8")
        except OSError:
            previous = None
        if previous != text:
            path.write_text(text, encoding="utf-8")
            messages.append(f"wrote mod file {path}")
    if prune:
        for path in sorted(folder.glob("*.json")):
            if path.name in rendered:
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(data, dict) and "mod_id" in data:
                path.unlink()
                messages.append(f"removed stale mod file {path}")
    if not messages:
        messages.append(f"mod files under {folder} are already up to date")
    return messages


def default_fragment_dirs(registry_path: str | Path) -> list[Path]:
    """The Enclave fragment folder beside a registry: `<dir>/enclaves`."""
    return [Path(registry_path).parent / "enclaves"]


def write_scan_outputs(
    registry_path: str | Path,
    result: dict,
    mods_dir: str | Path | None = None,
) -> str:
    """Write the scanner output: one mods file per source mod.

    The base registry, the region files and the Enclave files are never
    written here. Region `curated` is hand-maintained, so the scanner does not
    prune it.
    """
    path = Path(registry_path)
    if mods_dir is None:
        mods_dir = default_mods_dir(path)
    return "\n".join(write_mod_files(mods_dir, result))


# ---------------------------------------------------------------------------
# Population unlock derivation and check (SBR-31 step 8)

PLAIN_TRIGGER_CONDITIONS = {
    "ConditionPlayerCounter",
    "ConditionTimer",
    "ConditionActiveSession",
}


def _is_test_xml(path: Path, root: Path) -> bool:
    """True for XML fixtures under a test/fixtures folder or named like a test."""
    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = Path(path.name)
    dir_parts = {part.lower() for part in relative.parts[:-1]}
    if dir_parts & {"test", "tests", "fixtures"}:
        return True
    name = relative.name.lower()
    return (
        name.startswith("test_")
        or name.endswith("_test.xml")
        or name == "tests.xml"
    )


def derive_population_rules(
    mod_folder: str | Path,
) -> tuple[dict[str, list[tuple[str, int, str]]], list[dict]]:
    """Read a mod folder and derive its plain population unlock triggers.

    A plain trigger is a `Trigger` asset whose action is `ActionUnlockAsset`
    with `UnlockAssets`, and whose only conditions are one
    `ConditionPlayerCounter` of kind `PopulationByLevel` plus optional
    `ConditionTimer` and `ConditionActiveSession`. The counter may sit at the
    top level or inside a `SubTrigger`.

    Returns `(rules, skipped)`:
      * `rules` maps an unlocked item GUID to a list of
        `(level_guid, count, trigger_guid)` rows, one per naming trigger.
      * `skipped` records triggers that unlock assets but are not plain, each a
        dict with `trigger`, `reason`, `items` and `file`. Creative-only
        triggers, multi-counter or other-condition triggers are recorded.
        Unhide-only preview triggers have no `UnlockAssets` and are ignored.
    """
    root_dir = Path(mod_folder)
    rows: dict[str, list[tuple[str, int, str]]] = {}
    skipped: list[dict] = []
    if not root_dir.is_dir():
        return rows, skipped
    for path in sorted(root_dir.rglob("*.xml")):
        name = path.name.lower()
        if "assets" not in name and "include" not in name:
            continue
        if _is_test_xml(path, root_dir):
            continue
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError):
            continue
        for asset in root.iter("Asset"):
            if (asset.findtext("Template") or "").strip() != "Trigger":
                continue
            tguid = (asset.findtext("Values/Standard/GUID") or "").strip()
            unlocks = [
                element.text.strip()
                for element in asset.iterfind(
                    ".//ActionUnlockAsset/UnlockAssets/Item/Asset"
                )
                if element.text and element.text.strip()
            ]
            if not unlocks:
                # Unhide-only preview triggers land here too.
                continue
            templates = [
                (element.text or "").strip()
                for element in asset.iter("Template")
                if element.text and element.text.strip()
            ]
            if "ConditionIsCreativeMode" in templates:
                skipped.append(
                    {
                        "trigger": tguid,
                        "reason": "creative-only trigger (ConditionIsCreativeMode)",
                        "items": unlocks,
                        "file": str(path),
                    }
                )
                continue
            counters: list[tuple[str, int]] = []
            counter_error: str | None = None
            for counter in asset.iter("ConditionPlayerCounter"):
                kind = (counter.findtext("PlayerCounter") or "").strip()
                if kind != "PopulationByLevel":
                    continue
                level = (counter.findtext("Context") or "").strip()
                amount_text = (counter.findtext("CounterAmount") or "").strip()
                try:
                    amount = int(amount_text)
                except ValueError:
                    counter_error = f"invalid CounterAmount {amount_text!r}"
                    break
                counters.append((level, amount))
            if counter_error is not None:
                skipped.append(
                    {
                        "trigger": tguid,
                        "reason": counter_error,
                        "items": unlocks,
                        "file": str(path),
                    }
                )
                continue
            others = sorted(
                {
                    template
                    for template in templates
                    if template.startswith("Condition")
                    and template not in PLAIN_TRIGGER_CONDITIONS
                }
            )
            if len(counters) != 1:
                skipped.append(
                    {
                        "trigger": tguid,
                        "reason": f"{len(counters)} population counters",
                        "items": unlocks,
                        "file": str(path),
                    }
                )
                continue
            if others:
                skipped.append(
                    {
                        "trigger": tguid,
                        "reason": "other conditions: " + ",".join(others),
                        "items": unlocks,
                        "file": str(path),
                    }
                )
                continue
            level, count = counters[0]
            for item in unlocks:
                rows.setdefault(item, []).append((level, count, tguid))
    return rows, skipped


def _iter_population_rows(
    path: object,
    doc: object,
    addons: object = (),
):
    """Yield every row of an Enclave file and its add-ons.

    Each yielded tuple is `(source_path, row, guid, unlock, tiers)` where
    `tiers` is the merged base-plus-add-on tier-name to GUID map.
    """
    sources: list[tuple[Path, dict]] = []
    if isinstance(doc, dict):
        sources.append((Path(str(path)), doc))
    for addon in addons or ():
        if isinstance(addon, (tuple, list)) and len(addon) == 2:
            addon_path, addon_doc = addon
            if isinstance(addon_doc, dict):
                sources.append((Path(str(addon_path)), addon_doc))
    tiers: dict[str, str] = {}
    for _source_path, source_doc in sources:
        raw_tiers = source_doc.get("tiers") or {}
        if not isinstance(raw_tiers, dict):
            continue
        for name, value in raw_tiers.items():
            guid = as_digits(value)
            if (
                isinstance(name, str)
                and name.strip()
                and guid is not None
                and name not in tiers
            ):
                tiers[name] = guid
    for source_path, source_doc in sources:
        for section in ("tabs", "menu", "other"):
            raw_rows = source_doc.get(section) or []
            if not isinstance(raw_rows, list):
                continue
            for row in raw_rows:
                if not isinstance(row, dict):
                    continue
                guid = as_digits(row.get("guid"))
                if guid is None:
                    continue
                yield source_path, row, guid, row.get("unlock"), tiers


def check_population_rows(
    enclave_entries: object,
    rules: dict[str, list[tuple[str, int, str]]],
    skipped: object = (),
) -> dict:
    """Compare Enclave population rows with derived XML rules.

    `enclave_entries` is a list of `(path, doc)` or `(path, doc, addons)` where
    `addons` is a list of `(path, doc)` pairs, or a single such entry.
    `rules` and `skipped` are the two values returned by
    `derive_population_rules(mod_folder)`.

    A row whose tier and count match the earliest (lowest-count) plain trigger
    is a silent MATCH. A mismatch is CONFLICT (error), a row with no plain
    trigger is UNCONFIRMED (warning with its reason), and an undefined tier is
    UNKNOWN_TIER (error). A start/entry/tier_good row that a plain trigger also
    unlocks is an INFO line, never a failure.
    """
    findings: list[dict] = []
    summary = {
        "rows": 0,
        "matches": 0,
        "conflicts": 0,
        "unconfirmed": 0,
        "unknown_tiers": 0,
        "infos": 0,
        "findings": findings,
    }
    skipped_by_item: dict[str, list[str]] = {}
    for entry in skipped or ():
        if isinstance(entry, dict):
            trigger = str(entry.get("trigger", "")).strip()
            reason = str(entry.get("reason", "")).strip()
            items = entry.get("items", []) or []
            label = f"trigger {trigger}: {reason}" if trigger else reason
            for item in items:
                skipped_by_item.setdefault(str(item), []).append(label)
        elif isinstance(entry, (tuple, list)) and len(entry) >= 2:
            label = f"trigger {entry[0]}: {entry[1]}"
            if len(entry) >= 3:
                for item in entry[2] or ():
                    skipped_by_item.setdefault(str(item), []).append(label)

    if isinstance(enclave_entries, (tuple, list)):
        if (
            len(enclave_entries) == 2
            and isinstance(enclave_entries[0], (str, Path))
            and isinstance(enclave_entries[1], dict)
        ):
            entries = [enclave_entries]
        else:
            entries = list(enclave_entries)
    else:
        entries = [enclave_entries]

    for entry in entries:
        if isinstance(entry, (tuple, list)) and entry:
            path = entry[0]
            doc = entry[1] if len(entry) > 1 else {}
            addons = entry[2] if len(entry) > 2 else ()
        elif isinstance(entry, dict):
            path = entry.get("path", "<memory>")
            doc = entry
            addons = ()
        else:
            continue
        for source_path, row, guid, unlock, tiers in _iter_population_rows(
            path, doc, addons
        ):
            if (
                isinstance(unlock, dict)
                and "tier" in unlock
                and "count" in unlock
            ):
                summary["rows"] += 1
                tier_name = unlock.get("tier")
                count = unlock.get("count")
                level = (
                    tiers.get(tier_name)
                    if isinstance(tier_name, str)
                    else None
                )
                if level is None:
                    summary["unknown_tiers"] += 1
                    findings.append(
                        {
                            "kind": "UNKNOWN_TIER",
                            "file": str(source_path),
                            "guid": guid,
                            "tier": tier_name,
                            "count": count,
                            "message": (
                                f"{source_path}: row {guid}: unknown tier "
                                f"{tier_name!r} (known: "
                                f"{', '.join(sorted(tiers)) or 'none'})"
                            ),
                        }
                    )
                    continue
                got = rules.get(guid) or []
                if not got:
                    summary["unconfirmed"] += 1
                    reasons = skipped_by_item.get(guid) or []
                    because = (
                        "; ".join(reasons)
                        if reasons
                        else "no plain population trigger names this item "
                        "(compound condition, creative-only trigger, quest "
                        "unlock, or a trigger in a file the scanner cannot read)"
                    )
                    findings.append(
                        {
                            "kind": "UNCONFIRMED",
                            "file": str(source_path),
                            "guid": guid,
                            "declared_level": level,
                            "declared_count": count,
                            "message": (
                                f"{source_path}: row {guid}: no plain "
                                f"population trigger for {tier_name} ({level}) "
                                f"count {count}; {because}"
                            ),
                        }
                    )
                    continue
                best = min(got, key=lambda item: (item[1], item[2]))
                xml_level, xml_count, trigger = best
                if (xml_level, xml_count) == (level, count):
                    summary["matches"] += 1
                    continue
                summary["conflicts"] += 1
                findings.append(
                    {
                        "kind": "CONFLICT",
                        "file": str(source_path),
                        "guid": guid,
                        "declared_level": level,
                        "declared_count": count,
                        "xml_level": xml_level,
                        "xml_count": xml_count,
                        "trigger": trigger,
                        "message": (
                            f"{source_path}: row {guid}: declares tier "
                            f"{tier_name} ({level}) count {count}, but XML "
                            f"trigger {trigger} has level {xml_level} count "
                            f"{xml_count}"
                        ),
                    }
                )
            elif isinstance(unlock, str) and unlock in (
                "start",
                "entry",
                "tier_good",
            ):
                got = rules.get(guid) or []
                if not got:
                    continue
                best = min(got, key=lambda item: (item[1], item[2]))
                summary["infos"] += 1
                findings.append(
                    {
                        "kind": "INFO",
                        "file": str(source_path),
                        "guid": guid,
                        "unlock": unlock,
                        "xml_level": best[0],
                        "xml_count": best[1],
                        "trigger": best[2],
                        "message": (
                            f"{source_path}: row {guid}: declared {unlock}, "
                            f"but trigger {best[2]} unlocks it at level "
                            f"{best[0]} count {best[1]}"
                        ),
                    }
                )
    return summary


def load_population_enclaves(
    registry_path: str | Path,
) -> list[tuple[Path, dict, list[tuple[Path, dict]]]]:
    """Read Enclave files and their add-ons beside a registry for the check."""
    base_dir = Path(registry_path).parent
    enclaves_dir = base_dir / generate.DEFAULT_SESSIONS_DIR_NAME
    addons_dir = base_dir / generate.DEFAULT_ADDONS_DIR_NAME
    entries: list[tuple[Path, dict, list[tuple[Path, dict]]]] = []
    if not enclaves_dir.is_dir():
        return entries
    for path in sorted(enclaves_dir.glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(doc, dict):
            continue
        addons: list[tuple[Path, dict]] = []
        mod_id = str(doc.get("mod_id") or "").strip()
        addon_folder = addons_dir / mod_id if mod_id else None
        if addon_folder is not None and addon_folder.is_dir():
            for addon_path in sorted(addon_folder.glob("*.json")):
                try:
                    addon_doc = json.loads(addon_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                if isinstance(addon_doc, dict):
                    addons.append((addon_path, addon_doc))
        entries.append((path, doc, addons))
    return entries


def check_enclave_population(
    enclave_entries: object,
    mod_folders: object,
) -> dict:
    """Run the population check for every Enclave whose mod folder is known.

    `mod_folders` is a mapping of mod_id to folder path, or the scanner's mod
    record list. A missing mod folder is skipped with one line, never a
    failure (a public CI runner has no mods). Findings from every Enclave are
    merged into one summary.
    """
    by_id: dict[str, Path] = {}
    if isinstance(mod_folders, dict):
        for mod_id, path in mod_folders.items():
            by_id[str(mod_id)] = Path(str(path))
    else:
        for mod in mod_folders or ():
            if (
                isinstance(mod, dict)
                and mod.get("mod_id")
                and mod.get("path")
            ):
                by_id.setdefault(str(mod["mod_id"]), Path(str(mod["path"])))
    combined = {
        "rows": 0,
        "matches": 0,
        "conflicts": 0,
        "unconfirmed": 0,
        "unknown_tiers": 0,
        "infos": 0,
        "findings": [],
        "enclaves": {},
    }
    for path, doc, addons in enclave_entries or ():
        name = str(path)
        mod_id = str(doc.get("mod_id") or "").strip() if isinstance(doc, dict) else ""
        folder = by_id.get(mod_id)
        if folder is None or not folder.is_dir():
            line = (
                f"{path}: population check skipped: mod folder for "
                f"{mod_id!r} is not available"
            )
            combined["enclaves"][name] = {
                "mod_id": mod_id,
                "skipped": line,
            }
            continue
        rules, skipped = derive_population_rules(folder)
        result = check_population_rows([(path, doc, addons)], rules, skipped)
        for key in (
            "rows",
            "matches",
            "conflicts",
            "unconfirmed",
            "unknown_tiers",
            "infos",
        ):
            combined[key] += result[key]
        combined["findings"].extend(result["findings"])
        combined["enclaves"][name] = {
            "mod_id": mod_id,
            "mod_folder": str(folder),
            "rows": result["rows"],
            "matches": result["matches"],
            "conflicts": result["conflicts"],
            "unconfirmed": result["unconfirmed"],
            "unknown_tiers": result["unknown_tiers"],
            "infos": result["infos"],
            "skipped_triggers": [
                {
                    "trigger": entry.get("trigger"),
                    "reason": entry.get("reason"),
                }
                for entry in skipped
            ],
        }
    return combined


def suggest_population_rows(
    mod_folder: str | Path,
    tier_names: dict[str, str],
) -> tuple[list[dict], list[dict]]:
    """Build ready-to-paste rows from a mod folder's plain population triggers.

    `tier_names` maps a level GUID to its name in an Enclave file. Returns
    `(rows, skipped)`; each row is `{"guid": int, "unlock": {"tier": name,
    "count": int}}`. When a level has no tier name, the placeholder
    `tier_<guid>` is used so the caller can report it.
    """
    derived, skipped = derive_population_rules(mod_folder)
    rows: list[dict] = []
    for item in sorted(derived, key=int):
        best = min(derived[item], key=lambda entry: (entry[1], entry[2]))
        level, count = best[0], best[1]
        tier_name = tier_names.get(level) or f"tier_{level}"
        rows.append(
            {
                "guid": int(item),
                "unlock": {"tier": tier_name, "count": count},
            }
        )
    return rows, skipped


# ---------------------------------------------------------------------------
# Reporting


def render_report(result: dict, registry_path: str | None) -> str:
    out: list[str] = []
    out.append("Session Based Regions - installed-mod scan (offline, read-only)")
    if registry_path:
        out.append(f"registry: {registry_path}")
    out.append(f"assets: {result['assets']}")
    out.append(f"roots: {len(result['roots'])}")
    enabled = sum(1 for mod in result["mods"] if mod["enabled"])
    out.append(f"mods discovered: {len(result['mods'])} ({enabled} enabled)")
    out.append("")

    for key, region in result["regions"].items():
        tag = "" if region["has_sessions"] else "  [no session in this region]"
        source = (
            f", source mod {region['source_mod']}"
            if region.get("source_mod")
            else f", region asset {region['region_asset']}"
        )
        out.append(
            f"{key} [{region['kind']}] ({region['display_name']}){source}{tag}: "
            f"{region['from_preset_count']} preset + "
            f"{region['from_scan_count']} scanned + "
            f"{region['curated_count']} curated "
            f"= {region['menu_items_count']} menu items"
        )
        for record in region["from_scan_detail"]:
            out.append(
                f"  + {record['name'] or '(unnamed)'} ({record['guid']}) "
                f"from {record['source_mod']} - {record['reason']}"
            )
        if region["already_in_preset"]:
            out.append(
                f"  already in preset (skipped): "
                f"{len(region['already_in_preset'])}"
            )
    out.append("")

    for guid, session in result["sessions"].items():
        out.append(
            f"{session['session_name']} ({guid}) - region {session['region']}, "
            f"mod {session['mod_id']}"
        )
        out.append(f"  scanned additions: {len(session['session_additions'])}")
        for record in session["session_additions_detail"]:
            out.append(
                f"  + {record['name'] or '(unnamed)'} ({record['guid']}) "
                f"from {record['source_mod']} - {record['reason']}"
            )
        if session["already_declared"]:
            out.append(
                f"  attributed but already declared by the session (skipped): "
                f"{len(session['already_declared'])}"
            )
    out.append("")

    if result["removed"]:
        out.append(f"removals seen (not applied; locking an extra item is harmless): "
                   f"{len(result['removed'])}")
    unattributed = result.get("unattributed", [])
    out.append(f"unattributed construction-menu items: {len(unattributed)}")
    grouped: dict[str, list[dict]] = {}
    for record in unattributed:
        grouped.setdefault(record["cause"], []).append(record)
    for cause in sorted(grouped):
        records = grouped[cause]
        example = records[0]
        reason = EXCLUDED_CAUSES.get(cause, "NOT EXPLAINED - coverage test must fail")
        out.append(f"  {cause}: {len(records)} - {reason}")
        out.append(
            f"    e.g. {example['name'] or '(unnamed)'} ({example['guid']}) "
            f"from {example['mod_id']} at {example['file']}:{example['line']}"
        )
    population = result.get("population")
    if isinstance(population, dict):
        out.append("")
        out.append("population check:")
        for name, entry in population.get("enclaves", {}).items():
            if entry.get("skipped"):
                out.append(f"  {entry['skipped']}")
                continue
            out.append(
                f"  {Path(name).name}: rows {entry.get('rows', 0)}  "
                f"match {entry.get('matches', 0)}  "
                f"conflict {entry.get('conflicts', 0)}  "
                f"unconfirmed {entry.get('unconfirmed', 0)}  "
                f"unknown_tier {entry.get('unknown_tiers', 0)}  "
                f"info {entry.get('infos', 0)}"
            )
            for skipped in entry.get("skipped_triggers", []):
                out.append(
                    f"    skipped trigger {skipped.get('trigger')}: "
                    f"{skipped.get('reason')}"
                )
        for finding in population.get("findings", []):
            out.append(f"  {finding.get('kind')}: {finding.get('message')}")
    out.append(f"warnings: {len(result['warnings'])}")
    for warning in result["warnings"]:
        out.append(f"  - {warning}")
    return "\n".join(out).rstrip() + "\n"


# ---------------------------------------------------------------------------
# CLI


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    parser.add_argument(
        "--assets",
        help="extracted vanilla assets.xml; required for a scan, no default path",
    )
    parser.add_argument("--game-dir", help="Anno 1800 install; <game-dir>/mods is scanned")
    parser.add_argument("--mods-root", action="append", help="Extra mod folder; repeatable")
    parser.add_argument("--documents", help="Documents/Anno 1800/mods folder")
    parser.add_argument("--modio", help="mod.io mods folder")
    parser.add_argument("--no-autodetect", action="store_true",
                        help="Only scan the folders you pass")
    parser.add_argument("--include-disabled", action="store_true")
    parser.add_argument("--json", action="store_true", help="Print the JSON report")
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write configs/mods/*.json",
    )
    parser.add_argument(
        "--suggest-population",
        nargs="+",
        metavar=("MOD_FOLDER", "ENCLAVE_FILE"),
        help=(
            "Print ready-made {guid, unlock} population rows derived from "
            "MOD_FOLDER's triggers. Pass the Enclave file to map tier names; "
            "without it, the tier names come from configs/enclaves beside "
            "--registry."
        ),
    )
    parser.add_argument("--strict", action="store_true",
                        help="Exit 1 when there are warnings")
    return parser.parse_args(argv)


def _suggest_population_main(args: argparse.Namespace) -> int:
    targets = list(args.suggest_population or [])
    if len(targets) not in (1, 2):
        raise ScanError(
            "--suggest-population takes <mod_folder> [<enclave_file>]"
        )
    mod_folder = Path(targets[0])
    if not mod_folder.is_dir():
        raise ScanError(f"mod folder not found: {mod_folder}")
    tier_names: dict[str, str] = {}
    docs: list[dict] = []
    if len(targets) == 2:
        enclave_path = Path(targets[1])
        try:
            doc = json.loads(enclave_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ScanError(f"cannot read Enclave file {enclave_path}: {error}")
        if isinstance(doc, dict):
            docs.append(doc)
    else:
        for _path, doc, addons in load_population_enclaves(args.registry):
            docs.append(doc)
            for _addon_path, addon_doc in addons:
                docs.append(addon_doc)
    for doc in docs:
        raw_tiers = doc.get("tiers") or {}
        if not isinstance(raw_tiers, dict):
            continue
        for name, value in raw_tiers.items():
            guid = as_digits(value)
            if isinstance(name, str) and name.strip() and guid is not None:
                tier_names.setdefault(guid, name)
    rows, skipped = suggest_population_rows(mod_folder, tier_names)
    for row in rows:
        unlock = row["unlock"]
        if str(unlock.get("tier", "")).startswith("tier_"):
            print(
                f"note: no Enclave tier name maps level {unlock['tier'][5:]}; "
                f"using {unlock['tier']}",
                file=sys.stderr,
            )
        print("  " + json.dumps(row, ensure_ascii=False))
    for entry in skipped:
        print(
            f"-- skipped trigger {entry.get('trigger')}: {entry.get('reason')}",
            file=sys.stderr,
        )
    print(
        f"-- {len(rows)} population rows from {mod_folder}",
        file=sys.stderr,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.suggest_population:
            return _suggest_population_main(args)
        if not args.assets:
            raise ScanError("--assets is required for a scan")
        registry_path = Path(args.registry)
        try:
            # The base registry carries no regions or sessions: merge the
            # region files and the session fragments so attribution and the
            # session-owned exclusion see the whole build.
            registry = generate.load_registry_data(registry_path)
        except generate.PolicyError as error:
            raise ScanError(str(error))

        cache = load_region_presets(default_regions_dir(registry_path))

        roots, missing = resolve_roots(
            args.game_dir,
            mods_root=args.mods_root,
            documents=args.documents,
            modio=args.modio,
            autodetect=not args.no_autodetect,
        )
        if not roots:
            raise ScanError(
                "no mod folders found. Pass --game-dir and/or --mods-root."
            )
        result = scan(
            registry,
            args.assets,
            roots,
            include_disabled=args.include_disabled,
            cache=cache,
        )
        for path in missing:
            result["warnings"].append(f"mod folder not found: {path}")

        enclave_entries = load_population_enclaves(registry_path)
        if enclave_entries:
            population = check_enclave_population(enclave_entries, result["mods"])
            result["population"] = population
            errors: list[str] = []
            for finding in population["findings"]:
                kind = finding.get("kind")
                if kind in ("CONFLICT", "UNKNOWN_TIER"):
                    errors.append(f"{kind}: {finding.get('message')}")
                elif kind == "UNCONFIRMED":
                    result["warnings"].append(
                        f"UNCONFIRMED: {finding.get('message')}"
                    )
            if errors:
                raise ScanError("\n".join(errors))

        if args.write:
            message = write_scan_outputs(registry_path, result)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(render_report(result, str(registry_path)), end="")
            print(message)
        elif args.json:
            print(json.dumps(result, indent=2))
        else:
            print(render_report(result, str(registry_path)), end="")
    except ScanError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.strict and result["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
