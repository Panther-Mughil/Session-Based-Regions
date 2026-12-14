# Contributing

Contributions to the public SBR tools, docs, scanner fixtures, and Enclave examples are welcome.

Read `README.md`, `AGENTS.md`, and the relevant page under `docs/` first. Keep each change focused. Do not import from a private SBR checkout at runtime, add personal paths or secrets, or copy third-party mod content without permission.

Run from the repository root:

```sh
python -m pytest
python -m compileall -q src app tests
```

Set `QT_QPA_PLATFORM=offscreen` for the GUI smoke test. It skips only when PySide6 is missing. Scanner tests use fixtures and never scan an installed mod library.

Keep app validation and output handling in `app/core.py`; keep the GUI layer small. Add tests for new fragment fields and validation rules. Update `CHANGELOG.md` and the matching documentation when behavior changes.

Use the project co-author line on commits: `Co-Authored-By: Aveline (AI) <358026186+Panther-Aveline@users.noreply.github.com>`. Do not push, tag, publish, or upload without explicit owner approval.
