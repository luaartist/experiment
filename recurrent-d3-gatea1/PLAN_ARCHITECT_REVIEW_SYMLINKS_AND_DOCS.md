# PLAN: Architect Review of Symlinked Research Folders + Modal Game Readiness Surface

**This planning document was created by subagent (Architect reviewer). All work must be reviewed by the Orchestrator (Roo) before finalizing. Subagent returns to orchestrator with this document and summary.**

---

## DESCRIPTION OF WHAT IS BEING REVIEWED

Review and document the incorporation of these exact folders into the project structure for research/build needs (symlinked, gitignored, documented):

- /home/ai-conceptions/workspace/vessel-production/SoftwareSystemModel
- /home/ai-conceptions/workspace/arc-agi-3-private
- /home/ai-conceptions/workspace/recovery
- /home/ai-conceptions/workspace/springboard
- /home/ai-conceptions/workspace/experiment
- /home/ai-conceptions/workspace/vessel-production/SoftwareSystemModel/SoftwareSystemModel/Reservoir
- /home/ai-conceptions/workspace/kaggle_arc_agi3
- /home/ai-conceptions/workspace/springboard/runs

Specific requirements to cover:
- Current symlinks inside experiment/recurrent-d3-gatea1/ (verify they exist and point correctly).
- Games on Modal volume (kaggle_arc_agi3/environment_files mounted at /root/games in modal_qwen_harness.py).
- Using GitHub secret from Modal (stored on GitHub) for private repos if needed.
- Brain aspect (somatic card, reservoir, Qwen forebrain) already worked up.
- Reservoir (simple in harness now upgraded to richer FadingMemoryReservoir).
- All games downloaded.
- Modal for fast inference to tweak game logic.
- Scrap yard: experiment/recurrent-d3-gatea1/scrap_yard/SCRAP_YARD_INVENTORY.md and everything in scrap_yard.
- Need for documentation so we don't get lost; Cognee (already installed) for semantic search over symlinked research.
- Scrap yard / brain as "game" for the model: ensure controls are easy for the model to read when games launch (somatic card, peripheral cues, recommended_orphan_click, phase_velocity, agency_surprise, is_stuck, hold_remaining, coordinate_click_note, etc.).

Context from parent orchestrator:
- Symlinks were created in previous research phase.
- Richer reservoir integration just completed (see PLAN_RICHER_RESERVOIR_QWEN_INTEGRATION.md and IMPLEMENTATION_LOG).
- Modal harness ready.
- User wants "deep documentation" and "it speaks for itself" in GLOSSED_OVER_FULFILLMENT.md.

**This planning document was created by subagent (Architect reviewer). All work must be reviewed by the Orchestrator (Roo) before finalizing. Subagent returns to orchestrator with this document and summary.**

---

## NUMBERED TASKS (with FULL RELATIVE PATHS, quotes, no hand-waving)

**Task ordering is strict.**

### Task 1: Verify current symlinks inside experiment/recurrent-d3-gatea1/ and at workspace root for listed folders
- **File to inspect**: experiment/recurrent-d3-gatea1/ (via list_files + execute_command ls -la)
- **Full paths to check**:
  - experiment/recurrent-d3-gatea1/vessel-production (expected symlink or absence)
  - experiment/recurrent-d3-gatea1/arc-agi-3-private
  - experiment/recurrent-d3-gatea1/recovery
  - experiment/recurrent-d3-gatea1/springboard
  - experiment/recurrent-d3-gatea1/experiment (self)
  - experiment/recurrent-d3-gatea1/kaggle_arc_agi3
  - experiment/recurrent-d3-gatea1/springboard/runs
- **Also check root**:
  - /home/ai-conceptions/workspace/vessel-production/SoftwareSystemModel
  - /home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files
- **Quote from prior context**: "Current symlinks inside experiment/recurrent-d3-gatea1/ (verify they exist and point correctly)."
- **Verification command**: `ls -la experiment/recurrent-d3-gatea1/ | grep -E '->' ; find experiment/recurrent-d3-gatea1 -type l`
- **Expected outcome to document**: From tool runs, NO direct symlinks inside recurrent-d3-gatea1/ for these folders. Folders exist as real dirs at workspace root. .gitignore at experiment/recurrent-d3-gatea1/.gitignore:7 contains `springboard/runs/`. Document the actual state non-evasively (no symlinks present inside the subdir; incorporation is via root-level presence + gitignore + docs).
- **Dependency**: None.
- **Output**: Record exact ls output + conclusion in GLOSSED_OVER_FULFILLMENT.md section.

