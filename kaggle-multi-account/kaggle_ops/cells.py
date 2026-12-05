"""Notebook cell snippets shared by generated kernels."""
from __future__ import annotations


def restore_dataset_cell(var_name: str, slug_expr: str) -> str:
    """Python source for a cell that finds a mounted dataset's directory.

    Since 2026-11-28 Kaggle mounts private datasets nested, as
    /kaggle/input/datasets/<owner>/<slug>/..., not flat /kaggle/input/<slug>. Searching by
    directory name at any depth (rglob) works for both layouts.

    ``slug_expr`` is a Python expression evaluating to the slug (e.g. ``"'my-data'"``).
    Binds ``var_name`` to the matching ``Path``.
    """
    return (
        "from pathlib import Path\n"
        "INPUT = Path('/kaggle/input')\n"
        "print('mounted under /kaggle/input:', sorted(p.name for p in INPUT.iterdir()))\n"
        f"_hits = [d for d in INPUT.rglob('*') if d.is_dir() and d.name == {slug_expr}]\n"
        f"assert _hits, f'dataset {{{slug_expr}}} not mounted'\n"
        f"{var_name} = _hits[0]\n"
    )
