# Session Based Regions

The shared library mod that every **session-based-region** mod depends on. A
session-based region is a modded region that appears as its own session (a
separate map you travel to) but reuses a construction menu: one of the four the
game ships, or a modded key that a total conversion adds (`Mod2`, `Mod3`).

This delivers the **registry format**, the **offline policy generator**, an
**offline mod scanner** that attributes other mods' menu additions, an
**offline emitter** that writes the launchable gate, and their tests. The
policy generator writes nothing unless `--import-presets` is passed, the
scanner writes only with `--write`; the emitter writes `Mod/` from the merged
registry.

## Repository layout

```
Session Based Regions/
  README.md            this document - main overview
  docs/
    enclave_file.md    how to write an Enclave file (format 1)
    addon_file.md      how to write an add-on file (format 1)
  Source/              the developer side
    configs/           registry, regions/, mods/, enclaves/, addons/
    tools/             helper scripts, including the v0 Enclave converter
    scan.py            the offline scanner
    generate.py        the offline policy generator
    emit.py            the offline emitter (writes Mod/)
    tests/             the test suite and its fixtures
  Mod/                 the emitted mod itself (modinfo.json + data/)
    [Component] Streets Unified/
                       hand-placed submod: its own modinfo.json + data/
```

An **Enclave file** describes one custom region (for example Marudia) and lives in
`Source/configs/enclaves/<mod_id>.json`. An **add-on file** lets another mod add
content to an Enclave and lives in `Source/configs/addons/<enclave_mod_id>/<addon_mod_id>.json`.
Both use format 1; the old format 0 fragment is no longer read.

`Mod/` is the finished mod, not a nested build folder. The game symlinks it as
`mods/Session Based Regions`; the ModID stays `session_based_regions`. The
`[Shared]` prefix is gone from the project folder, the Mod folder, the
symlink and this document. The Rice `[Shared]` mod keeps its name. Streets
Unified now ships inside this mod as the `[Component] Streets Unified` submod
(ModID `Streets_Unified`), loading after `session_based_regions`.

---

## Why a shared library exists

The Anno 1800 build menu is one asset: `ConstructionMenu (25000035)`. Inside
it the game ships four region branches — `Moderate` (Old World), `Colony01`
(New World), `Arctic`, and `Africa` (Enbesa) — and a total conversion may add
its own branch, such as `Mod2` (New Horizons) or `Mod3` (Return to the Orient).
The menu has **no session dimension**: it cannot show one session's tab and
hide another's. The only lever at runtime is **lock/unlock** of menu entries.

That creates a collision. If two mods each add a region that reuses
`Colony01`, both sets of tabs appear in both sessions. A session-based region
needs to hide the vanilla `Colony01` menu and every other mod's `Colony01`
tabs while the player is inside it, and then restore them on the way out.

The rule that fixes it is simple and is the whole model below:

> While you are inside session S, every other session's content in S's region
> is locked, and S's own content is not.

The library exists so that rule is computed once, from one registry, instead
of being hand-maintained by every consumer mod.

---

## Words used here

- **GUID** — the numeric identity of a game asset. Always written as
  `Name (GUID)`, e.g. `ConstructionMenu (25000035)`.
- **Session** — a map you can travel to. Vanilla examples: Old World,
  New World, Enbesa, Arctic. A mod can add its own session.
- **Region menu key** — the string the game keys the construction menu by. The
  four vanilla keys are `Moderate`, `Colony01`, `Arctic` and `Africa`; a
  total conversion may add a key such as `Mod2` or `Mod3`. It is not the same
  as a session name: `Region South America (5000001)` is `Colony01`, and
  `Region Colony02 (114327)` (Enbesa) is `Africa`.
- **Vanilla region** — a region whose menu the game ships. Its menu is the
  imported vanilla preset, stored as `base_items` in the region file.
- **Modded region** — a region whose menu a mod adds under
  `RegionMenu/<key>`. Its menu is that mod's own construction menu, enumerated
  by `scan.py` into `configs/mods/<mod_id>.json`; its `source_mod` names the
  mod.
- **Region file** — `configs/regions/<key>.json`: one hand-maintained file per
  region holding the metadata, `base_items`, `curated`, `never_unlock` and the
  region's vanilla sessions. `menu_items` is **derived**, never stored.
- **Mods file** — `configs/mods/<mod_id>.json`: scanner output, one file per
  source mod, holding its per-region contribution and the GUID to source-path
  provenance. Session-owned items never appear here.
- **Category** — a tab in the construction menu, e.g. Uzhavar
  (`2001202150`). A category has a `BuildingList` of the buildings inside it.
- **Own items** — a session's own categories plus the building GUIDs inside
  them. Ownership is **by tab**: anything inside a session's own category
  belongs to that session.
- **Owned** — a session's own items plus its non-menu content. That is the set
  another session in the same region must hide.
- **Keep unlocked** — GUIDs that must never be locked, whatever else is
  happening. The Colony01 streets `Simple Street Colony01 (101308)` and
  `Fast Street Colony01 (101309)` are always in this list.
- **Hide set** — the concrete list of GUIDs that a session locks while the
  player is inside it.
- **Enclave file** — `Source/configs/enclaves/<mod_id>.json`: the hand-written
  description of one custom region (format 1). See `docs/enclave_file.md`.
- **Add-on file** — `Source/configs/addons/<enclave_mod_id>/<addon_mod_id>.json`:
  a separate mod's file that adds content to someone else's Enclave. See
  `docs/addon_file.md`.

---

## What an Enclave file declares

The base registry, `configs/registry.json`, holds only the shared data:
`schema_version`, `library`, `menu_asset`, `global_keep_unlocked`, `guid_library`
and `notes`. The regions live in `configs/regions/<key>.json`, the scanner output
in `configs/mods/<mod_id>.json`, every **Enclave file** in
`configs/enclaves/<mod_id>.json`, and every add-on file in
`configs/addons/<enclave_mod_id>/<addon_mod_id>.json`. The generator merges the
base registry with the region files, the mods files, every Enclave file and its
add-ons before it validates the policy.

An Enclave file is **one JSON object holding one custom region**. It describes
the files, tabs and content that belong to that region and when each one
unlocks. It contains no Lua and no trigger GUID; SBR owns its one timer trigger.

The full rules and field table are in [`docs/enclave_file.md`](docs/enclave_file.md).
The short shape is:

