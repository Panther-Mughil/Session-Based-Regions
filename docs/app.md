# Enclave Builder desktop app (retired)

The optional PySide6 Enclave Builder produced a session-fragment JSON for a pull request and could build a local test mod. That pipeline is retired: the owner decided on 2026-12-20 that SBR reads each Enclave's own file at runtime, so there is no pull-request step and no generator to run for Enclave modders.

The app source is kept, not deleted, at `archive/2026_12_21_pre_sbr_import/app/` with its packaging scripts and tests. It targets the old `configs/sessions/` layout, which the current generator refuses, so it will not produce a valid current Enclave file without changes.
