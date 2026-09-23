# `tmp/` — project scratch space (append-only, versioned)

This directory is the project-local home for work-in-progress files: batch
logs, one-off scripts, dumps, probe outputs, experiment notes. It exists so
those files live **inside the repo** instead of the host's system `/tmp`.

## Rule 0 — never delete anything here

Do not `rm` files in this directory, and do not clean it out "to tidy up".
This is not a cache. The whole point is that a file you wrote six weeks ago is
still here when you need to explain a number.

**Why this rule exists.** A 25-game Qwen batch (`batch_run3`) was launched with
its log written to `/tmp/batch_run3.log`. Days later the log was gone: `/tmp`
is ephemeral on this host. The run's results were unrecoverable — the container
work had been paid for, and nothing remained to inspect. That is the failure
mode this directory prevents.

## Rule 1 — never overwrite; version instead

When a file needs to change, **bump its version and add a new file**. The old
version stays exactly as it was, because it documents what was true at the time.

```
tmp/tests/test_min_action_policy_v1.py     # keep
tmp/tests/test_min_action_policy_v2.py     # keep -- v1 stays on disk
```

Naming conventions:

| Kind of file | Pattern | Example |
|---|---|---|
| Script / test / notebook | `<name>_v<N>.<ext>` | `diag_frames_v1.py` |
| Log / run output | `<purpose>_<UTCstamp>.log` | `batch_v4_20260921_2245Z.log` |
| Data dump / artifact | `<name>_<UTCstamp>_v<N>.<ext>` | `ar25_frames_20260921_2208Z_v1.json` |

The timestamp is `YYYYMMDD_HHMMZ` (UTC). A new file always means a new entry in
[`INDEX.md`](INDEX.md) — see below.

*Exception:* a file you are still actively writing to (e.g. the log of the run
currently in progress) may be appended to in place. Once the run finishes,
treat it as frozen and never edit it again.

## Rule 2 — register every file in `INDEX.md`

`INDEX.md` is the registry: path, version, what it was for, its status, and
which version it supersedes. If a file is not in the index, a future reader
cannot tell whether it is current, stale, or a dead end. Add the row **when you
create the file**, not later.

## Rule 3 — know what does *not* belong here

| Belongs in `tmp/` | Belongs elsewhere |
|---|---|
| Scratch scripts, probes, one-off diagnostics | Anything imported by shipped code (`arc_*.py`, `modal_*.py` at the repo root) |
| Run logs, stdout captures | Final trial artifacts → `brain_integration_trials/` |
| Exploratory data dumps | Reproducible evidence for a published claim → `brain_integration_trials/` or `trials/` |
| Notes, dead ends, "what I tried" | Secrets, API keys, tokens → nowhere on disk; use Modal Secrets |
| — | Model weights, big binaries → volumes (`hf_cache`, `arc-project-code`) |

Code that other code depends on is not scratch. If a file in `tmp/` starts being
imported by `modal_qwen_harness.py` or `arc_batch_runner.py`, promote it to the
repo root and explain the move in `INDEX.md`.

## Rule 4 — secrets never go here

This tree is synced to the `arc-project-code` Modal volume (`arc_code_volume.py`
has a denylist, but do not rely on it). A persistent volume is not a secret
boundary: credentials belong in Modal Secrets, not in files.

## Layout

```
tmp/
├── README.md      # this policy (tracked in git)
├── INDEX.md       # the registry (tracked in git)
├── logs/          # run + batch logs, timestamps in the name
├── tests/         # versioned probes and test scripts
├── artifacts/     # dumps, JSON, parquet, small outputs
└── *.py           # loose files predating this policy -- see INDEX.md
```

`tmp/*` is ignored by git **by design** (scratch is not a deliverable). Only
`README.md` and `INDEX.md` are un-ignored, via the negation rules in
`.gitignore`, so that the conventions themselves stay under version control.

## Before you write a file, ask

1. Is this scratch, or is it evidence? Evidence goes to `brain_integration_trials/`.
2. Does a file with this name already exist? If yes, **bump the version** — do
   not overwrite.
3. Did I add its row to `INDEX.md`?
4. Would I be sad if this vanished tomorrow? If yes, it is in the right place.
