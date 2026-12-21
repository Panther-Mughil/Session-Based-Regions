# Scanner scope and limits

Two scanners exist.

- The pre-built menu scanner (`Source/menu_scanner/`, `Source/scan.py`) reads menu entries offline and attributes other mods' menu additions. Its frozen per-mod contributions are in `Source/configs/mods/`. Its large generated output is not stored in this repository.
- The runtime scanner (`scanner.lua`, in testing) reads the live menu when a save loads. It cannot see what the game has not loaded, and a research pass found it misreads some library units, so it is being hardened.

Only construction categories and leaves in build mode are candidates for hiding. Ornaments are never hidden. The Streets tab and Settings-Building (1500005200) stay visible. Mod2 and Mod3 are mod-defined menu keys and may change when their source mods change.

Known limits that SBR cannot fix: the influence bonus, quick menus and storage lists. Split co-op, where players are in different regions, is unsupported because participants share the same lock bit.
