# Session Based Regions

Session Based Regions (SBR) is one shared Anno 1800 mod. Other mods build **Enclaves** on top of it. An Enclave is a session (a separate map you travel to) that a mod adds. Since SBR 1.0.3 every Enclave uses the game's free region slot **Mod1**, with its own buildings and its own build menu.

Mod ID `session_based_regions`, version `1.0.3`. SBR creates an empty Mod1 build menu with one shared Network tab, a Mod1 ornament menu, a Mod1 goods filter, specialist target lists and the special buildings Mod1 allows. SBR owns twelve shared streets: nine buildable in the Network tab and three quay streets. Inside an Enclave, SBR shows that Enclave's earned items and locks the items of the other Enclaves. Outside every Enclave it changes nothing.

Two small parts come nested inside SBR:

- **Slim Tabs** makes the construction menu tabs narrower, so about 10 fit instead of 7.
- **Tab Fusion** joins population tabs in the Old World when there are more than 10 tabs. Other mods that only join or narrow the tabs are switched off.

## Install

Players do not install SBR on its own. It comes inside an Enclave mod (for example Land of Harvests or The Golden Fibre), as a nested folder in that mod. Install the Enclave mod and start the game with the mod loader (GU17 or later).

Enclave makers: download `Session_Based_Regions_<version>.zip` from the [Releases](../../releases) page and bundle the zip contents as a nested folder inside your mod. If several mods carry SBR, the loader keeps the copy with the highest version.

## How it works

Two scripts in `Source/data/script/`:
- `scanner.lua` reads each active mod's Enclave file and add-on files. It reads no asset XML.
- `sbr.lua` shows the current Enclave's earned items and locks the other Enclaves' items for each save.

## For Enclave mod makers

Ship `data/sbr/enclave.json` in your own mod. It is format 2: plain JSON data, read by SBR at runtime and never executed. A mod that adds to someone else's Enclave ships `data/sbr/addons/<enclave_mod_id>.json` (exact name, because SBR cannot list folders).

Your mod must also provide its own Region asset with `<RegionID>Mod1</RegionID>` and its own map and session. See [The Enclave file](docs/enclave_file.md).

- A format-1 Enclave file is refused: change `sbr_enclave_format` to `2`, use the nine `network` names below, and set `host` to `"mod1"` or leave it out.
- Two mods claiming one session are both skipped.
- List each tab in `tabs` and also in `start`, `entry` or `population`.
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

Full guides: [The Enclave file](docs/enclave_file.md) and [SBR 1.0.3 features](docs/features.md).

## Community GuidRanges claims

SBR's claims in the community GuidRanges list (pull request 184, merged 2026-12-24): region **Mod1**, and the street InternalIDs 103 to 114. Each ID matches the `InternalID` in `Source/data/config/export/main/asset/network_mod1.xml`.

| InternalID | Street | GUID |
|---|---|---|
| 103 | SBR Dirt Road | 2001228002 |
| 104 | SBR Brick Road | 2001228003 |
| 105 | SBR Quay | 2001228004 |
| 106 | SBR Rails | 2001228007 |
| 107 | SBR Canal | 2001228011 |
| 108 | SBR Snow Street | 2001228115 |
| 109 | SBR Quay Street | 2001228119 |
| 110 | SBR Enbesa Dirt Road | 2001228120 |
| 111 | SBR Enbesa Brick Road | 2001228121 |
| 112 | SBR Enbesa Quay | 2001228122 |
| 113 | SBR Enbesa Quay Street | 2001228123 |
| 114 | SBR Arctic Quay Street | 2001228124 |

## What breaks from 1.0.2

- Every Enclave file must be format 2 (`sbr_enclave_format: 2`) and every Enclave must live on Region Mod1.
- `host` no longer picks a region; only Mod1 is accepted.
- `network` uses the nine shared Mod1 street names; `paved_road` is now `brick_road`, and `network_style` is removed.
- SBR no longer hides a host region's menu or restores it, and the right-click menu switch and quick-bar road shortcut are removed.
- Logs and state files now start with `SBR2_`.

## Test status

Version 1.0.3 has been tested in creative mode only.

SBR ran in a creative save on 2026-12-25: its log shows four Enclave files accepted, none skipped, and Marudia's items applied. On 2026-12-24 the owner tested the shared streets with internal IDs 103 to 109 in game, and four Enclave files were accepted and three Enclaves opened in one save.

Not tested: a normal game, saving and reloading inside an Enclave, co-op, the three Enbesa streets (internal IDs 110 to 112; the quay streets 113 and 114 are never in a tab), the goods filter and the specialist lists.

## Known limits

- **Co-op:** locks count for the whole company, so two players in different sessions can change each other's build menu.
- **Shared Mod1 lists:** all Enclaves on Mod1 share one festival list, one goods filter, one right-click menu, one island pool and one set of animals.
- **Computer rivals:** nothing in the files keeps a rival in one Enclave from using another Enclave's buildings.
- **Other mods' buildings:** they need the Mod1 tag before they can be built in an Enclave.
- **State files:** do not delete SBR's `SBR2_state_earned_*` files in the game's `logs` folder while your save is inside an Enclave. Some mod buildings and earned items could then stay locked.

## Repository layout

`Source/` is the mod (zip its contents for a release) and `docs/` holds the guides, plus `CHANGELOG.md`, `CREDITS.md` and `LICENSE`. No zip is stored in the repository.

## Licence

MIT, see [LICENSE](LICENSE). If you use or build on SBR, a credit to Panther is appreciated. Anno 1800 is a trademark of Ubisoft. This project is not affiliated with Ubisoft.
