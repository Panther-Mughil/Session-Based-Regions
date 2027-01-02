# Changelog

All notable changes to this project are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [1.0.7] - 2027-01-02

### Fixed

- The game's rail pieces under and beside buildings are now allowed on Enclave maps. Enclave files need no change.

## [1.0.6] - 2027-01-02

### Changed

- Enclave files now use format 3 and are checked strictly. Any mistake refuses the whole file, and the log lists every mistake together with its key and value.
- New field names: `population_levels`, `tabs`, `start` and `entry` merged into `open_at_start`, `population` became `open_at_population`, `flags` became `open_by_switch`, `network` became `roads`, `tier_good` became `never_lock`, and the trigger list is now `open_by_trigger`. `open_when_all` rows are new.
- `never_lock` items are never locked or opened on any map, including creative, and may be shared by any mod.
- `population_levels` accepts base-game population levels; switches accept base-game numbers. Both are shared and never claimed, locked or opened by SBR.
- Add-ons are strict too: one mistake refuses that section for that Enclave, while the Enclave still loads. Add-on folder files are no longer read; use one `data/sbr/addons.json` file per mod.
- Public field names use `open_by_trigger`; a removed field or an old name is refused with the new name in the log.

### Fixed

- A repeating script error is now logged once per load.
- The population-level clash check was removed; two Enclaves may share a level.

### Guide

- Rewritten, with new pages on your map, people and buildings, the base-game lists and a checklist.

## [1.0.5] - 2027-01-01

### Changed

- SBR's own files now live under `data/sbr/`. The old folders are gone.
- Enclave files and add-ons need no change.

## [1.0.4] - 2027-01-01

1.0.3 was never released. SBR has only been tested in creative mode, including saving and reloading. Normal games and add-ons are still untested.

### What's new

- Every Enclave now lives on Mod1, a spare region slot in the game.
- A dirt road, paved street, snow road, quay, quay streets, railway and canal that any Enclave can use.
- Shared ornament, goods and tourist lists for Enclave maps.
- `flags` to open things with your own switch, and `protected` to stop add-ons removing them.
- Add-ons can now change and remove entries, and one `addons.json` can serve several Enclaves.
- A much shorter [guide](docs/guide.md).

### Changed

- SBR shows the current Enclave's things and locks the other Enclaves' things.
- The quick bar starts empty in the base game's regions, and the right-click wheel is off inside Enclaves.
- If two mods use the same session or GUID, one wins and the log says so.
- SBR uses two timers that restart each other if one stops.
- The download is about 30 MB.

### Fixed

- The see-through trading post preview now shows on Enclave maps.
- The trading post menu on Enclave maps has its item filter.

### Removed

- Hiding and restoring the host region's build menu.
- The Network tab in the base regions, the quick bar road shortcut, narrower tabs and tab joining.
- SBR's own record of what you unlocked in each save.

### If you come from 1.0.2

- Give your mod its own map, session and Region with `<RegionID>Mod1</RegionID>`.
- Make Mod1 copies of the base-game buildings, slots and animals you use, and put your tabs in the Mod1 menu.
- Set `"sbr_enclave_format": 2`. The one-row-per-GUID form (`menu`, `other`) is no longer read.
- Remove `host`, or set it to `"mod1"`.
- In `network`, rename `paved_road` to `brick_road`. New names are `dirt_road` and `snow_road`.
- Use your own GUIDs (1,000,000,000 or higher). Shared goods go in `tier_good`.
- `keep_visible` now does nothing.
- The log is now `SBR2_log.txt`.

## [1.0.2] - 2026-12-24

### Added

- A Network tab in every region holds the game's own roads, railways, quays and Enbesa's canal, in both menu views. It replaces the Streets tabs.
- At home these items unlock at the same levels as in the base game.
- Each Enclave file can set its own unlock levels in a new `network` part. It takes `paved_road`, `quay`, `railway` and `canal`, each as `"start"`, `"never"` or a tier and a count. An item left out means paved road from the start and the others hidden.
- Slim Tabs makes the construction menu tabs narrower, so about 10 fit instead of 7.
- Tab Fusion joins population tabs in the Old World. It acts only above 10 tabs. Other mods that only join or narrow the tabs are switched off.
- Guides to the Enclave file and to every feature, in `docs/`.

