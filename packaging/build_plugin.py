#!/usr/bin/env python3
"""Genera la carpeta del plugin para el directorio de Claude (`plugin/corporate-editorial-reports/`).

El directorio y los marketplaces leen un repositorio: el plugin tiene que estar versionado. No se edita a mano; sale de
las mismas fuentes que el ZIP (`build_package.py`, variante sin ejemplos) y lleva su `MANIFEST.sha256`.

Uso: python -I -B -X utf8 packaging/build_plugin.py            (escribe)
     python -I -B -X utf8 packaging/build_plugin.py --check    (sale 1 si la carpeta no coincide con las fuentes)
"""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_package as bp  # noqa: E402

PLUGIN = bp.ROOT / "plugin" / bp.NAME
AUTHOR = "Wincenth Matthews Muñoz"
REPOSITORY = "https://github.com/Riuryk90/corporate-editorial-reports"
MANIFEST = {
    "name": bp.NAME,
    "displayName": "Corporate Editorial Reports",
    "version": "1.0.0",
    "description": "Turns your own data and a plain-language request into a Spanish-language editorial report "
                   "(landscape A4 or US Letter, HTML and PDF) with recalculated, traceable figures. "
                   "A person reviews and approves it.",
    "author": {"name": AUTHOR, "url": "https://github.com/Riuryk90"},
    "homepage": "https://riuryk90.github.io/corporate-editorial-reports/",
    "repository": REPOSITORY,
    "license": "MIT",
    "keywords": ["report", "benchmark", "financial-statements", "editorial", "pdf", "spanish"],
}
README = f"""# Corporate Editorial Reports

Developed by **{AUTHOR}**. MIT license.

A skill that turns your own data (TXT, CSV, XLSX, JSON, DOCX; PDF through a transcription you confirm) and a
plain-language request into a corporate editorial report: cover, executive summary, one question per page, charts and
tables, in landscape A4 or US Letter. Reports are written in **Spanish**. The figures are recalculated and traceable;
the report stays a draft until a person reviews and approves it.

*En español:* convierte sus datos y un pedido en lenguaje natural en un informe editorial horizontal, con cifras
recalculadas. Queda en borrador hasta que una persona lo revise y apruebe.

## Install

In Claude Code:

    /plugin install {bp.NAME} --marketplace Riuryk90/{bp.NAME}

In claude.ai: **Plugins > Add > Add marketplace**, with {REPOSITORY}.

## What it runs, reads and writes

- Local Python scripts from this folder (standard library only; Pillow is used if present, to resize photos).
- A Chromium-based browser already installed on the machine (Microsoft Edge, or the one named in `REPORT_EDGE`), run
  headless with a temporary profile, to print the PDF and measure the pages. The scripts install nothing; in a disposable
  sandbox without the Noto fonts, Claude may add them to avoid clipped labels.
- It reads the files you give it and writes to the output folder you choose and to the system temporary directory.
- The scripts make no network requests and send no data anywhere. Claude itself reads what you attach, as in any
  conversation.

## Requirements and tested environments

Python 3.12 or later. Without a browser you get HTML only, and a report with charts cannot be approved.

- Windows 11 with Microsoft Edge: tested.
- claude.ai code execution (Linux, Chromium): one run by the author, a report without photographs.
- macOS, other hosts and automatic activation: not tested.

The claim checks are lexical: they verify arithmetic and declared comparisons, not whether your source data or the
interpretation is true. Limits, in Spanish: `skills/{bp.NAME}/references/LIMITATIONS.md`.

Documentation: {MANIFEST["homepage"]} · Source: {REPOSITORY}
"""


def generate(dest: Path) -> None:
    bp.build(dest / "skills", sin_ejemplos=True)
    (dest / ".claude-plugin").mkdir(parents=True, exist_ok=True)
    (dest / ".claude-plugin" / "plugin.json").write_text(
        json.dumps(MANIFEST, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    (dest / "README.md").write_text(README, encoding="utf-8", newline="\n")
    (dest / "LICENSE").write_bytes(bp.payload("LICENSE"))
    (dest / ".claude-plugin" / "icon.png").write_bytes((bp.ROOT / "docs" / "brand" / "icon.png").read_bytes())


def snapshot(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): bp.canonical(p.read_bytes())
            for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts}


def differences(folder: Path = PLUGIN) -> list:
    with tempfile.TemporaryDirectory() as temporary:
        expected_dir = Path(temporary) / bp.NAME
        generate(expected_dir)
        expected = snapshot(expected_dir)
    actual = snapshot(folder) if folder.is_dir() else {}
    return sorted(n for n in expected.keys() | actual.keys() if expected.get(n) != actual.get(n))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args(argv).check:
        changed = differences()
        print("plugin al día" if not changed else f"el plugin no coincide con las fuentes: {changed}")
        return 1 if changed else 0
    if PLUGIN.exists():
        shutil.rmtree(PLUGIN)
    generate(PLUGIN)
    print(f"plugin: {len(snapshot(PLUGIN))} archivos en {PLUGIN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
