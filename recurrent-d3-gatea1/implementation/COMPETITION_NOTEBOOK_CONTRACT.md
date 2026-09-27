# Competition Notebook Contract (ARC Prize 2026)

Status: **verified against ground truth on 2026-09-25.** The Modal runner itself
remains TODO; this file records how the shipped notebook must run so that
Modal-developed code needs only minor changes.

## Ground truth used

- Official Kaggle sample notebook:
  `/home/ai-conceptions/Downloads/arc3-sample-submission-random-agent.ipynb`
  (4 cells; executed 2026-03-24 by Kaggle; `isInternetEnabled: false`,
  `accelerator: none`, competition dataSource id 133468).
- Official starter kit: `github.com/arcprize/ARC-AGI-3-Kaggle-Starter`
  (documented at `docs.arcprize.org/arc-prize-2026`).
- Competition rules: `arcprize.org/competitions/2026/arc-agi-2` and
  `arcprize.org/competitions/2026/arc-agi-3`.
- Local rehearsal assets: `kaggle_arc_agi3/arc_agi_3_wheels/`
  (local wheel set: `arc_agi-0.9.8`, `arcengine-0.9.3`, `numpy-2.4.4`),
  `kaggle_arc_agi3/environment_files/` (25 cached games),
  `kaggle_arc_agi3/ARC-AGI-3-Agents/`, `arc_agi`/`arcengine` importable under
  Python 3.12.

## Track matrix

| | ARC-AGI-2 (static grids) | ARC-AGI-3 (interactive agents) |
|---|---|---|
| Submission vehicle | Kaggle notebook | Kaggle notebook (auto-generated from one agent file) |
| Internet at evaluation | none | none |
| Artifact | `submission.json` | `submission.parquet` written by the gateway during rerun |
| Schema | `{task_id: [{"attempt_1": grid, "attempt_2": grid}, ...]}` — exactly 2 attempts per test input | columns `row_id, game_id, end_of_game, score` |
| Local scorer | exact-grid match of either attempt (0/1 per task) | RHAE: per-level `(human_actions / ai_actions) ** 2`, capped at 1.15, level-weighted |

## ARC-AGI-3 execution model (from the sample notebook)

1. Cell 1 installs offline wheels:
   `pip install --no-index --find-links /kaggle/input/competitions/arc-prize-2026-arc-agi-3/arc_agi_3_wheels arc-agi python-dotenv`.
2. Cell 2 writes the one editable file (agent source) with `%%writefile`.
   The starter kit writes it to `/tmp` so it cannot be mistaken for the
   submission file in the "Submit to Competition" dropdown.
3. Cell 3 runs only when `KAGGLE_IS_COMPETITION_RERUN` is set: it waits for the
   local `gateway` sidecar (`http://gateway:8001/api/games`), copies
   `ARC-AGI-3-Agents` from the competition dataset into `/kaggle/working`,
   drops the agent in as `agents/templates/my_agent.py`, overwrites
   `agents/__init__.py` with a slim registry, writes `.env`
   (`HOST=gateway`, `PORT=8001`, `ARC_API_KEY=test-key-123`,
   `OPERATION_MODE=online`, `RECORDINGS_DIR=/kaggle/working/server_recording`),
   and runs `python main.py --agent myagent`.
4. Cell 4 runs only when *not* in rerun mode: writes a dummy
   `submission.parquet` (`row_id, game_id, end_of_game, score`) so the
   Save & Run All commit succeeds. The real parquet is produced by the gateway
   during the competition rerun.

Notes:

- "online" in `.env` means REST against the **local sidecar**, never the
  internet. All accelerated Kaggle sessions have internet disabled.
- Accelerators: `cpu` / `t4` (default) / `p100` / `rtx6000`
  (RTX 6000 is ARC-AGI-3-exclusive and burns GPU quota).
- `MAX_ACTIONS` is a scoring parameter (RHAE efficiency), not just a safety
  valve. The base `Agent` default is 80; the sample notebook uses `inf`.
- The agent contract is `class MyAgent(Agent)` with
  `is_done(frames, latest_frame) -> bool` and
  `choose_action(frames, latest_frame) -> GameAction`, plus `RESET` on
  `NOT_PLAYED`/`GAME_OVER`, `ACTION6` coordinates in `0..63`, and a
  `reasoning` field for replays.

## ARC-AGI-2 execution model

- Kaggle notebook submission, no internet, open source required for prizes.
- Exactly 2 outputs per test input; either attempt matching ground truth
  exactly scores the task; final score is the average across tasks.
- A real-world exporter reference (`confluence-labs/arc-agi-2/submission.py`)
  votes the top-2 grids by frequency and writes `submission.json`.

## Rules for Modal-developed code ("minor changes" checklist)

1. Modal is a development platform only. The shipped path must import nothing
   from `modal` and must touch no network.
2. Inputs come from `/kaggle/input` (competition dataset: wheels, framework,
   attached datasets); outputs go to `/kaggle/working`; scratch to `/tmp`.
3. Anything expensive (reservoir calibration, ranker training) must be
   precomputed and attached as a versioned Kaggle dataset. Reruns must not
   download anything.
4. Python 3.12; numpy code must run on Kaggle's image (2.0.2 observed) even if
   developed against another version.
5. Deterministic seeds derived from `game_id`; no wall-clock dependence in the
   shipped policy.
6. Heavy framework templates (langgraph / langchain / smolagents) are bypassed
   via the slim `agents/__init__.py` registry; ship only what the agent needs.
7. No fabricated outputs: an unsolved prediction is a logged fallback, never a
   silent random grid presented as a result.

## Deviations to fix before submission

- `arc_kaggle_test.py` writes `submission.jsonl` with `{task_id, test_output}`
  — matches neither track — and points at a data path that does not exist.
  Marked stale; excluded from the submission path.
- `arc_reservoir_agent.py` needs the `MyAgent(Agent)` wrapper and must drop
  absolute paths (`ENV_DIR`, the `vessel-repo` `sys.path` insert,
  `TRIALS_DIR`).
- `PLAN_MODAL_NOTEBOOK.md` (Qwen routed to a Modal GPU) cannot run during the
  rerun; migrate to local weights on a Kaggle GPU or precomputed artifacts.

## Open items

- Phase 1: single-file agent wrapper exporting `MyAgent` (pending lane choice:
  A3 game agent first, or A2 static exporter first).
- Phase 2: notebook generator mirroring the official 4-cell sample.
- Phase 3: offline local rehearsal in a network-disabled shell against the
  cached games and wheels.