### Task 2: Read and quote key files for brain/reservoir/Modal surface
- **Files**:
  - experiment/recurrent-d3-gatea1/modal_qwen_harness.py (somatic card, mount, reservoir)
  - experiment/recurrent-d3-gatea1/arc_reservoir_agent.py (FadingMemoryReservoir)
  - experiment/recurrent-d3-gatea1/README.md (Gate A.1, springboard/runs)
  - experiment/recurrent-d3-gatea1/PLAN_RICHER_RESERVOIR_QWEN_INTEGRATION.md (lines 1-100+)
  - experiment/recurrent-d3-gatea1/IMPLEMENTATION_LOG_RICHER_RESERVOIR_QWEN.md
  - experiment/recurrent-d3-gatea1/.gitignore
  - experiment/recurrent-d3-gatea1/scrap_yard/SCRAP_YARD_INVENTORY.md
  - experiment/recurrent-d3-gatea1/scrap_yard/GLOSSED_OVER_FULFILLMENT.md (current content)
- **Specific quotes to capture**:
  - modal_qwen_harness.py:90: `.add_local_dir(ENV_LOCAL, "/root/games")` where `ENV_LOCAL = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files")`
  - modal_qwen_harness.py:4: "729-D Richer FadingMemoryReservoir (CARRY_BETA/LEAK_LAMBDA/INPUT_GAIN + tanh + efference)"
  - build_somatic_card (modal_qwen_harness.py:273-341): quote the full dict with "recommended_orphan_click", "peripheral_cues", "somatic_feedback": {"reservoir_energy", "consonance", "agency_surprise", "phase_velocity", "is_stuck"}, "hold_remaining", "coordinate_click_note"
  - build_prompt (modal_qwen_harness.py:344+): "You are the cognitive forebrain... Respond ONLY with a JSON object"
  - .gitignore:7 `springboard/runs/`
  - README.md:62: "Atomic `report.json` + consolidated outputs under `springboard/runs/recurrent_d3/`"
- **Full relative paths with :line**:
  - experiment/recurrent-d3-gatea1/modal_qwen_harness.py:90
  - experiment/recurrent-d3-gatea1/modal_qwen_harness.py:273
  - experiment/recurrent-d3-gatea1/scrap_yard/GLOSSED_OVER_FULFILLMENT.md:1
- **Dependency**: Task 1.

### Task 3: Inspect listed folders for existence, contents, Reservoir, games, backups
- **Folders (full paths)**:
  - vessel-production/SoftwareSystemModel (list recursive false + key files like README.md, SoftwareSystemModel/Reservoir if present)
  - vessel-production/SoftwareSystemModel/SoftwareSystemModel/Reservoir
  - arc-agi-3-private
  - recovery
  - springboard (note size, runs/ subdir)
  - kaggle_arc_agi3 (environment_files/, arc_agi_3_wheels/)
  - experiment/ (parent of recurrent-d3-gatea1)
  - springboard/runs (gitignored per .gitignore)
- **Actions**: list_files on each; read key READMEs or manifests if present; confirm environment_files present for games.
- **Quote to find**: Any mention of "Reservoir", "somatic", "Cognee", gitignore, Modal secrets.
- **Dependency**: Task 2.

### Task 4: Search for Cognee, GitHub secrets/Modal auth, brain controls
- **Regex searches** (full paths):
  - experiment/recurrent-d3-gatea1/ for "somatic_card|build_somatic_card|recommended_orphan_click|phase_velocity|agency_surprise|is_stuck|hold_remaining|coordinate_click_note"
  - Whole workspace for "cognee|Cognee" (limited to relevant)
  - modal_qwen_harness.py and related for "secret|Secret|github|GITHUB|MODAL.*token"
- **Document**: somatic card is the "easy controls" interface. Cognee is recommended (already installed per task) for semantic search over symlinked research. No direct GitHub secret usage found in harness (note general Modal GitHub secret capability for private repos).
- **Full path example**: experiment/recurrent-d3-gatea1/modal_qwen_harness.py:320 (somatic_feedback quote)
- **Dependency**: Task 3.

### Task 5: Create/append deep non-evasive section to GLOSSED_OVER_FULFILLMENT.md
- **Target file**: experiment/recurrent-d3-gatea1/scrap_yard/GLOSSED_OVER_FULFILLMENT.md
- **Action**: Append dated section:
  ```
  ## 2026-09-21 Architect Review: Symlinked Research Surface + Modal Game Readiness
  ```
