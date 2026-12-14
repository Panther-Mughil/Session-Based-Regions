# Session fragments and GUID ownership

Each consumer contributes one complete JSON object at `configs/sessions/<mod_id>.json`. A fragment declares `mod_id`, `mod_name`, `session_guid`, `session_name`, `region`, `script_prefix`, `guid_range`, and the categories, items, content, and progression owned by that Enclave. Optional fields are listed in `src/generate.py` as `SESSION_FIELDS`; unknown fields are validation errors.

The base `configs/registry.json` contains the shared menu asset, global keep-visible GUIDs, and SBR's own machinery allocation. It contains no Enclave descriptors. Fragments are merged at build time.

## GUID bands

The Enclave modder supplies `guid_range`, a slice of the modder's own band reserved for that Enclave's apply trigger. For example, the Land of Harvests example's apply-trigger band is `2001202006`–`2001202019`; those GUIDs are allocated by the Land of Harvests modder. The SBR machinery band is `2001229960`–`2001229999`, reserved for SBR restore, creative, and settle assets. Do not use it for an Enclave.

The session GUID belongs to the session asset; the trigger band must be unused and must not contain that session GUID. Check GUID ownership in your mod before building. Do not copy example GUIDs into a real mod.

## Ownership fields

- `categories`: Enclave-owned menu tabs.
- `items`: menu leaves such as buildings.
- `content_items`: every owned runtime item that SBR may need to hide or restore.
- `progression_items` and `progression_thresholds`: gated content and its population thresholds.
- `always_on_entry`: entry baseline items; these must be content and must not overlap progression items.
- `tier_goods`: goods restored by their own game unlock rules.
- `keep_unlocked`: host items this Enclave leaves visible.

The generator validates decimal GUIDs, duplicates, field names, threshold rows, subset relationships, region keys, and the declared GUID band.
