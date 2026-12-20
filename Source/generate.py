"""Session Based Regions - offline policy generator (dry run only).

Reads the base registry and its per-region and per-mod data files, validates
them, and computes the hide set for every registered session:

    menu_items(R) = base_items(R) + curated(R) + every mod's regions[R]
    own_items(S)  = categories + items + scanned session_additions(S)

    hide_set(S) = menu_items(R) + every other session's own items in R
                  - keep_unlocked(S) - global_keep_unlocked

where R is the session's region menu key. The data files are the source:

  * configs/regions/<key>.json - one hand-maintained file per region:
    base_items, curated, never_unlock, the region metadata and its vanilla
    sessions. `menu_items` is DERIVED here, never stored.
  * configs/mods/<mod_id>.json - scanner output, one file per source mod:
    its per-region scanned additions and the GUID - source path provenance.
    Session-owned items never appear; they live in configs/enclaves/*.json.

The base registry holds only shared data: schema_version, library, menu_asset,
global_keep_unlocked, guid_library and notes.

This job writes no XML, no Lua and allocates no GUIDs. The policy object it
builds is the single input a later job will hand to an emitter; see
Policy.emission_plan(), emit_assets_xml() and emit_lua().

Usage:
  python3 -I generate.py --dry-run
  python3 -I generate.py --registry configs/registry.json --json
  python3 -I generate.py --import-presets

--import-presets reads the four curated per-region presets and writes their
tabs + leaves + containers into each region file's `base_items`. It is
idempotent and preserves curated, never_unlock, the owner note, the vanilla
sessions and every session fragment byte for byte.

Exit codes: 0 success, 2 a registry or argument error (message on stderr).
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SCHEMA_VERSION = 1
# The four region keys the game ships. They are always required, and they are
# the only keys that may be declared `kind: vanilla`. Any other key is a modded
# region and must say which mod defines its construction menu.
VANILLA_REGION_KEYS = ("Moderate", "Colony01", "Arctic", "Africa")
# Region asset (the `<Region>` asset behind each construction-menu key), as the
# owner confirmed from the archives. A vanilla region declares this value; it is
# descriptive policy data here, not an override.
VANILLA_REGION_ASSETS = {
    "Moderate": "5000000",
    "Colony01": "5000001",
    "Africa": "114327",
    "Arctic": "160001",
}
REGION_KINDS = ("vanilla", "modded")
# The vanilla sessions are stored per region, but the emitter allocates its
# restore triggers in this stable order. Keeping it here means the emitted
# bytes do not move when a region file is reorganised.
VANILLA_SESSION_ORDER = ("180023", "180025", "112132", "180045", "110934")
DEFAULT_REGISTRY = Path(__file__).resolve().parent / "configs" / "registry.json"
# A session descriptor lives in its own fragment, not in the base registry.
# The default folder sits beside the registry it feeds.
DEFAULT_SESSIONS_DIR_NAME = "enclaves"
LEGACY_SESSIONS_DIR_NAME = "sessions"
# Region metadata and the scanner's per-mod attribution sit beside the
# registry too. One file per region, one file per source mod.
DEFAULT_REGIONS_DIR_NAME = "regions"
DEFAULT_MODS_DIR_NAME = "mods"
# Every field a session fragment may declare. A fragment is the modder-facing
# unit: one JSON object holding one session descriptor, with no Lua, no trigger
# and no guid_library. Anything outside this set is a typo the build must name.
SESSION_FIELDS = (
    "mod_id",
    "mod_name",
    "session_guid",
    "session_name",
    "region",
    "script_prefix",
    "guid_range",
    "categories",
    "items",
    "session_additions",
    "content_items",
    "progression_items",
    "progression_thresholds",
    "always_on_entry",
    "tier_goods",
    "keep_unlocked",
    "placeholder",
    "note",
)
SESSION_REQUIRED_FIELDS = ("mod_id", "session_guid", "region", "script_prefix")
SESSION_GUID_LIST_FIELDS = (
    "categories",
    "items",
    "session_additions",
    "content_items",
    "progression_items",
    "always_on_entry",
    "tier_goods",
    "keep_unlocked",
)
# SBR-31 new Enclave and add-on file format (v1). The old fragment loader
# stays below and keeps working beside it until the switch-over.
DEFAULT_ADDONS_DIR_NAME = "addons"
ENCLAVE_FORMAT_VERSION = 1
ROW_SECTIONS = ("tabs", "menu", "other")
UNLOCK_WORDS = ("start", "entry", "tier_good")
ENCLAVE_FIELDS = (
    "format_version",
    "mod_id",
    "mod_name",
    "name",
    "session",
    "host",
    "tiers",
    "tabs",
    "menu",
    "other",
    "keep_visible",
    "about",
)
ENCLAVE_REQUIRED_FIELDS = ("format_version", "mod_id", "name", "session", "host")
ADDON_FIELDS = (
    "format_version",
    "mod_id",
    "mod_name",
    "adds_to",
    "tiers",
    "tabs",
    "menu",
    "other",
    "about",
)
ADDON_REQUIRED_FIELDS = ("format_version", "mod_id", "adds_to")
ROW_FIELDS = ("guid", "name", "unlock")
SBR_GUID_BLOCK = (2001229960, 2001229999)
# Plain host name -> today's construction-menu region key. Each region file
# also declares `host_name`; this map is the fallback for standalone calls.
HOST_NAMES_BY_REGION = {
    "Moderate": "old_world",
    "Colony01": "new_world",
    "Africa": "enbesa",
    "Arctic": "arctic",
    "Mod2": "new_horizons_asia",
    "Mod3": "return_to_the_orient",
}
HOST_TO_REGION = {host: key for key, host in HOST_NAMES_BY_REGION.items()}
DEFAULT_PRESETS_DIR = Path(
    "/mnt/F/Anno-Modding/Projects/Public/Anno_Session_Regions/presets/items"
)
# The four curated presets this importer reads. The region key comes from each
# file's own region_node, so the file order here is not a region mapping.
PRESET_FILES = (
    "old_world_core.json",
    "new_world_core.json",
    "arctic_core.json",
    "enbesa_core.json",
)


class PolicyError(Exception):
    """A registry or argument problem the owner can fix."""


@dataclass(frozen=True)
class Region:
    key: str
    menu_key: str
    display_name: str
    kind: str
    region_asset: str
    source_mod: str | None
    menu_items: frozenset[str]
    # Menu items the restore must never unlock for the player. They stay in the
    # menu and the hide set; the runtime relocks the current participant only,
    # so an AI participant keeps its own unlocked state.
    never_unlock: frozenset[str]
    menu_items_complete: bool
    note: str = ""
    host_name: str = ""


@dataclass(frozen=True)
class ThresholdRow:
    """One progression catch-up row: an item, the population level it reads and
    the count at which the item is earned. The consumer mod owns these numbers;
    SBR never hard-codes a threshold."""

    item: str
    level: str
    count: int


@dataclass(frozen=True)
class Session:
    mod_id: str
    mod_name: str
    session_guid: str
    session_name: str
    region: str
    script_prefix: str
    categories: frozenset[str]
    items: frozenset[str]
    session_additions: frozenset[str]
    content_items: frozenset[str]
    progression_items: frozenset[str]
    always_on_entry: frozenset[str]
    # Goods whose availability follows the population tier that names them in
    # its unlock-goods list, the way vanilla goods work. SBR never unlocks
    # them on entry in normal mode: tier membership in a *UnlockGoods /
    # *ConsumerGoods list, resolved through the keyword filter, is what makes
    # a good selectable. A tier good stays in content_items, so the restore
    # still relocks it outside the session and another session still hides it.
    # Creative mode grants it like everything else. Empty when a session
    # declares no tier goods (for example Iximil).
    tier_goods: frozenset[str] = frozenset()
    keep_unlocked: frozenset[str] = frozenset()
    placeholder: bool = False
    note: str = ""
    # Optional, legacy slice of the session mod's own GUID band. Emission no
    # longer allocates a per-session trigger, so this is read only so old
    # fragments keep loading (full removal comes with SBR-31).
    guid_range: tuple[int, int] | None = None
    # Optional catch-up rows. Each row says: when population level `level` is at
    # least `count`, the apply may unlock `item` directly. This restores an
    # already-earned item that a one-shot trigger does not replay after a
    # session round trip. Empty for a session that declares no thresholds.
    progression_thresholds: tuple[ThresholdRow, ...] = ()

    @property
    def own_items(self) -> frozenset[str]:
        """Everything this session owns in the construction menu: declared
        tabs, declared items and anything scan.py attributed to one of its
        tabs. Content items are deliberately kept out of this set so the menu
        ownership count stays honest."""
        return self.categories | self.items | self.session_additions

    @property
    def own_content(self) -> frozenset[str]:
        """The session's own non-menu content (products, residences, modules,
        chains) that SBR unlocks inside the session and relocks elsewhere."""
        return self.content_items

    @property
    def forced_content(self) -> frozenset[str]:
        """Content SBR unlocks directly because no unlock trigger owns it.

        This is content_items minus progression_items minus always_on_entry
        minus tier_goods. The sets are pairwise disjoint and their union is
        content_items. Tier goods are never force-unlocked: the tier whose
        goods list names a good gates it, exactly as in vanilla."""
        return (
            self.content_items
            - self.progression_items
            - self.always_on_entry
            - self.tier_goods
        )

    @property
    def owned(self) -> frozenset[str]:
        """Everything the session owns: its menu tabs/items plus its content
        items. This is the set another session in the same region must hide."""
        return self.own_items | self.content_items


@dataclass(frozen=True)
class Policy:
    source: str
    schema_version: int
    library_mod_id: str
    library_version: str
    global_keep_unlocked: frozenset[str]
    regions: dict[str, Region]
    sessions: tuple[Session, ...]
    vanilla_sessions: tuple[dict[str, str], ...]
    # Build-time advisory findings, printed by the dry-run report. A GUID that
    # two mods contribute to the SAME region is a fatal PolicyError instead;
    # a GUID that legitimately appears in several regions is only a warning.
    warnings: tuple[str, ...] = ()

    def hide_set(self, session: Session) -> frozenset[str]:
        """The GUIDs session locks while the player is inside it.

        Another session's content items are part of what this session hides,
        so inside session Z another session's products and buildings are
        relocked by Z's own hide set. The session's own content is never in
        its own hide set: SBR's apply path unlocks it.
        """
        members: set[str] = set(self.regions[session.region].menu_items)
        for other in self.sessions:
            if (
                other.session_guid != session.session_guid
                and other.region == session.region
            ):
                members |= other.owned
        members -= session.keep_unlocked
        members -= self.global_keep_unlocked
        return frozenset(members)

    def hide_sets(self) -> dict[str, frozenset[str]]:
        """Hide set per session GUID, in registry order."""
        return {session.session_guid: self.hide_set(session) for session in self.sessions}

    def emission_plan(self) -> dict:
        """Everything a later XML/Lua emitter needs, as plain JSON data."""
        sessions = []
        for session in self.sessions:
            hide_set = self.hide_set(session)
            sessions.append(
                {
                    "mod_id": session.mod_id,
                    "mod_name": session.mod_name,
                    "session_guid": session.session_guid,
                    "session_name": session.session_name,
                    "region": session.region,
                    "script_prefix": session.script_prefix,
                    "placeholder": session.placeholder,
                    "categories": guid_sort(session.categories),
                    "items": guid_sort(session.items),
                    "session_additions": guid_sort(session.session_additions),
                    "content_items": guid_sort(session.content_items),
                    "progression_items": guid_sort(session.progression_items),
                    "progression_thresholds": [
                        {"item": row.item, "level": row.level, "count": row.count}
                        for row in sorted(
                            session.progression_thresholds,
                            key=lambda row: int(row.item),
                        )
                    ],
                    "always_on_entry": guid_sort(session.always_on_entry),
                    "tier_goods": guid_sort(session.tier_goods),
                    "forced_content": guid_sort(session.forced_content),
                    "own_items": guid_sort(session.own_items),
                    "own_content": guid_sort(session.own_content),
                    "keep_unlocked": guid_sort(
                        session.keep_unlocked | self.global_keep_unlocked
                    ),
                    "hide_set": guid_sort(hide_set),
                    "hide_set_size": len(hide_set),
                }
            )
        return {
            "schema_version": self.schema_version,
            "source": self.source,
            "library": {
                "mod_id": self.library_mod_id,
                "version": self.library_version,
            },
            "menu_asset": {
                "guid": "25000035",
                "name": "ConstructionMenu",
                "region_keys": [region.menu_key for region in self.regions.values()],
            },
            "regions": {
                key: {
                    "menu_key": region.menu_key,
                    "display_name": region.display_name,
                    "kind": region.kind,
                    "region_asset": region.region_asset,
                    "source_mod": region.source_mod,
                    "menu_items": guid_sort(region.menu_items),
                    "never_unlock": guid_sort(region.never_unlock),
                    "menu_items_complete": region.menu_items_complete,
                }
                for key, region in self.regions.items()
            },
            "sessions": sessions,
            "restore": restore_plan(self),
        }


@dataclass(frozen=True)
class PresetItems:
    """One curated preset: its region key, source file and full base list."""

    region: str
    file_name: str
    base_items: frozenset[str]


def guid_sort(values: object) -> list[str]:
    """Numeric GUID order, so the report is stable and readable."""
    return sorted(values, key=lambda guid: (int(guid), guid))


def restore_plan(policy: Policy) -> dict:
    """The restore hook. Deliberately not implemented in this job.

    When the active session is vanilla or unknown, a later emitter must replay
    the game's own unlock rules instead of leaving everything locked. The data
    that path needs is here; the path itself is future work.
    """
    return {
        "implemented": False,
        "hook": (
            "On a vanilla or unknown session, replay the game's own unlock rules. "
            "Not part of this job."
        ),
        "vanilla_sessions": [dict(entry) for entry in policy.vanilla_sessions],
    }


def emit_assets_xml(policy: Policy) -> str:
    """Later job: emit the trigger XML from policy.emission_plan()."""
    raise NotImplementedError(
        "This job computes policy only. A later job emits XML from "
        "policy.emission_plan()."
    )


def emit_lua(policy: Policy) -> dict[str, str]:
    """Later job: emit each session's Lua from policy.emission_plan()."""
    raise NotImplementedError(
        "This job computes policy only. A later job emits Lua from "
        "policy.emission_plan()."
    )


