from pathlib import Path

root = Path(SPECPATH).parent.parent
datas = [(str(root / "configs"), "configs"), (str(root / "src"), "src")]
a = Analysis([str(root / "run_app.py")], pathex=[str(root)], binaries=[], datas=datas,
             hiddenimports=["app.core", "app.main", "generate", "emit"],
             hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="EnclaveBuilder",
          debug=False, bootloader_ignore_signals=False, strip=False, upx=True,
          console=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=True, name="EnclaveBuilder")
