# Session Based Regions

Session Based Regions (SBR) is a shared Anno 1800 mod that custom regions, called **Enclaves**, depend on. An Enclave is a modded region that appears as its own session (a separate map you travel to) but reuses one of the game's construction menus. SBR hides the host region's build menu while you are inside an Enclave and restores your progression when you leave.

## Status

Mod ID `session_based_regions`, version `0.1.0` (pre-1.0). It scans the build menu in game (`scanner.lua` beside `sbr.lua`) and reads each Enclave's own file. No claim here is proof of in-game behaviour.

Known untested in game: the scoped re-hide watch list, right-click restore, the fast street guard, and entry, restore and mid-game reload in each host region.

## Install

Copy or link the `Mod/` folder into the game's `mods` folder. The folder name does not matter, the mod ID does. The `[Component] Streets Unified` submod inside it loads after `session_based_regions`.

## Depends on

Anno 1800 with the mod loader (GU17 or later). Enclave mods list `session_based_regions` as a dependency.

## How an Enclave mod plugs in

1. Your mod defines its own session, trigger GUIDs and game XML from your own GUID band.
2. Your mod ships an Enclave file, a data-only JSON file that says what belongs to the Enclave and when each thing unlocks. See [docs/enclave_file.md](docs/enclave_file.md).
3. Other mods may add content to an Enclave with an add-on file. See [docs/addon_file.md](docs/addon_file.md).
4. SBR owns the one timer trigger and the scripts. You do not supply a trigger for it.

For the mechanism, read [docs/how_it_works.md](docs/how_it_works.md).

## Repository layout

- `Mod/`: the mod.
- `docs/`: documentation for Enclave modders.
- `Source/`: the older offline generator, its configs and tests (not needed to run the mod).
- `archive/`: older docs and code, kept for history.

See [CONTRIBUTING.md](CONTRIBUTING.md), [SUPPORT.md](SUPPORT.md), [SECURITY.md](SECURITY.md), [CREDITS.md](CREDITS.md) and [CHANGELOG.md](CHANGELOG.md).

## Licence

MIT, with a credit request and trademark notice, both in [LICENSE](LICENSE). Anno 1800 is a trademark of Ubisoft. This project is not affiliated with Ubisoft.