### Fixed

- In creative mode the paved road and quay are open at home in the Old World, New World and Enbesa, and so is the Old World and New World railway, also when another mod locks them. Enbesa's railway is left to the base game.

## [1.0.1] - 2026-12-23

### Fixed

- SBR now waits for its scan of your mods to finish before it changes any menu, and tries again if the scan fails.
- Fixed a script error that could happen after leaving an Enclave or loading a save inside one.
- An item that no longer exists, for example from a removed mod, is now dropped from the restore list instead of staying there.
- Fixed New World tabs and earned items staying locked after reloading a save made inside an Enclave. Loading an older save may give back something you unlocked later.
- SBR no longer has a built-in list of items from other mods. It finds them by scanning your mods.
- Entering an Enclave does less work, and the log now shows how long it took.
- The Streets tabs are no longer hidden and unlocked again every few seconds inside an Enclave. The log is shorter and the scan results now save correctly.
- The log shows the real SBR version and takes each Enclave's name from its own Enclave file.
- SBR now locks construction menu things only. Goods, goods lists, fertilities and population assets named in an Enclave file are no longer locked.

## [1.0.0] - 2026-12-22

### Added and changed

- Scanner hardening: it matches the official loader and is never worse than the old scanner. It is 3.5 times faster.
- Enclave files are read at runtime from each Enclave mod (`data/sbr/enclave.json`). The built-in Enclave tables are removed.
- Core and features are split: `sbr_features.lua` holds the side features, `sbr.lua` keeps locking and restore.
- The asset XML uses a three-include layout: `assets.xml` includes only `streets_unified.xml`, `quickbar.xml` and `sbr.xml`.
- All streets and the Streets tabs are unlocked everywhere from the start and kept unlocked.
- The Arctic bottom bar shows Snow Street once.

### Changed

- 2026-12-21 (owner): repository layout. The repo holds only `Source/` (the mod, formerly `Mod/`, including the Streets Unified component), `README.md`, `CHANGELOG.md`, `CREDITS.md` and `LICENSE`. Releases are `Session_Based_Regions_<version>.zip` attached to a GitHub Release. The old offline scanner and generator, `archive/`, `docs/` and the repo `AGENTS.md` are removed from the repo and stay in git history.

- 2026-12-21: prepared for public release as "Session Based Regions". `LICENSE` is the MIT text with the credit and trademark NOTICE appended; the `NOTICE` file moved to `archive/2026_12_21_docs_trim/`. Long tool docs moved to the same folder. README and AGENTS.md shortened.
- 2026-12-21 (owner): the runtime-scan build is not a test. It is the official rebuild of Session Based Regions with an in-game scanner. Test labels removed from the docs, and the old GitHub workflows (`ci.yml`, `app-build.yml`, which pointed at the archived `pyproject.toml`, `src` and `tests`) moved to `archive/2026_12_21_pre_sbr_import/github_workflows/`. Known untested in game: see README (superseded 2026-12-22).

- 2026-12-21: this repository is now the one official home of Session Based Regions. The full history of the private SBR project (131 commits, generated scanner output stripped) is merged in, and `Source/`, `Mod/` and `docs/` are the current SBR. The previous public code (`app/`, `configs/`, `Mod/`, `menu_scanner_out/`, `src/`, `tests/`, `presets/`, `packaging/`, `companions/`, `examples/`, `run_app.py`, `pyproject.toml`, `requirements-dev.txt`) is moved, not deleted, to `archive/2026_12_21_pre_sbr_import/`.
- All documentation rewritten to match the current SBR: Enclave file format 1, add-on files, SBR-owned timer trigger, Streets Unified inside `Mod/`.
- The desktop Enclave Builder and the pull-request submission flow are retired (see `docs/app.md`).
- The previous long design document is kept as `docs/reference_pre_runtime.md`.

### Runtime scan

