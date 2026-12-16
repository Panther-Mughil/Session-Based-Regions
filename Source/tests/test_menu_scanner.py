import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

from xml.etree import ElementTree as ET

SRC = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("sbr_menu_scanner_engine", SRC / "menu_scanner" / "engine.py")
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)
FIX = SRC / "tests" / "fixtures" / "menu_scanner"
master_spec = importlib.util.spec_from_file_location("sbr_menu_scanner_master", SRC / "menu_scanner" / "master_lists.py")
master = importlib.util.module_from_spec(master_spec)
master_spec.loader.exec_module(master)


def test_local_tag_name_strips_one_namespace_prefix():
    assert engine.local("Asset") == "Asset"
    assert engine.local("{anno}Asset") == "Asset"


def test_master_lists_retain_empty_categories_names_sources_and_owner_extras(tmp_path):
    scan = tmp_path / "scan"
    combined = scan / "combined"
    mods = scan / "mods"
    combined.mkdir(parents=True)
    mods.mkdir()
    out = tmp_path / "master"
    vanilla = tmp_path / "vanilla.xml"
    vanilla.write_text('''<AssetList>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>700</GUID><Name>Fixture Tab</Name></Standard><ConstructionCategory><BuildingList/></ConstructionCategory></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>710</GUID><Name>Vanilla Leaf</Name></Standard></Values></Asset>
    </AssetList>''')
    build = {"Colony01": [
        {"GUID": "700", "category_path": [], "category_paths": [], "name": "", "template": ""},
        {"GUID": "710", "category_path": ["700"], "category_paths": [["700"]], "name": "", "template": ""},
        {"GUID": "720", "category_path": ["700"], "category_paths": [["700"]], "name": "Mod Leaf", "template": "Building"},
    ]}
    ornament = {"Colony01": [
        {"GUID": "710", "category_path": ["700"], "category_paths": [["700"]], "name": "", "template": ""},
        {"GUID": "730", "category_path": ["700"], "category_paths": [["700"]], "name": "Ornament Only", "template": "OrnamentalBuilding"},
        {"GUID": "740", "category_path": ["700"], "category_paths": [["700"]], "name": "Ornament Only Category", "template": "ConstructionCategory"},
    ]}
    for name, data in (("build_regions.json", build), ("ornament_regions.json", ornament)):
        (combined / name).write_text(json.dumps(data))
    (combined / "categories.json").write_text(json.dumps({
        "guids": ["700", "740"], "names": {"700": "Fixture Tab", "740": "Ornament Only Category"},
        "menu": {"Colony01": {"build": ["700"], "ornament": ["700"]}},
    }))
    (combined / "vanilla_base.json").write_text(json.dumps({
        "entries": {"build:Colony01": [{"GUID": "700", "name": "Fixture Tab", "template": "ConstructionCategory"},
                                          {"GUID": "710", "name": "Vanilla Leaf", "template": "Building"}],
                    "ornament:Colony01": [{"GUID": "710", "name": "Vanilla Leaf", "template": "Building"}]}
    }))
    unit = {"mod_id": "fixture_mod", "source_name": "Fixture Mod", "relpath": "fixture_mod",
            "changes": {"regions": {"Colony01": {"added": ["720"], "categories_attached": [],
                                                     "categories_detached": [], "moved": [], "removed": []}},
                        "ornament_regions": {}},
            "conditional_changes": [], "provenance": {"720": "assets.xml"}}
    (mods / "fixture.json").write_text(json.dumps(unit))
    mod_library = tmp_path / "library"
    (mod_library / "fixture_mod").mkdir(parents=True)
    (mod_library / "fixture_mod/assets.xml").write_text('''<ModOps><ModOp Type="add"><Asset><Template>Building</Template><Values><Standard><GUID>720</GUID><Name>Mod Leaf</Name></Standard></Values></Asset></ModOp></ModOps>''')
    component = tmp_path / "component"
    asset_dir = component / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (asset_dir / "assets.xml").write_text('''<ModOps><ModOp Type="add"><Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>2001229951</GUID><Name>Streets</Name></Standard></Values></Asset></ModOp></ModOps>''')
    config = tmp_path / "Colony01.json"
    config.write_text(json.dumps({"curated": ["1404005050"]}))
    oud = mod_library / "return-to-the-orient/data/config/export/main/asset/assets_includes/production_chains/assets_orient_oud_chain.xml"
    oud.parent.mkdir(parents=True)
    oud.write_text('''<Asset><Template>ProductionChain</Template><Values><Standard><GUID>1404005050</GUID><Name>orient oud chain</Name></Standard></Values></Asset>''')

    master.build(scan, out, vanilla, mod_library, component, config)
    result = json.loads((out / "Colony01.json").read_text())
    by_guid = {entry["GUID"]: entry for entry in result["entries"]}
    assert by_guid["700"]["kind"] == "category"  # empty categories are retained
    assert by_guid["700"]["template"] == "ConstructionCategory"
    assert by_guid["710"]["name"] == "Vanilla Leaf"
    assert by_guid["710"]["template"] == "Building"
    assert by_guid["720"]["source"] == ["fixture_mod"]
    assert by_guid["720"]["name"] == "Mod Leaf"
    assert by_guid["720"]["template"] == "Building"
    assert by_guid["2001229951"]["source"] == ["Streets_Unified"]
    assert by_guid["1404005050"]["source"] == ["curated"]
    assert by_guid["1404005050"]["membership"] == "curated_hide_extra_not_in_scanned_menu_graph"
    assert "710" in result["hide_set"]  # shared entries remain because build mode uses them
    assert "730" not in result["hide_set"]  # ornament-only leaves never reach the hide set
    assert "740" not in result["hide_set"]  # ornament-only categories never reach the hide set
    assert {row["GUID"] for row in result["shared_build_and_ornament"]} == {"710"}
    assert result["shared_build_and_ornament"][0]["name"] == "Vanilla Leaf"
    assert result["counts"]["ornaments"] == 3
    assert result["counts"]["shared_build_and_ornament"] == 1
    assert set(result["hide_set"]) == {"700", "710", "720", "2001229951", "1404005050"}
    sort_keys = [(e["category_paths"][0][0]["name"].casefold() if e["category_paths"] else "",
                  e["name"].casefold(), int(e["GUID"]), e["mode"]) for e in result["entries"]]
    assert sort_keys == sorted(sort_keys)
    first = (out / "Colony01.json").read_bytes()
    master.build(scan, out, vanilla, mod_library, component, config)
    assert (out / "Colony01.json").read_bytes() == first


def test_descendant_xpath_index_preserves_order_and_invalidates_after_modop():
    root = ET.fromstring('''<AssetList><Asset><Values><ConstructionCategory><BuildingList>
      <Item><Building>701</Building></Item>
    </BuildingList></ConstructionCategory></Values></Asset></AssetList>''')
    assert [engine.text(x, "Building") for x in engine.xpath(root, "//Item")] == ["701"]

    op = ET.fromstring('''<ModOp Type="add" Path="//Asset/Values/ConstructionCategory/BuildingList">
      <Item><Building>702</Building></Item>
    </ModOp>''')
    assert engine.apply_op(root, op, "", "fixture", []) == 1
    assert [engine.text(x, "Building") for x in engine.xpath(root, "//Item")] == ["701", "702"]

    remove = ET.fromstring('''<ModOp Type="remove" Path="//Item[Building='701']"/>''')
    assert engine.apply_op(root, remove, "", "fixture", []) == 1
    assert [engine.text(x, "Building") for x in engine.xpath(root, "//Item")] == ["702"]
    assert [x.text for x in engine.xpath(root, "//Building")] == ["702"]


def test_xpath_internal_descendant_axis_after_self_step():
    root = ET.fromstring('''<Asset><Values><ConstructionMenu><RegionMenu><Colony01>
      <CategoryMode><Tier><Categories><Item><Category>702</Category></Item></Categories></Tier></CategoryMode>
    </Colony01></RegionMenu></ConstructionMenu></Values></Asset>''')
    found = engine.xpath(root, "././/ConstructionMenu/RegionMenu/Colony01/CategoryMode/Tier/Categories/Item")
    assert [engine.text(item, "Category") for item in found] == ["702"]


