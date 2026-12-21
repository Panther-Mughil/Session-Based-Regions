# Repository guide for agents

Session Based Regions (SBR) is a shared Anno 1800 mod. `Mod/` is the mod, `docs/` is for Enclave modders, `Source/` is the older offline generator and tests, `archive/` is history.

## Rules

- Do not edit anything under `Mod/` (XML, Lua, `modinfo.json`) without the owner's say-so.
- Locking and unlocking stay in Lua. XML triggers only start a Lua script.
- Gate GUIDs belong to the Enclave's modder. SBR's reserved block is for SBR's own machinery.
- Hide sets are build-mode only. Ornaments are never hidden.
- The Enclave file is data only and is never executed.
- Archive, never delete: move old files into a dated folder under `archive/` with `git mv`.
- Never use destructive git, never rewrite published history, never push, tag or release without the owner's approval.
- Do not commit credentials, personal paths, game data or third-party mod content.
- Tests: from `Source/`, `python3 -I -m unittest discover -s tests`.
