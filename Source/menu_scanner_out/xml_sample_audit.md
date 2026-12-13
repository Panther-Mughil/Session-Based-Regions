# Hand-verified XML sample — 2026-12-13

## Scope and limits

- **CONFIRMED** — The sample is the first 30 units in `speed_sample_60_manifest.json`, selected by the recorded menu-change score. Input evidence below was read from the original `Mod-Library/`; the initial outcomes came from staged 60-unit run `changed_60_2026_12_13/`. Cheat Menu's row was corrected using a fresh targeted `--unit` output in `target_cheat_menu_current/`.
- **CONFIRMED** — For each active unit with emitted additions, every unique emitted GUID occurs in one of that unit's loader-included XML files. The counts are unique GUIDs, so an item emitted in several regions is counted once.
- **CONFIRMED** — Inactive duplicate rows were checked against their `modinfo.json` ModID/version and the full-library duplicate selection; their menu XML is present but the loader selects the named active provider.
- **CONFIRMED** — `cheat-menu` has menu-looking XML files, but no loader `assets.xml` root resolves for that unit, so the scanner records `skipped_no_assets_xml`.
- **CONFIRMED** — The first sample below was a direct-source presence/outcome audit and did not prove whole-library completeness. The supplemental current run below adds 30 distinct active ModIDs and traces their emitted leaf additions to direct XML references or reachable category ancestry; this satisfies the owner's 30+ unit hand-check item. **UNVERIFIED** — Whole-library completeness and whole-library equivalence remain pending.

## Unit evidence

