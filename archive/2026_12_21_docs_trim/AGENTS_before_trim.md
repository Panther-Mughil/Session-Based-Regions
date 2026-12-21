# Repository guide

This repository is the official home of Session Based Regions (SBR): the shared mod (`Mod/`), the pre-built generator tools (`Source/`), the format-1 Enclave file docs and the project history. Read `README.md` and `docs/how_it_works.md` before changing the interface.

## Architecture

- `Mod/` is the mod. `Mod/data/script/sbr.lua` holds the lock, relock and restore logic. The runtime-scan build adds `sbr_always.lua`; the scanner is its own script.
- The Enclave file is data only. It is never executed.
- Gate GUIDs belong to the Enclave's modder. SBR's reserved block is for SBR's own machinery only.
- Locking and unlocking stay in Lua. XML triggers only start a Lua script.
- Hide sets are build-mode only. Ornaments are never hidden. Streets and Settings-Building (1500005200) stay visible.
- `Source/` holds the pre-built generator (`scan.py`, `generate.py`, `emit.py`), its configs and tests. `archive/` holds older code; do not import from it.

## Development

Python 3.10 or newer. From `Source/`: `python3 -I -m unittest discover -s tests`. Tests use fixtures and never scan a full mod library.

Do not commit game data, personal paths, credentials, generated scanner output (`Source/scan_annomod_out/`, `Source/menu_scanner_out/cache_*`), or third-party mod content. Do not push, tag, release or upload unless the owner authorizes it. Never use destructive git commands. Never rewrite published history.
