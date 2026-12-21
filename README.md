# Session Based Regions

Session Based Regions (SBR) is a shared Anno 1800 mod that custom regions, called **Enclaves**, depend on. An Enclave is a modded region that appears as its own session (a separate map you travel to) but reuses one of the game's construction menus. SBR hides the host region's build menu while you are inside an Enclave and restores your progression when you leave.

Mod ID `session_based_regions`, version `0.1.0` (pre-1.0). The mod ships the Streets Unified component (`[Component] Streets Unified`) inside it.

## Install

1. Download `Session_Based_Regions_<version>.zip` from the [Releases](../../releases) page.
2. Unzip it into the game's `mods` folder, so the mod folder sits directly inside `mods`.
3. Start the game with the mod loader (GU17 or later). The folder name does not matter, the mod ID does.

## For Enclave mod makers

List `session_based_regions` as a dependency in your mod's `modinfo.json`. Your mod brings its own session, GUIDs and game XML. SBR owns the one timer trigger and the scripts, so you supply no trigger for it. The Enclave file format (a data-only JSON file inside your mod that says what belongs to the Enclave and when it unlocks) is being finalised. It is not documented here yet.

## Known untested in game

The scoped re-hide watch list, right-click restore, the fast street guard, and entry, restore and mid-game reload in each host region.

## Repository layout

- `Source/`: the mod. Zip its contents as the mod folder for a release.
- `CHANGELOG.md`, `CREDITS.md`, `LICENSE`.

Releases are zips attached to a GitHub Release. No zip is stored in the repository.

## Licence

MIT, see [LICENSE](LICENSE). If you use or build on SBR, a credit to Panther Mughil is appreciated. Anno 1800 is a trademark of Ubisoft. This project is not affiliated with Ubisoft.
