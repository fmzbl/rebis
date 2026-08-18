#!/usr/bin/env python3
"""Extract every Rebis listing in the systems paper and parse it with the CLI."""
from pathlib import Path
import re, subprocess, tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "paper" / "systems-paper.md").read_text()
programs = re.findall(r"```rebis\n(.*?)\n```", source, flags=re.S)
if not programs:
    raise SystemExit("systems paper contains no Rebis listings")
subprocess.run(["cargo", "build", "--quiet", "--bin", "rebis"], cwd=root, check=True)
binary = root / "target" / "debug" / "rebis"
with tempfile.TemporaryDirectory(prefix="rebis-paper-") as tmp:
    for index, program in enumerate(programs, 1):
        path = Path(tmp) / f"listing-{index:02}.rebis"
        path.write_text(program)
        subprocess.run([binary, "check", path], cwd=root, check=True,
                       stdout=subprocess.DEVNULL)
print(f"systems paper: {len(programs)} Rebis listings parse")
