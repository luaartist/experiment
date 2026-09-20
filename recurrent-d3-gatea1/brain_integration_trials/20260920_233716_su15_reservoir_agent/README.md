# Trial 20260920_233716 — su15 offline reservoir agent

Real arc_agi/arcengine loop. 64x64 int8 frames -> 729-d drive -> leaky reservoir (beta=0.35, gain=0.6, leak=0.35).

```json
{
  "game": "su15",
  "actions_taken": 12,
  "final_state": "NOT_FINISHED",
  "levels_completed": 0,
  "win_levels": 9,
  "success_proxy": 0.0,
  "total_reward": 0.0,
  "mean_waveform": 0.4664,
  "mean_phase_velocity": 0.00081,
  "escape_count": 1,
  "elapsed_sec": 0.043,
  "errors": [
    "step 11: env.step returned None"
  ]
}
```
