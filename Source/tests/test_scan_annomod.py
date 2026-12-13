import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scan_annomod.py"
spec = importlib.util.spec_from_file_location("scan_annomod", SCRIPT)
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)


@pytest.fixture
def thirty_mods(tmp_path):
    root = tmp_path / "library"
    root.mkdir()
    for i in range(30):
        mod = root / f"mod_{i:02d}"
        asset = mod / scan.PATCH_REL
        asset.parent.mkdir(parents=True)
        (mod / "modinfo.jsonc").write_text(
            f'{{/*comment*/"ModID":"id_{i:02d}","Version":"1.0.{i}","ModDependencies":[],}}',
            encoding="utf-8",
        )
        asset.write_text("<ModOps />", encoding="utf-8")
    return root


def test_discovers_thirty_jsonc_fixture_mods(thirty_mods):
    units, no_unit = scan.discover_units(thirty_mods)
    assert len(units) == 30
    assert not no_unit
    assert {u["mod_id"] for u in units} == {f"id_{i:02d}" for i in range(30)}


def test_exact_unit_selector_preserves_requested_order_and_rejects_unknown():
    units = [{"relpath": "a"}, {"relpath": "b"}]
    assert scan.exact_units(units, ["b", "a", "b"]) == [units[1], units[0]]
    with pytest.raises(ValueError, match="unknown unit relpath"):
        scan.exact_units(units, ["missing"])


def test_cross_mod_menu_union_composes_independent_category_and_root_edits(tmp_path):
    vanilla = {"categories": {"10": {"children": [], "name": "root"}}, "menu": {}}
    payloads = {
        "category_mod": {"status": "applied", "after_categories": {
            "10": {"children": ["11"]}, "11": {"children": ["100"]}}},
        "menu_mod": {"status": "applied", "after_menu": {
            "Moderate": {"build": ["10"], "ornament": []}}},
    }
    result = scan.cross_mod_menu_union([], payloads, vanilla, tmp_path)
    assert result["regions"]["Moderate"]["added"] == ["100"]
    assert result["regions"]["Moderate"]["categories_attached"] == ["10", "11"]


def test_conditional_scenarios_are_sorted_for_repeatable_output():
    results = [{"conditional_scenarios": [
        {"active_modids": ["z"], "active_relpaths": ["z"]},
        {"active_modids": ["a"], "active_relpaths": ["a"]}]}]
    scan.sort_conditional_scenarios(results)
    assert [x["active_modids"] for x in results[0]["conditional_scenarios"]] == [["a"], ["z"]]


def test_condition_mod_ids_finds_positive_and_negative_mod_id_conditions(tmp_path):
    (tmp_path / "assets.xml").write_text(
        '<ModOps><ModOp Condition="#CompatA"/><ModOp Condition="!#CompatB"/>'
        '<Group Condition="#CompatC"><ModOp Condition="!#CompatD"/></Group>'
        '<ModOp Condition="//Values/Standard"/><Other Condition="#not_a_modop"/></ModOps>'
    )
    assert scan.condition_mod_ids(tmp_path) == {"CompatA", "CompatB", "CompatC", "CompatD"}


def test_condition_mod_ids_stops_at_nested_mod(tmp_path):
    (tmp_path / "assets.xml").write_text('<ModOps><ModOp Condition="#ParentCompat"/></ModOps>')
    child = tmp_path / "child"
    child.mkdir()
    (child / "modinfo.json").write_text('{"ModID":"child"}')
    (child / "assets.xml").write_text('<ModOps><ModOp Condition="#ChildCompat"/></ModOps>')
    assert scan.condition_mod_ids(tmp_path) == {"ParentCompat"}


def test_loader_jsonc_comments_bom_and_trailing_comma(tmp_path):
    p = tmp_path / "modinfo.json"
    p.write_text('\ufeff{/*x*/"ModID":"a//b",// line\n"Version":"1.2.3",}', encoding="utf-8")
    data, _ = scan.read_json_lenient(p)
    assert data == {"ModID": "a//b", "Version": "1.2.3"}


def test_loader_version_skips_empty_dot_fields():
    assert scan.version_tuple("1..2") == (1, 2, 0)


def test_invalid_json_is_rejected(tmp_path):
    p = tmp_path / "modinfo.json"
    p.write_text('{"ModID":,}', encoding="utf-8")
    with pytest.raises(ValueError):
        scan.read_json_lenient(p)


@pytest.mark.parametrize("data", [b'{"x":NaN}', b'{"x":"\xff"}'])
def test_jsonc_parser_rejects_non_json_constants_and_invalid_utf8(tmp_path, data):
    p = tmp_path / "modinfo.json"
    p.write_bytes(data)
    with pytest.raises(ValueError):
        scan.read_json_lenient(p)


def test_manual_mod_without_metadata_is_discovered(tmp_path):
    mod = tmp_path / "NoMetadata"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    asset.write_text("<ModOps />")
    units, no_unit = scan.discover_units(tmp_path)
    assert units[0]["mod_id"] == "NoMetadata"
    assert units[0]["no_modinfo"]
    assert no_unit == []


def test_nested_manual_mod_without_metadata_is_discovered(tmp_path):
    mod = tmp_path / "collection" / "manual_mod"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    asset.write_text("<ModOps />")
    units, no_unit = scan.discover_units(tmp_path)
    assert [(u["relpath"], u["mod_id"]) for u in units] == [("collection/manual_mod", "manual_mod")]
    assert no_unit == []


def test_manual_mod_with_capitalized_data_is_discovered(tmp_path):
    mod = tmp_path / "manual_mod"
    asset = mod / "Data" / Path(scan.PATCH_REL).relative_to("data")
    asset.parent.mkdir(parents=True)
    asset.write_text("<ModOps />")
    units, no_unit = scan.discover_units(tmp_path)
    assert units[0]["patch"].startswith("Data/")
    assert no_unit == []


def test_case_correct_context_repairs_nested_include_spelling(tmp_path):
    mod = tmp_path / "case_mod"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    (mod / "modinfo.json").write_text('{"ModID":"case_mod"}')
    (asset.parent / "assets.xml").write_text('<ModOps><Include File="assets_includes/REWARDS/Pool.XML" /></ModOps>')
    include = asset.parent / "assets_includes" / "Rewards" / "pool.xml"
    include.parent.mkdir(parents=True)
    include.write_text("<ModOps />")
    unit = {"relpath": "case_mod", "dir": str(mod), "mod_id": "case_mod", "version": "1"}
    context = scan.case_correct_context(unit, tmp_path / "cache")
    staged = scan.ET.parse(context / scan.PATCH_REL).getroot().find("Include")
    assert staged.get("File") == "assets_includes/Rewards/pool.xml"
    assert scan.case_resolve(context, (context / scan.PATCH_REL).parent, staged.get("File")) == context / include.relative_to(mod)


