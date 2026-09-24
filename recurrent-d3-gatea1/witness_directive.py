#!/usr/bin/env python3
"""Witness stream + adaptive directive ledger for the ARC-AGI-3 forebrain harness.

The problem this solves
----------------------
`modal_qwen_harness.build_somatic_card` already hands Qwen
`somatic_feedback.is_stuck`, and the system prompt tells it to "try a
fundamentally different action". But three things are missing, and without
them the forebrain cannot actually *learn from* the models it is wired to:

1. **No witness record.** The substrate signals are shown to Qwen for the
   current step and then gone. Nothing persists what the models said, so Qwen
   cannot later ask "last time the model said I was stuck, was it right?"
2. **No conflict visibility.** When the model signals `stuck` and Qwen keeps
   moving, that disagreement is invisible. That silence is exactly the
   "held back" perspective the harness should be teaching the forebrain.
3. **No revisable directive.** The behavioural rules live in a static system
   prompt. The forebrain has no channel to rewrite its own operating
   instruction in response to what it witnessed.

Design commitments
------------------
- **No redaction, ever.** The witness record is emitted on every step in BOTH
  arms, including the no-model baseline, where `model_present=False` and the
  signal fields are `None`. Field-for-field identical schema. A redacted
  baseline is not a baseline, it is a different experiment.
- **Behavioural triggers, not categories.** The witness reports which
  behavioural predicates activated (`stuck_collapse`, `unreactive_run`,
  `loss_register_dominant`, ...), never a pre-assigned task label. Handing the
  system a category would let it pattern-match on the category name instead of
  discovering which definitions have to fire.
- **Horizon is loaded, not hardcoded.** The stuck-detection horizon comes from
  the Wolfram-verified artifact, so a change to the pole cannot silently leave
  a stale number in the harness.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "witness/1.0"

# Interventions: actions that plausibly break a limit cycle. If the detector
# fires and the agent does one of these, there is no conflict to report.
INTERVENTION_ACTIONS = {"RESET", "ESCAPE"}


def load_detection_horizon(path: str | Path | None = None) -> int:
    """Stuck-detection horizon, in steps, from the Wolfram-verified artifact.

    Falls back to the closed form ceil(log(0.01)/log(p)) with the audited live
    pole p=0.825 if the artifact is absent, so the harness still runs.
    """
    import math
    if path is None:
        path = Path(__file__).resolve().parent / "stuck_detection_bound.json"
    try:
        data = json.loads(Path(path).read_text())
        pred = data["claim_T2"]["predicted_1pct_horizon_from_p"]
        return int(math.ceil(float(pred)))
    except Exception:
        p = (1 - 0.35) + 0.35 * 0.50
        return int(math.ceil(math.log(0.01) / math.log(p)))


@dataclass
class Witness:
    """One step of unredacted model output, plus what the agent did about it."""
    step: int
    model_present: bool
    # Raw substrate. None in the baseline arm -- but the keys are still emitted.
    i6: dict[str, float] | None = None
    detector: dict[str, Any] = field(default_factory=dict)
    consciousness: dict[str, Any] | None = None
    particles: dict[str, Any] | None = None
    # Behavioural predicates that fired this step. NOT task categories.
    triggered_behaviours: list[str] = field(default_factory=list)
    claim: str = ""
    # Filled in by the harness after the action is chosen.
    action_taken: str = ""
    action_kind: str = "move"
    board_changed: bool | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def stuck_signalled(self) -> bool:
        return bool(self.detector.get("fired", False))


def detect_conflict(w: Witness) -> dict | None:
    """Record disagreement between the models and the action actually taken.

    This is what gives the forebrain a perspective on being held back: if the
    substrate said `stuck` and the agent kept moving, that is written down
    with both positions, instead of vanishing between steps.
    """
    if not w.model_present:
        return None
    signalled = w.stuck_signalled
    intervened = w.action_kind in INTERVENTION_ACTIONS
    if signalled and not intervened:
        return {"kind": "model_signalled_stuck_agent_continued",
                "model_position": w.claim or "stuck detector fired",
                "agent_position": w.action_taken, "step": w.step}
    if not signalled and w.action_kind == "reset_unprompted":
        return {"kind": "agent_reset_without_model_signal",
                "model_position": "no stuck signal",
                "agent_position": w.action_taken, "step": w.step}
    return None


class WitnessLog:
    """Append-only witness stream. Emits the same schema in every arm."""

    def __init__(self, arm: str, model_present: bool, horizon: int | None = None):
        self.arm = arm
        self.model_present = model_present
        self.horizon = horizon if horizon is not None else load_detection_horizon()
        self.rows: list[Witness] = []
        self.conflicts: list[dict] = []

    def record(self, w: Witness) -> Witness:
        if not self.model_present:
            # Baseline: same keys, explicitly null. Never elided.
            w.i6 = None
            w.consciousness = None
            w.particles = None
            w.detector = {"fired": False, "reason": "model_absent",
                          "horizon_steps": None}
            w.triggered_behaviours = []
            w.claim = ""
        w.detector.setdefault("horizon_steps",
                              self.horizon if self.model_present else None)
        self.rows.append(w)
        c = detect_conflict(w)
        if c:
            self.conflicts.append(c)
        return w

    def to_records(self) -> list[dict]:
        return [{"schema": SCHEMA_VERSION, "arm": self.arm,
                 "model_present": self.model_present, **r.to_dict()}
                for r in self.rows]

    def summary(self) -> dict:
        return {"arm": self.arm, "model_present": self.model_present,
                "detection_horizon_steps": self.horizon if self.model_present else None,
                "steps": len(self.rows),
                "stuck_signals": sum(1 for r in self.rows if r.stuck_signalled),
                "conflicts": len(self.conflicts)}

class DirectiveLedger:
    """A revisable operating directive for the forebrain.

    Unlike a static system prompt, the directive can be rewritten mid-run. Each
    revision records why, and the ledger keeps the measured outcome of the
    directive it replaced, so a later revision is justified by evidence rather
    than by a fresh guess.
    """

    def __init__(self, initial: str, initial_reason: str = "system default"):
        self.history: list[Directive] = []
        self._open: Directive | None = None
        self.revise(initial, initial_reason, step=0, witness_step=None)

    @property
    def current(self) -> Directive:
        assert self._open is not None
        return self._open

    def tick(self, *, board_changed: bool, agreed_with_model: bool) -> None:
        """Account one step against the live directive."""
        d = self.current
        d.steps_live += 1
        if board_changed:
            d.board_changes_while_live += 1
        if agreed_with_model:
            d.model_agreements += 1
        else:
            d.model_disagreements += 1

    def revise(self, text: str, reason: str, *, step: int,
               witness_step: int | None) -> Directive:
        if self._open is not None:
            self._open.superseded_at_step = step
        d = Directive(index=len(self.history), text=text, reason=reason,
                      set_at_step=step, witness_step=witness_step)
        self.history.append(d)
        self._open = d
        return d

    def snapshot(self, max_history: int = 4) -> dict:
        """Compact directive state for the somatic card.

        Carries the active directive plus the *measured* outcome of the ones it
        replaced, so the forebrain can justify a revision with evidence.
        """
        closed = [d for d in self.history if d.superseded_at_step is not None]
        return {
            "active_directive": {
                "index": self.current.index,
                "text": self.current.text,
                "set_at_step": self.current.set_at_step,
                "set_because": self.current.reason,
                "steps_live": self.current.steps_live,
                "board_changes_while_live": self.current.board_changes_while_live,
                "model_agreements": self.current.model_agreements,
                "model_disagreements": self.current.model_disagreements,
            },
            "revision_protocol": (
                "You may REPLACE the active directive when the evidence "
                "supports it. Return directive.text and directive.reason in "
                "your action JSON. A reason must cite witness evidence or the "
                "measured outcome of a prior directive, not a fresh guess."
            ),
            "recent_history": [
                {"index": d.index, "text": d.text, "reason": d.reason,
                 "set_at_step": d.set_at_step,
                 "superseded_at_step": d.superseded_at_step,
                 "steps_live": d.steps_live,
                 "board_changes_while_live": d.board_changes_while_live,
                 "model_disagreements": d.model_disagreements}
                for d in closed[-max_history:]
            ],
        }

    def outcomes(self) -> list[dict]:
        return [asdict(d) for d in self.history]


@dataclass
class Directive:
    index: int
    text: str
    reason: str
    set_at_step: int
    witness_step: int | None = None
    superseded_at_step: int | None = None
    superseded_by: int | None = None
    # Filled when superseded: did the board move while this directive was live?
    board_changes_while_live: int = 0
    steps_live: int = 0
    model_agreements: int = 0
    model_disagreements: int = 0
