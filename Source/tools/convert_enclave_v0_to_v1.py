"""Convert old-format Enclave fragments (v0) to the format-1 Enclave file (v1).

Keep for one release, then archive (DESIGN.md section 9.2). The conversion is
mechanical; the script refuses a file the four unlock rules cannot express.

Usage:
  python3 tools/convert_enclave_v0_to_v1.py --names names.json \
      --out configs/enclaves_v1 configs/enclaves/*.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HOSTS = {
    "old_world": "Moderate",
    "new_world": "Colony01",
    "enbesa": "Africa",
    "arctic": "Arctic",
    "new_horizons_asia": "Mod2",
    "return_to_the_orient": "Mod3",
}
HOSTS_REV = {value: key for key, value in HOSTS.items()}
ROW_SECTIONS = ("tabs", "menu", "other")


class FormatError(Exception):
    """A file the conversion rules cannot express."""


def _rule_text(rule: object) -> str:
    if isinstance(rule, dict):
        return '{ "tier": %s, "count": %d }' % (
            json.dumps(rule["tier"]), rule["count"]
        )
    return json.dumps(rule)


def _row_text(row: dict) -> str:
    parts = ['"guid": %d' % row["guid"]]
    if row.get("name"):
        parts.append('"name": %s' % json.dumps(row["name"], ensure_ascii=False))
    parts.append('"unlock": %s' % _rule_text(row["unlock"]))
    return "{ " + ", ".join(parts) + " }"


def dumps(doc: dict) -> str:
    """One row per line, everything else plain pretty JSON."""
    out = ["{"]
    keys = list(doc)
    for i, key in enumerate(keys):
        val = doc[key]
        comma = "," if i < len(keys) - 1 else ""
        if key in ROW_SECTIONS:
            out.append('  "%s": [' % key)
            for j, row in enumerate(val):
                out.append(
                    "    " + _row_text(row) + ("," if j < len(val) - 1 else "")
                )
            out.append("  ]" + comma)
        elif key == "tiers":
            out.append('  "tiers": {')
            items = list(val.items())
            for j, (k, v) in enumerate(items):
                out.append(
                    '    %s: %d%s'
                    % (json.dumps(k), v, "," if j < len(items) - 1 else "")
                )
            out.append("  }" + comma)
        elif key == "keep_visible":
            out.append(
                '  "keep_visible": [%s]%s'
                % (", ".join(str(x) for x in val), comma)
            )
        else:
            out.append(
                '  %s: %s%s'
                % (json.dumps(key), json.dumps(val, ensure_ascii=False), comma)
            )
    out.append("}")
    return "\n".join(out) + "\n"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def convert_old(old: dict, names: dict, global_keep: set) -> dict:
    """Old session fragment (dict) -> new Enclave file (dict).

    `names` maps GUID text -> internal asset name. `global_keep` is the
    registry's `global_keep_unlocked` set; those GUIDs are not repeated in
    `keep_visible`.
    """
    cats, items = set(old["categories"]), set(old["items"])
    content = set(old["content_items"])
    always, goods = set(old["always_on_entry"]), set(old.get("tier_goods", []))
    threshold_rows = old.get("progression_thresholds", [])
    thresholds = {row["item"]: row for row in threshold_rows}
    if set(old["progression_items"]) != set(thresholds):
        raise FormatError("progression_items and thresholds differ; cannot convert")
    if not (cats | items | always | goods | set(thresholds)) <= content:
        raise FormatError("a listed GUID is outside content_items")
    levels = sorted({row["level"] for row in thresholds.values()}, key=int)
    tiers: dict[str, int] = {}
    tier_of: dict[str, str] = {}
    for level in levels:
        base = _slug(names.get(level, "")) or "tier_" + level
        name, number = base, 2
        while name in tiers:
            name, number = f"{base}_{number}", number + 1
        tiers[name] = int(level)
        tier_of[level] = name

    def rule(guid: str) -> object:
        if guid in thresholds:
            row = thresholds[guid]
            return {"tier": tier_of[row["level"]], "count": row["count"]}
        if guid in always:
            return "start"
        if guid in goods:
            return "tier_good"
        return "entry"

    def rank(guid: str) -> tuple:
        value = rule(guid)
        if value == "start":
            return (0, 0, 0, int(guid))
        if isinstance(value, dict):
            return (1, list(tiers).index(value["tier"]), value["count"], int(guid))
        return (2 if value == "entry" else 3, 0, 0, int(guid))

    def rows(guids: set) -> list[dict]:
        out = []
        for guid in sorted(guids, key=rank):
            row = {"guid": int(guid)}
            if names.get(guid):
                row["name"] = names[guid]
            row["unlock"] = rule(guid)
            out.append(row)
        return out

    new: dict = {"format_version": 1, "mod_id": old["mod_id"]}
    if old.get("mod_name"):
        new["mod_name"] = old["mod_name"]
    new["name"] = old["session_name"]
    new["session"] = int(old["session_guid"])
    new["host"] = HOSTS_REV[old["region"]]
    new["tiers"] = tiers
    new["tabs"] = rows(cats)
    new["menu"] = rows(items)
    new["other"] = rows(content - cats - items)
    extra = [
        int(guid) for guid in old.get("keep_unlocked", []) if guid not in global_keep
    ]
    if extra:
        new["keep_visible"] = extra
    return new


def _read_names(path: str | None) -> dict:
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("found"), dict):
        return data["found"]
    if isinstance(data, dict):
        return data
    raise FormatError(f"{path}: names must be a JSON object")


def _read_global_keep(path: str | None, inputs: list[Path]) -> set:
    candidate = None
    if path:
        candidate = Path(path)
    elif inputs:
        candidate = inputs[0].resolve().parent.parent / "registry.json"
    if candidate is None or not candidate.is_file():
        return set()
    data = json.loads(candidate.read_text(encoding="utf-8"))
    return {str(guid) for guid in data.get("global_keep_unlocked", [])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", help="old Enclave files or folders")
    parser.add_argument("--names", help="JSON map of GUID to asset name")
    parser.add_argument("--registry", help="registry.json for global_keep_unlocked")
    parser.add_argument(
        "--out",
        help="output folder (default: sibling enclaves_v1 folder)",
    )
    args = parser.parse_args(argv)

    inputs: list[Path] = []
    for raw in args.paths:
        path = Path(raw)
        if path.is_dir():
            inputs.extend(sorted(p for p in path.glob("*.json")))
        else:
            inputs.append(path)
    if not inputs:
        print("no Enclave files found", file=sys.stderr)
        return 2
    names = _read_names(args.names)
    global_keep = _read_global_keep(args.registry, inputs)
    if args.out:
        out_dir = Path(args.out)
    else:
        parents = {p.resolve().parent for p in inputs}
        base = next(iter(parents)) if len(parents) == 1 else inputs[0].resolve().parent
        out_dir = base.parent / (base.name + "_v1")
    out_dir.mkdir(parents=True, exist_ok=True)

    failed = False
    for path in inputs:
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            new = convert_old(old, names, global_keep)
            text = dumps(new)
        except (OSError, json.JSONDecodeError, FormatError, KeyError) as error:
            print(f"{path}: {error}", file=sys.stderr)
            failed = True
            continue
        target = out_dir / path.name
        target.write_text(text, encoding="utf-8")
        print(
            f"{path.name}: old lines {len(path.read_text(encoding='utf-8').splitlines())}, "
            f"new lines {len(text.splitlines())} -> {target}"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