def test_staging_context_path_does_not_depend_on_interpretation_key(tmp_path):
    mod = tmp_path / "mod"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    asset.write_text("<ModOps />")
    unit = {"relpath": "mod", "dir": str(mod), "mod_id": "mod", "version": "1",
            "key": "schema17", "own_content_hash": "content-sha"}
    first = scan.case_correct_context(unit, tmp_path / "cache")
    unit["key"] = "schema18"
    second = scan.case_correct_context(unit, tmp_path / "cache")
    assert second == first


def test_case_correct_context_removes_missing_include_and_records_it(tmp_path):
    mod = tmp_path / "mod"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    asset.write_text('<ModOps><Include File="missing.include.xml" /></ModOps>')
    context = scan.case_correct_context({"dir": str(mod), "relpath": "mod", "mod_id": "mod", "version": "0"}, tmp_path / "cache")
    assert scan.ET.parse(context / scan.PATCH_REL).getroot().find("Include") is None
    assert json.loads((context / "_scan_case_report.json").read_text())["missing_includes"] == [
        {"file": scan.PATCH_REL, "include": "missing.include.xml"}]


def test_manual_dependency_context_supplies_folder_modid(tmp_path):
    mod = tmp_path / "manual"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    asset.write_text("<ModOps />")
    unit = {"dir": str(mod), "relpath": "manual", "mod_id": "manual", "version": "0", "no_modinfo": True}
    context = scan.unit_context(unit, tmp_path / "cache")
    assert json.loads((context / "modinfo.json").read_text())["ModID"] == "manual"
    assert (context / scan.PATCH_REL).read_text() == "<ModOps />"


def test_folder_without_metadata_or_standard_asset_is_reported(tmp_path):
    (tmp_path / "catalogue").mkdir()
    units, no_unit = scan.discover_units(tmp_path)
    assert units == []
    assert no_unit == ["catalogue"]


def test_leading_dash_folder_is_disabled(tmp_path):
    mod = tmp_path / "-mod"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    (mod / "modinfo.json").write_text('{"ModID":"dash_mod"}')
    asset.write_text("<ModOps />")
    units, no_unit = scan.discover_units(tmp_path)
    assert units == []
    assert no_unit == []


def test_nested_leading_dash_asset_candidate_is_scanned_conservatively(tmp_path):
    mod = tmp_path / "collection" / "-nested"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    asset.write_text("<ModOps />")
    units, no_unit = scan.discover_units(tmp_path)
    assert [u["relpath"] for u in units] == ["collection/-nested"]
    assert no_unit == []


def test_no_unit_inventory_distinguishes_non_game_asset_layout(tmp_path):
    bad = tmp_path / "bad"
    (bad / "config/export/main/asset").mkdir(parents=True)
    (bad / "config/export/main/asset/assets.xml").write_text("<ModOps />")
    empty = tmp_path / "empty"
    empty.mkdir()
    rows = scan.no_unit_inventory(tmp_path, ["bad", "empty"])
    assert rows[0]["outcome"] == "missing_modinfo_and_game_data_path"
    assert rows[1]["outcome"] == "no_asset_xml"


def test_no_unit_inventory_keeps_nested_dash_assets_visible(tmp_path):
    disabled = tmp_path / "collection" / "-inactive" / scan.PATCH_REL
    disabled.parent.mkdir(parents=True)
    disabled.write_text("<ModOps />")
    row = scan.no_unit_inventory(tmp_path, ["collection"])[0]
    assert row["asset_xml"] == ["-inactive/data/config/export/main/asset/assets.xml"]
    assert row["outcome"] == "review_required"


def test_data_file_is_not_mistaken_for_assets_path(tmp_path):
    mod = tmp_path / "mod"
    mod.mkdir()
    (mod / "data").write_bytes(b"not a directory")
    assert scan.find_patch(mod) is None


def test_long_relpaths_never_collide_in_cache(tmp_path):
    cache = tmp_path / "cache"
    a = {"slug": "x" * 120, "relpath": "x" * 120 + "/a"}
    b = {"slug": "x" * 120, "relpath": "x" * 120 + "/b"}
    assert scan.cache_path(cache, a) != scan.cache_path(cache, b)


def test_cached_annomod_identity_does_not_spawn_process(tmp_path, monkeypatch):
    identity_path = scan.DEFAULT_CACHE / "_annomod_identity.json"
    if not identity_path.is_file():
        pytest.skip("annomod identity cache is absent; this test does not create it")
    identity = json.loads(identity_path.read_text())
    (tmp_path / "_annomod_identity.json").write_text(json.dumps(identity))
    monkeypatch.setattr(scan.subprocess, "run", lambda *a, **k: pytest.fail("annomod process started"))
    assert scan.annomod_identity(scan.DEFAULT_ANNOMOD, tmp_path)["version"].startswith("annomod 3.3.0")


def test_category_expansion_for_added_removed_and_moved():
    before = {"10": ["100", "101"], "11": ["102"]}
    after = {"10": ["100"], "11": ["101", "103"]}
    b = scan.leaves_by_region(before, {"Moderate": {"build": ["10", "11"]}}, "build")["Moderate"]["leaves"]
    a = scan.leaves_by_region(after, {"Moderate": {"build": ["10", "11"]}}, "build")["Moderate"]["leaves"]
    assert set(a) - set(b) == {"103"}
    assert set(b) - set(a) == {"102"}
    assert a["101"] != b["101"]


def test_nested_category_added_under_existing_category_reaches_new_leaf():
    cats = {"10": ["11"], "11": ["12"], "12": ["100"]}
    result = scan.leaves_by_region(cats, {"Moderate": {"build": ["10"], "ornament": []}}, "build")
    assert result["Moderate"]["leaves"] == {"100": {"12"}}
    assert result["Moderate"]["categories"] == {"10", "11", "12"}


def test_whole_building_list_replacement_updates_leaf_set():
    unit = {"mod_id": "fixture", "version": "1", "name": "fixture", "relpath": "fixture",
            "dir": "/fixture", "chain": [], "missing": [], "ambiguous_dependencies": [],
            "modinfo_lenient": False, "key": "k"}
    vanilla = {"categories": {"10": {"children": ["100", "101"], "name": "cat"}},
               "menu": {"Moderate": {"build": ["10"], "ornament": []}}}
    payload = {"status": "applied", "after_categories": {"10": {"children": ["100", "102"], "name": "cat"}},
               "after_menu": None}
    result = scan.phase2(unit, payload, vanilla, {})
    assert result["regions"]["Moderate"]["added"] == ["102"]
    assert result["regions"]["Moderate"]["removed"] == ["101"]


