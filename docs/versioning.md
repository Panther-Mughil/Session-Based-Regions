# Versioning

Current public tool version: **0.1.0-beta.8**, recorded in `pyproject.toml`, `src/version.py`, and the changelog. The registry's `library.version` is a separate three-part library value consumed by the policy schema.

The project is pre-1.0. Breaking changes to the fragment format or generated mod are documented in `CHANGELOG.md`. Keep example fragments and the registry schema compatible within a release. The public XML/Lua emitter is synchronized with the finalized private build; the app writes both the policy report and emitted mod. In-game behavior still needs testing before release.

Do not create tags, publish releases, or upload without the owner's explicit approval.