def _as_guid(value: object, label: str) -> str:
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]+", text):
        raise PolicyError(f"{label} must be a decimal GUID, got {value!r}")
    return str(int(text))


def _guid_list(value: object, label: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise PolicyError(f"{label} must be a list of GUIDs")
    result: list[str] = []
    seen: set[str] = set()
    for raw in value:
        guid = _as_guid(raw, label)
        if guid in seen:
            raise PolicyError(f"{label} lists {guid} twice")
        seen.add(guid)
        result.append(guid)
    return tuple(result)


def _as_identifier(value: object, label: str) -> str:
    text = str(value).strip()
    if not text:
        raise PolicyError(f"{label} must not be empty")
    if "-" in text:
        raise PolicyError(f"{label} must use underscores, not dashes: {text!r}")
    if re.search(r"\s", text):
        raise PolicyError(f"{label} must not contain whitespace: {text!r}")
    return text


def _as_bool(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        raise PolicyError(f"{label} must be true or false")
    return value


def _require_object(value: object, label: str) -> dict:
    if not isinstance(value, dict):
        raise PolicyError(f"{label} must be an object")
    return value


_THRESHOLD_FIELDS = ("item", "level", "count")


def _threshold_rows(value: object, label: str,
                    progression_items: object = None
                    ) -> tuple[ThresholdRow, ...]:
    """Validate a `progression_thresholds` list.

    Each row is an object with exactly `item`, `level` and `count`. `item` must
    be one of the session's `progression_items`: a threshold on an item SBR does
    not gate is a mistake. The consumer mod owns the population level GUID and
    the count; SBR only carries them into the generated Lua.
    """
    if value is None:
        return ()
    if not isinstance(value, list):
        raise PolicyError(f"{label} must be a list of threshold rows")
    rows: list[ThresholdRow] = []
    seen: set[str] = set()
    for index, raw in enumerate(value):
        row_label = f"{label}[{index}]"
        if not isinstance(raw, dict):
            raise PolicyError(
                f"{row_label} must be an object with "
                + ", ".join(_THRESHOLD_FIELDS)
            )
        unknown = sorted(set(raw) - set(_THRESHOLD_FIELDS))
        if unknown:
            raise PolicyError(
                f"{row_label} has unknown field(s) {unknown}; allowed: "
                + ", ".join(_THRESHOLD_FIELDS)
            )
        for field in _THRESHOLD_FIELDS:
            if field not in raw:
                raise PolicyError(f"{row_label}.{field} is required")
        item = _as_guid(raw["item"], f"{row_label}.item")
        level = _as_guid(raw["level"], f"{row_label}.level")
        count = raw["count"]
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise PolicyError(
                f"{row_label}.count must be a positive integer, got {count!r}"
            )
        if item in seen:
            raise PolicyError(f"{label} lists item {item} twice")
        seen.add(item)
        if progression_items is not None and item not in progression_items:
            raise PolicyError(
                f"{row_label}.item {item} is not in progression_items; a "
                "threshold row must gate a progression item"
            )
        rows.append(ThresholdRow(item=item, level=level, count=count))
    return tuple(rows)


def ownership_conflicts(sessions: object, regions: dict) -> list[str]:
    """Return every ownership conflict between sessions, and with region menus.

    Shared by generate.build_policy and scan.build_context so the two tools
    refuse the same collision with the same text (design 4.4). Accepts either
    Session objects or the plain dicts the scanner builds.
    """
    def field(session: object, name: str, default: object = None) -> object:
        if isinstance(session, dict):
            return session.get(name, default)
        return getattr(session, name, default)

    by_region: dict[str, list] = {}
    for session in sessions:  # type: ignore[union-attr]
        region_key = str(field(session, "region", "") or "").strip()
        by_region.setdefault(region_key, []).append(session)
    errors: list[str] = []
    for region_key, members in by_region.items():
        for first in range(len(members)):
            for second in range(first + 1, len(members)):
                first_owned = getattr(members[first], "owned", None)
                if first_owned is None:
                    first_owned = frozenset(
                        value
                        for name in ("categories", "items", "session_additions", "content_items")
                        for value in (field(members[first], name, ()) or ())
                    )
                second_owned = getattr(members[second], "owned", None)
                if second_owned is None:
                    second_owned = frozenset(
                        value
                        for name in ("categories", "items", "session_additions", "content_items")
                        for value in (field(members[second], name, ()) or ())
                    )
                shared = set(first_owned) & set(second_owned)
                if shared:
                    errors.append(
                        f"{field(members[first], 'session_name', '')} "
                        f"({field(members[first], 'session_guid', '')}) "
                        f"and {field(members[second], 'session_name', '')} "
                        f"({field(members[second], 'session_guid', '')}) both own "
                        f"{guid_sort(shared)} in {region_key}; ownership is by tab, "
                        "so their tabs and content must not overlap"
                    )
        region_entry = regions.get(region_key)
        if region_entry is None:
            continue
        menu_items = (
            region_entry.get("menu_items", ()) if isinstance(region_entry, dict)
            else getattr(region_entry, "menu_items", ())
        )
        for session in members:
            owned = getattr(session, "owned", None)
            if owned is None:
                owned = frozenset(
                    value
                    for name in ("categories", "items", "session_additions", "content_items")
                    for value in (field(session, name, ()) or ())
                )
            clash = set(owned) & set(menu_items)
            if clash:
                errors.append(
                    f"{field(session, 'session_name', '')} "
                    f"({field(session, 'session_guid', '')}) owns "
                    f"{guid_sort(clash)}, which is also in {region_key} "
                    "menu_items; a session must not hide its own content. "
                    "scan.py reconciles scanned ownership to the session, so "
                    "this is usually a hand-edited registry."
                )
    return errors


def build_policy(data: object, source: str = "<memory>") -> Policy:
    """Validate a registry object and build its policy."""
    registry = _require_object(data, "registry")

    schema_version = registry.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise PolicyError(
            f"schema_version {schema_version!r} is not supported; "
            f"this generator understands {SCHEMA_VERSION}"
        )

    library = _require_object(registry.get("library"), "library")
    library_mod_id = _as_identifier(library.get("mod_id"), "library.mod_id")
    library_version = str(library.get("version", "0.1.0")).strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", library_version):
        raise PolicyError("library.version must be three numbers, e.g. 0.1.0")

    global_keep_unlocked = frozenset(
        _guid_list(registry.get("global_keep_unlocked", []), "global_keep_unlocked")
    )

    regions_data = _require_object(registry.get("regions"), "regions")
    if not regions_data:
        raise PolicyError("regions must not be empty")

    # The registry declares the region list. There is no hardcoded tuple of
    # accepted keys: a key is known when it appears here, and the four vanilla
    # keys are the one fixed requirement.
    menu_asset = _require_object(registry.get("menu_asset"), "menu_asset")
    raw_keys = menu_asset.get("region_keys")
    if not isinstance(raw_keys, list) or not raw_keys:
        raise PolicyError(
            "menu_asset.region_keys must be a non-empty list naming every "
            "construction-menu region this registry covers"
        )
    declared_keys: list[str] = []
    seen_keys: set[str] = set()
    for index, raw in enumerate(raw_keys):
        key = _as_identifier(raw, f"menu_asset.region_keys[{index}]")
        if key in seen_keys:
            raise PolicyError(
                f"menu key {key!r} is declared twice in menu_asset.region_keys; "
                "each region may appear once"
            )
        seen_keys.add(key)
        declared_keys.append(key)

    missing_vanilla = [key for key in VANILLA_REGION_KEYS if key not in seen_keys]
    if missing_vanilla:
        raise PolicyError(
            "menu_asset.region_keys must declare the four vanilla regions "
            f"{list(VANILLA_REGION_KEYS)}; missing {missing_vanilla}"
        )
    unknown = [key for key in regions_data if key not in seen_keys]
    if unknown:
        raise PolicyError(
            f"region(s) {unknown} are not declared in menu_asset.region_keys; "
            "declare the key there or remove the region"
        )
    undeclared_entries = [key for key in declared_keys if key not in regions_data]
    if undeclared_entries:
        raise PolicyError(
            f"menu_asset.region_keys declares {undeclared_entries} but regions "
            "has no entry for them"
        )

    regions: dict[str, Region] = {}
    for key in declared_keys:
        raw = regions_data[key]
        entry = _require_object(raw, f"regions.{key}")
        menu_key = _as_identifier(
            entry.get("menu_key", key), f"regions.{key}.menu_key"
        )
        if menu_key != key:
            raise PolicyError(
                f"regions.{key}.menu_key is {menu_key!r}; the region key and its "
                "menu key must be the same so a duplicate menu key cannot hide"
            )

        kind = str(entry.get("kind", "vanilla")).strip()
        if kind not in REGION_KINDS:
            raise PolicyError(
                f"regions.{key}.kind must be one of {list(REGION_KINDS)}, "
                f"got {kind!r}"
            )

        source_mod_raw = entry.get("source_mod")
        if kind == "vanilla":
            if key not in VANILLA_REGION_KEYS:
                raise PolicyError(
                    f"regions.{key}.kind is vanilla, but {key!r} is not one of "
                    f"the game's region keys {list(VANILLA_REGION_KEYS)}; a "
                    "modded region must declare kind: modded and its source_mod"
                )
            expected_asset = VANILLA_REGION_ASSETS[key]
            region_asset = _as_guid(
                entry.get("region_asset", expected_asset),
                f"regions.{key}.region_asset",
            )
            if region_asset != expected_asset:
                raise PolicyError(
                    f"regions.{key}.region_asset is {region_asset}, but the "
                    f"vanilla {key} menu belongs to region asset {expected_asset}"
                )
            if source_mod_raw not in (None, ""):
                raise PolicyError(
                    f"regions.{key}.source_mod must be absent for a vanilla "
                    "region; nothing defines its menu but the game"
                )
            source_mod = None
        else:
            if key in VANILLA_REGION_KEYS:
                raise PolicyError(
                    f"regions.{key}.kind is modded, but {key!r} is a vanilla "
                    "region key; only a new key such as Mod2 may be modded"
                )
            if source_mod_raw is None or str(source_mod_raw).strip() == "":
                raise PolicyError(
                    f"regions.{key}.source_mod is required for a modded region: "
                    "name the mod that adds RegionMenu/"
                    f"{key}"
                )
            source_mod = _as_identifier(
                source_mod_raw, f"regions.{key}.source_mod"
            )
            region_asset = _as_guid(
                entry.get("region_asset"), f"regions.{key}.region_asset"
            )

        display_name = str(entry.get("display_name", key)).strip() or key
        # One merged list per region. _guid_list rejects a GUID listed twice
        # inside this list, so a region cannot enumerate one item twice. A GUID
        # may still appear in several regions: a mod can insert the same
        # building into two menus, so cross-region repeats are legitimate.
        menu_items = frozenset(
            _guid_list(entry.get("menu_items", []), f"regions.{key}.menu_items")
        )
        never_unlock = frozenset(
            _guid_list(
                entry.get("never_unlock", []), f"regions.{key}.never_unlock"
            )
        )
        outside_menu = never_unlock - menu_items
        if outside_menu:
            raise PolicyError(
                f"regions.{key}.never_unlock lists {guid_sort(outside_menu)}, "
                "which is not in that region's menu_items; a never-unlocked "
                "item must be a menu entry the restore would otherwise unlock"
            )
        regions[key] = Region(
            key=key,
            menu_key=menu_key,
            display_name=display_name,
            kind=kind,
            region_asset=region_asset,
            source_mod=source_mod,
            menu_items=menu_items,
            never_unlock=never_unlock,
            menu_items_complete=_as_bool(
                entry.get("menu_items_complete", True),
                f"regions.{key}.menu_items_complete",
            ),
            note=str(entry.get("note", "")),
            host_name=str(entry.get("host_name", "")).strip(),
        )

    sessions_data = registry.get("sessions")
    if not isinstance(sessions_data, list) or not sessions_data:
        raise PolicyError("sessions must be a non-empty list")

    sessions: list[Session] = []
    seen_guids: set[str] = set()
    seen_prefixes: set[str] = set()
    for index, raw in enumerate(sessions_data):
        label = f"sessions[{index}]"
        entry = _require_object(raw, label)
        session_guid = _as_guid(entry.get("session_guid"), f"{label}.session_guid")
        if session_guid in seen_guids:
            raise PolicyError(
                f"session GUID {session_guid} is registered twice; "
                "each session must have its own GUID"
            )
        seen_guids.add(session_guid)

        script_prefix = _as_identifier(
            entry.get("script_prefix"), f"{label}.script_prefix"
        )
        if script_prefix in seen_prefixes:
            raise PolicyError(
                f"script_prefix {script_prefix!r} is registered twice; script "
                "and marker names would collide"
            )
        seen_prefixes.add(script_prefix)

        region = str(entry.get("region", "")).strip()
        if region not in regions:
            raise PolicyError(
                f"{label}.region {region!r} is not declared in regions; "
                f"declare it or use one of {list(regions)}"
            )

        categories = frozenset(
            _guid_list(entry.get("categories", []), f"{label}.categories")
        )
        items = frozenset(_guid_list(entry.get("items", []), f"{label}.items"))
        session_additions = frozenset(
            _guid_list(
                entry.get("session_additions", []), f"{label}.session_additions"
            )
        )
        content_items = frozenset(
            _guid_list(entry.get("content_items", []), f"{label}.content_items")
        )
        progression_items = frozenset(
            _guid_list(
                entry.get("progression_items", []),
                f"{label}.progression_items",
            )
        )
        # Items available the moment the player enters, with no trigger and no
        # timer. SBR unlocks them directly, like forced content, but they are
        # declared explicitly rather than left as an implicit subtraction.
        always_on_entry = frozenset(
            _guid_list(
                entry.get("always_on_entry", []),
                f"{label}.always_on_entry",
            )
        )
        # Goods gated by population-tier membership rather than by an unlock
        # trigger or an entry grant. They stay in content_items so the
        # restore relocks them outside the session; SBR simply never unlocks
        # them on entry in normal mode.
        tier_goods = frozenset(
            _guid_list(
                entry.get("tier_goods", []),
                f"{label}.tier_goods",
            )
        )
        # Optional catch-up rows. Validated after progression_items so an item
        # outside the progression set is named as the mistake it is.
        progression_thresholds = _threshold_rows(
            entry.get("progression_thresholds"),
            f"{label}.progression_thresholds",
            progression_items,
        )
        # A progression item is content by definition: the apply path replays
        # its unlock trigger, and the restore path relocks it through the
        # content union. A progression item outside content_items would never
        # be relocked on departure.
        outside = progression_items - content_items
        if outside:
            raise PolicyError(
                f"{label}.progression_items must be a subset of "
                f"content_items; not in content_items: {guid_sort(outside)}"
            )
        # Entry-baseline content is unlocked by SBR itself, so it must also be
        # in content_items: that union is what the restore relocks on
        # departure.
        always_outside = always_on_entry - content_items
        if always_outside:
            raise PolicyError(
                f"{label}.always_on_entry must be a subset of "
                f"content_items; not in content_items: {guid_sort(always_outside)}"
            )
        # A GUID cannot be both threshold-gated and unconditional. The apply
        # path would otherwise replay a trigger and force-unlock it.
        always_overlap = always_on_entry & progression_items
        if always_overlap:
            raise PolicyError(
                f"{label}.always_on_entry must be disjoint from "
                f"progression_items; listed in both: {guid_sort(always_overlap)}"
            )
        # A tier good is content by definition: the restore relocks it outside
        # the session through the content union, and another session hides it
        # through the same union. It cannot also be entry-baseline or
        # threshold-gated: those paths unlock it directly, which is exactly
        # the entry grant a tier good must not get.
        tier_outside = tier_goods - content_items
        if tier_outside:
            raise PolicyError(
                f"{label}.tier_goods must be a subset of "
                f"content_items; not in content_items: {guid_sort(tier_outside)}"
            )
        tier_overlap = tier_goods & progression_items
        if tier_overlap:
            raise PolicyError(
                f"{label}.tier_goods must be disjoint from "
                f"progression_items; listed in both: {guid_sort(tier_overlap)}"
            )
        tier_always_overlap = tier_goods & always_on_entry
        if tier_always_overlap:
            raise PolicyError(
                f"{label}.tier_goods must be disjoint from "
                f"always_on_entry; listed in both: "
                f"{guid_sort(tier_always_overlap)}"
            )
        overlap = categories & items
        if overlap:
            raise PolicyError(
                f"{label} lists {guid_sort(overlap)} as both a category and an "
                "item; list each GUID in one role only"
            )
        declared = categories | items
        repeated = declared & session_additions
        if repeated:
            raise PolicyError(
                f"{label} lists {guid_sort(repeated)} in both its declared items "
                "and session_additions; scan.py writes only additions that are "
                "not already declared"
            )
        if not categories and not items and not session_additions and not content_items:
            raise PolicyError(
                f"{label} owns nothing: give it categories, items, scanned "
                "session_additions or content_items"
            )

        guid_range_raw = entry.get("guid_range")
        guid_range: tuple[int, int] | None = None
        if guid_range_raw is not None:
            range_label = f"{label}.guid_range"
            range_obj = _require_object(guid_range_raw, range_label)
            range_start = int(
                _as_guid(range_obj.get("start"), f"{range_label}.start")
            )
            range_end = int(
                _as_guid(range_obj.get("end"), f"{range_label}.end")
            )
            if range_start > range_end:
                raise PolicyError(
                    f"{range_label} start {range_start} is greater than end "
                    f"{range_end}"
                )
            if range_start <= int(session_guid) <= range_end:
                raise PolicyError(
                    f"{range_label} {range_start}-{range_end} contains the "
                    f"session's own GUID {session_guid}; the range must hold "
                    "only GUIDs the session mod has not used yet"
                )
            guid_range = (range_start, range_end)

        session = Session(
            mod_id=_as_identifier(entry.get("mod_id"), f"{label}.mod_id"),
            mod_name=str(entry.get("mod_name", entry.get("mod_id", ""))).strip(),
            session_guid=session_guid,
            session_name=str(
                entry.get("session_name", entry.get("session_guid", ""))
            ).strip(),
            region=region,
            script_prefix=script_prefix,
            categories=categories,
            items=items,
            session_additions=session_additions,
            content_items=content_items,
            progression_items=progression_items,
            always_on_entry=always_on_entry,
            tier_goods=tier_goods,
            keep_unlocked=frozenset(
                _guid_list(entry.get("keep_unlocked", []), f"{label}.keep_unlocked")
            ),
            placeholder=_as_bool(entry.get("placeholder", False), f"{label}.placeholder"),
            note=str(entry.get("note", "")),
            guid_range=guid_range,
            progression_thresholds=progression_thresholds,
        )
        sessions.append(session)

    # Ownership is by tab: within one region, no two sessions may own the same
    # GUID, and no session may own a GUID that the region's base list already
    # contains (that would make the base list hide the session's own content).
    conflicts = ownership_conflicts(sessions, regions)
    if conflicts:
        raise PolicyError("\n".join(conflicts))

    vanilla_raw = registry.get("vanilla_sessions", [])
    if not isinstance(vanilla_raw, list):
        raise PolicyError("vanilla_sessions must be a list")
    vanilla_sessions: list[dict[str, str]] = []
    seen_vanilla: set[str] = set()
    for index, raw in enumerate(vanilla_raw):
        entry = _require_object(raw, f"vanilla_sessions[{index}]")
        guid = _as_guid(entry.get("guid"), f"vanilla_sessions[{index}].guid")
        if guid in seen_vanilla:
            raise PolicyError(f"vanilla_sessions lists {guid} twice")
        seen_vanilla.add(guid)
        record = {"guid": guid, "name": str(entry.get("name", guid))}
        if entry.get("region") is not None:
            region = str(entry["region"])
            if region not in regions:
                raise PolicyError(
                    f"vanilla_sessions[{index}].region {region!r} is not a "
                    "declared construction-menu region"
                )
            if regions[region].kind != "vanilla":
                raise PolicyError(
                    f"vanilla_sessions[{index}].region {region!r} is a modded "
                    "region; a vanilla session belongs to a vanilla region"
                )
            record["region"] = region
        vanilla_sessions.append(record)

    return Policy(
        source=source,
        schema_version=SCHEMA_VERSION,
        library_mod_id=library_mod_id,
        library_version=library_version,
        global_keep_unlocked=global_keep_unlocked,
        regions=regions,
        sessions=tuple(sessions),
        vanilla_sessions=tuple(vanilla_sessions),
        warnings=tuple(registry.get("warnings", []) or []),
    )


def read_registry_file(path: str | Path) -> dict:
    """Read a registry JSON file as an object. No fragment merge yet."""
    registry_path = Path(path)
    try:
        text = registry_path.read_text(encoding="utf-8")
    except OSError as error:
        raise PolicyError(f"cannot read registry {registry_path}: {error}")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise PolicyError(f"registry {registry_path} is not valid JSON: {error}")
    return _require_object(data, "registry")


def default_sessions_dirs(registry_path: str | Path) -> list[Path]:
    """The Enclave fragment folder beside a registry: `<registry dir>/enclaves`."""
    return [Path(registry_path).parent / DEFAULT_SESSIONS_DIR_NAME]


def refuse_legacy_sessions_dir(registry_path: str | Path) -> None:
    """Fail clearly if the retired `configs/sessions/` folder still exists.

    There is no compatibility shim: every descriptor must live in
    `configs/enclaves/`, and a leftover old folder would otherwise be ignored
    silently.
    """
    legacy = Path(registry_path).parent / LEGACY_SESSIONS_DIR_NAME
    if legacy.is_dir():
        raise PolicyError(
            f"{legacy} still exists: the Enclave fragments moved to "
            f"configs/{DEFAULT_SESSIONS_DIR_NAME}/. Move the files there and "
            f"remove {legacy.name}/ before generating."
        )


def _session_dirs(value: object) -> list[Path]:
    """Normalise one path or a list of paths into a list of directories."""
    if value is None:
        return []
    if isinstance(value, (str, Path)):
        return [Path(value)]
    return [Path(item) for item in value]  # type: ignore[arg-type]


def _fragment_errors(entry: object, source: str,
                     regions: dict | None = None) -> list[str]:
    """Every problem with one session fragment, as `file: field: message`.

    This runs before the merge, so a bad fragment is named by its own file and
    can never quietly enlarge or shrink another session's hide set. It reports
    every problem it finds, not just the first, so one submission can be fixed
    in one pass.
    """
    if not isinstance(entry, dict):
        return [f"{source}: a session fragment must be a JSON object"]

    errors: list[str] = []

    def add(field: str, message: str) -> None:
        errors.append(f"{source}: {field}: {message}")

    for field in sorted(set(entry) - set(SESSION_FIELDS)):
        add(
            field,
            "unknown field; a session fragment may declare only "
            + ", ".join(SESSION_FIELDS),
        )

    for field in SESSION_REQUIRED_FIELDS:
        value = entry.get(field)
        if value is None or str(value).strip() == "":
            add(field, "is required")

    def identifier(field: str) -> None:
        raw = entry.get(field)
        if raw is None:
            return
        text = str(raw).strip()
        if not text:
            add(field, "must not be empty")
        elif "-" in text:
            add(field, "must use underscores, not dashes")
        elif re.search(r"\s", text):
            add(field, "must not contain whitespace")

    identifier("mod_id")
    identifier("script_prefix")

    def guid(field: str, required: bool = False) -> str | None:
        if field not in entry:
            if required:
                add(field, "is required")
            return None
        raw = entry[field]
        text = str(raw).strip()
        if not re.fullmatch(r"[0-9]+", text):
            add(field, f"must be a decimal GUID, got {raw!r}")
            return None
        return str(int(text))

    session_guid = guid("session_guid", required=True)

    for field in SESSION_GUID_LIST_FIELDS:
        if field not in entry:
            continue
        raw_list = entry[field]
        if not isinstance(raw_list, list):
            add(field, "must be a list of GUIDs")
            continue
        seen: set[str] = set()
        for index, item in enumerate(raw_list):
            text = str(item).strip()
            if not re.fullmatch(r"[0-9]+", text):
                add(f"{field}[{index}]", f"must be a decimal GUID, got {item!r}")
                continue
            number = str(int(text))
            if number in seen:
                add(f"{field}[{index}]", f"lists {number} twice")
            seen.add(number)

    def values(field: str) -> set[str]:
        raw_list = entry.get(field)
        if not isinstance(raw_list, list):
            return set()
        result: set[str] = set()
        for item in raw_list:
            text = str(item).strip()
            if re.fullmatch(r"[0-9]+", text):
                result.add(str(int(text)))
        return result

    categories = values("categories")
    items = values("items")
    additions = values("session_additions")
    content = values("content_items")
    progression = values("progression_items")
    always = values("always_on_entry")
    tier_goods = values("tier_goods")

    overlap = categories & items
    if overlap:
        add("items", f"lists {guid_sort(overlap)} also in categories; "
            "a GUID has one role only")
    repeated = (categories | items) & additions
    if repeated:
        add("session_additions", f"lists {guid_sort(repeated)} also declared "
            "in categories or items")
    outside = progression - content
    if outside:
        add("progression_items", "must be a subset of content_items; "
            f"not in content_items: {guid_sort(outside)}")
    always_outside = always - content
    if always_outside:
        add("always_on_entry", "must be a subset of content_items; "
            f"not in content_items: {guid_sort(always_outside)}")
    always_overlap = always & progression
    if always_overlap:
        add("always_on_entry", "must be disjoint from progression_items; "
            f"listed in both: {guid_sort(always_overlap)}")
    tier_outside = tier_goods - content
    if tier_outside:
        add("tier_goods", "must be a subset of content_items; "
            f"not in content_items: {guid_sort(tier_outside)}")
    tier_overlap = tier_goods & progression
    if tier_overlap:
        add("tier_goods", "must be disjoint from progression_items; "
            f"listed in both: {guid_sort(tier_overlap)}")
    tier_always_overlap = tier_goods & always
    if tier_always_overlap:
        add("tier_goods", "must be disjoint from always_on_entry; "
            f"listed in both: {guid_sort(tier_always_overlap)}")
    # Threshold rows are validated here too, before the merge, so a bad row is
    # named by its own fragment and cannot affect another session's build.
    try:
        _threshold_rows(entry.get("progression_thresholds"),
                        "progression_thresholds", progression)
    except PolicyError as error:
        errors.append(f"{source}: {error}")
    if not categories and not items and not additions and not content:
        add("content_items", "the session owns nothing; give it categories, "
            "items, session_additions or content_items")

    if "placeholder" in entry and not isinstance(entry["placeholder"], bool):
        add("placeholder", "must be true or false")

    region = str(entry.get("region", "")).strip()
    if regions is not None and region and region not in regions:
        add("region", f"{region!r} is not declared in the registry regions; "
            f"use one of {list(regions)}")

    raw_range = entry.get("guid_range")
    if raw_range is None:
        # Optional since SBR-31: SBR owns its one timer trigger now, so a
        # fragment without guid_range is valid. Old fragments that still
        # declare one are validated below and read without error.
        pass
    elif not isinstance(raw_range, dict):
        add("guid_range", "must be an object with start and end")
    else:
        start_raw = raw_range.get("start")
        end_raw = raw_range.get("end")
        start_text = str(start_raw).strip()
        end_text = str(end_raw).strip()
        start: int | None = None
        end: int | None = None
        if not re.fullmatch(r"[0-9]+", start_text):
            add("guid_range.start", f"must be a decimal GUID, got {start_raw!r}")
        else:
            start = int(start_text)
        if not re.fullmatch(r"[0-9]+", end_text):
            add("guid_range.end", f"must be a decimal GUID, got {end_raw!r}")
        else:
            end = int(end_text)
        if start is not None and end is not None:
            if start > end:
                add("guid_range", f"start {start} is greater than end {end}")
            if session_guid is not None and start <= int(session_guid) <= end:
                add("guid_range", f"{start}-{end} contains the session's own "
                    f"GUID {session_guid}; it must hold only unused GUIDs")

    return errors


def _host_map(regions: dict | None) -> dict[str, str]:
    """Plain host name -> region key, read from the region files."""
    if not regions:
        return dict(HOST_TO_REGION)
    mapping: dict[str, str] = {}
    for key, entry in regions.items():
        if isinstance(entry, dict):
            host = entry.get("host_name") or HOST_NAMES_BY_REGION.get(key, "")
        else:
            host = getattr(entry, "host_name", "") or HOST_NAMES_BY_REGION.get(key, "")
        if host:
            mapping[str(host)] = str(key)
    return mapping or dict(HOST_TO_REGION)


def _normalise_enclave_guid(value: object) -> str | None:
    """A 7 to 10 digit GUID, outside SBR's own block, as text; else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        text = str(value)
    elif isinstance(value, str):
        text = value.strip()
    else:
        return None
    if not re.fullmatch(r"[0-9]{7,10}", text):
        return None
    number = int(text)
    if SBR_GUID_BLOCK[0] <= number <= SBR_GUID_BLOCK[1]:
        return None
    return str(number)


def _validate_enclave_guid(value: object, where: str, errors: list[str]) -> str | None:
    text = None
    if isinstance(value, bool):
        pass
    elif isinstance(value, int):
        text = str(value)
    elif isinstance(value, str):
        text = value.strip()
    if text is None or not re.fullmatch(r"[0-9]{7,10}", text):
        errors.append(
            f"{where}: must be a whole number of 7 to 10 digits, got {value!r}"
        )
        return None
    number = int(text)
    if SBR_GUID_BLOCK[0] <= number <= SBR_GUID_BLOCK[1]:
        errors.append(
            f"{where}: {number} is inside SBR's own GUID block "
            f"{SBR_GUID_BLOCK[0]}-{SBR_GUID_BLOCK[1]}"
        )
        return None
    return str(number)


def _validate_tiers(doc: dict, source: str, errors: list[str]) -> dict[str, str]:
    raw = doc.get("tiers", {})
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        errors.append(f"{source}: tiers: must be an object mapping names to GUIDs")
        return {}
    tiers: dict[str, str] = {}
    for name, value in raw.items():
        if (
            not isinstance(name, str)
            or not name.strip()
            or "-" in name
            or re.search(r"\s", name)
        ):
            errors.append(
                f"{source}: tiers: tier name {name!r} must use underscores, "
                "not dashes or spaces"
            )
            continue
        guid = _validate_enclave_guid(value, f"{source}: tiers.{name}", errors)
        if guid is not None:
            tiers[name] = guid
    return tiers


def _check_unlock(rule: object, known_tiers: set[str] | None, where: str,
                  errors: list[str]) -> None:
    if isinstance(rule, str):
        if rule not in UNLOCK_WORDS:
            errors.append(
                f"{where}: unlock: unknown unlock word {rule!r}; use one of "
                f"{', '.join(UNLOCK_WORDS)} or a tier and count"
            )
        return
    if not isinstance(rule, dict):
        errors.append(
            f"{where}: unlock: must be one of {', '.join(UNLOCK_WORDS)} "
            "or a tier and count"
        )
        return
    if set(rule) != {"tier", "count"}:
        errors.append(f"{where}: unlock: a population rule has exactly tier and count")
        return
    tier = rule.get("tier")
    count = rule.get("count")
    if not isinstance(tier, str) or not tier.strip():
        errors.append(f"{where}: unlock.tier: must be a tier name")
    elif known_tiers is not None and tier not in known_tiers:
        errors.append(
            f"{where}: unlock.tier: tier {tier!r} is not defined "
            f"(known: {', '.join(sorted(known_tiers)) or 'none'})"
        )
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        errors.append(f"{where}: unlock.count: must be a positive whole number")


def _validate_new_rows(doc: dict, source: str, errors: list[str],
                       known_tiers: set[str] | None,
                       require_tabs_menu: bool) -> None:
    seen: dict[str, str] = {}
    for section in ROW_SECTIONS:
        if section not in doc:
            if require_tabs_menu and section in ("tabs", "menu"):
                errors.append(f"{source}: {section}: is required")
            continue
        rows = doc[section]
        if not isinstance(rows, list):
            errors.append(f"{source}: {section}: must be a list of rows")
            continue
        for index, row in enumerate(rows):
            where = f"{source}: {section}[{index}]"
            if not isinstance(row, dict):
                errors.append(f"{where}: a row must be an object")
                continue
            for field in sorted(set(row) - set(ROW_FIELDS)):
                errors.append(
                    f"{where}: {field}: unknown field; a row has guid, name, unlock"
                )
            guid = None
            if "guid" not in row:
                errors.append(f"{where}: guid: is required")
            else:
                guid = _validate_enclave_guid(row["guid"], f"{where}.guid", errors)
            if guid is not None:
                if guid in seen:
                    errors.append(
                        f"{where}: guid {guid} is also listed in {seen[guid]}; "
                        "each GUID may appear once"
                    )
                else:
                    seen[guid] = section
            if "name" in row and not isinstance(row["name"], str):
                errors.append(f"{where}: name: must be a string")
            if "unlock" not in row:
                errors.append(f"{where}: unlock: is required")
            else:
                _check_unlock(row["unlock"], known_tiers, where, errors)


def _enclave_errors(doc: object, source: str,
                    regions: dict | None = None) -> list[str]:
    if not isinstance(doc, dict):
        return [f"{source}: an Enclave file must be a JSON object"]
    errors: list[str] = []
    for field in sorted(set(doc) - set(ENCLAVE_FIELDS)):
        errors.append(
            f"{source}: {field}: unknown field; an Enclave file may declare "
            "only " + ", ".join(ENCLAVE_FIELDS)
        )
    for field in ENCLAVE_REQUIRED_FIELDS:
        if field not in doc or doc[field] is None or (
            isinstance(doc[field], str) and not doc[field].strip()
        ):
            errors.append(f"{source}: {field}: is required")
    if "format_version" in doc:
        version = doc["format_version"]
        if isinstance(version, bool) or version != ENCLAVE_FORMAT_VERSION:
            errors.append(
                f"{source}: format_version: must be "
                f"{ENCLAVE_FORMAT_VERSION}, got {version!r}"
            )
    mod_id = doc.get("mod_id")
    if mod_id is not None:
        text = str(mod_id).strip()
        if not text or "-" in text or re.search(r"\s", text):
            errors.append(
                f"{source}: mod_id: must be an identifier using underscores, "
                f"not dashes or spaces, got {mod_id!r}"
            )
        elif Path(source).suffix == ".json" and Path(source).stem != text:
            errors.append(
                f"{source}: mod_id: {text!r} must equal the file name "
                f"{Path(source).stem!r}"
            )
    if "name" in doc and (
        not isinstance(doc["name"], str) or not doc["name"].strip()
    ):
        errors.append(f"{source}: name: must be a non-empty string")
    if "session" in doc:
        _validate_enclave_guid(doc["session"], f"{source}: session", errors)
    host_map = _host_map(regions)
    if "host" in doc:
        host = doc["host"]
        if not isinstance(host, str) or host not in host_map:
            errors.append(
                f"{source}: host: {host!r} is not a known host; use one of "
                + ", ".join(sorted(host_map))
            )
    tiers = _validate_tiers(doc, source, errors)
    _validate_new_rows(doc, source, errors, set(tiers), True)
    if "keep_visible" in doc:
        raw = doc["keep_visible"]
        if not isinstance(raw, list):
            errors.append(f"{source}: keep_visible: must be a list of GUIDs")
        else:
            for index, value in enumerate(raw):
                _validate_enclave_guid(
                    value, f"{source}: keep_visible[{index}]", errors
                )
    for field in ("mod_name", "about"):
        if field in doc and not isinstance(doc[field], str):
            errors.append(f"{source}: {field}: must be a string")
    return errors


def _addon_errors(doc: object, source: str, folder: str | None) -> list[str]:
    if not isinstance(doc, dict):
        return [f"{source}: an add-on file must be a JSON object"]
    errors: list[str] = []
    for field in sorted(set(doc) - set(ADDON_FIELDS)):
        errors.append(
            f"{source}: {field}: unknown field; an add-on may only add"
        )
    for field in ADDON_REQUIRED_FIELDS:
        if field not in doc or doc[field] is None or (
            isinstance(doc[field], str) and not doc[field].strip()
        ):
            errors.append(f"{source}: {field}: is required")
    if "format_version" in doc:
        version = doc["format_version"]
        if isinstance(version, bool) or version != ENCLAVE_FORMAT_VERSION:
            errors.append(
                f"{source}: format_version: must be "
                f"{ENCLAVE_FORMAT_VERSION}, got {version!r}"
            )
    mod_id = doc.get("mod_id")
    if mod_id is not None:
        text = str(mod_id).strip()
        if not text or "-" in text or re.search(r"\s", text):
            errors.append(
                f"{source}: mod_id: must be an identifier using underscores, "
                f"not dashes or spaces, got {mod_id!r}"
            )
        elif Path(source).suffix == ".json" and Path(source).stem != text:
            errors.append(
                f"{source}: mod_id: {text!r} must equal the file name "
                f"{Path(source).stem!r}"
            )
    adds_to = doc.get("adds_to")
    if adds_to is not None:
        text = str(adds_to).strip()
        if not text or "-" in text or re.search(r"\s", text):
            errors.append(
                f"{source}: adds_to: must be an identifier using underscores, "
                f"got {adds_to!r}"
            )
        elif folder is not None and text != folder:
            errors.append(
                f"{source}: adds_to: {text!r} must equal the folder name "
                f"{folder!r}"
            )
    _validate_tiers(doc, source, errors)
    _validate_new_rows(doc, source, errors, None, False)
    for field in ("mod_name", "about"):
        if field in doc and not isinstance(doc[field], str):
            errors.append(f"{source}: {field}: must be a string")
    return errors


def compile_enclave(base: object, base_path: object, addons: object = (),
                    regions: dict | None = None) -> tuple[dict, dict[str, str]]:
    """Compile one new-format Enclave plus its add-ons to the old session dict.

    Returns `(session_dict, origins)`. `origins` maps GUID text to the file
    that declared it. Raises PolicyError listing every problem found, each
    line naming the file and field.
    """
    errors: list[str] = []
    base_source = str(base_path)
    addon_list: list[tuple[object, object]] = []
    for item in addons:  # type: ignore[union-attr]
        if isinstance(item, (tuple, list)) and len(item) == 2:
            addon_list.append((item[0], item[1]))
        else:
            raise PolicyError(f"{base_source}: add-on entries are (path, object) pairs")
    addon_list.sort(
        key=lambda pair: (
            str(pair[1].get("mod_id", "")) if isinstance(pair[1], dict) else "",
            str(pair[0]),
        )
    )
    errors.extend(_enclave_errors(base, base_source, regions))
    for path, doc in addon_list:
        errors.extend(_addon_errors(doc, str(path), Path(path).parent.name))

    tiers: dict[str, str] = {}
    tier_origins: dict[str, str] = {}
    if isinstance(base, dict):
        for name, value in (base.get("tiers", {}) or {}).items():
            if isinstance(name, str) and isinstance(value, (dict, list)):
                continue
            if isinstance(name, str) and _normalise_enclave_guid(value) is not None:
                tiers[name] = _normalise_enclave_guid(value)  # type: ignore[assignment]
                tier_origins[name] = base_source
    for path, doc in addon_list:
        if not isinstance(doc, dict):
            continue
        raw = doc.get("tiers", {}) or {}
        if not isinstance(raw, dict):
            continue
        for name, value in raw.items():
            if isinstance(value, (dict, list)) or _normalise_enclave_guid(value) is None:
                continue
            if name in tiers:
                errors.append(
                    f"{path}: tiers: {name!r} already exists "
                    f"(declared in {tier_origins.get(name, 'another add-on')}); "
                    "an add-on may not redefine a tier"
                )
            else:
                tiers[name] = _normalise_enclave_guid(value)  # type: ignore[assignment]
                tier_origins[name] = str(path)
    host_map = _host_map(regions)
    if isinstance(base, dict) and base.get("host") not in host_map:
        pass  # already reported by _enclave_errors

    rows: dict[str, list[tuple[str, object]]] = {s: [] for s in ROW_SECTIONS}
    origins: dict[str, str] = {}
    all_sources = [(base_source, base)] + [
        (str(path), doc) for path, doc in addon_list
    ]
    for path, doc in all_sources:
        if not isinstance(doc, dict):
            continue
        for section in ROW_SECTIONS:
            raw_rows = doc.get(section, [])
            if not isinstance(raw_rows, list):
                continue
            for row in raw_rows:
                if not isinstance(row, dict):
                    continue
                guid = _normalise_enclave_guid(row.get("guid"))
                if guid is None:
                    continue
                where = f"{path}: {section}: {guid}"
                if guid in origins:
                    errors.append(f"{where}: also declared in {origins[guid]}")
                    continue
                origins[guid] = path
                rule = row.get("unlock")
                if (
                    path != base_source
                    and isinstance(rule, dict)
                    and isinstance(rule.get("tier"), str)
                    and rule["tier"] not in tiers
                ):
                    errors.append(
                        f"{where}: unlock.tier: tier {rule['tier']!r} is not "
                        "defined (known: "
                        f"{', '.join(sorted(tiers)) or 'none'})"
                    )
                rows[section].append((guid, rule))
    if errors:
        raise PolicyError("\n".join(errors))
    if not isinstance(base, dict):
        raise PolicyError(f"{base_source}: an Enclave file must be a JSON object")

    all_rows = [(guid, rule) for section in ROW_SECTIONS for guid, rule in rows[section]]
    thresholds = [
        {"item": guid, "level": tiers[rule["tier"]], "count": rule["count"]}
        for guid, rule in all_rows
        if isinstance(rule, dict)
    ]
    old = {
        "mod_id": base["mod_id"],
        "mod_name": base.get("mod_name", base["mod_id"]),
        "session_guid": _normalise_enclave_guid(base["session"]),
        "session_name": base["name"],
        "region": host_map[base["host"]],
        "script_prefix": base["mod_id"],
        "categories": sorted((g for g, _ in rows["tabs"]), key=int),
        "items": sorted((g for g, _ in rows["menu"]), key=int),
        "session_additions": [],
        "content_items": sorted((g for g, _ in all_rows), key=int),
        "progression_items": sorted((t["item"] for t in thresholds), key=int),
        "progression_thresholds": sorted(thresholds, key=lambda t: int(t["item"])),
        "always_on_entry": sorted(
            (g for g, u in all_rows if u == "start"), key=int
        ),
        "tier_goods": sorted(
            (g for g, u in all_rows if u == "tier_good"), key=int
        ),
        "keep_unlocked": [
            str(int(str(value))) for value in base.get("keep_visible", []) or []
        ],
        "placeholder": False,
    }
    return old, origins


def default_addons_dirs(registry_path: str | Path) -> list[Path]:
    """The add-on folder beside a registry: `<dir>/addons`."""
    return [Path(registry_path).parent / DEFAULT_ADDONS_DIR_NAME]


def _read_addon_docs(addons_dir: object,
                     enclave_mod_ids: set[str] | None
                     ) -> tuple[dict[str, list[tuple[Path, dict]]], list[str]]:
    errors: list[str] = []
    by_base: dict[str, list[tuple[Path, dict]]] = {}
    seen_folders: set[str] = set()
    for folder_root in _dir_list(addons_dir):
        if not folder_root.is_dir():
            continue
        for folder in sorted(p for p in folder_root.iterdir() if p.is_dir()):
            folder_name = folder.name
            seen_folders.add(folder_name)
            files = sorted(folder.glob("*.json"))
            if not files:
                continue
            if enclave_mod_ids is not None and folder_name not in enclave_mod_ids:
                errors.append(
                    f"ADDON_ORPHAN: {folder}: adds to Enclave {folder_name!r} "
                    "but no Enclave file declares that mod_id"
                )
                continue
            for path in files:
                source = str(path)
                try:
                    text = path.read_text(encoding="utf-8")
                except OSError as error:
                    errors.append(f"{source}: cannot read: {error}")
                    continue
                try:
                    doc = json.loads(text)
                except json.JSONDecodeError as error:
                    errors.append(f"{source}: not valid JSON: {error}")
                    continue
                problems = _addon_errors(doc, source, folder_name)
                if problems:
                    errors.extend(problems)
                else:
                    by_base.setdefault(folder_name, []).append((path, doc))
    for folder_name, entries in by_base.items():
        entries.sort(key=lambda pair: (str(pair[1].get("mod_id", "")), str(pair[0])))
    return by_base, errors


def load_addons(addons_dir: object = None,
                enclave_mod_ids: set[str] | None = None
                ) -> dict[str, list[tuple[Path, dict]]]:
    """Read `configs/addons/<enclave_mod_id>/<addon_mod_id>.json`."""
    by_base, errors = _read_addon_docs(addons_dir, enclave_mod_ids)
    if errors:
        raise PolicyError("\n".join(errors))
    return by_base


def load_enclaves(enclaves_dir: object = None,
                  regions: dict | None = None,
                  addons_dir: object = None
                  ) -> list[tuple[str, dict]]:
    """Read old-format fragments and new-format Enclave files side by side.

    A document carrying `format_version` is the new format; it is validated,
    merged with its add-ons and compiled to the old session record, so every
    caller after this function sees one shape. Old fragments keep loading.
    """
    errors: list[str] = []
    entries: list[tuple[str, object, object]] = []  # (source, kind, doc)
    directories = _session_dirs(enclaves_dir)
    for directory in directories:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            source = str(path)
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as error:
                errors.append(f"{source}: cannot read: {error}")
                continue
            try:
                entry = json.loads(text)
            except json.JSONDecodeError as error:
                errors.append(f"{source}: not valid JSON: {error}")
                continue
            if isinstance(entry, dict) and "format_version" in entry:
                problems = _enclave_errors(entry, source, regions)
                if problems:
                    errors.extend(problems)
                else:
                    entries.append((source, "new", entry))
            else:
                problems = _fragment_errors(entry, source, regions)
                if problems:
                    errors.extend(problems)
                else:
                    entries.append((source, "old", entry))

    if addons_dir is None:
        addons_dir = [
            directory.parent / DEFAULT_ADDONS_DIR_NAME for directory in directories
        ]
    enclave_mod_ids = {
        str(doc.get("mod_id", "")).strip()
        for _, kind, doc in entries
        if kind == "new" and isinstance(doc, dict)
    }
    old_mod_ids = {
        str(doc.get("mod_id", "")).strip()
        for _, kind, doc in entries
        if kind == "old" and isinstance(doc, dict)
    }
    by_base, addon_errors = _read_addon_docs(
        addons_dir, enclave_mod_ids | old_mod_ids
    )
    errors.extend(addon_errors)
    if old_mod_ids & set(by_base):
        for mod_id in sorted(old_mod_ids & set(by_base)):
            errors.append(
                f"{mod_id}: an add-on targets an old-format Enclave file; "
                "convert the Enclave file to format 1 before adding add-ons"
            )

    compiled: dict[str, dict] = {}
    for source, kind, doc in entries:
        if kind != "new":
            continue
        mod_id = str(doc.get("mod_id", "")).strip()
        addon_docs = by_base.get(mod_id, [])
        try:
            old, _origins = compile_enclave(
                doc, source, addon_docs, regions=regions
            )
        except PolicyError as error:
            errors.extend(str(error).splitlines())
        else:
            compiled[source] = old
    if errors:
        raise PolicyError("\n".join(errors))
    result: list[tuple[str, dict]] = []
    for source, kind, doc in entries:
        if kind == "new":
            result.append((source, compiled[source]))
        else:
            result.append((source, doc))  # type: ignore[arg-type]
    return result


def load_session_fragments(sessions_dir: object = None,
                           regions: dict | None = None,
                           addons_dir: object = None
                           ) -> list[tuple[str, dict]]:
    """Read every `*.json` Enclave file from one or more folders.

    Old fragments and new format-1 Enclave files both load; a new file is
    compiled to the same record the old loader produces.
    """
    return load_enclaves(sessions_dir, regions, addons_dir)


def merge_session_fragments(registry: object, sessions_dir: object = None,
                            source: str = "<memory>",
                            regions: dict | None = None,
                            addons_dir: object = None) -> dict:
    """Merge the base registry with every session fragment.

    The base registry keeps no session descriptor: its `sessions` list is
    empty. Every descriptor lives in `configs/enclaves/*.json`, the only source
    of truth. A legacy descriptor still present in the base list merges too.

    Fragments are merged in sorted filename order, which keeps the output
    deterministic. A duplicate `session_guid` or `script_prefix` is fatal and
    names both files.
    """
    merged = copy.deepcopy(_require_object(registry, "registry"))
    base_sessions = merged.get("sessions", [])
    if not isinstance(base_sessions, list):
        raise PolicyError("registry sessions must be a list")
    origins: list[tuple[str, dict]] = [
        (source, entry) for entry in base_sessions if isinstance(entry, dict)
    ]
    origins.extend(load_session_fragments(sessions_dir, regions, addons_dir))
    if not origins:
        raise PolicyError(
            "no session descriptors: add configs/enclaves/*.json."
        )

    seen_guids: dict[str, str] = {}
    seen_prefixes: dict[str, str] = {}
    errors: list[str] = []
    for file_source, entry in origins:
        guid = str(entry.get("session_guid", "")).strip()
        prefix = str(entry.get("script_prefix", "")).strip()
        if guid:
            if guid in seen_guids:
                errors.append(
                    f"duplicate session_guid {guid}: {seen_guids[guid]} and "
                    f"{file_source}"
                )
            else:
                seen_guids[guid] = file_source
        if prefix:
            if prefix in seen_prefixes:
                errors.append(
                    f"duplicate script_prefix {prefix!r}: "
                    f"{seen_prefixes[prefix]} and {file_source}"
                )
            else:
                seen_prefixes[prefix] = file_source
    if errors:
        raise PolicyError("\n".join(errors))

    merged["sessions"] = [entry for _, entry in origins]
    return merged


def load_registry_data(
    path: str | Path,
    sessions_dir: object = None,
    regions_dir: object = None,
    mods_dir: object = None,
    addons_dir: object = None,
) -> dict:
    """Read and merge a registry with its fragments, regions and mods files.

    The base registry carries no regions. The metadata and the hand-maintained
    base/curated lists live in `configs/regions/*.json`; the scanned per-mod
    contributions live in `configs/mods/*.json`. The result carries the derived
    `regions` (with `menu_items`) and the flattened `vanilla_sessions`, ready
    for `build_policy`.
    """
    data = read_registry_file(path)
    refuse_legacy_sessions_dir(path)
    if sessions_dir is None:
        sessions_dir = default_sessions_dirs(path)
    if regions_dir is None:
        regions_dir = default_regions_dirs(path)
    if mods_dir is None:
        mods_dir = default_mods_dirs(path)
    if addons_dir is None:
        addons_dir = default_addons_dirs(path)
    region_entries = load_region_files(regions_dir)
    merged = merge_session_fragments(
        data, sessions_dir, source=str(path), regions=region_entries,
        addons_dir=addons_dir,
    )
    return merge_region_sources(
        merged, region_entries, load_mod_files(mods_dir), source=str(path)
    )


def load_registry(path: str | Path, sessions_dir: object = None) -> Policy:
    """Read a registry, merge its data files, and build the policy."""
    data = load_registry_data(path, sessions_dir)
    return build_policy(data, source=str(path))


def preset_base_items(preset: object, label: str) -> frozenset[str]:
    """The full base list of a preset: its tabs, leaves and containers."""
    entry = _require_object(preset, label)
    members: set[str] = set()

    tabs = entry.get("tabs", [])
    if not isinstance(tabs, list):
        raise PolicyError(f"{label}.tabs must be a list")
    for index, tab in enumerate(tabs):
        tab_entry = _require_object(tab, f"{label}.tabs[{index}]")
        members.add(
            _as_guid(tab_entry.get("guid"), f"{label}.tabs[{index}].guid")
        )

    for field in ("leaves", "containers"):
        raw_list = entry.get(field, [])
        if not isinstance(raw_list, list):
            raise PolicyError(f"{label}.{field} must be a list")
        for index, raw in enumerate(raw_list):
            members.add(_as_guid(raw, f"{label}.{field}[{index}]"))

    if not members:
        raise PolicyError(f"{label} lists no items")
    return frozenset(members)


def load_presets(presets_dir: str | Path) -> dict[str, PresetItems]:
    """Read the four curated presets, keyed by their construction-menu region."""
    directory = Path(presets_dir)
    presets: dict[str, PresetItems] = {}
    for file_name in PRESET_FILES:
        path = directory / file_name
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            raise PolicyError(f"cannot read preset {path}: {error}")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise PolicyError(f"preset {path} is not valid JSON: {error}")
        entry = _require_object(data, file_name)
        region = str(entry.get("region_node", "")).strip()
        if region not in VANILLA_REGION_KEYS:
            raise PolicyError(
                f"{file_name}.region_node {region!r} is not a vanilla "
                f"construction-menu region key; use one of "
                f"{list(VANILLA_REGION_KEYS)}"
            )
        if region in presets:
            raise PolicyError(
                f"{file_name} and {presets[region].file_name} both map to {region}"
            )
        items = preset_base_items(entry, file_name)
        totals = entry.get("totals")
        if isinstance(totals, dict) and "locked_items" in totals:
            declared = totals["locked_items"]
            if declared != len(items):
                raise PolicyError(
                    f"{file_name} declares {declared} locked_items but its tabs, "
                    f"leaves and containers union to {len(items)}"
                )
        presets[region] = PresetItems(
            region=region, file_name=file_name, base_items=items
        )
    return presets


REGION_FILE_FIELDS = (
    "menu_key",
    "host_name",
    "kind",
    "region_asset",
    "source_mod",
    "display_name",
    "base_items",
    "curated",
    "never_unlock",
    "menu_items_complete",
    "note",
    "vanilla_sessions",
)
MOD_FILE_FIELDS = ("mod_id", "source_name", "version", "regions", "provenance")


def _dir_list(value: object) -> list[Path]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [Path(item) for item in value]
    return [Path(value)]


def default_regions_dirs(registry_path: str | Path) -> list[Path]:
    """The per-region data folder beside a registry: `<dir>/regions`."""
    return [Path(registry_path).parent / DEFAULT_REGIONS_DIR_NAME]


def default_mods_dirs(registry_path: str | Path) -> list[Path]:
    """The scanner-output folder beside a registry: `<dir>/mods`."""
    return [Path(registry_path).parent / DEFAULT_MODS_DIR_NAME]


def _region_guid_list(raw: object, label: str, errors: list[str]) -> list[str]:
    """Validate one region-file GUID list; reject invalid and duplicate GUIDs."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        errors.append(f"{label}: must be a list of GUIDs")
        return []
    seen: set[str] = set()
    out: list[str] = []
    for index, item in enumerate(raw):
        text = str(item).strip()
        if not re.fullmatch(r"[0-9]+", text):
            errors.append(f"{label}[{index}]: must be a decimal GUID, got {item!r}")
            continue
        guid = str(int(text))
        if guid in seen:
            errors.append(f"{label}[{index}]: lists {guid} twice")
            continue
        seen.add(guid)
        out.append(guid)
    return guid_sort(out)


def load_region_files(regions_dir: object) -> dict[str, dict]:
    """Read `configs/regions/<key>.json`, keyed by the declared menu key.

    One file per region. Every file is validated on its own; all errors are
    collected so one submission can be fixed in one pass. A duplicate menu key
    is fatal and names both files. The returned entry carries an internal
    `_source` path that the merge never writes.
    """
    errors: list[str] = []
    entries: dict[str, dict] = {}
    origins: dict[str, str] = {}
    for folder in _dir_list(regions_dir):
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.json")):
            source = str(path)
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except OSError as error:
                errors.append(f"{source}: cannot read: {error}")
                continue
            except json.JSONDecodeError as error:
                errors.append(f"{source}: not valid JSON: {error}")
                continue
            if not isinstance(data, dict):
                errors.append(f"{source}: a region file must be a JSON object")
                continue
            for field in sorted(set(data) - set(REGION_FILE_FIELDS)):
                errors.append(
                    f"{source}: {field}: unknown field; a region file may "
                    "declare only " + ", ".join(REGION_FILE_FIELDS)
                )
            menu_key = str(data.get("menu_key") or path.stem).strip()
            if not re.fullmatch(r"[A-Za-z0-9_]+", menu_key):
                errors.append(
                    f"{source}: menu_key: must be an identifier, got {menu_key!r}"
                )
                continue
            if menu_key in origins:
                errors.append(
                    f"duplicate region menu_key {menu_key}: "
                    f"{origins[menu_key]} and {source}"
                )
                continue
            vanilla_raw = data.get("vanilla_sessions", [])
            vanilla: list[dict[str, str]] = []
            if not isinstance(vanilla_raw, list):
                errors.append(f"{source}: vanilla_sessions: must be a list")
            else:
                for index, item in enumerate(vanilla_raw):
                    if not isinstance(item, dict):
                        errors.append(
                            f"{source}: vanilla_sessions[{index}]: must be an object"
                        )
                        continue
                    raw_guid = str(item.get("guid", "")).strip()
                    if not re.fullmatch(r"[0-9]+", raw_guid):
                        errors.append(
                            f"{source}: vanilla_sessions[{index}].guid: must be a "
                            f"decimal GUID, got {item.get('guid')!r}"
                        )
                        continue
                    vanilla.append(
                        {
                            "guid": str(int(raw_guid)),
                            "name": str(item.get("name", raw_guid)),
                        }
                    )
            host_name = str(data.get("host_name", "")).strip()
            if not host_name:
                host_name = HOST_NAMES_BY_REGION.get(menu_key, "")
            if not re.fullmatch(r"[A-Za-z0-9_]+", host_name):
                errors.append(
                    f"{source}: host_name: must be a plain host name, got "
                    f"{host_name!r}"
                )
            source_mod = data.get("source_mod")
            entry = {
                "menu_key": menu_key,
                "host_name": host_name,
                "kind": str(data.get("kind", "vanilla")),
                "region_asset": str(data.get("region_asset", "")),
                "source_mod": (
                    str(source_mod).strip() if source_mod not in (None, "") else None
                ),
                "display_name": str(data.get("display_name", menu_key)),
                "base_items": _region_guid_list(
                    data.get("base_items", []), f"{source}: base_items", errors
                ),
                "curated": _region_guid_list(
                    data.get("curated", []), f"{source}: curated", errors
                ),
                "never_unlock": _region_guid_list(
                    data.get("never_unlock", []), f"{source}: never_unlock", errors
                ),
                "menu_items_complete": bool(data.get("menu_items_complete", True)),
                "note": str(data.get("note", "")),
                "vanilla_sessions": vanilla,
                "_source": source,
            }
            entries[menu_key] = entry
            origins[menu_key] = source
    if errors:
        raise PolicyError("\n".join(errors))
    return entries


def load_mod_files(mods_dir: object) -> list[dict]:
    """Read `configs/mods/<mod_id>.json` and validate each scanner file.

    The region lists are normalised to numeric-sorted GUIDs. A duplicate
    `mod_id` across two files is fatal and names both files.
    """
    errors: list[str] = []
    mods: list[dict] = []
    origins: dict[str, str] = {}
    for folder in _dir_list(mods_dir):
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.json")):
            source = str(path)
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except OSError as error:
                errors.append(f"{source}: cannot read: {error}")
                continue
            except json.JSONDecodeError as error:
                errors.append(f"{source}: not valid JSON: {error}")
                continue
            if not isinstance(data, dict):
                errors.append(f"{source}: a mod file must be a JSON object")
                continue
            for field in sorted(set(data) - set(MOD_FILE_FIELDS)):
                errors.append(
                    f"{source}: {field}: unknown field; a mod file may declare "
                    "only " + ", ".join(MOD_FILE_FIELDS)
                )
            # A third-party ModID may legally contain dashes, so accept the
            # mod's own identifier; only an empty or whitespace-bearing value
            # is a mistake. Our own file name is sanitised separately.
            mod_id = str(data.get("mod_id", "")).strip()
            if not mod_id or re.search(r"\s", mod_id):
                errors.append(
                    f"{source}: mod_id: must be a non-empty identifier without "
                    f"whitespace, got {mod_id!r}"
                )
                continue
            if mod_id in origins:
                errors.append(
                    f"duplicate mod_id {mod_id}: {origins[mod_id]} and {source}"
                )
                continue
            raw_regions = data.get("regions", {})
            if not isinstance(raw_regions, dict):
                errors.append(f"{source}: regions: must be an object")
                raw_regions = {}
            regions: dict[str, list[str]] = {}
            for key, raw_list in raw_regions.items():
                region_key = str(key).strip()
                if not re.fullmatch(r"[A-Za-z0-9_]+", region_key):
                    errors.append(
                        f"{source}: regions.{key}: must be an identifier"
                    )
                    continue
                regions[region_key] = _region_guid_list(
                    raw_list, f"{source}: regions.{region_key}", errors
                )
            raw_provenance = data.get("provenance", {})
            provenance: dict[str, str] = {}
            if not isinstance(raw_provenance, dict):
                errors.append(f"{source}: provenance: must be an object")
            else:
                for raw_guid, raw_path in raw_provenance.items():
                    text = str(raw_guid).strip()
                    if not re.fullmatch(r"[0-9]+", text):
                        errors.append(
                            f"{source}: provenance: {raw_guid!r} is not a GUID"
                        )
                        continue
                    provenance[str(int(text))] = str(raw_path)
            mods.append(
                {
                    "mod_id": mod_id,
                    "version": str(data.get("version", "0")),
                    "regions": regions,
                    "provenance": provenance,
                    "_source": source,
                }
            )
            origins[mod_id] = source
    if errors:
        raise PolicyError("\n".join(errors))
    return sorted(mods, key=lambda mod: mod["mod_id"])


def merge_region_sources(
    registry: object,
    region_entries: dict[str, dict],
    mod_files: list[dict],
    source: str = "<memory>",
) -> dict:
    """Fold the region files and scanner output into the registry's regions.

    `menu_items(R)` is derived, never stored on disk:

        base_items(R) + curated(R) + every mod's regions[R]

    minus the GUIDs a registered session in that region owns (its tabs, its
    items and its scanned additions). A GUID listed by two mod files for the
    same region is fatal and names both files. `vanilla_sessions` is flattened
    from the region files and re-attached to its region key.
    """
    merged = copy.deepcopy(_require_object(registry, "registry"))
    menu_asset = _require_object(merged.get("menu_asset"), "menu_asset")
    raw_keys = menu_asset.get("region_keys")
    if not isinstance(raw_keys, list) or not raw_keys:
        raise PolicyError(
            "menu_asset.region_keys must name every construction-menu region"
        )
    declared_keys: list[str] = []
    for key in raw_keys:
        region_key = str(key).strip()
        if region_key not in declared_keys:
            declared_keys.append(region_key)

    missing = [key for key in declared_keys if key not in region_entries]
    if missing:
        raise PolicyError(
            f"{source}: menu_asset.region_keys declares {missing} but "
            "configs/regions has no file for them"
        )
    extra = [key for key in region_entries if key not in declared_keys]
    if extra:
        raise PolicyError(
            f"{source}: configs/regions declares {extra} but "
            "menu_asset.region_keys does not name them"
        )

    # A registered session owns its tabs, its items and the additions scanned
    # inside them. Those GUIDs must never enter the region menu, so the merge
    # subtracts them defensively even if a mod file listed one.
    session_owned: dict[str, set[str]] = {}
    for entry in merged.get("sessions", []) or []:
        if not isinstance(entry, dict):
            continue
        region_key = str(entry.get("region", "")).strip()
        owned = session_owned.setdefault(region_key, set())
        for field in ("categories", "items", "session_additions"):
            for raw in entry.get(field, []) or []:
                text = str(raw).strip()
                if re.fullmatch(r"[0-9]+", text):
                    owned.add(str(int(text)))

    contributions: dict[str, dict[str, str]] = {
        key: {} for key in declared_keys
    }
    contributors: dict[tuple[str, str], str] = {}
    for mod in mod_files:
        for region_key, guids in mod["regions"].items():
            if region_key not in contributions:
                raise PolicyError(
                    f"{mod['_source']}: regions.{region_key}: not a declared "
                    f"construction-menu region {declared_keys}"
                )
            for guid in guids:
                previous = contributors.get((region_key, guid))
                if previous is not None:
                    raise PolicyError(
                        f"duplicate item {guid} in region {region_key}: "
                        f"{previous} and {mod['_source']}"
                    )
                contributors[(region_key, guid)] = mod["_source"]
                contributions[region_key][guid] = mod["mod_id"]

    # Advisory build-time check: one scanned GUID in more than one region. A
    # GUID may legitimately belong to several regions (its tab is inserted into
    # each), so this is a warning, not a failure. Two mods claiming the same
    # GUID in the SAME region is the genuine collision, and the loop above
    # already makes that fatal.
    guid_regions: dict[str, dict[str, str]] = {}
    for mod in mod_files:
        for region_key, guids in mod["regions"].items():
            for guid in guids:
                guid_regions.setdefault(guid, {})[region_key] = mod["mod_id"]
    shared_guids = [
        guid for guid in guid_sort(guid_regions)
        if len(guid_regions[guid]) > 1
    ]
    warnings: list[str] = []
    if shared_guids:
        examples = []
        for guid in shared_guids[:12]:
            where = ", ".join(
                f"{key}:{guid_regions[guid][key]}" for key in declared_keys
                if key in guid_regions[guid]
            )
            examples.append(f"{guid} ({where})")
        more = "" if len(shared_guids) <= 12 else f"; and {len(shared_guids) - 12} more"
        warnings.append(
            f"{len(shared_guids)} scanned GUIDs appear in more than one region "
            f"(advisory): " + "; ".join(examples) + more
        )
    merged["warnings"] = warnings

    built_regions: dict[str, dict] = {}
    vanilla_sessions: list[dict[str, str]] = []
    for key in declared_keys:
        region = region_entries[key]
        base = set(region["base_items"])
        curated = set(region["curated"])
        scanned = set(contributions[key]) - session_owned.get(key, set())
        menu_items = guid_sort(base | curated | scanned)
        built_regions[key] = {
            "menu_key": region["menu_key"],
            "kind": region["kind"],
            "region_asset": region["region_asset"],
            "source_mod": region["source_mod"],
            "display_name": region["display_name"],
            "menu_items": menu_items,
            "never_unlock": list(region["never_unlock"]),
            "menu_items_complete": bool(region["menu_items_complete"]),
            "note": region["note"],
        }
        for entry in region["vanilla_sessions"]:
            vanilla_sessions.append(
                {
                    "guid": entry["guid"],
                    "name": entry["name"],
                    "region": key,
                }
            )

    order = {guid: index for index, guid in enumerate(VANILLA_SESSION_ORDER)}
    vanilla_sessions.sort(
        key=lambda entry: (order.get(entry["guid"], len(order)), entry["guid"])
    )
    merged["regions"] = built_regions
    merged["vanilla_sessions"] = vanilla_sessions
    return merged


def _render_region_file(entry: dict) -> str:
    """Serialise one region file in its canonical field order."""
    data = {key: entry[key] for key in REGION_FILE_FIELDS}
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def import_registry(
    registry_path: str | Path,
    presets_dir: str | Path,
    regions_dir: object = None,
    mods_dir: object = None,
) -> tuple[dict[str, str], dict[str, PresetItems]]:
    """Write the four preset unions into each region file's `base_items`.

    The region file is the source of truth. `base_items` and
    `menu_items_complete` are recomputed; `curated`, `never_unlock`, the owner
    note and the vanilla sessions are copied through unchanged. A note is
    filled only when it is empty, so an owner-written explanation survives a
    re-import. The merged build is validated before any file is returned.
    """
    path = Path(registry_path)
    if regions_dir is None:
        regions_dir = default_regions_dirs(path)
    if mods_dir is None:
        mods_dir = default_mods_dirs(path)
    registry = read_registry_file(path)
    refuse_legacy_sessions_dir(path)
    region_entries = load_region_files(regions_dir)
    presets = load_presets(presets_dir)
    missing = [region for region in presets if region not in region_entries]
    if missing:
        raise PolicyError(
            f"{path}: configs/regions has no file for preset region(s) {missing}"
        )

    for region_key, preset in presets.items():
        entry = region_entries[region_key]
        entry["base_items"] = guid_sort(preset.base_items)
        entry["menu_items_complete"] = True
        if not entry["note"].strip():
            entry["note"] = (
                "Complete: the full vanilla membership, imported from "
                f"Projects/Public/Anno_Session_Regions/presets/items/"
                f"{preset.file_name} "
                f"({len(preset.base_items)} locked items: tabs + leaves + containers)."
            )

    # Validate the edited build before returning a byte to write. The base
    # registry carries no regions; the files and the scanner output do.
    merged = merge_session_fragments(
        registry, default_sessions_dirs(path), source=str(path),
        regions=region_entries,
    )
    merged = merge_region_sources(
        merged, region_entries, load_mod_files(mods_dir), source=str(path)
    )
    build_policy(merged, source=str(path))

    rendered: dict[str, str] = {}
    for entry in region_entries.values():
        rendered[entry["_source"]] = _render_region_file(entry)
    return rendered, presets


def run_import(args: argparse.Namespace) -> int:
    """--import-presets: rewrite each region file's base_items, report changes."""
    registry_path = Path(args.registry)
    rendered, presets = import_registry(registry_path, args.presets_dir)
    changed = 0
    for raw_path, text in sorted(rendered.items()):
        path = Path(raw_path)
        try:
            previous = path.read_text(encoding="utf-8")
        except OSError:
            previous = None
        if previous == text:
            continue
        path.write_text(text, encoding="utf-8")
        print(f"wrote region {path}")
        changed += 1
    if not changed:
        print("region files are already up to date; nothing written")
    for key in VANILLA_REGION_KEYS:
        preset = presets.get(key)
        if preset is not None:
            print(
                f"  {key}: {len(preset.base_items)} base items from "
                f"{preset.file_name}; menu_items derived"
            )
    return 0


def _format_guids(values: object, width: int = 96, indent: str = "    ") -> str:
    ordered = guid_sort(values)
    if not ordered:
        return indent + "(empty)"
    lines: list[str] = []
    line = indent
    for guid in ordered:
        token = guid + ", "
        if line.strip() and len(line) + len(token) > width:
            lines.append(line.rstrip())
            line = indent
        line += token
    if line.strip():
        lines.append(line.rstrip().rstrip(","))
    return "\n".join(lines)


def render_report(policy: Policy) -> str:
    """Human-readable dry run: per session, count and sorted hide set."""
    out: list[str] = []
    out.append("Session Based Regions - dry run")
    out.append(f"registry: {policy.source}")
    out.append(
        f"library: {policy.library_mod_id} {policy.library_version} "
        f"(schema {policy.schema_version})"
    )
    out.append("")
    out.append(f"regions: {len(policy.regions)}  sessions: {len(policy.sessions)}")
    for key, region in policy.regions.items():
        state = "complete" if region.menu_items_complete else "SEED ONLY (incomplete)"
        origin = (
            f"source mod {region.source_mod}"
            if region.source_mod
            else f"region asset {region.region_asset}"
        )
        out.append(
            f"  {key} [{region.kind}]: {region.display_name} ({origin}), "
            f"{len(region.menu_items)} menu items, {state}"
        )
    for key, region in policy.regions.items():
        if not region.menu_items_complete:
            out.append(
                f"  WARNING: {key} menu_items is a seed; its menu is "
                "under-hidden until scan.py --write fills from_scan or the "
                "vanilla preset is imported."
            )
    for warning in policy.warnings:
        out.append(f"  WARNING: {warning}")
    out.append("")

    for session in policy.sessions:
        hide_set = policy.hide_set(session)
        tag = "  [PLACEHOLDER]" if session.placeholder else ""
        out.append(
            f"{session.session_name} ({session.session_guid}) - "
            f"mod {session.mod_id}, region {session.region}{tag}"
        )
        out.append(f"  script prefix: {session.script_prefix}")
        out.append(
            f"  own: {len(session.own_items)} GUIDs "
            f"({len(session.categories)} categories + {len(session.items)} items "
            f"+ {len(session.session_additions)} scanned additions)"
        )
        out.append(
            f"  keep unlocked: "
            f"{len(session.keep_unlocked | policy.global_keep_unlocked)} GUIDs"
        )
        out.append(f"  hide set: {len(hide_set)} GUIDs")
        out.append(_format_guids(hide_set))
        out.append("")

    placeholders = [session for session in policy.sessions if session.placeholder]
    if placeholders:
        out.append(
            "PLACEHOLDER sessions (replace before any generated output ships): "
            f"{len(placeholders)}"
        )
        for session in placeholders:
            out.append(f"  {session.session_name} ({session.session_guid})")
        out.append("")

    restore = restore_plan(policy)
    out.append(
        "restore hook: not implemented "
        f"(vanilla_sessions data: {len(restore['vanilla_sessions'])})"
    )
    return "\n".join(out).rstrip() + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--registry",
        default=str(DEFAULT_REGISTRY),
        help=f"registry JSON (default: {DEFAULT_REGISTRY})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the per-session hide sets (the default when --json is absent)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the emission plan as JSON instead of the report",
    )
    parser.add_argument(
        "--import-presets",
        action="store_true",
        help=(
            "rewrite each region file's base_items from the four curated "
            "presets (idempotent; mains stay hand-maintained)"
        ),
    )
    parser.add_argument(
        "--presets-dir",
        default=str(DEFAULT_PRESETS_DIR),
        help=f"preset directory (default: {DEFAULT_PRESETS_DIR})",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.import_presets:
        try:
            return run_import(args)
        except PolicyError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    try:
        policy = load_registry(args.registry)
    except PolicyError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(policy.emission_plan(), indent=2))
    else:
        print(render_report(policy), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
