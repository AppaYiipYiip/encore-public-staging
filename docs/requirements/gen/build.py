"""Regenerates every area page that has a generator here, then the coverage page, then lints.

    python gen/build.py            (from docs/requirements, or anywhere)

Two pages have no generator and are edited by hand: req-playlist.html (lists and playlists) and req-jam.html (Jam). Their HTML is the source.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AREAS = ["soc", "grp", "dld", "plr", "src", "onb", "acc", "brw", "imp", "set", "hst", "srv", "clt", "rec", "ins", "vis", "research", "architecture", "contributors", "roadmap_rework"]
for a in AREAS:
    subprocess.run([sys.executable, os.path.join(HERE, (f"area_{a}.py" if a not in ("research", "architecture", "contributors", "roadmap_rework") else f"{a}.py"))], check=True, cwd=HERE)
subprocess.run([sys.executable, os.path.join(HERE, "cov.py")], check=True, cwd=HERE)
subprocess.run([sys.executable, os.path.join(HERE, "atlas.py")], check=True, cwd=HERE)
subprocess.run([sys.executable, os.path.join(HERE, "ranges.py")], check=True, cwd=HERE)
subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(HERE), "check.py")], check=True)
