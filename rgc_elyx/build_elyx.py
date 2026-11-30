#!/usr/bin/env python3
"""Build script for ROFL giga quote (.elyx plugin archive)."""

import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_PATH = ROOT.parent / "plugins" / "ROFLquotecreate.elyx"
INCLUDE_ROOT_FILES = ("refmap.yml", "metainfo.yml", "main.py")


def build_elyx(out_path: Path = OUT_PATH) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    added = []
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in INCLUDE_ROOT_FILES:
            fp = ROOT / rel
            if not fp.is_file():
                raise FileNotFoundError(f"Missing required Elyx root file: {fp}")
            zf.write(fp, arcname=rel)
            added.append(rel)
        src_dir = ROOT / "src"
        for py in sorted(src_dir.rglob("*.py")):
            if "__pycache__" in py.parts:
                continue
            arc = py.relative_to(ROOT).as_posix()
            zf.write(py, arcname=arc)
            added.append(arc)
    print(f"Built {out_path} ({out_path.stat().st_size:,} bytes, {len(added)} files)")
    return out_path


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_PATH
    build_elyx(target)
