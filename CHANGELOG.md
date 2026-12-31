# Changelog

All notable changes to this project are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

- SBR's three timer triggers now report beats and repair a frozen SBR timer themselves (at most 3 tries per timer per load, logging `timer_revive name=… try=…` and `timer_back name=…`), with Run Enclaves at 500 ms and slower backups Run Enclave Quick Menus at 5000 ms and Run Enclave Scanner at 7000 ms; a new Run Enclaves On Travel trigger (2001229996) starts the script chain on SessionEnter, and native Lua events run the core and quick menu ticks on session enter and after a save load.
- An Enclave may list its own population tier in `tier_good`: SBR drops the repeat without the `entry_refused:duplicate_guid:tier_good:<GUID>:with:<itself>` warning; its own other items and another Enclave's item still warn.
- All three SBR timer triggers now run `scanner.lua`, `sbr.lua` and `quick_menus.lua` in that order, with timers out of step (Run Enclaves 2001229997 at 500 ms, Run Enclave Quick Menus 2001229999 at 700 ms, Run Enclave Scanner 2001229998 at 1900 ms), so a timer trigger stuck in a save between condition and action no longer stops SBR.
- Enclave Quay (2001229803) and Enclave Quay Street (2001229804) now use SBR's own quay pictures in `data/panther/sbr/quays/quay_01` and `data/panther/sbr/quays/quay_street_01`; models unchanged, and the desert and snow quay versions are unchanged for now; a little brighter after the first game test.
- Enclave Dirt Road (2001229801) and Enclave Paved Street (2001229802) now use SBR's own road pictures in `data/panther/sbr/streets/dirt_road_01` and `data/panther/sbr/streets/paved_street_01`, made to suit green, dry, sandy and red ground; darker and worn after the first game test; the paved street uses `streetdecal_var_ext.txt` like AF Fast Street (119029), the paved street is rougher and reaches the tile border, so it joins the dirt road without a gap, and the tile patterns are unchanged; the dirt road reaches the tile border, so it closes against buildings.
- Enclave Dirt Road (2001229801) and Enclave Paved Street (2001229802) now carry `AssociatedRegions` `Moderate;Mod1`, so a pinned Enclave road is allowed in the Old World instead of showing a red region list; no other street changes.
- Layout tidy only: `data/sbr/menu.include.xml` moves its bulk AssociatedRegions ornament edit (including the ornament fix and the twelve player trees) to `data/sbr/ornament_regions.include.xml`; `data/sbr/region_settings.include.xml` moves its incident rows to `data/sbr/incidents.include.xml` and its Row 48 slot counts to `data/sbr/map_slots.include.xml`; `assets.xml` includes them right after `menu` and `region_settings`. No behaviour change.
- SBR now relocks every lockable item of the other Enclaves on a session change and on each regular full pass, even when it already reads locked, so a grey preview (`UnhideAssets`, visible but still locked) left by another Enclave's trigger is hidden again. The count `relocked_grey=<n>` appears in the `apply` line only on a session change; read-before-write stays for everything else, and base-game items, `tier_good`, the current Enclave's own items and shared Network items are not touched.
- The quick bar starts empty in every base region and in Mod1: ConstructionMenu (25000035) `PinButtonRegions` keeps all eight slots per row in the vanilla empty-slot form (BuildingInfotip 500132, no CustomizableBuilding). SBR removes the ready-made pin buildings from Moderate, Colony01, Arctic and Africa and leaves its Mod1 row empty; other mods' rows (Mod2, Mod3) are untouched. The old Moderate second-pin change (Paved Street 1010035) is removed from `quick_menus.include.xml`; no script touches pins, the right-click wheel switch stays, and the road hotkeys stay. Player pins already in a savegame are kept by the game.
- The Lua stub tests now cover `sbr.lua` lock behaviour: a grey item of Enclave 1 is relocked in Enclave 2, the current Enclave's own items are not relocked, base-game/`tier_good` and shared Network items are untouched, and cost per pass (no lock writes on a light tick, one relock per other-Enclave lockable item on a full pass, no log growth).
- The SBR ornament menu no longer nests five base-game groups: City Tiling (501824) and Vending Stalls (500047) leave Enclave Ornaments (City Themes) (2001229823), and Park Fences (501581), Park Statues (501584) and Vending Stalls (500043) leave Enclave Ornaments (Park Decorations) (2001229828); their inherited ornaments were already in the 16 groups.
- The four build-menu tooltips gain a "Constructable only in Enclaves" row on Mod1 (5), with Globe Icon (501342) and Enclave Constructable Only Text (2001229854) in all 11 languages, wired through `data/infotips/export.bin.xml`; `docs/enclave_file.md` shows authors how to name their own Enclave in the production-region tooltip.
- `docs/enclave_file.md` now shows the "can be Produced in" tooltip row listing the Enclave's own goods with OR instead of the region card, because a product's Mod1 slot turns into one card and cannot tell several Enclaves apart.
- SBR's own assets have new numbers and Enclave names. The block is now 2001229800 to 2001229999 and all 74 assets move into it, with a new `docs/guids.md` holding the complete list, the spare numbers and the old-to-new table. Version stays 1.0.3.
- The Mod1 region settings no longer borrow New World values: five own GuildhouseBuff copies (2001228129 to 2001228133) keep +25% productivity and the game's garden names with an empty `EffectTargets` list and no `AddedFertility` (an author adds its farms to `EffectTargets`); the first-island settled newspaper article row is removed while the newspaper stays on; the commuter ship is Workforce Ship (101743); `SlotGhostColor` is -1 and `ConsoleDecalColor` is 1092517096; the crafting filter is ItemFilter (501516); festivals are ArtsFestival, Commemoration, Carnival and AnarchyFest; the music state is Default (205079); `MaxDecorationIslands` is 10; the mine, clay and oil slot counts per island sit halfway between the Old World and New World values, with clay never below New World except High Small at most 2, and the Old World's missing small oil row uses half the New World value rounded up (Arctic gas unchanged). Quest outline, harbour props, oil and mail filters, incident crews and messages, animals and attractiveness stay as shared values, commented in the files.
- Tourist specialists now have SBR's own pools: five reward lists (SBR Visiting Specialists Common 2001228134, Uncommon 2001228135, Rare 2001228136, Epic 2001228137, Legendary 2001228138) and sixteen city-level pools (2001228139 to 2001228154) with the game's weights. An Enclave adds its specialists to the five lists without changing the Old and New World pools.
- New include files `data/sbr/garden_buffs.include.xml` and `data/sbr/tourists.include.xml` hold those copies; `Source/data/config/export/main/asset/assets.xml` includes them after `region_settings.include.xml` and keeps the other Includes in order.
- The Mod1 region settings now hold SBR's own values, copied from the vanilla shapes: the commuter pier WorkforceList and the workforce value `Tiers` list are empty, the four Mod1 hotkey rows (house 101254, warehouse 101323, 1010561 and marketplace 101257) are removed while the two road rows stay, and the incident start row uses four own flags (SBR Fire Incidents 2001228005, SBR Riot Incidents 2001228006, SBR Illness Incidents 2001228008, SBR Explosion Incidents 2001228009) with empty AreaPopulationUnlocks. Each Enclave adds its own workers, workforce values and incident population rows; without an incident entry the behaviour is not tested. The shared fire crew, voice and notice rows stay.
- The six SBR main goods lists (2001228058 to 2001228063) are SBR's own lists, built region by region: New World, Old World, Arctic and Enbesa entries sit directly in each list, and SBR Construction Materials uses ConstructionMaterials (501957) and Enbesa's ConstructionMaterials_AfricaSort (502168). Other region mods' lists are added only when that region mod is installed. Vanilla and other mods' lists are never edited, and one goods entry is no longer borrowed from a vanilla New World list.
- Removed and retired: SBR's ten Mod1 specialist target pools 2001228014 to 2001228023 and their joins to the base game's lists; Enclave mods now add their buildings directly to the base game's own specialist lists (`ItemEffectTargetPool`). The numbers are never reused. The old `specialist_lists.include.xml` is archived under `archive/2026-12-28-specialist_groups/`.
- The seven Mod1 goods menu assets get plain names: SBR Goods Filter, SBR All Goods, SBR Consumer Goods, SBR Construction Materials, SBR Raw Materials, SBR Agricultural Products and SBR Intermediate Products (2001228057 to 2001228063). GUIDs, contents and order unchanged.
- Layout tidy only: `data/sbr/slot.include.xml` is renamed to `data/sbr/region_settings.include.xml`; `assets.xml` keeps it in the same Include position and every mention is updated. No behaviour change.
- Layout tidy only: the six `data/sbr/` files whose names carried a `mod1` module prefix are renamed to plain names (`animals`, `goods_filter`, `menu`, `ornaments`, `slot`, `network`); the nine `assets.xml` Includes keep the same order and every mention is updated. No behaviour change.
- Layout tidy only: the nine asset XML parts moved from `Source/data/config/export/main/asset/` into `Source/data/sbr/` with `.include.xml` names, and `dependency-guids.json` moved to `archive/2026-12-28-dependency_guids/`. No behaviour change; `assets.xml` Includes the same nine files in the same order.

