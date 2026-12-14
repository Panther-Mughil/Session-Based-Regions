# Enclave Builder desktop app

The optional PySide6 app creates a consumer project from an Enclave session fragment.

## Run from source

Install Python 3.10 or newer, then from the repository folder:

```sh
python -m pip install -e ".[app]"
python -m app.main
```

On Windows, use the same commands in PowerShell with `py -m pip` and `py -m app.main`.
The app is offline after installation. “Validate and generate” writes a new folder under
the output directory you choose; it will not overwrite an existing folder.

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
