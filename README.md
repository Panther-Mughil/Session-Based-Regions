# Session Based Regions

Session Based Regions (SBR) is a shared library for modders who add a playable **Enclave** inside an existing Anno 1800 region. An Enclave is a separate session with its own buildings and progression, while the game still draws the host region's construction menu. SBR tracks each Enclave and builds the data needed to hide the host menu while that Enclave is active.

## Worked example: Marudia in the New World

Marudia is a Tamil Nadu inspired Enclave inside the New World. Its session fragment declares its host key (`Colony01`), the buildings and categories it owns, its modder-owned GUID band, and the population thresholds for its progression. The registry combines that fragment with the region's menu list. When a player enters Marudia, SBR's hide set contains the New World menu and other Enclaves' menu content. Marudia's own content stays available. On leaving, SBR restores the host menu.

The public `configs/sessions/land_of_harvests.json` and `configs/sessions/iximil.json` files are complete examples. They are reference data only; a new Enclave should start with its own fragment and GUID band.

## Build an Enclave

Use the desktop app or follow [the step-by-step guide](docs/step-by-step.md). The optional PySide6 app prepares a validated session JSON for an owner-reviewed pull request; only the owner merges changes into the live SBR registry. Its separate local-build action is for consumer modders who want to test a generated mod themselves. See the [app guide](docs/app.md). Install the extra with:

```sh
python -m pip install '.[app]'
python -m app.main
```

The submission action writes only the session-fragment JSON. It does not update the public SBR mod. For the fragment format and safe GUID allocation, see [configuration](docs/configuration.md).

## How the menu list works

The menu-only scanner reads frozen scan output and produces master lists for the four vanilla region menus and the Mod2/Mod3 menus. SBR ships those lists as data in `menu_scanner_out/master/`. Only build-mode leaves and categories enter the hide set; ornaments are never hidden. The Streets tab and Settings-Building (`Settings-Building (1500005200)`) stay visible everywhere. The host list is then reduced by the Enclave's own content and the global keep-visible list. See [how it works](docs/how_it_works.md).

Old World (`Moderate`), Enbesa (`Africa`), and Arctic (`Arctic`) are supported host keys alongside New World (`Colony01`). Their vanilla host restore scripts are generated and covered by offline tests; see [the region guide](docs/regions.md). In-game checks are still needed.

## Requirements and limits

- Python 3.10 or newer for the generator. Install PySide6 only for the desktop app.
- An existing custom session, its GUID, and an unused GUID band from that session mod's own range.
- Preview-only items may remain hidden after a round trip; the game exposes no known Lua call to restore preview state separately.
- Split co-op with players in different regions is unsupported because the lock state is shared.
- The entry snapshot behavior and periodic watch-list re-hide are covered by offline Lua tests; in-game confirmation remains pending.

## Project map

| Path | Contents |
|---|---|
| `configs/registry.json` | Shared library settings and its reserved machinery GUID block. |
| `configs/regions/` | Region menu metadata and build-mode base lists. |
| `configs/mods/` | Frozen per-mod menu contributions used by the emitter. |
| `configs/sessions/` | One complete JSON fragment per example Enclave. |
| `src/generate.py` | Fragment validation and hide-set policy generator. |
| `src/emit.py` | XML, localized text, and Lua mod emitter. |
| `src/menu_scanner/` | Menu-only scanner and master-list writer. |
| `menu_scanner_out/master/` | Frozen region master lists shipped as data. |
| `configs/vanilla_*.json`, `configs/vanilla_entry_defaults.json` | Frozen vanilla indexes used by the emitter. |
| `app/` | PySide6 interface and standard-library core. |
| `docs/` | Modder walkthrough and technical references. |

See [the changelog](CHANGELOG.md) for version 0.1.0-beta.8 and [CONTRIBUTING](CONTRIBUTING.md) for development instructions. This repository is a modder tool and its output still needs an in-game test before release.
