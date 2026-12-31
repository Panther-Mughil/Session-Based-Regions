# Session Based Regions

Session Based Regions (SBR) is one shared Anno 1800 mod. Other mods build **Enclaves** on top of it. An Enclave is a session (a separate map you travel to) that a mod adds. Since SBR 1.0.3 every Enclave uses the game's free region slot **Mod1**, with its own buildings and its own build menu.

Mod ID `session_based_regions`, version `1.0.3`. SBR creates an empty Mod1 build menu with one shared Networks tab, a Mod1 ornament menu, a Mod1 product filter (seven assets) and an empty Mod1 `AttractivenessConfig` (`CitySizes`). It owns twelve shared streets: nine buildable in the Network tab and three quay streets, and four Mod1-only animal copies. It tags no base-game building, module, slot or animal. Inside an Enclave, SBR shows that Enclave's earned items and locks the items of the other Enclaves. Outside every Enclave it changes nothing.

## Install

Players do not install SBR on its own. It comes inside an Enclave mod, as a nested folder in that mod. Install the Enclave mod and start the game with the mod loader (GU17 or later).

Enclave makers: download `Session_Based_Regions_<version>.zip` from the [Releases](../../releases) page and bundle the zip contents as a nested folder inside your mod. If several mods carry SBR, the loader keeps the copy with the highest version.

## How it works

Four scripts in `Source/data/script/` (plus four beat scripts):
- `scanner.lua` scans once per game start and reads only each active mod's Enclave file and add-on files. It retries a failed scan up to 5 tries, then writes one clear line. It reads no asset XML and no base-game data.
- `sbr.lua` shows the current Enclave's earned items and locks the other Enclaves' items for each save. It uses a light tick and a full pass at least every 30 s.
- `quick_menus.lua` (trigger Run Enclave Quick Menus 2001229999, 5000 ms backup timer) is the quick bar and wheel module. It turns the right-click wheel off inside an Enclave, restores the player's own setting outside, and remembers it once in a short-lived `SBR2_rightclick.txt`. It reads Enclave sessions only from the scanner's published result and is independent of `sbr.lua`.
- `watch.lua` watches SBR's three timers (Run Enclaves 2001229997 at 500 ms, Run Enclave Quick Menus 2001229999 at 5000 ms, Run Enclave Scanner 2001229998 at 7000 ms), revives a frozen SBR timer, and runs the core and quick menu ticks on session enter and after a save load; Run Enclaves On Travel (2001229996) starts the script chain on SessionEnter.

## For Enclave mod makers

Ship `data/sbr/enclave.json` in your own mod. It is format 2: plain JSON data, read by SBR at runtime and never executed. A mod that adds to, changes or removes someone else's Enclave items ships `data/sbr/addons.json` (one file with a section per Enclave) or `data/sbr/addons/<enclave_mod_id>.json` (exact name, because SBR cannot list folders). An add-on needs no permission from the Enclave's author.

Your mod must also provide its own Region asset with `<RegionID>Mod1</RegionID>` and its own map and session. It makes its own Mod1 copies of the slots, buildings and animals it uses, and names its slot buildings in the Region's `SlotBuildings`. SBR tags no base-game content. See [The Enclave file](docs/enclave_file.md).

- A format-1 Enclave file is refused: change `sbr_enclave_format` to `2`, use the nine `network` names below, and set `host` to `"mod1"` or leave it out.
- Two mods claiming one session: the first by `ModID` stays, the other file is refused and named.
- List each tab in `tabs` and also in `start`, `entry` or `population`.
- Use `flags` rows for items your own FeatureUnlock flag unlocks; an `own_trigger` item with no flags row gets a warning because SBR cannot remember it.
- Problems go to `SBR2_log.txt`. There is no in-game message.

### Network items

The optional `network` part sets when the shared Mod1 streets open inside your Enclave. It has nine names: `dirt_road`, `brick_road`, `snow_road`, `quay`, `railway`, `canal`, `enbesa_dirt_road`, `enbesa_brick_road` and `enbesa_quay`. Each is `"start"`, `"never"`, or a tier from your file's `tiers` and a population count. Dirt road and brick road are open from the start; the rest stay closed if left out.

