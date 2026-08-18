# Rebis language paper

For current syntax and practice, start with the repository [README](../README.md)
and [agent authoring guide](../docs/AGENT_GUIDE.md). This paper explains the
design argument; it is not the normative syntax reference.
For a concise visual introduction, use the
[25-slide presentation](../presentation/rebis-philosophy.pdf).

For the language itself in one sitting, read
[Rebis in Brief](rebis-in-brief.pdf): 25 pages, ten full-page figures, the
complete alphabet, the cost model, and the boundaries — no appendices.

The comprehensive treatment is
[Rebis: Semantics, Expansion, and Large Agent Systems](rebis-systems-paper.pdf),
a generated technical monograph with parser-checked worked systems and the
normative language, host, library, API, and authoring appendices.

This directory is the editable, reproducible source for the Rebis paper.
Everything is local and code-native: semantic HTML, print CSS, and SVG figures.
No rasterized whiteboard image or remote web asset is required to build it.

## Build

From the repository root:

```bash
./paper/build.sh
./paper/build-mini-paper.sh
./paper/build-systems-paper.sh
```

The default output is `paper/paper.pdf`. To write elsewhere:

```bash
./paper/build.sh /tmp/rebis-paper.pdf
```

The script prefers `WEASYPRINT` when set, then a `weasyprint` on `PATH`, then
the local research-environment renderer at
`/home/facu/code/ra/.venv/bin/weasyprint`. Chromium and Google Chrome are
fallbacks. The known local renderer is WeasyPrint 66.0.

To force a renderer:

```bash
WEASYPRINT=/path/to/weasyprint ./paper/build.sh
```

## Sources

- `paper.html` — semantic paper source and formal specification narrative.
- `paper.css` — screen and A4 print styles, running headings, and page layout.
- `assets/05_agent_architecture.svg` — scouts, mediator, and arrow judge.
- `assets/06_mandala_editor.svg` — integrated editor and mandala projection.
- `assets/07_subsystem_mandala.svg` — recursive production and authority rings.
- `assets/08_healing_cycle.svg` — bounded fault recovery state machine.
- `assets/09_rewrite_transaction.svg` — isolated rewrite and adoption boundary.
- `assets/10_federation.svg` — programs past the size one program can hold.
- `assets/11_alphabet.svg` — every written form on one page.
- `assets/12_cost_from_the_page.svg` — which forms add calls and which are free.
- `assets/13_modalities.svg` — route, thought placement, and effort as three axes.
- `assets/14_four_marks.svg` — the four shapes the notation is built from.
- `assets/15_purity_contract.svg` — exactly what a model receives.
- `assets/16_two_readings.svg` — the calculus and the execution over one syntax.
- `mini-paper.md` — the short paper: the language, compressed, figure-first.
- `mini-paper.css` — the same page design without appendix rules.
- `build-mini-paper.py` — assembles the short paper.
- `mdpaper.py` — the markdown subset both papers are written in.
- `rebis-in-brief.pdf` — generated 25-page short paper.
- `systems-paper.md` — technical monograph source with executable listings.
- `systems-paper.css` — full-page A4 diagrams and monograph typography.
- `build-systems-paper.py` — assembles the paper and normative appendices.
- `check-listings.py` — checks every fenced Rebis listing in both papers.
- `rebis-systems-paper.pdf` — generated 81-page technical monograph.
- `paper.pdf` — derived print artifact; regenerate after source changes.

## Claim discipline

The paper distinguishes software guarantees from planned measurements. It does
not invent benchmark results. Worked set calculations are derivations from the
listed finite fixtures; any host transcript that cannot yet be produced by the
reference binary is explicitly labeled illustrative.

The normative names are Rebis, `rebis_lang`, and the `rebis` command. “Mirror”
appears only for the compatible KAOS command and myth gate spelling.

## Validation

The build script checks that every source asset exists and that the renderer
produces a non-empty PDF. Repository checks should additionally include:

```bash
cargo test --all-features
python3 - <<'PY'
import xml.etree.ElementTree as ET
from pathlib import Path
for svg in sorted(Path("paper/assets").glob("*.svg")):
    ET.parse(svg)
    print("valid XML:", svg)
PY
```

HTML and CSS are the source of truth even when renderer metadata makes two PDF
files differ byte-for-byte.
