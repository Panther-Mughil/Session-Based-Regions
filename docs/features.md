# SBR 1.0.3 features

This is a short guide for players and mod makers. **Version 1.0.3 has been tested in creative mode only.**

SBR comes inside mods that add Enclaves. An Enclave is a session (a separate map you travel to) with its own build menu. Since SBR 1.0.3 every Enclave uses the game's free region slot **Mod1**.

## Runtime scan

SBR runs `scanner.lua` (scan), `sbr.lua` (unlock and lock items), `quick_menus.lua` (right-click wheel switch) and `watch.lua` (timer repair and game events), with four small beat scripts (`beat_main.lua`, `beat_quick.lua`, `beat_scan.lua`, `beat_travel.lua`). SBR scans once per game start and reads only each active mod's Enclave file and add-on files. It reads `modinfo.json` only for a mod that has such a file, and it never reads asset XML, base-game data or other mod files. A GUID below 1,000,000,000 is refused and plain GUID mistakes are not caught. If the scan fails or `mod-loader.log` is not found, SBR retries up to 5 tries at least 2 s apart and then writes one line `enclave_scan_skip reason=no_mod_loader_log ...`; the log folder is probed once per game start. Problems are written to `SBR2_log.txt`, not shown in game.

## Enclaves

- Each Enclave has its own region, map and session on Mod1, and makes its own Mod1 copies of its buildings, slots and animals. SBR does not make them for you.
- Inside an Enclave, its earned items are shown and the items of the other Enclaves are locked. On a session change and on each full pass (about every 30 s) the other Enclaves' lockable items are relocked even when already locked, so a grey preview left visible by another Enclave's trigger is hidden again; the current Enclave's own items, base-game items, `tier_good` items and shared Network items are never touched.
- Outside every Enclave (a vanilla region or the world map) SBR changes nothing.
- When only one Enclave is installed, there is nothing to lock from another Enclave.
- SBR stores no earned-item state file. The only state file is `SBR2_rightclick.txt`, the player's own right-click menu setting remembered while the wheel is turned off inside an Enclave. On each pass SBR works out an Enclave's open items from its `start`, `entry` and `population` rows (using the save's highest-ever counts), the author's own FeatureUnlock flags in `flags` rows, and creative mode.
- Inside every registered Enclave the right-click wheel is turned off. Outside every Enclave, the world map included, the player's own setting comes back. The original setting is remembered once and never overwritten by SBR's off; the restore is checked against the option until it holds, then the remembered value is dropped. An unchanged tick does no file access and no option write.
- In creative mode every item the Enclave lists is open.
- Items listed in `tier_good` are never locked. Goods, goods lists, fertilities and population assets belong there. Enclaves and add-ons may share a `tier_good` GUID, but a `tier_good` entry is refused when another Enclave lists that GUID as a lockable item.

## Timers and self-repair

SBR has three timer triggers: **Run Enclaves** (2001229997) every 500 ms, **Run Enclave Quick Menus** (2001229999) every 5000 ms and **Run Enclave Scanner** (2001229998) every 7000 ms. Each starts with its beat script (`beat_main.lua`, `beat_quick.lua` or `beat_scan.lua`), then runs `scanner.lua`, `sbr.lua`, `quick_menus.lua` and `watch.lua`. `watch.lua` revives an SBR timer that has not beaten while the other timers have beaten at least twice since its own last beat and their summed cycles exceed four of its own cycles plus 5 s. It calls `ts.Conditions.RegisterTriggerForCurrentParticipant` once in `pcall`, resets that timer's count, and logs `timer_revive name=… try=…`; when the timer beats again it logs `timer_back name=…`. At most 3 tries per timer per load, and only SBR's own three timers are watched; no other mod's trigger is touched.

**Run Enclaves On Travel** (2001229996) fires on SessionEnter with the same script list led by `beat_travel.lua`. It is not a timer and is never treated as frozen; travelling once starts SBR even if all three timers froze. Native Lua game events additionally run `sbr.lua` and `quick_menus.lua` when a session is entered and after a save is loaded (UI state 60 left, after a 700 ms delay), clearing beats, tries and the core's cached pass state on load. Every event callback is protected by `pcall`.

Mod makers: see [The Enclave file](enclave_file.md) and [SBR GUIDs](guids.md).

## Mod1 build menu

SBR creates an empty Mod1 build menu for both menu views. It holds one shared **Networks** tab. SBR also empties the ready-made pin buttons in every base region and in Mod1 (all eight slots stay, empty; the road hotkeys stay) and owns the Mod1 right-click menu. The right-click menu is one neutral wheel for every Enclave (Enclave Quay, the vanilla tool buttons, Enclave Dirt Road and Enclave Paved Street); Enclave mods do not add their own buildings to it. An Enclave mod adds its own tabs and buildings to the Mod1 build menu.

The quick bar starts empty in every base region (Old World, New World, Arctic and Enbesa), so the second Enclave starts empty too; the player pins the buttons they like, and the game keeps pins already saved. SBR empties the ready-made buttons in all base regions, so a player with SBR knows why; other mods' rows (Mod2, Mod3) are not touched.

The right-click wheel switch lives in the separate `quick_menus` module (`data/sbr/quick_menus.include.xml`, `quick_menus.lua`; trigger Run Enclave Quick Menus 2001229999, 5000 ms backup timer). The quick bar itself is emptied by plain ModOps in `data/sbr/menu.include.xml`; the ornament AssociatedRegions edits are in `data/sbr/ornament_regions.include.xml`; no script touches pins. It reads which sessions are Enclaves only from the scanner's published result. If the scan is not ready it does nothing and retries. The module and `sbr.lua` do not depend on each other's order, and either failing leaves the other working.

## Ornament menu

SBR adds a Mod1 ornament menu behind the tree button with one **Ornaments** tab (2001229820), holding 16 groups (2001229821 to 2001229836) with the ornaments directly inside, so every ornament is two clicks from the bar like vanilla. The vanilla creative Culture tab (17914) stays beside it unchanged. Every vanilla ornament of every region is allowed in Mod1, and SBR never hides ornaments. No group contains another group: the former nested base-game groups City Tiling, Vending Stalls, Park Fences and Park Statues are flattened into the 16 groups.

An Enclave mod adds its own tab beside Ornaments with two `add` ModOps on ConstructionMenu (25000035): `Path="/Values/ConstructionMenu/RegionMenu/Mod1/OrnamentsMode/OrnamentsSource/Categories"` and `Path="/Values/ConstructionMenu/RegionMenu/Mod1/OrnamentsMode/OrnamentsCategory/Categories"`.
Each adds one `<Item><Category>YOUR_TAB</Category></Item>`; load after `session_based_regions` so the Mod1 row exists first.

## Network items

SBR owns twelve shared streets. Nine are buildable and sit in the Network tab:

| Name | What it is |
|---|---|
| Enclave Dirt Road | dirt road, built from the start |
| Enclave Paved Street | paved street, built from the start |
| Enclave Quay | quay |
| Enclave Railway | railway |
| Enclave Canal | canal |
| Enclave Snow Road | Arctic snow road |
| Enclave Desert Road | Enbesa desert road |
| Enclave Desert Paved Street | Enbesa desert paved street |
| Enclave Desert Quay | Enbesa desert quay |

The other three are quay streets: a road dragged on water becomes the quay street of its own set. They are never in a tab, the quick bar or an Enclave file.

Enclave Dirt Road (2001229801) and Enclave Paved Street (2001229802) are also allowed in the Old World (`AssociatedRegions` `Moderate;Mod1`), so a pinned road builds there without a red region list; the other streets stay Mod1 only.

Inside an Enclave, its file sets when each of the nine buildable items opens: from the start, never, or at a population tier and count. `dirt_road` and `brick_road` are open from the start by default; the rest are closed. `"never"` keeps an item closed in normal and creative mode. Details are in [the network part](enclave_file.md#the-network-part).

## Goods filter

SBR's goods menu is seven assets: the **Enclave Product Filter** (2001229840) and six main lists (2001229841 to 2001229846): Enclave Product List (All Goods), Enclave Product List (Consumer Goods), Enclave Product List (Construction Materials), Enclave Product List (Raw Materials), Enclave Product List (Agricultural Products) and Enclave Product List (Intermediate Products). SBR's lists are its own, built region by region: New World, Old World, Arctic and Enbesa entries sit directly in each list. Enclave Product List (Construction Materials) uses the shared Construction Materials list (501957) for the Old World, New World and Arctic, and Enbesa's own (502168). Other region mods' lists are added only when that region mod is installed. Vanilla and other mods' lists are never edited.

An Enclave makes the product lists for its own people and its own goods, then puts its goods at the **top** of SBR's six main lists, as each base-game region shows its own goods first: use `Type="addPrevSibling"` before the first New World entry.

## Specialist lists

SBR owns five tourist reward lists of its own: Enclave Visiting Specialists Common (2001229870), Uncommon (2001229871), Rare (2001229872), Epic (2001229873) and Legendary (2001229874). Sixteen own Mod1 city-level pools (2001229875 to 2001229890) point at them, with the game's weights. An Enclave adds its specialists to those five lists without changing the Old and New World pools. Enclave buildings join the base game's own specialist target lists (`ItemEffectTargetPool`).

## Shared Mod1 region settings

- **Garden bonuses:** the five botanical garden sets point at SBR's own GuildhouseBuff copies (2001229860 to 2001229864), each with +25% productivity, an empty `EffectTargets` list and no `AddedFertility`. An Enclave adds its farms to `EffectTargets` and brings its own botanical garden building.
- **Festivals:** Mod1 allows `ArtsFestival;Commemoration;Carnival;AnarchyFest`.
- **Newspaper and music:** Mod1 has no first-island settled article row; the newspaper is on. Region music state is Default (205079).
- **Map spots:** the map holds a marker (mining 1000029, clay 100417, oil 100849, Arctic gas 113750, Arctic mining 116037); the map's own mapping or the game swaps it for a deposit, and the Enclave brings its own deposits. Mod1 slot counts per island sit halfway between the Old World and New World values, and MaxDecorationIslands is 10.

## Base-game content, slots and animals

SBR tags no base-game building, module, slot or animal with `Mod1`, apart from its own four animal copies (see below). An Enclave makes its own Mod1 copy of any base-game building it wants.

A mine, clay, oil, gas or river slot is an ordinary asset that needs only a GUID. Each Enclave brings its own slot copies, and its Region asset's `SlotBuildings` names the building for each slot type. SBR shares no slot, including the base-game Clay Deposit (101061). The map holds a marker (mining 1000029, clay 100417, oil 100849, Arctic gas 113750, Arctic mining 116037); the map's own mapping or the game swaps it for a deposit from the Enclave's own deposits.

SBR owns four Mod1-only animal sets copied from the base game: seagull, small fish, blue whale and orca. They show in every Enclave. Authors place other animals on their own map instead and never add to the shared Mod1 animal list. **Placing animals on your own map is not proven yet** and needs a game test.

## Attractiveness and incidents

SBR enables `AttractivenessConfig` on HappinessBalancing (141576) for Mod1 with an empty `CitySizes` list. Each Enclave adds `CitySizes` rows for its own population levels.

SBR keeps the shared base for fire, riot, illness, explosion and arctic illness, with its own Mod1 incident flags: Enclave Fire Incidents (2001229850), Enclave Riot Incidents (2001229851), Enclave Illness Incidents (2001229852) and Enclave Explosion Incidents (2001229853). The Mod1 incident start row on GeneralIncidentConfiguration (2001023), the Mod1 workforce value row on GoodValueBalancing (142977) and the Mod1 commuter pier row on ObjectmenuCommuterHarbourScene (501065) are empty. Each Enclave adds its own workers, workforce values and a population and count for each incident it wants; see [Fire, riot and illness chance](enclave_file.md#fire-riot-and-illness-chance) for short examples. Without an incident entry for your people, the behaviour is not tested.

Per-building chance is the author's own: `IncidentInfectable/IncidentInfectionChanceFactors` (such as `BaseChance`, `DensityFactor` and `DensityDistance`) on each building asset.

## Logs and state files

SBR writes one log file, `SBR2_log.txt`, in the game's `logs` folder, or in `Documents/Anno 1800/logs` if that cannot be written. The `apply` line carries `relocked_grey=<n>` on a session change. Its one state file is `SBR2_rightclick.txt`, which holds the player's own right-click setting while the wheel is off inside an Enclave; it is removed after the setting is restored and has held for 5 s outside Enclaves. There is no earned-item file in SBR 1.0.3. Flag progress lives in the savegame through the author's own FeatureUnlock flags.

## Known limits

- **Tested in creative mode only** in version 1.0.3. SBR ran in a creative save on 25 December 2026: its log shows four Enclave files accepted, none skipped, and items applied. On 24 December 2026 the shared streets with internal IDs 103 to 109 were tested in game.
- **Not tested** in version 1.0.3: a normal game, saving and reloading inside an Enclave, two saves loaded in one game process, co-op, the three Enbesa streets (internal IDs 110 to 112; the quay streets 113 and 114 are never in a tab), the goods filter, add-on files, FeatureUnlock flag rows, `protected` removal rules, attractiveness `CitySizes` rows from two Enclaves, and placing other animals on an Enclave's own map.
- **Co-op:** locks count for the whole company, while the script runs on each player's computer. Two players in different sessions can change each other's build menu.
- **Shared Mod1 lists:** all Enclaves on Mod1 share one four-festival list, one goods filter, one right-click menu, one island pool, one set of garden bonuses and one set of animals.
- **One region slot shows one wheel and one quick bar row:** the game keys the right-click wheel and the quick bar by region, so one region slot (Mod1) shows one right-click wheel for every Enclave. Every Enclave keeps its own region card in the map and region menus. The Old World row is the fallback for a second Enclave, and SBR empties the ready-made buttons there too, so it starts empty like every other row.
- **Computer rivals:** nothing in the files keeps a rival in one Enclave from using another Enclave's buildings.
- **Other mods' buildings:** they need the Mod1 tag before they can be built in an Enclave.
- **Flags and `own_trigger`:** SBR cannot remember an `own_trigger` item across Enclaves unless a `flags` row covers it; an uncovered item gets `own_trigger_unremembered:<GUID>` in the log.
