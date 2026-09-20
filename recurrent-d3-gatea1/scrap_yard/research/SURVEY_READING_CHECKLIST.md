# Survey Reading Checklist — lablab-ai-web-data-unlocked-competition
Date: 2026-09-20 · Built from a full tree inventory. Purpose: a single read-order
plan for the research nested here, per the model-line checklist item 11.9.2.

## Priority 1 — Entry points (read first)
- [ ] `../eeg_jepa_submission/paper/bineuro_audio_jepa_paper.tex` — the JEPA
  paper: audio JEPA (never trained with a generation objective) whose MelDecoder
  produces coherent mel-spectrograms invertible to audio via Griffin-Lim, plus a
  129-channel EEG equalizer bridge mapping brainwave bands into latent
  speech-dimension outputs (rhythm, prosody, emotion). Compiled PDF sits beside it.
- [ ] `survey/audio_jepa_probe/PROBING.md` — sandbox rules for the sanitized
  inference-only bundle (`bineuroclaw-audio-jepa-clean`); pipeline:
  waveform -> log-mel -> MelProjector -> TPH speech layers 3/4 -> acoustic
  tokens -> MelDecoder -> predicted mel. Checkpoint SHA-256 recorded there.
- [ ] `survey/reports/initial_survey_summary.txt` — the map of the whole survey:
  pulled VM history (27,998-line Deep_History.md, chunked 000-027, SHA-256
  d100bdc9...), high-signal chunks listed (007 TPH EEG sonification / Poisson
  chunking / DynamicFlux; 010 DynoFlux architecture; 012-014 TPH weights,
  LibriSpeech bridge, spatial_3tph stage-1 training curve 0.9557 -> 0.2640).

## Priority 2 — Reports (focused extractions, cheap to read)
- [ ] `survey/reports/chunk_manifest.tsv` + `topic_counts_by_chunk.tsv` + `key_hits.tsv`
  (4,401 key hits) — navigation index over the 28 chunks.
- [ ] `survey/reports/tph_202_lineage_hits.txt` + `tph_202_lineage_summary.txt` —
  TPH lineage tracking.
- [ ] `survey/reports/dynamicflux_eeg_context.txt` — DynamicFlux EEG context.
- [ ] `survey/reports/synth_vs_training_comparison.txt` — synthetic vs training
  comparison (pairs with mailbox MSG_003).
- [ ] `survey/reports/training_metric_context.txt` + `audio_harness_context.txt` +
  `vm_wolfram_audio_visual_analysis_summary.txt` + `k8s_mailbox_context.txt`.

## Priority 3 — Mailbox drafts (cross-machine lineage messages)
- [ ] `survey/mailbox_drafts/MSG_002_FROM_LAPTOP_audio_state.md`
- [ ] `survey/mailbox_drafts/MSG_003_FROM_LAPTOP_synth_vs_training_comparison.md`
- [ ] `survey/mailbox_drafts/MSG_004_FROM_LAPTOP_202_clone_lineage_correction.md`

## Priority 4 — Probes & scripts (runnable)
- [ ] `survey/audio_jepa_probe/long_audio_probe.py` + `tph_throws.py` +
  `vocode_mel_preview.py` + `checkpoint_clean.pt` (hash in PROBING.md).
- [ ] `survey/raw_audio_handover/toy_full_model_harness.py`.
- [ ] `survey/scripts/export_clean_audio_jepa_release.py` — the sanitized release
  exporter; read before touching the clean bundle.
- [ ] `survey/scripts/wolfram_audio_visual_analysis.wl` +
  `wolfram_audio_stacked_overlays.wl`.

## Priority 5 — Wolfram Components Handover (2026-01-09 consultation)
- [ ] `Wolfram_Components_Handover/session_design_2026-01-09_020130.md` — read
  first in this folder; the consultation session design.
- [ ] `llm_audio_assistant.wl` + `5d_sound_numerical.wl` — audio components.
- [ ] `microphone_cli.py` + generated variants + `voice_chat_mode.py` — mic stack.
- [ ] `biofilter_encryption.py` — AES-256-GCM local-key encryption ("Biofilter");
  basis for the deferred 11.9.3 local hash-locker design. Read for the key/file
  format, not to deploy.
- [ ] `locked_demo_generator.py` — kiosk-lockdown generator (time-limited,
  controls-hidden demo builds).
- [ ] `dali crosstrucutring-original.nb` — original Wolfram notebook (large).
- [ ] Consultation transcripts: `consultation_consent_*`, `consultation_terminal_*`.

## Priority 6 — Chunks (the sealed VM history; read targeted, not linear)
- [ ] Chunk 007 (TPH EEG sonification, Poisson chunking, DynamicFlux evolve,
  alpha/beta/theta/delta/gamma mapping) — highest value for the binaural bridge.
- [ ] Chunk 010 (DynamicFlux/DynoFlux architecture, failed-training recovery).
- [ ] Chunks 012-014 (TPH weights; LibriSpeech bridge; spatial_3tph stage 1).
- [ ] Others on demand via key_hits.tsv.

## Related metrics (context only)
- `7/tribev2_repo copy/double_shim_results/fold_metrics.json` — 4-cycle
  double-shim run: entropy ~6.93 -> 7.18 (ceiling ~7.6), activation norm decays
  9.28 -> 2.35, gradients ~1.64 -> 0.47-0.58. Reference for training-dynamics
  comparisons in 11.8(c) task-floor work.

## Related DynamicFlux / IPFS material (for 11.9.3 scoping only)
- `4/tph-world-model/src/runtime/dynamicflux_bridge.py`
- `Main/Grok_Research_Tool/DynamicFlux_Python_Calculator.py`,
  `dynamicflux_cpu_emulator.py`, `Euro_DynamicFlux_Integration.py`
- `Main/Grok_Research_Tool/node_modules/ipfs-*` (HTTP client libs; PUBLIC network
  — do not use for the local-only locker design).

## Notes
- Tooling: `grok` / `grok-dev` CLIs are installed (~/.dotnet/tools/grok,
  ~/.local/bin/grok-dev) and can list/write files at distant paths; standard
  file tools are preferred for anything committed to git.
- Artifacts are never deleted; superseded material is moved to an archive/ and
  versioned, per the policy adopted 2026-09-20 in the experiment repo.
