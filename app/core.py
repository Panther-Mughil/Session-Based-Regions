"""File, validation, and generation logic for the Enclave builder."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import emit  # noqa: E402
import generate  # noqa: E402

NAME_PATTERN = re.compile(
    r"(?P<name>[A-Z][A-Za-z0-9&'’|/-]*(?:\s+[A-Z][A-Za-z0-9&'’|/-]*){0,5})"
    r"\s*\(?\s*(?P<guid>\d{6,})\s*\)?"
)
GUID_REFERENCE = re.compile(r"(?<![A-Za-z0-9])\d{5,}(?![A-Za-z0-9])")
FIELD_HELP = {
    "Mod ID": "Unique letters, digits, and underscores identifying your mod.",
    "Mod name": "The display name of the consumer mod that owns this Enclave.",
    "Session name": "The display name shown for the custom game session.",
    "Session GUID": "The unique game asset number for your custom session.",
    "Host region": "The vanilla or modded region whose construction menu this Enclave uses.",
    "GUID band start": "First number in the unused GUID range owned by your mod.",
    "GUID band end": "Last number in that range. SBR allocates the apply trigger from it.",
    "Script prefix": "Short identifier used in generated script names and logs.",
    "Categories (GUIDs)": "One category per line as Name (GUID). Unknown names use unnamed asset (GUID).",
    "Buildings (GUIDs)": "One menu building or chain per line as Name (GUID).",
    "Content items (GUIDs)": "Every runtime asset this Enclave owns, written as Name (GUID).",
    "Progression items (GUIDs)": "Items unlocked by the Enclave's own progression triggers.",
    "Unlock thresholds (item level count, one per line)": (
        "One row per unlock: Item (GUID) | Population tier (GUID) | count."
    ),
    "Session additions (GUIDs)": "Extra Enclave-owned entries added to its host session.",
    "Always on entry (GUIDs)": "Content SBR should unlock immediately when this Enclave opens.",
    "Tier goods (GUIDs)": "Goods unlocked by their population tier; SBR must not force-unlock them.",
    "Keep unlocked (GUIDs)": "Host menu entries that should remain visible inside this Enclave.",
    "Reviewer note": "Optional context for the owner reviewing your session fragment pull request.",
}
FIELD_TOOLTIPS = {
    "Mod ID": "A stable identifier for your consumer mod. Use letters, digits, and underscores only. This becomes the session-fragment filename, for example land_of_harvests.json.",
    "Mod name": "The consumer mod's display name. This identifies who owns the session definition.",
    "Session name": "The display name for the custom session asset that players will see.",
    "Session GUID": "The unique GUID of your custom session asset. Enter a decimal GUID or a named value like Marudia (2001202000). Do not reuse a GUID from another mod.",
    "Host region": "Choose the existing region whose construction menu this Enclave uses. The region key must match one of the supported registry regions.",
    "GUID band start": "First GUID in the unused range owned by your consumer mod. SBR allocates this session's apply trigger from the range; do not use SBR's reserved machinery band.",
    "GUID band end": "Last GUID in your mod-owned apply-trigger range. Keep the whole range unused by other assets and large enough for SBR's allocation.",
    "Script prefix": "Short letters-and-numbers label used in generated Lua script names and diagnostic logs.",
    "Categories (GUIDs)": "List the Enclave-owned construction category tabs. Use one decimal GUID per line; names are for readability and are removed when the JSON is saved.",
    "Buildings (GUIDs)": "List menu leaves or building entries owned by this Enclave. These GUIDs describe menu ownership; runtime products and supporting assets belong in Content items.",
    "Content items (GUIDs)": "List every runtime asset SBR must isolate with the session, including products or supporting assets that are not direct menu entries.",
    "Progression items (GUIDs)": "List every item unlocked by this Enclave's own progression triggers. Each threshold row must reference an item in this list; items may have their own trigger without a catch-up threshold.",
    "Unlock thresholds (item level count, one per line)": "Each row defines one progression unlock: item GUID, population-tier GUID, and required population count. The item must also appear in Progression items and Content items.",
    "Session additions (GUIDs)": "Additional session-owned menu entries that are not in Categories or Buildings. Most Enclaves can leave this empty.",
    "Always on entry (GUIDs)": "Content items that should be available as soon as the player enters. They must also be in Content items and cannot be progression items or tier goods.",
    "Tier goods (GUIDs)": "Products made available by the game's population-tier goods rules. List them here and in Content items; SBR will not force-unlock them.",
    "Keep unlocked (GUIDs)": "Host menu entries intentionally left visible while this Enclave is active. Leave empty unless you have verified a specific host item should remain available.",
    "Reviewer note": "Optional plain-language context for the owner reviewing your pull request. It is included in the session JSON and does not alter generation.",
    "Session additions (GUIDs)": "Additional assets this Enclave adds to the custom session itself, beyond its categories and menu items. Most submissions leave this empty unless the session setup explicitly needs extra GUIDs.",
}
EXAMPLE_INFO = """An Enclave is a custom game session hosted inside an existing region. It keeps its own buildings and unlock progression while SBR hides the host region's construction menu.

