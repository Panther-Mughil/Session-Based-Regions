# How SBR works

Anno 1800 builds construction menus from a region. A custom session inherits its host region's menu. SBR hides the host's build menu while an Enclave is active, and restores it on departure.

## Two builds

- **Pre-built (official until 2026-12-20).** A generator computed one hide list per Enclave offline and an emitter wrote it into `Mod/`. The full design is in [reference_pre_runtime.md](reference_pre_runtime.md).
- **Runtime scan (the official design from 2026-12-20).** `scanner.lua` reads the live menu when a save loads and again on a mid-game mod reload, so there are no pre-built hide lists. Each Enclave mod carries its own Enclave file, read as data only. `sbr.lua` keeps the lock, relock and restore logic. The single-script rule is retired, so the scanner is its own script. Streets Unified ships inside `Mod/` as a component.

## Entry, hiding, restore, snapshot

On entry (the `OnSessionEnter` event, with one SBR-owned timer as backup), SBR makes the Enclave's declared content available and locks the host items through Lua. On departure it restores host unlock rules and earned progression.

An entry snapshot records what was unlocked before the hide set was applied. Its key hashes the participant ID, a random save ID, the game seed and the company name. The save ID lives in sixteen invisible unlock flags inside the save, so two saves with the same seed and company still get separate snapshots. SBR keeps at most eight snapshot files per participant. Before using a snapshot, restore checks that no recorded maximum population count went down. A mismatch marks the snapshot foreign and uses the fallback restore path.

While you are inside an Enclave, SBR records hide-set items it sees unlocked as `earned_inside` before relocking them, and restores them on departure. A watch list re-hides host entries that vanilla triggers unlock after entry.

## Limits

Snapshot restore and watch-list behaviour have offline tests but still need in-game confirmation. Preview-only entries may not be restored. Split co-op across regions is unsupported. AI chains are player-only: SBR never changes their locked state or menu entries.