def test_menu_replace_with_removed_buildinglist_is_retained_from_vanilla_snapshot():
    vanilla_category = ET.fromstring('''<Asset><Template>ConstructionCategory</Template><Values>
      <Standard><GUID>700</GUID><Name>Fixture Tier</Name></Standard><ConstructionCategory><BuildingList>
        <Item><Building>701</Building></Item>
      </BuildingList></ConstructionCategory></Values></Asset>''')
    menu = ET.fromstring('''<Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>25000035</GUID></Standard>
      <ConstructionMenu><RegionMenu><Moderate><BuildMode><Category>700</Category></BuildMode></Moderate></RegionMenu></ConstructionMenu>
    </Values></Asset>''')
    root = ET.Element("AssetList")
    root.extend([engine.deepcopy(vanilla_category), menu])
    # Prime the descendant index, then model a prior mod deleting the list.
    assert engine.xpath(root, "//Item")
    remove = ET.fromstring('''<ModOp Type="remove" Path="//Asset/Values/ConstructionCategory/BuildingList"/>''')
    assert engine.apply_op(root, remove, "", "prior_mod", []) == 1

    replace = ET.fromstring('''<ModOp Type="replace" GUID="700" Path="/Values/ConstructionCategory/BuildingList/Item[Building='701']">
      <Item><Building>702</Building></Item></ModOp>''')
    provenance = []
    assert engine.apply_op(root, replace, "", "later_mod", provenance) == 0
    assert engine.conservative_recover_removed_anchor(
        root, replace, "", "later_mod", provenance, "menu.xml", {}, {"700": vanilla_category}) == 1
    assert [engine.text(item, "Building") for item in engine.xpath(root, "//Item")] == ["702"]
    assets = {engine.asset_guid(asset): asset for asset in root if engine.local(asset.tag) == "Asset"}
    _, categories, _ = engine.flatten(assets)
    assert categories["Moderate"]["build"] == ["700"]
    assert provenance[-1]["conservative_removed_anchor"] is True


def test_fixture_covers_all_menu_mechanisms():
    data = (FIX / "menu_mechanisms.xml").read_text()
    root = ET.fromstring(data)
    assets = {engine.asset_guid(a): a for a in root if engine.local(a.tag) == "Asset"}
    assert engine.menu_roots(assets["25000035"])["Mod2"]["build"] == ["700"]
    assert engine.category_children(assets["700"]) == ["701", "702", "705", "706"]
    assert engine.text(assets["703"], "BaseAssetGUID") == "700"


def test_streaming_vanilla_parse_keeps_menu_graph_metadata_and_known_guids(tmp_path):
    assets_xml = tmp_path / "assets.xml"
    assets_xml.write_text('''<AssetList>
      <Asset><Template>Building</Template><Values><Standard><GUID>710</GUID><Name>Fixture Building</Name></Standard></Values></Asset>
      <Asset><Template>UnrelatedTemplate</Template><Values><Standard><GUID>999</GUID></Standard></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>700</GUID><Name>Fixture Category</Name></Standard><ConstructionCategory><BuildingList><Item><Building>710</Building></Item></BuildingList></ConstructionCategory></Values><Nested><Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>701</GUID></Standard><ConstructionCategory><BuildingList><Item><Building>711</Building></Item></BuildingList></ConstructionCategory></Values></Asset></Nested></Asset>
      <Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>25000035</GUID></Standard><ConstructionMenu><RegionMenu><Mod2><BuildMode><Category>700</Category></BuildMode></Mod2></RegionMenu></ConstructionMenu></Values></Asset>
    </AssetList>''')
    engine.ASSET_META = {}
    engine.KNOWN_ASSET_GUIDS = set()

    parsed = engine.parse_assets(assets_xml)

    assert list(parsed) == ["700", "701", "25000035"]  # nested assets retain document preorder
    assert engine.category_children(parsed["700"]) == ["710"]
    assert engine.menu_roots(parsed["25000035"])["Mod2"]["build"] == ["700"]
    assert engine.ASSET_META["710"] == {"name": "Fixture Building", "template": "Building"}
    assert "999" in engine.KNOWN_ASSET_GUIDS


def test_duplicate_region_branches_union_all_category_roots():
    doc = ET.fromstring('''<Asset><Template>ConstructionMenu</Template><Values><ConstructionMenu><RegionMenu>
      <Mod2><BuildMode><Category>700</Category></BuildMode></Mod2>
      <Mod2><OrnamentsMode><Category>703</Category></OrnamentsMode></Mod2>
    </RegionMenu></ConstructionMenu></Values></Asset>''')
    roots = engine.menu_roots(doc)
    assert roots["Mod2"]["build"] == ["700"]
    assert roots["Mod2"]["ornament"] == ["703"]


def test_prior_global_remove_is_reflected_when_later_mod_attaches_parent_category():
    doc = ET.parse(FIX / "remove_leaf_then_attach_parent.xml").getroot()
    asset_list = ET.Element("AssetList")
    for node in doc:
        if engine.local(node.tag) == "Asset":
            asset_list.append(engine.deepcopy(node))
    ops = [node for node in doc if engine.local(node.tag) == "ModOp"]
    baseline = engine.flatten({engine.asset_guid(node): node for node in asset_list if engine.asset_guid(node)})
    root_history = engine.deepcopy(baseline[1])
    category_history = engine.deepcopy(baseline[0])

    assert engine.apply_op(asset_list, ops[0], "", "world_fair_items", []) == 1
    assert engine.apply_op(asset_list, ops[1], "", "cheat_menu", []) == 1
    assets = {engine.asset_guid(node): node for node in asset_list if engine.asset_guid(node)}
    categories, menu, _ = engine.flatten(assets)

    assert menu["Africa"]["ornament"] == ["700"]
    assert categories["700"] == []
    assert "501488" not in engine.leaves(categories, menu, "ornament")["Africa"]["leaves"]
    engine.merge_menu_root_history(root_history, menu)
    engine.merge_category_history(category_history, categories)
    possible_categories, possible_menu, _ = engine.flatten(assets, root_history, category_history)
    possible_leaves = engine.leaves(possible_categories, possible_menu, "ornament")
    assert "501488" in possible_leaves["Africa"]["leaves"]
    assert "501488" in possible_leaves["Moderate"]["leaves"]


def test_load_after_dependency_orders_provider_before_dependent(tmp_path):
    library = tmp_path / "library"
    dependent = library / "a_dependent"
    provider = library / "z_provider"
    dependent.mkdir(parents=True)
    provider.mkdir(parents=True)
    (dependent / "modinfo.json").write_text(json.dumps({
        "ModID": "dependent", "ModName": "Alpha dependent", "Version": "1.0",
        "LoadAfterIds": ["provider"],
    }))
    (provider / "modinfo.json").write_text(json.dumps({
        "ModID": "provider", "ModName": "Zulu provider", "Version": "1.0",
    }))

    ordered = engine.discover(library)

    assert [unit["mod_id"] for unit in ordered] == ["provider", "dependent"]


def test_future_menu_category_target_is_retained_conservatively(tmp_path):
    library = tmp_path / "library"
    source = library / "a_source"
    provider = library / "z_provider"
    for unit in (source, provider):
        (unit / "data/config/export/main/asset").mkdir(parents=True)
    (source / "modinfo.json").write_text('{"ModID":"future_source","ModName":"A source"}')
    (source / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" Condition="@700" '
        'Path="/Values/ConstructionCategory/BuildingList"><Item><Building>701</Building>'
        '</Item></ModOp></ModOps>')
    (provider / "modinfo.json").write_text('{"ModID":"future_provider","ModName":"Z provider"}')
    (provider / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="addNextSibling" GUID="1"><Asset><Template>ConstructionCategory</Template>'
        '<Values><Standard><GUID>700</GUID><Name>Late Category</Name></Standard>'
        '<ConstructionCategory><BuildingList/></ConstructionCategory></Values></Asset></ModOp>'
        '<ModOp Type="addNextSibling" GUID="25000035" '
        'Path="/Values/ConstructionMenu/RegionMenu/Moderate/CategoryMode/Tier/Categories/Item[1]">'
        '<Item><Category>700</Category></Item></ModOp></ModOps>')
    vanilla = tmp_path / "vanilla.xml"
    vanilla.write_text('''<Assets>
      <Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>25000035</GUID></Standard>
        <ConstructionMenu><RegionMenu><Moderate><CategoryMode><Tier><Categories>
          <Item><Category>500</Category></Item>
        </Categories></Tier></CategoryMode></Moderate></RegionMenu></ConstructionMenu></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>500</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>100</GUID></Standard></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>1</GUID></Standard></Values></Asset>
    </Assets>''')
    out = tmp_path / "out"
    scanner = engine.MenuScanner(library=library, vanilla=vanilla, out=out, cache=tmp_path / "cache")

    scanner.run()

    source_result = json.loads(next((out / "mods").glob("a_source_*.json")).read_text())
    combined = json.loads((out / "combined/build_regions.json").read_text())
    assert source_result["regions"]["Moderate"] == ["701"]
    assert source_result["possible_menu_additions"][0]["target_guids"] == ["700"]
    assert source_result["operations"][-1]["conservative_loader_order"] is True
    assert "701" in {row["GUID"] for row in combined["Moderate"]}