| # | Unit | Scanner outcome / unique emitted GUIDs found in included XML | Direct XML evidence |
|---:|---|---|---|
| 1 | `ornament-mania-mu` | **CONFIRMED** — applied; 324/324 | `data/config/export/main/asset/ornaments_bright_harvest_harbor_nw.include.xml:22` contains emitted GUID `1337505853`. |
| 2 | `merchants` | **CONFIRMED** — applied; 144/144 | `data/config/export/main/asset/Vanilla_Modifications/Vanilla.buildings.include.xml:27` contains emitted GUID `454`; menu operations are in `Merchant.menu.include.xml:6`. |
| 3 | `military-attention-logistics-and-population` | **CONFIRMED** — applied; 111/111 | `data/config/export/main/asset/assets.xml:52` contains emitted GUID `1742100001`; menu insertion operations begin at `data/hier0nimus/military-construction-menu/assets.include.xml:8`. |
| 4 | `compact-menus-jakob` | **CONFIRMED** — applied; 36/36 | `data/config/export/main/asset/ow-groups.include.xml:517` contains emitted GUID `100780`; related menu edits are included from `cleanups.include.xml`. |
| 5 | `jakobs-industrial-cities/jakob_compact_menus` | **CONFIRMED** — inactive duplicate; 0 emitted | `modinfo.json` declares ModID `jakob_compact_menus`, version `3.1.3`; full-library discovery selects `compact-menus-jakob`. |
| 6 | `noblesse-oblige` | **CONFIRMED** — applied; 54/54 | `data/config/export/main/asset/assets.xml:2247` contains emitted GUID `500912`. |
| 7 | `white-and-cold` | **CONFIRMED** — applied; 85/85 | `data/config/export/main/asset/assets.xml:61` contains emitted GUID `1742004102`; menu edits are in `data/hier0nimus/construction-menu/assets.include.xml:10`. |
| 8 | `military-clash-beta` | **CONFIRMED** — applied; 7/7 | `data/hier0nimus/assets.include.pools.xml:166` contains emitted GUID `636`; construction-menu operations are in `assets.include.construction.menu.xml`. |
| 9 | `cheat-menu` | **CONFIRMED** — applied; 827 unique emitted GUIDs (870 region/mode references) in the current output | The loader root `data/config/export/main/asset/assets.xml:16-24` includes the menu files. Its 26 logged operations match all final22 base leaf additions exactly (zero missing/extra): Africa 558, Arctic 10, Colony01 68, Moderate 122; the 92 category attachments are separate. `donny/add_menu.xml:51-69` adds vanilla category `500069` under Africa; vanilla `assets.xml:2375969-2376000` links it to `501488`, whose BuildingList includes `102466` at `assets.xml:2376547-2376559`. The earlier claim that no loader root resolved was incorrect; the root exists and is loaded. |
| 10 | `fe-be-ce-mu` | **CONFIRMED** — applied; 1/1 | `data/config/export/main/asset/graveyard_ornaments_land_all.include.xml:63` contains emitted GUID `1337506993`; the included menu file is `benches_buildmenu.include.xml`. |
| 11 | `rails-related-mu` | **CONFIRMED** — applied; 6/6 | `data/config/export/main/asset/new_oil_chains.include.xml:4` contains emitted GUID `1337505206`; build-menu operations are in `harbor_static_ships_buildmenu.include.xml:12`. |
| 12 | `mugges-missing-ornaments` | **CONFIRMED** — applied; 4/4 | `data/config/export/main/asset/workers_pond_residences_functional.include.xml:12` contains emitted GUID `1337509045`; menu edits are in `missing_ornaments_buildmenu.include.xml:36`. |
| 13 | `the-wholesome-hacienda-overhaul-taludas` | **CONFIRMED** — applied; 64/64 | `data/config/export/main/asset/haciendaoverhaul_haciendaseparatebuildmenu.include.xml:169` contains emitted GUID `24798`. |
| 14 | `maug-komplett/ALLE/Maug_Mod_1800_zierbuildings_1.90/mods/Maug_Mod_1800_zierbuildings_1.90` | **CONFIRMED** — applied; 9/9 unique GUIDs (36 region references) | `data/config/export/main/asset/assets.xml:16974` contains emitted GUID `2031330000`. |
| 15 | `cheat-menu-2-0` | **CONFIRMED** — applied; 379/379 unique GUIDs (456 region references) | `assets/old_world/include_menu.xml:695` contains emitted GUID `1500500616`; corresponding menu operations start at line 8. |
| 16 | `green-mile-mu` | **CONFIRMED** — applied with no menu delta; 0 emitted | `data/config/export/main/asset/green_mile_buildmenu.include.xml:39` is a menu-path operation; resulting graph delta is empty. |
| 17 | `additional-powerplants/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 18 | `architects-of-progress/[Shared] Pools and Definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 19 | `arctic-hunting-revision-kurila/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 20 | `biogas-production-jakob/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.8. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 21 | `city-variations/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.7. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 22 | `compact-menus-jakob/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.8. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 23 | `diagonal-residences/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.7. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 24 | `dynamite-storage/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 25 | `early-game-kurila/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 26 | `extended-agriculture-modules-kurila/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 27 | `extended-arctic-kurila/arctic_hunting_revision_kurila/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 28 | `extended-arctic-kurila/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 29 | `extended-enbesa-kurila/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |
| 30 | `extended-fertiliser-works-kurila/shared-pools-and-definitions` | **CONFIRMED** — inactive duplicate; 0 emitted | `data/config/export/main/asset/menus-ow.include.xml:4` targets an existing BuildingList item; `modinfo.json` declares shared-pools-and-definitions v10.13. Active provider: `work-horse-stables/[Shared] Pools and Definitions`. |


## Supplemental distinct-unit check — current engine, 2026-12-13

- **CONFIRMED** — A targeted `--only` run processed 30 distinct active menu-changing units from a ranked fixed sample. It discovered 2,383 library units for loader ordering, processed only the selected 30, and took 19.511 seconds (`handcheck30_current/coverage.json`). No full menu scan or annomod process ran.
- **CONFIRMED** — Each unit's loader-resolved root/includes were read directly from `Mod-Library/`; emitted leaf additions were compared to all numeric references in those included XML operations. Any leaf GUID absent as a literal source reference was checked through the output's reachable category path against a category GUID referenced or defined by that unit's XML. The indirect cases are category expansion, not unexplained additions. Each category attachment is likewise directly declared by its unit XML or inherited from a category attached in that unit's menu operations. This is a sample audit, not a proof for unselected units.

| Unit | Added leaves | Direct leaf references in included XML | Transitive category leaves | Attached categories | Menu-capable operations logged |
|---|---:|---:|---:|---:|---:|
| `ornament-mania-mu` | 2,212 | 1,889 | 323 | 149 | 236 |
| `fe-be-ce-mu` | 475 | 475 | 0 | 38 | 107 |
| `rails-related-mu` | 367 | 367 | 0 | 26 | 93 |
| `cheat-menu` | 730 | 172 | 558 | 92 | 210 |
| `mugges-missing-ornaments` | 489 | 489 | 0 | 22 | 54 |
| `green-mile-mu` | 192 | 192 | 0 | 12 | 63 |
| `cheat-menu-2-0` | 388 | 388 | 0 | 57 | 666 |
| `pavements-mu` | 144 | 144 | 0 | 11 | 102 |
| `marketplaces-mu` | 313 | 313 | 0 | 18 | 133 |
| `new-horizons/[Component] Construction Menu` | 308 | 283 | 25 | 39 | 6 |
| `streets-related-mu` | 156 | 156 | 0 | 17 | 86 |
| `return-to-the-orient` | 255 | 227 | 28 | 28 | 244 |
| `immigrants-and-their-fields` | 148 | 148 | 0 | 9 | 37 |
| `military-attention-logistics-and-population` | 135 | 135 | 0 | 11 | 236 |
| `rantian-imperium-ornaments` | 46 | 46 | 0 | 2 | 27 |
| `merchants` | 120 | 120 | 0 | 6 | 65 |
| `nature-ornaments-mod-city-landscaping` | 61 | 61 | 0 | 6 | 8 |
| `safari-to-old-enbesa-lion053` | 105 | 105 | 0 | 15 | 87 |
| `white-and-cold` | 84 | 84 | 0 | 7 | 155 |
| `the-low-cost-mods-3-lux-et-industria` | 85 | 85 | 0 | 9 | 140 |
| `rockefellers-dream-mu` | 58 | 58 | 0 | 6 | 34 |
| `the-wholesome-hacienda-overhaul-taludas` | 54 | 54 | 0 | 10 | 85 |
| `jungle-expedition-ornaments` | 16 | 16 | 0 | 1 | 4 |
| `war-effort` | 27 | 27 | 0 | 6 | 52 |
| `a-modified-ornaments-tab-mu` | 20 | 0 | 20 | 36 | 39 |
| `industrial-ornaments` | 18 | 18 | 0 | 1 | 4 |
| `worlds-new-depots-mu` | 40 | 40 | 0 | 10 | 63 |
| `harborlife-spice-it-up` | 51 | 51 | 0 | 4 | 109 |
| `noblesse-oblige` | 48 | 48 | 0 | 6 | 20 |
| `ornamental-residences-lion053` | 12 | 12 | 0 | 1 | 19 |

- **CONFIRMED** — Representative transitive chains were checked against the original XML and vanilla assets: Cheat Menu adds vanilla `Moderate Ornament Menu Vanilla & Free Updates (500069)` under Africa (`donny/add_menu.xml:51-69`), whose nested vanilla categories supply the indirect leaves; New Horizons Construction Menu attaches `New Horizons Asian Construction Menu (1445623)` (`assets.xml:3-79`) and its category tree includes vanilla entries such as the category with `Building (25962)` (`assets.xml:2764-2807`); Return to the Orient's `Creative Construction Menu (1404000614)` includes vanilla categories `13975` and `13977` (`assets_orient_construction_menu_creative.xml:8-52`); A Modified defines and attaches `Ornaments Categorie Africa/Classic Tab (1337505010)` (`ornaments_buildmenu_modify.include.xml:698-711,1353`); Ornament Mania attaches its special category in `special_tab_harbor_nw.include.xml:2437-2441`. These paths explain indirect descendants in the current composition.
- **CONFIRMED** — Every active unit in this supplemental sample ended `applied`; there were no operation errors in the sample's `coverage.json`. `green-mile-mu` has menu operations and additions in this selected composition, so its previous no-menu-delta row from another context is superseded for this sample.
- **UNVERIFIED** — This sample does not replace the reserved one-time final full scan or establish output parity for unselected units; the final library-wide equivalence, cold time, cached/incremental times, and determinism gate remain pending.

## Supplemental sample after the XPath self-axis fix

- **CONFIRMED** — The final-code `--only` rerun processed the same 30 distinct active menu-changing units in 33.448 seconds. Compared with `handcheck30_after_utf8fix`, 27 per-unit JSON files remained byte-identical; the three expected changed units are listed below. This is the focused impact check for the XPath fix, not whole-library parity.
- **CONFIRMED** — `rockefellers-dream-mu` had been missing its menu attachment because `build_menu.include.xml:629-640` uses `//*[self::BuildingList]/Item[Building = '135100']`. The fixed evaluator now records four target matches; each receives the three sibling menu items, attaching `Rockefellers Dream Main Menu (1337502288)`, `Rockefellers Dream Ornamental Buildings (1337504221)`, and `Rockefellers Dream Roof Parts (1337502222)` at the vanilla public-services menu. Its category XML directly lists the corresponding leaves (`build_menu.include.xml:17-119`). Relative to the pre-fix selected output, the current composition adds 48 Moderate build leaves and the three listed category paths; those additions trace to this unit's included XML.
- **CONFIRMED** — `immigrants-and-their-fields` had a second missed self-axis operation in `fields_and_pastures_buildmenu.include.xml:339-344`. The operation inserts `Immigrants Buildmenu (1337506017)` after vanilla `1010343`; it matches twice in the current selected menu. Its `BuildingList` emits 17 Moderate leaves in the final sample, and each leaf is listed by that included category asset.
- **CONFIRMED** — `white-and-cold` now reaches `Rockefellers Dream Main Menu (1337502288)` and its five conditional sibling operations at `compatibility/assets.include.xml:11037-11064` each insert one Jewelry Store variant (`1742004693`, `1742004695`–`1742004698`). All five appear in the selected Moderate menu. Its default Jewelry Store insertion targeting vanilla `ConstructionCategory 500094` matches zero in the composed White and Cold context because the selected OW Commercial operation first removes the `134629` anchor; in an isolated `--unit white-and-cold` run the same two operations each match once. The owner handoff records the source and loader evidence.
- **CONFIRMED** — The new test `test_xpath_self_axis_targets_existing_building_lists` reproduces the Rockefeller's Dream/Immigrants `self::BuildingList` pattern and verifies the inserted sibling and match count. The loader calls pugixml `select_nodes` for the XPath (`xml_operations.cc:358-375`); sibling insertion acts only on the selected result nodes (`:812-829`).

