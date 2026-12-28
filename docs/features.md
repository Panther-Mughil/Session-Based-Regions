# SBR 1.0.3 features

This is a short guide for players and mod makers. **Version 1.0.3 has been tested in creative mode only.**

SBR comes inside mods that add Enclaves. An Enclave is a session (a separate map you travel to) with its own build menu. Since SBR 1.0.3 every Enclave uses the game's free region slot **Mod1**.

## Runtime scan

SBR runs three scripts: `scanner.lua` (scan), `sbr.lua` (unlock and lock items) and `quick_menus.lua` (quick bar and right-click wheel). SBR scans once per game start and reads only each active mod's Enclave file and add-on files. It reads `modinfo.json` only for a mod that has such a file, and it never reads asset XML, base-game data or other mod files. A GUID below 1,000,000,000 is refused and plain GUID mistakes are not caught. If the scan fails or `mod-loader.log` is not found, SBR retries up to 5 tries and then writes one line `enclave_scan_skip reason=no_mod_loader_log ...`; the log folder is probed once per game start. Problems are written to `SBR2_log.txt`, not shown in game.

## Enclaves

- Each Enclave has its own region, map and session on Mod1, and makes its own Mod1 copies of its buildings, slots and animals. SBR does not make them for you.
- Inside an Enclave, its earned items are shown and the items of the other Enclaves are locked.
- Outside every Enclave (a vanilla region or the world map) SBR changes nothing.
- When only one Enclave is installed, there is nothing to lock from another Enclave.
- SBR stores no earned-item state file. The only state file is `SBR2_rightclick.txt`, the player's own right-click menu setting remembered while the wheel is turned off inside an Enclave. On each pass SBR works out an Enclave's open items from its `start`, `entry` and `population` rows (using the save's highest-ever counts), the author's own FeatureUnlock flags in `flags` rows, and creative mode.
- Inside every registered Enclave the right-click wheel is turned off. Outside every Enclave, the world map included, the player's own setting comes back. The original setting is remembered once and never overwritten by SBR's off; the restore is checked against the option until it holds, then the remembered value is dropped. An unchanged tick does no file access and no option write.
- In creative mode every item the Enclave lists is open.
- Items listed in `tier_good` are never locked. Goods, goods lists, fertilities and population assets belong there. Enclaves and add-ons may share a `tier_good` GUID, but a `tier_good` entry is refused when another Enclave lists that GUID as a lockable item.

Mod makers: see [The Enclave file](enclave_file.md).

## Mod1 build menu

SBR creates an empty Mod1 build menu for both menu views. It holds one shared **Network** tab. SBR also owns the Mod1 pin buttons and the Mod1 right-click menu. The right-click menu is one neutral wheel for every Enclave (SBR Quay, the vanilla tool buttons, SBR Dirt Road and SBR Paved Road); Enclave mods do not add their own buildings to it. An Enclave mod adds its own tabs and buildings to the Mod1 build menu.

The Old World quick-build bar second pin is Paved Street (1010035) instead of Farmer Residence (1010343). Colony01, Arctic and Africa keep their vanilla pins, and Mod1 keeps its own two-road pin row.

The quick bar change and the right-click wheel switch live in the separate `quick_menus` module (`data/sbr/quick_menus.include.xml`, `quick_menus.lua`; trigger Run SBR quick menus 2001229995, 500 ms). It reads which sessions are Enclaves only from the scanner's published result. If the scan is not ready it does nothing and retries. The module and `sbr.lua` do not depend on each other's order, and either failing leaves the other working.

## Ornament menu

SBR adds a Mod1 ornament menu behind the tree button with one **Ornaments** tab (2001228065), holding 16 groups (2001228066 to 2001228081) with the ornaments directly inside, so every ornament is two clicks from the bar like vanilla. The vanilla creative Culture tab (17914) stays beside it unchanged. Every vanilla ornament of every region is allowed in Mod1, and SBR never hides ornaments.

An Enclave mod adds its own tab beside Ornaments with two `add` ModOps on ConstructionMenu (25000035): `Path="/Values/ConstructionMenu/RegionMenu/Mod1/OrnamentsMode/OrnamentsSource/Categories"` and `Path="/Values/ConstructionMenu/RegionMenu/Mod1/OrnamentsMode/OrnamentsCategory/Categories"`.
Each adds one `<Item><Category>YOUR_TAB</Category></Item>`; load after `session_based_regions` so the Mod1 row exists first.

## Network items

SBR owns twelve shared streets. Nine are buildable and sit in the Network tab:

| Name | What it is |
|---|---|
| SBR Dirt Road | dirt road, built from the start |
| SBR Brick Road | brick road, built from the start |
| SBR Quay | quay |
| SBR Rails | railway |
| SBR Canal | canal |
| SBR Snow Street | Arctic street |
| SBR Enbesa Dirt Road | Enbesa dirt street |
| SBR Enbesa Brick Road | Enbesa brick street |
| SBR Enbesa Quay | Enbesa quay |

The other three are quay streets: a road dragged on water becomes the quay street of its own set. They are never in a tab, the quick bar or an Enclave file.

Inside an Enclave, its file sets when each of the nine buildable items opens: from the start, never, or at a population tier and count. Dirt road and brick road are open from the start by default; the rest are closed. `"never"` keeps an item closed in normal and creative mode. Details are in [the network part](enclave_file.md#the-network-part).

## Goods filter

SBR's goods menu is seven assets: the **SBR Goods Filter** (2001228057) and six main lists (2001228058 to 2001228063): SBR All Goods, SBR Consumer Goods, SBR Construction Materials, SBR Raw Materials, SBR Agricultural Products and SBR Intermediate Products. SBR's lists are its own, built region by region: New World, Old World, Arctic and Enbesa entries sit directly in each list. SBR Construction Materials uses the shared Construction Materials list (501957) for the Old World, New World and Arctic, and Enbesa's own (502168). Other region mods' lists are added only when that region mod is installed. Vanilla and other mods' lists are never edited.

An Enclave makes the product lists for its own people and its own goods, then puts its goods at the **top** of SBR's six main lists, as each base-game region shows its own goods first: use `Type="addPrevSibling"` before the first New World entry.

## Specialist lists

SBR owns five tourist reward lists of its own: SBR Visiting Specialists Common (2001228134), Uncommon (2001228135), Rare (2001228136), Epic (2001228137) and Legendary (2001228138). Sixteen own Mod1 city-level pools (2001228139 to 2001228154) point at them, with the game's weights. An Enclave adds its specialists to those five lists without changing the Old and New World pools. The former ten Mod1 specialist target groups 2001228014 to 2001228023 are retired and never reused; Enclave buildings still join the base game's own specialist target lists (`ItemEffectTargetPool`).

## Shared Mod1 region settings

- **Garden bonuses:** the five botanical garden sets point at SBR's own GuildhouseBuff copies (2001228129 to 2001228133), each with +25% productivity, an empty `EffectTargets` list and no `AddedFertility`. An Enclave adds its farms to `EffectTargets` and brings its own botanical garden building.
- **Festivals:** Mod1 allows `ArtsFestival;Commemoration;Carnival;AnarchyFest`.
- **Newspaper and music:** Mod1 has no first-island settled article row; the newspaper is on. Region music state is Default (205079).
- **Map spots:** the map holds a marker (mining 1000029, clay 100417, oil 100849, Arctic gas 113750, Arctic mining 116037); the map's own mapping or the game swaps it for a deposit, and the Enclave brings its own deposits. Mod1 slot counts per island sit halfway between the Old World and New World values, and MaxDecorationIslands is 10.

## Base-game content, slots and animals

SBR tags no base-game building, module, slot or animal with `Mod1`, apart from its own four animal copies (see below). An Enclave makes its own Mod1 copy of any base-game building it wants.

A mine, clay, oil, gas or river slot is an ordinary asset that needs only a GUID. Each Enclave brings its own slot copies, and its Region asset's `SlotBuildings` names the building for each slot type. SBR shares no slot, including the base-game Clay Deposit (101061). The map holds a marker (mining 1000029, clay 100417, oil 100849, Arctic gas 113750, Arctic mining 116037); the map's own mapping or the game swaps it for a deposit from the Enclave's own deposits.

SBR owns four Mod1-only animal sets copied from the base game: seagull, small fish, blue whale and orca. They show in every Enclave. Authors place other animals on their own map instead and never add to the shared Mod1 animal list. **Placing animals on your own map is not proven yet** and needs a game test.

## Attractiveness and incidents

SBR enables `AttractivenessConfig` on HappinessBalancing (141576) for Mod1 with an empty `CitySizes` list. Each Enclave adds `CitySizes` rows for its own population levels.

SBR keeps the shared base for fire, riot, illness, explosion and arctic illness, with its own Mod1 incident flags: SBR Fire Incidents (2001228005), SBR Riot Incidents (2001228006), SBR Illness Incidents (2001228008) and SBR Explosion Incidents (2001228009). The Mod1 incident start row on GeneralIncidentConfiguration (2001023), the Mod1 workforce value row on GoodValueBalancing (142977) and the Mod1 commuter pier row on ObjectmenuCommuterHarbourScene (501065) are empty. Each Enclave adds its own workers, workforce values and a population and count for each incident it wants; see [Fire, riot and illness chance](enclave_file.md#fire-riot-and-illness-chance) for short examples. Without an incident entry for your people, the behaviour is not tested.

Per-building chance is the author's own: `IncidentInfectable/IncidentInfectionChanceFactors` (such as `BaseChance`, `DensityFactor` and `DensityDistance`) on each building asset.

## Logs and state files

SBR writes one log file, `SBR2_log.txt`, in the game's `logs` folder, or in `Documents/Anno 1800/logs` if that cannot be written. Its one state file is `SBR2_rightclick.txt`, which holds the player's own right-click setting while the wheel is off inside an Enclave; it is removed after the setting is restored and has held for 5 s outside Enclaves. There is no earned-item file in SBR 1.0.3. Flag progress lives in the savegame through the author's own FeatureUnlock flags.

## Known limits

- **Tested in creative mode only** in version 1.0.3. SBR ran in a creative save on 25 December 2026: its log shows four Enclave files accepted, none skipped, and items applied. On 24 December 2026 the shared streets with internal IDs 103 to 109 were tested in game.
- **Not tested** in version 1.0.3: a normal game, saving and reloading inside an Enclave, two saves loaded in one game process, co-op, the three Enbesa streets (internal IDs 110 to 112; the quay streets 113 and 114 are never in a tab), the goods filter, add-on files, FeatureUnlock flag rows, `protected` removal rules, attractiveness `CitySizes` rows from two Enclaves, and placing other animals on an Enclave's own map.
- **Co-op:** locks count for the whole company, while the script runs on each player's computer. Two players in different sessions can change each other's build menu.
- **Shared Mod1 lists:** all Enclaves on Mod1 share one four-festival list, one goods filter, one right-click menu, one island pool, one set of garden bonuses and one set of animals.
- **One region slot shows one wheel and one quick bar row:** the game keys the right-click wheel and the quick bar by region, so one region slot (Mod1) shows one right-click wheel for every Enclave. Every Enclave keeps its own region card in the map and region menus. The Old World row carries two roads (Dirt Road and Paved Street) as a workaround for a second Enclave falling back to that row.
- **Computer rivals:** nothing in the files keeps a rival in one Enclave from using another Enclave's buildings.
- **Other mods' buildings:** they need the Mod1 tag before they can be built in an Enclave.
- **Flags and `own_trigger`:** SBR cannot remember an `own_trigger` item across Enclaves unless a `flags` row covers it; an uncovered item gets `own_trigger_unremembered:<GUID>` in the log.