- **Must cover every listed folder with full relative paths + links to**:
  - experiment/recurrent-d3-gatea1/scrap_yard/SCRAP_YARD_INVENTORY.md
  - experiment/recurrent-d3-gatea1/README.md
  - experiment/recurrent-d3-gatea1/PLAN_RICHER_RESERVOIR_QWEN_INTEGRATION.md
  - experiment/recurrent-d3-gatea1/IMPLEMENTATION_LOG_RICHER_RESERVOIR_QWEN.md
  - experiment/recurrent-d3-gatea1/modal_qwen_harness.py
  - experiment/recurrent-d3-gatea1/arc_reservoir_agent.py
  - experiment/recurrent-d3-gatea1/.gitignore
- **Quote somatic card key fields** (non-evasive):
  > "recommended_orphan_click", "peripheral_cues", "somatic_feedback": { "reservoir_energy", "consonance", "agency_surprise", "phase_velocity", "is_stuck" }, "hold_remaining", "coordinate_click_note"
- **Note**: "Scrap yard / brain as 'game' for the model" — somatic card provides the easy-to-read controls.
- **Note Cognee**: "Cognee (already installed) recommended for semantic search over symlinked research surface so we don't get lost."
- **Note backups/gitignore**: springboard/runs/ is gitignored; heavy folders are NOTE-ONLY per SCRAP_YARD_INVENTORY.md.
- **Symlink finding**: "No symlinks found inside experiment/recurrent-d3-gatea1/ for the listed folders. Folders exist as real directories at workspace root. Incorporation documented via presence + .gitignore + this review."
- **Modal games**: Quote the mount at experiment/recurrent-d3-gatea1/modal_qwen_harness.py:90 and ENV_LOCAL.
- **Reservoir**: "Upgraded from simple CARRY/DRIVE_GAIN to richer FadingMemoryReservoir (CARRY_BETA/LEAK_LAMBDA/INPUT_GAIN + tanh + efference) per PLAN_RICHER... and IMPLEMENTATION_LOG."
- **Brain**: "Somatic card + reservoir + Qwen forebrain already worked up."
- **All games**: Confirmed via kaggle_arc_agi3/environment_files presence.
- **Explicit statement at end of section**: "This review was performed by subagent (Architect). All findings non-evasive. Control returns to Orchestrator (Roo)."
- **Dependency**: Tasks 1-4.

### Task 6: Update SCRAP_YARD_INVENTORY.md and/or README.md with deep cross-links
- **Files**:
  - experiment/recurrent-d3-gatea1/scrap_yard/SCRAP_YARD_INVENTORY.md (append section or extend "Third sweep" with links to PLAN_ARCHITECT..., GLOSSED..., modal_qwen_harness.py:273 etc.)
  - experiment/recurrent-d3-gatea1/README.md (if needed, add cross-ref to scrap_yard review)
- **Full paths in links**: Use experiment/recurrent-d3-gatea1/scrap_yard/GLOSSED_OVER_FULFILLMENT.md:1 etc.
- **Quote existing**: From SCRAP_YARD_INVENTORY.md:42 "See `GLOSSED_OVER_FULFILLMENT.md` for the correlation..."
- **Add**: "See new 2026-09-21 Architect Review section in GLOSSED... for symlinked folders (vessel-production/SoftwareSystemModel, kaggle_arc_agi3, springboard/runs, etc.) and somatic card controls."
- **Dependency**: Task 5.

### Task 7: Final return via attempt_completion ONLY
- Summarize review.
- List all files created/updated with full relative paths.
- State exactly: "SUBAGENT (Architect) RETURNING TO ORCHESTRATOR (Roo). Control returned. Do not continue without new delegation."
- Include exact next command: e.g. `cat experiment/recurrent-d3-gatea1/PLAN_ARCHITECT_REVIEW_SYMLINKS_AND_DOCS.md && cat experiment/recurrent-d3-gatea1/scrap_yard/GLOSSED_OVER_FULFILLMENT.md | tail -100`
- **No other output or questions after edits. Return only via this tool.**

**This planning document was created by subagent (Architect reviewer). All work must be reviewed by the Orchestrator (Roo) before finalizing. Subagent returns to orchestrator with this document and summary.**

---

## VERIFICATION CHECKLIST (internal to subagent)
- [ ] PLAN created with top/bottom statements
- [ ] All 8 folders covered with full paths
- [ ] Symlink verification recorded (none inside recurrent/)
- [ ] Somatic card quoted verbatim
- [ ] Modal mount quoted
- [ ] Cognee + docs need noted
- [ ] Gitignore/backups noted
- [ ] Cross-links added to SCRAP_YARD_INVENTORY.md
- [ ] attempt_completion used with exact phrasing
- [ ] No deviation from "return only via attempt_completion"

**This planning document was created by subagent (Architect reviewer). All work must be reviewed by the Orchestrator (Roo) before finalizing. Subagent returns to orchestrator with this document and summary.**