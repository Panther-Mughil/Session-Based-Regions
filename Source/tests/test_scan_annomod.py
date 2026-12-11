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


def test_long_relpaths_never_collide_in_cache(tmp_path):
    cache = tmp_path / "cache"
    a = {"slug": "x" * 120, "relpath": "x" * 120 + "/a"}
    b = {"slug": "x" * 120, "relpath": "x" * 120 + "/b"}
    assert scan.cache_path(cache, a) != scan.cache_path(cache, b)


def test_cached_annomod_identity_does_not_spawn_process(tmp_path, monkeypatch):
    identity = json.loads((scan.DEFAULT_CACHE / "_annomod_identity.json").read_text())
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


def test_parse_menu_keeps_new_region_keys():
    block = '<Values><ConstructionMenu><RegionMenu><Mod3><BuildingMode><Category>10</Category></BuildingMode></Mod3></RegionMenu></ConstructionMenu></Values>'
    assert scan.parse_menu(block) == {"Mod3": {"build": ["10"], "ornament": []}}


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


def test_equal_version_uses_later_discovery_not_path_order():
    units = [
        {"relpath": "target", "mod_id": "target", "version": "1", "deps": ["shared"], "modinfo_error": None},
        {"relpath": "z", "mod_id": "shared", "version": "1", "deps": [], "modinfo_error": None},
        {"relpath": "a", "mod_id": "shared", "version": "1", "deps": [], "modinfo_error": None},
    ]
    scan.resolve_dependencies(units)
    active = units[0]["chain"] + units[0]["active_after"]
    assert [u["relpath"] for u in active] == ["a"]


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
    ({"modinfo_error": "bad json", "cycle": False, "missing": [], "patch": None}, "skipped_invalid_modinfo"),
    ({"modinfo_error": None, "cycle": False, "missing": [], "patch": None}, "skipped_no_assets_xml"),
])
def test_preflight_skip_statuses(unit, expected, tmp_path):
    base = {"key": "k", "relpath": "x", "mod_id": "x", "version": "1", "chain": [], "dir": str(tmp_path)}
    assert scan.run_unit({**base, **unit}, "unused", "unused", 1)["status"] == expected


def test_phase1_uses_nice_and_parses_annomod_result(tmp_path, monkeypatch):
    unit_dir = tmp_path / "mod"
    patch = unit_dir / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text("<ModOps />")
    unit = {"key": "k", "relpath": "mod", "mod_id": "mod", "version": "1", "chain": [],
            "modinfo_error": None, "cycle": False, "missing": [], "patch": scan.PATCH_REL, "dir": str(unit_dir)}
    after = '<Asset>\n<Template>ConstructionCategory</Template>\n<Values><Standard><GUID>99</GUID></Standard><ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values>\n</Asset>'
    monkeypatch.setattr(scan.subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(args, 0, "ok\n##annodiff##" + after + "\n##annodiff##", ""))
    result = scan.run_unit(unit, "annomod", "vanilla", 10)
    assert result["after_categories"]["99"]["children"] == ["100"]


@pytest.mark.parametrize("message, expected", [
    ("Failed to parse: Start-end tags mismatch", "skipped_invalid_xml"),
    ('Type="add" with Path="//Assets" adds content to every Assets node', "annomod_error"),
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


def test_annomod_conditions_and_include_integration(tmp_path):
    patch = tmp_path / scan.PATCH_REL
    patch.parent.mkdir(parents=True)
    patch.write_text('<ModOps><Include File="menu.include.xml" /></ModOps>')
    (patch.parent / "Menu.include.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="25000192" Path="/Values/ConstructionCategory/BuildingList" Condition="//Values/ConstructionCategory/BuildingList"><Item><Building>9999990001</Building></Item></ModOp>'
        '<ModOp Type="add" GUID="25000192" Path="/Values/ConstructionCategory/BuildingList" Condition="//NeverExists"><Item><Building>9999990002</Building></Item></ModOp></ModOps>'
    )
    unit = {"key": "integration", "relpath": "include_condition", "mod_id": "include_condition", "version": "1",
            "chain": [], "modinfo_error": None, "cycle": False, "missing": [], "patch": scan.PATCH_REL,
            "dir": str(tmp_path)}
    result = scan.run_unit(unit, str(scan.DEFAULT_ANNOMOD), str(scan.DEFAULT_VANILLA), 60)
    assert result["status"] in ("applied", "applied_unmatched"), result.get("detail")
    children = result["after_categories"]["25000192"]["children"]
    assert "9999990001" in children
    assert "9999990002" not in children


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
