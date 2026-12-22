# Session Based Regions

Session Based Regions (SBR) is one shared Anno 1800 mod. Other mods build **Enclaves** on top of it. An Enclave is a session (a separate map you travel to) that a mod makes inside a vanilla region. SBR shows the Enclave's own build menu there and hides the host region's menu.

Mod ID `session_based_regions`, version `1.0.1`. Streets Unified is built in: all seven streets and the four Streets tabs are unlocked from the start in every region, and the bottom bar shows each region's own roads (the Arctic shows Snow Street only). The right-click menu is off inside an Enclave and back on outside.

## Install

Players do not install SBR on its own. It comes inside an Enclave mod (for example Land of Harvests or The Golden Fibre), as a nested folder in that mod. Install the Enclave mod and start the game with the mod loader (GU17 or later).

Enclave makers: download `Session_Based_Regions_<version>.zip` from the [Releases](../../releases) page and bundle the zip contents as a nested folder inside your mod. If several mods carry SBR, the loader keeps the copy with the highest version.

## How it works

Three scripts in `Source/data/script/`:
- `scanner.lua` reads all active mods at each load. It was checked against the official loader on more than 2,700 mod parts.
- `sbr.lua` locks and unlocks build menus and restores progress per save.
- `sbr_features.lua` holds the side features: streets and the right-click switch.

## For Enclave mod makers

Ship `data/sbr/enclave.json` in your own mod. It is format 1: plain JSON data, read by SBR at runtime and never executed. A mod that adds to someone else's Enclave ships `data/sbr/addons/<enclave_mod_id>.json` (exact name, because SBR cannot list folders).
- Two mods claiming one session are both skipped.
- An add-on may list only its own mod's buildings.
- `start` and `entry` are separate unlock rules.
- Problems go to `SBR.log`. There is no in-game message.

The full format description will follow later.

## Test status

Tested in game on 2026-12-23, in a creative save: the scanner, three Enclave files, and switching between Enclaves and host regions.

Not tested in game yet: returning home in a normal save, reloading a save made inside an Enclave, the right-click switch, the Arctic bottom bar and co-op.

## Known limits

- **Co-op:** two players in different sessions can change each other's build menu.
- **Older saves:** loading an older save made inside an Enclave may give back something you unlocked later than that save.
- **Deleted files:** do not delete SBR's `SBR_state_*` files in the game's `logs` folder while your save is inside an Enclave. Some mod buildings and earned items could then stay locked at home.

## Repository layout

`Source/` is the mod (zip its contents for a release), plus `CHANGELOG.md`, `CREDITS.md` and `LICENSE`. No zip is stored in the repository.

## Licence

MIT, see [LICENSE](LICENSE). If you use or build on SBR, a credit to Panther is appreciated. Anno 1800 is a trademark of Ubisoft. This project is not affiliated with Ubisoft.