- `Mod/` is now the runtime-scan build (replacing the pre-built hide lists), imported with its nine-commit history: the hide set is scanned at runtime from the live menu (scan3, with a guarded fallback), the baked hide sets are removed, the scan repeats when mods reload mid-game, always-unlocked streets stay unlocked on the host heartbeat, quick-bar street pins and a right-click menu switch were added, and the re-hide watch list is scoped to stop the relock storm.
- Streets Unified ships inside `Mod/` as `[Component] Streets Unified`.
- The mod name in `modinfo.json` was the test label `SBR Runtime Scan (test)` and is set to `Session Based Regions` (2026-12-21).
- `Source/` (scanner, generator, emitter) no longer produces `Mod/`. It is kept as the offline reference and test base.
- Not proven in game. Entry, restore, re-hide and mid-game reload still need an owner test.

## [Unreleased, earlier entries]

### Added

- Synced the finalized XML/Lua emitter, snapshot and re-hide tests, and generated SBR mod with the public tool.
- The app offers a session JSON submission and a separate optional local mod build.
- Add the PySide6 Enclave Builder UI, cross-platform packaging workflow, and app guide.
- Sync per-save identity flags, earned-inside restoration, and the bounded runtime API probe.
- Add complete fragment fields, field-specific (?) help, and a JSON-only submission flow.

### Changed

- Documented the per-save snapshot fingerprint, max-ever population check, eight-file cap, and SBR-21 watch-list re-hide.
- Document save ID isolation and restoration of unlocks earned inside an Enclave.
- Clarify that submitted fragments do not change shared SBR data until merged.

## [0.1.0-beta.8] - 2026-12-14

### Added

- Enclave session fragments, the shared registry/region data layout, and frozen build-only master lists for four vanilla regions plus Mod2 and Mod3.
- A menu-only scanner, a PySide6 desktop builder with a standard-library core, and beginner documentation for fragments, GUID allocation, hide sets, restore snapshots, and limits.
- Entry snapshot restore behavior has offline Lua coverage; in-game confirmation remains pending.

### Changed

- The public source of truth is now fragments plus registry data; the older alpha guide and app examples are preserved under `archive/2026-12-14/`.
- The optional GUI dependency is declared as `.[app]`.

## [0.1.0-alpha.7] - 2026-11-20

### Added

- The generator now emits the hardened session-gate engine:
  - a generic restore trigger conditioned on the hidden session with `SessionBlacklist 1`, covering sessions the config does not name;
  - an `ActionDelayedActions` arrival cue 500 ms after the generic restore;
  - a locked `FeatureUnlock` flag and a one-shot settle trigger per mode, session-gated so a pending cue cannot run inside the custom session;
  - creative variants of the named, generic and settle triggers.
- v2 restore markers: `v2|<signature>|<os.time>`, written only when every item succeeded, valid for `marker_max_age_seconds` (6 hours), and overwritten with an invalidated stamp when removal fails.
- A rotated runtime log at `logs/<prefix>.log` with `logs/<prefix>.prev.log`, a temp-and-rename dedupe cursor, a dedupe key that includes `failed=`, and every `io`/`os` call inside `pcall`.
- Config fields `session_enter_delay_ms`, `marker_max_age_seconds`, `log_file`, `log_backup`, `log_cursor`, `log_rotate_bytes`, `log_dedupe_seconds`, `known_sessions`, `load_after`, and the per-module `guid_base` and `guids`.
- A failed `GetUnlockTriggerForAsset` pcall is now a failure and never a direct unlock. Success is counted only for a trigger the run registered.

### Changed

- `templates/` is removed. The Lua and XML shapes are emitted from `src/generate.py` so the engine has one source of truth.
- Trigger GUIDs per module are now `2N + 6` with creative restore and `N + 4` without it. One module with the default five show sessions uses 16 GUIDs (9 without creative); two modules use 32 (18).
- Module item order is preserved (leaves, nested submenus, tab categories) instead of sorted.
- All outputs are staged as `.tmp` and renamed only after every output has been generated.
- Documentation covers the generic restore, the settle cue, marker v2, the runtime log, and co-op as a known limitation.

### Fixed

- GUID allocation runs one collision check across every sequential and pinned GUID, a duplicate module key, and item GUIDs before writing anything.
- `creative_restore=false` gates the hide trigger to non-creative, so a creative save cannot hide the tabs with no way back.

