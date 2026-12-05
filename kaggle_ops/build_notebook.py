#!/usr/bin/env python3
"""Build a Kaggle kernel (notebook + kernel-metadata.json) from local files.

A Kaggle kernel has no internet and no git, so every source file is embedded with
``%%writefile`` and then run by a final cell.

    python -m kaggle_ops.build_notebook --user me --slug my-job \\
        --files examples/hello/train.py --run "python train.py" --gpu --out build/my-job
    bin/kg acc1 kernels push -p build/my-job
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def cell(kind: str, text: str) -> dict:
    c = {"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True)}
    if kind == "code":
        c.update(execution_count=None, outputs=[])
    return c


def build(user: str, slug: str, files: list[Path], run: str, datasets: list[str],
          gpu: bool, out: Path) -> None:
    cells = [cell("code", f"%%writefile {f.name}\n{f.read_text()}") for f in files]
    cells.append(cell("code", f"!{run}"))
    nb = {"cells": cells, "nbformat": 4, "nbformat_minor": 4,
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}}
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{slug}.ipynb").write_text(json.dumps(nb))
    meta = {"id": f"{user}/{slug}", "title": slug.replace("-", " ").title(),
            "code_file": f"{slug}.ipynb", "language": "python", "kernel_type": "notebook",
            "is_private": True, "enable_gpu": gpu, "enable_tpu": False, "enable_internet": False,
            "keywords": [], "dataset_sources": datasets, "kernel_sources": [],
            "competition_sources": [], "model_sources": []}
    if gpu:
        meta["machine_shape"] = "NvidiaTeslaT4"
    (out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--user", required=True, help="Kaggle username of the account that will push")
    p.add_argument("--slug", required=True, help="kernel slug (must differ from any dataset slug: 409 otherwise)")
    p.add_argument("--files", nargs="+", type=Path, required=True, help="source files to embed (flat, by basename)")
    p.add_argument("--run", required=True, help="shell command run in the kernel, e.g. 'python train.py'")
    p.add_argument("--datasets", nargs="*", default=[], help="datasets to mount, owner/slug")
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    names = [f.name for f in a.files]
    if len(set(names)) != len(names):
        p.error("--files basenames must be unique (they are written flat into the kernel)")
    build(a.user, a.slug, a.files, a.run, a.datasets, a.gpu, a.out)
    print(f"wrote {a.out}/{a.slug}.ipynb and kernel-metadata.json")


if __name__ == "__main__":
    main()
