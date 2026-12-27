#!/usr/bin/env python3
"""HTML multipágina (FUNC-05.1) → PDF con Edge/Chromium instalado + comprobaciones (FUNC-05.2).

**[PROPUESTO] · preliminar.** Imprime `report.html` con el Edge ya instalado
(modo headless, sin red, sin instalar nada), inspecciona el PDF resultante con
`pdf_inspect.py` y escribe, solo dentro de `--out` y solo estos dos archivos:

- `report.pdf`        el PDF (no determinista byte a byte: Chromium escribe la fecha de creación);
- `pdf-report.json`   resultados PASS/FAIL/BLOCKED/NOT_TESTED/N/A con medidas y limitaciones.

**No aprueba informes**: un código de salida `0` significa «PDF generado, sin
fallos bloqueantes», no «informe aprobado». Los resultados FAIL se registran
tal cual y se clasifican como bloqueantes o no bloqueantes; nunca se convierten
en PASS. Los criterios son de este bloque (provisionales), no normas del producto.

Códigos de salida:
  0  PDF generado, sin fallos bloqueantes (no significa aprobado);
     Integridad (CER-MACRO-02): si junto al HTML hay un `build-report.json` (o se indica con --build-report), el HTML y el
     plan deben coincidir con sus huellas; si no, se rechaza (exit 1), se escribe `pdf-report.json` y **no** se escribe PDF.
  1  hay fallos bloqueantes (el PDF se escribe para poder inspeccionarlo) o, con
     --strict, cualquier FAIL; solo se escribe si el PDF se pudo leer;
  2  el HTML no es un informe de FUNC-05.1 utilizable (no se escribe nada);
  3  error de lectura/uso, Edge no encontrado o sin respuesta (no se escribe nada);
  4  error interno (defecto; sin trazas ni datos de entrada).
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from html.parser import HTMLParser

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:  # con `python -I` el directorio del script no entra en sys.path
    sys.path.insert(0, _HERE)

import layout_html  # noqa: E402
import pdf_inspect  # noqa: E402

BUILDER = {"name": "pdf-build", "version": "0.1.0", "status": "proposed"}
OUTPUT_NAMES = ("report.pdf", "pdf-report.json")
MAX_HTML_BYTES = 8 * 1024 * 1024
EDGE_TIMEOUT_S = 90

# Criterios provisionales de este bloque (no son normas del producto).
A4_PT = (595.2756, 841.8898)
A4_TOLERANCE_PT = 1.0
BODY_BOTTOM_MM = 22.0  # coincide con `.body{bottom:22mm}` del CSS de layout_html
MM_PT = 72.0 / 25.4

# Licencias conocidas de las familias que la maquetación puede usar. Procedencia: tabla `name`
# de los archivos locales leídos en solo lectura; no hay certificado independiente.
KNOWN_FONT_LICENSES = {
    "NotoSans": "SIL Open Font License 1.1",
    "NotoSerif": "SIL Open Font License 1.1",
    "DejaVuSans": "Licencia de las fuentes DejaVu (Bitstream Vera, dominio libre en las modificaciones)",
    "DejaVuSerif": "Licencia de las fuentes DejaVu (Bitstream Vera, dominio libre en las modificaciones)",
}
# ID-01: familias del catálogo de identidad (misma procedencia: tabla `name` de los archivos locales).
KNOWN_FONT_LICENSES.update(layout_html.idn.FONT_LICENSES_BY_PDF_FAMILY)
# Serif del estilo predeterminado (`premium`): los siete nombres PostScript de «Linux Libertine G» instalados. Doble licencia
# declarada por su autor en la tabla `name` de cada archivo y en el LICENCE.txt de CTAN; Debian la anota como GPL-2+ con
# excepción tipográfica y OFL-1.1.
KNOWN_FONT_LICENSES.update(dict.fromkeys(
    ("LinuxLibertineG", "LinuxLibertineGB", "LinuxLibertineGI", "LinuxLibertineGBI", "LinuxLibertineGZ",
     "LinuxLibertineGZI", "LinuxLibertineDG"), "GPL-2+ con excepción tipográfica, o SIL Open Font License 1.1"))

EDGE_CANDIDATES = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
)


class _Exit(Exception):
    def __init__(self, code: int, message: str, payload: dict | None = None):
        super().__init__(message)
        self.code, self.message, self.payload = code, message, payload


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write(f"Uso incorrecto: {message}\n")
        raise SystemExit(3)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------------ HTML
class _PageText(HTMLParser):
    """Texto visible por `section.page`, kind de cada página y texto por bloque."""

    SKIP = {"style", "script", "title", "desc"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pages: list[dict] = []
        self.title = ""
        self.identity_fonts = None  # ID-01: `<meta name="identity-fonts" content="body=Familia;heading=Familia">`
        self._skip = 0
        self._stack: list[tuple[str, dict]] = []
        self._in_title = False
        self._title_done = False
        self._ol: list[int] = []
        self._open_blocks: list[tuple[int, dict]] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title" and not self._title_done and not self.pages:
            self._in_title = True
        if tag == "meta" and a.get("name") == "identity-fonts":
            self.identity_fonts = dict(kv.split("=", 1) for kv in (a.get("content") or "").split(";") if "=" in kv)
        if tag == "ol":
            self._ol.append(0)
        if tag == "li" and self._ol:  # el marcador de una lista ordenada se dibuja, aunque no sea texto del HTML
            self._ol[-1] += 1
            self._text(f"{self._ol[-1]}.")
        if tag in self.SKIP:
            self._skip += 1
        if tag == "section" and "page" in (a.get("class") or "").split():
            self.pages.append({"id": a.get("id"), "kind": a.get("data-kind"), "text": [], "blocks": {}})
        if tag in ("meta", "br", "hr", "img", "input", "link", "line", "circle", "rect", "polyline"):
            return
        self._stack.append((tag, a))
        if "data-block-id" in a and self.pages:
            blk = {"id": a["data-block-id"], "text": []}
            self.pages[-1]["blocks"].setdefault(a["data-block-id"], []).append(blk)
            self._open_blocks.append((len(self._stack), blk))

    def handle_endtag(self, tag):
        if tag == "title" and self._in_title:
            self._in_title = False
            self._title_done = True
        if tag == "ol" and self._ol:
            self._ol.pop()
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
        while self._stack:
            t, _ = self._stack.pop()
            while self._open_blocks and self._open_blocks[-1][0] > len(self._stack):
                self._open_blocks.pop()
            if t == tag:
                break

    def _text(self, data):
        if self._skip or not self.pages:
            return
        self.pages[-1]["text"].append(data)
        for _, blk in self._open_blocks:
            blk["text"].append(data)

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        self._text(data)


def parse_html(html: str) -> dict:
    p = _PageText()
    p.feed(html)
    p.close()
    return {"title": p.title.strip(), "pages": p.pages, "identity_fonts": p.identity_fonts}


def norm_chars(text: str) -> str:
    """Sin espacios (incluye NBSP/NNBSP), NFKC (ligaduras) y sin distinguir mayúsculas."""
    t = unicodedata.normalize("NFKC", text).casefold()
    return "".join(ch for ch in t if not ch.isspace())


NUM_RE = re.compile(r"(?<![\w.,\-])\d+(?:[.,]\d+)*")


def numbers(text: str) -> collections.Counter:
    return collections.Counter(NUM_RE.findall(unicodedata.normalize("NFKC", text).replace("\u202f", " ").replace("\xa0", " ")))


# ------------------------------------------------------------------ Edge
def find_edge() -> str | None:
    env = os.environ.get("REPORT_EDGE")
    for cand in ((env,) if env else ()) + EDGE_CANDIDATES:
        if cand and os.path.isfile(cand):
            return cand
    return None


# Con esta variable heredada, el ejecutable de Edge se relanza en otro proceso y termina al instante con código 0 y sin
# escribir nada en su salida estándar (RA-03, reproducido con Edge 159): `--dump-dom` se pierde; los archivos sí se escriben.
COMPAT_VARIABLE = "__COMPAT_LAYER"


def browser_env() -> dict:
    """Entorno del proceso hijo del navegador, sin la capa de compatibilidad de Windows. No cambia el entorno propio ni
    ninguna configuración; no altera privilegios ni el aislamiento del navegador."""
    return {name: value for name, value in os.environ.items() if name.upper() != COMPAT_VARIABLE}


def wait_for_file(path: str, marker: bytes, timeout: float) -> bool:
    """El navegador puede terminar antes de que su archivo esté escrito: espera a que exista, acabe en `marker` y no crezca."""
    deadline, last = time.time() + timeout, -1
    while True:
        size = os.path.getsize(path) if os.path.isfile(path) else -1
        if size > 0 and size == last:
            with open(path, "rb") as fh:
                fh.seek(max(0, size - 64))
                if marker in fh.read():
                    return True
        if time.time() >= deadline:
            return False
        last = size
        time.sleep(0.25)


def print_to_pdf(edge: str, html_path: str, pdf_path: str, timeout: float = EDGE_TIMEOUT_S) -> None:
    """Imprime con Edge headless. El lanzador de Edge puede terminar antes de escribir el PDF:
    se espera a que el archivo exista, termine en %%EOF y su tamaño se estabilice."""
    if not os.path.isfile(html_path):
        raise _Exit(3, "no existe el HTML que se iba a imprimir")
    profile = tempfile.mkdtemp(prefix="pdfbuild-edge-")
    url = pathlib.Path(os.path.abspath(html_path)).as_uri()      # codifica «#», «%», espacios y tildes de la ruta
    cmd = [edge, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
           "--disable-component-update", "--no-pdf-header-footer", "--user-data-dir=" + profile,
           "--print-to-pdf=" + pdf_path, url]
    try:
        try:
            subprocess.run(cmd, capture_output=True, timeout=timeout, check=False, env=browser_env())
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise _Exit(3, f"Edge no respondió o no se pudo ejecutar ({type(exc).__name__})") from exc
        if not wait_for_file(pdf_path, b"%%EOF", timeout):
            raise _Exit(3, "Edge no produjo un PDF completo dentro del plazo")
    finally:
        for _ in range(10):  # Edge puede seguir cerrándose unos instantes
            try:
                shutil.rmtree(profile)
                break
            except OSError:
                time.sleep(0.5)
        if os.path.isdir(profile):  # AUDIT-01: no dejar un residuo silencioso en el directorio temporal del sistema
            shutil.rmtree(profile, ignore_errors=True)
            if os.path.isdir(profile):
                sys.stderr.write(f"aviso: no se pudo eliminar el perfil temporal de Edge «{os.path.basename(profile)}» "
                                 "del directorio temporal del sistema; puede borrarse a mano.\n")


# ------------------------------------------------------------------ comprobaciones
def _res(cid, result, detail, blocking=False, **extra):
    assert result in ("PASS", "FAIL", "BLOCKED", "NOT_TESTED", "N/A")
    d = {"id": cid, "result": result, "blocking": bool(blocking and result == "FAIL"), "detail": detail}
    d.update(extra)
    return d


def _font_family(base_font: str) -> str:
    name = re.sub(r"^[A-Z]{6}\+", "", base_font or "")
    return name.split("-")[0]


def _join_runs(page: dict) -> str:
    """Texto de la página uniendo sin espacio los tramos partidos tras un guion (salto de línea en «0-10»)."""
    out = ""
    for r in page["runs"]:
        out += ("" if out.endswith("-") else " ") + r["text"]
    return out.strip()


def run_checks(doc: dict, pdf: dict, expected_pages: int | None, repeat_fp: str | None) -> list[dict]:
    out: list[dict] = []
    pages_html = doc["pages"]
    n_html, n_pdf = len(pages_html), pdf["page_count"]
    exp = expected_pages if expected_pages is not None else n_html
    out.append(_res("PDF-PAGES", "PASS" if n_pdf == exp == n_html else "FAIL",
                    f"PDF: {n_pdf} páginas; HTML: {n_html}; esperadas: {exp}", True,
                    pdf_pages=n_pdf, html_pages=n_html, expected_pages=exp))

    # Páginas vacías (sin ningún tramo de texto).
    empty = [p["index"] for p in pdf["pages"] if not any(r["text"].strip() for r in p["runs"])]
    out.append(_res("PDF-BLANK", "PASS" if not empty else "FAIL",
                    "ninguna página sin texto" if not empty else f"páginas sin texto: {empty}", True))

    sizes = sorted({(p["width_pt"], p["height_pt"]) for p in pdf["pages"]})
    worst = max((max(abs(w - A4_PT[0]), abs(h - A4_PT[1])) for w, h in sizes), default=None)
    out.append(_res("PDF-A4-TOLERANCE", "PASS" if worst is not None and worst <= A4_TOLERANCE_PT else "FAIL",
                    f"tamaño real {sizes} pt; desvío máximo {None if worst is None else round(worst, 3)} pt "
                    f"(tolerancia provisional {A4_TOLERANCE_PT} pt)", True, sizes_pt=sizes, a4_tolerance_status="provisional"))
    strict = worst is not None and worst <= 0.01
    out.append(_res("PDF-A4-STRICT", "PASS" if strict else "FAIL",
                    "tamaño A4 estricto (595,28×841,89 pt): " + ("coincide" if strict else
                    "no coincide; Chromium fija 595,92×841,92 pt para tamaños cercanos a A4 (cuantización observada en 05.0)"),
                    False))
    rotated = [p["index"] for p in pdf["pages"] if p["rotate"] or p["width_pt"] >= p["height_pt"]]
    out.append(_res("PDF-ORIENTATION", "PASS" if not rotated else "FAIL",
                    "vertical y sin /Rotate" if not rotated else f"páginas no verticales o rotadas: {rotated}", True))

    # Límites del texto y desbordamiento (texto dibujado bajo el borde inferior del cuerpo).
    off, overflow, margins = [], [], []
    footer_re = re.compile(r"Página|No aprobado|SINTÉTICO", re.I)
    for p, h in zip(pdf["pages"], pages_html + [{}] * max(0, n_pdf - n_html)):
        w, ph = p["width_pt"], p["height_pt"]
        band = ph - BODY_BOTTOM_MM * MM_PT
        for r in p["runs"]:
            if not (0 <= r["x"] <= w and 0 <= r["y"] <= ph):
                off.append({"page": p["index"], "x": r["x"], "y": r["y"], "text": r["text"][:30]})
            if h.get("kind") not in ("cover", None) and r["y"] > band and not footer_re.search(r["text"]):
                overflow.append({"page": p["index"], "y": r["y"], "text": r["text"][:30]})
        if p["runs"]:
            margins.append({"page": p["index"], "min_x": min(r["x"] for r in p["runs"]),
                            "max_baseline_y": max(r["y"] for r in p["runs"])})
    out.append(_res("PDF-TEXT-BOUNDS", "PASS" if not off else "FAIL",
                    "todo el texto empieza dentro de la página" if not off else f"{len(off)} tramos fuera: {off[:3]}", True,
                    margins=margins))
    out.append(_res("PDF-OVERFLOW", "PASS" if not overflow else "FAIL",
                    "ningún texto de cuerpo bajo el borde inferior del cuerpo (se cumple si el cuerpo no se recorta)"
                    if not overflow else f"{len(overflow)} tramos de cuerpo bajo el borde: {overflow[:3]}", True,
                    body_bottom_pt=round(pdf["pages"][0]["height_pt"] - BODY_BOTTOM_MM * MM_PT, 2) if pdf["pages"] else None))

    # Conservación del texto y de las cifras, por página.
    bad_chars, bad_nums = [], []
    for ph_, pp in zip(pages_html, pdf["pages"]):
        ht, pt = "".join(ph_["text"]), pdf_inspect.page_text(pp)
        hc, pc = collections.Counter(norm_chars(ht)), collections.Counter(norm_chars(pt))
        if hc != pc:
            bad_chars.append({"page": pp["index"], "missing_in_pdf": "".join(sorted((hc - pc).elements()))[:60],
                              "extra_in_pdf": "".join(sorted((pc - hc).elements()))[:60]})
        hn, pn = numbers(" ".join(ph_["text"])), numbers(_join_runs(pp))
        if hn != pn:
            bad_nums.append({"page": pp["index"], "missing_in_pdf": sorted((hn - pn).elements())[:10],
                             "extra_in_pdf": sorted((pn - hn).elements())[:10]})
    out.append(_res("PDF-TEXT-CONSERVED", "PASS" if not bad_chars and n_pdf == n_html else "FAIL",
                    "los caracteres de cada página del PDF coinciden con los del HTML (sin espacios, sin distinguir mayúsculas)"
                    if not bad_chars else f"diferencias: {bad_chars[:3]}", True, differences=bad_chars))
    out.append(_res("PDF-NUMBERS-CONSERVED", "PASS" if not bad_nums and n_pdf == n_html else "FAIL",
                    "las cifras de cada página del PDF coinciden con las del HTML" if not bad_nums else f"diferencias: {bad_nums[:3]}",
                    True, differences=bad_nums))

    # Bloques: el texto de cada bloque aparece contiguo en el texto de su página.
    blocks_total, blocks_missing = 0, []
    for ph_, pp in zip(pages_html, pdf["pages"]):
        page_norm = norm_chars(pdf_inspect.page_text(pp))
        for bid, nodes in ph_["blocks"].items():
            if bid.endswith(".table"):
                continue
            blocks_total += 1
            if norm_chars("".join(nodes[0]["text"])) not in page_norm:
                blocks_missing.append({"page": pp["index"], "block": bid})
    out.append(_res("PDF-BLOCKS", "PASS" if not blocks_missing and blocks_total else "FAIL",
                    f"{blocks_total} bloques del HTML localizados en su página del PDF"
                    if not blocks_missing else f"{len(blocks_missing)} bloques no localizados: {blocks_missing[:5]}", True,
                    blocks=blocks_total, missing=blocks_missing))

    # Rótulos de no aprobación y folios.
    miss_na, miss_syn, miss_fol = [], [], []
    synthetic = any("sintético" in norm_chars("".join(p["text"])) or "sintético" in "".join(p["text"]).lower() for p in pages_html[:1]) \
        or "SINTÉTICO" in " ".join("".join(p["text"]) for p in pages_html[:1]).upper()
    for ph_, pp in zip(pages_html, pdf["pages"]):
        t = norm_chars(pdf_inspect.page_text(pp))
        if norm_chars("No aprobado") not in t:
            miss_na.append(pp["index"])
        if synthetic and norm_chars("ESCENARIO SINTÉTICO FICTICIO") not in t:
            miss_syn.append(pp["index"])
        if pp["index"] > 1 and norm_chars(f"Página {pp['index']} de {n_pdf}") not in t:
            miss_fol.append(pp["index"])
    out.append(_res("PDF-NOT-APPROVED", "PASS" if not miss_na and not miss_syn else "FAIL",
                    "«No aprobado»" + (" y el rótulo sintético" if synthetic else "") + " en todas las páginas"
                    if not miss_na and not miss_syn else f"sin «No aprobado»: {miss_na}; sin rótulo sintético: {miss_syn}", True))
    out.append(_res("PDF-FOLIOS", "PASS" if not miss_fol else "FAIL",
                    "«Página n de N» en las páginas 2 a N" if not miss_fol else f"folios ausentes o erróneos: {miss_fol}", True))

    # Fuentes.
    fonts = pdf["fonts"]
    not_emb = [f["base_font"] for f in fonts if not (f["embedded"] and f["subset"])]
    out.append(_res("PDF-FONTS-EMBEDDED", "PASS" if fonts and not not_emb else "FAIL",
                    f"{len(fonts)} fuentes, todas incrustadas como subconjunto: {[f['base_font'] for f in fonts]}"
                    if fonts and not not_emb else f"fuentes sin incrustar o sin subconjunto: {not_emb or 'ninguna fuente'}", True,
                    fonts=[f["base_font"] for f in fonts]))
    unknown = sorted({_font_family(f["base_font"]) for f in fonts} - set(KNOWN_FONT_LICENSES))
    out.append(_res("PDF-FONTS-LICENSE", "PASS" if fonts and not unknown else "FAIL",
                    "familias con licencia conocida (procedencia: tabla name de los archivos locales; sin certificado independiente)"
                    if fonts and not unknown else f"familias sin licencia conocida: {unknown or 'ninguna fuente'}", False,
                    licenses={fam: KNOWN_FONT_LICENSES.get(fam) for fam in sorted({_font_family(f['base_font']) for f in fonts})}))

    # ID-01: tipografía de identidad solicitada y disponible → debe estar incrustada en el PDF; se informan los respaldos.
    if doc.get("identity_fonts"):
        wanted = {layout_html.idn.FONT_CATALOG[fam]["pdf"]: role for role, fam in doc["identity_fonts"].items()
                  if fam in layout_html.idn.FONT_CATALOG}
        present = {_font_family(f["base_font"]) for f in fonts if f["embedded"]}
        missing = sorted(set(wanted) - present)
        fallback = sorted(present - set(wanted))
        out.append(_res("PDF-IDENTITY-FONTS", "PASS" if not missing else "FAIL",
                        f"familias de identidad incrustadas: {sorted(wanted)}; otras familias incrustadas (respaldo o cobertura por carácter): {fallback}"
                        if not missing else f"familias de identidad solicitadas y NO incrustadas (el motor usó otra): {missing}", False,
                        requested=doc["identity_fonts"], embedded=sorted(present), fallback=fallback))
    else:
        out.append(_res("PDF-IDENTITY-FONTS", "N/A", "el HTML no declara tipografía de identidad (se usan las familias del motor)", False))

    # Metadatos y enlaces.
    out.append(_res("PDF-LANG", "PASS" if pdf["lang"] == "es-CL" else "FAIL", f"/Lang = {pdf['lang']}", False))
    out.append(_res("PDF-TITLE", "PASS" if pdf["title"] and pdf["title"] == doc["title"] else "FAIL",
                    f"título del PDF {pdf['title']!r}; del HTML {doc['title']!r}", False))
    out.append(_res("PDF-TAGGED", "PASS" if pdf["tagged"] else "FAIL", "PDF etiquetado (/StructTreeRoot, /MarkInfo): "
                    + ("presente" if pdf["tagged"] else "ausente") + "; la calidad del etiquetado no se evalúa", False))
    uri = sum(p["uri_annotations"] for p in pdf["pages"])
    out.append(_res("PDF-NO-EXTERNAL-LINKS", "PASS" if uri == 0 else "FAIL",
                    f"{uri} anotaciones con URI; {sum(p['annotations'] for p in pdf['pages'])} anotaciones en total (enlaces internos del índice)", True))
    if repeat_fp is None:
        out.append(_res("PDF-REPRODUCIBLE", "NOT_TESTED", "no se pidió --repeat; los bytes del PDF difieren por la fecha de creación"))
    else:
        out.append(_res("PDF-REPRODUCIBLE", "PASS" if repeat_fp == pdf["content_fingerprint"] else "FAIL",
                        "el contenido de las páginas (sin fecha de creación) es idéntico en dos impresiones"
                        if repeat_fp == pdf["content_fingerprint"] else "el contenido de las páginas difiere entre dos impresiones", True,
                        content_fingerprint=pdf["content_fingerprint"]))
    # Lo que este bloque no automatiza: nunca se informa como PASS.
    for cid, why in (
        ("PDF-VISUAL-COMPARE", "la comparación visual HTML/PDF no forma parte del producto (solo revisión de desarrollo)"),
        ("PDF-A11Y", "PDF/UA, orden de lectura y lectores de pantalla no se evalúan"),
        ("PDF-OTHER-VIEWERS", "solo se rasteriza con el visor de Edge; otros visores no probados"),
        ("PDF-PRINT", "impresión real no probada"),
        ("PDF-PLATFORMS", "solo Windows 11; otras plataformas no probadas"),
    ):
        out.append(_res(cid, "NOT_TESTED", why))
    return out


# ------------------------------------------------------------------ CLI
def _read(path: str, what: str, limit: int) -> bytes:
    try:
        if os.path.getsize(path) > limit:
            raise _Exit(2, f"{what} supera {limit} bytes", {"status": "invalid_input", "findings": [{"code": "PDF-INPUT-TOO-LARGE"}]})
        with open(path, "rb") as fh:
            return fh.read()
    except OSError as exc:
        raise _Exit(3, f"No se puede leer {what}: {type(exc).__name__}") from exc


def _check_out(out: str, overwrite: bool) -> None:
    if os.path.exists(out):
        if not os.path.isdir(out):
            raise _Exit(3, "--out existe y no es un directorio")
        names = os.listdir(out)
        foreign = [n for n in names if n not in OUTPUT_NAMES]
        if foreign:
            raise _Exit(3, "--out contiene archivos ajenos; no se toca")
        if names and not overwrite:
            raise _Exit(3, "--out no está vacío (use --overwrite para reescribir solo los archivos propios)")


# ------------------------------------------------------------------ integridad de entrada (CER-MACRO-02)
def check_integrity(build_report_path: str, html_bytes: bytes, plan_bytes: bytes | None, required: bool) -> dict:
    """El HTML (y el plan) son exactamente los que produjo `report_build`, según su informe de construcción.

    Es una comprobación de huellas: detecta cambios o intercambios **posteriores** a la construcción. No demuestra que la
    composición fuera correcta (eso lo hace la conservación semántica) ni protege si se reescribe también el informe de
    construcción (para eso: `integrity.py verify`, que re-deriva desde las entradas)."""
    if not os.path.isfile(build_report_path):
        if required:
            return _res("PDF-INTEGRITY", "FAIL", "se exigió integridad y no hay informe de construcción", True)
        return _res("PDF-INTEGRITY", "NOT_TESTED", "sin build-report.json: no se puede comprobar el origen del HTML")
    try:
        rep = json.loads(_read(build_report_path, "el informe de construcción", MAX_HTML_BYTES).decode("utf-8"))
        expected = {name: rep["outputs"][name]["sha256"] for name in ("report.html", "layout-plan.json")}
        status = rep.get("status")
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return _res("PDF-INTEGRITY", "FAIL", "el informe de construcción no se puede interpretar", True)
    if status == "integrity_failed":
        return _res("PDF-INTEGRITY", "FAIL", "la construcción detectó que el HTML no conserva el modelo (integrity_failed)", True,
                    findings=rep.get("integrity_findings", [])[:10])
    found = {"report.html": _sha256(html_bytes)}
    if plan_bytes is not None:
        found["layout-plan.json"] = _sha256(plan_bytes)
    changed = {n: {"expected": expected[n], "found": h} for n, h in found.items() if expected[n] != h}
    if changed:
        return _res("PDF-INTEGRITY", "FAIL", f"cambiados o sustituidos después de la construcción: {sorted(changed)}", True,
                    hashes=changed)
    return _res("PDF-INTEGRITY", "PASS", "HTML" + (" y plan" if plan_bytes is not None else "") + " coinciden con las huellas de la construcción")


def _reject(args, result: dict, html_bytes: bytes) -> int:
    """Rechazo por integridad: diagnóstico y huellas en `pdf-report.json`; no queda ningún `report.pdf` en `--out`."""
    _check_out(args.out, args.overwrite)
    report = {"builder": BUILDER, "status": "rejected_integrity", "approved": False,
              "note": "No se generó PDF: la entrada no es la que produjo la construcción. El HTML se conserva sin tocar como evidencia.",
              "inputs": {"html_sha256": _sha256(html_bytes), "html_bytes": len(html_bytes)},
              "results": [result], "blocking_failures": [result["id"]], "failures": [result["id"]]}
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    os.makedirs(args.out, exist_ok=True)
    stale = os.path.join(args.out, "report.pdf")
    if os.path.isfile(stale):  # salida propia de una ejecución anterior (solo con --overwrite): no debe parecer la entrega vigente
        os.remove(stale)
    with open(os.path.join(args.out, "pdf-report.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    sys.stdout.write(text)
    sys.stderr.write("Integridad: " + result["detail"] + ". No se generó el PDF.\n")
    return 1


def build(args) -> int:
    html_bytes = _read(args.html, "el HTML", MAX_HTML_BYTES)
    try:
        html = html_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _Exit(2, "El HTML no es UTF-8", {"status": "invalid_input", "findings": [{"code": "PDF-HTML-ENCODING"}]}) from exc
    plan_bytes = _read(args.plan, "el plan", MAX_HTML_BYTES) if args.plan else None
    record = args.build_report or os.path.join(os.path.dirname(os.path.abspath(args.html)), "build-report.json")
    integrity = check_integrity(record, html_bytes, plan_bytes, args.require_integrity or bool(args.build_report))
    if integrity["blocking"]:
        return _reject(args, integrity, html_bytes)
    scan = layout_html.scan_html(html)
    doc = parse_html(html)
    problems = []
    if not scan["self_contained"]:
        problems.append("PDF-HTML-NOT-SELF-CONTAINED")
    if not doc["pages"]:
        problems.append("PDF-HTML-NO-PAGES")
    if problems:
        raise _Exit(2, "El HTML no es un informe de FUNC-05.1 utilizable",
                    {"status": "invalid_input", "findings": [{"code": c} for c in problems]})
    expected = None
    if args.plan:
        try:
            plan = json.loads(plan_bytes.decode("utf-8"))
            expected = len(plan["pages"])
        except (ValueError, KeyError, TypeError) as exc:
            raise _Exit(2, "El plan no es válido", {"status": "invalid_input", "findings": [{"code": "PDF-PLAN-INVALID"}]}) from exc
    edge = find_edge()
    if not edge:
        raise _Exit(3, "No se encontró Edge (instalado); defina REPORT_EDGE con la ruta de msedge.exe")
    _check_out(args.out, args.overwrite)

    work = tempfile.mkdtemp(prefix="pdfbuild-")
    try:
        src = os.path.join(work, "report.html")
        with open(src, "wb") as fh:
            fh.write(html_bytes)
        pdf_path = os.path.join(work, "report.pdf")
        print_to_pdf(edge, src, pdf_path, args.timeout)
        with open(pdf_path, "rb") as fh:
            pdf_bytes = fh.read()
        with open(src, "rb") as fh:  # la copia que imprimió Edge sigue siendo la verificada en memoria
            if fh.read() != html_bytes:
                return _reject(args, _res("PDF-INTEGRITY", "FAIL", "la copia temporal cambió mientras se imprimía", True), html_bytes)
        repeat_fp = None
        if args.repeat:
            second = os.path.join(work, "report2.pdf")
            print_to_pdf(edge, src, second, args.timeout)
            with open(second, "rb") as fh:
                repeat_fp = pdf_inspect.inspect_pdf(fh.read())["content_fingerprint"]
    finally:
        shutil.rmtree(work, ignore_errors=True)
    try:
        pdf = pdf_inspect.inspect_pdf(pdf_bytes)
    except pdf_inspect.PdfInspectError as exc:
        raise _Exit(3, f"El PDF producido no se pudo inspeccionar: {exc}") from exc

    results = [integrity] + run_checks(doc, pdf, expected, repeat_fp)
    blocking = [r["id"] for r in results if r["blocking"]]
    failing = [r["id"] for r in results if r["result"] == "FAIL"]
    report = {
        "builder": BUILDER,
        "status": "pdf_with_blocking_failures" if blocking else "pdf_generated",
        "approved": False,
        "note": "El código de salida 0 significa PDF generado sin fallos bloqueantes, no informe aprobado.",
        "inputs": {"html_sha256": _sha256(html_bytes), "html_bytes": len(html_bytes),
                   "plan_pages": expected, "edge": os.path.basename(edge)},
        "pdf": {"sha256": _sha256(pdf_bytes), "bytes": len(pdf_bytes), "pages": pdf["page_count"],
                "producer": pdf["producer"], "lang": pdf["lang"], "title": pdf["title"],
                "sizes_pt": sorted({(p["width_pt"], p["height_pt"]) for p in pdf["pages"]}),
                "content_fingerprint": pdf["content_fingerprint"]},
        "results": results,
        "blocking_failures": blocking,
        "failures": failing,
        "limitations": [
            "Los criterios son provisionales y de este bloque; no son normas del producto.",
            "El PDF no es determinista byte a byte (fecha de creación); el contenido de las páginas sí se compara con --repeat.",
            "No se verificó ninguna fuente, dato ni afirmación; el informe sigue sin aprobar.",
            "Probado solo con Edge/Chromium en Windows 11; otras plataformas y visores: NOT TESTED.",
        ],
    }
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "report.pdf"), "wb") as fh:
        fh.write(pdf_bytes)
    with open(os.path.join(args.out, "pdf-report.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    sys.stdout.write(text)
    if blocking or (args.strict and failing):
        return 1
    return 0


def main(argv=None) -> int:
    ap = _Parser(prog="pdf_build.py", description="HTML de FUNC-05.1 → PDF (Edge) + comprobaciones (FUNC-05.2).")
    ap.add_argument("html", help="report.html generado por report_build.py")
    ap.add_argument("--out", required=True, help="directorio de salida (solo se escribe report.pdf y pdf-report.json)")
    ap.add_argument("--plan", help="layout-plan.json para comprobar el número de páginas esperado")
    ap.add_argument("--build-report", help="build-report.json de la construcción (por defecto, el que esté junto al HTML)")
    ap.add_argument("--require-integrity", action="store_true", help="rechazar si no se puede comprobar el origen del HTML")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 ante cualquier FAIL, también los no bloqueantes")
    ap.add_argument("--repeat", action="store_true", help="imprime dos veces y compara el contenido de las páginas")
    ap.add_argument("--timeout", type=float, default=EDGE_TIMEOUT_S)
    args = ap.parse_args(argv)
    try:
        return build(args)
    except _Exit as exc:
        if exc.payload is not None:
            sys.stdout.write(json.dumps({**exc.payload, "approved": False, "message": exc.message},
                                        ensure_ascii=False, indent=2) + "\n")
        else:
            sys.stderr.write(exc.message + "\n")
        return exc.code
    except Exception:  # defecto interno: sin trazas ni datos de entrada
        sys.stderr.write("Error interno de pdf_build.py (defecto); no se escribió nada.\n")
        return 4


if __name__ == "__main__":
    sys.exit(main())
