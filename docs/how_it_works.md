# How SBR builds an Enclave menu boundary

Anno 1800 builds construction menus from a region. A custom session inherits its host region's menu. SBR combines the host's master list with the Enclave fragments and computes the items to hide while each Enclave is active.

## Scanner and master lists

The menu-only scanner reads menu entries in **build mode** and expands nested categories to their leaves. It excludes ornaments from hiding. The frozen outputs in `menu_scanner_out/master/` are reference data: four vanilla region lists plus Mod2 and Mod3. The emitter's frozen per-mod contributions live in `configs/mods/` and combine with region base lists to build the effective menu. Streets and Settings-Building (1500005200) remain in the global keep-visible set.

The effective host list is reduced by the active Enclave's owned menu and by global keep-visible entries. A second Enclave's owned content in the same host region is included in the hide set, so sessions do not expose each other's menus.

## Entry, hiding, restore, and snapshot

On entry, SBR makes the active Enclave's declared content available and applies the computed host hide set through Lua. On departure, SBR restores host unlock rules and earned progression. An entry snapshot records items that were unlocked before the hide set was applied, so those unlocks can be restored after leaving.

Each participant's snapshot key hashes the participant ID, a random save ID, game seed, and company name. The save ID is stored in sixteen invisible unlock flags in the save itself, so two saves with the same seed and company name still get separate snapshots. Unlock state is per participant, so each co-op participant has their own ID. The snapshot also records the maximum population count reached for each vanilla tier when it was written. Before using a snapshot, restore checks that none of those counts has gone down; a mismatch marks the snapshot foreign and uses the fallback restore path without reading, deleting, or overwriting that file. SBR keeps at most eight snapshot files per participant and evicts the oldest when a ninth is written. Old snapshots without a save ID are ignored safely.

During the Enclave stay, SBR records hide-set items it observes unlocked as `earned_inside` before relocking them. On departure it restores those items alongside the entry snapshot. Items SBR unlocked itself are excluded, as are `NEVER_UNLOCK` and Enclave content items.

The first apply pass also writes a bounded, read-only API inventory to `logs/sbr_ts_dump.txt`; the named save/session getters are probed separately. Probe calls are protected and run after snapshot capture and relocking, so optional diagnostics cannot block core session work. Restore runs once per arrival, only sends unlock writes for items currently locked, and writes a bounded watch log (maximum 2 MB).

SBR-21 re-hides a watch list of host menu entries that vanilla triggers can unlock or unhide after session entry. The list is generated from the host hide set and vanilla trigger data. Lua checks the list periodically (at most every 10 seconds between full relock passes) and relocks only entries that have become visible, with changes recorded in the SBR log.

Snapshot restore and watch-list behavior have offline Lua tests, but still need in-game confirmation. Preview-only entries may not be restored because no separate preview-unhide Lua call is known. Split co-op where players occupy different regions is unsupported: participants share the same lock bit.

## Vanilla host regions

SBR-12 covers all four vanilla host regions: Old World uses `Moderate` (session `180023`), New World uses `Colony01` (session `180025`), Enbesa uses `Africa` (session `112132`), and the Arctic uses `Arctic` (session `180045`). The Old World, Enbesa, and Arctic fixtures and emitted restore scripts are covered by offline tests; these host paths still need in-game checks. A consumer declares the menu key in its fragment and supplies its own categories, items, apply-trigger GUID range, and ownership data.
