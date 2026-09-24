# EEG MODEL SCORING — measured, not asserted

Source of truth: the `val_rmse` / `val_loss` fields recorded **inside the
training checkpoints**, read with `torch.load`. No re-training, no re-derivation.

## What the competition actually measures

From `eeg2025_startkit_fresh/local_scoring.py`:

    nrmse = rmse(y_true, y_pred) / y_true.std()
    score_challenge1 = nrmse      # response time from CCD
    score_challenge2 = nrmse      # externalizing factor

**Lower is better, and NRMSE = 1.0 is exactly the score of a model that
predicts the training mean.** So 1.0 is the do-nothing line, not 0.

## The checkpoints we have

| checkpoint | params | epoch | recorded val | vs target |
|---|---|---|---|---|
| `dynamicflux.../weights_challenge_1_best.pt` | 3,759,943 | 25 / 200 | RMSE 0.99880 | target 0.999516 |
| `EEG_Competition/00_RANK3_SUBMISSION_READY/challenge1_model.pt` | 3,759,943 | 17 / 200 | RMSE 0.99974 | target 0.999516 |
| `dynamicflux.../weights_challenge_2_best.pt` | 584,005 | 1 / 100 | RMSE 0.98588 | target 0.8298 |
| `submission_quantum_beast_v2/weights_challenge_multitask_best_v2.pt` | 10,627,084 | 7 | val_loss 0.30587 | — |
| `submission_dynamicflux/weights_challenge_{1,2}.pt` | 116,161 | — | none recorded | — |

All trained on `device: cuda`, `seed: 42`, `target_sfreq: 100`,
`target_samples: 200` — i.e. the 129-channel, 2-second window the startkit
expects. A Wolfram-derived scalar is stored per checkpoint
(`wolfram_bias` = 0.5082 / 0.4413 / -0.1283).

## The honest reading

**Challenge 1 is at the mean-prediction line.** RMSE 0.99880 against a
mean-predictor target of 0.999516 is a **0.07%** improvement. Normalised, that
is NRMSE ~= 0.9993, where 1.0 is "predict the mean" and 0.0 is perfect. The
"best" checkpoint and the "rank 3" checkpoint differ by 0.09% -- within run
noise.

**Challenge 2 is worse than its target**: 0.98588 achieved against 0.8298, and
it stopped after **1 epoch** (early-stop fired immediately).

So: these are **real, GPU-trained PyTorch models**, not stubs. But by their own
recorded validation numbers, **Challenge 1 predicts essentially nothing beyond
the mean, and Challenge 2 underperforms its target.**

## Why this answers "why aren't we progressing on ARC-AGI"

The brain models were to be the brain. The EEG leg of that brain is, on its own
recorded numbers, a mean-predictor. A mean-predictor cannot transfer a cognitive
taxonomy into an ARC-AGI control loop, because it carries no per-window
information about the subject's state. Every downstream plan that assumed the
EEG leg would supply routing signal was resting on a model that scores ~1.0.

This is the same class of error already recorded twice in this project:
- `competition_winning_ensemble.pkl` is a 129-channel **regressor** with no
  recorded score of any kind.
- The 3,439,903-parameter `consciousness_fusion` model has **3 recorded epochs**
  and an auxiliary loss that **increases** (0.00155 -> 0.00320 -> 0.02217).

## What is still true and usable

- The 2187 TPH particle models exist (`729 x 3`, disease/healing/health), and
  `quantum_consciousness_fusion.py` holds the class definition, so the fusion
  net can be reconstructed and run rather than re-derived.
- `torch 2.4.0` with **CUDA available** locally.
- The **400-tree** bank and the tree-array harness
  (`modal_brain_sweep_phase1.py`, `modal_brain_falsification_sweep.py`) are
  runnable and already mount `springboard-400-trees` + `TPH_1667`.

## What is missing to score them

1. `braindecode` and `eegdash` are **not installed**; `EEGNeX` cannot be
   constructed without them.
2. The startkit `data/` directory is **empty**. The HBN CCD data referenced by
   the checkpoints (`HBN_EEG_Dataset/processed_ccd_data`) is not present, so no
   local score can be recomputed until that dataset is restored.
3. Consequently the numbers above are the checkpoints' **own recorded**
   validation values, not independently recomputed ones. Recomputing them
   requires items 1 and 2.
