# Contributing

Contributions to the SBR docs, tests, scanner fixtures and Enclave examples are welcome.

Read `README.md`, `AGENTS.md` and the relevant page under `docs/` first. Keep each change focused. Do not add personal paths or secrets, and do not copy third-party mod content without permission.

Run the tests from `Source/`:

```sh
python3 -I -m unittest discover -s tests
```

Scanner tests use small fixtures and never scan an installed mod library. Add a test for each new validation or output rule. Update `CHANGELOG.md` and the matching page under `docs/` when behaviour changes.

Anything that edits the shipped `Mod/` (XML, Lua, `modinfo.json`) needs the owner's review before it is merged.

Use the project co-author line on commits: `Co-Authored-By: Aveline (AI) <358026186+Panther-Aveline@users.noreply.github.com>`. Do not push, tag, publish or upload without explicit owner approval.
