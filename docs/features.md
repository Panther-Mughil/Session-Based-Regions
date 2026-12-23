# SBR 1.0.2 features

This is a short guide for players and mod makers. **Version 1.0.2 is not tested in game yet.**

SBR comes inside mods that add Enclaves. An Enclave is a session (a separate map you travel to) with its own build menu, inside an existing region.

## Runtime scan

SBR reads your active mods when the game runs, so it works out what to hide from the mods you actually have. It reads them again if mods are reloaded during a game. It also reads each mod's Enclave file. Problems are written to the log, not shown in game.

## Enclaves

- Inside an Enclave you see its own items. The host region's items are hidden.
- Back home the host menu returns and the Enclave's items are hidden.
- What you have unlocked is remembered per save and given back when you return.
- In creative mode everything in the Enclave's unlock lists is open.
- Ornament mode is not changed.
- Goods, fertilities and population assets defined by mods are never locked.

Mod makers: see [The Enclave file](enclave_file.md).

## Network tab

Each base region has a **Network** tab, first in both the tier view and the type view. It holds the game's own roads, railways, quays and Enbesa's canal. These items are moved out of their old tabs. In the Arctic the tab holds only the road.

## Unlock levels

At home the items open at the base-game levels. Inside an Enclave, the Enclave file sets the levels for paved road, quay, railway and canal. By default the paved road is open and the others are closed. An item opened early inside an Enclave is locked again at home. Dirt roads and the Arctic road are always open. In creative mode the paved road, quay and Old World and New World railway are all open at home; Enbesa's railway is left to the base game. Details are in [the network part](enclave_file.md#the-network-part).

## Quick bar roads

In the bottom build bar, the residence shortcut is replaced with the paved road in the Old World, New World and Enbesa. In the Arctic, the Explorer Shelter shortcut is removed, leaving one road.

## Right-click menu switch

The right-click menu is turned off inside an Enclave. Outside, SBR puts your own setting back.

## Slim Tabs

Construction menu tabs are narrower, so about 10 fit instead of 7. Slim Tabs switches off the **More Construction Menu Tabs** mod, which does the same job.

## Tab Fusion

Old World only, in the tier view. It acts only when there are **more than 10 tabs**. It joins one pair at a time until the tabs fit:

1. Tourists and Scholars
2. Farmers and Workers
3. Engineers and Investors

It replaces **Jakob's Merge Tabs**, which does the same job, so SBR switches that mod off. **Jakob's Compact Menus** is not switched off.

## Other

Two AI-only items used by the New Horizons mod are kept locked for the player.

## Logs and state files

They are in the game's `logs` folder, or in `Documents/Anno 1800/logs` if that cannot be written.

| File | What it is |
|---|---|
| `SBR.log` | main log, including `enclave_ok` and `enclave_skip`. It is only added to, so it grows |
| `SBR_scan3.log` | details of the last mod scan |
| `SBR_scan3_cache.txt` | the scan result |
| `SBR_state_*` | what SBR remembers about your saves and settings. Do not delete |
| `SBR_debug.log` | extra detail, written only if a file called `SBR_debug.on` is in the folder |

## Known limits

- **Not tested in game** in version 1.0.2.
- **Co-op:** two players in different sessions can change each other's build menu.
- **Older saves:** loading an older save made inside an Enclave may give back something you unlocked later than that save.
- **State files:** do not delete `SBR_state_*` while your save is inside an Enclave. Some mod buildings and earned items could stay locked at home.
