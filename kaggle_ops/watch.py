#!/usr/bin/env python3
"""Watch a Kaggle kernel run and message a Claude Code session when it stops.

    python -m kaggle_ops.watch --account acc1 --kernel me/my-job --session <claude-session-id>

Loop: `kaggle kernels status` every --interval seconds, under the given account. While the
status is not terminal, keep polling. On COMPLETE, ERROR or CANCEL_ACKNOWLEDGED, send one
message to the Claude session with `claude -p --resume <id> "<message>"`, then exit.

How the message reaches Claude: the session transcript is a file on disk. `--resume <id> -p`
loads it, appends the message as a new user turn, runs one reply, and saves it. An interactive
terminal that is still open on that session does not show it live; the reply lands in the
transcript and the terminal sees it after it restarts or resumes.

Status parsing: the status regex is a guess at the CLI output format. Run `kaggle kernels status
<kernel>` once and confirm it matches before relying on it. Unknown output keeps polling.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("KAGGLE_ACCOUNTS_DIR", Path.home() / ".kaggle-accounts"))
TERMINAL = {"COMPLETE", "ERROR", "CANCEL_ACKNOWLEDGED"}
STATUS_RE = re.compile(r"\b(QUEUED|RUNNING|COMPLETE|ERROR|CANCEL_REQUESTED|CANCEL_ACKNOWLEDGED|NEW_SCRIPT)\b")


def kaggle_status(account: str, kernel: str) -> str | None:
    env = {**os.environ, "KAGGLE_CONFIG_DIR": str(ROOT / account)}
    r = subprocess.run(["kaggle", "kernels", "status", kernel], env=env, capture_output=True, text=True)
    text = r.stdout + r.stderr
    m = STATUS_RE.search(text)
    if r.returncode != 0 and not m:
        print(f"[watch] status call failed (rc={r.returncode}): {text.strip()[:200]}", file=sys.stderr)
    return m.group(1) if m else None


def notify(session: str, text: str) -> None:
    # argv list, no shell: the message text cannot inject shell syntax
    subprocess.run(["claude", "-p", "--resume", session, text], check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--account", required=True)
    ap.add_argument("--kernel", required=True, help="owner/slug")
    ap.add_argument("--session", required=True, help="Claude Code session id to message at the end")
    ap.add_argument("--interval", type=int, default=300, help="seconds between polls (default 300)")
    ap.add_argument("--max-hours", type=float, default=12.0, help="give up after this long (default 12)")
    a = ap.parse_args()

    deadline = time.monotonic() + a.max_hours * 3600
    last = None
    while time.monotonic() < deadline:
        status = kaggle_status(a.account, a.kernel)
        if status != last and status is not None:
            print(f"[watch] {a.kernel}: {status}", flush=True)
            last = status
        if status in TERMINAL:
            notify(a.session, f"Kaggle kernel {a.kernel} (account {a.account}) finished with status {status}. "
                              f"Fetch output with: kaggle kernels output {a.kernel} -p <dir>, "
                              f"or read the log on the kernel's web page.")
            return
        time.sleep(a.interval)
    notify(a.session, f"Stopped watching {a.kernel} (account {a.account}) after {a.max_hours} h; "
                      f"last status {last}. It may still be running.")
    sys.exit(2)


if __name__ == "__main__":
    main()