## [1.0.3] - unreleased

### Breaking

- SBR 1.0.3 replaces the 1.0.2 design that borrowed a vanilla region. Every Enclave now lives on the game's free region slot **Mod1**, and each Enclave mod provides its own Region asset with `<RegionID>Mod1</RegionID>`, its own map and its own session. SBR tags no base-game building, module, slot or animal: an Enclave makes its own Mod1 copies.
- Enclave files must be format 2 (`sbr_enclave_format: 2`). A format-1 file is refused with `unsupported_format:1`.
- `host` no longer picks a region: only Mod1 (`"mod1"` or `"Mod1"`) is accepted; anything else is refused with `unknown_host`.
- The `network` part takes nine shared Mod1 street names (`dirt_road`, `brick_road`, `snow_road`, `quay`, `railway`, `canal`, `enbesa_dirt_road`, `enbesa_brick_road`, `enbesa_quay`). `paved_road` is replaced by `brick_road`; `network_style` is removed.
- SBR no longer hides a host region's build menu or restores it. SBR now shows the current Enclave's earned items and locks the other Enclaves' items.
- `sbr_features.lua` is removed. Its right-click menu switch returns as the separate `quick_menus` module (`Source/data/script/quick_menus.lua`, trigger Run SBR quick menus 2001229995, 500 ms) in 1.0.3; the bottom-bar road shortcut is gone.
- SBR writes `SBR2_log.txt` and one temporary state file, `SBR2_rightclick.txt` (the player's own right-click setting while the wheel is off inside an Enclave). There is no earned-item state file and no ledger; `SBR2_state_earned_<participant>_<save>.txt` is gone. Progress uses the author's own FeatureUnlock flags in `flags` rows.
- Base-game content tags are removed: the 90 `;Mod1` tags on special buildings and modules and the 26 `Mod1` tags on base-game service buildings. The shared Clay Deposit slot (101061) and the 15 New World animal tags are removed from the Mod1 slot file.
- Two mods claiming one session: the first by `ModID` stays, the other file is refused and named (1.0.2 refused both).
- Two mods claiming one GUID: only that entry is refused and logged; the rest of the file still loads (1.0.2 refused the whole file).

### Added

- The Mod1 build menu, empty for both menu views, with the shared Network tab.
- The Mod1 ornament menu behind the tree button, with Old World, New World, Enbesa, Arctic, Special, Creative, Park, City and Industry tabs, and every vanilla ornament of every region allowed in Mod1.
- Twelve shared Mod1 streets owned by SBR: nine buildable (SBR Dirt Road, SBR Brick Road, SBR Quay, SBR Rails, SBR Canal, SBR Snow Street, SBR Enbesa Dirt Road, SBR Enbesa Brick Road, SBR Enbesa Quay) and three quay streets laid by a road on water.
- A Mod1 goods menu of seven assets: the goods filter 2001228057 and six main lists 2001228058 to 2001228063, SBR's own lists built region by region (48 assets become 7; the 41 copied list assets 2001228064 to 2001228104 are removed).
- Ten Mod1 specialist target pools joined to the game's own target lists.
- Four Mod1-only animal sets copied verbatim from the base game: BirdFlock Seagull 2001228125 (from 1000071), FishFlock Small 2001228126 (from 1003272), FishShoal BlueWhale 2001228127 (from 1001789) and FishShoal Orca 2001228128 (from 1003234), tagged `AutoSpawn_Regions` `Mod1`.
- `AttractivenessConfig` on HappinessBalancing (141576) for Mod1 with `FeatureEnabled` 1 and an empty `CitySizes` list; each Enclave adds its own population rows.
- Enclave file `flags` rows (`[{ "flag": GUID, "guids": [GUID, ...] }]`) for the author's own FeatureUnlock flags, and optional `protected` GUIDs that add-ons may not remove (default: the Enclave's `tabs` and `start` items).
- Add-ons: the old form `data/sbr/addons/<enclave_mod_id>.json` and the new form `data/sbr/addons.json` with `"enclaves": { "<enclave_mod_id>": { ... } }`. A section has `add`, `change` and `remove`; one add-on item may be listed for several Enclaves; two add-ons changing one item resolve by `ModID` order (first wins, the other logged); a section for an absent Enclave is ignored; a bad section or entry never stops the others.
- Scanner retries: a failed scan or missing `mod-loader.log` retries up to 5 tries, then writes one clear `enclave_scan_skip reason=no_mod_loader_log ...` line. The log folder is probed once per game start. No in-game message is shown.
- The `quick_menus` module holds the right-click wheel switch in `data/sbr/quick_menus.include.xml` and `quick_menus.lua`, with trigger Run SBR quick menus (2001229995, 500 ms, same shape as the scanner trigger). It reads Enclave sessions only from the scanner's published `_G.SBR_RUNTIME_SCAN`; if the scan is not ready it does nothing and retries. Its files are separate from `sbr.lua`, so either failing or removing its Include leaves SBR working.
- The right-click wheel is turned off inside every registered Enclave and the player's own setting is restored outside (vanilla regions and the world map). The original setting is remembered once in `SBR2_rightclick.txt` and never overwritten by SBR's off. The restore is verified by reading the option back and the file is removed only after the value holds for 5 s, so a quit or crash inside an Enclave or loading another save still restores it. An unchanged tick does no file access and no option write; a failed option call never stops the unlock code; each real change writes one `rightclick` log line.

