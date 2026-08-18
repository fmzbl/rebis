#!/usr/bin/env python3
"""Assemble the short paper.

One source file and no appendices, which is the whole difference from
`build-systems-paper.py`: this paper is meant to be read straight through, so
it carries the language and nothing normative. Both builders share
`mdpaper.markdown`, so the two papers cannot drift into different dialects of
the same notation.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mdpaper import markdown  # noqa: E402

paper = Path(__file__).resolve().parent
body = markdown((paper / "mini-paper.md").read_text())
document = f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Rebis in Brief</title>
<link rel="stylesheet" href="mini-paper.css"></head><body><article>{body}</article></body></html>'''
output = Path(sys.argv[1]) if len(sys.argv) > 1 else paper / "mini-paper.html"
output.write_text(document)
print(output)
