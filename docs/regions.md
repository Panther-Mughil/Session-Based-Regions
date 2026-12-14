# Host region lists

SBR ships build-mode master lists for the four vanilla region menus and the Mod2/Mod3 menus. The source files are under `menu_scanner_out/master/`.

| Host key | Master list | Use in a session fragment |
|---|---|---|
| `Moderate` | `Moderate.json` | Old World and Cape Trelawney hosts |
| `Colony01` | `Colony01.json` | New World hosts |
| `Arctic` | `Arctic.json` | Arctic hosts |
| `Africa` | `Africa.json` | Enbesa hosts |

The finalized SBR restore scripts cover Old World (`Moderate`, vanilla session `180023`), New World (`Colony01`, `180025`), Enbesa (`Africa`, `112132`), and Arctic (`Arctic`, `180045`). Offline fixtures test Old World policy and emitted restore handling for all three non-New-World hosts. These tests do not replace in-game checks.
| `Mod2` | `Mod2.json` | Mod-defined host menu |
| `Mod3` | `Mod3.json` | Mod-defined host menu |

These lists include build categories and leaves only. Ornaments are not hidden. Keep Streets and Settings-Building (1500005200) visible in every host. Check the `summary.md` counts before using a list, and test the selected host in game.