def test_whole_construction_menu_replacement_adds_new_region_leaf():
    unit = {"mod_id": "fixture", "version": "1", "name": "fixture", "relpath": "fixture",
            "dir": "/fixture", "chain": [], "missing": [], "ambiguous_dependencies": [],
            "modinfo_lenient": False, "key": "k"}
    vanilla = {"categories": {"10": {"children": ["100"], "name": "old"}},
               "menu": {"Moderate": {"build": ["10"], "ornament": []}}}
    payload = {"status": "applied", "after_categories": {}, "after_menu": {
        "Moderate": {"build": [], "ornament": []}, "Mod3": {"build": ["10"], "ornament": []}}}
    result = scan.phase2(unit, payload, vanilla, {})
    assert result["regions"]["Mod3"]["added"] == ["100"]
    assert result["regions"]["Moderate"]["removed"] == ["100"]


def test_parse_menu_keeps_new_region_keys():
    block = '<Values><ConstructionMenu><RegionMenu><Mod3><BuildingMode><Category>10</Category></BuildingMode></Mod3></RegionMenu></ConstructionMenu></Values>'
    assert scan.parse_menu(block) == {"Mod3": {"build": ["10"], "ornament": []}}


@pytest.mark.parametrize("region", ["Moderate", "Colony01", "Arctic", "Africa", "Mod2", "Mod3"])
def test_known_region_keys_expand_build_and_ornament_categories(region):
    block = (f'<Values><ConstructionMenu><RegionMenu><{region}>'
             '<BuildingMode><Category>10</Category></BuildingMode>'
             '<OrnamentsMode><Category>11</Category></OrnamentsMode>'
             f'</{region}></RegionMenu></ConstructionMenu></Values>')
    cats = {"10": ["100"], "11": ["200"]}
    menu = scan.parse_menu(block)
    assert scan.leaves_by_region(cats, menu, "build")[region]["leaves"] == {"100": {"10"}}
    assert scan.leaves_by_region(cats, menu, "ornament")[region]["leaves"] == {"200": {"11"}}


@pytest.mark.parametrize("n", range(16))
def test_fixture_mod_leaf_expected_output(n):
    guid = str(9000 + n)
    cats = {"10": [guid]}
    menu = {f"Region{n}": {"build": ["10"], "ornament": []}}
    result = scan.leaves_by_region(cats, menu, "build")
    assert sorted(result) == [f"Region{n}"]
    assert list(result[f"Region{n}"]["leaves"]) == [guid]


def test_nested_modinfo_is_discovered_as_separate_unit(tmp_path):
    root = tmp_path / "pack"
    child = root / "nested"
    for folder, mid in ((root, "pack"), (child, "nested")):
        p = folder / scan.PATCH_REL
        p.parent.mkdir(parents=True)
        p.write_text("<ModOps />")
        (folder / "modinfo.json").write_text(json.dumps({"ModID": mid, "Version": "1.0.0"}))
    units, _ = scan.discover_units(tmp_path)
    assert {u["relpath"] for u in units} == {"pack", "pack/nested"}


def test_include_fixture_is_referenced_from_main_patch(tmp_path):
    main = tmp_path / "assets.xml"
    include = tmp_path / "menu.include.xml"
    main.write_text('<ModOps><Include File="menu.include.xml" /></ModOps>')
    include.write_text("<ModOps><ModOp GUID=\"1\" Add=\"Values\" /></ModOps>")
    root = scan.ET.parse(main).getroot()
    assert root.find("Include").attrib["File"] == include.name
    assert include.is_file()


def test_standalone_asset_patches_are_aggregated_in_loader_path_order(tmp_path):
    root = tmp_path / "mod"
    asset = root / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    (root / "modinfo.json").write_text('{"ModID":"fixture"}')
    asset.write_text("<ModOps />")
    extra = asset.parent / "assets - extra.xml"
    extra.write_text("<ModOps />")
    unit = {"relpath": "mod", "dir": str(root), "mod_id": "fixture", "version": "1"}
    roots = scan.menu_patch_roots(root)
    context = scan.aggregate_patch_context(unit, tmp_path / "cache")
    wrapper = (context / scan.PATCH_REL).read_text()
    assert [p.name for p in roots] == ["assets - extra.xml", "assets.xml"]
    assert wrapper.index('File="assets - extra.xml"') < wrapper.index('File="_scan_original_assets.xml"')


def test_missing_assets_xml_discovers_and_aggregates_loader_asset_roots(tmp_path):
    root = tmp_path / "mod"
    asset_dir = root / Path(scan.PATCH_REL).parent
    asset_dir.mkdir(parents=True)
    (root / "modinfo.json").write_text('{"ModID":"fixture"}')
    (asset_dir / "custom.xml").write_text("<Assets />")
    (asset_dir / "extra.xml").write_text("<AssetList />")
    assert scan.find_patch(root) == str((asset_dir / "custom.xml").relative_to(root))
    unit = {"relpath": "mod", "dir": str(root), "mod_id": "fixture", "version": "1"}
    context = scan.unit_context(unit, tmp_path / "cache")
    wrapper = scan.ET.parse(context / scan.PATCH_REL).getroot()
    assert [node.get("File") for node in wrapper.findall("Include")] == ["custom.xml", "extra.xml"]


def test_exporter_writes_generator_schema(tmp_path):
    mod = tmp_path / "mod-name"
    asset = mod / scan.PATCH_REL
    asset.parent.mkdir(parents=True)
    asset.write_text('<ModOps><Include File="menu.include.xml" /></ModOps>')
    sidecar = asset.parent / "menu.include.xml"
    sidecar.write_text("<ModOps><Building>123</Building></ModOps>")
    result = [{"status": "applied", "mod_id": "mod-name", "version": "1.2.3", "path": str(mod),
               "regions": {"Mod3": {"added": ["123"], "removed": [], "moved": []}}}]
    scan.export_configs_mods(result, tmp_path)
    data = json.loads((tmp_path / "configs_mods" / "mod_name.json").read_text())
    assert data["regions"] == {"Mod3": ["123"]}
    assert data["provenance"]["123"] == str(sidecar.resolve())