def test_menu_add_anchor_removed_by_prior_mod_is_retained_for_hide_set(tmp_path):
    library = tmp_path / "library"
    remover = library / "a_remover"
    source = library / "z_source"
    for unit in (remover, source):
        (unit / "data/config/export/main/asset").mkdir(parents=True)
    (remover / "modinfo.json").write_text('{"ModID":"remover","ModName":"A remover"}')
    (remover / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="remove" GUID="500" '
        'Path="/Values/ConstructionCategory/BuildingList/Item[Building=\'100\']"/>'
        '</ModOps>')
    (source / "modinfo.json").write_text(json.dumps({
        "ModID": "source", "ModName": "Z source", "LoadAfterIds": ["remover"],
    }))
    (source / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="addNextSibling" GUID="500" '
        'Path="/Values/ConstructionCategory/BuildingList/Item[Building=\'100\']">'
        '<Item><Building>101</Building></Item></ModOp></ModOps>')
    vanilla = tmp_path / "vanilla.xml"
    vanilla.write_text('''<Assets>
      <Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>25000035</GUID></Standard>
        <ConstructionMenu><RegionMenu><Moderate><CategoryMode><Tier><Categories>
          <Item><Category>500</Category></Item>
        </Categories></Tier></CategoryMode></Moderate></RegionMenu></ConstructionMenu></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>500</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>100</GUID></Standard></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>101</GUID></Standard></Values></Asset>
    </Assets>''')
    out = tmp_path / "out"
    scanner = engine.MenuScanner(library=library, vanilla=vanilla, out=out, cache=tmp_path / "cache")

    scanner.run()

    result = json.loads(next((out / "mods").glob("z_source_*.json")).read_text())
    combined = json.loads((out / "combined/build_regions.json").read_text())
    assert result["regions"]["Moderate"] == ["101"]
    recovered = [op for op in result["operations"] if op.get("conservative_removed_anchor")]
    assert len(recovered) == 1
    assert recovered[0]["affected_guids"] == ["101"]
    assert "101" in {row["GUID"] for row in combined["Moderate"]}


def test_additions_to_a_menu_category_detached_by_prior_mod_remain_in_hide_set(tmp_path):
    library = tmp_path / "library"
    remover = library / "a_remover"
    source = library / "z_source"
    for unit in (remover, source):
        (unit / "data/config/export/main/asset").mkdir(parents=True)
    (remover / "modinfo.json").write_text('{"ModID":"remover","ModName":"A remover"}')
    (remover / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="replace" GUID="25000035" '
        'Path="/Values/ConstructionMenu/RegionMenu/Moderate/OrnamentsMode/OrnamentsCategory/Categories">'
        '<Categories><Item><Category>501</Category></Item></Categories></ModOp></ModOps>')
    (source / "modinfo.json").write_text(json.dumps({
        "ModID": "source", "ModName": "Z source", "LoadAfterIds": ["remover"],
    }))
    (source / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="addNextSibling" GUID="500" '
        'Path="/Values/ConstructionCategory/BuildingList/Item[Building=\'100\']">'
        '<Item><Building>201</Building></Item></ModOp></ModOps>')
    vanilla = tmp_path / "vanilla.xml"
    vanilla.write_text('''<Assets>
      <Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>25000035</GUID></Standard>
        <ConstructionMenu><RegionMenu><Moderate><OrnamentsMode><OrnamentsCategory><Categories>
          <Item><Category>500</Category></Item>
        </Categories></OrnamentsCategory></OrnamentsMode></Moderate></RegionMenu></ConstructionMenu></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>500</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>501</GUID></Standard>
        <ConstructionCategory><BuildingList/></ConstructionCategory></Values></Asset>
      <Asset><Template>OrnamentalBuilding</Template><Values><Standard><GUID>100</GUID></Standard></Values></Asset>
      <Asset><Template>OrnamentalBuilding</Template><Values><Standard><GUID>201</GUID></Standard></Values></Asset>
    </Assets>''')
    out = tmp_path / "out"
    scanner = engine.MenuScanner(library=library, vanilla=vanilla, out=out, cache=tmp_path / "cache")

    scanner.run()

    result = json.loads(next((out / "mods").glob("z_source_*.json")).read_text())
    combined = json.loads((out / "combined/ornament_regions.json").read_text())
    combined_menu = json.loads((out / "combined/categories.json").read_text())["menu"]
    assert result["ornament_regions"]["Moderate"] == ["201"]
    assert "201" in {row["GUID"] for row in combined["Moderate"]}
    assert "500" in combined_menu["Moderate"]["ornament"]
    assert "501" in combined_menu["Moderate"]["ornament"]
    assert result["possible_additions_from_prior_menu_roots"]["by_mode"]["ornament_regions"]["Moderate"]["added"] == ["201"]


def test_add_to_removed_category_buildinglist_preserves_optional_context(tmp_path):
    library = tmp_path / "library"
    remover = library / "a_remover"
    source = library / "z_source"
    for unit in (remover, source):
        (unit / "data/config/export/main/asset").mkdir(parents=True)
    (remover / "modinfo.json").write_text('{"ModID":"remover","ModName":"A remover"}')
    (remover / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="remove" GUID="500" '
        'Path="/Values/ConstructionCategory/BuildingList"/></ModOps>')
    (source / "modinfo.json").write_text(json.dumps({
        "ModID": "source", "ModName": "Z source", "LoadAfterIds": ["remover"],
    }))
    (source / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="500,501" '
        'Path="/Values/ConstructionCategory/BuildingList">'
        '<Item><Building>201</Building></Item></ModOp></ModOps>')
    vanilla = tmp_path / "vanilla.xml"
    vanilla.write_text('''<Assets>
      <Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>25000035</GUID></Standard>
        <ConstructionMenu><RegionMenu><Moderate><CategoryMode><Tier><Categories>
          <Item><Category>500</Category></Item>
        </Categories></Tier></CategoryMode></Moderate></RegionMenu></ConstructionMenu></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>500</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>501</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>101</Building></Item></BuildingList></ConstructionCategory></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>100</GUID></Standard></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>101</GUID></Standard></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>201</GUID></Standard></Values></Asset>
    </Assets>''')
    out = tmp_path / "out"
    scanner = engine.MenuScanner(library=library, vanilla=vanilla, out=out, cache=tmp_path / "cache")

    scanner.run()

    combined = json.loads((out / "combined/build_regions.json").read_text())
    source_result = json.loads(next((out / "mods").glob("z_source_*.json")).read_text())
    assert "201" in {row["GUID"] for row in combined["Moderate"]}
    assert source_result["possible_additions_from_prior_menu_roots"]["by_mode"]["regions"]["Moderate"]["added"] == ["201"]


def test_generic_category_selector_does_not_replay_after_anchor_replaced(tmp_path):
    library = tmp_path / "library"
    remover = library / "a_remover"
    source = library / "z_source"
    for unit in (remover, source):
        (unit / "data/config/export/main/asset").mkdir(parents=True)
    (remover / "modinfo.json").write_text('{"ModID":"remover","ModName":"A remover"}')
    (remover / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="replace" GUID="500" '
        'Path="/Values/ConstructionCategory/BuildingList/Item[Building=\'100\']">'
        '<Item><Building>150</Building></Item></ModOp></ModOps>')
    (source / "modinfo.json").write_text(json.dumps({
        "ModID": "source", "ModName": "Z source", "LoadAfterIds": ["remover"],
    }))
    (source / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><ModOp Type="addNextSibling" '
        'Path="//ConstructionCategory/BuildingList/Item[Building=\'100\']">'
        '<Item><Building>201</Building></Item></ModOp></ModOps>')
    vanilla = tmp_path / "vanilla.xml"
    vanilla.write_text('''<Assets>
      <Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>25000035</GUID></Standard>
        <ConstructionMenu><RegionMenu>
          <Colony01><BuildMode><Category>500</Category></BuildMode></Colony01>
          <Moderate><BuildMode><Category>501</Category></BuildMode></Moderate>
        </RegionMenu></ConstructionMenu></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>500</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>501</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>100</Building></Item></BuildingList></ConstructionCategory></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>100</GUID></Standard></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>150</GUID></Standard></Values></Asset>
      <Asset><Template>Building</Template><Values><Standard><GUID>201</GUID></Standard></Values></Asset>
    </Assets>''')
    out = tmp_path / "out"
    scanner = engine.MenuScanner(library=library, vanilla=vanilla, out=out, cache=tmp_path / "cache")

    scanner.run()

    combined = json.loads((out / "combined/build_regions.json").read_text())
    source_result = json.loads(next((out / "mods").glob("z_source_*.json")).read_text())
    assert "201" not in {row["GUID"] for row in combined["Colony01"]}
    assert "201" in {row["GUID"] for row in combined["Moderate"]}
    assert source_result["regions"]["Moderate"] == ["201"]


def test_zero_guid_building_sentinel_is_not_a_menu_leaf():
    category = ET.fromstring('''<Asset><Template>ConstructionCategory</Template><Values>
      <ConstructionCategory><BuildingList><Item><Building>0</Building></Item>
        <Item><Building>201</Building></Item></BuildingList></ConstructionCategory>
    </Values></Asset>''')
    assert engine.category_children(category) == ["201"]