```json
{
  "format_version": 1,
  "mod_id": "land_of_harvests",
  "mod_name": "Land of Harvests",
  "name": "Marudia",
  "session": 2001202000,
  "host": "new_world",
  "tiers": {
    "uzhavar": 2001202021,
    "vanigar": 2001202031
  },
  "tabs": [
    { "guid": 2001202150, "name": "Uzhavar", "unlock": "start" },
    { "guid": 2001202151, "name": "Vanigar", "unlock": { "tier": "vanigar", "count": 1 } }
  ],
  "menu": [
    { "guid": 2001202104, "name": "Uzhavar Residence", "unlock": "start" },
    { "guid": 2001202160, "name": "Koozh chain", "unlock": { "tier": "uzhavar", "count": 50 } }
  ],
  "other": [
    { "guid": 2001202027, "name": "Uzhavar Workforce", "unlock": "entry" },
    { "guid": 2001202060, "name": "Koozh", "unlock": "tier_good" }
  ]
}
```

The real file is `Source/configs/enclaves/land_of_harvests.json`. It has three
row sections: `tabs` (your own construction tabs), `menu` (your entries in the
build menu) and `other` (everything else SBR owns: workers, fields, modules,
storage lists, products). Each row has a `guid`, an optional `name`, and one
`unlock` rule:

- `"start"` — part of the starting menu; unlocked the moment the player arrives.
- `"entry"` — also unlocked on arrival, but background content such as workers,
  fields and modules.
- `{ "tier": "<name>", "count": <number> }` — unlocked by your own trigger at
  that population; SBR keeps a catch-up copy for a player who earned it earlier.
- `"tier_good"` — a product. SBR never unlocks or catches it up; the tier's own
  goods list does.
- `"own_trigger"` — unlocked by a trigger of yours with no population count,
  such as a quest. SBR leaves it to your trigger and your ledger restores it.

The five rules replace all the old overlapping lists in one line per GUID. A
row has no `unlock` only if the count helper made a mistake, and that is
refused instead of silently unlocking on arrival.

### Enclave and add-on merge rules

- The base registry's `sessions` list is normally empty. The generator reads
  every `configs/enclaves/*.json` and merges them in sorted filename order.
- Each Enclave file is **validated on its own first**. A malformed file is
  reported with its filename and field path, and the validation reports **all**
  its errors, not just the first.
- Unknown fields are rejected with the file path. `mod_id` must use underscores
  and must equal the file name.
- Every GUID may appear only once across an Enclave and its add-ons. A reused
  GUID is a hard error and the message names the files that claim it.
- An add-on file may only add. It has no way to name a base row, so it cannot
  change or remove one; see [`docs/addon_file.md`](docs/addon_file.md).
- A bad file fails the whole build. It can never quietly enlarge or shrink
  another session's hide set.
- Enclave files never write `guid_library`. Allocation is a single writer in
  `emit.py`, after the merge, into the base registry.
- A duplicate `session` GUID across two Enclave files is fatal and names both
  files. A **v0** file (one without `format_version`) is refused with a one-line
  hint naming `tools/convert_enclave_v0_to_v1.py`.

The two placeholder fixtures that exercise two sessions in one region live
outside the modder-facing folder and outside `configs/`, under
`tests/fixtures/sessions/`. They are merged only by the tests, never by a real
build. The offline canary (a second real-shaped session) lives in
`tests/fixtures/canary/`. The real in-game canary is now The Golden Fibre
(`iximil`), which ships `configs/enclaves/iximil.json` and depends on SBR.

A session that owns its **own** region (its own construction-menu key) does not
need SBR at all: it has no shared menu to hide. SBR is for a custom session that
reuses a vanilla or another mod's region menu.

Each row lands in one of three compiled groups, and the groups are pairwise
disjoint:

- **progression** — a tier-and-count row, gated by the session's own unlock
  triggers. SBR replays those triggers on entry, so progression still decides
  what becomes available.
- **always on entry** — a `start` row, available the moment the player enters:
  **no trigger, no timer.** SBR unlocks these directly, in normal and creative
  mode.
- **forced / background** — an `entry` row, unlocked directly and with no gate.

`tier_good` and `own_trigger` rows are never unlocked by SBR on entry. They stay
in the Enclave's content so SBR still relocks them outside it and another
Enclave in the same host still hides them.

There is no SBR unhide path, so `start` is **unlock-only**. An item that should
appear greyed out in the build menu but not be buildable cannot be declared
here — it is not an unlock, and SBR has no way to express it.

### For session developers

A session mod declares its files, tabs and content in its Enclave file, not in a
trigger table. Put the entry baseline on `start`, population-gated content on a
tier-and-count rule, background helpers on `entry`, and products on `tier_good`.
Your own triggers still do the unlocking in game; the Enclave file is SBR's
lock list and catch-up copy. A session that owns its own region (its own menu
key) does not need SBR at all: it has no shared menu to hide.

To add content to someone else's Enclave, write an add-on file under
`configs/addons/<enclave_mod_id>/<addon_mod_id>.json`. It may only add rows and
new tiers that do not collide with the base; see
[`docs/addon_file.md`](docs/addon_file.md).

A region file (`configs/regions/<key>.json`) declares:

| Field | Meaning |
|---|---|
| `menu_key` | The construction-menu key; must equal the region key |
| `kind` | `vanilla` (the game ships the menu) or `modded` (a mod adds it) |
| `region_asset` | The `<Region>` asset behind the key, e.g. `5000001` |
| `source_mod` | The mod that adds `RegionMenu/<key>`; `null` for vanilla |
| `display_name` | Human-readable name, for the report |
| `base_items` | The imported vanilla membership (tabs + leaves + containers) |
| `curated` | Hand-maintained compatibility leftovers the scan cannot enumerate in that region |
| `never_unlock` | Menu GUIDs the restore must never unlock for the player (AI-only chains); must be a subset of the derived `menu_items` |
| `menu_items_complete` | A truthfulness flag — see *Maintenance* |
| `note` | Free-text owner documentation, e.g. why a `never_unlock` entry exists |
| `vanilla_sessions` | The region's vanilla sessions, each `{guid, name}`; the restore hook's data |

`menu_items` is **derived** and never stored. A scanner file
(`configs/mods/<mod_id>.json`) declares:

| Field | Meaning |
|---|---|
| `mod_id` | The source mod's own ModID (dashes are permitted here) |
| `version` | The version the scan saw |
| `regions` | `{region key: [GUIDs]}` — what this mod contributes to each region |
| `provenance` | `{GUID: source path}` — where the item was defined |

