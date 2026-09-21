#!/usr/bin/env python3
"""arc_code_volume.py: push the ENTIRE project corpus to the persistent volume.

Volume `arc-project-code` is mounted at /root/lib by every Modal app in this
project (harness, GPU server). This syncs the whole recurrent-d3-gatea1
directory -- every file, no skips, no size caps -- so the volume mirrors the
local repo exactly: code, research notes, notebooks, trial artifacts, models.

    modal run arc_code_volume.py     # full sync + report of what's on it
"""

from pathlib import Path

import modal

code_vol = modal.Volume.from_name("arc-project-code", create_if_missing=True)
PROJECT = Path(__file__).parent

app = modal.App("arc-code-volume")

# Mount the whole project directory into the writer container (one shot,
# no per-file scripting), then copy it onto the volume.
image = modal.Image.debian_slim(python_version="3.12").add_local_dir(
    str(PROJECT), "/src"
)


@app.function(image=image, volumes={"/root/lib": code_vol}, timeout=1800)
def sync_all() -> dict:
  import shutil
  from pathlib import Path as P

  src, dst = P("/src"), P("/root/lib")
  shutil.copytree(src, dst, dirs_exist_ok=True)

  files = [p for p in dst.rglob("*") if p.is_file()]
  total = sum(p.stat().st_size for p in files)
  by_top: dict[str, int] = {}
  for p in files:
    rel = p.relative_to(dst)
    key = rel.parts[0] if len(rel.parts) > 1 else "(root)"
    by_top[key] = by_top.get(key, 0) + 1

  print(f"\nvolume /root/lib: {len(files)} files, {total / 1024 / 1024:.1f} MiB")
  for k in sorted(by_top):
    print(f"  {k:32s} {by_top[k]:4d} files")
  return {"files": len(files), "bytes": total}


@app.local_entrypoint()
def main():
  print(f"⬆️  syncing ENTIRE corpus from {PROJECT} to volume 'arc-project-code'...")
  stats = sync_all.remote()
  print(f"✅ corpus on volume: {stats['files']} files, "
        f"{stats['bytes'] / 1024 / 1024:.1f} MiB")