Mod ID and Mod name identify the consumer mod. Session name and Session GUID identify your custom session asset. Host region selects the menu this session inherits.

The GUID band is an unused range owned by your own mod. SBR allocates this Enclave's apply trigger from that range; do not use SBR's reserved machinery range.

Categories and Buildings describe the entries your session adds to its menu. Content items includes every runtime asset the session owns. Write each entry as Name (GUID); unknown entries can use unnamed asset (GUID).

Progression items lists every asset unlocked by the consumer mod's own progression triggers. Each threshold row names one of those items, a population tier, and the required population count. Entry items and tier goods have separate lists because SBR handles them differently.

Save submission JSON validates and writes only your session fragment. Submit it under configs/sessions/<mod_id>.json in a pull request; the owner reviews and merges it before the live SBR mod changes. The optional local build creates a separate mod folder for your own testing."""


class BuildError(ValueError):
    """A user-correctable generation error with its form field, if known."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


def build_asset_name_table() -> dict[str, str]:
    """Build the compact public table from named menu entries and examples."""
    names: dict[str, str] = {}
    referenced: set[str] = set()
    for path in sorted((ROOT / "configs" / "sessions").glob("*.json")):
        fragment = json.loads(path.read_text(encoding="utf-8"))
        guids = fragment.get("categories", []) + fragment.get("items", [])
        guids += fragment.get("content_items", [])
        guids += [fragment.get("session_guid", "")]
        for row in fragment.get("progression_thresholds", []):
            guids.extend((row.get("item", ""), row.get("level", "")))
        referenced.update(str(guid) for guid in guids if str(guid).isdigit())
        session_guid = str(fragment.get("session_guid", ""))
        if session_guid.isdigit() and fragment.get("session_name"):
            names[session_guid] = str(fragment["session_name"])
        for match in NAME_PATTERN.finditer(fragment.get("note", "")):
            guid, name = match.group("guid"), match.group("name").strip()
            if guid in referenced and guid not in names:
                names[guid] = name

    for path in sorted((ROOT / "menu_scanner_out" / "master").glob("*.json")):
        master = json.loads(path.read_text(encoding="utf-8"))
        hide_set = {str(guid) for guid in master.get("hide_set", [])}
        for row in master.get("entries", []):
            guid, name = str(row.get("GUID", "")), str(row.get("name", "")).strip()
            if guid in hide_set and name:
                names.setdefault(guid, name)
    return dict(sorted(names.items(), key=lambda item: (int(item[0]), item[0])))


def load_asset_names() -> dict[str, str]:
    data = json.loads(
        (ROOT / "configs" / "asset_names.json").read_text(encoding="utf-8")
    )
    return {str(guid): str(name) for guid, name in data["names"].items()}


def asset_label(guid: str | int, names: dict[str, str] | None = None) -> str:
    value = str(guid)
    name = (names if names is not None else load_asset_names()).get(value)
    return f"{name} ({value})" if name else f"unnamed asset ({value})"


def named_guid_lines(values: list[str], names: dict[str, str]) -> str:
    return "\n".join(asset_label(value, names) for value in values)