The registry's `menu_asset.region_keys` declares the order. The four vanilla
keys are always required; any other key must be declared there and marked
`kind: modded` with a `source_mod`. An undeclared key or a repeated key is
rejected. For each region:

```
menu_items(R) = base_items(R) ∪ curated(R) ∪ Σ configs/mods/*.regions[R]
                − the GUIDs a registered session in R owns
```

A GUID listed by two mod files for the same region is fatal and names both
files. The base registry also carries `global_keep_unlocked` (defaults to the
two Colony01 streets) and `guid_library`.

---

## The ownership rule

Ownership is **by tab**. A session owns its category GUIDs and every building
in their `BuildingList`. Two sessions in the **same region** may not own the
same GUID; the generator treats that as an error, because no single lock could
satisfy both.

Sessions in **different regions** are independent: an `Arctic` session and a
`Colony01` session never see each other's content, so neither includes the
other in a hide set.

---

## The hide-set rule

For a session S whose region is R:

```
menu_items(R) = the region's one derived menu list
              = base_items(R) ∪ curated(R) ∪ Σ mods[m].regions[R]
own_items(S)  = tabs ∪ menu entries
owned(S)      = own_items(S) ∪ all other rows S declares

hide_set(S) = menu_items(R) ∪ (owned(every other session in R))
              − keep_visible(S) − global_keep_unlocked
```

Read it in ordinary words:

1. Start with the region's whole menu: one derived list, recomputed from the
   region file's base and curated lists and every mod file's contribution.
2. Add everything owned by every *other* session in that same region — its
   tabs, their building items and its non-menu content — plus anything its
   add-on files contribute.
3. Remove anything S lists in `keep_visible`, and anything in the global
   keep-unlocked list.

If a scanned GUID is declared by a session (in its `tabs` or `menu` rows), the
scanner attributes it to that session and never to the region base. That keeps
the invariant below intact even when a mod's tab is anchored on a vanilla tier
tab.

A session's own content is never in its own hide set, but it is in every other
same-region session's hide set. The generator enforces the first half by
refusing a registry where a session's own rows appear in its region's
`menu_items` — otherwise the region list would hide the session's own content.

### Worked example (the shipped registry)

These are the counts of the committed snapshot, scanned from the game's own
mod roots with auto-detection. The shipped build merges two real Enclave files:
`configs/enclaves/land_of_harvests.json` (Marudia) and
`configs/enclaves/iximil.json` (Iximil, the session inside The Golden Fibre).
The two `999...` placeholder fixtures are merged by the tests only, never by a
real build.

`Colony01` `menu_items` is **186** = **123** base + **58** scanner files +
**5** curated. The other regions are **383** (`Moderate` = 150 + 232 + 1),
**125** (`Arctic` = 36 + 89 + 0) and **87** (`Africa` = 65 + 22 + 0).
Two real sessions share `Colony01`. Marudia owns seven tabs (the two
Tier tabs plus five sorted-view tabs) and 38 menu entries, plus 91 rows in
`other`. Iximil owns ten tabs and 41 menu entries, plus its non-menu content.
A registered session's owned menu GUIDs are subtracted from `menu_items`, so
the `186` already excludes both. The streets are keep-unlocked.

- Marudia (Session): `186` menu items + Iximil's 101 content GUIDs − the two
  kept streets = **285 locked**. Marudia's own content is unlocked separately
  by the apply trigger and is never in its own hide set.
- Iximil (Session): `186` menu items + Marudia's 106 content GUIDs − the two
  kept streets = **290 locked**. Iximil's own content is never in its own hide
  set.
- Placeholder Old World session, tests only: `150` base + `232` scanner files +
  `1` curated (Canned Food Chain AI `2100118243`) = **383 locked**. Neither
  session's GUIDs appear.

The two modded regions are filled from their defining mods, all into the
scanner files:

- `Mod2` (Asia, `NewHorizons`): **339** menu items.
- `Mod3` (Orient, `natoncy_return_to_the_orient`): **273** menu items.

The dry run prints these sets, sorted, with their counts.

---

## The scanner

`scan.py` is the offline bridge from the mod folders to the mods files. Run
with no `--write` it only reports; with `--write` it writes one
`configs/mods/<mod_id>.json` per source mod from the current per-item
attribution, and removes a stale scanner file when its provider disappears.
It never writes the base registry, the region files or the Enclave files:
`curated` is hand-maintained. It expands nested categories to their leaves. A GUID is
deduped **per owner**,
so the same building or chain inserted into two regions' tabs is recorded in
both; a category definition anchored in one region still expands only once,
and an ornament-menu reference does not expand a building tree into a region's
menu.

For each ModOp that touches the construction menu it decides the owner:

- inside a registered session's category, or a new tab anchored on one →
  that session;
- inside a region tier tab, or a new tab added to the region menu → the source
  mod's contribution to that region;
- an explicit `<Item>` inserted into a tab's `BuildingList` → every region
  whose tab receives it, even when the same GUID is also in another region;
- inside a modded region's category, or a new tab added under
  `RegionMenu/<key>` → the defining mod's contribution to that region;
- a GUID declared by a session always wins, so a session's own content can
  never land in a mods file.