def test_exporter_deduplicates_items_in_same_region(tmp_path):
    rows = [
        {"status": "applied", "mod_id": name, "version": "1", "path": str(tmp_path / name),
         "regions": {"Africa": {"added": ["123", unique]}}}
        for name, unique in (("first", "124"), ("second", "125"))
    ]
    scan.export_configs_mods(rows, tmp_path)
    first = json.loads((tmp_path / "configs_mods/first.json").read_text())
    second = json.loads((tmp_path / "configs_mods/second.json").read_text())
    assert first["regions"]["Africa"] == ["123", "124"]
    assert second["regions"]["Africa"] == ["125"]


def test_exporter_keeps_attached_categories(tmp_path):
    row = {"status": "applied", "mod_id": "m", "version": "1", "path": str(tmp_path / "m"),
           "regions": {"Africa": {"added": ["123"], "categories_attached": ["456"]}}}
    scan.export_configs_mods([row], tmp_path)
    data = json.loads((tmp_path / "configs_mods/m.json").read_text())
    assert data["regions"]["Africa"] == ["123", "456"]


def test_combined_export_preserves_old_and_categories_with_provenance(tmp_path):
    old = [{"mod_id": "old", "regions": {"Africa": ["1", "2"]}, "provenance": {"1": "old.xml", "2": "old.xml"}}]
    new = [{"status": "applied", "path": "/mods/new", "regions": {"Africa": {"added": ["2", "3"], "categories_attached": ["4"]}}}]
    counts = scan.export_combined(old, new, tmp_path)
    data = json.loads((tmp_path / "configs_mods_combined/combined_scan.json").read_text())
    assert data["regions"]["Africa"] == ["1", "2", "3", "4"]
    assert counts == {"both": 1, "old_only": 1, "new_only": 2}
    assert json.loads(data["provenance"]["2"])["Africa"]["classification"] == "both"
    assert json.loads((tmp_path / "combined_drops.json").read_text())["drops"] == []


def test_old_only_classifier_excludes_vanilla_and_curated_items(tmp_path, monkeypatch):
    library = tmp_path / "library"
    mod = library / "mod"
    mod.mkdir(parents=True)
    old = tmp_path / "old.json"
    old.write_text(json.dumps({
        "regions": {"R": {"menu_items": ["101", "102", "900", "200"], "from_preset": ["102"]}},
        "details": [{"owner_kind": "region", "owner": "R", "guid": guid,
                     "source_file": str(mod / "data.xml")} for guid in ("900", "200")],
    }))
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.setattr(scan, "DEFAULT_CACHE", cache)
    scan.write_json(cache / "_vanilla_menu_graph.json", {
        "categories": {"100": {"children": ["101"], "name": "base"}},
        "menu": {"R": {"build": ["100"], "ornament": []}},
    })
    unit = {"relpath": "mod", "slug": "mod"}
    scan.write_json(scan.cache_path(cache, unit), {"chain": [], "status": "applied",
        "after_categories": {"100": {"children": ["101", "200"]}, "900": {"children": []}}})
    result = {"relpath": "mod", "status": "applied", "mod_id": "mod", "regions": {}}
    out = tmp_path / "classified.json"
    report = scan.classify_old_only(old, [result], library, out)
    assert report["old_only_total"] == 2
    assert report["counts"]["d_not_build_leaf"] == 1
    assert report["counts"]["c_scanner_miss"] == 1
    assert report["unexplained"] == 0


def test_dependency_copy_uses_highest_loader_version(tmp_path):
    units = [
        {"relpath": "root", "top_folder": "root", "mod_id": "root", "version": "1", "deps": ["shared"], "modinfo_error": None},
        {"relpath": "root/shared", "top_folder": "root", "mod_id": "shared", "version": "1.0.0", "deps": [], "modinfo_error": None},
        {"relpath": "other/shared", "top_folder": "other", "mod_id": "shared", "version": "2.0.0", "deps": [], "modinfo_error": None},
    ]
    scan.resolve_dependencies(units)
    assert units[0]["active_after"][0]["relpath"] == "other/shared"
    assert units[0]["ambiguous_dependencies"] == ["shared"]


def test_loader_cycle_is_ordered_not_skipped():
    units = [
        {"relpath": "a", "top_folder": "a", "mod_id": "a", "version": "1", "deps": ["b"], "modinfo_error": None},
        {"relpath": "b", "top_folder": "b", "mod_id": "b", "version": "1", "deps": ["a"], "modinfo_error": None},
    ]
    scan.resolve_dependencies(units)
    assert [u["relpath"] for u in units[0]["active_after"]] == ["b"]
    assert not units[0]["cycle"]


def test_required_chain_does_not_imply_order_and_star_is_not_a_mod(tmp_path):
    units = [
        {"relpath": "a", "top_folder": "a", "mod_id": "a", "version": "1", "deps": ["b", "*"], "modinfo_error": None},
        {"relpath": "b", "top_folder": "b", "mod_id": "b", "version": "1", "deps": ["c"], "modinfo_error": None},
        {"relpath": "c", "top_folder": "c", "mod_id": "c", "version": "1", "deps": [], "modinfo_error": None},
    ]
    scan.resolve_dependencies(units)
    assert [u["mod_id"] for u in units[0]["active_after"]] == ["b", "c"]
    assert units[0]["missing"] == []


def test_load_after_orders_active_dependencies():
    units = [
        {"relpath": "a", "mod_id": "a", "version": "1", "deps": ["b", "c"], "modinfo_error": None},
        {"relpath": "b", "mod_id": "b", "version": "1", "deps": [], "load_after": ["c"], "modinfo_error": None},
        {"relpath": "c", "mod_id": "c", "version": "1", "deps": [], "modinfo_error": None},
    ]
    scan.resolve_dependencies(units)
    assert [u["mod_id"] for u in units[0]["chain"]] == ["c", "b"]


def test_equal_version_dependency_tie_is_stable_by_relpath():
    units = [
        {"relpath": "target", "mod_id": "target", "version": "1", "deps": ["shared"], "modinfo_error": None},
        {"relpath": "z", "mod_id": "shared", "version": "1", "deps": [], "modinfo_error": None},
        {"relpath": "a", "mod_id": "shared", "version": "1", "deps": [], "modinfo_error": None},
    ]
    scan.resolve_dependencies(units)
    active = units[0]["chain"] + units[0]["active_after"]
    assert [u["relpath"] for u in active] == ["z"]


