#!/usr/bin/env python3
"""Focused smoke test for thesis_01a's event-driven cognitive bridge."""

from arc_cognitive_bridge import ArcCognitiveBridge


def main() -> None:
    bridge = ArcCognitiveBridge()
    should, trigger = bridge.should_deliberate(0, 1.0, 0.0, 0)
    assert should and trigger == "initial"
    hypothesis = bridge.deliberate(
        game_name="tn36", step=0, available_actions=[6], blocked_actions=[],
        orphan_coords=(28, 44), orphan_score=0.89, phase_velocity=0.0,
        trigger=trigger,
    )
    assert hypothesis.action == 6
    assert hypothesis.data == {"x": 28, "y": 44}
    assert hypothesis.hold_steps == 17
    should, trigger = bridge.should_deliberate(1, 0.001, 0.89, 0)
    assert not should and trigger == "hold"
    assert bridge.active_hold == 16
    prompt_bridge = ArcCognitiveBridge(mode="llm_qwen")
    prompt = prompt_bridge.deliberate(
        game_name="su15", step=11, available_actions=[6, 7], blocked_actions=[],
        orphan_coords=(2, 3), orphan_score=0.8, phase_velocity=0.001,
        trigger="limit_cycle",
    )
    assert prompt.prompt and 'SEMANTIC_CARD=' in prompt.prompt
    assert prompt.action == 6
    print("cognitive_bridge_smoke=PASS")


if __name__ == "__main__":
    main()
