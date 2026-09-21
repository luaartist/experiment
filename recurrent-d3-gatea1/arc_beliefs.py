#!/usr/bin/env python3
"""arc_beliefs.py: hypothesis ledger + settled-transition attribution.

ARC-AGI-3 is turn-based: the board changes only in response to an
environment-affecting action, and the returned observation may carry a
sequence of transition frames. This module makes every causal claim the
forebrain makes falsifiable: each deliberation must cite a hypothesis with a
predicted effect; the settled transition (pre-action frame -> final returned
frame) is diffed automatically with every intermediate frame hashed;
contradictions demote the hypothesis and generate a machine correction fed
back into the next somatic card, so a falsified claim cannot be cited again
without the violation being recorded.
"""

from __future__ import annotations

import hashlib

import numpy as np


def sha256_array(arr: np.ndarray) -> str:
  return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def frame_layer_hashes(frame) -> list[dict]:
  """Hash every returned frame/layer: the transition-frame sequence."""
  out = []
  for i, layer in enumerate(frame or []):
    arr = np.asarray(layer, dtype=np.int64)
    out.append({"index": i, "sha256": sha256_array(arr)})
  return out


def settled_grid(frame) -> np.ndarray:
  """Settled board state after the transition frames: layer-max collapse."""
  if not frame:
    return np.zeros((64, 64), dtype=np.int64)
  grid = np.asarray(frame[0], dtype=np.int64)
  for layer in frame[1:]:
    grid = np.maximum(grid, np.asarray(layer, dtype=np.int64))
  if grid.ndim == 3:
    grid = grid.max(axis=2)
  return grid.reshape(64, 64)


def observed_delta(pre: np.ndarray, settled: np.ndarray,
                   click: tuple | None = None,
                   max_cells: int = 40) -> dict:
  """Diff the settled frames; report coordinates and click distance.

  Distance from the click is measured, never required: a valid ARC action may
  have nonlocal effects, so `near` is data, not a verdict.
  """
  diff = np.argwhere(settled != pre)
  cells, dists = [], []
  for r, c in diff[:max_cells]:
    d = None
    if click is not None:
      d = float(np.hypot(int(c) - click[0], int(r) - click[1]))
      dists.append(d)
    cells.append([int(c), int(r), int(pre[r, c]), int(settled[r, c]),
                  round(d, 1) if d is not None else None])
  return {
      "changed": bool(len(diff)),
      "n_cells": int(len(diff)),
      "n_total_changed": int(len(diff)),
      "cells": cells,
      "min_distance_from_click": (round(min(dists), 1) if dists else None),
      "max_distance_from_click": (round(max(dists), 1) if dists else None),
  }


def verdict_for(prediction: dict | None, delta: dict,
                tolerance: int = 3) -> str:
  """Compare a predicted effect against the settled observed delta."""
  if not prediction:
    return "unknown"
  cells = prediction.get("cells") or []
  kind = prediction.get("kind")
  if not cells:
    if kind in (None, "none"):
      return "confirmed" if not delta.get("changed") else "unknown"
    return "unknown"
  if not delta.get("changed"):
    return "contradicted" if kind not in (None, "none") else "confirmed"
  for cell in cells:
    try:
      x, y = int(cell[0]), int(cell[1])
    except (TypeError, ValueError, IndexError):
      continue
    for c in delta.get("cells", []):
      if abs(c[0] - x) <= tolerance and abs(c[1] - y) <= tolerance:
        return "confirmed"
  return "contradicted"


class HypothesisLedger:
  """Causal-claim ledger: propose, verify, demote. A contradiction must retire
  a hypothesis before the agent may cite it again."""

  def __init__(self) -> None:
    self.items: dict[str, dict] = {}

  def next_id(self) -> str:
    return f"H{len(self.items) + 1}"

  def propose(self, hid: str, prediction: dict | None, step: int,
              text: str = "") -> dict:
    item = {"id": hid, "prediction": prediction or {},
            "created_step": step, "text": str(text)[:200],
            "status": "active", "verdicts": [], "times_falsified": 0}
    self.items[hid] = item
    return item

  def verify(self, hid: str, verdict: str, delta: dict | None,
             step: int) -> str:
    item = self.items.get(hid)
    if item is None:
      return "unregistered"
    item["verdicts"].append({"step": step, "verdict": verdict,
                             "n_cells": (delta or {}).get("n_cells", 0)})
    if verdict == "contradicted":
      item["status"] = "falsified"
      item["times_falsified"] += 1
    elif verdict == "confirmed":
      item["status"] = "active"
    return item["status"]

  def cite(self, hid: str | None) -> str:
    item = self.items.get(hid or "")
    if item is None:
      return "unregistered"
    return "citing_falsified" if item["status"] == "falsified" else "ok"

  def active_ids(self) -> list[str]:
    return [k for k, v in self.items.items() if v["status"] == "active"]

  def falsified_ids(self) -> list[str]:
    return [k for k, v in self.items.items() if v["status"] == "falsified"]

  def state(self) -> dict:
    return {
        "active_hypotheses": self.active_ids(),
        "falsified_hypotheses": self.falsified_ids(),
        "items": {k: {"status": v["status"],
                      "times_falsified": v["times_falsified"],
                      "prediction": v["prediction"], "text": v["text"]}
                  for k, v in self.items.items()},
    }

  def correction(self, hid: str | None, verdict: str,
                 delta: dict | None) -> str:
    if verdict == "contradicted":
      cells = (delta or {}).get("cells", [])[:3]
      return (f"{hid} falsified: settled delta occurred at {cells}, not as "
              f"predicted. Do not claim {hid} again. Propose {self.next_id()} "
              f"or mark the action effect unknown.")
    if verdict == "confirmed":
      return f"{hid} confirmed by the settled transition."
    return ("No comparable prediction was stated; mark the action effect "
            "unknown.")