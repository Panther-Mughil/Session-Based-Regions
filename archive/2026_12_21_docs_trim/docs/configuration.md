# Enclave files and GUID ownership

An Enclave file is one JSON object in format 1: one entry per GUID, each with one unlock rule (`start`, `entry`, population `{tier, count}`, `tier_good`, `own_trigger`), in the sections `tabs`, `menu` and `other`. See [enclave_file.md](enclave_file.md). Other mods add to an Enclave with add-on files, see [addon_file.md](addon_file.md). Old-format files are refused; the converter is `Source/tools/convert_enclave_v0_to_v1.py`.

The pre-built generator reads these files from `Source/configs/enclaves/` and `Source/configs/addons/`. The runtime redesign reads an Enclave file from the Enclave mod's own folder, as data only. The fixed path and shape are still awaiting the owner's confirmation.

## GUID ownership

- SBR needs no trigger GUID from an Enclave modder. SBR owns one timer trigger that runs its script for every Enclave.
- SBR's reserved block `2001229960` to `2001229999` is for SBR's own machinery only. Do not use it for an Enclave.
- Everything an Enclave adds (categories, buildings, products) uses GUIDs from the Enclave modder's own band.
- Never give your own asset a vanilla GUID, and never put a vanilla building GUID into your Enclave's lists.
- Upgrade-only assets are not SBR gates.

Check GUID ownership in your mod before building. Do not copy example GUIDs into a real mod.