For a **modded region** it also enumerates the defining mod's whole menu. A
Panther package is a root mod plus nested component mods, each with its own
ModID (New Horizons' menu lives in a `new_horizons_buildmenu` component), so
the scanner treats every mod folder under the source mod's folder as the same
author. It finds the ModOp that adds `RegionMenu/<key>` to
`ConstructionMenu (25000035)`, collects that subtree's category GUIDs, and
expands their `BuildingList` entries and nested categories. Those GUIDs become
the defining mod's contribution in `configs/mods/<mod_id>.json`; any other
mod's insertions into the same region get their own file.

It reads the places the loader scans: `<game-dir>/mods`,
`Documents/Anno 1800/mods` in the Wine prefixes, and
`drive_c/users/Public/mod.io/4169/mods`. Use `--no-autodetect` to scan only the
folders you pass, and `--include-disabled` to include mods disabled in
`activations.json`.

The committed mods files were written from the game's own mod roots with
auto-detection, so every installed mod.io package is included:

```bash
python3 -I scan.py --game-dir "/mnt/G/Games/Anno 1800" \
  --assets "/mnt/F/Anno-Modding/Extracted/vanilla/data/config/export/main/asset/assets.xml" \
  --write
```

---

## The restore path

When the player leaves an Enclave and arrives in a **vanilla or unknown host
session**, the gate must replay the game's own unlock rules rather than leave
everything locked. The old per-host restore triggers were retired on
2026-12-15 (owner decision): the restore is now **event-primary** with the
2-second timer apply as the **heartbeat backup**. No restore trigger asset is
emitted any more.

- **Event path (primary), both directions.** The shared log block registers
  `event.OnSessionEnter` / `OnSessionLoad` / `OnSessionLoaded` once per process
  (`LOG_STATE.native_probe`). On an `OnSessionEnter` arrival the callback
  trusts `session.getSessionGUID()` (the entered session; peer0 lags one
  step). Entering an Enclave calls the entry work (`via=event`, branch
  `apply`: record, hide host menus, unlock Enclave content); entering a host
  calls the shared restore/creative routine (`via=event`, branch
  `restore`/`creative`). The world map is never treated as an Enclave or a
  host arrival that needs work. The timer apply's first pass registers the
  listener after a game start or load.
- **Heartbeat and bootstrap (backup).** The timer apply trigger runs
  `sbr.lua` in every session. In a host it runs the shared restore
  routine with `via=heartbeat` when the hide is in effect (decided from the
  host sentinels on every host pass), a restore marker is absent, or a
  pending snapshot needs verification. No snapshot, or a corrupt, evicted or
  foreign one, still takes the no-record fallback: default-unlocked items plus
  the max-ever catch-up. Inside an Enclave it
  is the bootstrap/backup entry pass (`via=timer`) when the event is dead,
  the callback errored, or a direct load inside an Enclave fires no arrival
  event.
- **Proof of presence (replaces the entered-token trigger).** The
  `sbr_entered.lua` trigger action is retired. The event callback is the
  trusted arrival proof; a timer backup may mint the per-trip token only on
  a fresh process/direct load (pulse new and hide sentinels locked), after a
  callback error flag, or when peer0 agrees with the read session. A
  sustained lying session read (peer0 disagrees) does no entry work or relock.
- **Creative mode.** The same shared routine branches on
  `ts.GameSetup.GetIsCreativeMode()`: in creative it force-unlocks every item
  in the ITEMS union, relocks the never-unlock and content sets, and latches
  the creative marker. Both the event callback and the heartbeat reach it.
- **Settle / verify / give-up.** The old generic trigger's 500 ms delayed settle
  flag and the 100 ms settle triggers were removed with the rest of the common
  machinery. Their job — the second-pass verify of a pending restore and the
  retry/give-up bound — now rides the heartbeat's next timer pass (`pending`
  snapshots keep the restore marker open and make the heartbeat re-enter the
  shared routine) and the existing verify/retry/give-up logic in the shared
  body.
- **Retired per-session triggers.** The old `ConditionActiveSession` hide and
  entry-apply triggers (Marudia 2001202007/2001202008, Iximil
  2001204901/2001204902) are removed. Only one timer apply trigger per
  Enclave remains (Marudia 2001202006, Iximil 2001204900), used as bootstrap
  and backup. The retired standalone scripts (`sbr_restore.lua`,
  `sbr_restore_creative.lua`, `sbr_entered.lua`) are no longer emitted.
- **Logs.** Every restore/creative line carries `via=event|heartbeat` and
  `path=event|heartbeat` plus `reason=...`; entry lines carry `via=event` or
  `via=timer`. The emitted `sbr.lua` startup line ends with
  `paths=event,heartbeat`.

The shared routine also relocks the union of every session's non-menu content,
so a custom-session product or building never appears outside its session. A
region's `never_unlock` entries (the AI-only chains) are skipped by the
restore and relocked for the current participant only. The data behind the
restore is each region file's `vanilla_sessions`; `restore_plan(policy)`
remains the policy-level record of that data.

A run that finds a **valid marker** is a no-work re-fire: it returns without
doing work (but still writes one `reason=marker_valid` line per trip). Only a
pass that actually does work logs the full restore line. The apply marker is
keyed to the current participant and cleared by a five-second pulse file
(`logs/SBR_state_pulse_<participant>_<hash>.txt`), so a save loaded
directly into a session, or a new save, always runs the apply once even when a
marker from the previous run is still fresh. A pause longer than five seconds
causes one harmless re-apply.

---

## Live sessions and the trigger set (2026-12-01)

Two real sessions share `Colony01`, and both are registered. The counts below
are the committed registry; §"The emitter" lists the exact per-session keys.

| Session | Consumer mod | Session GUID | Own menu GUIDs | Content | Progression | Always on entry | Forced | Hide set |
|---|---|---|---|---|---|---|---|---|
| Marudia | Land of Harvests (`land_of_harvests`) | `2001202000` | 37 | 106 | 18 | 23 | 65 | 285 |
| Iximil | The Golden Fibre (`iximil`) | `2001204000` | 51 | 101 | 23 | 15 | 63 | 290 |

The suite asserts the multi-session rule directly: each session's hide set
contains every other session's content and none of its own. The arithmetic is
visible above — Marudia `186 + 101 − 2 = 285`, Iximil `186 + 106 − 2 = 290`.

**Retired shared restore machinery — 15 GUIDs, `2001229960`–`2001229974`:**

These were the per-host restore triggers, their five creative twins, the
generic restore pair and the settle flag/triggers. They are **no longer
emitted** (owner decision 2026-12-15). Their GUIDs are recorded under
`guid_library.retired` so first-fit can never hand them out again; they are
freed from the mod's XML, not reused:

| GUID | Retired name |
|---|---|
| `2001229960` | Restore in the Old World |
| `2001229961` | Restore in the New World |
| `2001229962` | Restore in Enbesa |
| `2001229963` | Restore in the Arctic |
| `2001229964` | Restore in Cape Trelawney |
| `2001229965`–`2001229969` | The five creative twins |
| `2001229970` | Generic restore, any unlisted session |
| `2001229971` | Generic restore, creative |
| `2001229972` | Settle flag |
| `2001229973` | Settle after arrival |
| `2001229974` | Settle after arrival, creative |

The 17 save-ID flags (`2001229975`–`2001229990` plus the checksum check
`2001229991`) are Part A data assets, not restore triggers, and remain
emitted.

**SBR's one timer trigger (history: per-session triggers are retired).**
Since 2026-12-19 SBR ships a single timer trigger, Timer Trigger
(`2001229992`), from its own reserved block. It runs `data/script/sbr.lua` for
every Enclave; entry and return are driven by the Lua `OnSessionEnter` event.
Earlier builds allocated one timer apply trigger per session from that
session's own band (Marudia `2001202006`, Iximil `2001204900`). Those
per-session triggers and their hide/entry twin GUIDs are retired and recorded
in `guid_library.retired`; Enclave files need no trigger GUID at all.