```json
"network": {
  "dirt_road": "start",
  "brick_road": "start",
  "quay": { "tier": "uzhavar", "count": 100 },
  "railway": "never"
}
```

Full guides: [The Enclave file](docs/enclave_file.md), [SBR 1.0.3 features](docs/features.md) and [SBR GUIDs](docs/guids.md).

## Community GuidRanges claims

SBR's claims in the community GuidRanges list (pull request 184, merged 2026-12-24): region **Mod1**, and the street InternalIDs 103 to 114. Each ID matches the `InternalID` in `Source/data/sbr/network.include.xml`.

| InternalID | Street | GUID |
|---|---|---|
| 103 | Enclave Dirt Road | 2001229801 |
| 104 | Enclave Paved Street | 2001229802 |
| 105 | Enclave Quay | 2001229803 |
| 106 | Enclave Railway | 2001229805 |
| 107 | Enclave Canal | 2001229806 |
| 108 | Enclave Snow Road | 2001229807 |
| 109 | Enclave Quay Street | 2001229804 |
| 110 | Enclave Desert Road | 2001229809 |
| 111 | Enclave Desert Paved Street | 2001229810 |
| 112 | Enclave Desert Quay | 2001229811 |
| 113 | Enclave Desert Quay Street | 2001229812 |
| 114 | Enclave Snow Quay Street | 2001229808 |

## What breaks from 1.0.2

- Every Enclave file must be format 2 (`sbr_enclave_format: 2`) and every Enclave must live on Region Mod1.
- `host` no longer picks a region; only Mod1 is accepted.
- `network` uses the nine shared Mod1 street names; `paved_road` is now `brick_road`, and `network_style` is removed.
- SBR no longer hides a host region's menu or restores it. The right-click menu switch returns as the separate `quick_menus` module (wheel off inside Enclaves, player's setting restored outside), and the Old World quick bar's second pin is Paved Street (1010035).
- SBR writes `SBR2_log.txt` and the temporary right-click state file `SBR2_rightclick.txt`; the earned-item state file and ledger are removed, and progress uses the author's own FeatureUnlock flags in `flags` rows.
- SBR adds no Mod1 tag to base-game content: authors make their own copies of buildings, slots and animals (except SBR's four shared animal sets). 

## Test status

Version 1.0.3 has been tested in creative mode only.

SBR ran in a creative save on 2026-12-25: its log shows four Enclave files accepted, none skipped, and items applied. On 2026-12-24 the owner tested the shared streets with internal IDs 103 to 109 in game, and four Enclave files were accepted and three Enclaves opened in one save.

Not tested: a normal game, saving and reloading inside an Enclave, two saves loaded in one game process, co-op, the three Enbesa streets (internal IDs 110 to 112; the quay streets 113 and 114 are never in a tab), the goods filter, add-on files, FeatureUnlock flag rows, `protected` removal rules, attractiveness `CitySizes` rows from two Enclaves, and placing other animals on an Enclave's own map.

## Known limits

- **Co-op:** locks count for the whole company, so two players in different sessions can change each other's build menu.
- **Shared Mod1 lists:** all Enclaves on Mod1 share one festival list, one goods filter, one right-click menu, one island pool and one set of animals.
- **Computer rivals:** nothing in the files keeps a rival in one Enclave from using another Enclave's buildings.
- **Other mods' buildings:** they need the Mod1 tag before they can be built in an Enclave.
- **Flags and `own_trigger`:** SBR stores no earned file; an `own_trigger` item is remembered across Enclaves only while a `flags` row covers it. Otherwise the log carries `own_trigger_unremembered:<GUID>`.
- **One region slot shows one wheel:** the game keys the right-click wheel and quick bar by region, so Mod1 shows one right-click wheel for every Enclave. Every Enclave keeps its own region card in the map and region menus. The Old World quick bar row carries both Dirt Road and Paved Street as a workaround for a second Enclave falling back to that row.

## Repository layout

`Source/` is the mod (zip its contents for a release) and `docs/` holds the guides, plus `CHANGELOG.md`, `CREDITS.md` and `LICENSE`. No zip is stored in the repository.

## Licence

MIT, see [LICENSE](LICENSE). If you use or build on SBR, a credit to Panther is appreciated. Anno 1800 is a trademark of Ubisoft. This project is not affiliated with Ubisoft.
