# Session Based Regions

Session Based Regions (SBR) is one shared Anno 1800 mod. Other mods build **Enclaves** on top of it. An Enclave is a session (a separate map you travel to) that a mod makes inside a vanilla region. SBR shows the Enclave's own build menu there and hides the host region's menu.

Mod ID `session_based_regions`, version `0.1.0` (pre-1.0). Streets Unified is built in: all seven streets and the four Streets tabs are unlocked from the start in every region, and the bottom bar shows each region's own roads (the Arctic shows Snow Street only). The right-click menu is off inside an Enclave and back on outside.

## Install

1. Download `Session_Based_Regions_<version>.zip` from the [Releases](../../releases) page.
2. Unzip it into the game's `mods` folder, so the mod folder sits directly inside `mods`.
3. Start the game with the mod loader (GU17 or later). Enclave mods list `session_based_regions` as a dependency.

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

## Known untested in game

The scanner, Enclave files, the right-click switch, road unlocks and the Arctic bottom bar.

## Repository layout

`Source/` is the mod (zip its contents for a release), plus `CHANGELOG.md`, `CREDITS.md` and `LICENSE`. No zip is stored in the repository.

## Licence

MIT, see [LICENSE](LICENSE). If you use or build on SBR, a credit to Panther Mughil is appreciated. Anno 1800 is a trademark of Ubisoft. This project is not affiliated with Ubisoft.
