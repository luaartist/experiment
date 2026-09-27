#!/usr/bin/env python3
"""arc_geometry.py: geometric perception for the ARC-AGI-3 forebrain.

Why this module exists
----------------------
The v4 somatic card told the model to click ``recommended_orphan_click`` and, as
a fallback, the *brightest* cells in ``candidate_probes``. Both are colour
magnitude, not structure:

  * ``brightest_cell`` is ``np.argmax(grid)`` -- "brightest" means the largest
    palette index, so the agent chases whichever tile happens to carry the
    biggest number (in cd82 that is value 15, an arbitrary tile).
  * the temporal orphan detector flags cells that vary over time, which is
    exactly what a status bar does. The agent then clicks the bottom edge
    (y=63) forever, and each click "succeeds" because the HUD moved one cell.

The games are made of lines, boxes, corridors, walls and repeated motifs. A
model cannot reason about a maze it has been shown as a field of hex digits with
a colour ranking. So this module derives the structure explicitly:

  * connected components -> objects (bbox, size, shape, centroid, fill ratio)
  * wall/line structure  -> the playfield bbox and the enclosed region
  * region map           -> reachable open cells (the maze floor)
  * junctions            -> corners/endpoints (where levers and buttons live)
  * anomalies            -> the odd-one-out object (ARC's favourite instigator)
  * display bands        -> rows/cols that are a HUD, NOT part of the playfield
  * candidate targets    -> structurally-derived aims, each with a stated reason

Everything is numpy-only (no scipy): the same code runs in the CPU preflight,
the CLI, and the GPU container.

Usage:
    python3 arc_geometry.py --game cd82              # structure report + view
    python3 arc_geometry.py --game cd82 --probe      # + live band tracking
"""

from __future__ import annotations

import argparse
import json
import os

import numpy as np

# A cell is "open" if it is background-ish; detected per board, not assumed.
DEFAULT_MIN_OBJECT = 2      # smaller components are noise/speckle
DISPLAY_BAND_RATIO = 0.55   # row/col changing on >= 55% of steps is a HUD
EDGE_MARGIN = 2             # rows/cols within this of the border are suspect


# --------------------------------------------------------------------------
# Structure primitives
# --------------------------------------------------------------------------

class _UnionFind:
  """Tiny classic union-find (path compression + union by size)."""

  def __init__(self) -> None:
    self.parent: dict[int, int] = {}
    self.size: dict[int, int] = {}

  def find(self, a: int) -> int:
    self.parent.setdefault(a, a)
    self.size.setdefault(a, 1)
    root = a
    while self.parent[root] != root:
      root = self.parent[root]
    while self.parent[a] != root:          # path compression
      self.parent[a], a = root, self.parent[a]
    return root

  def union(self, a: int, b: int) -> None:
    ra, rb = self.find(a), self.find(b)
    if ra == rb:
      return
    if self.size[ra] < self.size[rb]:
      ra, rb = rb, ra
    self.parent[rb] = ra
    self.size[ra] += self.size[rb]


def label_components(grid: np.ndarray, connectivity: int = 4) -> tuple[np.ndarray, int]:
  """Label equal-valued 4/8-connected components. Returns (labels, count).

  Labels are 0..count-1; 0 is not special. Pure numpy + dict, ~ms for 64x64.
  """
  h, w = grid.shape
  uf = _UnionFind()
  idx = np.arange(h * w).reshape(h, w)

  def same(y: int, x: int, ny: int, nx: int) -> bool:
    return grid[y, x] == grid[ny, nx]

  for y in range(h):
    for x in range(w):
      if y > 0 and same(y, x, y - 1, x):
        uf.union(int(idx[y, x]), int(idx[y - 1, x]))
      if x > 0 and same(y, x, y, x - 1):
        uf.union(int(idx[y, x]), int(idx[y, x - 1]))
      if connectivity == 8:
        if y > 0 and x > 0 and same(y, x, y - 1, x - 1):
          uf.union(int(idx[y, x]), int(idx[y - 1, x - 1]))
        if y > 0 and x < w - 1 and same(y, x, y - 1, x + 1):
          uf.union(int(idx[y, x]), int(idx[y - 1, x + 1]))

  roots = np.array([uf.find(int(i)) for i in range(h * w)], dtype=np.int64)
  uniq, labels_flat = np.unique(roots, return_inverse=True)
  return labels_flat.reshape(h, w).astype(np.int32), int(len(uniq))


