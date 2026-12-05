#!/usr/bin/env python3
"""Download a kernel's output via the REST API, bypassing `kaggle kernels output`.

WORKAROUND, not a fix. On 2026-12-03 `kaggle kernels output/status/list` (CLI 2.2.x, kagglesdk
0.1.38) returned 404 while the same account's auth worked against
``https://api.kaggle.com/v1/kernels/output``. Try the real CLI first; use this only if it fails.

Why curl and not requests: api.kaggle.com answered HTTP/2 requests but 404'd identical HTTP/1.1
ones, and curl negotiates HTTP/2 via ALPN. The presigned file URLs (a different CDN) drop
HTTP/2 streams on large files (curl exit 92), so those use --http1.1. Both are retried.

    python -m kaggle_ops.fetch_output --account acc1 --user me --slug my-job --out out/
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(os.environ.get("KAGGLE_ACCOUNTS_DIR", Path.home() / ".kaggle-accounts"))
API = "https://api.kaggle.com/v1/kernels/output"


def curl(url: str, params: dict | None = None, auth: tuple[str, str] | None = None,
         http1: bool = False, retries: int = 3) -> bytes:
    cmd = ["curl", "-sS", "-f"] + (["--http1.1"] if http1 else [])
    if auth:
        cmd += ["-u", f"{auth[0]}:{auth[1]}"]  # visible in `ps` on shared machines
    cmd.append(f"{url}?{urlencode(params)}" if params else url)
    for i in range(retries):
        try:
            return subprocess.run(cmd, check=True, capture_output=True).stdout
        except subprocess.CalledProcessError:
            if i == retries - 1:
                raise
    raise AssertionError("unreachable")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--account", required=True, help="account dir name under the accounts root")
    ap.add_argument("--user", required=True, help="Kaggle username owning the kernel")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--skip", action="append", default=["__pycache__/"],
                    help="skip file names containing this (repeatable)")
    a = ap.parse_args()

    c = json.loads((ROOT / a.account / "kaggle.json").read_text())
    auth = (c["username"], c["key"])
    a.out.mkdir(parents=True, exist_ok=True)

    files, log, token = [], "", None
    while True:
        params = {"user_name": a.user, "kernel_slug": a.slug, **({"page_token": token} if token else {})}
        d = json.loads(curl(API, params, auth))
        files += d.get("files", [])
        log = log or (d.get("log", "") if d.get("hasLog") else "")
        token = d.get("nextPageToken") if d.get("hasNextPageToken") else None
        if not token:
            break
    (a.out / f"{a.slug}.log").write_text(log)

    n = 0
    for f in files:
        name, url = f.get("fileName"), f.get("url")
        if not name or not url or any(s in name for s in a.skip):
            continue
        dest = (a.out / name).resolve()
        if a.out.resolve() not in dest.parents:  # never write outside --out
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(curl(url, http1=True))
        n += 1
    print(f"downloaded {n}/{len(files)} files + log -> {a.out}")


if __name__ == "__main__":
    main()