def test_load_after_cycle_and_late_phase():
    units = [
        {"relpath": "target", "mod_id": "target", "version": "1", "deps": ["a", "b", "late"], "modinfo_error": None},
        {"relpath": "a", "mod_id": "a", "version": "1", "deps": [], "load_after": ["b"], "modinfo_error": None},
        {"relpath": "b", "mod_id": "b", "version": "1", "deps": [], "load_after": ["a"], "modinfo_error": None},
        {"relpath": "late", "mod_id": "late", "version": "1", "deps": [], "load_after": ["*"], "modinfo_error": None},
    ]
    scan.resolve_dependencies(units)
    assert units[0]["load_order_cycle"]
    assert [x["mod_id"] for x in units[0]["chain"]] == ["b", "a"]
    assert [x["mod_id"] for x in units[0]["active_after"]] == ["late"]


def test_deprecated_dependency_is_not_in_active_set():
    units = [
        {"relpath": "target", "mod_id": "target", "version": "1", "deps": ["old", "new"], "modinfo_error": None},
        {"relpath": "old", "mod_id": "old", "version": "1", "deps": [], "modinfo_error": None},
        {"relpath": "new", "mod_id": "new", "version": "1", "deps": [], "deprecates": ["old"], "modinfo_error": None},
    ]
    scan.resolve_dependencies(units)
    assert [x["mod_id"] for x in units[0]["chain"] + units[0]["active_after"]] == ["new"]


@pytest.mark.parametrize("condition, expected", [("true()", True), ("false()", False)])
def test_condition_fixture_expected_leaf(condition, expected):
    # Hand expectation: true contributes the leaf; false leaves the baseline unchanged.
    before = {"10": []}
    after = {"10": ["100"]} if expected else before
    menu = {"Moderate": {"build": ["10"], "ornament": []}}
    b = scan.leaves_by_region(before, menu, "build")["Moderate"]["leaves"]
    a = scan.leaves_by_region(after, menu, "build")["Moderate"]["leaves"]
    assert ("100" in a) is expected


def test_missing_dependency_is_a_warning_not_a_loader_skip(tmp_path, monkeypatch):
    unit_dir = tmp_path / "mod"
    patch = unit_dir / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text("<ModOps />")
    unit = {"key": "k", "relpath": "mod", "mod_id": "mod", "version": "1", "chain": [],
            "modinfo_error": None, "cycle": False, "missing": ["not-installed"],
            "patch": scan.PATCH_REL, "dir": str(unit_dir)}
    monkeypatch.setattr(scan.subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(args, 0, "ok\n##annodiff####annodiff##", ""))
    assert scan.run_unit(unit, "annomod", "vanilla", 10)["status"] == "applied"


@pytest.mark.parametrize("unit, expected", [
    ({"modinfo_error": "bad json", "cycle": False, "missing": [], "patch": None}, "skipped_no_assets_xml"),
    ({"modinfo_error": None, "cycle": False, "missing": [], "patch": None}, "skipped_no_assets_xml"),
])
def test_preflight_skip_statuses(unit, expected, tmp_path):
    base = {"key": "k", "relpath": "x", "mod_id": "x", "version": "1", "chain": [], "dir": str(tmp_path)}
    assert scan.run_unit({**base, **unit}, "unused", "unused", 1)["status"] == expected


def test_invalid_modinfo_assets_are_scanned_with_staged_folder_identity(tmp_path, monkeypatch):
    mod = tmp_path / "broken_metadata"
    patch = mod / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    (mod / "modinfo.json").write_text('{"ModID": }')
    patch.write_text("<ModOps />")
    unit = {"key": "k", "relpath": "broken_metadata", "mod_id": "broken_metadata", "version": "0",
            "chain": [], "modinfo_error": "bad json", "patch": scan.PATCH_REL, "dir": str(mod)}
    after = '<Asset>\n<Template>ConstructionCategory</Template>\n<Values><Standard><GUID>99</GUID></Standard><ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values>\n</Asset>'
    monkeypatch.setattr(scan.subprocess, "run", lambda args, **kw:
                        subprocess.CompletedProcess(args, 0, "ok\n##annodiff##" + after + "\n##annodiff##", ""))
    result = scan.run_unit(unit, "annomod", "vanilla", 10, tmp_path / "cache")
    assert result["status"] == "applied"
    assert result["metadata_fallback"]["mod_id"] == "broken_metadata"
    staged = scan.unit_context(unit, tmp_path / "cache")
    assert json.loads((staged / "modinfo.json").read_text())["ModID"] == "broken_metadata"
    assert (mod / "modinfo.json").read_text() == '{"ModID": }'


def test_phase1_uses_nice_and_parses_annomod_result(tmp_path, monkeypatch):
    unit_dir = tmp_path / "mod"
    patch = unit_dir / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text("<ModOps />")
    unit = {"key": "k", "relpath": "mod", "mod_id": "mod", "version": "1", "chain": [],
            "modinfo_error": None, "cycle": False, "missing": [], "patch": scan.PATCH_REL, "dir": str(unit_dir)}
    after = '<Asset>\n<Template>ConstructionCategory</Template>\n<Values><Standard><GUID>99</GUID></Standard><ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values>\n</Asset>'
    called = {}
    def fake_run(args, **kw):
        called["args"] = args
        warning = '[2026-01-01 12:00:00] [warning] No matching node for Path "/Values/ConstructionMenu/RegionMenu/Mod2"'
        return subprocess.CompletedProcess(args, 0, warning + "\nok\n##annodiff##" + after + "\n##annodiff##", "")
    monkeypatch.setattr(scan.subprocess, "run", fake_run)
    compat = {"relpath": "compat", "dir": str(tmp_path / "compat"), "mod_id": "Compat", "version": "1",
              "chain": [], "active_after": [], "patch": None}
    (tmp_path / "compat").mkdir()
    (tmp_path / "compat" / "modinfo.json").write_text('{"ModID":"Compat"}')
    result = scan.run_unit(unit, "annomod", "vanilla", 10, tmp_path / "cache", [compat])
    assert result["after_categories"]["99"]["children"] == ["100"]
    assert result["unmatched"] == 1
    assert "ConstructionMenu/RegionMenu/Mod2" in result["unmatched_ops"][0]
    compat_context = scan.unit_context(compat, tmp_path / "cache")
    assert ["-m", str(compat_context)] == called["args"][-2:]


@pytest.mark.parametrize("message, expected", [
    ("Failed to parse: Start-end tags mismatch", "skipped_invalid_xml"),
])
def test_loader_rejections_get_final_failure_status(tmp_path, monkeypatch, message, expected):
    unit_dir = tmp_path / "mod"
    patch = unit_dir / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text("<ModOps />")
    unit = {"key": "k", "relpath": "mod", "mod_id": "mod", "version": "1", "chain": [],
            "modinfo_error": None, "cycle": False, "missing": [], "patch": scan.PATCH_REL, "dir": str(unit_dir)}
    monkeypatch.setattr(scan.subprocess, "run", lambda args, **kw:
                        subprocess.CompletedProcess(args, 1, f"[error] annomod: {message}", ""))
    assert scan.run_unit(unit, "annomod", "vanilla", 10)["status"] == expected


