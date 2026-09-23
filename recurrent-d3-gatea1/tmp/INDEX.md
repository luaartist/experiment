# `tmp/` INDEX — registry of scratch files

Append-only. Add a row **when you create the file** (see
[`README.md`](README.md) Rules 2 and 3). Never delete a row; a superseded file
keeps its row with status `superseded by <path>`.

Status values: `active` · `frozen` (run finished, never edit) ·
`superseded by <path>` · `dead-end` (kept for the record) · `historical`
(predates this policy, kept as-is).

## Loose files (predate or sit outside the layout)

| File | Version | Created (UTC) | Purpose | Status | Supersedes |
|---|---|---|---|---|---|
| `inspect_trial.py` | v1 | 2026-09-21 16:55 | Dump/read a trial ledger JSON from `brain_integration_trials/` for after-the-fact review | active | — |
| `test_causal_chain_sim.py` | v1 | 2026-09-21 16:19 | Simulated the causal O-chain (`prev_pre_obs_id` chaining) before spending GPU time; caught the stale-deliberation-observation link bug | active | — |
| `test_min_action_policy.py` | v1 | 2026-09-21 22:23 | 25 checks: `coerce_available_action`, `level_budget`, card/prompt contract, plus a real-engine rollout of a deliberately ACTION6-fixated policy through the legality gate (cd82 + ls20) | active | — |

## `logs/`

| File | Version | Created (UTC) | Purpose | Status | Supersedes |
|---|---|---|---|---|---|
| `deploy_server_v5.log` | v1 | 2026-09-22 03:08 | Server-deploy log from the v5 harness bootstrap (866 B). Purpose not logged at the time — retro-registered during the 2154Z audit from name/size/mtime | historical | — |
| `volsync_v5.log` | v1 | 2026-09-22 03:08 | Volume-sync log from the v5 harness bootstrap (1,333 B). Retro-registered during the 2154Z audit | historical | — |
| _(see the run log table below)_ | | | | | |

### Batch runs

| Log | Started (UTC) | Command | Games | Status |
|---|---|---|---|---|
| `logs/batch_v4_20260922_0243Z.log` | 2026-09-22 02:43 | `arc_batch_runner.py --agent qwen --steps-from-baseline --baseline-fraction 1.0 --gpu A100-80GB` | all 25, cheapest-first | running |

Known cosmetic quirk in the v4 log header: it prints
`25 games, 60 steps each`, where `60` is the `--steps` *floor*, not the actual
budget. The real per-game budgets are the `[<game>] budget: N actions` lines
(171…1843). Fixed after this run so the manifest hash stays truthful for the
code that actually executed.

## `tests/`

| File | Version | Created (UTC) | Purpose | Status | Supersedes |
|---|---|---|---|---|---|
| `poll_modal_logs_v1.sh` | v1 | 2026-09-22 03:07 | Shell helper that polls Modal run logs (1,717 B). Retro-registered during the 2154Z audit; it is a `.sh` helper, so the `.py` naming rule below does not apply to it | historical | — |

Future versioned test scripts go here as `<name>_v<N>.py`. The two v1
tests currently live at the `tmp/` root (they predate the subdirectory) and are
**not** to be moved, per Rule 0.

## `artifacts/`

Future dumps go here as `<name>_<UTCstamp>_v<N>.<ext>`.

