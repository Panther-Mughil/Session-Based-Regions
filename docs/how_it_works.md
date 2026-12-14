# How SBR builds an Enclave menu boundary

Anno 1800 builds construction menus from a region. A custom session inherits its host region's menu. SBR combines the host's master list with the Enclave fragments and computes the items to hide while each Enclave is active.

## Scanner and master lists

The menu-only scanner reads menu entries in **build mode** and expands nested categories to their leaves. It excludes ornaments from hiding. The frozen outputs in `menu_scanner_out/master/` are data: four vanilla region lists plus Mod2 and Mod3. Streets and Settings-Building (1500005200) remain in the global keep-visible set.

The effective host list is reduced by the active Enclave's owned menu and by global keep-visible entries. A second Enclave's owned content in the same host region is included in the hide set, so sessions do not expose each other's menus.

## Entry, hiding, restore, and snapshot

On entry, SBR makes the active Enclave's declared content available and applies the computed host hide set through Lua. On departure, SBR restores host unlock rules and earned progression. An entry snapshot records items that were unlocked before the hide set was applied, so those unlocks can be restored after leaving.

**Snapshot restore behavior is pending in-game confirmation.** Preview-only entries may not be restored because no separate preview-unhide Lua call is known. Split co-op where players occupy different regions is unsupported: participants share the same lock bit.

## Old World hosts

The Old World menu key is `Moderate`. An Old World Enclave declares `"region": "Moderate"` and uses `menu_scanner_out/master/Moderate.json` as its host list. Its own categories/items and apply-trigger GUID range still come from its modder's fragment and GUID band. The list is available as data; the Old World path still needs an in-game check.
