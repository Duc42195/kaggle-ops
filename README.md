# Kaggle ops

Run the official `kaggle` CLI under several Kaggle accounts, plus a few small helpers for pushing
code to Kaggle kernels. [Tiếng Việt](README.vi.md)

- `bin/kg`: picks the account for one command (about 30 lines of bash).
- `kaggle_ops/build_notebook.py`: turns local files into a kernel (`.ipynb` + `kernel-metadata.json`).
- `kaggle_ops/check_sources.py`: finds local modules you forgot to embed, before you spend GPU time.
- `kaggle_ops/fetch_output.py`: downloads kernel output through the REST API when `kernels output` is broken.
- `kaggle_ops/watch.py`: polls a kernel's status and messages a Claude Code session when it finishes.
- `kaggle_ops/cells.py`: notebook cell that locates a mounted dataset (Kaggle changed the mount path once).

Requires Python 3.9+, `pip install kaggle`, and `curl` (only for `fetch_output.py`).

## 1. One legacy API token per account

1. Log in to kaggle.com as the account. Open **Settings → API** and click **Create Legacy API Token**.
   Your browser downloads `kaggle.json`, which contains `{"username": "...", "key": "..."}`.
2. Put it in its own directory, named however you like:
   ```bash
   mkdir -p ~/.kaggle-accounts/acc1
   mv ~/Downloads/kaggle.json ~/.kaggle-accounts/acc1/
   chmod 600 ~/.kaggle-accounts/acc1/kaggle.json
   ```
3. Repeat for each account (`acc2`, `acc3`, ...), then check:
   ```bash
   bin/kg --list                  # account name -> Kaggle username (the key is never printed)
   bin/kg acc1 config view
   ```

**Why this works.** The `kaggle` CLI looks for `kaggle.json` in the directory named by the
environment variable `KAGGLE_CONFIG_DIR` (default `~/.kaggle`). `kg acc1 ...` sets that variable to
`~/.kaggle-accounts/acc1` for that single process and runs `kaggle ...`. Nothing is written to
`~/.kaggle`, and two accounts running at the same time never share a credential file.

**Why a legacy token, not OAuth.** The OAuth login stores its token in `~/.kaggle/credentials.json`,
a path the CLI hard-codes (checked in the installed package source, 2026-12). It cannot be redirected
per command, so it supports one account only. The legacy `kaggle.json` path can.

Never commit `kaggle.json`; the `.gitignore` here already excludes it. Set `KAGGLE_ACCOUNTS_DIR` to
use a root other than `~/.kaggle-accounts`.

## 2. Using it with the kaggle CLI

```bash
bin/kg acc1 kernels status me/my-job        # any kaggle command: kg <account> <args>
bin/kg --all quota                          # same command on every account (if your CLI has `quota`)
```

Typical loop (see `examples/hello`):

```bash
python -m kaggle_ops.check_sources examples/hello/train.py            # nothing missing?
python -m kaggle_ops.build_notebook --user <acc1-username> --slug hello-job \
    --files examples/hello/train.py --run "python train.py" --gpu --out build/hello-job
bin/kg acc1 kernels push -p build/hello-job
bin/kg acc1 kernels status <acc1-username>/hello-job                  # wait for COMPLETE
bin/kg acc1 kernels output <acc1-username>/hello-job -p out/
```

Other commands you will use: `datasets create -p DIR -r zip`, `datasets version -p DIR -m "msg" -r zip`,
`datasets status OWNER/SLUG`, `kernels output OWNER/SLUG/<version>` (older version).

The builder embeds each file with `%%writefile`, because a kernel has no internet and no git. Files
are written flat by basename. It sets `enable_internet: false`, a private kernel, and a T4 when `--gpu`.

### Watching a run and notifying Claude Code

```bash
python -m kaggle_ops.watch --account acc1 --kernel <user>/hello-job --session <claude-session-id>
```

It polls `kaggle kernels status` (default every 5 min) and, on COMPLETE / ERROR / CANCEL_ACKNOWLEDGED,
runs `claude -p --resume <session-id> "<message>"`. That appends the message to the session on disk.
An interactive terminal already open on that session does not show it live. Find the session id with
`claude --resume` or in `~/.claude/projects/`. The status regex is unverified against real CLI output;
run `kaggle kernels status` once and check it first.

## 3. Kaggle limits and environment (observed, 2025-11 to 2026-12; Kaggle can change them)

**GPU quota**
- About 30 GPU-hours per week per account; it reset at 00:00 UTC in our measurements. Read it with `kaggle quota`.
- A kernel is charged by wall-clock time once, not per GPU. Measured 2026-11-18: a 15.9k s job on a
  dual-T4 kernel cost 4.6 h. Two jobs sharing one kernel (one per GPU) are charged once, so pair jobs of similar length.
- A session is cancelled after about 11 h (`CANCEL_ACKNOWLEDGED`) regardless of your script.
  Checkpoint and resume across sessions.

**Disk, network, mounts**
- `/kaggle/working` has about 20 GB. Do not `copytree` a large output directory inside the kernel (it doubles disk use); `shutil.move` it.
- No internet by default. Anything not in your files must come from a mounted dataset; Kaggle does not
  host every dataset in the format a library expects.
- Since 2026-11-28 private datasets mount nested: `/kaggle/input/datasets/<owner>/<slug>/`, not
  `/kaggle/input/<slug>`. Two independent kernels failed the same day with "dataset not mounted".
  Find the directory by name at any depth (`kaggle_ops/cells.py`).
- Kaggle unpacks uploaded archives. If a dataset has exactly one subfolder, the folder is flattened
  and its name is lost; with two or more, names are kept.
- Kaggle refuses an empty dataset: add at least one placeholder file per folder you need.
- A kernel cannot read an earlier session's output through `kernel_sources`. To resume, upload checkpoints as a dataset and mount it.

**CLI behaviour**
- `kernels output` downloads at most 200 files per call. Use `--file-pattern` to fetch in slices.
- Logs and output are not available through the CLI while the kernel is `RUNNING`. Use the web Logs panel.
- `kernels push` does not stop a version that is already running; two versions then run in parallel and compete for the GPU.
- There is no `kernels stop`. `kernels delete OWNER/SLUG -y` stops it immediately but deletes the kernel and its version history. The web Stop button keeps the kernel.
- Kernel and dataset slugs share one namespace per owner in practice: pushing a kernel whose `id`
  slug equals a dataset slug returned `409 Conflict`. Give kernels a suffix (`-cloak`, `-run`).
- `datasets create -r zip` builds its zip in Python's temp directory (`/tmp`). A multi-GB dataset can
  fill a small tmpfs and kill the upload; set `TMPDIR` to a real disk for that command.
- On 2026-12-03, CLI 2.2.x (kagglesdk 0.1.38) got 404 on `kernels output/status/list` while the REST
  endpoint worked. `kaggle_ops/fetch_output.py` is a workaround; check whether the CLI is fixed first.

## Responsible use

Use accounts that belong to you, each created and logged in by a person. Kaggle's Terms of Use
govern account and quota rules; read them before spreading one workload across accounts, and do not
use this to evade limits the terms forbid. This project is not affiliated with Kaggle.

## License

MIT
