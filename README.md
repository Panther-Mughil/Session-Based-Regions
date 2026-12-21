# Session Based Regions (SBR)

Session Based Regions is the shared mod that custom regions (called **Enclaves**) depend on. An Enclave is a modded region that appears as its own session, a separate map you travel to, but reuses one of the game's construction menus. SBR hides the host region's menu while you are inside an Enclave and restores your progression when you leave.

This repository is the one home of SBR: the mod itself, the tools that built it, the Enclave file format and the history of all of it.

## Status

- Mod ID `session_based_regions`, version `0.1.0`. The mod is in testing and is not a final release.
- The official build up to 2026-12-20 pre-computed one hide list per Enclave (`Source/` generator and emitter).
- `Mod/` is now the runtime-scan build (name `SBR Runtime Scan (test)` in `modinfo.json`, to be renamed before release). `Source/` no longer emits it.
- From 2026-12-20 SBR becomes one stable shared mod that **scans at runtime** (`scanner.lua` beside `sbr.lua`) and reads each Enclave's own file. The runtime-scan build is in testing; see [docs/how_it_works.md](docs/how_it_works.md) and the [CHANGELOG](CHANGELOG.md).
- No claim here is proof of in-game behaviour. Entry, restore and re-hide behaviour must be tested in game, in each host region.

## Layout

```
Mod/                the mod itself (runtime-scan build, in testing): modinfo.json, data/, and the
                    "[Component] Streets Unified" submod (its own modinfo.json)
Source/             the pre-built generator side
  configs/          registry, regions/, mods/, enclaves/, addons/
  data/vanilla/     base-game facts the generator needs (a missing file stops the build)
  menu_scanner/     the menu-only scanner engine
  tools/            helper scripts, including the Enclave v0 to v1 converter
  scan.py generate.py emit.py   scanner, policy generator, emitter
  tests/            the test suite and fixtures
docs/               documentation (see the list below)
archive/            older code and docs, kept for history, never deleted
```

## Documentation

- [docs/how_it_works.md](docs/how_it_works.md): the mechanism, entry, hiding, restore and snapshots.
- [docs/enclave_file.md](docs/enclave_file.md) and [docs/addon_file.md](docs/addon_file.md): the Enclave file and add-on file format 1.
- [docs/configuration.md](docs/configuration.md): GUID ownership and the reserved range.
- [docs/regions.md](docs/regions.md): the host region keys.
- [docs/step-by-step.md](docs/step-by-step.md): creating an Enclave.
- [docs/troubleshooting.md](docs/troubleshooting.md), [docs/compatibility.md](docs/compatibility.md), [docs/development.md](docs/development.md), [docs/versioning.md](docs/versioning.md), [docs/app.md](docs/app.md).
- [docs/reference_pre_runtime.md](docs/reference_pre_runtime.md): the full design reference of the pre-built generator (long).

## Owner rulings in short

- Locking and unlocking stay in Lua (`SetUnlockNet`, `SetRelockNet`). XML triggers only start a Lua script.
- A category lock hides nothing. A tab disappears only when every leaf it can render is locked. Category GUIDs stay in the hide set as a safety belt.
- Hide sets are build-mode only. Ornaments are never hidden. Streets and Settings-Building (1500005200) stay visible.
- SBR owns one timer trigger and one script set for every Enclave. SBR's reserved GUID block is for SBR's own machinery only.
- Upgrade-only assets are not SBR gates.

## Running the pre-built tools

From `Source/` with Python 3.10 or newer:

```sh
python3 -I generate.py --dry-run          # per Enclave: count and sorted hide set
python3 -I emit.py --dry-run --no-write-registry   # plan and GUID allocation, writes nothing
python3 -I -m unittest discover -s tests  # the test suite
```

`scan.py` needs a game folder and the extracted vanilla `assets.xml`; see the reference document. The tools are offline and never launch the game.

## Installing

Copy or link the `Mod/` folder into the game's `mods` folder (the folder name does not matter, the mod ID does). The `[Component] Streets Unified` submod loads after `session_based_regions`.

## Contributing and support

See [CONTRIBUTING.md](CONTRIBUTING.md), [SUPPORT.md](SUPPORT.md), [SECURITY.md](SECURITY.md) and [CREDITS.md](CREDITS.md). Anno 1800 is a trademark of Ubisoft. This project is not affiliated with Ubisoft.