**Consumer-owned progression triggers are not SBR's.** They live in each
consumer mod's `[Component] Triggers`, which is the authority for their
condition and actions:

- **Land of Harvests** — 10 triggers, `2001202283`–`2001202292`: Uzhavar
  `2001202021` at 1, 50, 100, 200 and 300; Vanigar `2001202031` at 1, 300, 600
  and 1000; plus the creative unlock.
- **The Golden Fibre / Iximil** — 7 triggers, `2001204280`–`2001204286`: 200
  Milpero `2001204010` and 1000 Henequenero `2001204011`, the creative unlock,
  and the four Green Gold Cycle triggers.

SBR's apply script replays a consumer's progression state on entry and relocks
it on departure. Changing a consumer trigger never changes an SBR GUID, and
adding a session never changes another consumer's triggers.

---

## Maintenance — what adding a session costs

This is the reason the registry is central.

- **Add a session in an existing region.** Drop one Enclave file into
  `configs/enclaves/` named after the consumer's ModID, in format 1. Every other
  session in that same region grows its hide set by the new session's owned
  rows. The generator recomputes all sets on every run; there is nothing to
  hand-edit. Put `start` on the entry baseline, a tier-and-count rule on
  population-gated rows, `entry` on background helpers, and `tier_good` on
  products. The full field list is in [`docs/enclave_file.md`](docs/enclave_file.md).
- **Add content to an existing Enclave without touching its file.** Drop an
  add-on file into `configs/addons/<enclave_mod_id>/`; see
  [`docs/addon_file.md`](docs/addon_file.md). It may only add rows and tiers.
- **Add a session in a new region.** Sessions in the other regions are
  unchanged.
- **Run the offline canary.** Merge `tests/fixtures/canary/` as well as
  `configs/enclaves/` in a test. The good canary emits a second real session;
  the deliberately broken `tests/fixtures/canary_broken/` must fail with its
  own filename and leave the good build byte-identical. Neither fixture is ever
  shipped. The real second consumer now exists: The Golden Fibre (`iximil`)
  depends on SBR and loads after it, so the in-game canary is a round trip
  between Marudia and Iximil.
- **Add a modded region.** Declare its key in `menu_asset.region_keys` and add
  `configs/regions/<key>.json` with `kind: modded`, its `region_asset` and
  `source_mod`, then run the scoped `scan.py --write`. The scanner writes the
  defining mod's own menu into `configs/mods/<mod_id>.json`.
- **Install or remove a mod.** Re-run `scan.py --write` against the same roots.
  It rewrites each source mod's file and removes a stale file when the provider
  disappears; the region `menu_items` is derived, so nothing else changes. The
  scan is safe to over-include: locking an asset that is not in the menu does
  nothing.
- **Refresh the vanilla membership.** `menu_items_complete` is `true` for all
  six regions in the committed snapshot. To refresh it, run
  `generate.py --import-presets`; that rewrites each vanilla region file's
  `base_items` and preserves `curated`, `never_unlock`, the owner note, the
  vanilla sessions and every mods file. It fills a region `note` only when the
  note is empty, so an owner-written explanation survives.
- **Curated is hand-maintained.** A compatibility leftover belongs in the
  region file's `curated`; the scanner does not add to it or prune it.

---

## Logs and state files (flat final layout)

