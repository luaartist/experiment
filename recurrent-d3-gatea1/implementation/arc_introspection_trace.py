"""Introspection pass over the committed 20-step ls20 trace.

Reads arc_bridge_ls20_trace.md (committed, frozen), rebuilds per-step
FrameIntrospection frames from the logged columns, and writes
arc_introspection_trace.md: one line per step with pattern label +
intervention text + proxy scores. Analysis-only: the ranker loop is
untouched; no env, no server, no Qwen.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from arc_sdk_bridge import frame_introspection

TRACE = Path(__file__).resolve().parent / "arc_bridge_ls20_trace.md"
OUT = Path(__file__).resolve().parent / "arc_introspection_trace.md"

STEP_RE = re.compile(
    r"^(?P<step>\d+)\s*\|.*?"
    r"top=(?P<action>\w+)\(conf=(?P<conf>[\d.]+),n=(?P<n>\d+)\)\s*"
    r"-> engine=(?P<engine>\d+).*?"
    r"changed=(?P<changed>\w+)\s+n=(?P<nchanged>[\d.]+)\s+"
    r"dx=(?P<dx>[+-][\d.]+)\s+dy=(?P<dy>[+-][\d.]+).*?"
    r"levels\s+(?P<lb>\d+)->(?P<la>\d+)\((?P<ld>[+-]\d+)\).*?"
    r"room\s+(?P<rb>\d+)->(?P<ra>\d+)\s*\|\s*"
    r"norm=(?P<norm>[\d.]+)"
)


def main() -> None:
    rows = []
    for line in TRACE.read_text(encoding="utf-8").splitlines():
        m = STEP_RE.match(line.strip())
        if m:
            rows.append(m.groupdict())
    assert len(rows) == 20, f"expected 20 steps, parsed {len(rows)}"

    recent_rewards: list[float] = []
    recent_actions: list[str] = []
    lines = [
        "# Introspection pass over arc_bridge_ls20_trace.md (frozen input, analysis-only)",
        "# pattern vocabulary: exploring | perseveration | incumbency_lock | "
        "wall_bounce | state_freeze | reward_flat",
        "step | action | pattern | rep nov flat stick | intervention",
    ]
    for r in rows:
        f = frame_introspection(
            step=int(r["step"]), action=r["action"],
            n_changed=float(r["nchanged"]), n_neighbors=int(r["n"]),
            confidence=float(r["conf"]), surprise_error=0.0,
            surprise_streak=0, state_norm=float(r["norm"]),
            room_before=int(r["rb"]), room_after=int(r["ra"]),
            levels_delta=float(r["ld"]),
            recent_rewards=tuple(recent_rewards[-8:]),
            recent_actions=tuple(recent_actions[-8:]),
            dx=float(r["dx"]), dy=float(r["dy"]))
        lines.append(
            f"{f.step:02d} | {f.action} | {f.pattern} | "
            f"rep={f.repetition_index:.1f} nov={f.novelty_collapse:.2f} "
            f"flat={f.reward_flatness:.2f} stick={f.state_stickiness:.0f} | "
            f"{f.intervention}")
        recent_rewards.append(float(r["nchanged"]))
        recent_actions.append(r["action"])

    from collections import Counter
    counts = Counter(l.split("|")[2].strip() for l in lines[3:])
    lines.append("")
    lines.append(f"# pattern counts: {dict(counts)}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
