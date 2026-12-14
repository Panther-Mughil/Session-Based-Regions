# Repository guide

This repository contains the public SBR policy generator, menu-only scanner, Enclave examples, and optional desktop app. Read `README.md` and `docs/step-by-step.md` before changing the public interface.

## Architecture

- A consumer submits one full session fragment in `configs/sessions/<mod_id>.json`.
- `configs/registry.json` holds shared library data, not session descriptors.
- Region data lives in `configs/regions/`; frozen build-only lists are in `menu_scanner_out/master/`.
- Gate trigger GUIDs belong to the Enclave's modder and come from that modder's own declared range. The SBR machinery range is reserved for SBR only.
- Do not import this repository from a private SBR checkout at runtime.
- The app's file/validation/generation logic belongs in `app/core.py`; keep the PySide6 layer thin.
- Ornaments are excluded from hide sets. Streets and Settings-Building (1500005200) stay visible.

## Development

Python 3.10+ is required for the policy generator. The GUI dependency is optional: `python -m pip install '.[app]'`. Run `python -m pytest` from the repository root. The menu scanner tests use fixtures and do not scan a user's full mod library.

Do not commit game data, personal paths, credentials, generated private mods, or third-party mod content. Do not push, tag, release, or upload unless the owner explicitly authorizes publishing. Never use destructive git commands.