SBR writes flat files directly in the game's existing `logs/` folder. No
subfolder is needed or created, because Anno Lua has no folder-creation call.
If `logs/` cannot be written, the same flat names are used under
`Documents/Anno 1800/logs` (the fix #15 fallback). Every new SBR file starts
with uppercase `SBR`; old files started lowercase `sbr`, so the one-time
migration can never touch a new file.

| Path | What it is |
|---|---|
| `logs/SBR.log` | The main log. Append-only: one line per arrival, departure, restore result or error. No size cap, no rotation, and **never read during play**. One header line is written per game launch. |
| `logs/SBR_debug.log` | Developer diagnostics: the old watch probes and the API dump. **Off by default.** Switched on only while the empty file `logs/SBR_debug.on` exists. Capped at 512 KB with one rotation to `logs/SBR_debug.prev.log`. When off, no debug-log reads or writes happen; the flag file is checked once per game process. |
| `logs/SBR_state_<what>_<participant>_<hash>.txt` | Machine state: one small rewritten file per save or participant. Never appended. |
| `logs/SBR_old_<old name>` | Old-layout `logs/sbr*` files renamed once on the first run. Nothing is deleted and nothing here is read back as state. |

### State files

The `<participant>` part is the game company id (`0` for the local player).
The `<hash>` part is the save fingerprint for snapshots and the build's
registry digest for the other state files. Every state file is
`logs/SBR_state_<what>_<participant>_<hash>.txt`.

| File `what` | What it remembers |
|---|---|
| `snapshot` | The entry record for one save (`logs/SBR_state_snapshot_<participant>_<save hash>.txt`): every restore item that read unlocked on arrival, the population max-ever line and an optional `pending`/`earned_inside` line. Removed only after it is verified, or archived as `.stale.txt` when proven stale. No count cap. |
| `snapshot_index` | The newest-touched list that lets Lua find a participant's snapshot files without directory listing. |
| `restore_marker`, `creative_marker`, `apply_marker` | Run-once stamps carrying a signature and a clock time. A marker older than six hours or with a different signature is ignored. |
| `pulse` | Last apply pass time plus the per-save trip counter (`now|trip`). A gap over five seconds marks a new game process or a new load. |
| `entered` | Proof that this trip's Enclave arrival was confirmed (`entered|<session>|<trip>`). |
| `verify_stamp` | The 10-second clock that bounds next-pass snapshot verification bursts. |
| `rehide_full_stamp`, `rehide_watch_stamp` | The 60-second full re-hide and 10-second watch-list re-hide clocks. |
| `cursor` | The log dedupe cursor: one short line per distinct log key with its last write time. |
| `migrated` | The one-time marker that says old-layout files were already moved to `old/`. |
| `watch_restore_pre`, `watch_restore_post`, `watch_restore_settle` | Debug-only change hashes for the watch output; written only when `debug.on` exists. |

### Reading `SBR.log`

Every line starts with a UTC time, then `sbr`, then `key=value` fields joined
by ` | `. The header line is versioned as `format=v1` and carries SBR's
version, the registry digest, the current session and the participant. It has
these keys:

| Key | Meaning |
|---|---|
| `format` | Log layout version (`v1`). |
| `script` | Script tag (`sbr`). |
| `build` | SBR version the script was emitted from. |
| `sessions` | Number of registered real sessions in this build. |
| `registry` | Short digest of the merged registry; changes when a session, region or menu item changes. |
| `session` | Active session as `<guid>(<name>)`, or `<guid>(unregistered)` when unknown. |
| `participant` | Game participant id and which accessor answered, e.g. `0(get)` or `?(unavailable)`. |
| `paths` | Live action paths in this build: `event,heartbeat`. |

Every event line carries these keys:

| Key | Meaning |
|---|---|
| `session` | Active session at the time of the line. |
| `branch` | What ran: `apply` (Enclave entry work), `restore` (host restore), `creative` (creative-mode restore), `hide`, `apply` with `via=rehide`/`host_guard`, `verify`, `BAD-FRAGMENT`, or `native_probe`/`native_probe_error` for the Lua event listener. |
| `via` | How it was reached: `event` (arrival event), `heartbeat` (timer apply backup), `timer` (entry timer), `hide`, `rehide`, `selfcheck`, or `host_guard`. |
| `trip` | Per-save trip counter. A new trip gets a new number so its line never dedupes against an older trip. |
| `marker` | Run-once marker state seen by this pass: `present`, `absent` or `none`. |
| `items` | Number of items this step covers. |
| `ok` | Number of items that succeeded or were deliberately left alone. |
| `failed` | Count of core failures (unlock, relock, trigger registration). Housekeeping problems are `note=` only and never count here. |
| `active_peer` | Session GUID reported for each of the four peer slots `0..3` (`?` if the call failed). Diagnostic only. |
| `snapshot` | Entry-snapshot outcome: `captured`, `skip_existing`, `skipped_inside_load`, `replaced_stale` on entry; `present`, `none`, `stale`, `foreign` or `deferred` on restore. |
| `snapshot_count` | Items recorded in a fresh snapshot. |
| `snapshot_foreign` | `kept` when another save's snapshot was present and deliberately untouched, else `none`. |
| `saveid` | This save's four-hex-digit save ID read from the invisible save-ID flags. |
| `verified` | `1` when the save ID or a snapshot verify pass read back complete, else `0`. |
| `progression`, `forced`, `always`, `tier` | Entry content counts: trigger-gated, forced, entry-baseline, and tier-gated goods. |
| `left_locked` | Progression items left locked because they have no unlock trigger. |
| `catchup`, `catchup_src`, `catchup_missing` | Max-ever threshold catch-up results on entry: caught/total, which population source answered, and how many levels did not answer. |
| `pulse` | `new` when the pulse gap says a new process/load, else `seen`. |
| `creative` | `true`, `false`, or `unknown` when creative mode could not be read. |
| `deferred` | `none`, or `creative_unknown` when entry deferred because the mode probe failed. |
| `rehide` | Count of third-party unlocks relocked on this apply pass (only printed when non-zero). |
| `recorded`, `unlocked` | Restore replay: items recorded in the snapshot and items handed back. |
| `fallback` | `1` when restore used the no-snapshot fallback, else `0`. |
| `skipped` | Never-unlock items deliberately left alone (or, on creative, skipped by that path). |
| `missing`, `missing_guids` | Verify result: how many written items did not read back unlocked, plus up to ten GUIDs. |
| `path` | Restore path that ran: `event` or `heartbeat`. |
| `reason` | Why an early return or path was taken: `event`, `heartbeat`, `marker_valid`, `not_enclave`, `session_disagree` or `session_unconfirmed`. |
| `transfering` | Session-transfer read: `transfering=true/false`, or `transfering=unavailable`. |
| `fail=<guid>:<cause>` | One core failure. Up to five are listed, then `...`. |
| `note=<source>:<text>` | One optional-probe or housekeeping note (fingerprint parts, token inputs, snapshot rejections, housekeeping write problems). Up to five are listed, then `...`. |
| `event`, `payload`, `prev`, `decision`, `err` | Lua event listener diagnostics: which callback fired, its argument, the previous peer session, the decision it would take (`apply`/`restore`), or the caught error. |

A settled New World writes one `reason=not_enclave` line per trip and then
nothing while idle: ten minutes of idle timer passes add **0 bytes** to the log.

### Reading `SBR_debug.log`

The debug log is the old watch output plus the one-time API dump, written only
when `logs/SBR_debug.on` exists. It keeps a block per watch phase:
`apply:pre`, `apply:post`, `inside`, `restore:pre`, `restore:post` and
`restore:settle`. Each block header carries `at=` (simulated/real clock),
`utc=`, `session=`, `mode=`, `participant=`, `registry=` and `build=watch1`.
Within a block:

| Key | Meaning |
|---|---|
| `item=<Name> (<GUID>)` | One watched building or item. |
| `unlocked=`, `trigger=`, `in_hide_set=` | Whether it reads unlocked, its unlock trigger id (or `type:value`), and whether it is in the current hide set. |
| `ITEMS=`, `NEVER_UNLOCK=`, `CONTENT_ITEMS=`, `branch=` | On restore probes: which sets contain the item and the restore branch that will handle it (`direct`, `never`, `outside`, `lookup-error`, `register-trigger`). |
| `first=`, `second=` | The two trigger-lookup answers for the item. |
| `level=<Name> (<GUID>)`, `max=`, `current=` | Population level diagnostics: max-ever and current count. |
| `ornament=`, `pool=` | Read-only menu probe rows (ornament items and AssetPool members). |
| `call ts.*` lines | The API dump: the type and value of each named getter or property it found. |

### Old files

Before this layout SBR wrote `logs/sbr.log`, `logs/sbr.cursor`,
`logs/sbr_watch*`, `logs/sbr_apply.*`, `logs/sbr_restore*.restore`,
`logs/sbr_verify.stamp`, `logs/sbr_rehide_*.stamp`, `logs/sbr_snapshot_*`,
`logs/sbr_snapshot_index.txt`, `logs/sbr_ts_dump.txt` and
`logs/sbr_debug.off`. On the first run known old names (and snapshots named
by the old snapshot index) are renamed to `logs/SBR_old_<old name>` once in
the same folder, so nothing is lost and no folder is needed; they are never
read back as state and the new layout starts clean. Old lowercase
`sbr_snapshot_<participant>_<hash>.txt` files not listed in the old index
cannot be enumerated by Anno Lua (no directory listing); they are left
untouched in `logs/`, never read and never collide with the uppercase new
names.

---

## Running it

`generate.py` writes nothing unless `--import-presets` is passed, which
rewrites the region files' `base_items`. `scan.py` writes `configs/mods/*.json`
and only with `--write`. Both are offline.

```bash
cd "/mnt/F/Anno-Modding/Projects/Session Based Regions/Source"

# Human-readable dry run: per session, count and sorted hide set.
python3 -I generate.py --dry-run

# Machine-readable policy for the emitter.
python3 -I generate.py --json

# Refresh the four vanilla presets into each region file's base_items.
python3 -I generate.py --import-presets

# Emit the launchable mod into the project's Mod/ folder.
python3 -I emit.py

# Show the plan and the GUID allocation without writing anything.
python3 -I emit.py --dry-run --no-write-registry

# Test-only preview that includes the 999... placeholder sessions. Placeholders
# live under tests/fixtures/, never in configs/enclaves/, so this flag does
# nothing in a real build.
python3 -I emit.py --include-placeholders --out /tmp/sbr-preview

# Read-only diagnostic scan of every auto-detected mod folder.
python3 -I scan.py --game-dir "/mnt/G/Games/Anno 1800" \
    --assets "/mnt/F/Anno-Modding/Extracted/vanilla/data/config/export/main/asset/assets.xml"

# The committed scanner output: the game's own mod roots, auto-detected.
python3 -I scan.py --game-dir "/mnt/G/Games/Anno 1800" \
    --assets "/mnt/F/Anno-Modding/Extracted/vanilla/data/config/export/main/asset/assets.xml" \
    --write

# Tests (run from Source/).
python3 -B -I tests/test_policy.py -v
python3 -B -I tests/test_scan.py -v
python3 -B -I tests/test_emit.py -v
python3 -B -I tests/test_fragments.py -v
python3 -B -I tests/test_regions_mods.py -v
# Everything at once.
python3 -I -m unittest discover -s tests
```

`--registry PATH` points at a different registry. Exit code `0` means the
registry validated and the policy was computed; `2` means a registry or
argument error, printed to stderr. `scan.py --strict` exits `1` when it has
warnings.

### Converting an old Enclave file (v0 to format 1)

The old format 0 fragment is refused by the loader and names this converter:

```bash
cd "/mnt/F/Anno-Modding/Projects/Session Based Regions/Source"
python3 -I tools/convert_enclave_v0_to_v1.py \
    --names names.json --out configs/enclaves_v1 configs/enclaves/*.json
```

The converter turns each old file into one format-1 Enclave file. `--names` is
optional and takes a JSON map of GUID to display name. `--registry` points at
the registry file (by default it looks for a sibling `registry.json`).
`--out` sets the output folder; without it, the files go to a sibling
`enclaves_v1/` folder, so the hand-written input files are left alone. The
converter refuses a file whose old lists cannot be expressed with the five
unlock rules. Review the output and move the files into `configs/enclaves/`
yourself.

---

## The emitter

`emit.py` turns the policy into one self-contained mod, written directly into
the project's `Mod/` folder:

```
Mod/
  modinfo.json
  data/config/export/main/asset/assets.xml
  data/config/gui/texts_{chinese,english,french,german,italian,
                         japanese,korean,polish,russian,spanish,taiwanese}.xml
  data/script/sbr.lua
```

Only `sbr.lua` is emitted and referenced by a trigger (the timer apply
trigger). The retired standalone scripts `sbr_restore.lua`,
`sbr_restore_creative.lua` and `sbr_entered.lua` are archived under
`Archives/sbr_retired_scripts_2026_12_15/`; the tests and simulator exercise
the live script. The live entry and restore paths share the one routine in
`sbr.lua`.

`Mod/` carries no README: the manifest carries the name and description, and
this document is the single README. The eleven `texts_*.xml` files are
emitted by `emit.py`, so a re-emit always keeps them. They localise only the
mod **name** (`2001229998`) and **description** (`2001229999`); the emitted
triggers keep their internal `<Name>`. The non-English files carry the English
wording verbatim, matching the project convention. Those two LineIDs are
`TextExport` GUIDs, a namespace separate from the trigger asset GUIDs in
SBR's `2001229960`-`2001229999` share, so they never collide with an
allocation.

### Installing the mod

The game reads the finished mod through one symlink:

```
/mnt/G/Games/Anno 1800/mods/Session Based Regions
    -> /mnt/F/Anno-Modding/Projects/Session Based Regions/Mod
```

The ModID is `session_based_regions`. SBR is a shared library: it names no
consumer in `ModDependencies` or `LoadAfterIds`. A consumer such as Land of
Harvests lists `session_based_regions` in both fields and loads after it, so
there is no load-order cycle. What the mod does in game: while the player is
inside a registered session, it locks every other session's construction-menu
content in that session's region and unlocks the session's own content; in a
vanilla or unknown session it restores the game's own unlock progression.

It reuses the **proven** session-gate shape byte for byte:

- `ModOp Type="addNextSibling" GUID="130248"` wrapping a `Trigger` asset whose
  primary condition is a `ConditionTimer` of 2000 ms, with `ActionExecuteScript`,
  a `ResetTrigger` of another 2000 ms `ConditionTimer`, and
  `TriggerSetup/AutoRegisterTrigger 1`. The script gates the work on the active
  session, so the trigger can fire in any session harmlessly. The earlier
  `ConditionActiveSession` apply trigger did not fire on a direct save load,
  so the 2-second timer stays the direct-load safety net;
- the per-session timer apply trigger is anchored on the same vanilla asset
  (`130248`, plus `133179` for the save-ID flags); no restore, settle, hide
  or entry trigger asset is emitted;
- the runtime log block, the marker rules and the restore/creative logic from
  the former `Projects/Anno-Forge/LandofHarvests/[Component] MenuGate/`.

**SBR emits one timer apply trigger per real session and owns the whole
runtime.** The trigger runs `data/script/sbr.lua` on a 2-second timer;
it is the bootstrap that registers the `OnSessionEnter` listener after game
start/load and the backup that does entry work if the event did not. Entry
and return are driven by the Lua event. The apply script reads the active
session GUID: inside an Enclave it records the host snapshot, unlocks the
session's content and relocks its hide set (`policy.hide_set`); in a host it
runs the shared restore/creative routine as the heartbeat backup. `HIDE_SETS` carries one set per session — Marudia 285 and Iximil 290
GUIDs in the committed registry. The apply script also checks each set against
`EXPECTED_HIDE_MIN` (285 and 290), `EXPECTED_PROGRESSION` (18 and 23) and
`EXPECTED_ALWAYS` (23 and 15); a fragment that loaded short logs
`BAD-FRAGMENT` and refuses to touch anything.

The emitted `sbr.lua` writes one header line per game launch to
`logs/SBR.log`:
`format=v1 | script=sbr | build=0.1.0 | sessions=<n> | registry=<hash> |
session=<guid(name)> | participant=<id(source)> | paths=event,heartbeat`.
The hash is a digest of the merged registry the build was emitted from (the
base registry, the `configs/regions/*.json` files and every
`configs/enclaves/*.json`). In the current emit it is `ab8396d2` with
`sessions=2`; it is not a schema version, and it changes whenever the merged
registry does. See "Logs and state files (final layout)" above for the folder,
the state files and every log key.

Every state line names the active session, so a test log is readable without
looking up a GUID. A known session prints `session=180023(Old World)`; a GUID
the table does not hold prints `session=1720000000(unregistered)` and still
carries its number. The table is the `KNOWN_SESSION_NAMES` dict in `emit.py`;
the two registered consumer sessions are appended from their
`configs/enclaves/*.json` files at emit time, so a new session never goes
stale.

| Session GUID | Name |
|---|---|
| `180023` | Old World |
| `180025` | New World |
| `112132` | Enbesa |
| `180045` | Arctic |
| `110934` | Cape Trelawney |
| `180039` | World map |
| `133700000` | Horai |
| `1404000000` | Orient |
| `1999003005` | Mayabeque |
| `2121100` | Kingsgrove |
| `2030000000` | Beaufort Bay |

The restore line also carries `skipped=<n>`: the count of never-unlock AI
items deliberately left alone, so `items=429 ok=428 failed=0` reads as one
intentional skip rather than a missing item.

**Dependency direction.** SBR is the shared library: its `ModDependencies` and
`LoadAfterIds` are empty. Consumers such as Land of Harvests list
`session_based_regions` in both fields. SBR never names a consumer, so there
is no load-order cycle. Its own `[Component] Streets Unified` submod (ModID
`Streets_Unified`) lists `session_based_regions` in `LoadAfterIds`, so a
consumer's dependency on `Streets_Unified` is satisfied by that bundled
component.

**Placeholders.** Placeholder sessions are test fixtures only and are not
emitted unless `--include-placeholders` is passed. They live under
`tests/fixtures/sessions/`, never in `configs/enclaves/`, so the switch is
**test-only**: it affects nothing in a real build. An Enclave file has no
placeholder field in format 1; the placeholder flag is set by the test loader.
It exists so the tests can emit the fixtures for an offline inspection; the
build report and every placeholder session's trigger name mark it explicitly.

**Reserved GUID block.** The last 50 GUIDs of Panther's
`2001200000`-`2001229999` band are a shared pool split between the
`[Component] Streets Unified` submod and SBR itself:
Streets Unified owns `2001229950`-`2001229959` (five in use, five reserved) and
Session Based Regions owns `2001229960`-`2001229999`. The first 15 slots
(`2001229960`-`2001229974`) held the per-host restore triggers, creative
twins, generic restore pair and settle machinery; all 15 are retired
(recorded in `guid_library.retired`, not emitted, not reusable). The 17
save-ID flags occupy `2001229975`-`2001229991`; the rest of the block stays
reserved machinery. Every live allocation is recorded in
`guid_library.allocations`, so a second run is byte-identical. Every GUID in
the block was checked against the vanilla index (`Scratch/vanilla-index.json`),
the extracted corpus, the registered community ranges and the project tree
before allocation; the emitter refuses a session allocation that overlaps the
block (including anything at or below `2001229959`), or one that the registry,
a vanilla GUID or a retired/current allocation already uses.

**A session mod owns its session band.** An Enclave file declares no trigger
GUID. SBR's single timer trigger is allocated once from SBR's own reserved
block (Timer Trigger `2001229992`, recorded as `timer` in
`guid_library.allocations`). A consumer mod still keeps its own assets and its
own triggers inside its own GUID band, and an Enclave GUID may not sit in
SBR's `2001229960`-`2001229999` block. The emitter refuses any session GUID
that overlaps SBR's block or collides with the registry or another session.
An Enclave file defines no trigger shape: it lists its rows and their unlock
rules, and the consumer's own triggers do the unlocking in game.

---

## Status and release

The working build is `0.1.0` and emits two live sessions, Marudia and Iximil.
The SBR suite passes 156 tests, and a fresh emit is byte-identical to `Mod/`.
Multi-session behaviour is verified offline: each hide set contains every other
session's content and none of its own, the three trigger GUIDs per session stay
inside that session's band, and the runtime self-checks cover both sessions.
The in-game two-session round trip (Marudia ↔ Iximil) is the remaining gate.

The public release home is `Projects/Public/Anno_Session_Regions`, currently at
`0.1.0-alpha.7`. The next public release is the beta line: the current project
becomes the public version, and the version moves from alpha to beta. The
release steps, the mod.io compatibility goal and the automated release pipeline
are tracked in `PROJECT.md` §7.2 (SBR-7) and §7.4 (W-3, W-4), which is the
authority for them.

---

## What this project deliberately does not do

- No placeholder session ships, and none is in `configs/enclaves/`. The two
  `999...` fixtures live under `tests/fixtures/sessions/` and are merged only by
  the tests; `--include-placeholders` is a test-only switch.
- No edits to `Projects/Anno-Forge/`, the archived SessionMenuGate, the
  `Projects/Public/Anno_Session_Regions/` repository, the presets, or the game
  install. The emitter writes only into this project's `Mod/`.
- No game launch and no copy into `/mnt/G/Games/Anno 1800/mods`.

## Provenance

The runtime model (menu asset, region keys, lock/unlock lever, streets,
Marudia's categories and buildings) was taken from the owner's brief and
verified against `LandofHarvests/data/panther/construction_menus/assets.include.xml`
(read only). `scan.py`'s mod discovery, ModOp reading and category expansion
were copied and adapted from
`Projects/Public/Anno_Session_Regions/src/scan_mods.py` into this project, so
the library is standalone at runtime. `emit.py`'s trigger templates (the retired settle machinery included) and
script bodies are copied from the proven SessionMenuGate
generator, now archived at
`Archives/SessionMenuGate-2026-11-22/SessionMenuGate/generate.py`, and the
`LandofHarvests/[Component] MenuGate` files, so the gate reuses a shape that
has already run in game rather than inventing one.
