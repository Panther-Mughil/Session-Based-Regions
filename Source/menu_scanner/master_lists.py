#!/usr/bin/env python3
"""Build region hide lists from a frozen menu-scanner output tree.

This consumes scanner JSON only; it never invokes the scanner or edits SBR inputs.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET


SRC = Path(__file__).resolve().parents[1]
ROOT = SRC.parents[2]
DEFAULT_SCAN = SRC / "menu_scanner_out/final_frozen_workers_a"
DEFAULT_OUT = SRC / "menu_scanner_out/master"
DEFAULT_VANILLA = ROOT / "Extracted/vanilla/data/config/export/main/asset/assets.xml"
DEFAULT_LIBRARY = ROOT / "Mod-Library"
SBR_COMPONENT = ROOT / "Projects/Session Based Regions/Mod/[Component] Streets Unified"
SBR_COLONY_CONFIG = ROOT / "Projects/Session Based Regions/Source/configs/regions/Colony01.json"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _child(node, tag: str):
    wanted = tag.casefold()
    return next((x for x in node if _local(x.tag).casefold() == wanted), None)


def _text(node, path: str) -> str:
    cur = node
    for part in path.split("/"):
        cur = _child(cur, part) if cur is not None else None
    return (cur.text or "").strip() if cur is not None else ""


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _asset_metadata(path: Path, wanted: set[str]) -> dict[str, dict[str, str]]:
    """Stream an XML file and retain metadata only for requested asset GUIDs."""
    found: dict[str, dict[str, str]] = {}
    if not path.is_file() or not wanted:
        return found
    try:
        for event, node in ET.iterparse(path, events=("end",)):
            if _local(node.tag).casefold() != "asset":
                continue
            guid = _text(node, "Values/Standard/GUID")
            if guid in wanted:
                found[guid] = {
                    "name": (_text(node, "Values/Standard/Name") or
                             _text(node, "Values/Text/LocaText/English/Text")),
                    "template": _text(node, "Template"),
                    "base_guid": _text(node, "BaseAssetGUID"),
                }
            node.clear()
    except (ET.ParseError, OSError, ValueError):
        return found
    return found


def _xml_files(unit_root: Path):
    if not unit_root.is_dir():
        return []
    # Asset files and their includes hold the authoritative metadata. Limit the
    # search to the participating unit; never walk the whole Mod-Library.
    return sorted((p for p in unit_root.rglob("*.xml") if "/.git/" not in p.as_posix()),
                  key=lambda p: p.as_posix().casefold())


def _display(region: str) -> str:
    return {"Moderate": "Old World", "Colony01": "New World", "Africa": "Enbesa"}.get(region, region)


def _source_indexes(mod_dir: Path):
    rows = {}
    sources: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    conditional: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for p in sorted(mod_dir.glob("*.json"), key=lambda x: x.name.casefold()):
        data = _read_json(p)
        rows[p.stem] = data
        unit_id = data.get("mod_id") or data.get("source_name") or p.stem
        for mode_key, mode in (("regions", "build"), ("ornament_regions", "ornament")):
            for region, change in data.get("changes", {}).get(mode_key, {}).items():
                for field in ("added", "categories_attached"):
                    for guid in change.get(field, []):
                        sources[(region, mode, str(guid))].add(str(unit_id))
        for item in data.get("conditional_changes", []):
            unit = str(item.get("unit_id") or unit_id)
            condition = item.get("condition")
            affected = {str(g) for g in item.get("affected_guids", [])}
            # Conditions are attached only to IDs also attributed to this unit
            # and region/mode by its menu delta.
            for key, unit_ids in list(sources.items()):
                if unit_ids and unit in unit_ids and key[2] in affected:
                    record = {"condition": condition, "source": unit}
                    if record not in conditional[key]:
                        conditional[key].append(record)
    return rows, sources, conditional


def _entry_paths(raw_paths, fallback, guid, names, metadata):
    paths = raw_paths or ([fallback] if fallback else [])
    result = []
    for path in paths:
        chain = list(path) + [guid]
        rendered = []
        for item in chain:
            meta = metadata.get(item, {})
            rendered.append({"GUID": str(item), "name": names.get(str(item)) or meta.get("name") or ""})
        if rendered not in result:
            result.append(rendered)
    return sorted(result, key=lambda x: tuple((n["name"].casefold(), int(n["GUID"])) for n in x))


def build(scan_out: Path, out_dir: Path, vanilla_xml: Path, mod_library: Path,
          component_dir: Path = SBR_COMPONENT, colony_config: Path = SBR_COLONY_CONFIG):
    combined = scan_out / "combined"
    roots_doc = _read_json(scan_out / "roots.json") if (scan_out / "roots.json").is_file() else {}
    build_rows = _read_json(combined / "build_regions.json")
    ornament_rows = _read_json(combined / "ornament_regions.json")
    categories_doc = _read_json(combined / "categories.json")
    base = _read_json(combined / "vanilla_base.json")
    unit_rows, unit_sources, conditional_sources = _source_indexes(scan_out / "mods")
    region_keys = sorted(set(build_rows) | set(ornament_rows) | set(categories_doc.get("menu", {})), key=str.casefold)

    # Region/mode membership in the frozen vanilla graph is the source of the
    # vanilla label; graph entries that were inserted by a unit use attribution.
    vanilla_ids: dict[tuple[str, str], set[str]] = {}
    for key, entries in base.get("entries", {}).items():
        mode, region = key.split(":", 1)
        vanilla_ids[(region, mode)] = {str(x["GUID"]) for x in entries}

    region_entries: dict[str, list[dict]] = defaultdict(list)
    needed = set()
    for region in region_keys:
        for mode, table in (("build", build_rows), ("ornament", ornament_rows)):
            for row in table.get(region, []):
                guid = str(row["GUID"])
                needed.add(guid)
                for path in row.get("category_paths", []):
                    needed.update(str(x) for x in path)
                needed.update(str(x) for x in row.get("category_path", []))

    names = {str(k): str(v) for k, v in categories_doc.get("names", {}).items() if v}
    category_ids = {str(x) for x in categories_doc.get("guids", [])}
    metadata = {}
    # Scanner-provided vanilla rows are a cheap first source.
    for entries in base.get("entries", {}).values():
        for row in entries:
            guid = str(row["GUID"])
            if guid in needed:
                metadata[guid] = {"name": row.get("name", ""), "template": row.get("template", "")}
    missing_vanilla = {g for g in needed if not metadata.get(g, {}).get("name") or not metadata.get(g, {}).get("template")}
    metadata.update(_asset_metadata(vanilla_xml, missing_vanilla))
    base_guids = {m.get("base_guid") for m in metadata.values() if m.get("base_guid")}
    if base_guids:
        metadata.update(_asset_metadata(vanilla_xml, base_guids))
    for _ in range(3):
        changed = False
        for meta in metadata.values():
            base = metadata.get(meta.get("base_guid", ""), {})
            if not meta.get("template") and base.get("template"):
                meta["template"] = base["template"]
                changed = True
            if not meta.get("name") and base.get("name"):
                meta["name"] = base["name"]
                changed = True
        if not changed:
            break

    # Resolve modded definitions from contributing units only. This is bounded
    # by the frozen scan's actual menu contributors rather than the whole library.
    unit_by_id = defaultdict(list)
    for data in unit_rows.values():
        unit_by_id[str(data.get("mod_id") or data.get("source_name") or data.get("relpath", ""))].append(data)
    unit_needed: dict[str, set[str]] = defaultdict(set)
    for region in region_keys:
        for mode, table in (("build", build_rows), ("ornament", ornament_rows)):
            for row in table.get(region, []):
                guid = str(row["GUID"])
                if metadata.get(guid, {}).get("name") and metadata.get(guid, {}).get("template"):
                    continue
                for unit_id in unit_sources.get((region, mode, guid), ()):
                    unit_needed[unit_id].add(guid)
    for unit_id, wanted in sorted(unit_needed.items()):
        remaining = {g for g in wanted if not (metadata.get(g, {}).get("name") and metadata.get(g, {}).get("template"))}
        for data in unit_by_id.get(unit_id, []):
            rel = str(data.get("relpath", ""))
            unit_root = mod_library / rel
            if not unit_root.is_dir() and roots_doc:
                for root in [roots_doc.get("library", "")] + list(roots_doc.get("live_roots", [])):
                    candidate = Path(root) / rel
                    if root and candidate.is_dir():
                        unit_root = candidate
                        break
            for xml_path in _xml_files(unit_root):
                found = _asset_metadata(xml_path, remaining)
                metadata.update(found)
                remaining.difference_update(found)
                if not remaining:
                    break
    # Mod assets commonly inherit their template from a vanilla BaseAssetGUID.
    # Resolve those references after parsing contributor XML, without guessing.
    inherited = {m.get("base_guid") for m in metadata.values() if m.get("base_guid")}
    unresolved_inherited = {g for g in inherited if not (metadata.get(g, {}).get("template") and metadata.get(g, {}).get("name"))}
    if unresolved_inherited:
        metadata.update(_asset_metadata(vanilla_xml, unresolved_inherited))
    for _ in range(3):
        changed = False
        for meta in metadata.values():
            base_meta = metadata.get(meta.get("base_guid", ""), {})
            if not meta.get("template") and base_meta.get("template"):
                meta["template"] = base_meta["template"]
                changed = True
            if not meta.get("name") and base_meta.get("name"):
                meta["name"] = base_meta["name"]
                changed = True
        if not changed:
            break

    # Explicit owner additions outside the frozen external-library scan.
    street_guid = "2001229951"
    street_xml = component_dir / "data/config/export/main/asset/assets.xml"
    street_meta = _asset_metadata(street_xml, {street_guid})
    metadata.update(street_meta)
    names[street_guid] = street_meta.get(street_guid, {}).get("name") or "Streets"

    for region in region_keys:
        for mode, table in (("build", build_rows), ("ornament", ornament_rows)):
            for row in table.get(region, []):
                guid = str(row["GUID"])
                is_category = guid in category_ids or metadata.get(guid, {}).get("template") == "ConstructionCategory"
                source_ids = sorted(unit_sources.get((region, mode, guid), ()), key=str.casefold)
                source = "vanilla" if guid in vanilla_ids.get((region, mode), set()) else source_ids
                paths = _entry_paths(row.get("category_paths", []), row.get("category_path", []),
                                     guid, names, metadata)
                region_entries[region].append({
                    "GUID": guid,
                    "name": names.get(guid) or metadata.get(guid, {}).get("name", ""),
                    "template": "ConstructionCategory" if is_category else metadata.get(guid, {}).get("template", ""),
                    "kind": "category" if is_category else "leaf",
                    "mode": mode,
                    "category_paths": paths,
                    "source": source,
                    "conditional": conditional_sources.get((region, mode, guid), []),
                    "tab": paths[0][0]["name"] if paths and paths[0] else "",
                })

    # Streets is a SBR-owned Colony01 category inserted by the component's
    # ConstructionMenu ModOp; external Mod-Library scanning intentionally omits it.
    if "Colony01" in region_keys:
        region_entries["Colony01"].append({
            "GUID": street_guid, "name": names.get(street_guid, "Streets"),
            "template": metadata.get(street_guid, {}).get("template", "ConstructionCategory"),
            "kind": "category", "mode": "build",
            "category_paths": [[{"GUID": "25000193", "name": names.get("25000193", "")},
                                {"GUID": street_guid, "name": names.get(street_guid, "Streets")}]],
            "source": ["Streets_Unified"],
            "source_detail": "Projects/Session Based Regions/Mod/[Component] Streets Unified/data/config/export/main/asset/assets.xml:37-49,139-144",
            "conditional": [], "tab": names.get("25000193", ""),
        })

    # Preserve the hand-curated old-policy extra as a clearly distinguished
    # hide-set item, even though its own template is ProductionChain.
    if colony_config.is_file() and "Colony01" in region_keys:
        config = _read_json(colony_config)
        for guid in map(str, config.get("curated", [])):
            meta = _asset_metadata(mod_library / "return-to-the-orient/data/config/export/main/asset/assets_includes/production_chains/assets_orient_oud_chain.xml", {guid})
            metadata.update(meta)
            region_entries["Colony01"].append({
                "GUID": guid, "name": meta.get(guid, {}).get("name", "orient oud chain"),
                "template": meta.get(guid, {}).get("template", "ProductionChain"),
                "kind": "leaf", "mode": "build", "category_paths": [],
                "source": ["curated"],
                "source_detail": "Projects/Session Based Regions/Source/configs/regions/Colony01.json:curated",
                "membership": "curated_hide_extra_not_in_scanned_menu_graph",
                "conditional": [], "tab": "",
            })

    out_dir.mkdir(parents=True, exist_ok=True)
    summary = ["# Master region lists", "", "Sources: frozen scanner output plus explicitly flagged SBR Streets and Colony01 curated extras.", ""]
    summary.append("| Region | Build-only hide_set | Shared build + ornament | Ornaments | Entries | Vanilla leaves | Mod leaves | Categories | Conditional | Curated extras | Contributing mods | Unnamed | Missing templates |")
    summary.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for region in region_keys:
        entries = region_entries[region]
        entries.sort(key=lambda e: (e.get("tab", "").casefold(), e.get("name", "").casefold(), int(e["GUID"]), e["mode"]))
        for entry in entries:
            entry.pop("tab", None)
        build_guids = {e["GUID"] for e in entries if e["mode"] == "build"}
        ornament_guids = {e["GUID"] for e in entries if e["mode"] == "ornament"}
        hide_set = sorted(build_guids, key=int)
        shared_guids = sorted(build_guids & ornament_guids, key=int)
        by_guid = defaultdict(list)
        for entry in entries:
            by_guid[entry["GUID"]].append(entry)
        shared = [{"GUID": guid,
                   "name": next((e["name"] for e in by_guid[guid] if e["mode"] == "build" and e["name"]),
                                next((e["name"] for e in by_guid[guid] if e["name"]), ""))}
                  for guid in shared_guids]
        contributors = sorted({s for e in entries for s in (e["source"] if isinstance(e["source"], list) else [])
                               if s not in {"curated", "Streets_Unified"}}, key=str.casefold)
        unnamed = [e for e in entries if not e.get("name")]
        missing_templates = [e for e in entries if not e.get("template")]
        categories = sum(e["kind"] == "category" for e in entries)
        mod_leaves = sum(e["kind"] == "leaf" and isinstance(e["source"], list) and e.get("membership") != "curated_hide_extra_not_in_scanned_menu_graph" for e in entries)
        vanilla_leaves = sum(e["kind"] == "leaf" and e["source"] == "vanilla" for e in entries)
        conditional_count = sum(bool(e["conditional"]) for e in entries)
        curated_count = sum(e.get("membership") == "curated_hide_extra_not_in_scanned_menu_graph" for e in entries)
        ornament_count = sum(e["mode"] == "ornament" for e in entries)
        doc = {"region": region, "display_name": _display(region),
               "counts": {"entries": len(entries), "build_hide_set": len(hide_set),
                          "shared_build_and_ornament": len(shared), "ornaments": ornament_count,
                          "vanilla_leaves": vanilla_leaves,
                          "mod_leaves": mod_leaves, "categories": categories,
                          "conditional": conditional_count, "curated_extras": curated_count,
                          "unnamed": len(unnamed), "missing_templates": len(missing_templates),
                          "contributing_mods": len(contributors)},
               "entries": entries, "hide_set": hide_set,
               "shared_build_and_ornament": shared,
               "unnamed_reasons": {e["GUID"]: ("no name in frozen vanilla metadata or contributing unit XML" if not e.get("name") else "")
                                   for e in unnamed},
               "missing_template_reasons": {e["GUID"]: "template absent from vanilla asset, or no definition/inheritance metadata was found in the contributing mod XML"
                                            for e in missing_templates}}
        (out_dir / f"{region}.json").write_text(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        summary.append(f"| {region} | {len(hide_set)} | {len(shared)} | {ornament_count} | {len(entries)} | {vanilla_leaves} | {mod_leaves} | {categories} | {conditional_count} | {curated_count} | {len(contributors)} | {len(unnamed)} | {len(missing_templates)} |")
    (out_dir / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    return region_keys


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan-out", type=Path, default=DEFAULT_SCAN)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--vanilla", type=Path, default=DEFAULT_VANILLA)
    parser.add_argument("--mod-library", type=Path, default=DEFAULT_LIBRARY)
    args = parser.parse_args(argv)
    regions = build(args.scan_out, args.out, args.vanilla, args.mod_library)
    print(json.dumps({"regions": regions, "output": str(args.out)}, indent=2))


if __name__ == "__main__":
    main()
