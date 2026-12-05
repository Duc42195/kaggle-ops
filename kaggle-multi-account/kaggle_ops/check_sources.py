#!/usr/bin/env python3
"""Catch missing local files before pushing a kernel.

The kernel only sees the files you embed. This scans every line (any indentation, so imports
inside functions count) of the given files for ``import x`` / ``from x import``, and reports any
module that matches a local ``x.py`` under --root which is not in the list.

    python -m kaggle_ops.check_sources train.py utils.py --root .

Static heuristic: misses dynamic imports; exit 0 means "no static gap found".
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+([\w.]+)")
SKIP = {"data", "docs", "node_modules", "__pycache__", "site-packages"}


def local_candidates(root: Path, module: str) -> list[Path]:
    top = module.split(".")[0]
    hits = root.rglob(f"{top}.py")
    return [p.resolve() for p in hits
            if not any(part.startswith(".") or part in SKIP for part in p.relative_to(root).parts)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--root", type=Path, default=Path("."))
    a = ap.parse_args()
    listed = {f.resolve() for f in a.files}
    used: dict[str, set[str]] = {}
    for f in a.files:
        for line in f.read_text().splitlines():
            m = IMPORT_RE.match(line)
            if m:
                used.setdefault(m.group(1).split(".")[0], set()).add(f.name)
    gaps = [(mod, c, by) for mod, by in sorted(used.items())
            for c in local_candidates(a.root, mod) if not any(x in listed for x in local_candidates(a.root, mod))]
    if not gaps:
        print(f"OK: {len(a.files)} files, no missing local module found.")
        return
    print("POSSIBLY MISSING FILES:")
    for mod, c, by in gaps:
        print(f"  '{mod}' -> {c} (imported by {', '.join(sorted(by))})")
    sys.exit(1)


if __name__ == "__main__":
    main()
