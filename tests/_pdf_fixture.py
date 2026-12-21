"""Fixture compartida de las pruebas de FUNC-05.2 (no es una prueba: no coincide con `test*.py`).

Imprime el HTML de oro de FUNC-05.1 con el Edge instalado **una sola vez** por
proceso de pruebas y lo cachea en memoria. Si Edge no está, `EDGE` es `None` y
las pruebas que lo necesitan se omiten (se informan como omitidas, no como PASS).
"""

import copy
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import pdf_build  # noqa: E402
import pdf_inspect  # noqa: E402

GOLD_HTML = os.path.join(ROOT, "examples", "synthetic-extended-report.html")
GOLD_PLAN = os.path.join(ROOT, "examples", "synthetic-extended-layout-plan.json")
EDGE = pdf_build.find_edge()

_cache: dict = {}


def render_pdf(html_text: str) -> bytes:
    """HTML (texto) → bytes del PDF con Edge, en un directorio temporal que se borra."""
    work = tempfile.mkdtemp(prefix="pdftest-")
    try:
        src, dst = os.path.join(work, "r.html"), os.path.join(work, "r.pdf")
        with open(src, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(html_text)
        pdf_build.print_to_pdf(EDGE, src, dst)
        with open(dst, "rb") as fh:
            return fh.read()
    finally:
        shutil.rmtree(work, ignore_errors=True)


def gold_html() -> str:
    with open(GOLD_HTML, encoding="utf-8") as fh:
        return fh.read()


def gold_pdf() -> bytes:
    if "pdf" not in _cache:
        _cache["pdf"] = render_pdf(gold_html())
    return _cache["pdf"]


def gold_inspected() -> dict:
    if "ins" not in _cache:
        _cache["ins"] = pdf_inspect.inspect_pdf(gold_pdf())
    return copy.deepcopy(_cache["ins"])


def results(doc: dict, pdf: dict, expected=8, repeat=None) -> dict:
    return {r["id"]: r for r in pdf_build.run_checks(doc, pdf, expected, repeat)}
