#!/usr/bin/env python3
"""Pack big chunks of the experiment into a tarball for a Modal volume.

Includes:
  - all local ARC-AGI-3 environment files (real games)
  - the offline reservoir agent + brain/binaural core scripts
  - research notes + checklist + scrap yard
  - trial logs

Output: dist/modal_volume_<timestamp>.tar.gz (dist/ is git-ignored).
"""

from __future__ import annotations

import io
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
ARC_ENVS = Path("/home/ai-conceptions/workspace/kaggle_arc_agi3/environment_files")


def _warn_missing(path: Path) -> None:
    if not path.exists():
        print(f"  [WARN] missing: {path}")


def build_tarball() -> Path:
    DIST.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = DIST / f"modal_volume_{ts}.tar.gz"

    # (source_path, arcname_in_tar)
    entries: list[tuple[Path, str]] = []

    def add_dir(src: Path, arc: str) -> None:
        if src.is_dir():
            entries.append((src, arc))

    # 1. real ARC environments (big chunk)
    add_dir(ARC_ENVS, "environment_files")
    # 2. core scripts
    for name in [
        "arc_reservoir_agent.py",
        "arc_cognitive_bridge.py",
        "arc_spectral_agency.py",

        "cognitive_bridge_smoke.py",

        "binaural_interface.py",
        "brain_layer.py",
        "arc_jepa_poc.py",
        "arc_kaggle_test.py",
        "requirements-optional.txt",
        "arc_spatial_orphans.py",
        "reservoirpy_compat_smoke.py",
        "reservoirpy_corridor_comparison.py",
        "model_line_summary.py",
    ]:
        p = ROOT / name

        _warn_missing(p)
        entries.append((p, name))
    # 3. research + checklist + scrap yard + trials
    add_dir(ROOT / "research", "research")
    add_dir(ROOT / "scrap_yard", "scrap_yard")
    add_dir(ROOT / "brain_integration_trials", "brain_integration_trials")
    for name in ["PROGRESS_BACKBONE_CHECKLIST.md", "README.md", "BASELINE_AND_SWEEP.md",
                 "RESERVOIR_SYMBOLIC.wl", "active_reservoir_params.json"]:
        p = ROOT / name
        _warn_missing(p)
        entries.append((p, name))

    total_in = 0
    n_files = 0
    with tarfile.open(out, "w:gz") as tf:
        for src, arc in entries:
            if src.is_dir():
                for f in src.rglob("*"):
                    if f.is_file():
                        _add(tf, f, f"{arc}/{f.relative_to(src)}")
                        total_in += f.stat().st_size
                        n_files += 1
            elif src.is_file():
                _add(tf, src, arc)
                total_in += src.stat().st_size
                n_files += 1

    size_mb = out.stat().st_size / 1e6
    print(f"[modal_volume_pack] wrote {out}")
    print(f"  files: {n_files}; uncompressed: {total_in/1e6:.1f} MB; "
          f"tarball: {size_mb:.1f} MB")
    return out


def _add(tf: tarfile.TarFile, src: Path, arcname: str) -> None:
    info = tf.gettarinfo(str(src), arcname)
    info.mode = (info.mode & 0o7777) | 0o644
    with open(src, "rb") as fh:
        tf.addfile(info, fh)


if __name__ == "__main__":
    out = build_tarball()
    print(f"Modal volume tarball ready: {out}")
    sys.exit(0)