def wall_values(grid: np.ndarray, min_line: int = 20) -> list[int]:
  """Palette values that form long straight runs: these behave as walls.

  A value is a wall candidate when some row or column is >= ``min_line`` cells
  of that value (a full corridor wall spans much of the board).
  """
  found: dict[int, int] = {}
  for value in np.unique(grid):
    v = int(value)
    rows = int(np.max(np.sum(grid == v, axis=1))) if grid.size else 0
    cols = int(np.max(np.sum(grid == v, axis=0))) if grid.size else 0
    best = max(rows, cols)
    if best >= min_line:
      found[v] = best
  return [v for v, _ in sorted(found.items(), key=lambda kv: -kv[1])]


def border_value(grid: np.ndarray) -> int:
  """The value that dominates the outer ring: the void the playfield sits in.

  This is the first thing perception must get right. In cd82 the most common
  value overall is 5, but 5 is the *void/wall* the board is carved out of -- the
  floor is 3. Treating the mode of the whole grid as "background" (as v4 did)
  makes the agent think the wall mass is walkable floor.
  """
  ring = np.concatenate([grid[0, :], grid[-1, :], grid[:, 0], grid[:, -1]])
  return int(np.bincount(ring).argmax())


def playfield_bbox(grid: np.ndarray) -> tuple[int, int, int, int]:
  """Interior bounding box: the region enclosed by the outermost wall frame.

  Falls back to the whole board when no enclosing frame is detected.
  """
  h, w = grid.shape
  border = border_value(grid)
  solid = grid == border
  # Trim rows/cols that are entirely the border value AND connected to the frame.
  top = 0
  while top < h and bool(np.all(solid[top])):
    top += 1
  bottom = h - 1
  while bottom > top and bool(np.all(solid[bottom])):
    bottom -= 1
  left = 0
  while left < w and bool(np.all(solid[top:bottom + 1, left])):
    left += 1
  right = w - 1
  while right > left and bool(np.all(solid[top:bottom + 1, right])):
    right -= 1
  if bottom - top < 4 or right - left < 4:
    return (0, 0, h - 1, w - 1)
  return (top, left, bottom, right)


class GameObject:
  """A connected component with the geometry an LLM can actually reason about."""

  __slots__ = ("label", "value", "n_cells", "bbox", "centroid", "fill_ratio",
               "is_rect", "touches_edge", "width", "height")

  def __init__(self, label: int, value: int, ys: np.ndarray, xs: np.ndarray):
    self.label = int(label)
    self.value = int(value)
    self.n_cells = int(ys.size)
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    self.bbox = (y0, x0, y1, x1)
    self.width, self.height = x1 - x0 + 1, y1 - y0 + 1
    self.centroid = (int(round(float(xs.mean()))), int(round(float(ys.mean()))))
    area = self.width * self.height
    self.fill_ratio = round(self.n_cells / area, 3) if area else 0.0
    self.is_rect = bool(self.fill_ratio > 0.95)
    self.touches_edge = bool(y0 == 0 or x0 == 0 or y1 == 63 or x1 == 63)

  def as_dict(self) -> dict:
    return {
        "id": f"o{self.label}", "value": self.value,
        "cells": self.n_cells,
        "bbox_y0x0y1x1": [self.bbox[0], self.bbox[1], self.bbox[2], self.bbox[3]],
        "size_wh": [self.width, self.height],
        "centroid_xy": [self.centroid[0], self.centroid[1]],
        "rect": self.is_rect, "fill": self.fill_ratio,
        "touches_edge": self.touches_edge,
    }


def find_objects(grid: np.ndarray, min_cells: int = DEFAULT_MIN_OBJECT,
                 exclude_values: tuple[int, ...] = ()
                 ) -> tuple[list[GameObject], np.ndarray]:
  """Connected equal-valued components as objects, largest first."""
  labels, n = label_components(grid, connectivity=4)
  objs: list[GameObject] = []
  for k in range(n):
    mask = labels == k
    n_cells = int(mask.sum())
    if n_cells < min_cells:
      continue
    ys, xs = np.nonzero(mask)
    value = int(grid[ys[0], xs[0]])
    if value in exclude_values:
      continue
    objs.append(GameObject(k, value, ys, xs))
  objs.sort(key=lambda o: -o.n_cells)
  return objs, labels


