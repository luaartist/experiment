#!/usr/bin/env python3
"""Play the ARC-AGI-3 v11 agent (KASIF HIBRIT) against the OFFLINE arc_agi engine.

Why this file is needed at all: agents/__init__.py eagerly imports the langgraph
templates (-> langsmith), so `import agents.agent` fails in the local clone even
though agents/agent.py itself only needs arc_agi + arcengine. We point sys.path at
a 4-file shim (agent.py/recorder.py/tracing.py/__init__.py copied verbatim) and
drive the REAL Agent base class: do_action_request() calls self.arc_env.step(),
and arc_agi's LocalEnvironmentWrapper IS an arc_agi.EnvironmentWrapper.
"""
import sys
import time

# NOTE: the upstream path was "/tmp/v11play", which no longer exists. Resolve the
# shim relative to this file so the runner works from a fresh checkout.
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
ENV = "/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files"

from arc_agi import Arcade, OperationMode   # noqa: E402
from agents.agent import Agent              # noqa: E402
from my_agent import MyAgent                # noqa: E402

game = sys.argv[1] if len(sys.argv) > 1 else "ls20"
steps = int(sys.argv[2]) if len(sys.argv) > 2 else 80


class OfflineV11(MyAgent):
    """v11 with MAX_ACTIONS raised for offline (human baselines run 171-1843)."""
    MAX_ACTIONS = steps


def main() -> None:
    arc = Arcade(operation_mode=OperationMode.OFFLINE, environments_dir=ENV)
    env = arc.make(game)
    if env is None:
        print(f"no env for {game}")
        return 1
    env.reset()
    agent = OfflineV11(card_id="local", game_id=game, agent_name="myagent",
                       ROOT_URL="", record=False, arc_env=env)
    t0 = time.time()
    try:
        agent.main()
    except Exception as exc:                              # noqa: BLE001
        print(f"AGENT RAISED {type(exc).__name__}: {exc}")
        import traceback
        traceback.print_exc(limit=6)
    dt = time.time() - t0
    print("\n=== RESULT ===")
    print(f"game={game} actions={agent.action_counter} "
          f"levels_completed={agent.levels_completed} state={agent.state} "
          f"framestack={len(agent.frames)} wall={dt:.1f}s")
    try:
        import json
        print("=== AGENT SUMMARY ===")
        print(json.dumps(agent.summary(), indent=2, default=str)[:4000])
    except Exception as exc:                              # noqa: BLE001
        print(f"(summary unavailable: {type(exc).__name__}: {exc})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
