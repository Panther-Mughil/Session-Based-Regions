# SBR 1.0.3 features

This is a short guide for players and mod makers. **Version 1.0.3 has been tested in creative mode only.**

SBR comes inside mods that add Enclaves. An Enclave is a session (a separate map you travel to) with its own build menu. Since SBR 1.0.3 every Enclave uses the game's free region slot **Mod1**.

## Runtime scan

SBR reads your active mods when the game runs and reads each mod's Enclave file and add-on files. It does not read asset XML and does not scan the game's construction menus, so a GUID below 1,000,000,000 is refused and plain GUID mistakes are not caught. Problems are written to the log, not shown in game.

## Enclaves

- Each Enclave has its own region, map and session on Mod1. SBR does not make them for you.
- Inside an Enclave, its earned items are shown and the items of the other Enclaves are locked.
- Outside every Enclave (a vanilla region or the world map) SBR changes nothing.
- When only one Enclave is installed, there is nothing to lock from another Enclave.
- Earned progress is remembered per Enclave across trips and reloads: the start and entry lists, the highest population each tier has ever reached, and any item that was unlocked when it had to be locked for another Enclave.
- In creative mode every item the Enclave lists is open.
- Items listed in `tier_good` are never locked. Goods, goods lists, fertilities and population assets belong there.

Mod makers: see [The Enclave file](enclave_file.md).

## Mod1 build menu

SBR creates an empty Mod1 build menu for both menu views. It holds one shared **Network** tab. SBR also creates the Mod1 containers for the pin buttons and the right-click menu. An Enclave mod adds its own tabs and buildings to the Mod1 build menu.

## Ornament menu

SBR adds a Mod1 ornament menu behind the tree button, with tabs for Old World, New World, Enbesa, Arctic, Special, Creative, Park, City and Industry. Every vanilla ornament of every region is allowed in Mod1.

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

SBR adds its own **Filter by Good Type - Mod1** and a complete copy of the product lists behind it. New World-only products are left out and shared goods are included, so the Mod1 trading posts use the Mod1 list.

## Specialist lists

SBR defines ten Mod1 specialist target pools and joins them to the game's own lists. Enclave mods add their buildings to SBR's lists instead of joining the game's lists one by one.

## Special buildings

SBR tags the game's special buildings and modules (power plants, docklands, monuments, harbours and others) so Mod1 is allowed for them. The tag adds no menu entry; an Enclave file lists what it wants.

## Slim Tabs

Construction menu tabs are narrower, so about 10 fit instead of 7. Another mod that only narrows the tabs is switched off.

## Tab Fusion

Old World only, in the tier view. It acts only when there are **more than 10 tabs**. It joins one pair at a time until the tabs fit:

1. Tourists and Scholars
2. Farmers and Workers
3. Engineers and Investors

Another mod that only joins these tabs is switched off. Mods that sort buildings into folders keep working.

## Logs and state files

They are in the game's `logs` folder, or in `Documents/Anno 1800/logs` if that cannot be written. All names start with `SBR2_`.

| File | What it is |
|---|---|
| `SBR2_log.txt` | main log, including `enclave_ok` and `enclave_skip` |
| `SBR2_state_earned_<participant>_<save>.txt` | earned items remembered per Enclave for this save |

## Known limits

- **Tested in creative mode only** in version 1.0.3. SBR ran in a creative save on 25 December 2026: its log shows four Enclave files accepted, none skipped, and Marudia's items applied. On 24 December 2026 the owner tested the shared streets with internal IDs 103 to 109.
- **Not tested** in version 1.0.3: a normal game, saving and reloading inside an Enclave, co-op, the three Enbesa streets (internal IDs 110 to 112; the quay streets 113 and 114 are never in a tab), the goods filter and the specialist lists.
- **Co-op:** locks count for the whole company, while the script runs on each player's computer. Two players in different sessions can change each other's build menu.
- **Shared Mod1 lists:** all Enclaves on Mod1 share one festival list, one goods filter, one right-click menu, one island pool and one set of animals.
- **Computer rivals:** nothing in the files keeps a rival in one Enclave from using another Enclave's buildings.
- **Other mods' buildings:** they need the Mod1 tag before they can be built in an Enclave.
- **State files:** do not delete `SBR2_state_earned_*` while your save is inside an Enclave. Some mod buildings and earned items could stay locked.
