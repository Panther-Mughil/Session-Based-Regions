# Enclave Builder desktop app

The optional PySide6 app prepares a validated session-fragment JSON for a pull request. Saving a submission writes only that JSON file; it does not update SBR or create a public mod. The shared SBR data changes after the pull request is merged.

The **Build Local Mod** action is separate and optional. It creates a self-contained mod folder for local testing.

Field help is available from the `?` buttons. GUID lists accept one decimal GUID per line or the displayed `Name (GUID)` form. The saved JSON contains numeric GUID strings, not display names. Unknown names are shown as `unnamed asset (GUID)`.

## Run from source

Install Python 3.10 or newer, then from the repository folder:

```sh
python -m pip install -e ".[app]"
python -m app.main
```

On Windows, use the same commands in PowerShell with `py -m pip` and `py -m app.main`.
The app is offline after installation. Choose **Generate JSON** to
save a `.json` fragment and attach it to a pull request under `configs/sessions/`.
Choose **Build Local Mod** only when you want generated files for local testing.
Both actions validate first and refuse to overwrite existing files or folders.

## Build a one-folder app

Install the optional dependency and PyInstaller, then run:

```sh
python -m pip install -e ".[app]" pyinstaller
python packaging/build_app.py
```

The output is `dist/EnclaveBuilder/` on Linux and Windows. Run `EnclaveBuilder` (Linux)
or `EnclaveBuilder.exe` (Windows) inside that folder. The GitHub Actions workflow builds
both platforms on pushes to `main` and uploads workflow artifacts; it does not publish
GitHub releases. macOS is not built by CI.
