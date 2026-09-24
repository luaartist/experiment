#!/usr/bin/env python3
"""Tests for witness_directive. Run: python3 test_witness_directive.py

Two properties matter more than the rest and are asserted first:

  P1 NO REDACTION  -- the baseline arm emits the same field-for-field schema as
     the model arm, with explicit nulls. A redacted baseline is a different
     experiment, not a control.
  P2 ADAPTIVITY    -- the forebrain can revise its directive mid-run, the
     revision is logged with a reason, and the replaced directive's measured
     outcome is carried forward as evidence.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from witness_directive import (  # noqa: E402
    DirectiveLedger, Witness, WitnessLog, load_detection_horizon,
)


def test_p1_no_redaction() -> None:
    model_arm = WitnessLog("with_model", model_present=True)
    base_arm = WitnessLog("baseline", model_present=False)

    model_arm.record(Witness(
        step=0, model_present=True,
        i6={"res_shannon": 0.91, "res_spectral": 0.4, "res_sample": 0.5,
            "res_theta_beta": 1.2, "res_alpha_peak": 9.0},
        detector={"fired": False, "phase_velocity": 0.33,
                  "threshold": 0.005, "confidence": 0.9},
        consciousness={"out": [0.1, 0.2, 0.3, 0.4, 0.5], "kappa": -6847.56},
        particles={"n": 2187, "active": 410, "mean_coupling": 0.31},
        triggered_behaviours=["exploratory_phase"],
        claim="phase velocity high; still exploring",
        action_taken="ACTION1", action_kind="move", board_changed=True,
    ))
    base_arm.record(Witness(
        step=0, model_present=False,
        action_taken="ACTION1", action_kind="move", board_changed=True,
    ))

    m = model_arm.to_records()[0]
    b = base_arm.to_records()[0]
    assert set(m) == set(b), (
        f"schema drift:\n only-model={set(m)-set(b)}\n only-base={set(b)-set(m)}")
    for key in ("i6", "consciousness", "particles", "detector",
                "triggered_behaviours", "claim", "action_taken",
                "action_kind", "board_changed"):
        assert key in b, f"baseline arm dropped key {key!r}"
    assert b["i6"] is None and b["consciousness"] is None
    assert b["detector"]["reason"] == "model_absent"
    assert b["detector"]["horizon_steps"] is None
    assert b["model_present"] is False
    assert json.dumps(b)  # baseline must be inspectable, not opaque
    print("P1 no-redaction: PASS "
          f"(identical schema, {len(m)} keys, baseline fully null-filled)")


def test_p2_adaptive_directive() -> None:
    led = DirectiveLedger("explore with wide probes", "system default")

    # The model says stuck; the agent keeps moving for 5 steps.
    for _ in range(5):
        led.tick(board_changed=False, agreed_with_model=False)
    # Qwen revises, citing the measured disagreement.
    led.revise("stop probing; the models report a stuck collapse and the board "
               "has not changed in 5 steps -- reset and re-orient",
               reason="5 consecutive model/agent disagreements, 0 board changes",
               step=6, witness_step=1)

    snap = led.snapshot()
    old = snap["recent_history"][0]
    assert old["index"] == 0
    assert old["board_changes_while_live"] == 0
    assert old["model_disagreements"] == 5
    assert old["superseded_at_step"] == 6
    assert snap["active_directive"]["index"] == 1
    assert "revision_protocol" in snap
    assert "disagreement" in led.current.reason
    print("P2 adaptive-directive: PASS (directive 0 superseded at step 6 after "
          "5 disagreements, 0 board changes; directive 1 live)")


def test_p3_conflict_is_visible() -> None:
    log = WitnessLog("with_model", model_present=True)
    log.record(Witness(
        step=7, model_present=True,
        detector={"fired": True, "phase_velocity": 0.0004, "threshold": 0.005},
        claim="Bloch phase collapsed: limit cycle",
        action_taken="ACTION3", action_kind="move", board_changed=False,
    ))
    log.record(Witness(
        step=8, model_present=True,
        detector={"fired": True, "phase_velocity": 0.0003, "threshold": 0.005},
        claim="still collapsed",
        action_taken="RESET", action_kind="RESET", board_changed=True,
    ))
    assert len(log.conflicts) == 1, log.conflicts
    c = log.conflicts[0]
    assert c["kind"] == "model_signalled_stuck_agent_continued"
    assert c["model_position"] and c["agent_position"] == "ACTION3"
    assert log.summary()["conflicts"] == 1
    print(f"P3 conflict-visible: PASS (1 conflict at step {c['step']}, "
          f"reset at step 8 correctly not flagged)")


def test_p4_horizon_is_loaded() -> None:
    h = load_detection_horizon()
    assert h == 24, f"expected 24 (ceil(log .01 / log .825)), got {h}"
    print(f"P4 horizon-loaded: PASS (horizon={h} steps, read from the Wolfram "
          f"artifact, not hardcoded)")


def test_p5_behaviours_not_categories() -> None:
    """The witness must report triggered behaviours, never a task label."""
    forbidden = {"spatial", "sequential", "constraint", "park",
                 "category", "task_label", "class"}
    w = Witness(step=1, model_present=True,
                triggered_behaviours=["stuck_collapse", "unreactive_run"],
                claim="no board response for 12 steps")
    keys = set(w.to_dict()) | set(w.triggered_behaviours)
    bad = {k for k in keys if str(k).lower() in forbidden}
    assert not bad, f"category-style label leaked into witness: {bad}"
    print(f"P5 behaviours-not-categories: PASS "
          f"(triggered={w.triggered_behaviours}, no category labels)")


if __name__ == "__main__":
    for fn in (test_p1_no_redaction, test_p2_adaptive_directive,
               test_p3_conflict_is_visible, test_p4_horizon_is_loaded,
               test_p5_behaviours_not_categories):
        fn()
    print("\nall witness/directive tests passed")