@pytest.mark.parametrize("diagnostic", [
    'Type="add" with Path="//Assets" adds content to every Assets node',
    'ModOp Path "//Assets" selected 68433 nodes; refusing to modify more than 5000 targets',
])
def test_loader_rejected_operation_is_reported_without_discarding_other_diff(tmp_path, monkeypatch, diagnostic):
    unit_dir = tmp_path / "mod"
    patch = unit_dir / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text("<ModOps />")
    unit = {"key": "k", "relpath": "mod", "mod_id": "mod", "version": "1", "chain": [],
            "modinfo_error": None, "missing": [], "patch": scan.PATCH_REL, "dir": str(unit_dir)}
    after = '<Asset>\n<Template>ConstructionCategory</Template>\n<Values><Standard><GUID>99</GUID></Standard><ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values>\n</Asset>'
    log = f"[2026-01-01 00:00:00] [error] annomod: {diagnostic}"
    monkeypatch.setattr(scan.subprocess, "run", lambda args, **kw:
                        subprocess.CompletedProcess(args, 0, log + "\n##annodiff##" + after + "\n##annodiff##", ""))
    result = scan.run_unit(unit, "annomod", "vanilla", 10)
    assert result["status"] == "applied"
    assert result["loader_diagnostics"] == [f"[error] annomod: {diagnostic}"]
    assert result["after_categories"]["99"]["children"] == ["100"]


def test_annomod_conditions_and_include_integration(tmp_path):
    patch = tmp_path / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text('<ModOps><Include File="menu.include.xml" /></ModOps>')
    (patch.parent / "Menu.include.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="25000192" Path="/Values/ConstructionCategory/BuildingList" Condition="//Values/ConstructionCategory/BuildingList"><Item><Building>9999990001</Building></Item></ModOp>'
        '<ModOp Type="add" GUID="25000192" Path="/Values/ConstructionCategory/BuildingList" Condition="//NeverExists"><Item><Building>9999990002</Building></Item></ModOp>'
        '<ModOp Type="add" GUID="25000192" Path="/Values/ConstructionCategory/BuildingList" Condition="#CompatFixture"><Item><Building>9999990003</Building></Item></ModOp></ModOps>'
    )
    unit = {"key": "integration", "relpath": "include_condition", "mod_id": "include_condition", "version": "1",
            "chain": [], "modinfo_error": None, "cycle": False, "missing": [], "patch": scan.PATCH_REL,
            "dir": str(tmp_path)}
    compat_dir = tmp_path / "compat"
    compat_patch = compat_dir / scan.PATCH_REL
    compat_patch.parent.mkdir(parents=True)
    (compat_dir / "modinfo.json").write_text('{"ModID":"CompatFixture"}')
    compat_patch.write_text('<ModOps><ModOp Type="add" GUID="25000192" Path="/Values/ConstructionCategory/BuildingList"><Item><Building>9999990004</Building></Item></ModOp></ModOps>')
    compat = {"key": "compat", "relpath": "compat", "mod_id": "CompatFixture", "version": "1", "chain": [],
              "active_after": [], "patch": scan.PATCH_REL, "dir": str(compat_dir)}
    result = scan.run_unit(unit, str(scan.DEFAULT_ANNOMOD), str(scan.DEFAULT_VANILLA), 60,
                           tmp_path / "cache", [compat])
    assert result["status"] in ("applied", "applied_unmatched"), result.get("detail")
    children = result["after_categories"]["25000192"]["children"]
    assert "9999990001" in children
    assert "9999990002" not in children
    assert "9999990003" in children
    assert "9999990004" in children


def test_metadata_free_later_dependency_is_active_for_modid_condition(tmp_path):
    mod = tmp_path / "main"
    patch = mod / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    (mod / "modinfo.json").write_text('{"ModID":"main"}')
    patch.write_text('<ModOps><ModOp Type="add" GUID="25000192" Path="/Values/ConstructionCategory/BuildingList" Condition="#manual"><Item><Building>9999990003</Building></Item></ModOp></ModOps>')
    dependency = tmp_path / "manual"
    dependency.mkdir()
    dep = {"dir": str(dependency), "relpath": "manual", "mod_id": "manual", "version": "0", "no_modinfo": True}
    unit = {"key": "integration", "relpath": "main", "mod_id": "main", "version": "1", "chain": [],
            "active_after": [dep], "modinfo_error": None, "missing": [], "patch": scan.PATCH_REL, "dir": str(mod)}
    result = scan.run_unit(unit, str(scan.DEFAULT_ANNOMOD), str(scan.DEFAULT_VANILLA), 60, tmp_path / "cache")
    assert result["status"] in ("applied", "applied_unmatched"), result.get("detail")
    assert "9999990003" in result["after_categories"]["25000192"]["children"]


def test_condition_scenarios_isolate_each_compatible_modid():
    a = {"mod_id": "A", "relpath": "a"}
    b = {"mod_id": "B", "relpath": "b"}
    unit = {"condition_units": [a, b]}
    assert scan.condition_scenarios(unit) == [
        {"unit": unit, "compat": a, "active_units": [a]},
        {"unit": unit, "compat": b, "active_units": [b]},
    ]


def test_menu_target_provider_index_finds_external_category_and_leaf(tmp_path):
    source = tmp_path / "source"
    patch = source / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text(
        "<ModOps><ModOp Type='add' Path=\"//Asset[Values/Standard/GUID='500']/Values/ConstructionCategory/BuildingList/Item[Building='900']\"><Building>901</Building></ModOp><ModOp Type='add' GUID='501' Path='/Values/ConstructionCategory/BuildingList/'><Building>902</Building></ModOp></ModOps>",
        encoding="utf-8",
    )
    provider = tmp_path / "provider"
    provider_patch = provider / scan.PATCH_REL
    provider_patch.parent.mkdir(parents=True)
    provider_patch.write_text(
        "<Assets><Asset><Values><Standard><GUID>500</GUID></Standard><ConstructionCategory><BuildingList><Item><Building>900</Building></Item></BuildingList></ConstructionCategory></Values></Asset></Assets>",
        encoding="utf-8",
    )
    units = [{"relpath": "source", "dir": str(source)}, {"relpath": "provider", "dir": str(provider)}]
    providers, refs = scan.menu_target_provider_index(units)
    assert providers["500"] == {"provider"}
    assert providers["900"] == {"provider"}
    assert refs["source"] == {"categories": {"500", "501"}, "buildings": {"900"}}


