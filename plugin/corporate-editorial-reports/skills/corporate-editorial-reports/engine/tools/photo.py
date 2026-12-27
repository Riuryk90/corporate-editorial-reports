#!/usr/bin/env python3
"""Capa fotográfica opt-in (PH-01, **[EXPERIMENTAL]**; sin commit). Solo biblioteca estándar.

La fotografía pertenece a la capa editorial: se configura en un archivo **independiente** (`photo-config` v0.1,
opción `--photos` de `report_build.py`; no amplía `report-input` v0.1/v0.2) y solo la usa el estilo `candidate-c`.
Reutiliza el contrato fotográfico de VIS-02F (F1/F2): superficie = unión geométrica de foto y overlays sobre la
**página completa** (D-2), inferior al 50 % en interiores estándar (D-1), excepciones **explícitas por página** (D-3),
contraste sobre imagen, punto focal, alternativa textual o marca decorativa, derivados sin metadatos y evidencia de
licencia antes de cualquier uso no privado (D-8). D-4 (retículas definitivas) y D-5 (umbrales numéricos) siguen
**pendientes**: las dimensiones de las cajas son provisionales. Los porcentajes 20/35/40/45 no son normas.

Categorías: `decorative` (no prueba nada; se oculta a tecnologías de apoyo), `contextual` (ilustra, con alternativa
textual; no es evidencia), `informative` (exige un `source_id` existente del informe). Origen: `owner_private_test`,
`original_work`, `licensed_declared`, `unknown`. Ningún origen se da por **verificado**; para `usage = distribution`
solo se admite `original_work` y aun así se registra «sin verificar».

Este módulo lee las imágenes (solo lectura), valida su estructura, **elimina** EXIF/XMP/IPTC/comentarios/texto del
binario que se incrusta (operación sin pérdida a nivel de bytes) y no escribe nada. No usa red.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import struct

PHOTO_VERSION = "0.1"
CONFIG_SCHEMA = "photo-config-0.1"
STATUS = "experimental"

PAGE_W_MM, PAGE_H_MM = 210.0, 297.0
INTERIOR_SURFACE_LIMIT_PCT = 50.0          # PH-02 (D-1): estrictamente inferior en interiores estándar
EFFECTIVE_PPP_MIN = 300                      # PH-06 [PROPUESTO]: advertencia, no bloqueo
CONTRAST_TEXT_MIN, CONTRAST_LARGE_MIN = 4.5, 3.0   # PH-05 [PROPUESTO]
EXCEPTION_TOLERANCE_PCT = 0.5

# slot → (tipo de página del contrato, tratamiento por omisión)
SLOTS = {
    "cover": ("cover", "full_bleed"),
    "summary": ("executive_summary", "side_column"),
    "opening": ("opening", "panoramic_band"),
    "analytic": ("analytic", "panoramic_band"),
    "closing": ("closing", "full_bleed"),
}
ALLOWED_TREATMENTS = {  # photo-contract.json (page_types) de VIS-02F F1
    "cover": ("full_bleed",), "executive_summary": ("side_column", "panoramic_band"),
    "analytic": ("panoramic_band", "side_column"),
    "opening": ("split_photo_text", "side_column", "panoramic_band", "full_bleed"), "closing": ("full_bleed",),
}
SPECIAL_PAGE_TYPES = ("cover", "closing")  # exigen excepción explícita (superficie 100 %)
KINDS = ("decorative", "contextual", "informative")
ORIGINS = ("owner_private_test", "original_work", "licensed_declared", "unknown")
USAGES = ("private_test", "distribution")

# Geometría provisional (mm). Las cajas son rectángulos (x, y, w, h) sobre la página A4.
BOXES = {
    "full_bleed": (0.0, 0.0, PAGE_W_MM, PAGE_H_MM),
    "side_column": (150.0, 0.0, 60.0, PAGE_H_MM),
}
BAND_HEIGHT_MM = {"opening": 78.0, "analytic": 46.0, "executive_summary": 56.0}
BAND_X, BAND_W = 20.0, 170.0
OVERLAY_RGB, OVERLAY_ALPHA = (8, 24, 44), 0.82   # panel de protección sobre foto a sangre (alfa mínimo en la zona de texto)


class PhotoError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


# ----------------------------------------------------------------------------------------------- imágenes
def _jpeg(data: bytes):
    if data[:2] != b"\xff\xd8":
        raise PhotoError("PHO-INVALID", "no es un JPEG válido (falta el marcador SOI).")
    out, i, n, size, stripped = bytearray(b"\xff\xd8"), 2, len(data), None, []
    while i < n:
        if data[i] != 0xFF:
            raise PhotoError("PHO-INVALID", "estructura JPEG corrupta.")
        while i < n and data[i] == 0xFF:
            i += 1
        marker = data[i]
        i += 1
        if marker == 0xD9:
            out += b"\xff\xd9"
            break
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            out += bytes([0xFF, marker])
            continue
        if i + 2 > n:
            raise PhotoError("PHO-INVALID", "segmento JPEG truncado.")
        length = struct.unpack(">H", data[i:i + 2])[0]
        seg = data[i + 2:i + length]
        if length < 2 or i + length > n:
            raise PhotoError("PHO-INVALID", "segmento JPEG truncado.")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", seg[1:5])
            size = (w, h)
        kind = None
        if marker == 0xE1:
            kind = "XMP" if seg.startswith(b"http://ns.adobe.com/xap") else "EXIF"
        elif marker == 0xED:
            kind = "IPTC"
        elif marker == 0xFE:
            kind = "COMENTARIO"
        elif marker in (0xE3, 0xEB, 0xEC, 0xEE):
            kind = f"APP{marker - 0xE0}"
        if kind:
            stripped.append(kind)
        else:
            out += bytes([0xFF, marker]) + data[i:i + length]
        i += length
        if marker == 0xDA:  # inicio del barrido: el resto es datos entrópicos hasta EOI
            tail = data[i:]
            if not tail.rstrip(b"\x00").endswith(b"\xff\xd9"):
                raise PhotoError("PHO-INVALID", "JPEG sin marcador EOI (archivo truncado).")
            out += tail
            break
    if size is None or min(size) <= 0:
        raise PhotoError("PHO-INVALID", "JPEG sin dimensiones.")
    return "image/jpeg", size, bytes(out), sorted(set(stripped))


def _png(data: bytes):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise PhotoError("PHO-INVALID", "no es un PNG válido.")
    i, out, size, stripped, seen_end = 8, bytearray(data[:8]), None, [], False
    while i + 8 <= len(data):
        ln, typ = struct.unpack(">I4s", data[i:i + 8])
        end = i + 12 + ln
        if end > len(data):
            raise PhotoError("PHO-INVALID", "chunk PNG truncado.")
        if typ == b"IHDR":
            size = struct.unpack(">II", data[i + 8:i + 16])
        if typ in (b"tEXt", b"zTXt", b"iTXt", b"eXIf"):
            stripped.append("EXIF" if typ == b"eXIf" else "TEXTO")
        else:
            out += data[i:end]
        i = end
        if typ == b"IEND":
            seen_end = True
            break
    if size is None or not seen_end or min(size) <= 0:
        raise PhotoError("PHO-INVALID", "PNG sin IHDR/IEND.")
    return "image/png", size, bytes(out), sorted(set(stripped))


def read_image(data: bytes):
    """(mime, (ancho, alto), bytes sin metadatos, metadatos eliminados). Solo JPEG y PNG."""
    try:
        if data[:2] == b"\xff\xd8":
            return _jpeg(data)
        if data[:4] == b"\x89PNG":
            return _png(data)
    except (IndexError, struct.error):
        raise PhotoError("PHO-INVALID", "archivo de imagen truncado o corrupto.")
    raise PhotoError("PHO-FORMAT", "formato no admitido (solo JPEG y PNG; no SVG ni WebP).")


# ----------------------------------------------------------------------------------------------- geometría
def union_area(rects) -> float:
    """Área (mm²) de la unión de rectángulos (x, y, w, h), por barrido: la foto y todo overlay que la cubra."""
    rects = [(x, y, x + w, y + h) for x, y, w, h in rects if w > 0 and h > 0]
    xs = sorted({r[0] for r in rects} | {r[2] for r in rects})
    total = 0.0
    for a, b in zip(xs, xs[1:]):
        spans = sorted((r[1], r[3]) for r in rects if r[0] < b and r[2] > a)
        cur_s = cur_e = None
        covered = 0.0
        for s, e in spans:
            if cur_e is None or s > cur_e:
                if cur_e is not None:
                    covered += cur_e - cur_s
                cur_s, cur_e = s, e
            else:
                cur_e = max(cur_e, e)
        if cur_e is not None:
            covered += cur_e - cur_s
        total += covered * (b - a)
    return total


def surface_pct(rects) -> float:
    """Superficie fotográfica (%) sobre la **página completa** (D-2), con dos decimales."""
    return round(100.0 * union_area(rects) / (PAGE_W_MM * PAGE_H_MM), 2)


def box_for(slot: str, treatment: str):
    page_type = SLOTS[slot][0]
    if treatment == "panoramic_band":
        return (BAND_X, 0.0, BAND_W, BAND_HEIGHT_MM[page_type])  # y se fija en la composición; el área no depende de y
    return BOXES[treatment]


def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb) -> float:
    r, g, b = (_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(rgb1, rgb2) -> float:
    a, b = sorted((luminance(rgb1), luminance(rgb2)), reverse=True)
    return round((a + 0.05) / (b + 0.05), 2)


def guaranteed_contrast(text_rgb, overlay_rgb=OVERLAY_RGB, alpha=OVERLAY_ALPHA) -> float:
    """Contraste **garantizado** del texto sobre un panel de protección de opacidad `alpha`, suponiendo el peor píxel de
    foto posible (blanco puro). Es una cota analítica independiente de la imagen; la medición real de píxeles es un
    control aparte (experimentos)."""
    worst = tuple(alpha * o + (1 - alpha) * 255 for o in overlay_rgb)
    return contrast(text_rgb, tuple(round(c) for c in worst))


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ----------------------------------------------------------------------------------------------- configuración
class Asset:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def data_uri(self) -> str:
        return f"data:{self.mime};base64," + base64.b64encode(self.data).decode("ascii")

    def summary(self) -> dict:
        return {"id": self.id, "kind": self.kind, "origin": self.origin, "path": self.rel_path, "mime": self.mime,
                "pixels": list(self.size), "sha256": self.sha256, "bytes_embedded": len(self.data),
                "metadata_stripped": self.stripped, "alt": self.alt, "focal": list(self.focal),
                "license_status": "declarada, sin verificar" if self.origin != "unknown" else "origen desconocido"}


class PhotoSet:
    def __init__(self, usage, assets, placements, exceptions, findings, config_path, on_missing):
        self.usage, self.assets, self.placements, self.exceptions = usage, assets, placements, exceptions
        self.findings, self.config_path, self.on_missing = findings, config_path, on_missing

    def placement(self, slot, section_id=None):
        for p in self.placements:
            if p["slot"] == slot and (slot not in ("opening", "analytic") or p.get("section_id") == section_id):
                return p
        return None

    def has_errors(self) -> bool:
        return any(f["severity"] == "ERROR" for f in self.findings)

    def summary(self) -> dict:
        return {"version": PHOTO_VERSION, "status": STATUS, "usage": self.usage, "on_missing": self.on_missing,
                "assets": [a.summary() for a in self.assets.values()],
                "placements": [{k: v for k, v in p.items() if k not in ("_box",)} for p in self.placements],
                "exceptions": self.exceptions, "findings": self.findings,
                "notice": "Modo de prueba privada: no publicar ni distribuir; el origen/licencia es declarado, no verificado (D-8)."
                          if self.usage == "private_test" else "Uso de distribución: exige evidencia de licencia por archivo (D-8)."}


def _finding(code, severity, message, **extra):
    d = {"code": code, "severity": severity, "message": message}
    d.update(extra)
    return d


def _confined(root: str, rel: str) -> str:
    if not isinstance(rel, str) or not rel or os.path.isabs(rel) or ".." in rel.replace("\\", "/").split("/") or ":" in rel:
        raise PhotoError("PHO-PATH", f"ruta no admitida «{rel}»: debe ser relativa a la raíz de fotografías y sin «..».")
    real_root = os.path.realpath(root)
    real = os.path.realpath(os.path.join(root, rel))
    if os.path.commonpath([real_root, real]) != real_root:
        raise PhotoError("PHO-PATH", f"la ruta «{rel}» sale de la raíz de fotografías (enlace o `..`).")
    return real


def load_config(path: str, *, known_source_ids=None, section_ids=None, usage=None) -> PhotoSet:
    """Carga y valida el archivo `photo-config`. Los errores estructurales lanzan `PhotoError`; el resto se registra como
    hallazgos (ERROR bloquea la construcción; WARNING no)."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        cfg = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise PhotoError("PHO-JSON", f"no se puede leer el archivo de fotografías: {exc}")
    if not isinstance(cfg, dict) or cfg.get("schema_version") != CONFIG_SCHEMA:
        raise PhotoError("PHO-SCHEMA", f"se espera un objeto con schema_version «{CONFIG_SCHEMA}».")
    findings = []
    use = usage or cfg.get("usage", "private_test")
    if use not in USAGES:
        raise PhotoError("PHO-USAGE", f"uso «{use}» no admitido: {', '.join(USAGES)}.")
    on_missing = cfg.get("on_missing", "fail")
    if on_missing not in ("fail", "omit"):
        raise PhotoError("PHO-SCHEMA", "on_missing debe ser «fail» u «omit».")
    cfg_dir = os.path.dirname(os.path.abspath(path))
    root = os.path.join(cfg_dir, cfg.get("root", "."))
    if not os.path.isdir(root):
        raise PhotoError("PHO-PATH", "la raíz de fotografías no existe.")
    assets, missing = {}, set()
    for a in cfg.get("assets") or []:
        aid = a.get("id")
        if not aid or aid in assets or aid in missing:
            raise PhotoError("PHO-SCHEMA", f"identificador de recurso vacío o repetido: {aid!r}.")
        kind, origin = a.get("kind"), a.get("origin", "unknown")
        if kind not in KINDS:
            raise PhotoError("PHO-SCHEMA", f"{aid}: kind debe ser {', '.join(KINDS)}.")
        if origin not in ORIGINS:
            raise PhotoError("PHO-SCHEMA", f"{aid}: origin debe ser {', '.join(ORIGINS)}.")
        real = _confined(root, a.get("path"))
        if not os.path.isfile(real):
            sev = "ERROR" if on_missing == "fail" else "WARNING"
            findings.append(_finding("PHO-MISSING", sev, f"Recurso no disponible: {a.get('path')} ({aid}).", asset=aid))
            missing.add(aid)
            continue
        with open(real, "rb") as fh:
            data = fh.read()
        mime, size, clean, stripped = read_image(data)
        alt = (a.get("alt") or "").strip()
        if kind == "decorative":
            if alt:
                findings.append(_finding("PHO-ALT", "WARNING", f"{aid}: una imagen decorativa no lleva alternativa textual; se ignora.", asset=aid))
            alt = ""
        elif not alt:
            findings.append(_finding("PHO-ALT", "ERROR", f"{aid}: la imagen {kind} requiere texto alternativo.", asset=aid))
        if kind == "informative" and (known_source_ids is None or a.get("source_id") not in known_source_ids):
            findings.append(_finding("PHO-INFO-UNLINKED", "ERROR",
                                     f"{aid}: una fotografía informativa debe enlazar un source_id existente del informe; "
                                     "las decorativas y contextuales no prueban afirmaciones.", asset=aid))
        if use == "distribution" and origin != "original_work":
            findings.append(_finding("PHO-LICENSE", "ERROR",
                                     f"{aid}: distribución exige evidencia de licencia por archivo (D-8); origen declarado «{origin}».", asset=aid))
        elif origin == "unknown":
            findings.append(_finding("PHO-ORIGIN", "WARNING", f"{aid}: origen desconocido; solo apto para prueba privada.", asset=aid))
        if stripped:
            findings.append(_finding("PHO-METADATA", "WARNING", f"{aid}: se eliminaron metadatos del binario incrustado: {', '.join(stripped)}.", asset=aid))
        focal = a.get("focal") or {"x": 0.5, "y": 0.5}
        fx, fy = focal.get("x", 0.5), focal.get("y", 0.5)
        if not (isinstance(fx, (int, float)) and isinstance(fy, (int, float)) and 0 <= fx <= 1 and 0 <= fy <= 1):
            raise PhotoError("PHO-SCHEMA", f"{aid}: el punto focal debe estar entre 0 y 1.")
        assets[aid] = Asset(id=aid, kind=kind, origin=origin, rel_path=a["path"], mime=mime, size=size, data=clean, stripped=stripped,
                            alt=alt, caption=(a.get("caption") or "").strip(), focal=(float(fx), float(fy)), source_id=a.get("source_id"),
                            sha256=hashlib.sha256(data).hexdigest())
    exceptions = list(cfg.get("exceptions") or [])
    placements, used = [], {}
    for p in cfg.get("placements") or []:
        slot = p.get("slot")
        if slot not in SLOTS:
            raise PhotoError("PHO-SCHEMA", f"slot «{slot}» no admitido: {', '.join(SLOTS)}.")
        page_type, default_t = SLOTS[slot]
        treatment = p.get("treatment", default_t)
        if treatment not in ALLOWED_TREATMENTS[page_type]:
            findings.append(_finding("PHO-TREATMENT", "ERROR", f"{slot}: el tratamiento «{treatment}» no está permitido para «{page_type}».", slot=slot))
            continue
        if treatment not in ("full_bleed", "side_column", "panoramic_band"):
            findings.append(_finding("PHO-TREATMENT", "ERROR", f"{slot}: «{treatment}» no está implementado en esta versión.", slot=slot))
            continue
        aid = p.get("asset")
        if aid in missing:
            findings.append(_finding("PHO-OMITTED", "WARNING", f"{slot}: omitido por recurso no disponible ({aid}).", slot=slot))
            continue
        if aid not in assets:
            raise PhotoError("PHO-SCHEMA", f"{slot}: recurso «{aid}» no declarado.")
        sid = p.get("section_id")
        if slot in ("opening", "analytic"):
            if not sid or (section_ids is not None and sid not in section_ids):
                findings.append(_finding("PHO-SLOT-SECTION", "ERROR", f"{slot}: section_id «{sid}» no existe en el informe.", slot=slot))
                continue
        box = box_for(slot, treatment)
        pct = surface_pct([box])
        exc = next((e for e in exceptions if e.get("slot") == slot and e.get("section_id") == sid), None)
        rec = {"slot": slot, "page_type": page_type, "treatment": treatment, "asset": aid, "section_id": sid,
               "surface_pct": pct, "surface_basis": "union_photo_overlays_full_page"}
        if page_type in SPECIAL_PAGE_TYPES or pct >= INTERIOR_SURFACE_LIMIT_PCT:
            if not exc or not (exc.get("justification") or "").strip():
                findings.append(_finding("PHO-EXC", "ERROR",
                                         f"{slot}: superficie {pct} % sin excepción registrada, individual y justificada (D-3); "
                                         "ninguna excepción previa de VIS-02F es genérica.", slot=slot))
                continue
            declared = exc.get("declared_surface_pct")
            if declared is None or abs(float(declared) - pct) > EXCEPTION_TOLERANCE_PCT:
                findings.append(_finding("PHO-EXC-MISMATCH", "ERROR",
                                         f"{slot}: superficie declarada {declared} % ≠ medida {pct} %.", slot=slot))
                continue
            rec["exception"] = {"justification": exc["justification"].strip(), "declared_surface_pct": float(declared),
                                "approved_by": exc.get("approved_by") or None,
                                "approval_status": "declarada en el archivo de configuración; no verificada"}
        a = assets[aid]
        bw, bh = box[2], box[3]
        scale = max(bw / a.size[0], bh / a.size[1])
        visible_w, visible_h = bw / scale, bh / scale
        ppp = round(visible_w / (bw / 25.4), 1)
        crop = round(100.0 * (1 - (visible_w * visible_h) / (a.size[0] * a.size[1])), 1)
        rec.update({"effective_ppp": ppp, "crop_pct": crop, "box_mm": [round(v, 1) for v in box]})
        if ppp < EFFECTIVE_PPP_MIN:
            findings.append(_finding("PHO-RES", "WARNING", f"{slot}: resolución efectiva {ppp} ppp < {EFFECTIVE_PPP_MIN} (PH-06, propuesta).", slot=slot))
        if crop > 60:
            findings.append(_finding("PHO-CROP", "WARNING", f"{slot}: el recorte descarta el {crop} % de la imagen; revisar el punto focal.", slot=slot))
        used[aid] = used.get(aid, 0) + 1
        placements.append(rec)
    for aid, n in used.items():
        if n > 1:
            findings.append(_finding("PHO-DUP", "WARNING", f"{aid}: la misma fotografía se usa {n} veces.", asset=aid))
    return PhotoSet(use, assets, placements, exceptions, findings, os.path.abspath(path), on_missing)


def image_tag(asset: Asset, cls: str, box_w_mm: float, box_h_mm: float, extra: str = "") -> str:
    """`<img>` incrustado (data:), sin deformación (`object-fit: cover`), con punto focal como posición del recorte."""
    pos = f"{asset.focal[0] * 100:.1f}% {asset.focal[1] * 100:.1f}%"
    alt = asset.alt.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    hidden = ' aria-hidden="true" role="presentation"' if asset.kind == "decorative" else ""
    return (f'<img class="ph {cls}" alt="{alt}" src="{asset.data_uri()}" style="object-position:{pos}" '
            f'data-photo-id="{asset.id}" data-photo-kind="{asset.kind}"{hidden}{extra}>')
