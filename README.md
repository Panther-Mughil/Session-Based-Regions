# Session Based Regions

Session Based Regions (SBR) is a helper mod for Anno 1800 modders. You put it inside your own mod and add one small file. Your new map then gets its own build menu, so it doesn't mix with the buildings from other mods' maps. We call such a map an Enclave.

## What you get

- Your own build menu on your map
- A ready-made dirt road, paved street, quay and quay street, so you don't have to make them
- A snow road and snow quay street for cold maps
- A railway and a canal

## Three steps

1. Put the SBR folder in your mod and name it `[Shared] session_based_regions`.
2. Add your file at `data/sbr/enclave.json`.
3. Start the game.

The [guide](docs/guide.md) walks you through it. It also lists what your mod needs to have, like its own map. Every field of the file is in [settings](docs/settings.md), optional blocks are in [extras](docs/extras.md), and SBR's own numbers are in [guids](docs/guids.md).

Players never install SBR by itself. It comes with your mod. Get the zip from the [Releases](../../releases) page.

## Known limits

- Tested in creative mode only. Normal games, save and reload, and add-ons are not tested yet.
- Co-op: two players on different maps can change each other's build menu.
- All Enclaves share one goods filter, festival list, island pool and set of animals.
- The right-click wheel is off while you're inside an Enclave.
- The ready-made quick bar buttons are removed in the base game's regions. You pin your own.
- Computer rivals are not kept away from other Enclaves' buildings.
- Buildings from other mods can't be built in an Enclave unless they allow it.

## Licence and credits

MIT, see [LICENSE](LICENSE). If you use or build on SBR, a credit to Panther is appreciated. Anno 1800 is a trademark of Ubisoft. This project is not affiliated with Ubisoft.
