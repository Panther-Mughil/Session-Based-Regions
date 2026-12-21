# Development

Python 3.10 or newer. The generator, emitter and scanner use the standard library only.

Run the tests from `Source/`:

```sh
python3 -I -m unittest discover -s tests
```

Scanner tests use small fixtures and never scan the installed mod library. Base-game facts live in `Source/data/vanilla/`; a missing file stops the build. The Lua scripts are checked offline by `luac -p` and by the snapshot and watch tests; offline checks do not replace a test in the game.

Older code (the desktop app, the public generator, the old configs) is under `archive/2026_12_21_pre_sbr_import/`. Do not import from it.

Add a test for each new validation or output behaviour, and update `CHANGELOG.md`.