| File | Version | Created (UTC) | Purpose | Status | Supersedes |
|---|---|---|---|---|---|
| `batch_v4_poll_v1.txt` | v1 | 2026-09-22 02:46 | Live poll log for `batch_v4` (timestamp, log size, Modal app state, container log tails). Appended to while the run is active | active | — |
| `grok_cli_probe_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | `grok-dev --help`, `grok --help`, `grok files --help`, `grok search --help` syntax capture. Binary at `~/.local/bin/grok-dev`; free/local ops are `files` (`list`, `info`, `delete`, `copy`, `move`), `search`, `write` — the rest (`chat`, `analyze`, `meta`, `code`, `fast`, `symbolic`) are API/money ops | frozen | — |
| `listing_probe_summary_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | Timing/format probe of `grok files --operation list` on `springboard` (324 ms, 117 lines) and `experiment` (269 ms); listing is top-level, non-recursive | frozen | — |
| `listing_springboard_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | Top-level inventory of `/workspace/springboard` — 13 dirs, 98 files (`modal_*.py` fleet, `runs/`, `evidence/`, `reference/`, `audit/`) | frozen | — |
| `listing_experiment_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | Top-level inventory of `/workspace/experiment` — 2 dirs (incl. `recurrent-d3-gatea1/`), 1 file | frozen | — |
| `listing_batch2_summary_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | rc/ms/bytes/lines summary for the four remaining requested roots | frozen | — |
| `listing_brain_integration_trials_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | Top-level inventory of `/workspace/brain_integration_trials` — 2 trial dirs (`20260921_025404_cd82_real_qwen`, `20260921_031201_cd82_qwen_adaptive`) | frozen | — |
| `listing_environment_files_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | Top-level inventory of `/workspace/environment_files` — single `cd82/` tree | frozen | — |
| `listing_vessel-production_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | Top-level inventory of `/workspace/vessel-production` — 40 dirs, 42 files; surfaces `Automata/`, `arc-agi-3-competition/`, `Prologue/` | frozen | — |
| `listing_epoch2-identity-and-spectral-provenance_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:47 | Top-level inventory of `/workspace/recovery/epoch2-identity-and-spectral-provenance` — 13 files (binding audit, inventory/classification, sync dry-runs) | frozen | — |
| `listing_deep_l2_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:49 | Second-level listings for 10 relevant subdirs: `vessel-production/{Automata,arc-agi-3-competition,Prologue}`, `experiment/recurrent-d3-gatea1`, `springboard/{evidence,reference,runs}`, `environment_files/cd82`, both `brain_integration_trials/*` dirs | frozen | — |
| `grok_local_ops_probe_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:49 | Verifies the free local ops end-to-end: `search` (5 hits with file + line + snippet), `files --operation info` (size/timestamps/read-only), `write` (file created, 20 chars) | frozen | — |
| `grok_write_probe_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:49 | Output of the `grok write` smoke test | frozen | — |
| `grok_write_probe2_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:49 | Double-write target used to determine `grok write` semantics (AAAA then BBBB) | frozen | — |
| `batch_verify_20260922_2149Z_v1.txt` | v1 | 2026-09-22 21:49 | Cross-check of the 14-file 21:47Z inventory batch against `INDEX.md` (unregistered=0, dangling=0) + `grok files --operation list` of `tmp/artifacts` (22 files). Note: its `paper_track totals` line printed `rows=0` from a backtick-escaping bug in the check script, not from a real regression — the correct count is 36 rows / 36 files | frozen | — |
| `grok_write_semantics_20260922_2147Z_v1.txt` | v1 | 2026-09-22 21:49 | `grok write --help` (options: `--path`, `--content`, `--append`) + verdict: **`grok write` OVERWRITES by default** (size stayed 4, `AAAA`→`BBBB`); use `--append` to add. Do not point it at existing `tmp/` files | frozen | — |
| `final_registry_check_20260922_2150Z_v1.txt` | v1 | 2026-09-22 21:50 | Corrected registry audit using substring matching (immune to backtick escaping): per-section row vs file counts, plus a scan for files under `tmp/artifacts` with no row | frozen | — |
| `search_probe_20260922_2151Z_v1.txt` | v1 | 2026-09-22 21:53 | Validates `grok search` as a free/local line-search: `gatea1` → 5 hits in the project root, `EPOCH2` → 3 hits in the epoch2 dir, `modal` → 3 hits; each result carries file + line number + snippet. Matching is literal substring (the spaced string `Gate A.1` returns nothing) | frozen | — |
| `registry_gap_scan_20260922_2154Z_v1.txt` | v1 | 2026-09-22 21:54 | Whole-`tmp/` registry audit: 70 files scanned, 9 with no row — narrowed the gap to the 5 pre-existing `geom_*.txt`, 2 `logs/*.log`, 1 `tests/*.sh`, and the two 21:5xZ probe files. Confirms local TZ = EDT (UTC−4) | frozen | — |
| `geom_cd82_v1.txt` | v1 | 2026-09-22 03:20 | ARC geometry dump for game `cd82` (3,879 B). Purpose was never logged — retro-registered during the 2154Z audit from name/mtime alone; treat contents as unverified | historical | — |
| `geom_cd82_v2.txt` | v1 | 2026-09-22 03:21 | ARC geometry dump for game `cd82` (8,094 B); purpose not logged — retro-registered during the 2154Z audit | historical | — |
| `geom_cd82_v3.txt` | v1 | 2026-09-22 03:22 | ARC geometry dump for game `cd82` (8,092 B); purpose not logged — retro-registered during the 2154Z audit | historical | — |
| `geom_ft09_v3.txt` | v1 | 2026-09-22 03:22 | ARC geometry dump for game `ft09` (7,449 B); purpose not logged — retro-registered during the 2154Z audit | historical | — |
| `geom_ls20_v3.txt` | v1 | 2026-09-22 03:22 | ARC geometry dump for game `ls20` (7,808 B); purpose not logged — retro-registered during the 2154Z audit | historical | — |
| `registry_gap_scan_20260922_2155Z_v1.txt` | v1 | 2026-09-22 21:55 | Post-fix gap scan over all 73 files under `tmp/`: only itself and `tests_section_dump` lacked rows at scan time (both rows added immediately after). Also dumps the `logs/` + `tests/` section headers to confirm both tables are well-formed | frozen | — |
| `tests_section_dump_20260922_2156Z_v1.txt` | v1 | 2026-09-22 21:56 | Dump of `INDEX.md` lines 36–48 used to diagnose the malformed `tests/` row (it contains pipes and backticks, hence being stored as a file rather than echoed) | frozen | — |

## `paper_track/`

Scratch for the ARC Prize 2026 **Paper Track** workstream (merging the automata /
NCA line with the ARC-AGI-3 v11 agent). Everything below was relocated out of the
host's system `/tmp` on 2026-09-22 21:33Z; `Created (UTC)` is the original write
time. See [`paper_track/README.md`](paper_track/README.md).

| File | Version | Created (UTC) | Purpose | Status | Supersedes |
|---|---|---|---|---|---|
| `paper_track/README.md` | v1 | 2026-09-22 21:33 | Subtree purpose, layout, refresh command, provenance | active | — |
| `paper_track/artifacts/move_20260922_2133Z_v1.log` | v1 | 2026-09-22 21:33 | `mv -v` transcript of the `/tmp` → project-`tmp/` relocation (26 files + the kernel dir) | frozen | — |
| `paper_track/artifacts/postmove_check_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:33 | First post-move verification; reports `MISSING /tmp/repo_top.txt.txt` — a bug in the loop's basename handling, not a real absence | frozen | — |
| `paper_track/artifacts/postmove_check_20260922_2133Z_v2.txt` | v2 | 2026-09-22 21:33 | Clean re-verification: `/tmp/*.txt` empty, 33 files in the subtree | frozen | supersedes v1's verdict |
| `paper_track/artifacts/pre_move_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:33 | Pre-move `/tmp` listing + UTC stamp for the versioned names; confirmed `tmp/paper_track/` did not exist | frozen | — |
| `paper_track/artifacts/verify1_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:33 | Intermediate move verification (artifact listing, `kaggle_pull` files, leftover check) | frozen | — |
| `paper_track/artifacts/scratch_inventory_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:32 | Inventory of `/tmp/*.txt` + `/tmp/kaggle_pull` with sizes, taken before the move | frozen | — |
| `paper_track/artifacts/kpull_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:28 | Transcript of `kaggle kernels pull poonszesen/arc-agi-3-interactive-testbed-200-games` (exit=0) | frozen | — |
| `paper_track/artifacts/env_check_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:31 | Local `arc_agi` import check, 25 `environment_files/` stems, `submission/` contents | frozen | — |
| `paper_track/artifacts/starter_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:30 | `scrap_yard/kaggle_starter/` tree, wheel set, `environment_files/` stems, per-dir sizes | frozen | — |
| `paper_track/artifacts/repo_top_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:31 | Top-level listing of `experiment/recurrent-d3-gatea1/` + `*nca*/*automata*/*paper*` dir search | frozen | — |
| `paper_track/artifacts/tmp_research_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:31 | `tmp/` and `research/` listings, `git status --short`, last 12 commits | frozen | — |
| `paper_track/artifacts/inspect_tmp_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:32 | `tmp/` tree, `.gitignore`, tracked-files check under `tmp/` | frozen | — |
| `paper_track/artifacts/snap1_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:14 | Session snapshot: `tmp/logs/` newest-first, `arc_beliefs*.py` listing, `scrap_yard/` entries | frozen | — |
| `paper_track/artifacts/snap2_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:14 | Early listing of `submission_paper_track/` (v11 notebook + arXiv-2506.15746v3) | frozen | — |
| `paper_track/artifacts/snap3_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:14 | Repo-wide `*automata*` search hits + `scrap_yard/kaggle_starter/` listing | frozen | — |
| `paper_track/artifacts/snapA_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:27 | Kaggle CLI check (2.2.4, user `rubiqwon`, ACCESS_TOKEN) + full `submission_paper_track/` tree | frozen | — |
| `paper_track/artifacts/snapB_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:27 | Latest batch logs: `batch_v5_20260922_contextfix.log` header + `batch_v4` tail with the vLLM 8192-token context-overflow traceback | frozen | — |
| `paper_track/artifacts/nb_head_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:28 | First 12 cells of `arc-agi-3-v11-agent-paper-track-public.ipynb` + kernel metadata | frozen | — |
| `paper_track/artifacts/nb_md_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:29 | Markdown-only extraction of the paper-track notebook (cell 0 title/rules, code-cell sizes) | frozen | — |
| `paper_track/artifacts/paper_nb_full_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:31 | Full text of paper-track notebook cells 0, 3, 4 (submission scaffolding) | frozen | — |
| `paper_track/artifacts/myagent_struct_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:30 | Structural dump of the embedded `my_agent.py` (KASIF HIBRIT v11): docstring + every class/def | frozen | — |
| `paper_track/artifacts/testbed_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:29 | Full cell dump of the pulled testbed kernel + its `kernel-metadata.json` | frozen | — |
| `paper_track/artifacts/tb_mid_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:30 | Testbed cells 1–12 (env-dir discovery, offline `Arcade` listing, offline run loop) | frozen | — |
| `paper_track/artifacts/tb_tail_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:31 | Testbed cells ~13–21 (custom-agent injection, competition rerun, dummy submission parquet) | frozen | — |
| `paper_track/artifacts/tex_head_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:28 | Head of `arXiv-2506.15746v3/nca_arc_paper.tex` (title/authors/abstract/intro/related work) + `00README.json` | frozen | — |
| `paper_track/artifacts/cline_probe1_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:11 | Earlier session probe output (predates the paper-track branch) | historical | — |
| `paper_track/artifacts/cline_probe2_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:12 | Earlier session probe output (predates the paper-track branch) | historical | — |
| `paper_track/artifacts/state_probe1_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:12 | Earlier session state probe (predates the paper-track branch) | historical | — |
| `paper_track/artifacts/state_probe2_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:12 | Earlier session state probe (predates the paper-track branch) | historical | — |
| `paper_track/artifacts/state_probe3_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:12 | Earlier session state probe (predates the paper-track branch) | historical | — |
| `paper_track/artifacts/state_probe4_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:12 | Earlier session state probe (predates the paper-track branch) | historical | — |
| `paper_track/artifacts/index_check_20260922_2134Z_v1.txt` | v1 | 2026-09-22 21:34 | Disk↔registry cross-check for `paper_track/`: no unregistered files except itself, no dangling rows, all pre-existing `INDEX.md` sections intact | frozen | — |
| `paper_track/artifacts/index_verify_20260922_2133Z_v1.txt` | v1 | 2026-09-22 21:34 | `sed` extract of `INDEX.md`'s `paper_track/` section used to check the registry against disk after the row-insertion slip | frozen | — |
| `paper_track/kaggle_pull/arc-agi-3-interactive-testbed-200-games/arc-agi-3-interactive-testbed-200-games.ipynb` | v1 | 2026-09-22 21:28 | Verbatim pulled testbed notebook (22 cells); upstream filename kept so `kernel-metadata.json` resolves | frozen | — |
| `paper_track/kaggle_pull/arc-agi-3-interactive-testbed-200-games/kernel-metadata.json` | v1 | 2026-09-22 21:28 | Kernel metadata: id 113524191, competition sources `arc-prize-2026-arc-agi-3` + `arc-prize-2026-paper-track` | frozen | — |

---

## Where results actually live (not here)

Scratch is not evidence. The authoritative outputs of a batch are elsewhere:

| Artifact | Path |
|---|---|
| Per-game trial ledgers, `submission.jsonl`, `aggregates.csv` | `brain_integration_trials/<stamp>_batch25/` |
| Batch manifest (git sha, model, gpu, seed, key-file hashes) | written alongside each batch by `modal_qwen_harness.main()` |
| Official RHAE scoring per game | `aggregates.csv` columns `rhae_score`, `rhae_max_possible`, `level_actions`, `level_exploration_floors`, `resets_used` |

`logs/` holds the human-readable stream (including deliberations and harness
overrides). `brain_integration_trials/` holds the machine-readable record. If
they disagree, the ledger wins — it is what got synced to the Modal volume.