def _runs(indices: np.ndarray) -> list[np.ndarray]:
  """Split sorted indices into contiguous runs of consecutive integers."""
  if indices.size == 0:
    return []
  breaks = np.nonzero(np.diff(indices) != 1)[0]
  return np.split(indices, breaks + 1)


def wall_gaps(grid: np.ndarray, wall: int,
              bbox: tuple[int, int, int, int],
              min_wall_fraction: float = 0.65,
              max_gap_width: int = 4) -> list[dict]:
  """Openings in wall lines -- doorways, which is how you read a maze.

  A doorway is a NARROW gap in an otherwise solid wall run. Both qualifiers
  matter: without ``min_wall_fraction`` a floor row with walls at its ends looks
  like a wall with a gap, and without ``max_gap_width`` every open stretch
  counts -- the first version reported 390 "doorways" on cd82, which is noise,
  not structure.
  """
  top, left, bottom, right = bbox
  gaps: list[dict] = []
  for y in range(max(top, 1), min(bottom, 62) + 1):
    row = grid[y, left:right + 1]
    wall_cells = (row == wall)
    if wall_cells.mean() < min_wall_fraction or wall_cells.all():
      continue
    for run in _runs(np.nonzero(~wall_cells)[0]):
      if run.size > max_gap_width:
        continue
      x0, x1 = int(run[0]) + left, int(run[-1]) + left
      if x0 <= 0 or x1 >= 63:
        continue
      gaps.append({"kind": "horiz_wall_gap", "y": y, "x0": x0, "x1": x1,
                   "mid_x": int(round(float(run.mean()))) + left,
                   "width": int(run.size)})
  for x in range(max(left, 1), min(right, 62) + 1):
    col = grid[top:bottom + 1, x]
    wall_cells = (col == wall)
    if wall_cells.mean() < min_wall_fraction or wall_cells.all():
      continue
    for run in _runs(np.nonzero(~wall_cells)[0]):
      if run.size > max_gap_width:
        continue
      y0, y1 = int(run[0]) + top, int(run[-1]) + top
      if y0 <= 0 or y1 >= 63:
        continue
      gaps.append({"kind": "vert_wall_gap", "x": x, "y0": y0, "y1": y1,
                   "mid_y": int(round(float(run.mean()))) + top,
                   "width": int(run.size)})
  # Narrowest first: a 1-cell gap is a door, a 4-cell gap is a room mouth.
  gaps.sort(key=lambda g: g["width"])
  return gaps


def odd_one_out(objects: list[GameObject]) -> list[dict]:
  """Objects that break the local pattern: ARC's usual instigator.

  Two structure-based signals (never colour magnitude):
    1. a (value, size) signature that occurs exactly once among repeated peers
    2. a fill ratio far from its size class (a solid among outlines)
  """
  from collections import Counter
  sig = Counter((o.value, o.n_cells) for o in objects)
  by_size = Counter(o.n_cells for o in objects)
  out: list[dict] = []
  for o in objects:
    reasons = []
    if sig[(o.value, o.n_cells)] == 1 and by_size[o.n_cells] >= 3:
      reasons.append("unique value+size signature among repeated peers")
    peers = [p.fill_ratio for p in objects if p.n_cells == o.n_cells]
    if len(peers) >= 3:
      med = float(np.median(peers))
      if abs(o.fill_ratio - med) > 0.35:
        reasons.append(f"fill {o.fill_ratio} vs peer median {round(med, 3)}")
    if reasons:
      out.append({"object": o.as_dict(), "reasons": reasons})
  return out


