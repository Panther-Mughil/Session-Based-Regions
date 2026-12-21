# Troubleshooting

- **Unknown region:** use one of the keys in [regions.md](regions.md) exactly.
- **GUID validation error:** use whole-number GUIDs, remove duplicates, and confirm each belongs to your mod or is intentionally referenced.
- **Old-format Enclave file refused:** convert it with `Source/tools/convert_enclave_v0_to_v1.py`.
- **A menu entry is greyed out with no icon and a blank tooltip:** a shared product's main factory claim clashes with yours. Set `IsMainFactory` to 0 on your own building and use the shared product only.
- **A preview item remains hidden:** preview-only state cannot be restored separately from unlock state.
- **A partner sees a different session:** split co-op across regions is unsupported because unlock state is shared.
- **Where to look:** the mod loader log and the SBR log in the game's `log` folder.

Menu, snapshot and re-hide behaviour still need in-game testing in each host region.
