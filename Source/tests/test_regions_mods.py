"""Tests for the per-region and per-mod data files.

The region files are hand-maintained (`base_items`, `curated`, metadata and
vanilla sessions); the mods files are scanner output (`regions` and
`provenance`). The generator derives `menu_items` from both. Nothing here
reads the game install or launches the game.
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import emit  # noqa: E402
import generate  # noqa: E402
import scan  # noqa: E402

REGISTRY = ROOT / "configs" / "registry.json"
REGIONS = ROOT / "configs" / "regions"
MODS = ROOT / "configs" / "mods"
SESSIONS = ROOT / "configs" / "sessions"
OUT = ROOT.parent / "Mod"
MENU_TOTALS = {
    "Moderate": 2446,
    "Colony01": 1418,
    "Arctic": 470,
    "Africa": 790,
    "Mod2": 542,
    "Mod3": 273,
}


def region_file(key):
    return json.loads((REGIONS / f"{key}.json").read_text(encoding="utf-8"))


def mod_union(region_key):
    values: set[str] = set()
    for path in sorted(MODS.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        values |= {str(g) for g in data["regions"].get(region_key, [])}
    return values


def temp_tree(tmp: str) -> Path:
    """A throwaway registry beside copies of the real region/mods/session data."""
    root = Path(tmp)
    shutil.copyfile(REGISTRY, root / "registry.json")
    shutil.copytree(REGIONS, root / "regions")
    shutil.copytree(MODS, root / "mods")
    shutil.copytree(SESSIONS, root / "sessions")
    return root


class RegionFilesTest(unittest.TestCase):
    def test_six_region_files_load_with_every_field(self):
        entries = generate.load_region_files(REGIONS)
        self.assertEqual(
            set(entries),
            {"Moderate", "Colony01", "Arctic", "Africa", "Mod2", "Mod3"},
        )
        for key, entry in entries.items():
            for field in generate.REGION_FILE_FIELDS:
                self.assertIn(field, entry, f"{key}: {field}")
            self.assertEqual(entry["menu_key"], key)
            self.assertIs(entry["menu_items_complete"], True)

    def test_base_items_match_the_imported_presets(self):
        self.assertEqual(len(region_file("Moderate")["base_items"]), 150)
        self.assertEqual(len(region_file("Colony01")["base_items"]), 123)
        self.assertEqual(len(region_file("Arctic")["base_items"]), 36)
        self.assertEqual(len(region_file("Africa")["base_items"]), 65)
        self.assertEqual(region_file("Mod2")["base_items"], [])
        self.assertEqual(region_file("Mod3")["base_items"], [])

    def test_curated_and_never_unlock_live_in_the_region_file(self):
        self.assertEqual(region_file("Moderate")["curated"], [])
        self.assertEqual(region_file("Moderate")["never_unlock"], ["2100118243"])
        self.assertEqual(len(region_file("Colony01")["curated"]), 1)
        self.assertEqual(region_file("Colony01")["never_unlock"], ["2100118246"])


class ModsFilesTest(unittest.TestCase):
    def test_one_file_per_source_mod(self):
        ids = {
            json.loads(path.read_text(encoding="utf-8"))["mod_id"]
            for path in MODS.glob("*.json")
        }
        self.assertEqual(
            ids,
            {
                'A_Modified_Ornaments_Tab', 'A_World_of_flavours', 'Antique_Ornaments',
                'Archibalds_Castle', 'Arktis_Ornamente', 'Automotive_Industry',
                'BigBettyOnWater', 'Buildable_Monument', 'CheatMenu', 'Cheat_Menu',
                'City_Cobbler_aw', 'Desalination', 'Different_powerplants',
                'DiploActions_Serp', 'DiplomacyExpansionSabotage_Serp',
                'Drakkam_new_population_Merchants', 'Early_Research_more_Serp',
                'FamTaubeLexy_NewWorldHotels', 'Farmer_School', 'Fe_Be_Ce_MU',
                'Fire_Station_MU', 'Fishboss_Metropolic', 'Fishboss_Oldtown',
                'Flavours_and_spices_Vol_1_A_southern_delight', 'Ford_T',
                'Gameplay_02_Combat_Overhaul_AI', 'Gameplay_Nitraria_A_saltpeter_story',
                'Gas_Fracking_NW_Mortimer', 'Gas_Fracking_OW_Mortimer',
                'Gas_Fuel_ENB_Mortimer', 'Gas_Fuel_NW_Mortimer', 'Gas_Fuel_OW_Mortimer',
                'GoldOreMine_OW', 'Green_Energy', 'Hackner_ArcticAirshipPlatformEnhanced',
                'Hackner_EnbesaMailIntegration', 'Hadleys_AllWorld_CommuterPiers',
                'Hadleys_Hafenkraftwerke', 'Harbor_Crates', 'Harry_s_Pottery',
                'Historic_Harbour', 'Hospital_MU', 'Imperio_Handelskammer', 'Imperio_Schiffswerft_2_0',
                'Industrial_Ornaments_TurTur', 'IndustrializedLowTierProduction',
                'Intetsch_BBNW', 'Intetsch_LubricantneuOW', 'JDG_02_build_on_the_water',
                'JDG_02_where_is_my_bus', 'JDG_06_quay_system_fc', 'JDG_06_quay_system_fc_2',
                'JungleExpeditionOrnaments', 'LandDepot_Serp', 'Landflak', 'Lux_et_Industria',
                'MAUG_Tagebau', 'MP_Fertilizer_OW_Enbesa', 'Marble_Slabs_Drakkam',
                'Marketplaces_MU', 'Maug_Das_Windkraftwerk', 'Maug_Lehmgruben_bebauen',
                'Maug_Mod_1800_1_55', 'Maug_Mod_1800_Arktis_1_35',
                'Maug_Mod_1800_Arktis_Pendlerflughafen_1_01',
                'Maug_Mod_1800_Atomkraftwerk_1_12', 'Maug_Mod_1800_Baumaterial_NW_1_01',
                'Maug_Mod_1800_Enbeas_1_02', 'Maug_Mod_1800_Plastik_glasses_1_0',
                'Maug_Mod_1800_Zusatzliche_Produktionsgebaude_1_4',
                'Maug_Mod_1800_kraftwerke_1_31', 'Maug_Mod_1800_more_Oilstationen_1_21',
                'Maug_Mod_1800_zierbuildings_1_90', 'Mayan_Treasures', 'More_Oilstations',
                'Mugges_Missing_Ornaments', 'Nature_Ornaments_Mod_city_landscaping',
                'NewHorizons', 'NewWorldDocklands', 'Newspaper_Printing_Company_AW',
                'Old_World_Cathedral', 'OrchardRework', 'Ornament_Mania_MU',
                'Ornamental_Restaurant_Bar_Cafe', 'Ornaments_Imperial_Cities',
                'PamboS_ConcreteStreet', 'Pet_Needs_For_Residents', 'Police_Station_MU', 'Rails_Related_MU',
                'RickyTaludas_OWHacienda', 'Rockefellers_Dream_MU', 'Sabotage_Serp',
                'School_New_World', 'Skyline_New_Era_MU', 'Small_Socket_Buildings_schwubbe',
                'Spice_AIShipyard', 'Spice_ArcticQuay', 'Spice_Cargostorage',
                'Spice_CityOrnaments', 'Spice_ClayCovers', 'Spice_CommuterAfrica',
                'Spice_CommuterArctic', 'Spice_CommuterNewWorld', 'Spice_ConstructionSites',
                'Spice_Docklands', 'Spice_FencedTrees', 'Spice_Harborlife', 'Spice_OilPier',
                'Spice_Palace', 'Spice_PlazaDecoration', 'Spice_PlazaStreets',
                'Spice_WorkerOrnaments', 'Spice_WorldFairOrnaments', 'Streets_Unified',
                'TaludasKurilaLordys_TrueJamExperience', 'Taludas_ArcticZoo',
                'Taludas_ArtistasNeedTouristBuildings', 'Taludas_CoffeeTobaccoEnbesa_modio',
                'Taludas_HalloweenDecorations', 'Taludas_HighLifeSouvenirs',
                'Taludas_NewWorldExpanded_Mayabeque', 'Taludas_TheWholesomeHaciendaHaul',
                'Taludas_VanillaRiverSlotBuildingsNW', 'Taludas_VanillaRiverSlotBuildingsOW',
                'Taludas_ZooMuseumBotanicalGardenInEnbesa', 'Tisogno_AnnoArts',
                'Tisogno_FunnyShips', 'Tisogno_GarbageCollection', 'Tisogno_Headquarter',
                'Tisogno_HoraiTourism', 'Tisogno_Munchausen', 'Tisogno_WateringEnbesa',
                'Tourists_Alternativ_Buildings_MU', 'Townhall_Monument',
                'Trainstations_Hotels', 'WalGier_Hafengebiet_Enbesa', 'Walnut_Workshop',
                'Worlds_New_Depots_MU', 'Xobra_More_Socket_Buildings',
                'altmarkwilly_Ornamental_tunnel_with_waterfall', 'ancient_shores',
                'arctic_fish_smokery_kurila', 'arctic_fishery_kurila', 'arctic_harbour_kurila',
                'arctic_harbourmaster_kurila', 'arctic_heater_upgrade_kurila',
                'arctic_mine_menu_kurila', 'arctic_repair_crane_kurila', 'arctic_ropes_kurila',
                'biscuit_works_kurila', 'black_tea', 'bourse', 'buildable_residences',
                'cable_works_kurila', 'central_hall', 'chemical_works_kurila',
                'chocolate_works_kurila', 'city_bakery_aw', 'city_butcher', 'city_hall',
                'cloth_works_kurila', 'compost_fertilizer', 'diagonal_harbor',
                'diagonal_road_and_paving_edges', 'districts_dev_spike',
                'drink_works_1_kurila', 'drink_works_2_kurila', 'dynamite_storage_kurila',
                'early_game_kurila', 'electricity_for_new_horizons', 'enbesa_bakery_kurila',
                'enbesa_car_station_kurila', 'enbesa_cheese_dairy_kurila',
                'enbesa_food_works_kurila', 'enbesa_incense_kurila', 'enbesa_orchards_kurila',
                'enbesa_ropes_kurila', 'farm_modules_kurila', 'fertiliser_works_kurila',
                'fish_oil_plus', 'gas_works', 'goulash_works_kurila', 'gymnasium_school',
                'hadley_hafenmagazine_all_regions', 'hadley_zentralmagazin_aw_nw_ar_en',
                'harbour_service_overhaul_kurila', 'horai_barrels_kurila',
                'horai_mail_integration_kurila', 'horai_ropes_kurila', 'horai_salt_kurila',
                'horai_schnapps_kurila', 'horai_soap_kurila', 'horai_tools_kurila',
                'husky_sled_revision_kurila', 'industrial_site_trains_and_rails',
                'industrial_sites', 'industrial_sites_quarries', 'industrial_sites_workshops',
                'jakob_Nates_Windmill', 'jakob_biogas', 'jakob_city_variations',
                'jakob_compact_menus', 'jakob_diagonal_ornaments', 'jakob_diagonal_residences',
                'jakob_docklands_gate', 'jakob_industrial_cities', 'jakob_modular_factories',
                'jakob_new_world_cities', 'jakob_pescatarians', 'jakob_power_plants',
                'jakob_small_post', 'jakob_terraced_houses', 'jewelry_works_kurila',
                'job_advertisements_kurila', 'khobs_new_world_shipyard', 'khobs_nw_downtown',
                'land_quay_street_kurila', 'lion053_Culture_Modules_as_Ornaments',
                'lion053_Enbesa_Tourism', 'lion053_Local_Department_Variation_Knights_Castle',
                'lion053_Ornamental_Residences', 'lion053_Ornamental_Trains',
                'lion053_Safari_to_Old_Enbesa', 'lion053_downtown', 'lion053_ow_chapels',
                'lion053_ow_chocolate_production', 'lion053_paper_mill_ow',
                'liqueur_recipes_kurila', 'merge_tabs_jakob', 'military_attention',
                'military_attention_legendary_ai', 'military_attention_pirates',
                'military_attention_ships', 'mod_adjustments_extended_enbesa_kurila',
                'mod_adjustments_new_docklands_kurila',
                'mod_adjustments_production_works_kurila',
                'mrrobert_rantian_imperium_ornaments',
                'municipal_theatre', 'music_to_my_ears', 'national_civic_hall',
                'natoncy_return_to_the_orient', 'new_world_cathedral',
                'new_world_seat_of_power', 'nw_ropes_kurila', 'nw_steel_beams',
                'open_pit_mines', 'orchards_kurila', 'ow_cheese_jakob', 'ow_commercial_jakob',
                'ow_music_school_jakob', 'ow_orchard_list_kurila', 'ow_ropes_jakob',
                'ow_sardines_jakob', 'ow_seafood_jakob', 'ow_suits_jakob', 'ow_tea_jakob',
                'pineapple_luxury_good', 'post_offices', 'public_service_overhaul_kurila',
                'queens_clocktower', 'sandwich_recipes_kurila',
                'shared_DifficultySettings_Serp', 'shared_beer_brewery_kurila',
                'shared_goods_gunpowder', 'shared_lubricant_works_kurila',
                'shared_schnapps_kurila', 'shared_small_elevator_factory_lion053',
                'shared_steam_boiler_khobs', 'shared_strategic_harbour',
                'smoked_fish_recipes_kurila', 'sternwarte',
                'street_trees_and_mediterranean_foliage', 'subway_network_lion053',
                'sulphur_works_kurila', 'swiss_food', 'tanning_works_kurila', 'uraniummine',
                'votive_church', 'war_effort', 'white_and_cold', 'work_horse_stables',
            },
        )

    def test_defining_mods_carry_their_own_region_and_base_insertions(self):
        # The cross-region point: NewHorizons fills Mod2 and also inserts into
        # Moderate; Return to the Orient fills Mod3 and inserts into the base
        # regions.
        new_horizons = json.loads(
            (MODS / "NewHorizons.json").read_text(encoding="utf-8"))
        self.assertEqual(len(new_horizons["regions"]["Mod2"]), 333)
        self.assertEqual(len(new_horizons["regions"]["Moderate"]), 20)
        orient = json.loads(
            (MODS / "natoncy_return_to_the_orient.json").read_text(
                encoding="utf-8"))
        self.assertEqual(len(orient["regions"]["Mod3"]), 273)
        for key in ("Moderate", "Colony01", "Arctic", "Africa", "Mod2"):
            self.assertIn(key, orient["regions"])

    def test_the_mods_merge_reproduces_every_menu(self):
        data = generate.load_registry_data(REGISTRY)
        self.assertEqual(
            {key: len(region["menu_items"])
             for key, region in data["regions"].items()},
            MENU_TOTALS,
        )
        for key, region in data["regions"].items():
            source = region_file(key)
            union = (
                {str(g) for g in source["base_items"]}
                | {str(g) for g in source["curated"]}
                | mod_union(key)
            )
            self.assertEqual(set(region["menu_items"]), union, key)

    def test_provenance_maps_every_guid_to_a_source_path(self):
        for path in sorted(MODS.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(set(data["provenance"]),
                             {g for guids in data["regions"].values()
                              for g in guids})
            for value in data["provenance"].values():
                self.assertTrue(value)


class ScannedCoverageTest(unittest.TestCase):
    def test_every_scanned_guid_reaches_its_region_menu(self):
        # SBR-3: a mods file that silently fails to reach the hide set would
        # leave that mod's menu entries visible inside another session. For
        # every committed mods file and every region it names, each listed
        # GUID must be in that region's derived menu_items.
        data = generate.load_registry_data(REGISTRY)
        files = sorted(MODS.glob("*.json"))
        self.assertTrue(files, "no mods files to check")
        for path in files:
            mod = json.loads(path.read_text(encoding="utf-8"))
            for region_key, guids in mod.get("regions", {}).items():
                menu = set(data["regions"][region_key]["menu_items"])
                missing = [guid for guid in guids if guid not in menu]
                self.assertFalse(
                    missing,
                    f"{path.name} -> {region_key} missing from menu_items: "
                    f"{missing}")

    def test_a_guid_in_more_than_one_region_is_a_warning(self):
        # A GUID may legitimately be inserted into several regions, so the
        # generator reports it at build time rather than failing.
        data = generate.load_registry_data(REGISTRY)
        policy = generate.build_policy(data, source=str(REGISTRY))
        self.assertTrue(policy.warnings)
        self.assertIn("appear in more than one region", policy.warnings[0])
        self.assertIn("WARNING:", generate.render_report(policy))


class MergeTest(unittest.TestCase):
    def test_a_duplicate_item_in_two_mods_is_fatal_with_both_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = temp_tree(tmp)
            streets = json.loads(
                (root / "mods" / "Streets_Unified.json").read_text(
                    encoding="utf-8"))
            duplicate = {
                "mod_id": "duplicate_mod",
                "version": "1.0",
                "regions": {
                    "Colony01": list(streets["regions"]["Colony01"]),
                },
                "provenance": {
                    guid: "synthetic" for guid in streets["regions"]["Colony01"]
                },
            }
            (root / "mods" / "duplicate_mod.json").write_text(
                json.dumps(duplicate, indent=2) + "\n", encoding="utf-8")
            with self.assertRaises(generate.PolicyError) as caught:
                generate.load_registry_data(root / "registry.json")
            message = str(caught.exception)
            self.assertIn("duplicate item", message)
            self.assertIn("Streets_Unified.json", message)
            self.assertIn("duplicate_mod.json", message)

    def test_removing_a_mod_file_drops_its_items(self):
        # One NewHorizons GUID in Mod2 and one in Moderate.
        item = "25871"
        base_item = None
        new_horizons = json.loads(
            (MODS / "NewHorizons.json").read_text(encoding="utf-8"))
        if new_horizons["regions"].get("Moderate"):
            base_item = new_horizons["regions"]["Moderate"][0]
        with tempfile.TemporaryDirectory() as tmp:
            root = temp_tree(tmp)
            before = generate.load_registry_data(root / "registry.json")
            self.assertIn(item, before["regions"]["Mod2"]["menu_items"])
            (root / "mods" / "NewHorizons.json").unlink()
            after = generate.load_registry_data(root / "registry.json")
            self.assertNotIn(item, after["regions"]["Mod2"]["menu_items"])
            if base_item is not None:
                self.assertIn(base_item,
                              before["regions"]["Moderate"]["menu_items"])
                self.assertNotIn(base_item,
                                 after["regions"]["Moderate"]["menu_items"])
            # Removing one provider drops exactly that provider's items and
            # leaves the rest of the region intact. New Horizons now also
            # contributes to Colony01, so subtract its own list.
            nh_colony = {
                str(g) for g in new_horizons["regions"].get("Colony01", [])
            }
            self.assertEqual(
                set(after["regions"]["Colony01"]["menu_items"]),
                set(before["regions"]["Colony01"]["menu_items"]) - nh_colony,
            )

    def test_a_curated_item_stays_and_is_not_forced_into_a_mods_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = temp_tree(tmp)
            arctic_path = root / "regions" / "Arctic.json"
            arctic = json.loads(arctic_path.read_text(encoding="utf-8"))
            arctic["curated"].append("8880001")
            arctic_path.write_text(
                json.dumps(arctic, indent=2) + "\n", encoding="utf-8")
            data = generate.load_registry_data(root / "registry.json")
            self.assertIn("8880001", data["regions"]["Arctic"]["menu_items"])
            for path in (root / "mods").glob("*.json"):
                mod = json.loads(path.read_text(encoding="utf-8"))
                for guids in mod["regions"].values():
                    self.assertNotIn("8880001", guids)

    def test_session_owned_items_never_enter_a_region_menu(self):
        session = json.loads(
            (SESSIONS / "land_of_harvests.json").read_text(encoding="utf-8"))
        owned = {
            str(g) for field in ("categories", "items")
            for g in session[field]
        }
        # The committed scanner output carries none of them.
        for path in MODS.glob("*.json"):
            mod = json.loads(path.read_text(encoding="utf-8"))
            for guids in mod["regions"].values():
                self.assertFalse(owned & {str(g) for g in guids}, path.name)
        # And the merge drops one even if a mod file wrongly lists it.
        with tempfile.TemporaryDirectory() as tmp:
            root = temp_tree(tmp)
            inject = {
                "mod_id": "inject_mod",
                "version": "1.0",
                "regions": {"Colony01": sorted(owned)},
                "provenance": {guid: "synthetic" for guid in owned},
            }
            (root / "mods" / "inject_mod.json").write_text(
                json.dumps(inject, indent=2) + "\n", encoding="utf-8")
            data = generate.load_registry_data(root / "registry.json")
            self.assertFalse(
                owned & set(data["regions"]["Colony01"]["menu_items"]))

    def test_the_vanilla_session_mapping_is_preserved(self):
        data = generate.load_registry_data(REGISTRY)
        by_guid = {entry["guid"]: entry for entry in data["vanilla_sessions"]}
        self.assertEqual(
            by_guid["180023"]["region"], "Moderate")
        self.assertEqual(by_guid["110934"]["region"], "Moderate")
        self.assertEqual(by_guid["180025"]["region"], "Colony01")
        self.assertEqual(by_guid["112132"]["region"], "Africa")
        self.assertEqual(by_guid["180045"]["region"], "Arctic")
        self.assertEqual(len(by_guid), 5)
        # The emitter's trigger order is stable regardless of region order.
        self.assertEqual(
            [entry["guid"] for entry in data["vanilla_sessions"]],
            ["180023", "180025", "112132", "180045", "110934"],
        )


class OrderingTest(unittest.TestCase):
    def test_the_merge_is_deterministic(self):
        first = generate.load_registry_data(REGISTRY)
        second = generate.load_registry_data(REGISTRY)
        self.assertEqual(
            json.dumps(first, sort_keys=True),
            json.dumps(second, sort_keys=True),
        )
        for key, region in first["regions"].items():
            self.assertEqual(
                region["menu_items"],
                sorted(region["menu_items"], key=lambda g: (int(g), g)),
                key,
            )

    def test_the_rendered_mods_files_are_byte_identical_across_runs(self):
        result = {
            "region_keys": ["Moderate", "Colony01"],
            "mods": [{"mod_id": "b_mod", "version": "1.0", "path": "/b"},
                     {"mod_id": "a_mod", "version": "1.0", "path": "/a"}],
            "regions": {
                "Moderate": {
                    "from_scan_detail": [
                        {"guid": "20", "source_mod": "b_mod",
                         "source_file": "/b/x.xml"},
                        {"guid": "3", "source_mod": "a_mod",
                         "source_file": "/a/x.xml"},
                    ],
                },
                "Colony01": {
                    "from_scan_detail": [
                        {"guid": "10", "source_mod": "a_mod",
                         "source_file": "/a/y.xml"},
                    ],
                },
            },
        }
        first = scan.render_mod_files(result)
        second = scan.render_mod_files(result)
        self.assertEqual(first, second)
        # Files sort by ModID, region lists by region order, GUIDs numerically.
        self.assertEqual(sorted(first), ["a_mod.json", "b_mod.json"])
        self.assertEqual(
            json.loads(first["a_mod.json"])["regions"],
            {"Moderate": ["3"], "Colony01": ["10"]},
        )


class EmittedBehaviourTest(unittest.TestCase):
    def fresh(self):
        data = generate.load_registry_data(REGISTRY)
        policy = generate.build_policy(data, source=str(REGISTRY))
        return data, policy

    def test_two_emissions_are_byte_identical(self):
        first_data, first_policy = self.fresh()
        second_data, second_policy = self.fresh()
        first = emit.plan_emission(
            first_data, first_policy, vanilla_guids=set())
        second = emit.plan_emission(
            second_data, second_policy, vanilla_guids=set())
        self.assertEqual(first.outputs, second.outputs)

    def test_the_emitted_mod_differs_only_in_the_registry_hash(self):
        data, policy = self.fresh()
        emission = emit.plan_emission(data, policy, vanilla_guids=set())
        for relative, text in emission.outputs.items():
            committed = (OUT / relative).read_text(encoding="utf-8")
            current = [
                line for line in committed.splitlines()
                if "REGISTRY_HASH" not in line
            ]
            generated = [
                line for line in text.splitlines()
                if "REGISTRY_HASH" not in line
            ]
            self.assertEqual(generated, current, relative)
        # The registry hash is the one value allowed to move. It must be
        # present, and the three scripts must agree on it.
        lua_files = [
            rel for rel in emission.outputs if rel.endswith(".lua")
        ]
        self.assertEqual(len(lua_files), 3)
        hashes: set[str] = set()
        for relative in lua_files:
            for line in emission.outputs[relative].splitlines():
                if line.strip().startswith("local REGISTRY_HASH"):
                    hashes.add(line.strip())
        self.assertEqual(len(hashes), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
