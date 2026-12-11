#!/usr/bin/env python3
"""Build the release zip for Session Based Regions.

    python3 -I package_mod.py --version 0.1.0-beta.1

Reads the emitted mod in Mod/, stamps the release version into a copy of
modinfo.json, drops in the banner, and writes the zip to dist/. The emitted
Mod/ tree is not modified, so a later `emit.py` run cannot lose anything.

Layout in the zip (the convention every published Anno mod uses):

    Session Based Regions/modinfo.json
    Session Based Regions/banner.png            (root, beside modinfo.json)
    Session Based Regions/data/...
    Session Based Regions/[Component] Streets Unified/...

The banner ships inside the mod as data/panther/banner.png.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
MOD = PROJECT / "Mod"
DIST = PROJECT / "dist"
BANNER = Path("/mnt/F/Anno-Modding/Assets/Source/Banners/SessionBasedRegionsBanner.png")
PACKAGE_NAME = "Session Based Regions"
COMPONENT = "[Component] Streets Unified"
SKIP = {".git", "__pycache__", ".modcache"}
MOD_ID = "session_based_regions"


def _ignore(_dir, names):
    return [n for n in names if n in SKIP or n.endswith(".tmp")]


def check_zip(out: Path) -> None:
    """Fail loudly if the finished zip lacks the root banner or the component."""
    with zipfile.ZipFile(out) as zf:
        names = set(zf.namelist())
    need = [
        f"{PACKAGE_NAME}/modinfo.json",
        f"{PACKAGE_NAME}/banner.png",
        f"{PACKAGE_NAME}/{COMPONENT}/modinfo.json",
    ]
    missing = [n for n in need if n not in names]
    if missing:
        sys.exit(f"RELEASE ZIP INVALID, missing from {out}: {', '.join(missing)}")


def build(version: str, banner: Path, keep_mod_version: bool, out: Path | None = None) -> Path:
    if not (MOD / "modinfo.json").is_file():
        sys.exit(f"no emitted mod at {MOD}; run emit.py first")

    staging = DIST / "_staging" / PACKAGE_NAME
    if staging.parent.exists():
        shutil.rmtree(staging.parent)
    staging.mkdir(parents=True)

    shutil.copytree(MOD / "data", staging / "data", ignore=_ignore)
    shutil.copytree(MOD / COMPONENT, staging / COMPONENT, ignore=_ignore)
    manifest = json.loads((MOD / "modinfo.json").read_text(encoding="utf-8"))
    if not keep_mod_version:
        manifest["Version"] = version
    (staging / "modinfo.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    if banner.is_file():
        target = staging / "data" / "panther" / "banner.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            from PIL import Image

            image = Image.open(banner).convert("RGB")
            image.thumbnail((1600, 1600))
            image.save(target, "PNG", optimize=True)
        except ImportError:
            shutil.copy2(banner, target)
    else:
        print(f"warning: no banner at {banner}; packaged without one", file=sys.stderr)

    staged_banner = staging / "data" / "panther" / "banner.png"
    if staged_banner.is_file():
        # banner.png must sit in the zip root beside modinfo.json
        shutil.copyfile(staged_banner, staging / "banner.png")

    if out is None:
        DIST.mkdir(parents=True, exist_ok=True)
        out = DIST / f"{MOD_ID}-{version}.zip"
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(staging.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(staging.parent).as_posix())
    shutil.rmtree(DIST / "_staging")
    check_zip(out)
    return out


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--version", default="0.1.0-beta.1")
    p.add_argument("--banner", default=str(BANNER))
    p.add_argument(
        "--keep-mod-version",
        action="store_true",
        help="leave modinfo.json's Version at the emitted value",
    )
    p.add_argument("--out", default=None, help="output zip path (default dist/<mod_id>-<version>.zip)")
    args = p.parse_args(argv)
    out = build(
        args.version, Path(args.banner), args.keep_mod_version,
        Path(args.out) if args.out else None,
    )
    print(out)
    print(f"{out.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
