"""Event-driven cognitive policy bridge for the ARC reservoir body.

The default mode is deterministic and local: it selects an action hypothesis
from available actions, fatal signatures, recent action counts, phase velocity,
and orphan evidence. ``llm_qwen`` builds a compact structured prompt but falls
back to the same local policy unless an external adapter is supplied.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from typing import Any, Callable, Optional


@dataclass
class CognitiveHypothesis:
    action: int
    data: Optional[dict[str, Any]]
    hold_steps: int
    reasoning: str
    trigger: str
    prompt: Optional[str] = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class ArcCognitiveBridge:
    """Slow event-driven forebrain over the fast reservoir/reflex path."""

    def __init__(
        self,
        mode: str = "combinatorial_tree",
        llm_adapter: Optional[Callable[[str], CognitiveHypothesis]] = None,
    ) -> None:
        if mode not in {"combinatorial_tree", "llm_qwen"}:
            raise ValueError(f"Unsupported cognitive mode: {mode}")
        self.mode = mode
        self.llm_adapter = llm_adapter
        self.hypothesis_history: list[CognitiveHypothesis] = []
        self.active_hold = 0
        self.current_plan: Optional[CognitiveHypothesis] = None

    def should_deliberate(
        self,
        step: int,
        phase_velocity: float,
        orphan_score: float,
        levels_completed_delta: int,
        state_perturbation: float = 0.0,
    ) -> tuple[bool, str]:
        """Return whether a bifurcation warrants a new policy hypothesis."""
        if self.active_hold > 0:
            self.active_hold -= 1
            return False, "hold"
        if step == 0:
            return True, "initial"
        if levels_completed_delta > 0:
            return True, "milestone"
        if phase_velocity < 0.005:
            return True, "limit_cycle"
        if state_perturbation > 0.75:
            return True, "state_transition"
        if orphan_score > 0.75:
            return True, "orphan_entropy"
        return False, "fast_reflex"

    def deliberate(
        self,
        game_name: str,
        step: int,
        available_actions: list[int],
        blocked_actions: list[tuple],
        orphan_coords: tuple[int, int] = (32, 32),
        orphan_score: float = 0.0,
        phase_velocity: float = 0.0,
        recent_actions: list[int] | None = None,
        trigger: str = "manual",
    ) -> CognitiveHypothesis:
        recent_actions = recent_actions or []
        blocked_ids = {sig[0] for sig in blocked_actions if sig}
        candidates = [a for a in available_actions if a not in blocked_ids]
        candidates = candidates or list(available_actions)
        prompt = self._build_prompt(
            game_name, step, candidates, blocked_actions, orphan_coords,
            orphan_score, phase_velocity, recent_actions,
        ) if self.mode == "llm_qwen" else None

        if self.mode == "llm_qwen" and self.llm_adapter is not None:
            hypothesis = self.llm_adapter(prompt)
            hypothesis.trigger = trigger
        else:
            if 6 in candidates and orphan_score > 0.5:
                hypothesis = CognitiveHypothesis(
                    action=6,
                    data={"x": int(orphan_coords[0]), "y": int(orphan_coords[1])},
                    hold_steps=17,
                    reasoning=f"Targeting orphan {orphan_coords} score={orphan_score:.3f}",
                    trigger=trigger,
                    prompt=prompt,
                )
            else:
                counts = {action: recent_actions.count(action) for action in candidates}
                action = min(candidates, key=lambda candidate: (counts[candidate], candidate))
                hypothesis = CognitiveHypothesis(
                    action=action,
                    data=None,
                    hold_steps=5,
                    reasoning=f"Probing least-used candidate ACTION{action}",
                    trigger=trigger,
                    prompt=prompt,
                )

        self.current_plan = hypothesis
        self.active_hold = max(0, int(hypothesis.hold_steps))
        self.hypothesis_history.append(hypothesis)
        return hypothesis

    def _build_prompt(
        self, game_name, step, candidates, blocked_actions, orphan_coords,
        orphan_score, phase_velocity, recent_actions,
    ) -> str:
        card = {
            "game": game_name,
            "step": step,
            "candidates": candidates,
            "blocked_signatures": [list(sig) for sig in blocked_actions],
            "orphan": {"x": orphan_coords[0], "y": orphan_coords[1], "score": orphan_score},
            "phase_velocity": phase_velocity,
            "recent_actions": recent_actions[-5:],
        }
        return (
            "You are the deliberative forebrain of an embodied ARC-AGI-3 agent. "
            "Choose only a candidate action. Return JSON with action, optional x/y, "
            "hold_steps, and reasoning.\nSEMANTIC_CARD=\n" + json.dumps(card, sort_keys=True)
        )

    def history_as_dicts(self) -> list[dict[str, Any]]:
        return [hypothesis.as_dict() for hypothesis in self.hypothesis_history]
