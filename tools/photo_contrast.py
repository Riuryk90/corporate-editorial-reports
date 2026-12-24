#!/usr/bin/env python3
"""Contraste local del texto puesto sobre fotografía o degradado (**[EXPERIMENTAL]**, CER-EVOLUTION-01, E5).

El modelo de maquetación no puede saber qué color hay detrás de un texto que cae sobre una imagen. Aquí el navegador local
dibuja cada una de esas páginas **con el texto oculto** y se mide el fondo bajo cada línea, en el peor de sus extremos
(percentil 5 o 95 de luminancia). Referencia: 4,5:1 en texto normal y 3:1 en texto grande (WCAG, técnica G18). No certifica
accesibilidad: un fondo con trama fina puede leerse mal aun con la razón suficiente. Sin navegador o sin Pillow: NOT_TESTED.

Uso: python -I -B -X utf8 tools/photo_contrast.py report.html
"""

from __future__ import annotations

import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_probe  # noqa: E402
import pdf_build  # noqa: E402
import photo_library  # noqa: E402

PX = 96 / 25.4                      # milímetros a píxeles CSS
SHOT_GRACE_S = 20                   # espera a la captura después de que el navegador devuelva el control
METHOD = "medido sobre captura del navegador local con el texto oculto"
_HIDE = ("<style>*{{color:transparent!important;text-shadow:none!important;caret-color:transparent!important}}"
         "svg text{{fill:transparent!important}}html,body{{margin:0!important;padding:0!important;background:#fff}}"
         "section.page{{margin:0!important;box-shadow:none!important}}</style>"
         "<script>(function(){{var p=document.querySelectorAll('section.page');"
         "[].forEach.call(p,function(s,i){{if(i!=={index})s.remove()}})}})()</script>")


def _linear(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(pixel) -> float:
    r, g, b = (_linear(v) for v in pixel[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def worst_ratio(fg, pixels) -> float:
    """Contraste del texto frente al tramo del fondo que más se le parece (percentiles 5 y 95, no el píxel suelto)."""
    values = sorted(_luminance(p) for p in pixels)
    low, high = values[int(0.05 * (len(values) - 1))], values[int(0.95 * (len(values) - 1))]
    text = _luminance(fg)
    if low <= text <= high:
        return 1.0
    return min((max(text, b) + 0.05) / (min(text, b) + 0.05) for b in (low, high))


def _screenshot(edge: str, doc: str, index: int, size_mm, tmp: str):
    head, _sep, tail = doc.rpartition("</body>")
    source, shot = os.path.join(tmp, f"p{index}.html"), os.path.join(tmp, f"p{index}.png")
    with open(source, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + _HIDE.format(index=index) + "</body>" + tail)
    command = [edge, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", "--disable-component-update",
               "--hide-scrollbars", "--force-device-scale-factor=1",
               f"--window-size={round(size_mm[0] * PX)},{round(size_mm[1] * PX)}",
               "--user-data-dir=" + os.path.join(tmp, f"profile{index}"), f"--screenshot={shot}", pathlib.Path(source).as_uri()]
    try:
        subprocess.run(command, capture_output=True, timeout=layout_probe.TIMEOUT_S, check=False, env=pdf_build.browser_env())
    except (OSError, subprocess.TimeoutExpired):
        return None
    if not pdf_build.wait_for_file(shot, b"IEND", SHOT_GRACE_S):     # el lanzador puede volver antes que la captura
        return None
    with open(shot, "rb") as fh:
        return photo_library.PILImage.open(io.BytesIO(fh.read())).convert("RGB")


def measure(doc: str, pages=None) -> dict:
    """{status: PASS|FAIL|N_A|NOT_TESTED, method, measured, expected, low: [{page, text, ratio, required}], detail}.

    PASS y FAIL solo salen de textos medidos sobre la captura del navegador; sin textos sobre imagen o degradado no hay
    control que aplicar (N_A), y si alguno queda sin medir el resultado no puede ser PASS (NOT_TESTED)."""
    def untested(why):
        return {"status": "NOT_TESTED", "method": METHOD, "measured": 0, "expected": None, "low": [], "detail": why}

    edge = pdf_build.find_edge()
    if photo_library.PILImage is None or edge is None:
        return untested("falta Pillow o el navegador local")
    if pages is None:
        found = layout_probe.measure_detail(doc)
        pages = found["model"]
        if pages is None:
            return untested("no se pudo medir la maquetación: " + found["reason"])
    over = [(n, p, [el for el in p["els"] if el["bg"] is None and el["fg"]]) for n, p in enumerate(pages)]
    over = [item for item in over if item[2]]
    low, measured = [], 0
    tmp = tempfile.mkdtemp(prefix="contrast-")
    try:
        for index, page, elements in over:
            image = _screenshot(edge, doc, index, page["size"], tmp)
            if image is None:
                return untested(f"no se pudo dibujar la página {index + 1}")
            for element in elements:
                ratios = []
                for x, y, w, h in element["r"]:
                    box = (max(0, int(x * PX)), max(0, int(y * PX)), min(image.width, int((x + w) * PX) + 1),
                           min(image.height, int((y + h) * PX) + 1))
                    if box[2] > box[0] and box[3] > box[1]:
                        region = image.crop(box)
                        raw = region.tobytes()
                        ratios.append(worst_ratio(element["fg"], [raw[i:i + 3] for i in range(0, len(raw), 3)]))
                if not ratios:
                    continue
                measured += 1
                required = 3.0 if element["pt"] >= 18 else 4.5
                if min(ratios) < required - 0.05:
                    low.append({"page": index + 1, "text": element["text"][:40], "ratio": round(min(ratios), 2),
                                "required": required})
    finally:        # Python 3.12.3: TemporaryDirectory aún puede fallar si el navegador retiene el perfil
        shutil.rmtree(tmp, ignore_errors=True)
    expected = sum(len(elements) for _index, _page, elements in over)
    if not expected:
        status, detail = "N_A", "ningún texto sobre imagen o degradado: no hay nada que medir"
    else:
        status = "FAIL" if low else "PASS" if measured == expected else "NOT_TESTED"
        detail = (f"{measured} de {expected} texto(s) sobre imagen o degradado medidos en captura; {len(low)} por debajo de "
                  "la referencia; sin evaluación visual humana")
    return {"status": status, "method": METHOD, "measured": measured, "expected": expected, "low": low, "detail": detail}


def main(argv=None) -> int:
    paths = list(sys.argv[1:] if argv is None else argv)
    if len(paths) != 1:
        print("uso: photo_contrast.py report.html", file=sys.stderr)
        return 2
    with open(paths[0], "rb") as fh:
        result = measure(fh.read().decode("utf-8"))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