def test_conditional_phase1_dispatches_scenario_source_unit(monkeypatch, tmp_path):
    source = {"relpath": "source-unit"}
    active = [{"relpath": "compat-unit"}]
    scenario = {"unit": source, "active_units": active}
    seen = {}

    def fake_phase1(unit, binary, vanilla, cache_dir, timeout, use_cache, vanilla_id, annomod_id,
                    condition_units):
        seen.update(unit=unit, condition_units=condition_units)
        return {"status": "applied"}

    monkeypatch.setattr(scan, "phase1", fake_phase1)
    assert scan.conditional_phase1(scenario, "annomod", "vanilla", tmp_path, 10, True, "v", "a") == {
        "status": "applied"}
    assert seen == {"unit": source, "condition_units": active}


def test_latest_mod_copies_keeps_every_equal_version_candidate():
    old = {"relpath": "old", "version": "1.9"}
    first = {"relpath": "copy_a", "version": "2.0"}
    second = {"relpath": "copy_b", "version": "2.0"}
    assert scan.latest_mod_copies([old, first, second]) == [first, second]
    assert scan.latest_mod_copies([second, first, old]) == [first, second]


def test_condition_scenarios_have_stable_duplicate_and_modid_order():
    z = {"mod_id": "z", "relpath": "z_copy"}
    b = {"mod_id": "b", "relpath": "b_copy"}
    a2 = {"mod_id": "a", "relpath": "a_two"}
    a1 = {"mod_id": "a", "relpath": "a_one"}
    unit = {"condition_units": [z, b, a2, a1]}
    assert [s["compat"]["relpath"] for s in scan.condition_scenarios(unit)] == [
        "a_one", "a_two", "b_copy", "z_copy"]


def test_target_compatibility_scenarios_include_stable_all_provider_bundle():
    unit = {"condition_units": [], "target_units": [
        {"mod_id": "z", "relpath": "z_provider"},
        {"mod_id": "a", "relpath": "a_provider"},
    ]}
    scenarios = scan.condition_scenarios(unit)
    bundle = next(s for s in scenarios if s["compat"]["mod_id"] == "compat_bundle")
    assert bundle["compat"]["relpath"] == "a_provider+z_provider"
    assert [u["relpath"] for u in bundle["active_units"]] == ["a_provider", "z_provider"]


def test_group_condition_military_attention_new_horizons_exposes_32_mod2_leaves(tmp_path):
    library = scan.DEFAULT_LIBRARY
    if not (library / "military-attention-logistics-and-population").is_dir():
        pytest.skip("local Mod-Library fixture is unavailable")
    units, _ = scan.discover_units(library)
    scan.resolve_dependencies(units)
    by_id = {}
    for unit in units:
        by_id.setdefault(unit["mod_id"], []).append(unit)
    target = next(u for u in units if u["relpath"] == "military-attention-logistics-and-population")
    target["key"] = "group-condition-regression"
    referenced = scan.condition_mod_ids(Path(target["dir"]))
    assert "new_horizons_session" in referenced
    main = scan.latest_mod_copies(by_id["new_horizons_session"])[0]
    peers = [u for u in units if u["top_folder"] == main["top_folder"]
             and "[component]" in u["relpath"].casefold() and scan.has_menu_edits(u)]
    main["menu_context_units"] = [u for u in peers if u["relpath"] != main["relpath"]]
    scenario_spec = next(s for s in scan.condition_scenarios(
        {"condition_units": [main]}) if s["compat"]["mod_id"] == "new_horizons_session")
    assert "new_horizons_buildmenu" in {u["mod_id"] for u in scenario_spec["active_units"]}
    raw = scan.run_unit(target, str(scan.DEFAULT_ANNOMOD), str(scan.DEFAULT_VANILLA), 120,
                        tmp_path / "raw-cache", scenario_spec["active_units"])
    assert raw["status"] in ("applied", "applied_unmatched"), raw.get("detail")
    graph = scan.build_vanilla_graph(scan.DEFAULT_VANILLA / scan.PATCH_REL,
                                     tmp_path / "vanilla-graph.json", "group-condition-test")
    result = scan.phase2(target, raw, graph, {})
    leaves = {guid for region in result.get("regions", {}).values()
              for guid in region.get("added", [])}
    expected = {"1742100634", "1742100636", "1742100640", "1742100648", "1742100651",
                "1742100652", "1742101000", "1742101002", "1742101004", "1742101013",
                "1742101014", "1742101015", "1742101016", "1742101026", "1742101027",
                "1742101028", "1742101029", "1742101030", "1742101031", "1742101032",
                "1742101033", "1742101034", "1742101042", "1742101043", "1742101044",
                "1742101045", "1742101046", "1742101047", "1742101048", "1742101049",
                "1742101055", "1742101060"}
    assert expected <= leaves


def test_golden_set_has_forty_evidence_backed_cases_and_full_coverage():
    fixtures = Path(__file__).parent / "fixtures" / "scan_annomod" / "golden_set.json"
    data = json.loads(fixtures.read_text(encoding="utf-8"))
    cases = data["cases"]
    assert len(cases) >= 40
    assert len({case["case_id"] for case in cases}) == len(cases)
    assert {case["region"] for case in cases} >= {
        "Moderate", "Colony01", "Arctic", "Africa", "Mod2", "Mod3"
    }
    assert sum("Group Condition" in case["mechanism"] for case in cases) >= 32
    assert all(case["guid"].isdigit() and case["expected_delta"] == "added"
               and case["evidence"].startswith("final20_guid_refs_fixed/")
               for case in cases)
    assert set(data["gap_coverage"]) == {f"G{i}_" + key for i, key in [
        (1, "case_insensitive_paths"), (2, "modid_and_group_conditions"),
        (3, "loader_diagnostics"), (4, "discovery_and_order"),
        (5, "jsonc_metadata"), (6, "assets_path_discovery"),
        (7, "unmatched_targets"), (8, "menu_reach"),
        (9, "old_review_items"), (10, "old_only_residue")
    ]}
    assert set(data["outcome_coverage"]) >= {
        "applied", "applied_unmatched", "skipped_no_assets_xml",
        "skipped_invalid_xml", "skipped_static_nonmenu"
    }


