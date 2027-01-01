# Session Based Regions

Session Based Regions (SBR) is a helper mod for people who make Anno 1800 mods. Put it inside your mod, add one small file, and your new map gets a build menu of its own, separate from the buildings on other mods' maps. We call a map like that an Enclave.

## What you get

- A build menu for your map alone
- A dirt road, paved street, quay and quay street that are ready to use, so you don't have to make your own
- A snow road and a snow quay street for cold maps
- A railway and a canal

## Three steps

1. Unpack the SBR zip into your mod folder. It holds one folder, `[Shared] session_based_regions`.
2. Add your own file at `data/sbr/enclave.json`, in Enclave file format 3. SBR refuses the whole file if it has a mistake, and the log says why.
3. Start the game.

The [guide](docs/guide.md) takes you through these steps and shows what else your mod needs, such as its own map. You'll find every field of the file in [settings](docs/settings.md), optional blocks to copy in [extras](docs/extras.md), and SBR's own numbers in [guids](docs/guids.md).

Players never install SBR on its own, because it comes with your mod. You can get the zip from the [Releases](../../releases) page.

## Known limits

- SBR has only been tested in creative mode. Normal games and add-ons are still untested.
- In co-op, two players on different maps can change each other's build menu.
- All Enclaves share one goods filter, one festival list, one island pool and one set of animals.
- The right-click wheel is turned off while you're inside an Enclave.
- The base game's regions lose their ready-made quick bar buttons, so you pin your own.
- Nothing stops computer rivals from using another Enclave's buildings.
- Buildings from other mods only work in an Enclave if those mods allow it.

## License and credits

SBR is released under the MIT license, see [LICENSE](LICENSE). If you use it or build on it, a credit to Panther is appreciated. Anno 1800 is a trademark of Ubisoft, and this project is not affiliated with Ubisoft.