def format_threshold_lines(rows: list[dict], names: dict[str, str]) -> str:
    return "\n".join(
        f"{asset_label(row['item'], names)} | "
        f"{asset_label(row['level'], names)} | {row['count']}"
        for row in rows
    )


def parse_guids(value: str) -> list[str]:
    """Read bare GUIDs or the visible Name (GUID) form, preserving order."""
    values = []
    for line in value.splitlines():
        for entry in line.split(","):
            entry = entry.strip()
            named = re.fullmatch(r".*\(\s*(\d+)\s*\)", entry)
            if named:
                values.append(named.group(1))
            else:
                values.extend(re.findall(r"(?<!\w)\d+(?!\w)", entry))
    return values


def parse_thresholds(value: str) -> list[dict]:
    rows = []
    field = "Unlock thresholds (item level count, one per line)"
    for line in value.splitlines():
        if not line.strip():
            continue
        if "|" in line:
            parts = [part.strip() for part in line.split("|")]
            if len(parts) != 3:
                raise BuildError("Use Item (GUID) | Population tier (GUID) | count.", field)
            item, level = parse_guids(parts[0]), parse_guids(parts[1])
            if len(item) != 1 or len(level) != 1:
                raise BuildError("Each threshold needs one item and one population tier.", field)
            try:
                number = int(parts[2])
            except ValueError as error:
                raise BuildError("Threshold count must be a whole number.", field) from error
            rows.append({"item": item[0], "level": level[0], "count": number})
        else:
            parts = line.split()
            if len(parts) != 3:
                raise BuildError("Use Item (GUID) | Population tier (GUID) | count.", field)
            try:
                number = int(parts[2])
            except ValueError as error:
                raise BuildError("Threshold count must be a whole number.", field) from error
            rows.append({"item": parts[0], "level": parts[1], "count": number})
    return rows


def make_fragment(fields: dict[str, str], region: str, categories: str,
                  buildings: str, content: str, thresholds: str,
                  progression_items: str = "",
                  session_additions: str = "", always_on_entry: str = "",
                  tier_goods: str = "", keep_unlocked: str = "", note: str = "") -> dict:
    rows = parse_thresholds(thresholds)
    session_guid = parse_guids(fields["Session GUID"])
    return {
        "mod_id": fields["Mod ID"], "mod_name": fields["Mod name"],
        "session_name": fields["Session name"],
        "session_guid": session_guid[0] if len(session_guid) == 1 else fields["Session GUID"],
        "guid_range": {"start": fields["GUID band start"], "end": fields["GUID band end"]},
        "region": region, "script_prefix": fields["Script prefix"],
        "categories": parse_guids(categories), "items": parse_guids(buildings),
        "session_additions": parse_guids(session_additions),
        "content_items": parse_guids(content),
        "progression_items": parse_guids(progression_items) if progression_items.strip()
        else [row["item"] for row in rows],
        "progression_thresholds": rows,
        "always_on_entry": parse_guids(always_on_entry),
        "tier_goods": parse_guids(tier_goods),
        "keep_unlocked": parse_guids(keep_unlocked),
        "placeholder": False,
        "note": note.strip(),
    }


def validation_field(message: str) -> str | None:
    aliases = {
        "mod_id": "Mod ID", "mod_name": "Mod name", "session_name": "Session name",
        "session_guid": "Session GUID", "region": "Host region", "guid_range": "GUID band start",
        "script_prefix": "Script prefix", "categories": "Categories (GUIDs)",
        "items": "Buildings (GUIDs)", "content_items": "Content items (GUIDs)",
        "progression_items": "Progression items (GUIDs)",
        "session_additions": "Session additions (GUIDs)",
        "always_on_entry": "Always on entry (GUIDs)", "tier_goods": "Tier goods (GUIDs)",
        "keep_unlocked": "Keep unlocked (GUIDs)",
        "progression_items": "Unlock thresholds (item level count, one per line)",
        "progression_thresholds": "Unlock thresholds (item level count, one per line)",
    }
    for key, label in aliases.items():
        if re.search(rf"(?:^|[.: ]){re.escape(key)}(?:\b|\[)", message):
            return label
    return None


def named_validation_message(message: str, names: dict[str, str]) -> str:
    return GUID_REFERENCE.sub(lambda match: asset_label(match.group(), names), message)