### Tested

- The pytest suite passes, including `tests/check_generated.py` and the engine-invariant tests.
- All five examples are regenerated and pass the XSD shape gate and `luac`.

## [0.1.0-alpha.6] - 2026-11-18

### Changed

- `LICENSE` is the standard MIT text so GitHub detects the license as MIT.
- The credit request lives in `NOTICE`. It asks only for Panther credit.
- The README credit section asks only for Panther credit. The Aveline and Streets Unified lines were removed from that section.
- No gameplay or generator behavior change.

## [0.1.0-alpha.5] - 2026-11-18

### Changed

- CI uses `actions/checkout` v7, `actions/setup-python` v7, `ubuntu-24.04`, and `pytest` 9.2.0 or newer. The Node 20 and `ubuntu-latest` annotations are gone.
- The repository uses branch rulesets for `main`: force pushes and deletion are blocked, and the three CI checks are required.

## [0.1.0-alpha.4] - 2026-11-18

### Added

- The trigger GUID count for one custom session is now in the configuration, step-by-step and AGENTS guides: 11 with one core module and the default settings, 6 without creative, 22 with a compatibility module, and 9 for the New World demo.

### Changed

- This release includes the documentation commit authored by Aveline (AI). There is no gameplay or generator behavior change.

## [0.1.0-alpha.3] - 2026-11-18

### Added

- `docs/step-by-step.md`, a beginner walkthrough with every parameter and every command.
- A visible roadmap in the README and `docs/roadmap.md`.
- `CREDITS.md`, and a bold attribution request in `LICENSE` and the README.
- Aveline (AI) is listed as the AI assistant and commit co-author.

### Changed

- The README was reformatted with tables, bold key terms, and separate Windows and Linux scanner paths.

## [0.1.0-alpha.2] - 2026-11-18

### Added

- `--skip-triggers` and `generate_triggers: false`: the generator writes the Lua scripts plus `menugate.triggers.json` and `menugate.triggers.xml.txt` instead of the trigger XML.
- `AGENTS.md`, a step-by-step workflow for an AI coding agent helping a modder.
- Tests for manual trigger mode and for single-region example configs.

### Changed

- The documentation states that one config covers one host region. Generating the other three examples is not required. Multi-region use needs a distinct mod ID and trigger GUID base per config.

## [0.1.0-alpha.1] - 2026-11-18

First public alpha.

### Added

- Session menu gate generator for Anno 1800, with hide, restore, and creative scripts per module.
- Host region presets and generated item lists for the New World, Old World, Arctic, and Enbesa.
- Region discovery tool for drafting presets after a game update.
- Compatibility scanner for installed mods, with duplicate ModID handling, activation handling, symlink support, and source attribution per item.
- Streets Unified companion mod, required by the gate.
- Examples for each region and a New World demo config.
- Documentation: how it works, streets, regions, configuration, compatibility, troubleshooting, versioning, FAQ, and development.
- Test suite covering extraction, generation, presets, the scanner, and repository hygiene.
- GitHub issue templates, pull request template, CI workflow, code of conduct, contribution guide, and security policy.

### Changed

- Example configs leave `trigger_guid_base` empty. The generator stops until a value is filled in or passed with `--guid-base`.
- Each example uses a different placeholder session GUID so copied configs do not collide.

### Fixed

- The generated `modinfo.json` carries all 11 language keys.
- The generator rejects an empty trigger base, an int32 overflow, and warns on a version that is not three numbers.
- Streets Unified categories carry `Text` and `Locked` blocks, and all 11 language text files label the Streets tab.

### Tested

- New World gate in normal and creative saves.

### Not tested yet

- Old World, Arctic, and Enbesa presets in game.
- Compatibility scanner against a wide range of published mods.
- Multiplayer.

### Known issues

- The scanner is experimental. It understands the common ModOp forms and warns when it cannot follow a mod.
- The 2 second reset uses a `TimeLimit` value that does not appear in vanilla trigger assets. The same block is used by the tested gate.
- Zip mods are reported but not scanned.