def region_map(grid: np.ndarray, bbox: tuple[int, int, int, int],
               open_value: int) -> dict:
  """Label the reachable open cells inside the playfield (the maze floor)."""
  top, left, bottom, right = bbox
  mask = np.zeros_like(grid, dtype=bool)
  mask[top:bottom + 1, left:right + 1] = (
      grid[top:bottom + 1, left:right + 1] == open_value
  )
  labels, n = label_components(mask.astype(np.int64), connectivity=4)
  regions: list[dict] = []
  for k in range(n):
    ys, xs = np.nonzero(labels == k)
    if ys.size == 0:
      continue
    regions.append({
        "region": int(k), "cells": int(ys.size),
        "bbox_y0x0y1x1": [int(ys.min()), int(xs.min()),
                          int(ys.max()), int(xs.max())],
        "centroid_xy": [int(round(float(xs.mean()))),
                        int(round(float(ys.mean())))],
    })
  regions.sort(key=lambda r: -r["cells"])
  return {"n_regions": int(n), "regions": regions[:8], "labels": labels}


class BandTracker:
  """Detect HUD rows/cols: bands that change on almost every action.

  A status bar changes whether or not you clicked it, so a change on a row that
  did NOT contain the click is evidence the row is a display, not playfield.
  Persisting this across the game is how the agent stops being lured to y=63 --
  v4's fixation target, which "succeeded" every time by nudging the HUD.
  """

  def __init__(self, ratio: float = DISPLAY_BAND_RATIO, warmup: int = 8):
    self.ratio = ratio
    self.warmup = warmup
    self.obs = 0
    self.row_changes = np.zeros(64, dtype=np.int64)
    self.col_changes = np.zeros(64, dtype=np.int64)

  def observe(self, prev_grid: np.ndarray | None, grid: np.ndarray,
              click: tuple[int, int] | None) -> None:
    if prev_grid is None:
      return
    self.obs += 1
    diff = grid != prev_grid
    rows = diff.any(axis=1)
    cols = diff.any(axis=0)
    if click is not None and isinstance(click, (tuple, list)) and len(click) == 2:
      cx, cy = int(click[0]), int(click[1])
      if 0 <= cy < 64:
        rows[cy] = False   # a click legitimately changes its own row
      if 0 <= cx < 64:
        cols[cx] = False
    elif isinstance(click, (int, np.integer)) and 0 <= int(click) < 64:
      cols[int(click)] = False   # only an x was known
    self.row_changes += rows
    self.col_changes += cols

  def bands(self) -> dict:
    if self.obs < self.warmup:
      return {"rows": [], "cols": [], "obs": self.obs, "ready": False}
    r = self.row_changes / self.obs
    c = self.col_changes / self.obs
    return {
        "rows": [int(i) for i in np.nonzero(r >= self.ratio)[0]],
        "cols": [int(i) for i in np.nonzero(c >= self.ratio)[0]],
        "obs": self.obs, "ready": True,
    }

  def is_display(self, x: int, y: int) -> bool:
    b = self.bands()
    return bool(y in b["rows"] or x in b["cols"])


# --------------------------------------------------------------------------
# Perception + legible rendering
# --------------------------------------------------------------------------

def perceive(grid: np.ndarray, bands: dict | None = None,
             max_objects: int = 40) -> dict:
  """Full structural read of one board. Cheap enough to run every step.

  Pipeline (order matters):
    1. void  = the value that dominates the outer ring (the mass the board is
               carved from). NOT the mode of the whole grid -- that mistake made
               v4 think the wall mass was floor.
    2. floor = the dominant value that is not the void.
    3. playfield = bbox of the largest connected floor region.
    4. walls = values forming long straight runs; impassable = walls + void.
    5. objects = components that are neither void nor floor.
    6. doorways = gaps in wall lines; anomalies = odd-one-out objects.
  """
  void = border_value(grid)
  outside = grid != void
  if bool(outside.any()):
    open_value = int(np.bincount(grid[outside].reshape(-1)).argmax())
  else:
    open_value = void

  walls = [int(v) for v in wall_values(grid) if int(v) != open_value]
  impassable = sorted(set(walls) | {void})

  full = (0, 0, grid.shape[0] - 1, grid.shape[1] - 1)
  regions = region_map(grid, full, open_value)
  if regions["regions"]:
    top, left, bottom, right = regions["regions"][0]["bbox_y0x0y1x1"]
  else:
    top, left, bottom, right = playfield_bbox(grid)

  objects, labels = find_objects(grid, exclude_values=())
  interesting = [o for o in objects
                 if o.value not in (void, open_value)
                 and o.n_cells < 0.25 * grid.size]

  gaps = wall_gaps(grid, void, (top, left, bottom, right))
  for w in walls[:2]:
    gaps.extend(wall_gaps(grid, w, (top, left, bottom, right)))

  return {
      "playfield_y0x0y1x1": [top, left, bottom, right],
      "void_value": void,
      "background_value": void,
      "open_value": open_value,
      "wall_values": walls,
      "impassable_values": impassable,
      "objects": interesting[:max_objects],
      "n_objects": len(interesting),
      "doorways": gaps[:16],
      "n_doorways": len(gaps),
      "regions": regions,
      "anomalies": odd_one_out(interesting),
      "bands": bands or {"rows": [], "cols": [], "ready": False},
      "labels": labels,
  }