def test_nonmenu_xml_without_loader_or_menu_markers_skips_tree_parse(tmp_path, monkeypatch):
    library = tmp_path / "library"
    unit = library / "ordinary_assets"
    asset_dir = unit / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (unit / "modinfo.json").write_text('{"ModID":"ordinary_assets","ModName":"Ordinary assets"}')
    (asset_dir / "assets.xml").write_text(
        '<AssetList><Asset><Template>Building</Template><Values><Standard>'
        '<GUID>901</GUID><Name>Ordinary asset</Name></Standard></Values></Asset></AssetList>')
    parse_calls = []
    original = engine.parse_xml_bytes

    def record_parse(raw):
        parse_calls.append(raw)
        return original(raw)

    monkeypatch.setattr(engine, "parse_xml_bytes", record_parse)
    scanner = engine.MenuScanner(
        library=library, vanilla=FIX / "menu_mechanisms.xml",
        out=tmp_path / "out", cache=tmp_path / "cache",
    )

    scanner.run()

    result = json.loads(next((tmp_path / "out/mods").glob("ordinary_assets_*.json")).read_text())
    assert parse_calls == []
    assert result["outcome"] == "skipped_nonmenu_no_resolved_operations"


def test_sync_asset_maps_orders_changed_guids_by_document_position():
    root = ET.fromstring('''<AssetList>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>700</GUID></Standard></Values></Asset>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>701</GUID></Standard></Values></Asset>
    </AssetList>''')
    # Deliberately seed maps in reverse order; changed GUID set iteration is not ordered.
    assets = {"701": root[1], "700": root[0]}
    menu_assets = dict(assets)

    engine.sync_asset_maps(assets, menu_assets, root, {"700", "701"})

    assert list(assets) == ["700", "701"]
    assert list(menu_assets) == ["700", "701"]


def test_all_loader_modop_types_and_guid_path_are_applied():
    root = ET.fromstring((FIX / "operations.xml").read_text())
    menu_doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    doc = ET.Element("AssetList")
    for asset in menu_doc: doc.append(asset)
    provenance = []
    for op in root:
        engine.apply_op(doc, op, op.get("Condition", ""), "fixture_mod", provenance)
    cats = {engine.asset_guid(a): engine.category_children(a) for a in doc if engine.asset_template(a) == "ConstructionCategory"}
    assert "704" in cats["700"]  # add
    assert "705" not in cats["700"]  # remove
    assert "706" in cats["700"]  # replace
    assert "707" in cats["700"]  # merge
    assert "708" in cats["700"]  # addPrevSibling
    assert "709" in cats["700"]  # addNextSibling
    assert "701" not in cats["700"]  # merge replaces the matching same-tag occurrence
    assert len(provenance) == 6


