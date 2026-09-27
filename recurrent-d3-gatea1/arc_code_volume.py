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
# no per-file scripting), then copy it onto the volume. The springboard module
# lives OUTSIDE the project dir and is included explicitly.
image = modal.Image.debian_slim(python_version="3.12").add_local_dir(
    str(PROJECT), "/src"
).add_local_file(
    "/home/ai-conceptions/workspace/springboard/reservoir_springboard.py",
    "/src_springboard/reservoir_springboard.py",
)

# NEVER persist these on the volume. A persistent volume is not a secret
# boundary; runtime credentials belong in Modal Secrets. The sync deletes any
# match from the volume after copying (and reports what it removed).
DENYLIST = [
    ".env", ".env.*", "*.pem", "*.key", "credentials.json", "token.json",
    "service_account*.json", "__pycache__", "*.pyc", ".ipynb_checkpoints",
]


@app.function(image=image, volumes={"/root/lib": code_vol}, timeout=1800)
def sync_all() -> dict:
  import fnmatch
  import shutil
  from pathlib import Path as P

  src, dst = P("/src"), P("/root/lib")
  shutil.copytree(src, dst, dirs_exist_ok=True)
  # Springboard module lives outside the project dir; place it at volume root.
  sb_src = P("/src_springboard/reservoir_springboard.py")
  if sb_src.exists():
    shutil.copy(sb_src, P("/root/lib/reservoir_springboard.py"))

  # Strip denylisted files/dirs from the volume.
  matches = [
      p for p in dst.rglob("*")
      if any(fnmatch.fnmatch(p.name, pat) or fnmatch.fnmatch(str(p.relative_to(dst)), pat)
             for pat in DENYLIST)
  ]
  removed = []
  for p in matches:
    try:
      if p.is_dir():
        shutil.rmtree(p, ignore_errors=True)
      else:
        p.unlink()
      removed.append(str(p.relative_to(dst)))
    except FileNotFoundError:
      pass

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
  if removed:
    print(f"  🔒 denylist removed from volume: {removed[:10]}"
          f"{' (+more)' if len(removed) > 10 else ''}")
  return {"files": len(files), "bytes": total, "removed": len(removed)}


@app.local_entrypoint()
def main():
  print(f"⬆️  syncing ENTIRE corpus from {PROJECT} to volume 'arc-project-code'...")
  stats = sync_all.remote()
  print(f"✅ corpus on volume: {stats['files']} files, "
        f"{stats['bytes'] / 1024 / 1024:.1f} MiB")
