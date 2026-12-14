from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
subprocess.run([
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
    "--distpath", str(root / "dist"), "--workpath", str(root / "build"),
    str(root / "packaging" / "enclave_builder.spec"),
], cwd=root, check=True)