def test_raw_cache_key_survives_interpretation_schema_changes(tmp_path, monkeypatch):
    root = tmp_path / "mod"
    patch = root / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text("<ModOps />")
    (root / "modinfo.json").write_text('{"ModID":"mod","Version":"1"}')
    unit = {"dir": str(root), "relpath": "mod", "mod_id": "mod", "version": "1",
            "patch": scan.PATCH_REL, "key": "test", "own_content_hash": "content",
            "chain": [], "active_after": []}
    args = (unit, "annomod", "vanilla", tmp_path / "cache", "vanilla-id", "annomod-id")
    raw_before = scan.raw_cache_key(*args)
    compat_root = tmp_path / "compat"
    compat_root.mkdir()
    (compat_root / "modinfo.json").write_text('{"ModID":"compat","Version":"1"}')
    compat = {"dir": str(compat_root), "relpath": "compat", "mod_id": "compat", "version": "1",
              "patch": None, "chain": [], "active_after": []}
    assert scan.raw_cache_key(*args, condition_units=[compat]) != raw_before
    output_before = scan.interpretation_key(raw_before, 17)
    monkeypatch.setattr(scan, "SCHEMA", 18)
    raw_after = scan.raw_cache_key(*args)
    assert raw_after == raw_before
    assert scan.interpretation_key(raw_after, 18) != output_before


def test_raw_cache_hit_skips_annomod_and_refreshes_interpretation_key(tmp_path, monkeypatch):
    root = tmp_path / "mod"
    patch = root / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text("<ModOps />")
    unit = {"dir": str(root), "relpath": "mod", "mod_id": "mod", "version": "1",
            "patch": scan.PATCH_REL, "key": "interpretation-key", "own_content_hash": "content-sha",
            "chain": [], "active_after": []}
    cache = tmp_path / "cache"
    raw_key = scan.raw_cache_key(unit, "annomod", "vanilla", cache, "v", "a")
    scan.write_json(scan.raw_cache_path(cache, raw_key), {
        "raw_key": raw_key, "key": "old-interpretation-key", "relpath": "mod", "status": "applied",
        "after_categories": {}, "after_menu": None,
    })
    monkeypatch.setattr(scan, "run_unit", lambda *a, **k: pytest.fail("annomod should be cached"))
    result = scan.phase1(unit, "annomod", "vanilla", cache, 1, True, "v", "a")
    assert result["cached"] and not result["annomod_invoked"]
    assert result["key"] == "interpretation-key"


def test_static_filter_scans_includes_groups_and_conditions(tmp_path):
    mod = tmp_path / "mod"
    asset_dir = mod / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (asset_dir / "assets.xml").write_text('<ModOps><Include File="safe.include.xml"/></ModOps>')
    (asset_dir / "safe.include.xml").write_text(
        '<ModOps><Group><ModOp Condition="#optional" GUID="101" '
        'Path="/Values/Standard/IconFilename">x</ModOp></Group></ModOps>')
    unit = {"dir": str(mod), "patch": scan.PATCH_REL}
    assert scan.static_menu_filter(unit, {"101": "Product"})


@pytest.mark.parametrize("op", [
    '<ModOp GUID="202" Path="/Values/ConstructionCategory/BuildingList"><Item/></ModOp>',
    '<ModOp GUID="999" Path="/Values/Standard/IconFilename">x</ModOp>',
    '<ModOp GUID="101" Path="//Assets"><Asset><Template>Product</Template></Asset></ModOp>',
    '<ModOp GUID="202" Path="/Values/Standard/IconFilename"><Asset><Template>ConstructionCategory</Template></Asset></ModOp>',
])
def test_static_filter_never_skips_menu_or_uncertain_operations(tmp_path, op):
    asset_dir = tmp_path / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (asset_dir / "assets.xml").write_text(f"<ModOps>{op}</ModOps>")
    assert scan.static_menu_filter({"dir": str(tmp_path), "patch": scan.PATCH_REL},
                                   {"101": "Product", "202": "ConstructionCategory"}) is None


def test_static_prefilter_requires_matching_frozen_zero_delta_baseline(tmp_path):
    unit = {"relpath": "mod", "legacy_keys": {14: "same"}}
    name = scan.slug("mod") + "_" + scan.sha1("mod")[:10] + ".json"
    path = tmp_path / name
    scan.write_json(path, {"unit_key": "same", "regions": {}, "ornament_regions": {}})
    assert scan.static_prefilter_approved(unit, tmp_path)
    scan.write_json(path, {"unit_key": "different", "regions": {}, "ornament_regions": {}})
    assert not scan.static_prefilter_approved(unit, tmp_path)


def test_incremental_selection_includes_dependents_and_compat_units(tmp_path):
    changed = {"relpath": "a", "top_folder": "a", "mod_id": "A", "chain": [],
               "condition_units": [], "missing": []}
    dependent = {"relpath": "b", "top_folder": "b", "mod_id": "B", "chain": [changed],
                 "condition_units": [], "missing": []}
    compatible = {"relpath": "c", "top_folder": "c", "mod_id": "C", "chain": [],
                  "condition_units": [changed], "missing": []}
    menu_provider = {"relpath": "e", "top_folder": "e", "mod_id": "E", "chain": [],
                     "condition_units": [], "target_units": [changed], "missing": []}
    unrelated = {"relpath": "d", "top_folder": "d", "mod_id": "D", "chain": [],
                 "condition_units": [], "missing": []}
    snapshot = tmp_path / "manifest.json"
    snapshot.write_text(json.dumps({"mods": {"1": {"folder": "a", "md5": "old"},
                                    "2": {"folder": "b", "md5": "same"}}}))
    current = {"a": {"folder": "a", "md5": "new"}, "b": {"folder": "b", "md5": "same"}}
    selected, folders = scan.changed_since_selection(
        [changed, dependent, compatible, menu_provider, unrelated], current, snapshot)
    assert folders == {"a"}
    assert [u["relpath"] for u in selected] == ["a", "b", "c", "e"]


def test_conditional_menu_deltas_merge_build_ornament_and_sparse_regions():
    result = {"regions": {"Moderate": {"added": ["100"], "removed": [], "moved": [],
                                        "categories_attached": [], "categories_detached": []}}}
    scenario = {"regions": {"Moderate": {"added": ["101"]}},
                "ornament_regions": {"Mod2": {"added": ["200"], "removed": [], "moved": [],
                                               "categories_attached": ["201"], "categories_detached": []}}}
    scan.merge_conditional_deltas(result, scenario)
    assert result["regions"]["Moderate"]["added"] == ["100", "101"]
    assert result["ornament_regions"]["Mod2"]["added"] == ["200"]
    assert scan.region_totals([result])["ornament_regions"]["Mod2"]["distinct_added"] == 1