### Fixed

- The Region card ghost slots Harbour Slot (Ghost) Colony01 (101629) and Airship Platform Slot (Ghost) (2632) now carry `AssociatedRegions` with Mod1, so the see-through trading post preview draws near an unclaimed island in Marudia and Zinjira. Harbour Slot (Ghost) Colony01 keeps the global Building default (`Meta;Moderate;Colony01;Arctic`) and appends Mod1, following Harbour Slot (Ghost) Africa (114758); Airship Platform Slot (Ghost) keeps `Colony01` and appends `;Mod1`.
- The Mod1 trading post menu (`ObjectmenuKontorScene` 25000231) carries `<ItemFilter>501516</ItemFilter>` beside its `ProductFilter` 2001228057, copying New Horizons, Return to the Orient and the vanilla Colony01 form.
- Mod1 now gets the vanilla blueprint colour from `templates.xml`: `ColorConfig` `BlueprintColorPerRegion` holds a Mod1 row with `BlueprintColor`, `ConsoleBlueprintColor` and `ConsoleDecalColor` 1713274088, matching Meta, Moderate, Colony01, Arctic and Africa, so the see-through trading post draws in Marudia and Zinjira. Mod1 keeps its `ConsoleDecalColor` row 1176403176 in `data/sbr/mod1_slot.include.xml`.