def load_example_fragment() -> dict:
    return json.loads(
        (ROOT / "configs" / "sessions" / "land_of_harvests.json").read_text(encoding="utf-8")
    )


def default_output_directory() -> Path:
    documents = Path.home() / "Documents"
    if os.name == "nt":
        return documents / "Anno 1800" / "mods"
    return documents / "Anno 1800 mods"


def default_submission_file(mod_id: str) -> Path:
    documents = Path.home() / "Documents"
    base = documents if documents.is_dir() else Path.home()
    return base / f"{mod_id or 'session_fragment'}.json"


def _stage_fragment(fragment: dict, stage: Path) -> tuple[Path, str]:
    mod_id = fragment.get("mod_id", "") if isinstance(fragment, dict) else ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", str(mod_id)):
        raise BuildError("mod_id must contain only letters, digits, and underscores.", "Mod ID")
    config = stage / "configs"
    config.mkdir()
    for name in ("registry.json", "vanilla-index.json", "vanilla_entry_defaults.json",
                 "vanilla_unlock_triggers.json", "entry-sentinels.json", "asset_names.json"):
        shutil.copy2(ROOT / "configs" / name, config / name)
    for name in ("regions", "mods"):
        shutil.copytree(ROOT / "configs" / name, config / name)
    sessions = config / "sessions"
    shutil.copytree(ROOT / "configs" / "sessions", sessions)
    (sessions / f"{mod_id}.json").write_text(
        json.dumps(fragment, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return config / "registry.json", str(mod_id)


def _validate_staged(registry_path: Path, names: dict[str, str]):
    try:
        registry = generate.load_registry_data(registry_path)
        policy = generate.build_policy(registry, source=str(registry_path))
        emission = emit.plan_emission(
            registry, policy,
            vanilla_guids=emit.load_vanilla_guids(registry_path.parent / "vanilla-index.json"),
        )
        return policy, emission
    except generate.PolicyError as error:
        message = named_validation_message(str(error), names)
        raise BuildError(message, validation_field(str(error))) from error
    except emit.EmitError as error:
        message = named_validation_message(str(error), names)
        raise BuildError(message, "GUID band start") from error


def validate_fragment(fragment: dict) -> None:
    """Validate a submission fragment without writing generated mod files."""
    names = load_asset_names()
    with tempfile.TemporaryDirectory(prefix="sbr_validate_") as temp:
        registry_path, _ = _stage_fragment(fragment, Path(temp))
        _validate_staged(registry_path, names)


def write_submission_json(fragment: dict, destination: str | Path) -> Path:
    """Validate and save only a session-fragment JSON, refusing overwrite."""
    destination = Path(destination)
    if destination.is_symlink():
        raise BuildError("Submission file must not be a symlink.", "Generate")
    if not destination.suffix:
        destination = destination.with_suffix(".json")
    if destination.suffix.lower() != ".json":
        raise BuildError("Choose a .json file for the session submission.", "Generate")
    validate_fragment(fragment)
    with destination.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(fragment, output, indent=2, ensure_ascii=False)
        output.write("\n")
    return destination


def build_project(fragment: dict, output: str | Path) -> Path:
    """Validate and write a self-contained consumer project for local testing."""
    output = Path(output)
    if output.is_symlink():
        raise BuildError("Output folder must not be a symlink.", "Generate")
    output = output.resolve()
    if output.exists():
        raise FileExistsError(f"Output folder already exists: {output}")
    mod_id = fragment.get("mod_id", "") if isinstance(fragment, dict) else ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", str(mod_id)):
        raise BuildError("mod_id must contain only letters, digits, and underscores.", "Mod ID")
    names = load_asset_names()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{mod_id}_", dir=output.parent) as temp:
        stage = Path(temp)
        registry_path, _ = _stage_fragment(fragment, stage)
        policy, emission = _validate_staged(registry_path, names)
        generated = stage / "generated"
        generated.mkdir()
        (generated / "policy.json").write_text(
            json.dumps(policy.emission_plan(), indent=2) + "\n", encoding="utf-8"
        )
        emit.write_outputs(stage / "Mod", emission.outputs)
        stage.rename(output)
    return output
