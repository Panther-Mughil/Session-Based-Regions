# Troubleshooting

- **Unknown region:** use one of the keys in `docs/regions.md` exactly.
- **GUID validation error:** use decimal GUID strings, remove duplicates, and confirm the GUID belongs to your mod or is intentionally referenced.
- **Progression validation error:** each threshold item must be present in `content_items` and `progression_items`.
- **GUID band error:** use an unused range from your mod's own allocation. Do not use SBR's reserved machinery band.
- **The output only contains a policy:** the current public sync has not yet received the final XML/Lua emitter. The policy file is not an installable mod.
- **A preview item remains hidden:** preview-only state cannot currently be restored separately from unlock state.
- **A partner sees a different session:** split co-op across regions is unsupported because unlock state is shared.

The menu and snapshot behavior still need in-game testing in each supported host region.
