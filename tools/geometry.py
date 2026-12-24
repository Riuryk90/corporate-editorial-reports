#!/usr/bin/env python3
"""Geometría de página de los formatos admitidos (**[EXPERIMENTAL]**, CER-ADAPTIVE-LAYOUT-01). Solo datos.

Una sola fuente para el dibujo (`premium`, `compose`), los huecos fotográficos (`photo_library`), las comprobaciones
(`planned`, `question_report`) y la huella de página de la revisión (`review`). `SUPPORTED` contiene únicamente las
combinaciones probadas: pedir otra es un problema declarado, nunca un A4 escalado. La tipografía no cambia con el formato;
cambian la página, los huecos fotográficos y, por medición en el navegador, el tamaño de los gráficos.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Geometry:
    page_size: str            # como lo declara la solicitud: «A4» | «Letter»
    orientation: str          # «landscape» | «portrait»
    label: str
    page_w: float             # mm
    page_h: float
    margin: float
    side_w: float             # huecos fotográficos de las páginas interiores
    wide_w: float
    band_h: float
    strip_w: float
    cover_motif: tuple        # centro (mm) del fondo abstracto de portada y contraportada sin fotografía
    back_motif: tuple
    pdf_check: str            # identificador del control de tamaño del PDF

    @property
    def default(self) -> bool:
        return (self.page_size, self.orientation) == ("A4", "landscape")

    @property
    def css_size(self) -> str:
        return f"{self.page_w}mm {self.page_h}mm"

    @property
    def slots(self) -> dict:
        """Huecos fotográficos (ancho × alto en mm)."""
        full = (self.page_w, self.page_h)
        return {"cover": full, "back": full, "side": (self.side_w, self.page_h), "wide": (self.wide_w, self.page_h),
                "band": (self.page_w, self.band_h), "strip": (self.strip_w, self.page_h)}

    @property
    def size_pt(self) -> tuple:
        return (self.page_w * 72 / 25.4, self.page_h * 72 / 25.4)

    @property
    def size_px(self) -> tuple:
        return (round(self.page_w * 96 / 25.4), round(self.page_h * 96 / 25.4))


A4_LANDSCAPE = Geometry("A4", "landscape", "A4 horizontal", 297.0, 210.0, 14.0, 104.0, 132.0, 62.0, 88.0,
                        (232, 78), (218, 105), "PDF-LANDSCAPE-A4")
LETTER_LANDSCAPE = Geometry("Letter", "landscape", "carta horizontal", 279.4, 215.9, 14.0, 96.0, 122.0, 62.0, 82.0,
                            (218, 80), (205, 108), "PDF-LANDSCAPE-LETTER")
SUPPORTED = {(g.page_size, g.orientation): g for g in (A4_LANDSCAPE, LETTER_LANDSCAPE)}
_PAGE_RULE = re.compile(r"@page\{size:([\d.]+)mm ([\d.]+)mm")


def get(page_size="A4", orientation="landscape"):
    """La geometría de una combinación admitida, o None."""
    return SUPPORTED.get((str(page_size), str(orientation)))


def from_brief(brief: dict) -> Geometry:
    """La del resumen de requisitos; una combinación no admitida no llega a dibujarse (KeyError, nunca A4 en silencio)."""
    return SUPPORTED[(str(brief.get("page_size") or "A4"), str(brief.get("orientation") or "landscape"))]


def from_document(doc: str):
    """La que declara la regla `@page` de un informe ya compuesto; None si no es una de las admitidas."""
    found = _PAGE_RULE.search(doc)
    size = (float(found[1]), float(found[2])) if found else None
    return next((g for g in SUPPORTED.values() if (g.page_w, g.page_h) == size), None)


def labels() -> str:
    """Los formatos admitidos, para los mensajes."""
    return " y ".join(g.label for g in SUPPORTED.values())