### Changed

- The Mod1 ornament menu is now one **Ornaments** tab (2001228065) holding 16 merged groups (2001228066 to 2001228081) in menu order: Old World Parks, New World and Enbesa Parks, City Themes, Trees and Plants, Paths and Promenades, Fences and Archways, Statues and Fountains, Park Decorations, City Decorations, Benches and Lamps, Banners and Billboards, Market Stalls, Entertainment and Beach, Industry and Railway, Harbour and Docklands, Rewards and Special. Every ornament sits once in the first group that has it (701 ornaments; vanilla's largest group holds 61, the largest here 60), and the vanilla creative Culture tab (17914) stays beside it unchanged at depth 2.
- The Mod1 right-click menu is now one neutral nine-entry wheel owned by SBR alone: SBR Quay, the four vanilla tool buttons, SBR Dirt Road and SBR Paved Road, with two empty buttons. Enclaves no longer add their buildings to it.
- The `sbr.lua` trigger Run Session Based Regions (2001229992) now uses a 500 ms timer and reset timer; the scanner trigger Run SBR scanner (2001229994) stays at 2000 ms. A tick reads the session first: an unchanged session inside the 2 s window returns at once, while a changed session applies in that same tick. Tier, flag and creative checks run at most every 2 s, the full safety pass stays at least every 30 s, all functions are built once into `_G` under `SBR2_CORE_1.0.3`, each Enclave's sorted lock list is built once per scan and reused (creative unlock list cached too; no other unlock list cached), nothing read from the savegame is cached for an unlock decision, and the `apply` log line carries `| ms=<n>` from a protected `os.clock`.
- The Clove Monsoon enclave file adds Zinjira Clay Pit (2001203380) to `start`, so it unlocks in Zinjira and locks in Marudia.
- `scanner.lua` scans once per game start and reads only Enclave files and add-on files (format 2). It reads `modinfo.json` only for a mod that has an Enclave or add-on file, never base-game data or other mod files, and no asset XML. It refuses any GUID below 1,000,000,000, except a shared submod good in `tier_good`.
- `keep_visible` and `tier_good` are per Enclave. `tier_good` entries may share a GUID across Enclaves and add-ons, but a `tier_good` entry is refused when another Enclave lists that GUID as a lockable item; `keep_visible` still claims its GUID. An add-on tab may stand in `tabs` and in an unlock list, as in an Enclave file.
- A `population` row of an add-on may use a tier declared in the add-on or a tier of the target Enclave.
- `sbr.lua` locks only the other Enclaves' items and unlocks the current Enclave's earned items. It does nothing in a vanilla region or on the world map. It reads no save-ID, earned cache or trigger registration cache; the light tick compares the session, creative mode, every Enclave's tier peaks and every author flag, and a full pass runs at least every 30 s.
- `sbr.lua` no longer registers or runs triggers; mod triggers auto-register themselves. The `OnSessionEnter` hook is removed.
- The `own_trigger_unremembered:<GUID>` warning is logged for an `own_trigger` item not covered by a `flags` row.
- Slim Tabs and Tab Fusion are removed from SBR and archived. Their retired category GUIDs 2001229957, 2001229958 and 2001229959 are never reused.

### Removed and retired

- Removed: the earned-item state file and ledger, the save ID and its 17 flags 2001229975 to 2001229991, `sbr_features.lua` and side-feature GUID 2001229993, the 90 special-building tags, the 26 base-game service-building menu tags, the 15 New World animal tags, the shared Clay Deposit slot row (101061), and the 41 copied goods list assets 2001228064 to 2001228104.
- Removed and retired: the old ornament menu tabs and cleaned category copies 2001228024 to 2001228056, plus the Arctic text 2001228037. The numbers are not reused. The old `mod1_ornaments.xml` and `mod1_menu.xml` are archived under `archive/2026-12-28-mod1_one_ornament_tab/`.
- Slim Tabs and Tab Fusion are archived under `archive/2026-12-26-slim_tabs_and_tab_fusion/`; `mod1_special_buildings.xml` is archived under `archive/2026-12-26-mod1_special_buildings/`. Both are repository reference only and are not part of `Source/` or a release.

## [1.0.2] - 2026-12-24

### Added

- A Network tab in every region holds the game's own roads, railways, quays and Enbesa's canal, in both menu views. It replaces the Streets tabs.
- At home these items unlock at the same levels as in the base game.
- Each Enclave file can set its own unlock levels in a new `network` part. It takes `paved_road`, `quay`, `railway` and `canal`, each as `"start"`, `"never"` or a tier and a count. An item left out means paved road from the start and the others hidden.
- Slim Tabs makes the construction menu tabs narrower, so about 10 fit instead of 7.
- Tab Fusion joins population tabs in the Old World. It acts only above 10 tabs. Other mods that only join or narrow the tabs are switched off.
- Guides to the Enclave file and to every feature, in `docs/`.

### Fixed

- In creative mode the paved road and quay are open at home in the Old World, New World and Enbesa, and so is the Old World and New World railway, also when another mod locks them. Enbesa's railway is left to the base game.

## [1.0.1] - 2026-12-23

### Fixed

- SBR now waits for its scan of your mods to finish before it changes any menu, and tries again if the scan fails.
- Fixed a script error that could happen after leaving an Enclave or loading a save inside one.
- An item that no longer exists, for example from a removed mod, is now dropped from the restore list instead of staying there.
- Fixed New World tabs and earned items staying locked after reloading a save made inside an Enclave. Loading an older save may give back something you unlocked later.
- SBR no longer has a built-in list of items from other mods. It finds them by scanning your mods.
- Entering an Enclave does less work, and the log now shows how long it took.
- The Streets tabs are no longer hidden and unlocked again every few seconds inside an Enclave. The log is shorter and the scan results now save correctly.
- The log shows the real SBR version and takes each Enclave's name from its own Enclave file.
- SBR now locks construction menu things only. Goods, goods lists, fertilities and population assets named in an Enclave file are no longer locked.

## [1.0.0] - 2026-12-22

### Added and changed

- Scanner hardening: it matches the official loader and is never worse than the old scanner. It is 3.5 times faster.
- Enclave files are read at runtime from each Enclave mod (`data/sbr/enclave.json`). The built-in Enclave tables are removed.
- Core and features are split: `sbr_features.lua` holds the side features, `sbr.lua` keeps locking and restore.
- The asset XML uses a three-include layout: `assets.xml` includes only `streets_unified.xml`, `quickbar.xml` and `sbr.xml`.
- All streets and the Streets tabs are unlocked everywhere from the start and kept unlocked.
- The Arctic bottom bar shows Snow Street once.

### Changed

- 2026-12-21 (owner): repository layout. The repo holds only `Source/` (the mod, formerly `Mod/`, including the Streets Unified component), `README.md`, `CHANGELOG.md`, `CREDITS.md` and `LICENSE`. Releases are `Session_Based_Regions_<version>.zip` attached to a GitHub Release. The old offline scanner and generator, `archive/`, `docs/` and the repo `AGENTS.md` are removed from the repo and stay in git history.

- 2026-12-21: prepared for public release as "Session Based Regions". `LICENSE` is the MIT text with the credit and trademark NOTICE appended; the `NOTICE` file moved to `archive/2026_12_21_docs_trim/`. Long tool docs moved to the same folder. README and AGENTS.md shortened.
- 2026-12-21 (owner): the runtime-scan build is not a test. It is the official rebuild of Session Based Regions with an in-game scanner. Test labels removed from the docs, and the old GitHub workflows (`ci.yml`, `app-build.yml`, which pointed at the archived `pyproject.toml`, `src` and `tests`) moved to `archive/2026_12_21_pre_sbr_import/github_workflows/`. Known untested in game: see README (superseded 2026-12-22).

- 2026-12-21: this repository is now the one official home of Session Based Regions. The full history of the private SBR project (131 commits, generated scanner output stripped) is merged in, and `Source/`, `Mod/` and `docs/` are the current SBR. The previous public code (`app/`, `configs/`, `Mod/`, `menu_scanner_out/`, `src/`, `tests/`, `presets/`, `packaging/`, `companions/`, `examples/`, `run_app.py`, `pyproject.toml`, `requirements-dev.txt`) is moved, not deleted, to `archive/2026_12_21_pre_sbr_import/`.
- All documentation rewritten to match the current SBR: Enclave file format 1, add-on files, SBR-owned timer trigger, Streets Unified inside `Mod/`.
- The desktop Enclave Builder and the pull-request submission flow are retired (see `docs/app.md`).
- The previous long design document is kept as `docs/reference_pre_runtime.md`.

### Runtime scan

- `Mod/` is now the runtime-scan build (replacing the pre-built hide lists), imported with its nine-commit history: the hide set is scanned at runtime from the live menu (scan3, with a guarded fallback), the baked hide sets are removed, the scan repeats when mods reload mid-game, always-unlocked streets stay unlocked on the host heartbeat, quick-bar street pins and a right-click menu switch were added, and the re-hide watch list is scoped to stop the relock storm.
- Streets Unified ships inside `Mod/` as `[Component] Streets Unified`.
- The mod name in `modinfo.json` was the test label `SBR Runtime Scan (test)` and is set to `Session Based Regions` (2026-12-21).
- `Source/` (scanner, generator, emitter) no longer produces `Mod/`. It is kept as the offline reference and test base.
- Not proven in game. Entry, restore, re-hide and mid-game reload still need an owner test.

## [Unreleased, earlier entries]

### Added

- Synced the finalized XML/Lua emitter, snapshot and re-hide tests, and generated SBR mod with the public tool.
- The app offers a session JSON submission and a separate optional local mod build.
- Add the PySide6 Enclave Builder UI, cross-platform packaging workflow, and app guide.
- Sync per-save identity flags, earned-inside restoration, and the bounded runtime API probe.
- Add complete fragment fields, field-specific (?) help, and a JSON-only submission flow.

### Changed

- Documented the per-save snapshot fingerprint, max-ever population check, eight-file cap, and SBR-21 watch-list re-hide.
- Document save ID isolation and restoration of unlocks earned inside an Enclave.
- Clarify that submitted fragments do not change shared SBR data until merged.

## [0.1.0-beta.8] - 2026-12-14

### Added

- Enclave session fragments, the shared registry/region data layout, and frozen build-only master lists for four vanilla regions plus Mod2 and Mod3.
- A menu-only scanner, a PySide6 desktop builder with a standard-library core, and beginner documentation for fragments, GUID allocation, hide sets, restore snapshots, and limits.
- Entry snapshot restore behavior has offline Lua coverage; in-game confirmation remains pending.

### Changed

- The public source of truth is now fragments plus registry data; the older alpha guide and app examples are preserved under `archive/2026-12-14/`.
- The optional GUI dependency is declared as `.[app]`.

## [0.1.0-alpha.7] - 2026-11-20

### Added

- The generator now emits the hardened session-gate engine:
  - a generic restore trigger conditioned on the hidden session with `SessionBlacklist 1`, covering sessions the config does not name;
  - an `ActionDelayedActions` arrival cue 500 ms after the generic restore;
  - a locked `FeatureUnlock` flag and a one-shot settle trigger per mode, session-gated so a pending cue cannot run inside the custom session;
  - creative variants of the named, generic and settle triggers.
- v2 restore markers: `v2|<signature>|<os.time>`, written only when every item succeeded, valid for `marker_max_age_seconds` (6 hours), and overwritten with an invalidated stamp when removal fails.
- A rotated runtime log at `logs/<prefix>.log` with `logs/<prefix>.prev.log`, a temp-and-rename dedupe cursor, a dedupe key that includes `failed=`, and every `io`/`os` call inside `pcall`.
- Config fields `session_enter_delay_ms`, `marker_max_age_seconds`, `log_file`, `log_backup`, `log_cursor`, `log_rotate_bytes`, `log_dedupe_seconds`, `known_sessions`, `load_after`, and the per-module `guid_base` and `guids`.
- A failed `GetUnlockTriggerForAsset` pcall is now a failure and never a direct unlock. Success is counted only for a trigger the run registered.

### Changed

- `templates/` is removed. The Lua and XML shapes are emitted from `src/generate.py` so the engine has one source of truth.
- Trigger GUIDs per module are now `2N + 6` with creative restore and `N + 4` without it. One module with the default five show sessions uses 16 GUIDs (9 without creative); two modules use 32 (18).
- Module item order is preserved (leaves, nested submenus, tab categories) instead of sorted.
- All outputs are staged as `.tmp` and renamed only after every output has been generated.
- Documentation covers the generic restore, the settle cue, marker v2, the runtime log, and co-op as a known limitation.

### Fixed

- GUID allocation runs one collision check across every sequential and pinned GUID, a duplicate module key, and item GUIDs before writing anything.
- `creative_restore=false` gates the hide trigger to non-creative, so a creative save cannot hide the tabs with no way back.

### Tested

- The pytest suite passes, including `tests/check_generated.py` and the engine-invariant tests.
- All five examples are regenerated and pass the XSD shape gate and `luac`.

## [0.1.0-alpha.6] - 2026-11-18

### Changed

- `LICENSE` is the standard MIT text so GitHub detects the license as MIT.
- The credit request lives in `NOTICE`. It asks only for Panther credit.
- The README credit section asks only for Panther credit. The Aveline and Streets Unified lines were removed from that section.
- No gameplay or generator behavior change.

## [0.1.0-alpha.5] - 2026-11-18

### Changed

- CI uses `actions/checkout` v7, `actions/setup-python` v7, `ubuntu-24.04`, and `pytest` 9.2.0 or newer. The Node 20 and `ubuntu-latest` annotations are gone.
- The repository uses branch rulesets for `main`: force pushes and deletion are blocked, and the three CI checks are required.

## [0.1.0-alpha.4] - 2026-11-18

### Added

- The trigger GUID count for one custom session is now in the configuration, step-by-step and AGENTS guides: 11 with one core module and the default settings, 6 without creative, 22 with a compatibility module, and 9 for the New World demo.

### Changed

- This release includes the documentation commit authored by Aveline (AI). There is no gameplay or generator behavior change.

## [0.1.0-alpha.3] - 2026-11-18

### Added

- `docs/step-by-step.md`, a beginner walkthrough with every parameter and every command.
- A visible roadmap in the README and `docs/roadmap.md`.
- `CREDITS.md`, and a bold attribution request in `LICENSE` and the README.
- Aveline (AI) is listed as the AI assistant and commit co-author.

### Changed

- The README was reformatted with tables, bold key terms, and separate Windows and Linux scanner paths.

## [0.1.0-alpha.2] - 2026-11-18

### Added

- `--skip-triggers` and `generate_triggers: false`: the generator writes the Lua scripts plus `menugate.triggers.json` and `menugate.triggers.xml.txt` instead of the trigger XML.
- `AGENTS.md`, a step-by-step workflow for an AI coding agent helping a modder.
- Tests for manual trigger mode and for single-region example configs.

### Changed

- The documentation states that one config covers one host region. Generating the other three examples is not required. Multi-region use needs a distinct mod ID and trigger GUID base per config.

## [0.1.0-alpha.1] - 2026-11-18

First public alpha.

### Added

- Session menu gate generator for Anno 1800, with hide, restore, and creative scripts per module.
- Host region presets and generated item lists for the New World, Old World, Arctic, and Enbesa.
- Region discovery tool for drafting presets after a game update.
- Compatibility scanner for installed mods, with duplicate ModID handling, activation handling, symlink support, and source attribution per item.
- Streets Unified companion mod, required by the gate.
- Examples for each region and a New World demo config.
- Documentation: how it works, streets, regions, configuration, compatibility, troubleshooting, versioning, FAQ, and development.
- Test suite covering extraction, generation, presets, the scanner, and repository hygiene.
- GitHub issue templates, pull request template, CI workflow, code of conduct, contribution guide, and security policy.

### Changed

- Example configs leave `trigger_guid_base` empty. The generator stops until a value is filled in or passed with `--guid-base`.
- Each example uses a different placeholder session GUID so copied configs do not collide.

### Fixed

- The generated `modinfo.json` carries all 11 language keys.
- The generator rejects an empty trigger base, an int32 overflow, and warns on a version that is not three numbers.
- Streets Unified categories carry `Text` and `Locked` blocks, and all 11 language text files label the Streets tab.

### Tested

- New World gate in normal and creative saves.

### Not tested yet

- Old World, Arctic, and Enbesa presets in game.
- Compatibility scanner against a wide range of published mods.
- Multiplayer.

### Known issues

- The scanner is experimental. It understands the common ModOp forms and warns when it cannot follow a mod.
- The 2 second reset uses a `TimeLimit` value that does not appear in vanilla trigger assets. The same block is used by the tested gate.
- Zip mods are reported but not scanned.