## Supplemental check after conservative menu-root history recovery

- **CONFIRMED** — Current-code sample `handcheck30_root_history_final/coverage.json` processed the same 30 distinct active menu-changing units in **21.881 s**, all `applied`. The complete per-unit JSON rows match `handcheck30_root_history/` except that `ornament-mania-mu` now carries the explicit `possible_additions_from_prior_menu_roots` annotation for 208 Colony01 ornament GUIDs. All 208 are present in the unit's active loader-included XML files; `ornament_mania_military_clash_audit.json` maps the 11 category attachment operations to their source files and selector paths, and the remaining 197 leaves are descendants of those categories. This directly validates the root-history addition set against active source XML.
- **CONFIRMED** — The 30-unit combined output differs from the pre-root-history `handcheck30_conservative/` combined tree by 48 Africa build GUIDs and 208 Colony01 ornament GUIDs; no entries were removed. The 48 Africa GUIDs are Rantian's source category and leaves listed in its active XML (`rantian-imperium-ornaments/assets.xml:54-62` and the category payload); the 208 Colony01 GUIDs are the active Ornament Mania additions above. The resulting `diff -r combined/` exit 1 is an intentional correctness-superset change, not a speed optimization comparison.
- **CONFIRMED** — The current sample still checks 30 units directly against the source XML. It does not establish full-library equivalence or the final full-scan timing/determinism gates.
