# Archived 2026-12-28: Mod1 ornament menu, old tabs and cleaned copies

Brief: `agents/briefs/2026-12-28T143500-sbr-one-ornament-tab.md`.

Copied before removing from `Source/`:

- `mod1_ornaments.xml` — the old ornament tabs and cleaned copies, categories
  2001228034 to 2001228056, plus the three tree `AssociatedRegions` ModOps.
- `mod1_menu.xml` — the old Mod1 RegionMenu row (`OrnamentsMode`, around lines
  907-953) and the cleaned category copies 2001228024 to 2001228033.

Retired GUIDs, never to be reused:

| GUID | Old asset | Why retired |
|---|---|---|
| 2001228001 | old Ornaments tab (retired earlier, brief 7) | replaced by OrnamentsMode |
| 2001228024-2001228033 | cleaned ornament category copies in `mod1_menu.xml` | replaced by the 16 merged groups |
| 2001228034-2001228039 | old first-view ornament tabs (Old World, New World, Enbesa, Arctic, Special, Creative) | one level too deep; replaced by one Ornaments tab |
| 2001228040-2001228042 | old second-view ornament tabs (Park, City, Industry) | one level too deep; merged into the 16 groups |
| 2001228043-2001228056 | old cleaned ornament group copies | merged into the 16 groups |
| 2001228037 | text entry for the old Arctic tab | removed from all 11 `texts_*.xml` files |

Replacement GUIDs, allocated 2026-12-28 from SBR's band 2001228000-2001228499
(sub-band 2001228065-2001228081, proven free with `guid_free`):

- 2001228065 — Ornaments tab
- 2001228066-2001228081 — the 16 ornament groups, in menu order
