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
    "Unlock thresholds (item level count, one per line)": (
        "One row per unlock: Item (GUID) | Population tier (GUID) | count."
    ),
}
EXAMPLE_INFO = """An Enclave is a custom game session hosted inside an existing region. It keeps its own buildings and unlock progression while SBR hides the host region's construction menu.

Mod ID and Mod name identify the consumer mod. Session name and Session GUID identify your custom session asset. Host region selects the menu this session inherits.

The GUID band is an unused range owned by your own mod. SBR allocates this Enclave's apply trigger from that range; do not use SBR's reserved machinery range.

Categories and Buildings describe the entries your session adds to its menu. Content items includes every runtime asset the session owns. Write each entry as Name (GUID); unknown entries can use unnamed asset (GUID).

Each unlock threshold names an item, a population tier, and the population count required to unlock it. The item must also appear in Content items.

Validate and generate writes your session fragment, a policy report, and an installable Mod folder with XML, localized text, and Lua scripts."""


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
                  buildings: str, content: str, thresholds: str) -> dict:
    rows = parse_thresholds(thresholds)
    session_guid = parse_guids(fields["Session GUID"])
    return {
        "mod_id": fields["Mod ID"], "mod_name": fields["Mod name"],
        "session_name": fields["Session name"],
        "session_guid": session_guid[0] if len(session_guid) == 1 else fields["Session GUID"],
        "guid_range": {"start": fields["GUID band start"], "end": fields["GUID band end"]},
        "region": region, "script_prefix": fields["Script prefix"],
        "categories": parse_guids(categories), "items": parse_guids(buildings),
        "content_items": parse_guids(content),
        "progression_items": [row["item"] for row in rows],
        "progression_thresholds": rows,
    }


def validation_field(message: str) -> str | None:
    aliases = {
        "mod_id": "Mod ID", "mod_name": "Mod name", "session_name": "Session name",
        "session_guid": "Session GUID", "region": "Host region", "guid_range": "GUID band start",
        "script_prefix": "Script prefix", "categories": "Categories (GUIDs)",
        "items": "Buildings (GUIDs)", "content_items": "Content items (GUIDs)",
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


def build_project(fragment: dict, output: str | Path) -> Path:
    """Validate and write a self-contained consumer project into a new folder."""
    output = Path(output)
    if output.is_symlink():
        raise BuildError("Output folder must not be a symlink.", "Generate")
    output = output.resolve()
    mod_id = fragment.get("mod_id", "") if isinstance(fragment, dict) else ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", str(mod_id)):
        raise BuildError("mod_id must contain only letters, digits, and underscores.", "Mod ID")
    if output.exists():
        raise FileExistsError(f"Output folder already exists: {output}")
    names = load_asset_names()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{mod_id}_", dir=output.parent) as temp:
        stage = Path(temp)
        config = stage / "configs"
        config.mkdir()
        for name in ("registry.json", "vanilla-index.json", "vanilla_entry_defaults.json",
                     "vanilla_unlock_triggers.json", "entry-sentinels.json", "asset_names.json"):
            shutil.copy2(ROOT / "configs" / name, config / name)
        for name in ("regions", "mods"):
            shutil.copytree(ROOT / "configs" / name, config / name)
        sessions = config / "sessions"
        sessions.mkdir()
        (sessions / f"{mod_id}.json").write_text(
            json.dumps(fragment, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        registry_path = config / "registry.json"
        try:
            registry = generate.load_registry_data(registry_path)
            policy = generate.build_policy(registry, source=str(registry_path))
            generated = stage / "generated"
            generated.mkdir()
            (generated / "policy.json").write_text(
                json.dumps(policy.emission_plan(), indent=2) + "\n",
                encoding="utf-8",
            )
            emit.DEFAULT_UNLOCK_INDEX = config / "vanilla_unlock_triggers.json"
            emit.DEFAULT_ENTRY_DEFAULTS = config / "vanilla_entry_defaults.json"
            emission = emit.plan_emission(
                registry, policy,
                vanilla_guids=emit.load_vanilla_guids(config / "vanilla-index.json"),
            )
            emit.write_outputs(stage / "Mod", emission.outputs)
        except generate.PolicyError as error:
            message = named_validation_message(str(error), names)
            raise BuildError(message, validation_field(str(error))) from error
        except emit.EmitError as error:
            message = named_validation_message(str(error), names)
            raise BuildError(message, "GUID band start") from error
        stage.rename(output)
    return output