def test_case_insensitive_include_and_group_condition(tmp_path):
    (tmp_path / "data/config/export/main/asset").mkdir(parents=True)
    (tmp_path / "modinfo.json").write_text('{"ModID":"fixture_mod"}')
    (tmp_path / "data/config/export/main/asset/assets.xml").write_text(
        '<ModOps><Group Condition="#compat_mod"><Include File="FEATURE.INCLUDE.XML"/></Group></ModOps>')
    (tmp_path / "data/config/export/main/asset/feature.include.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>710</Building></Item></ModOp></ModOps>')
    unit = {"dir": tmp_path}
    files, ops = engine.collect_includes(unit)
    assert len(files) == 2
    assert ops and any("#compat_mod" in cond for _, _, cond, _ in ops)


def test_loader_utf8_decoder_skipped_invalid_comment_bytes(tmp_path):
    asset_dir = tmp_path / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (tmp_path / "modinfo.json").write_text('{"ModID":"legacy_comment_fixture"}')
    root = (b'<ModOps><!-- legacy GBK comment: \xb6\xa8 -->'
            b'<ModOp Type="addNextSibling" GUID="112791" '
            b'Path="/Values/ConstructionCategory/BuildingList/Item[Building=\'112678\']">'
            b'<Item><Building>2024012801</Building></Item></ModOp></ModOps>')
    (asset_dir / "assets.xml").write_bytes(root)

    unit = {"dir": tmp_path}
    files, operations = engine.collect_includes(unit)

    assert len(files) == 1
    assert len(operations) == 1
    assert engine.local(operations[0][1].tag) == "ModOp"
    assert operations[0][1].find("Item/Building").text == "2024012801"


def test_loader_pugixml_comment_allows_repeated_hyphens(tmp_path):
    asset_dir = tmp_path / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (tmp_path / "modinfo.json").write_text('{"ModID":"legacy_hyphen_comment"}')
    root = (b'<ModOps><!-- +-------------------+ -->'
            b'<ModOp Type="addNextSibling" GUID="112791" '
            b'Path="/Values/ConstructionCategory/BuildingList/Item[Building=\'112678\']">'
            b'<Item><Building>2024012802</Building></Item></ModOp></ModOps>')
    (asset_dir / "assets.xml").write_bytes(root)

    unit = {"dir": tmp_path}
    files, operations = engine.collect_includes(unit)

    assert len(files) == 1
    assert len(operations) == 1
    assert engine.local(operations[0][1].tag) == "ModOp"
    assert operations[0][1].find("Item/Building").text == "2024012802"


def test_loader_literal_ampersand_include_name(tmp_path):
    asset_dir = tmp_path / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (tmp_path / "modinfo.json").write_text('{"ModID":"literal_ampersand_include"}')
    (asset_dir / "assets.xml").write_text(
        '<ModOps><Include File="policies&buffs.include.xml"/></ModOps>')
    (asset_dir / "policies&buffs.include.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" '
        'Path="Values/ConstructionCategory/BuildingList">'
        '<Item><Building>711</Building></Item></ModOp></ModOps>')

    unit = {"dir": tmp_path}
    files, operations = engine.collect_includes(unit)

    assert [path.name for path in files] == ["assets.xml", "policies&buffs.include.xml"]
    assert len(operations) == 1
    assert operations[0][1].find("Item/Building").text == "711"


def test_loader_document_accepts_multiple_top_level_ops(tmp_path):
    asset_dir = tmp_path / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (tmp_path / "modinfo.json").write_text('{"ModID":"multiple_document_roots"}')
    (asset_dir / "assets.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" '
        'Path="Values/ConstructionCategory/BuildingList">'
        '<Item><Building>711</Building></Item></ModOp></ModOps>'
        '<ModOp Type="add" GUID="701" '
        'Path="Values/ConstructionCategory/BuildingList">'
        '<Item><Building>712</Building></Item></ModOp>')

    unit = {"dir": tmp_path}
    files, operations = engine.collect_includes(unit)

    assert len(files) == 1
    assert [op.find("Item/Building").text for _, op, _, _ in operations] == ["711", "712"]


def test_generic_path_is_evaluated_conservatively():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    op = ET.fromstring('<ModOp Type="add" Path="//BuildingList"><Item><Building>711</Building></Item></ModOp>')
    provenance = []
    assert engine.apply_op(doc, op, "", "generic_mod", provenance) == 2
    assert any("711" in engine.category_children(a) for a in doc if engine.asset_template(a) == "ConstructionCategory")


def test_xpath_self_axis_targets_existing_building_lists():
    doc = ET.fromstring('''<AssetList>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>700</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>135100</Building></Item></BuildingList></ConstructionCategory>
      </Values></Asset>
    </AssetList>''')
    op = ET.fromstring('''<ModOp Type="addNextSibling" Path="//*[self::BuildingList]/Item[Building = '135100']">
      <Item><Building>701</Building></Item>
    </ModOp>''')
    provenance = []

    assert engine.apply_op(doc, op, "", "rockefellers_dream", provenance) == 1
    category = next(a for a in doc if engine.asset_guid(a) == "700")
    assert engine.category_children(category) == ["135100", "701"]


def test_menu_prefilter_skips_only_proven_nonmenu_targets():
    menu_guids = {"25000035", "700", "703"}
    assert not engine.operation_may_touch_menu(
        ET.fromstring('<ModOp Type="replace" GUID="900001" Path="/Values/Factory/FactoryBase"/>'), menu_guids)
    assert engine.operation_may_touch_menu(
        ET.fromstring('<ModOp Type="replace" GUID="900001" Path="/Values/Factory/FactoryBase"/>'),
        menu_guids, current_asset_guids={"900001"})
    assert engine.operation_may_touch_menu(
        ET.fromstring('<ModOp Type="merge" GUID="700" Path="/Values/Standard/Name"/>'), menu_guids)
    assert engine.operation_may_touch_menu(
        ET.fromstring('<ModOp Type="add" Path="//BuildingList"><Item><Building>712</Building></Item></ModOp>'), menu_guids)
    assert engine.operation_may_touch_menu(
        ET.fromstring('<ModOp Type="addNextSibling" GUID="4532"><Asset><Template>ConstructionCategory</Template></Asset></ModOp>'), menu_guids)
    assert engine.operation_may_touch_menu(
        ET.fromstring('<ModOp Type="merge" GUID="901" Path="/Values"><Attacker><BaseDamage>1</BaseDamage></Attacker></ModOp>'),
        menu_guids, unit_asset_guids={"901"})


def test_menu_prefilter_keeps_guid_anchors_declared_by_other_menu_ops():
    declare = ET.fromstring('<ModOp Type="addNextSibling" GUID="25000189" Path="/Values/ConstructionCategory/BuildingList/Item[Building=\'500505\']"><Item><Building>9001</Building></Item></ModOp>')
    later = ET.fromstring('<ModOp Type="merge" GUID="9001" Path="/Values"><Attacker><BaseDamage>50</BaseDamage></Attacker></ModOp>')
    no_path_menu_asset = ET.fromstring('<ModOp Type="addNextSibling" GUID="500952"><Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>701</GUID></Standard></Values><ConstructionCategory><BuildingList><Item><Building>9002</Building></Item></BuildingList></ConstructionCategory></Asset></ModOp>')
    later_no_path = ET.fromstring('<ModOp Type="merge" GUID="9002" Path="/Values"><Attacker><BaseDamage>50</BaseDamage></Attacker></ModOp>')
    operations = [(None, declare, None, "op"), (None, later, None, "op"),
                  (None, no_path_menu_asset, None, "op"), (None, later_no_path, None, "op")]
    dynamic_guids = engine.dynamic_menu_anchor_guids(operations)
    assert {"25000189", "9001", "500505", "500952", "701", "9002"} <= dynamic_guids
    assert engine.operation_may_touch_menu(later, dynamic_guids)
    referenced_building = ET.fromstring('<Asset><Values><Standard><GUID>9001</GUID></Standard></Values></Asset>')
    assert engine.asset_is_menu_candidate(referenced_building, dynamic_guids, set())
    locally_targeted = ET.fromstring('<Asset><Values><Standard><GUID>9010</GUID></Standard></Values></Asset>')
    assert engine.asset_is_menu_candidate(locally_targeted, set(), set(), {"9010"})


def test_generic_assets_collection_add_keeps_new_menu_category_and_leaf(monkeypatch):
    menu_doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    root = ET.Element("AssetList")
    for asset in menu_doc: root.append(asset)
    monkeypatch.setattr(engine, "KNOWN_ASSET_GUIDS", {"900"})
    operations = ET.fromstring((FIX / "asset_collection_menu_add.xml").read_text())
    import_op, attach_op = list(operations)
    menu_guids = engine.menu_referenced_guids({
        engine.asset_guid(asset): asset for asset in root
        if engine.asset_template(asset) in ("ConstructionCategory", "ConstructionMenu")
    })

    assert engine.operation_may_touch_menu(import_op, menu_guids)
    provenance = []
    assert engine.apply_asset_collection_add(root, import_op, "#compat_mod", "fixture_mod", provenance, "assets.xml") == 2
    assert engine.apply_op(root, attach_op, "#compat_mod", "fixture_mod", provenance) == 1

    assets = {engine.asset_guid(asset): asset for asset in root if engine.asset_guid(asset)}
    engine.clone_base_category(assets)
    categories, menu, _ = engine.flatten(assets)
    mod2 = engine.leaves(categories, menu, "build")["Mod2"]
    assert "711" in mod2["leaves"]
    assert "710" in mod2["categories"]
    assert provenance[0]["asset_collection_projection"] is True
    assert provenance[0]["conditional"] is True
    assert provenance[0]["condition"] == "#compat_mod"
    assert "711" in provenance[0]["affected_guids"]

    unknown_root = ET.Element("AssetList")
    for asset in menu_doc: unknown_root.append(ET.fromstring(ET.tostring(asset)))
    unknown_import = ET.fromstring(ET.tostring(import_op))
    unknown_import.set("Path", "//Assets[Asset/Values/Standard/GUID='901']")
    unknown_provenance = []
    assert engine.apply_asset_collection_add(
        unknown_root, unknown_import, "", "fixture_mod", unknown_provenance, "assets.xml") == 2
    assert unknown_provenance[0]["selector_unresolved"] is True


def test_cloned_category_inheritance_invalidates_composed_parent_index():
    root = ET.fromstring('''<AssetList>
      <Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>720</GUID></Standard>
        <ConstructionCategory><BuildingList><Item><Building>721</Building></Item></BuildingList></ConstructionCategory></Values>
      </Asset>
      <Asset><Template>ConstructionCategory</Template><BaseAssetGUID>720</BaseAssetGUID>
        <Values><Standard><GUID>722</GUID></Standard><ConstructionCategory><BuildingList /></ConstructionCategory></Values>
      </Asset>
    </AssetList>''')
    assets = {engine.asset_guid(asset): asset for asset in root}

    stale_index = engine.parent_index(root)
    assert id(root[1]) in stale_index
    engine.clone_base_category(assets, root)

    inherited = engine.child(engine.child(engine.child(root[1], "Values"), "ConstructionCategory"), "BuildingList")[0]
    assert engine.parent_index(root)[id(inherited)] is engine.child(
        engine.child(engine.child(root[1], "Values"), "ConstructionCategory"), "BuildingList")


def test_dynamic_content_copies_menu_items_and_preceding_sibling_removes_duplicates():
    root = ET.Element("AssetList")
    for asset in ET.parse(FIX / "menu_mechanisms.xml").getroot(): root.append(asset)
    ops = ET.parse(FIX / "dynamic_content_category_merge.xml").getroot()
    provenance = []

    for op in ops:
        assert engine.apply_op(root, op, "", "content_fixture", provenance) >= 0

    assets = {engine.asset_guid(asset): asset for asset in root if engine.asset_guid(asset)}
    assert engine.category_children(assets["704"]) == ["701", "702", "705", "706"]
    categories, menu, _ = engine.flatten(assets)
    assert menu["Mod2"]["build"][-1] == "704"
    assert set(engine.leaves(categories, menu, "build")["Mod2"]["leaves"]) == {
        "701", "702", "705", "706"
    }
    copied = [row for row in provenance if row["type"] == "add" and
              row["path"] == "/Values/ConstructionCategory/BuildingList"]
    assert len(copied) == 2
    assert {"701", "702", "705", "706"} <= set(copied[0]["affected_guids"])


def test_unit_wide_prefilter_keeps_later_asset_targets_without_document_recheck():
    declare = ET.fromstring('<ModOp Type="addNextSibling" GUID="500952"><Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>9901</GUID></Standard></Values></Asset></ModOp>')
    later = ET.fromstring('<ModOp Type="merge" GUID="9901" Path="/Values"><ConstructionCategory><BuildingList><Item><Building>9902</Building></Item></BuildingList></ConstructionCategory></ModOp>')
    ops = [(None, declare, None, "op"), (None, later, None, "op")]
    declared_guids = engine.operation_target_guids(ops) | {
        engine.asset_guid(node) for _, op, _, _ in ops for node in op.iter()
        if engine.local(node.tag).lower() == "asset" and engine.asset_guid(node)
    }
    dynamic_guids = engine.dynamic_menu_anchor_guids(ops)
    candidates = [op for _, op, _, _ in ops if engine.operation_may_touch_menu(
        op, dynamic_guids, declared_guids, set())]
    assert later in candidates


def test_menu_referenced_building_guids_remain_operation_targets():
    category = ET.fromstring('<Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>700</GUID></Standard><ConstructionCategory><BuildingList><Item><Building>1010371</Building></Item></BuildingList></ConstructionCategory></Values></Asset>')
    menu = ET.fromstring('<Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>701</GUID></Standard><ConstructionMenu><RegionMenu><Item><GUID>700</GUID></Item></RegionMenu></ConstructionMenu></Values></Asset>')
    guids = engine.menu_referenced_guids({"700": category, "701": menu})
    op = ET.fromstring('<ModOp Type="merge" GUID="1010371" Path="/Values"><Maintenance /></ModOp>')
    assert "1010371" in guids
    assert engine.operation_may_touch_menu(op, guids)


def test_chained_predicates_do_not_select_unrelated_menu_assets():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    matches = engine.resolve_path(doc, None, "//Asset[Values/Standard/GUID='25000035'][position() < last()]")
    assert matches == []


def test_numeric_and_last_predicates_select_only_the_final_matching_item():
    doc = ET.fromstring('<Root><Item><Farmer>50</Farmer></Item><Item><Farmer>50</Farmer></Item><Item><Farmer>100</Farmer></Item></Root>')
    assert engine.xpath(doc, "//Item[Farmer=50][last()]") == [doc[1]]


def test_indexed_asset_guid_path_matches_general_xpath():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    path = "//Asset[Values/Standard/GUID='700']/Values/ConstructionCategory/BuildingList"
    assert engine.resolve_path(doc, None, path) == engine.xpath(doc, path)


def test_or_predicate_matches_either_building_guid_without_broad_match():
    doc = ET.fromstring('<Root><Item><Building>1</Building></Item><Item><Building>2</Building></Item><Item><Building>3</Building></Item></Root>')
    assert engine.xpath(doc, "//Item[Building='1' or Building='3']") == [doc[0], doc[2]]


def test_new_region_category_leaf_move_and_whole_list_replace():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    asset_list = ET.Element("AssetList")
    for asset in doc: asset_list.append(asset)
    ops = ET.fromstring((FIX / "menu_operations_mechanisms.xml").read_text())
    provenance = []
    for node in ops:
        if engine.local(node.tag) == "Asset":
            copy = node
            guid = engine.asset_guid(copy)
            copy.set("_menu_scanner_source", "menu_operations_mechanisms.xml")
            copy.set("_menu_scanner_owner", "fixture")
            asset_list.append(copy)
        else:
            engine.apply_op(asset_list, node, "", "fixture", provenance)
    assets = {engine.asset_guid(x): x for x in asset_list if engine.asset_guid(x)}
    categories, menu, _ = engine.flatten(assets)
    assert "Mod3" in menu
    assert "720" in menu["Mod3"]["build"]
    assert "721" in categories["700"]
    assert "730" in categories["721"]
    assert "702" not in categories["700"]
    assert "702" in categories["721"]
    assert "721" in categories["700"]


def test_combined_graph_keeps_mod2_mod3_entries_removed_later():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    asset_list = ET.Element("AssetList")
    for asset in doc:
        asset_list.append(asset)
    assets = {engine.asset_guid(x): x for x in asset_list if engine.asset_guid(x)}
    accumulated = engine.new_combined_accumulator()
    engine.observe_combined_graph(accumulated, engine.flatten(assets))

    ops = ET.fromstring((FIX / "menu_operations_mechanisms.xml").read_text())
    provenance = []
    for node in ops:
        if engine.local(node.tag) == "Asset":
            asset_list.append(node)
        else:
            engine.apply_op(asset_list, node, "", "fixture", provenance)
    assets = {engine.asset_guid(x): x for x in asset_list if engine.asset_guid(x)}
    engine.observe_combined_graph(accumulated, engine.flatten(assets))

    for region in ("Mod2", "Mod3"):
        remove_region = ET.fromstring(
            f'<ModOp Type="remove" GUID="25000035" Path="/Values/ConstructionMenu/RegionMenu/{region}" />')
        engine.apply_op(asset_list, remove_region, "", "later_mod", [])
    assets = {engine.asset_guid(x): x for x in asset_list if engine.asset_guid(x)}
    engine.observe_combined_graph(accumulated, engine.flatten(assets))

    rows = engine.combined_rows(accumulated)
    assert "Mod2" not in engine.flatten(assets)[1]
    assert "Mod3" not in engine.flatten(assets)[1]
    mod2 = {row["GUID"] for row in rows["build"]["Mod2"]}
    mod3 = {row["GUID"] for row in rows["build"]["Mod3"]}
    assert {"700", "701", "702", "705", "706", "721", "730"} <= mod2
    assert {"720"} <= mod3


def test_merge_with_regionmenu_wrapper_preserves_new_mod3_region():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    asset_list = ET.Element("AssetList")
    for asset in doc:
        asset_list.append(asset)
    ops = ET.parse(FIX / "merge_mod3.xml").getroot()
    for op in ops:
        engine.apply_op(asset_list, op, "", "fixture", [])
    assets = {engine.asset_guid(x): x for x in asset_list if engine.asset_guid(x)}
    categories, menu, _ = engine.flatten(assets)
    assert menu["Mod3"]["build"] == ["720"]
    accumulated = engine.new_combined_accumulator()
    engine.observe_combined_graph(accumulated, (categories, menu, {}))
    combined = engine.combined_rows(accumulated)
    assert "720" in {row["GUID"] for row in combined["build"]["Mod3"]}


def test_guid_only_addnextsibling_inserts_full_menu_asset():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    asset_list = ET.Element("AssetList")
    for asset in doc:
        asset_list.append(asset)
    ops = ET.parse(FIX / "add_asset_without_path.xml").getroot()
    provenance = []
    for op in ops:
        engine.apply_op(asset_list, op, "", "fixture", provenance)
    assets = {engine.asset_guid(x): x for x in asset_list if engine.asset_guid(x)}
    assert engine.category_children(assets["722"]) == ["731"]
    categories, menu, _ = engine.flatten(assets)
    assert "731" in engine.leaves(categories, menu, "build")["Mod2"]["leaves"]
    assert len(provenance) == 2


def test_menu_asset_inserted_after_vanilla_nonmenu_anchor():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    asset_list = ET.Element("AssetList")
    for asset in doc:
        asset_list.append(asset)
    engine.KNOWN_ASSET_GUIDS.add("4532")
    ops = ET.parse(FIX / "add_after_vanilla_assetpool.xml").getroot()
    provenance = []
    for op in ops:
        engine.apply_op(asset_list, op, "", "fixture", provenance)
    assets = {engine.asset_guid(x): x for x in asset_list if engine.asset_guid(x)}
    assert engine.category_children(assets["723"]) == ["732", "733"]
    categories, menu, _ = engine.flatten(assets)
    assert "732" in engine.leaves(categories, menu, "build")["Mod2"]["leaves"]
    assert any(x.get("_menu_scanner_placeholder") == "1" for x in asset_list)


def test_parent_index_tracks_added_and_removed_menu_nodes():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    asset_list = ET.Element("AssetList")
    for asset in doc: asset_list.append(asset)
    add = ET.fromstring('<ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>734</Building></Item></ModOp>')
    remove = ET.fromstring('<ModOp Type="remove" GUID="700" Path="Values/ConstructionCategory/BuildingList/Item[Building=\'734\']" />')
    engine.apply_op(asset_list, add, "", "fixture", [])
    engine.apply_op(asset_list, remove, "", "fixture", [])
    category = next(x for x in asset_list if engine.asset_guid(x) == "700")
    assert "734" not in engine.category_children(category)


def test_incremental_asset_sync_picks_up_menu_asset_inserted_by_modop():
    root = ET.Element("AssetList")
    base = ET.fromstring('<Asset><Template>ConstructionMenu</Template><Values><Standard><GUID>700</GUID></Standard></Values></Asset>')
    root.append(base); engine.index_asset_subtree(root, base)
    assets = {"700": base}; menu_assets = {"700": base}
    inserted = ET.fromstring('<Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>701</GUID></Standard></Values></Asset>')
    engine.append_root_asset(root, inserted)
    engine.sync_asset_maps(assets, menu_assets, root, {"701"})
    assert assets["701"] is inserted
    assert menu_assets["701"] is inserted


def test_incremental_asset_sync_respects_document_order_for_duplicate_guids():
    root = ET.Element("AssetList")
    first = ET.fromstring('<Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>701</GUID><Name>first</Name></Standard></Values></Asset>')
    second = ET.fromstring('<Asset><Template>ConstructionCategory</Template><Values><Standard><GUID>701</GUID><Name>second</Name></Standard></Values></Asset>')
    engine.append_root_asset(root, first); engine.append_root_asset(root, second)
    root.remove(second); root.insert(0, second)
    engine.parent_index(root)[id(second)] = engine._ROOT_PARENT
    assets = {}; menu_assets = {}
    engine.sync_asset_maps(assets, menu_assets, root, {"701"})
    assert assets["701"] is first
    assert engine.asset_guid_index(root)["701"] == [second, first]


def test_whole_building_list_can_be_replaced():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    assets = ET.Element("AssetList")
    for asset in doc: assets.append(asset)
    op = ET.fromstring('<ModOp Type="replace" GUID="700" Path="Values/ConstructionCategory/BuildingList"><BuildingList><Item><Building>799</Building></Item></BuildingList></ModOp>')
    engine.apply_op(assets, op, "", "fixture", [])
    category = next(x for x in assets if engine.asset_guid(x) == "700")
    assert engine.category_children(category) == ["799"]


def test_base_asset_guid_category_inherits_vanilla_children():
    doc = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    assets = {engine.asset_guid(a): a for a in doc if engine.local(a.tag) == "Asset"}
    engine.clone_base_category(assets)
    assert engine.category_children(assets["703"]) == ["701", "702", "705", "706"]


def test_inherited_children_invalidate_warm_xpath_and_parent_indexes():
    root = ET.fromstring((FIX / "menu_mechanisms.xml").read_text())
    assets = {engine.asset_guid(a): a for a in root if engine.local(a.tag) == "Asset"}
    assert engine.xpath(root, "//Building")
    assert engine.parent_index(root)

    engine.clone_base_category(assets, root)

    inherited = [node for node in engine.xpath(root, "//Building")
                 if (node.text or "").strip() == "701"]
    assert inherited
    assert all(engine.parent_of(root, node) is not None for node in inherited)


def test_conditions_are_recorded_instead_of_combination_scans():
    doc = ET.fromstring('<AssetList><Asset><Values><ConstructionCategory><BuildingList/></ConstructionCategory></Values></Asset></AssetList>')
    op = ET.fromstring('<ModOp Type="add" Condition="!#optional_mod" Path="//BuildingList"><Item><Building>712</Building></Item></ModOp>')
    provenance = []
    assert engine.apply_op(doc, op, op.get("Condition"), "condition_mod", provenance) == 1
    assert provenance[0]["condition"] == "!#optional_mod"


def test_unit_extraction_cache_is_content_verified(tmp_path, monkeypatch):
    unit_dir = tmp_path / "cache_unit"
    asset_dir = unit_dir / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    root_xml = asset_dir / "assets.xml"
    include_xml = asset_dir / "feature.include.xml"
    root_xml.write_text('<ModOps><Include File="feature.include.xml"/></ModOps>')
    include_xml.write_text('<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>713</Building></Item></ModOp></ModOps>')
    unit = {"dir": unit_dir, "relpath": "cache_unit"}
    scanner = engine.MenuScanner(cache=tmp_path / "cache")
    original_collect = engine.collect_includes
    files1, ops1 = scanner.unit_extraction(unit)
    hash1 = unit["content_hash"]
    def cache_miss(_): raise AssertionError("unchanged unit was reparsed")
    monkeypatch.setattr(engine, "collect_includes", cache_miss)
    files2, ops2 = scanner.unit_extraction(unit)
    assert unit["content_hash"] == hash1
    assert len(files1) == len(files2) == 2
    assert [engine.ET.tostring(x[1]) for x in ops1] == [engine.ET.tostring(x[1]) for x in ops2]
    include_xml.write_text('<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>714</Building></Item></ModOp></ModOps>')
    monkeypatch.setattr(engine, "collect_includes", original_collect)
    files3, ops3 = scanner.unit_extraction(unit)
    assert unit["content_hash"] != hash1
    assert "714" in engine.ET.tostring(ops3[0][1], encoding="unicode")


def test_incremental_hash_validation_defers_cached_modop_materialization(tmp_path, monkeypatch):
    unit_dir = tmp_path / "cache_unit"
    asset_dir = unit_dir / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (asset_dir / "assets.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList">'
        '<Item><Building>713</Building></Item></ModOp></ModOps>')
    scanner = engine.MenuScanner(cache=tmp_path / "cache")
    unit = {"dir": unit_dir, "relpath": "cache_unit"}
    files, original_ops = scanner.unit_extraction(unit)
    original_xml = engine.ET.tostring(original_ops[0][1], encoding="unicode")

    def forbidden_parse(*args, **kwargs):
        raise AssertionError("hash-only validation must not parse cached ModOps")

    monkeypatch.setattr(engine.ET, "fromstring", forbidden_parse)
    checked_files, deferred_ops = scanner.unit_extraction(unit, materialize=False)
    assert deferred_ops is None
    assert [p.relative_to(unit_dir).as_posix() for p in checked_files] == [
        p.relative_to(unit_dir).as_posix() for p in files]

    monkeypatch.undo()
    materialized = scanner.cached_operations(unit, checked_files)
    assert engine.ET.tostring(materialized[0][1], encoding="unicode") == original_xml


def test_operation_cache_excludes_modop_sibling_tail_text(tmp_path):
    unit_dir = tmp_path / "tail_cache_unit"
    asset_dir = unit_dir / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (asset_dir / "assets.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList">'
        '<Item><Building>713</Building></Item></ModOp> --&gt; </ModOps>')
    scanner = engine.MenuScanner(cache=tmp_path / "cache")
    unit = {"dir": unit_dir, "relpath": "tail_cache_unit"}
    files, operations = scanner.unit_extraction(unit)
    assert operations[0][1].tail == " --> "
    restored = scanner.cached_operations(unit, files)
    assert len(restored) == 1
    assert restored[0][1].tail is None
    assert restored[0][1].get("Type") == "add"


def test_inactive_duplicate_sources_are_never_parsed(tmp_path, monkeypatch):
    library = tmp_path / "library"
    old = library / "duplicate_old"
    active = library / "duplicate_active"
    for unit in (old, active):
        (unit / "data/config/export/main/asset").mkdir(parents=True)
    (old / "modinfo.json").write_text('{"ModID":"same_id","Version":"1.0"}')
    (active / "modinfo.json").write_text('{"ModID":"same_id","Version":"2.0"}')
    (old / "data/config/export/main/asset/assets.xml").write_text("<ModOps><broken>")
    (active / "data/config/export/main/asset/assets.xml").write_text("<ModOps/>")
    original = engine.collect_includes
    parsed = []

    def record_active(unit):
        assert unit["relpath"] != "duplicate_old"
        parsed.append(unit["relpath"])
        return original(unit)

    monkeypatch.setattr(engine, "collect_includes", record_active)
    scanner = engine.MenuScanner(
        library=library,
        vanilla=FIX / "menu_mechanisms.xml",
        out=tmp_path / "out",
        cache=tmp_path / "cache",
    )
    first = scanner.run()
    assert first["units_processed"] == 2
    assert parsed == ["duplicate_active"]
    old_row = next(row for row in first["final_outcomes"] if row["relpath"] == "duplicate_old")
    assert old_row["outcome"] == "skipped_inactive_duplicate"
    old_json = next((tmp_path / "out" / "mods").glob("duplicate_old_*.json"))
    assert json.loads(old_json.read_text())["content_hash"] is None

    parsed.clear()
    cached = scanner.run(incremental=True)
    assert cached["units_processed"] == 0
    assert parsed == []


def test_incremental_keeps_combined_state_and_recomposes_changed_units(tmp_path):
    library = tmp_path / "library"
    unit_dir = library / "incremental_mod"
    asset_dir = unit_dir / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (unit_dir / "modinfo.json").write_text('{"ModID":"incremental_mod"}')
    assets_xml = asset_dir / "assets.xml"
    assets_xml.write_text('<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>713</Building></Item></ModOp></ModOps>')
    vanilla = FIX / "menu_mechanisms.xml"
    out = tmp_path / "out"
    cache = tmp_path / "cache"
    scanner = engine.MenuScanner(library=library, vanilla=vanilla, out=out, cache=cache)
    scanner.run()
    combined = out / "combined/build_regions.json"
    first = combined.read_bytes()
    no_change = scanner.run(incremental=True)
    assert no_change["units_processed"] == 0
    assert combined.read_bytes() == first
    assets_xml.write_text('<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>713</Building></Item><Item><Building>714</Building></Item></ModOp></ModOps>')
    changed = scanner.run(incremental=True)
    assert changed["units_changed"] == 1
    fresh = engine.MenuScanner(library=library, vanilla=vanilla, out=tmp_path / "fresh_out", cache=tmp_path / "fresh_cache")
    fresh.run()
    for name in ("build_regions.json", "ornament_regions.json", "categories.json", "vanilla_base.json"):
        assert (out / "combined" / name).read_bytes() == (tmp_path / "fresh_out" / "combined" / name).read_bytes()


def test_incremental_comment_only_change_updates_hash_without_recomposition(tmp_path):
    library = tmp_path / "library"
    unit_dir = library / "incremental_mod"
    asset_dir = unit_dir / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (unit_dir / "modinfo.json").write_text('{"ModID":"incremental_mod"}')
    assets_xml = asset_dir / "assets.xml"
    assets_xml.write_text('<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>713</Building></Item></ModOp></ModOps>')
    out = tmp_path / "out"
    cache = tmp_path / "cache"
    scanner = engine.MenuScanner(library=library, vanilla=FIX / "menu_mechanisms.xml", out=out, cache=cache)
    scanner.run()
    combined_before = {p.name: p.read_bytes() for p in (out / "combined").glob("*.json")}
    row_path = next((out / "mods").glob("incremental_mod_*.json"))
    row_before = json.loads(row_path.read_text())

    assets_xml.write_text(assets_xml.read_text() + "<!-- comment only -->")
    changed = scanner.run(incremental=True)

    assert changed["units_changed"] == 1
    assert changed["units_processed"] == 0
    assert changed["outcomes"] == {"semantic_noop_cached": 1, "unchanged_cached": 0}
    row_after = json.loads(row_path.read_text())
    assert row_after["content_hash"] != row_before["content_hash"]
    row_before.pop("content_hash")
    row_after.pop("content_hash")
    assert row_after == row_before
    assert {p.name: p.read_bytes() for p in (out / "combined").glob("*.json")} == combined_before


def test_incremental_recomposes_when_vanilla_menu_hash_changes(tmp_path):
    library = tmp_path / "library"
    unit_dir = library / "incremental_mod"
    asset_dir = unit_dir / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (unit_dir / "modinfo.json").write_text('{"ModID":"incremental_mod"}')
    (asset_dir / "assets.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList">'
        '<Item><Building>713</Building></Item></ModOp></ModOps>')
    vanilla = tmp_path / "vanilla.xml"
    vanilla.write_text((FIX / "menu_mechanisms.xml").read_text())
    out = tmp_path / "out"
    cache = tmp_path / "cache"
    scanner = engine.MenuScanner(library=library, vanilla=vanilla, out=out, cache=cache)
    scanner.run()

    vanilla.write_text(vanilla.read_text().replace(
        "</BuildingList>", "<Item><Building>717</Building></Item></BuildingList>", 1))
    refreshed = scanner.run(incremental=True)
    assert refreshed["vanilla_changed"] is True
    assert refreshed["units_changed"] == 0
    assert refreshed["units_processed"] == 1
    leaves = {row["GUID"] for rows in json.loads((out / "combined/build_regions.json").read_text()).values()
              for row in rows}
    assert "717" in leaves

    fresh = engine.MenuScanner(library=library, vanilla=vanilla, out=tmp_path / "fresh_out",
                               cache=tmp_path / "fresh_cache")
    fresh.run()
    for name in ("build_regions.json", "ornament_regions.json", "categories.json", "vanilla_base.json"):
        assert (out / "combined" / name).read_bytes() == (tmp_path / "fresh_out" / "combined" / name).read_bytes()


def test_complete_output_tree_is_deterministic_across_runs(tmp_path):
    library = tmp_path / "library"
    unit_dir = library / "deterministic_mod"
    asset_dir = unit_dir / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (unit_dir / "modinfo.json").write_text('{"ModID":"deterministic_mod"}')
    (asset_dir / "assets.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList">'
        '<Item><Building>718</Building></Item></ModOp></ModOps>')
    vanilla = FIX / "menu_mechanisms.xml"
    outputs = []
    reports = []
    for index in (1, 2):
        out = tmp_path / f"out_{index}"
        scanner = engine.MenuScanner(library, vanilla, out, tmp_path / f"cache_{index}")
        reports.append(scanner.run())
        outputs.append({p.relative_to(out).as_posix(): p.read_bytes()
                        for p in out.rglob("*") if p.is_file()})

    assert all("elapsed_seconds" in report for report in reports)
    assert outputs[0] == outputs[1]
    coverage = json.loads(outputs[0]["coverage.json"])
    assert "elapsed_seconds" not in coverage


def test_output_tree_deterministic_across_process_hash_seeds(tmp_path):
    library = tmp_path / "library"
    unit_dir = library / "hash_seed_mod"
    asset_dir = unit_dir / "data/config/export/main/asset"
    asset_dir.mkdir(parents=True)
    (unit_dir / "modinfo.json").write_text('{"ModID":"hash_seed_mod"}')
    (asset_dir / "assets.xml").write_text(
        '<ModOps><ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList">'
        '<Item><Building>718</Building></Item></ModOp></ModOps>')

    engine_path = SRC / "menu_scanner" / "engine.py"
    output_trees = []
    for seed in ("17", "29"):
        out = tmp_path / f"process_out_{seed}"
        cache = tmp_path / f"process_cache_{seed}"
        environment = os.environ.copy()
        environment["PYTHONHASHSEED"] = seed
        subprocess.run(
            [sys.executable, "-I", str(engine_path), "--library", str(library),
             "--vanilla", str(FIX / "menu_mechanisms.xml"), "--out", str(out),
             "--cache", str(cache)],
            check=True, capture_output=True, text=True, env=environment)
        output_trees.append({p.relative_to(out).as_posix(): p.read_bytes()
                             for p in out.rglob("*") if p.is_file()})

    assert output_trees[0] == output_trees[1]


def test_inactive_duplicate_unit_is_skipped_from_combined_menu(tmp_path):
    library = tmp_path / "library"; vanilla = tmp_path / "vanilla"; out = tmp_path / "out"
    vanilla.mkdir()
    (vanilla / "assets.xml").write_text((FIX / "menu_mechanisms.xml").read_text())
    for name, version, operations in (
        ("duplicate_low", "1.0", '<ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>735</Building></Item></ModOp>'),
        ("duplicate_high", "2.0", '<ModOp Type="add" GUID="700" Path="Values/ConstructionCategory/BuildingList"><Item><Building>736</Building></Item></ModOp>'),
    ):
        unit = library / name; asset_dir = unit / "data/config/export/main/asset"; asset_dir.mkdir(parents=True)
        (unit / "modinfo.json").write_text(json.dumps({"ModID": "duplicate", "ModName": name, "Version": version}))
        (asset_dir / "assets.xml").write_text(f"<ModOps>{operations}</ModOps>")
    report = engine.MenuScanner(library, vanilla / "assets.xml", out, tmp_path / "cache").run()
    rows = {row["relpath"]: row for row in (json.loads(path.read_text()) for path in (out / "mods").glob("*.json"))}
    assert rows["duplicate_low"]["outcome"] == "skipped_inactive_duplicate"
    assert rows["duplicate_high"]["regions"]["Mod2"] == ["736"]
    combined = json.loads((out / "combined/build_regions.json").read_text())
    leaves = {row["GUID"] for region in combined.values() for row in region}
    assert "736" in leaves and "735" not in leaves
    assert report["units_processed"] == 2


def test_version_drift_live_copy_lands_in_new_world_master_and_enclave_hide_sets(tmp_path):
    fixture = FIX / "version_drift"
    library = fixture / "library"
    live = fixture / "live"
    vanilla = fixture / "vanilla.xml"
    out = tmp_path / "scan"
    cache = tmp_path / "cache"
    report = engine.MenuScanner(
        library=library, vanilla=vanilla, out=out, cache=cache,
        live_roots=[live],
    ).run()

    rows = {}
    for path in (out / "mods").glob("*.json"):
        row = json.loads(path.read_text())
        rows[(row["mod_id"], row["relpath"])] = row
    # The installed copy outranks the stale library copy even at the same
    # version (the nested After Other Mods helper is 0.2.1 in both).
    nested = [row for (mod_id, relpath), row in rows.items()
              if mod_id == "natoncy_return_to_the_orient_after_other_mods"]
    active = [row for row in nested if row.get("outcome") != "skipped_inactive_duplicate"]
    assert len(active) == 1 and active[0]["relpath"] == (
        "6129743/[Addon] Return to the Orient/Natoncy_orient_after_other_mods")
    assert any(row.get("outcome") == "skipped_inactive_duplicate" for row in nested)
    # The 0.7.0 root outranks the 0.6.2 library snapshot by version.
    root = [row for (mod_id, _), row in rows.items()
            if mod_id == "natoncy_return_to_the_orient"
            and row.get("outcome") != "skipped_inactive_duplicate"]
    assert len(root) == 1 and root[0]["version"] == "0.7.0"

    expected = {"1500040200", "1500040201", "1500040202", "1404003215"}
    combined = json.loads((out / "combined/build_regions.json").read_text())
    assert expected <= {row["GUID"] for row in combined["Colony01"]}

    master_dir = tmp_path / "master"
    master.build(
        out, master_dir, vanilla, library,
        component_dir=tmp_path / "no_component",
        colony_config=tmp_path / "no_colony.json",
    )
    master_doc = json.loads((master_dir / "Colony01.json").read_text())
    assert expected <= set(master_doc["hide_set"])

    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))
    import generate

    registry = {
        "schema_version": 1,
        "library": {"mod_id": "test_lib", "version": "0.1.0"},
        "menu_asset": {
            "guid": "25000035",
            "name": "ConstructionMenu",
            "region_keys": ["Moderate", "Colony01", "Arctic", "Africa"],
        },
        "global_keep_unlocked": [],
        "regions": {
            "Moderate": {
                "display_name": "Old World",
                "menu_items": [],
                "menu_items_complete": True,
            },
            "Colony01": {
                "display_name": "New World",
                "menu_items": sorted(master_doc["hide_set"], key=int),
                "menu_items_complete": True,
            },
            "Arctic": {
                "display_name": "Arctic",
                "menu_items": [],
                "menu_items_complete": True,
            },
            "Africa": {
                "display_name": "Enbesa",
                "menu_items": [],
                "menu_items_complete": True,
            },
        },
        "sessions": [
            {
                "mod_id": "enclave_" + guid, "mod_name": "Enclave " + guid,
                "session_guid": guid, "session_name": "Enclave " + guid,
                "region": "Colony01", "script_prefix": "e" + guid,
                "categories": ["90000" + guid[-1]], "items": [],
                "keep_unlocked": [], "placeholder": False,
            }
            for guid in ("101", "102")
        ],
    }
    policy = generate.build_policy(registry, source="<fixture>")
    assert len(policy.sessions) == 2
    for session in policy.sessions:
        assert expected <= set(policy.hide_set(session))

