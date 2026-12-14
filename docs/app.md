# Desktop app guide

## Install and start

The app uses PySide6, declared as an optional extra:

```sh
python -m pip install '.[app]'
python -m app.main
```

The app core uses only the Python standard library. The GUI is a thin PySide6 layer.

## Fields

- **Mod ID**: lowercase or underscore identifier for your mod.
- **Mod name / Session name**: display names.
- **Session GUID**: GUID of your custom session asset.
- **GUID band start / end**: unused band owned by your Enclave mod; SBR allocates the apply trigger from it.
- **Script prefix**: short underscore-safe identifier.
- **Host region**: one of `Colony01`, `Moderate`, `Arctic`, `Africa`, `Mod2`, or `Mod3`.
- **Categories** and **Buildings**: whitespace or comma-separated GUIDs.
- **Content items**: all owned runtime GUIDs.
- **Unlock thresholds**: one row per line as `item_guid level_guid count`.

Click **Load Marudia example** to see a populated New World example. It loads the public `land_of_harvests.json` fragment. Replace its names and GUID band before using it as a new project.

Click **Validate and generate**, choose a parent folder, and the app writes `<mod_id>/configs/sessions/<mod_id>.json` plus `<mod_id>/generated/policy.json`. Generator validation errors appear in the app and name the invalid field. The current public sync does not yet emit the game mod's XML and Lua files; that step waits on the final Lua sync.