def structure_view(grid: np.ndarray, perception: dict,
                   focus_xy: tuple[int, int] | None = None,
                   side: int = 32, max_objects: int = 12) -> str:
  """A symbol map: the board broken into wall / floor / object / doorway.

  This is the "broken down enough to understand" rendering. Instead of a field
  of hex digits ranked by magnitude the model gets a floor plan:

      #  wall (a value that forms long straight runs)
      .  open floor (the playfield's dominant value)
      A  an object, letters assigned largest-first
      +  a doorway (a gap in a wall line)
      *  the current focus
  """
  wall = set(int(v) for v in (perception.get("impassable_values")
                              or perception["wall_values"]))
  open_v = int(perception["open_value"])
  labels = perception["labels"]
  objs = perception["objects"][:max_objects]
  letters = {o.label: chr(ord("A") + i) for i, o in enumerate(objs)
             if i < 26}
  letter_grid = np.full(grid.shape, "", dtype="<U1")
  for label, ch in letters.items():
    letter_grid[labels == label] = ch

  high = np.full(grid.shape, "", dtype="<U2")   # overlay markers
  for gap in perception["doorways"]:
    if gap["kind"] == "horiz_wall_gap":
      high[gap["y"], gap["mid_x"]] = "+"
    else:
      high[gap["mid_y"], gap["x"]] = "+"
  for a in perception["anomalies"][:4]:
    cx, cy = a["object"]["centroid_xy"]
    high[cy, cx] = "!"
  if focus_xy is not None and all(0 <= v < 64 for v in focus_xy):
    high[focus_xy[1], focus_xy[0]] = "*"

  out: list[str] = []
  step = max(1, 64 // side)
  for y0 in range(0, 64, step):
    row_chars: list[str] = []
    for x0 in range(0, 64, step):
      block_high = high[y0:y0 + step, x0:x0 + step]
      mark = next((m for m in block_high.reshape(-1) if m), "")
      block_letters = letter_grid[y0:y0 + step, x0:x0 + step]
      letter = next((m for m in block_letters.reshape(-1) if m), "")
      block_vals = grid[y0:y0 + step, x0:x0 + step]
      if mark:
        row_chars.append(mark)
      elif letter:
        row_chars.append(letter)
      elif np.isin(block_vals, list(wall)).any():
        row_chars.append("#")
      elif (block_vals == open_v).any():
        row_chars.append(".")
      else:
        row_chars.append("o")
    out.append("".join(row_chars))
  return "\n".join(out)


def candidate_targets(perception: dict, visited: set,
                      focus_xy: tuple[int, int] | None = None,
                      k: int = 6, edge_margin: int = EDGE_MARGIN
                      ) -> list[dict]:
  """Structurally-derived aims, each with a stated reason.

  This replaces the old brightness ranking (``top_probes``), which ordered cells
  by palette value -- "brightest" meant "largest colour index", so the agent
  chased an arbitrary tile. Ranked here by what the structure means:

    0 anomaly        the odd-one-out object (ARC's usual instigator)
    1 doorway        a gap in a wall line: a topology change
    2 hollow_inside  the interior of a hollow box (a container to fill)
    3 frontier       unexplored floor in the largest reachable region

  Display bands (HUD rows/cols) and the outer edge are never offered as
  targets: that is the trap that produced v4's y=63 fixation.
  """
  bands = perception.get("bands") or {}
  rows = set(int(r) for r in (bands.get("rows") or []))
  cols = set(int(c) for c in (bands.get("cols") or []))
  visited = visited or set()

  def blocked(x: int, y: int) -> bool:
    if x in cols or y in rows:
      return True
    if (x < edge_margin or y < edge_margin
        or x > 63 - edge_margin or y > 63 - edge_margin):
      return True
    return (x, y) in visited

  out: list[dict] = []
  seen: set[tuple[int, int]] = set()

  def add(x, y, kind: str, why: str, prio: int) -> None:
    x, y = int(max(0, min(63, x))), int(max(0, min(63, y)))
    if blocked(x, y) or (x, y) in seen:
      return
    seen.add((x, y))
    out.append({"x": x, "y": y, "kind": kind, "why": why, "priority": prio})

  for a in perception["anomalies"]:
    o = a["object"]
    add(o["centroid_xy"][0], o["centroid_xy"][1], "anomaly",
        f"odd-one-out object {o['id']} (value {o['value']}, {o['cells']} cells, "
        f"bbox {o['bbox_y0x0y1x1']}): {'; '.join(a['reasons'])}", 0)

  for g in perception["doorways"]:
    if g["kind"] == "horiz_wall_gap":
      add(g["mid_x"], g["y"], "doorway",
          f"gap in a horizontal wall at row {g['y']} (x {g['x0']}..{g['x1']}): "
          f"a doorway, so interacting here can change the maze topology", 1)
    else:
      add(g["x"], g["mid_y"], "doorway",
          f"gap in a vertical wall at column {g['x']} (y {g['y0']}..{g['y1']})", 1)

  for o in perception["objects"]:
    if (o.fill_ratio < 0.6 and o.n_cells >= 8
        and o.width >= 4 and o.height >= 4):
      add(o.centroid[0], o.centroid[1], "hollow_interior",
          f"interior of hollow box {o.label if hasattr(o, 'label') else o['id']} "
          f"({o.width}x{o.height}, fill {o.fill_ratio}) - a container, not a "
          f"solid", 2)

  # Frontier: unexplored floor inside the largest reachable region.
  regions = perception.get("regions") or {}
  labels = regions.get("labels")
  top_regions = regions.get("regions") or []
  if labels is not None and top_regions:
    grown = np.nonzero(labels == top_regions[0]["region"])
    if len(grown) == 2 and grown[0].size:
      ys, xs = grown
      if focus_xy is not None:
        order = np.argsort((xs - focus_xy[0]) ** 2 + (ys - focus_xy[1]) ** 2)
      else:
        order = np.arange(ys.size)
      added = 0
      for i in order:
        add(int(xs[i]), int(ys[i]), "frontier",
            f"unexplored floor in the largest reachable region "
            f"({top_regions[0]['cells']} cells, "
            f"bbox {top_regions[0]['bbox_y0x0y1x1']})", 3)
        added += 1
        if added >= 2:
          break

  out.sort(key=lambda t: t["priority"])
  return out[:k]


def describe(perception: dict, max_objects: int = 10) -> dict:
  """JSON-safe structural summary for the somatic card."""
  regions = perception.get("regions") or {}
  return {
      "playfield_y0x0y1x1": perception["playfield_y0x0y1x1"],
      "open_value": perception["open_value"],
      "void_value": perception.get("void_value", perception["background_value"]),
      "background_value": perception["background_value"],
      "wall_values": perception["wall_values"],
      "impassable_values": perception.get("impassable_values",
                                          perception["wall_values"]),
      "n_objects": perception["n_objects"],
      "n_doorways": perception["n_doorways"],
      "objects_largest_first": [
          o.as_dict() for o in perception["objects"][:max_objects]
      ],
      "doorways": perception["doorways"][:6],
      "largest_regions": regions.get("regions", [])[:4],
      "anomalies": perception["anomalies"][:4],
      "display_bands": {
          "rows": (perception.get("bands") or {}).get("rows", []),
          "cols": (perception.get("bands") or {}).get("cols", []),
          "ready": (perception.get("bands") or {}).get("ready", False),
          "meaning": ("rows/cols that change on almost every action regardless "
                      "of where you click: a HUD/status display, NOT "
                      "playfield. Never target these"),
      },
      "legend": {
          "#": "wall", ".": "open floor", "A-Z": "object (largest first)",
          "+": "doorway (gap in a wall)", "!": "odd-one-out object",
          "*": "current focus", "o": "other/unclassified",
      },
  }


# --------------------------------------------------------------------------
# CLI: inspect the structure of a real board
# --------------------------------------------------------------------------

def settled(frame) -> np.ndarray:
  """Collapsed int grid (layer max) -- the repo's frame convention."""
  if not frame:
    return np.zeros((64, 64), dtype=np.int64)
  g = np.asarray(frame[0], dtype=np.int64)
  for layer in frame[1:]:
    g = np.maximum(g, np.asarray(layer, dtype=np.int64))
  if g.ndim == 3:
    g = g.max(axis=2)
  return g.reshape(64, 64)


def _env_dir() -> str:
  return os.environ.get(
      "ARC_ENV_DIR",
      "/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files",
  )


def main() -> None:
  ap = argparse.ArgumentParser(description="ARC-AGI-3 geometric perception.")
  ap.add_argument("--game", default="cd82")
  ap.add_argument("--steps", type=int, default=12,
                  help="actions to probe (with --probe)")
  ap.add_argument("--probe", action="store_true",
                  help="step the game to exercise live HUD-band detection")
  ap.add_argument("--side", type=int, default=32, help="structure-view size")
  args = ap.parse_args()

  from arc_agi import Arcade, OperationMode
  from arcengine import GameAction

  arcade = Arcade(operation_mode=OperationMode.OFFLINE,
                  environments_dir=_env_dir())
  env = arcade.make(args.game)
  obs = env.reset()
  grid = settled(obs.frame)
  tracker = BandTracker()

  print(f"{args.game}: available_actions={obs.available_actions} "
        f"levels={obs.levels_completed}/{obs.win_levels}")

  def report(g: np.ndarray, focus=None, visited=None, title: str = "") -> dict:
    p = perceive(g, bands=tracker.bands())
    print(f"\n--- {title} ---")
    print(structure_view(g, p, focus_xy=focus, side=args.side))
    d = describe(p)
    print(f"open_value={d['open_value']} background={d['background_value']} "
          f"walls={d['wall_values']} objects={d['n_objects']} "
          f"doorways={d['n_doorways']} playfield={d['playfield_y0x0y1x1']}")
    for o in d["objects_largest_first"][:5]:
      print(f"  {o['id']:>4} value={o['value']:<2} cells={o['cells']:<4} "
            f"bbox={o['bbox_y0x0y1x1']} centroid={o['centroid_xy']} "
            f"rect={o['rect']} fill={o['fill']}")
    for a in d["anomalies"][:3]:
      print(f"  !! odd-one-out {a['object']['id']}: {a['reasons']}")
    for t in candidate_targets(p, visited or set(), focus_xy=focus, k=6):
      print(f"  -> [{t['kind']:<16}] ({t['x']:>2},{t['y']:>2}) {t['why'][:96]}")
    if d["display_bands"]["rows"] or d["display_bands"]["cols"]:
      print(f"  HUD bands: rows={d['display_bands']['rows']} "
            f"cols={d['display_bands']['cols']}")
    return p

  report(grid, title="initial board")

  if args.probe:
    prev = grid
    visited: set = set()
    plan = [1, 2, 3, 4, 5, 6, 6, 6, 1, 3, 5, 6]
    for t in range(args.steps):
      aid = plan[t % len(plan)]
      data = ({"x": 12 + (t * 7) % 40, "y": 8 + (t * 5) % 44}
              if aid == 6 else None)
      nxt = env.step(GameAction.from_id(aid), data=data)
      if nxt is None:
        break
      obs = nxt
      g = settled(obs.frame)
      tracker.observe(prev, g, (data["x"], data["y"]) if data else None)
      if data:
        visited.add((data["x"], data["y"]))
      prev = g
      b = tracker.bands()
      print(f"\nstep {t}: ACTION{aid} {data or ''} "
            f"changed={int(np.count_nonzero(g != grid))} "
            f"bands_ready={b['ready']} rows={b['rows']} cols={b['cols']}")
      if t == args.steps - 1:
        report(g, focus=(data or {}).get("x") and (data["x"], data["y"])
               or None, visited=visited,
               title=f"after {args.steps} probed actions")

  print(f"\njson summary:\n{json.dumps(describe(perceive(grid, tracker.bands())), indent=2)[:1200]}")


if __name__ == "__main__":
  main()
