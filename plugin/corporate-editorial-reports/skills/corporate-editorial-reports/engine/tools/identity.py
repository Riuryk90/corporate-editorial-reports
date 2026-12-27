#!/usr/bin/env python3
"""Identidad corporativa configurable (ID-01) — contrato, validación y resolución de tokens.

**[EXPERIMENTAL].** Un *perfil de identidad* es un archivo JSON **independiente** de `report-input` y de la
presentación (`--presentation`): se reutiliza entre informes y no contiene datos, cifras ni fechas. Solo puede
cambiar la **apariencia** (colores corporativos, logotipo opcional, preferencia tipográfica, tratamiento de marca);
no altera datos, cálculos, fuentes, estados de evidencia, advertencias, comparabilidad ni el significado de los
indicadores. Los colores semánticos (advertencia, evidencia, eje) **no son configurables**.

Reglas (VIS-08/09/10 y ID-01):

- Perfil vacío o ausente = comportamiento predeterminado del motor, byte a byte.
- Cada token resuelto declara su procedencia: `explicit`, `default`, `derived` (regla determinista) o `unconfigured`.
- Un color institucional suministrado **nunca se modifica en silencio**: si no cumple el contraste de un rol, ese
  rol usa una alternativa segura documentada (`IDN-CONTRAST-FALLBACK`, con la variante propuesta, no aplicada) o,
  con `contrast_policy: "strict"`, el perfil se rechaza.
- Logotipo local PNG o SVG restringido; sin referencias remotas, scripts ni contenido activo.
- Tipografía: solo familias del catálogo (existentes y con licencia conocida); la familia solicitada, la usada y el
  respaldo se informan; una familia no encontrada **no** se declara disponible.
- El contraste se mide con la razón de luminancia relativa; **no se declara conformidad normativa de accesibilidad**.

Solo biblioteca estándar. No usa la red. Solo lee: el perfil y el logotipo bajo su carpeta.

Uso:
    python -I -B -X utf8 tools/identity.py PERFIL.json            # valida y resuelve (JSON por stdout)
    python -I -B -X utf8 tools/identity.py --print-schema

Códigos de salida: 0 válido (puede haber advertencias); 2 perfil inválido; 3 lectura/uso; 4 defecto interno.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import struct
import sys
import zlib
import xml.etree.ElementTree as ET

IDENTITY_VERSION = "0.1"
MAX_PROFILE_BYTES = 64 * 1024
MAX_PNG_BYTES = 512 * 1024
MAX_SVG_BYTES = 128 * 1024
MAX_LOGO_PX = 8000
LOGO_BOX_MM = (60.0, 14.0)  # ancho y alto máximos en portada
LOGO_MIN_DPI = 150.0  # sin ampliar un PNG por debajo de esta densidad efectiva
TEXT_MIN_RATIO = 4.5  # texto: razón de luminancia mínima (medida de apoyo, no una declaración normativa)
GRAPHIC_MIN_RATIO = 3.0  # objetos gráficos (barras, líneas, trazos)
SERIES_ADJACENT_MIN = 1.25  # heurística propia (no normativa) para series contiguas
TREATMENTS = ("restrained", "expressive", "structural")
CONTRAST_POLICIES = ("fallback", "strict")
COLOR_ROLES = ("primary", "secondary", "accent", "background", "surface", "text", "heading")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

# ------------------------------------------------------------------------------------------- valores predeterminados
# Paleta provisional del motor (idéntica a la que traía `layout_html`): con un perfil vacío el HTML no cambia.
DEFAULT_TOKENS = {
    "backdrop": "#e6e8eb", "paper": "#fff", "surface": "#f7f9fb", "surface_2": "#eef2f6",
    "text": "#1f2933", "heading": "#102a43", "ink_2": "#243b53", "ink_3": "#3e4c59", "muted": "#52606d",
    "rule": "#9aa5b1", "rule_soft": "#cbd2d9", "grid": "#d9dee3",
    "primary": "#1b4f72", "primary_text": "#1b4f72", "table_head": "#1b4f72", "on_table_head": "#fff",
    "secondary": "#2e6c8e", "accent": "#2e6c8e",
    "seg2": "#6fa3bd", "seg3": "#b9d3de", "seg4": "#dbe7ee", "seg5": "#eef2f6",
    "sem_conflict": "#9b1c1c", "sem_insufficient": "#7c5e10", "sem_pending": "#364fc7", "sem_axis": "#7a1f1f",
}
# Clase de cada token (matriz de tokens): corporativo, editorial, datos, semántico, advertencia, evidencia.
TOKEN_CLASS = {
    "backdrop": "editorial", "paper": "editorial", "surface": "editorial", "surface_2": "editorial",
    "text": "editorial", "heading": "editorial", "ink_2": "editorial", "ink_3": "editorial", "muted": "editorial",
    "rule": "editorial", "rule_soft": "editorial", "grid": "datos",
    "primary": "corporativo", "primary_text": "corporativo", "table_head": "corporativo", "on_table_head": "corporativo",
    "secondary": "corporativo", "accent": "corporativo",
    "seg2": "datos", "seg3": "datos", "seg4": "datos", "seg5": "datos",
    "sem_conflict": "evidencia", "sem_insufficient": "evidencia", "sem_pending": "evidencia", "sem_axis": "advertencia",
}
SEMANTIC_TOKENS = ("sem_conflict", "sem_insufficient", "sem_pending", "sem_axis")  # nunca configurables

DEFAULT_FONTS = {"body": ("Noto Sans", "DejaVu Sans", "sans-serif"), "heading": ("Noto Serif", "DejaVu Serif", "serif")}

# Catálogo de familias admitidas: existen en la máquina de pruebas y su licencia se leyó de la tabla `name` de los
# archivos locales (sin certificado independiente). No se distribuye ningún archivo tipográfico.
FONT_CATALOG = {
    "Noto Sans": {"generic": "sans-serif", "files": ("NotoSans-Regular.ttf", "NotoSans-Bold.ttf"), "pdf": "NotoSans",
                  "license": "SIL Open Font License 1.1"},
    "Noto Serif": {"generic": "serif", "files": ("NotoSerif-Regular.ttf", "NotoSerif-Bold.ttf"), "pdf": "NotoSerif",
                   "license": "SIL Open Font License 1.1"},
    "DejaVu Sans": {"generic": "sans-serif", "files": ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"), "pdf": "DejaVuSans",
                    "license": "Licencia de las fuentes DejaVu (Bitstream Vera, dominio libre en las modificaciones)"},
    "DejaVu Serif": {"generic": "serif", "files": ("DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf"), "pdf": "DejaVuSerif",
                     "license": "Licencia de las fuentes DejaVu (Bitstream Vera, dominio libre en las modificaciones)"},
    "Liberation Sans": {"generic": "sans-serif", "files": ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"),
                        "pdf": "LiberationSans", "license": "SIL Open Font License 1.1"},
    "Liberation Serif": {"generic": "serif", "files": ("LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf"),
                         "pdf": "LiberationSerif", "license": "SIL Open Font License 1.1"},
    "Carlito": {"generic": "sans-serif", "files": ("Carlito-Regular.ttf", "Carlito-Bold.ttf"), "pdf": "Carlito",
                "license": "SIL Open Font License 1.1 (nombre reservado)"},
    "Caladea": {"generic": "serif", "files": ("Caladea-Regular.ttf", "Caladea-Bold.ttf"), "pdf": "Caladea",
                "license": "Apache License 2.0"},
}
FONT_LICENSES_BY_PDF_FAMILY = {v["pdf"]: v["license"] for v in FONT_CATALOG.values()}

# Especificación declarativa del contrato (genera el esquema JSON y las comprobaciones de estructura).
SPEC = {
    "identity_version": {"type": "string", "enum": [IDENTITY_VERSION], "doc": "Versión del contrato; opcional."},
    "organization": {"type": "object", "keys": {
        "name": {"type": "string", "max": 120, "doc": "Nombre de la organización (texto alternativo del logotipo); no sustituye al del informe."},
    }},
    "logo": {"type": "object", "keys": {
        "path": {"type": "string", "max": 200, "doc": "Ruta relativa al perfil de un PNG o SVG restringido."},
        "path_on_dark": {"type": "string", "max": 200, "doc": "Variante para fondo oscuro (opcional)."},
        "alt": {"type": "string", "max": 120, "doc": "Texto alternativo; por defecto, el nombre de la organización."},
    }, "required": ("path",)},
    "colors": {"type": "object", "keys": {r: {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"} for r in COLOR_ROLES}},
    "typography": {"type": "object", "keys": {
        "body": {"type": "string", "enum": tuple(FONT_CATALOG), "doc": "Familia solicitada para el texto."},
        "heading": {"type": "string", "enum": tuple(FONT_CATALOG), "doc": "Familia solicitada para títulos."},
    }},
    "brand": {"type": "object", "keys": {
        "treatment": {"type": "string", "enum": TREATMENTS, "doc": "Tratamiento de marca (portada, reglas, tarjetas)."},
    }},
    "contrast_policy": {"type": "string", "enum": CONTRAST_POLICIES,
                        "doc": "`fallback` (predeterminada): alternativa segura con aviso; `strict`: rechaza el perfil."},
    "metadata": {"type": "object", "keys": {
        "legal_name": {"type": "string", "max": 160}, "tagline": {"type": "string", "max": 160},
        "website": {"type": "string", "max": 160}, "notes": {"type": "string", "max": 400},
    }, "doc": "Solo se transporta al informe de construcción; no se muestra en el informe."},
}

FINDING_CODES = {
    "IDN-JSON": "ERROR", "IDN-ROOT-TYPE": "ERROR", "IDN-TYPE": "ERROR", "IDN-UNKNOWN-KEY": "ERROR",
    "IDN-VALUE": "ERROR", "IDN-COLOR-INVALID": "ERROR", "IDN-VERSION": "ERROR", "IDN-SEMANTIC-LOCKED": "ERROR",
    "IDN-LOGO-PATH": "ERROR", "IDN-LOGO-MISSING": "ERROR", "IDN-LOGO-FORMAT": "ERROR", "IDN-LOGO-CORRUPT": "ERROR",
    "IDN-LOGO-SIZE": "ERROR", "IDN-LOGO-ACTIVE": "ERROR", "IDN-LOGO-DIMENSIONS": "ERROR",
    "IDN-FONT-UNSUPPORTED": "ERROR", "IDN-CONTRAST-STRICT": "ERROR",
    "IDN-CONTRAST-FALLBACK": "WARNING", "IDN-SERIES-FALLBACK": "WARNING", "IDN-FONT-UNAVAILABLE": "WARNING",
    "IDN-FONT-GLYPHS": "WARNING", "IDN-LOGO-SMALL": "WARNING", "IDN-LOGO-PLATE": "INFO",
    "IDN-EMPTY": "INFO", "IDN-DERIVED": "INFO",
}


class IdentityError(Exception):
    """Perfil no utilizable: `findings` contiene los hallazgos (al menos un ERROR)."""

    def __init__(self, findings):
        super().__init__("perfil de identidad inválido")
        self.findings = findings


def _f(code, path, message):
    return {"code": code, "severity": FINDING_CODES[code], "path": path, "message": message}


# ----------------------------------------------------------------------------------------------------- color
def _expand(hexcolor: str) -> str:
    h = hexcolor.lower()
    if len(h) == 4:
        h = "#" + "".join(ch * 2 for ch in h[1:])
    return h


def _rgb(hexcolor: str):
    h = _expand(hexcolor)
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, int(round(v)))):02x}" for v in rgb)


def _lin(c: int) -> float:
    s = c / 255.0
    return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4


def luminance(hexcolor: str) -> float:
    r, g, b = _rgb(hexcolor)
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)


def mix(a: str, b: str, t: float) -> str:
    """Mezcla determinista: `t` es la fracción de `b`."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def _variant_for(color: str, against: str, minimum: float) -> str | None:
    """Variante propuesta (no aplicada): oscurece (o aclara) el color suministrado hasta cumplir el mínimo."""
    toward = "#000000" if luminance(against) > 0.5 else "#ffffff"
    for step in range(1, 21):
        cand = mix(color, toward, step * 0.05)
        if contrast_ratio(cand, against) >= minimum:
            return cand
    return None


# ----------------------------------------------------------------------------------------------- estructura
class _DupKeys(Exception):
    pass


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise _DupKeys(k)
        out[k] = v
    return out


def _const(name):
    raise ValueError(name)


def parse_profile_bytes(data: bytes):
    """JSON estricto (UTF-8, sin claves repetidas ni NaN/Infinity). Devuelve (objeto, hallazgos)."""
    if len(data) > MAX_PROFILE_BYTES:
        return None, [_f("IDN-VALUE", "$", f"el perfil supera {MAX_PROFILE_BYTES // 1024} KiB")]
    try:
        obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_pairs, parse_constant=_const)
    except UnicodeDecodeError:
        return None, [_f("IDN-JSON", "$", "el perfil no es UTF-8 válido")]
    except _DupKeys as exc:
        return None, [_f("IDN-JSON", "$", f"clave repetida: «{str(exc)[:40]}»")]
    except (ValueError, RecursionError):
        return None, [_f("IDN-JSON", "$", "el perfil no es JSON válido")]
    return obj, []


def _check_structure(obj, findings):
    if not isinstance(obj, dict):
        findings.append(_f("IDN-ROOT-TYPE", "$", "el perfil debe ser un objeto JSON"))
        return
    for key, val in obj.items():
        if key not in SPEC:
            findings.append(_f("IDN-UNKNOWN-KEY", f"$.{key}"[:60], f"clave desconocida «{str(key)[:40]}»"))
            continue
        _check_node(val, SPEC[key], f"$.{key}", findings)


def _check_node(val, spec, path, findings):
    t = spec["type"]
    if t == "string":
        if not isinstance(val, str):
            findings.append(_f("IDN-TYPE", path, "debe ser un texto"))
            return
        if not val.strip() or any(ord(c) < 32 for c in val):
            findings.append(_f("IDN-VALUE", path, "debe ser un texto no vacío, sin caracteres de control"))
        elif len(val) > spec.get("max", 400):
            findings.append(_f("IDN-VALUE", path, f"supera {spec.get('max', 400)} caracteres"))
        elif "enum" in spec and val not in spec["enum"]:
            code = "IDN-FONT-UNSUPPORTED" if path.startswith("$.typography") else "IDN-VALUE"
            findings.append(_f(code, path, f"valor no admitido «{val[:40]}»; admitidos: {', '.join(spec['enum'])}"))
        elif "pattern" in spec and not _HEX.match(val):
            findings.append(_f("IDN-COLOR-INVALID", path, "color inválido: use #RRGGBB (seis dígitos hexadecimales)"))
        return
    if not isinstance(val, dict):
        findings.append(_f("IDN-TYPE", path, "debe ser un objeto"))
        return
    for key, sub in val.items():
        if key not in spec["keys"]:
            code = "IDN-SEMANTIC-LOCKED" if key.startswith("sem_") or key in ("warning", "evidence", "conflict", "polarity") else "IDN-UNKNOWN-KEY"
            msg = ("los colores semánticos (advertencia, evidencia, polaridad) no son configurables"
                   if code == "IDN-SEMANTIC-LOCKED" else f"clave desconocida «{str(key)[:40]}»")
            findings.append(_f(code, f"{path}.{str(key)[:40]}", msg))
            continue
        _check_node(sub, spec["keys"][key], f"{path}.{key}", findings)
    for req in spec.get("required", ()):
        if req not in val:
            findings.append(_f("IDN-VALUE", path, f"falta el campo obligatorio «{req}»"))


# --------------------------------------------------------------------------------------------------- logotipo
_SVG_NS = "http://www.w3.org/2000/svg"
_SVG_TAGS = {"svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "defs", "linearGradient",
             "radialGradient", "stop", "title", "desc"}
_SVG_ATTRS = {"d", "x", "y", "cx", "cy", "r", "rx", "ry", "x1", "y1", "x2", "y2", "points", "width", "height", "viewBox",
              "fill", "fill-opacity", "fill-rule", "clip-rule", "stroke", "stroke-width", "stroke-linecap",
              "stroke-linejoin", "stroke-opacity", "opacity", "transform", "id", "offset", "stop-color", "stop-opacity",
              "gradientUnits", "gradientTransform", "preserveAspectRatio", "version", "role"}
_URL_LOCAL = re.compile(r"^url\(#[A-Za-z0-9_-]{1,40}\)$")
_BAD_VALUE = re.compile(r"(?i)(javascript:|data:|https?:|file:|//|@import|expression\(|<|>|&#|\\)")
_ID_OK = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,39}$")
_DIM = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(?:px)?\s*$")


def _logo_path(base: str, rel, label: str, findings):
    """Ruta relativa y local bajo la carpeta del perfil. Devuelve la ruta real o None."""
    if not isinstance(rel, str) or not rel:
        return None
    bad = (os.path.isabs(rel) or rel.startswith(("/", "\\")) or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", rel)
           or "//" in rel or any(c in rel for c in '<>"|?*%\x00') or any(ord(c) < 32 for c in rel))
    parts = re.split(r"[\\/]", rel)
    if bad or ".." in parts or "." in parts[:-1]:
        findings.append(_f("IDN-LOGO-PATH", label, "ruta no permitida: debe ser relativa y estar dentro de la carpeta del perfil "
                                                  "(sin URL, unidades, «..» ni caracteres especiales)"))
        return None
    full = os.path.join(base, *parts)
    real, base_real = os.path.realpath(full), os.path.realpath(base)
    try:
        inside = os.path.commonpath([real, base_real]) == base_real
    except ValueError:
        inside = False
    if not inside:
        findings.append(_f("IDN-LOGO-PATH", label, "la ruta sale de la carpeta del perfil (enlaces simbólicos incluidos)"))
        return None
    if not os.path.isfile(real):
        findings.append(_f("IDN-LOGO-MISSING", label, "el logotipo no existe o no es un archivo"))
        return None
    return real


def _png_info(data: bytes, label: str, findings):
    sig = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(sig):
        findings.append(_f("IDN-LOGO-FORMAT", label, "el contenido no es un PNG (firma incorrecta)"))
        return None
    pos, first, width, height, seen_end, idat = 8, True, 0, 0, False, False
    while pos < len(data):
        if pos + 8 > len(data):
            findings.append(_f("IDN-LOGO-CORRUPT", label, "PNG truncado"))
            return None
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        end = pos + 8 + length + 4
        if end > len(data) or length > MAX_PNG_BYTES:
            findings.append(_f("IDN-LOGO-CORRUPT", label, "PNG truncado o con un bloque desmesurado"))
            return None
        body = data[pos + 8:pos + 8 + length]
        crc = struct.unpack(">I", data[pos + 8 + length:end])[0]
        if zlib.crc32(ctype + body) & 0xFFFFFFFF != crc:
            findings.append(_f("IDN-LOGO-CORRUPT", label, "PNG con suma de verificación (CRC) incorrecta"))
            return None
        if first:
            if ctype != b"IHDR" or length != 13:
                findings.append(_f("IDN-LOGO-CORRUPT", label, "PNG sin cabecera IHDR válida"))
                return None
            width, height = struct.unpack(">II", body[:8])
            first = False
        elif ctype == b"acTL":
            findings.append(_f("IDN-LOGO-FORMAT", label, "PNG animado (APNG) no admitido"))
            return None
        elif ctype == b"IDAT":
            idat = True
        elif ctype == b"IEND":
            seen_end = True
            pos = end
            break
        pos = end
    if not seen_end or not idat or pos != len(data):
        findings.append(_f("IDN-LOGO-CORRUPT", label, "PNG sin IDAT/IEND o con datos tras IEND"))
        return None
    if not (1 <= width <= MAX_LOGO_PX and 1 <= height <= MAX_LOGO_PX):
        findings.append(_f("IDN-LOGO-DIMENSIONS", label, f"dimensiones fuera de rango (1 a {MAX_LOGO_PX} px)"))
        return None
    return {"format": "png", "width": float(width), "height": float(height), "pixels": (width, height)}


def _svg_info(data: bytes, label: str, findings):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        findings.append(_f("IDN-LOGO-CORRUPT", label, "el SVG no es UTF-8"))
        return None
    low = text.lower()
    for marker in ("<!doctype", "<!entity", "<?xml-stylesheet", "<![cdata["):
        if marker in low:
            findings.append(_f("IDN-LOGO-ACTIVE", label, f"el SVG contiene «{marker}», no admitido (entidades, hojas de estilo o CDATA)"))
            return None
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        findings.append(_f("IDN-LOGO-CORRUPT", label, "el SVG está malformado"))
        return None
    if root.tag != f"{{{_SVG_NS}}}svg":
        findings.append(_f("IDN-LOGO-FORMAT", label, "el elemento raíz debe ser <svg> del espacio de nombres SVG"))
        return None
    count = 0

    def walk(node, depth):
        nonlocal count
        count += 1
        if count > 2000 or depth > 20:
            findings.append(_f("IDN-LOGO-SIZE", label, "el SVG es demasiado complejo (más de 2000 nodos o 20 niveles)"))
            return False
        ns, _, local = node.tag.partition("}") if node.tag.startswith("{") else ("", "", node.tag)
        if ns != "{" + _SVG_NS or local not in _SVG_TAGS:
            findings.append(_f("IDN-LOGO-ACTIVE", label, f"elemento SVG no permitido «{local[:30]}» "
                                                          "(scripts, imágenes, estilos, texto y objetos externos están excluidos)"))
            return False
        for name, val in node.attrib.items():
            if name.startswith("{") or name not in _SVG_ATTRS or name.lower().startswith("on"):
                findings.append(_f("IDN-LOGO-ACTIVE", label, f"atributo SVG no permitido «{name[-30:]}»"))
                return False
            if _BAD_VALUE.search(val) or ("url(" in val.lower() and not _URL_LOCAL.match(val.strip())):
                findings.append(_f("IDN-LOGO-ACTIVE", label, f"valor de atributo no permitido en «{name}» (referencias externas o activas)"))
                return False
            if name == "id" and not _ID_OK.match(val):
                findings.append(_f("IDN-LOGO-ACTIVE", label, "identificador SVG no permitido"))
                return False
        if local in ("title", "desc"):
            if len(list(node)) or _BAD_VALUE.search(node.text or ""):
                findings.append(_f("IDN-LOGO-ACTIVE", label, "contenido no permitido en <title>/<desc>"))
                return False
        elif (node.text or "").strip() or any((c.tail or "").strip() for c in node):
            findings.append(_f("IDN-LOGO-ACTIVE", label, "texto suelto en el SVG (los rótulos deben ser trazados, no texto)"))
            return False
        return all(walk(child, depth + 1) for child in node)

    if not walk(root, 0):
        return None
    vb = root.attrib.get("viewBox")
    width = height = None
    if vb:
        nums = vb.replace(",", " ").split()
        try:
            if len(nums) == 4:
                width, height = float(nums[2]), float(nums[3])
        except ValueError:
            pass
    if width is None:
        mw, mh = _DIM.match(root.attrib.get("width", "")), _DIM.match(root.attrib.get("height", ""))
        if mw and mh:
            width, height = float(mw.group(1)), float(mh.group(1))
    if not width or not height or width <= 0 or height <= 0:
        findings.append(_f("IDN-LOGO-DIMENSIONS", label, "el SVG necesita `viewBox` o `width` y `height` numéricos y positivos"))
        return None
    return {"format": "svg", "width": width, "height": height, "pixels": None}


def load_logo(base: str, rel, label: str, findings):
    """Valida un logotipo local y devuelve su descripción (con `data_uri`), o None si hay errores."""
    real = _logo_path(base, rel, label, findings)
    if real is None:
        return None
    ext = os.path.splitext(real)[1].lower()
    if ext not in (".png", ".svg"):
        findings.append(_f("IDN-LOGO-FORMAT", label, "formato no admitido: solo PNG y SVG restringido"))
        return None
    limit = MAX_PNG_BYTES if ext == ".png" else MAX_SVG_BYTES
    try:
        size = os.path.getsize(real)
        if size == 0 or size > limit:
            findings.append(_f("IDN-LOGO-SIZE", label, f"tamaño no admitido (máximo {limit // 1024} KiB, no vacío)"))
            return None
        with open(real, "rb") as fh:
            data = fh.read(limit + 1)
    except OSError:
        findings.append(_f("IDN-LOGO-MISSING", label, "no se puede leer el logotipo"))
        return None
    info = _png_info(data, label, findings) if ext == ".png" else _svg_info(data, label, findings)
    if info is None:
        return None
    ratio = info["width"] / info["height"]
    if ratio > 10 or ratio < 0.1:
        findings.append(_f("IDN-LOGO-DIMENSIONS", label, "proporción extrema (más de 10:1): no se admite"))
        return None
    # Caja de visualización: conserva la proporción original, no recorta y no amplía un PNG por debajo de 150 ppp.
    max_w, max_h = LOGO_BOX_MM
    if info["pixels"]:
        max_w = min(max_w, info["pixels"][0] * 25.4 / LOGO_MIN_DPI)
        if info["pixels"][0] < 200:
            findings.append(_f("IDN-LOGO-SMALL", label, f"PNG de {info['pixels'][0]} px de ancho: la resolución es baja; se limita su tamaño"))
    scale = min(max_w / info["width"], max_h / info["height"])
    if info["pixels"]:
        scale = min(scale, 25.4 / LOGO_MIN_DPI)
    w_mm, h_mm = round(info["width"] * scale, 2), round(info["height"] * scale, 2)
    mime = "image/png" if info["format"] == "png" else "image/svg+xml"
    return {"format": info["format"], "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "intrinsic": [info["width"], info["height"]], "display_mm": [w_mm, h_mm],
            "data_uri": f"data:{mime};base64," + base64.b64encode(data).decode("ascii")}


# ---------------------------------------------------------------------------------------------------- tipografía
def font_dirs():
    """Carpetas de fuentes del sistema (solo Windows verificado; otras plataformas NOT TESTED)."""
    dirs = []
    if os.name == "nt":
        dirs.append(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
    else:
        dirs += ["/Library/Fonts", "/System/Library/Fonts", "/usr/share/fonts", "/usr/local/share/fonts",
                 os.path.expanduser("~/Library/Fonts"), os.path.expanduser("~/.fonts"),
                 os.path.expanduser("~/.local/share/fonts")]
    return [d for d in dirs if os.path.isdir(d)]


def probe_font(family: str) -> dict:
    """¿Están en el sistema los archivos Regular y Bold de la familia del catálogo? (solo lee nombres de archivo)."""
    spec = FONT_CATALOG[family]
    found = {}
    wanted = {f.lower(): f for f in spec["files"]}
    for root in font_dirs():
        for dirpath, _dirs, files in os.walk(root):
            for name in files:
                if name.lower() in wanted and wanted[name.lower()] not in found:
                    found[wanted[name.lower()]] = os.path.join(dirpath, name)
    regular = found.get(spec["files"][0])
    ok = all(f in found for f in spec["files"])
    return {"family": family, "status": "available" if ok else "not_found", "regular_path": regular if ok else None,
            "license": spec["license"], "pdf_family": spec["pdf"]}


def font_codepoints(path: str):
    """Conjunto de puntos de código con glifo en un TTF (cmap formatos 4 y 12; solo `struct`)."""
    with open(path, "rb") as fh:
        data = fh.read()
    num = struct.unpack(">H", data[4:6])[0]
    cmap = None
    for i in range(num):
        tag, _cs, off, ln = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        if tag == b"cmap":
            cmap = data[off:off + ln]
    if cmap is None:
        return set()
    n = struct.unpack(">H", cmap[2:4])[0]
    chosen = None
    for i in range(n):
        pid, eid, off = struct.unpack(">HHI", cmap[4 + 8 * i:12 + 8 * i])
        fmt = struct.unpack(">H", cmap[off:off + 2])[0]
        if (pid, eid) in ((3, 10), (0, 4), (0, 6)) and fmt == 12:
            chosen = off
            break
        if (pid, eid) in ((3, 1), (0, 3), (0, 4)) and fmt == 4 and chosen is None:
            chosen = off
    out = set()
    if chosen is None:
        return out
    fmt = struct.unpack(">H", cmap[chosen:chosen + 2])[0]
    if fmt == 12:
        groups = struct.unpack(">I", cmap[chosen + 12:chosen + 16])[0]
        for g in range(groups):
            s, e, _gid = struct.unpack(">III", cmap[chosen + 16 + 12 * g:chosen + 28 + 12 * g])
            if e - s < 0x20000:
                out.update(range(s, e + 1))
    else:
        segx2 = struct.unpack(">H", cmap[chosen + 6:chosen + 8])[0]
        seg = segx2 // 2
        base = chosen + 14
        ends = struct.unpack(f">{seg}H", cmap[base:base + segx2])
        starts = struct.unpack(f">{seg}H", cmap[base + segx2 + 2:base + 2 * segx2 + 2])
        deltas = struct.unpack(f">{seg}h", cmap[base + 2 * segx2 + 2:base + 3 * segx2 + 2])
        ro_base = base + 3 * segx2 + 2
        ros = struct.unpack(f">{seg}H", cmap[ro_base:ro_base + segx2])
        for i in range(seg):
            for c in range(starts[i], ends[i] + 1):
                if c == 0xFFFF:
                    continue
                if ros[i] == 0:
                    gid = (c + deltas[i]) & 0xFFFF
                else:
                    pos = ro_base + 2 * i + ros[i] + 2 * (c - starts[i])
                    gid = struct.unpack(">H", cmap[pos:pos + 2])[0] if pos + 2 <= len(cmap) else 0
                    gid = (gid + deltas[i]) & 0xFFFF if gid else 0
                if gid:
                    out.add(c)
    return out


def check_glyphs(resolved: dict, text: str):
    """Hallazgos si la familia solicitada (efectiva) no cubre caracteres del texto: se usará el respaldo por carácter."""
    findings = []
    chars = sorted({c for c in text if ord(c) > 32 and not c.isspace()})
    for role in ("body", "heading"):
        info = (resolved.get("fonts") or {}).get(role) or {}
        if info.get("status") != "available" or not info.get("regular_path"):
            continue
        try:
            cps = font_codepoints(info["regular_path"])
        except (OSError, struct.error, ValueError):
            continue
        missing = [c for c in chars if ord(c) not in cps]
        info["glyphs_missing"] = "".join(missing)
        if missing:
            findings.append(_f("IDN-FONT-GLYPHS", f"$.typography.{role}",
                               f"«{info['family']}» no tiene glifo para {len(missing)} carácter(es) del informe "
                               f"({' '.join('U+%04X' % ord(c) for c in missing[:12])}); el navegador usará la fuente de respaldo o un glifo sustituto "
                               "(no se verifica cuál; revisar el PDF)"))
    return findings


# --------------------------------------------------------------------------------------------------- resolución
class Resolved:
    """Identidad resuelta: tokens con procedencia, logotipo, tipografía y decisiones. Inmutable en la práctica."""

    def accent_in_use(self):
        """ID-01-D02: `restrained` usa el acento solo si el perfil lo suministró y no fue sustituido por contraste."""
        return self.treatment == "restrained" and self.provenance["accent"]["source"] == "explicit"

    def __init__(self):
        self.tokens = dict(DEFAULT_TOKENS)
        self.provenance = {k: {"source": "default"} for k in DEFAULT_TOKENS}
        self.treatment = "restrained"
        self.treatment_source = "default"
        self.logo = None
        self.logo_dark = None
        self.org_name = None
        self.fonts = {}
        self.findings = []
        self.decisions = []
        self.metadata = {}
        self.contrast_policy = "fallback"
        self.contrast_checks = []
        self.empty = True
        self.profile_sha256 = None

    # pilas de fuentes (CSS)
    def font_stack(self, role: str) -> str:
        default = DEFAULT_FONTS[role]
        info = self.fonts.get(role)
        names = list(default)
        if info and info.get("status") == "available":
            names = [info["family"]] + [n for n in default if n != info["family"]]
        generic = names[-1] if names[-1] in ("sans-serif", "serif") else default[-1]
        quoted = [f'"{n}"' for n in names if n not in ("sans-serif", "serif")]
        return ",".join(quoted + [generic])

    def is_default_look(self) -> bool:
        return (all(p["source"] == "default" for p in self.provenance.values()) and self.treatment == "restrained"
                and self.logo is None and not any(i.get("status") == "available" for i in self.fonts.values()))

    def summary(self) -> dict:
        def logo_meta(lg):
            return None if lg is None else {k: v for k, v in lg.items() if k != "data_uri"}
        return {
            "identity_version": IDENTITY_VERSION, "profile_sha256": self.profile_sha256, "empty": self.empty,
            "default_look": self.is_default_look(), "treatment": {"value": self.treatment, "source": self.treatment_source},
            "organization": self.org_name, "contrast_policy": self.contrast_policy,
            "tokens": {k: {"value": self.tokens[k], "class": TOKEN_CLASS[k], **self.provenance[k]} for k in DEFAULT_TOKENS},
            "logo": logo_meta(self.logo), "logo_on_dark": logo_meta(self.logo_dark),
            "fonts": {role: {k: v for k, v in info.items() if k != "regular_path"} for role, info in sorted(self.fonts.items())},
            "contrast_checks": self.contrast_checks, "decisions": self.decisions, "metadata": self.metadata,
            "findings": self.findings, "not_configured": self._not_configured(),
        }

    def _not_configured(self):
        out = []
        if self.logo is None:
            out.append("logo")
        for role in ("body", "heading"):
            if role not in self.fonts:
                out.append(f"typography.{role}")
        if not self.metadata:
            out.append("metadata")
        return out


def _set(res, token, value, source, rule=None, supplied=None):
    res.tokens[token] = value
    entry = {"source": source}
    if rule:
        entry["rule"] = rule
    if supplied is not None:
        entry["supplied"] = supplied
    res.provenance[token] = entry


def _pairs_to_check(t, treatment, accent_used=False):
    """(primer plano, fondo, mínimo, uso). Solo usos reales del motor."""
    pairs = [
        ("text", "paper", TEXT_MIN_RATIO, "texto del cuerpo"), ("text", "surface", TEXT_MIN_RATIO, "texto en paneles"),
        ("heading", "paper", TEXT_MIN_RATIO, "títulos"), ("heading", "surface", TEXT_MIN_RATIO, "valores en tarjetas"),
        ("heading", "surface_2", TEXT_MIN_RATIO, "totales de tabla"),
        ("ink_2", "paper", TEXT_MIN_RATIO, "etiquetas y subtítulos"), ("ink_2", "surface", TEXT_MIN_RATIO, "etiquetas de tarjetas"),
        ("ink_3", "paper", TEXT_MIN_RATIO, "listas de límites"), ("ink_3", "surface", TEXT_MIN_RATIO, "notas"),
        ("muted", "paper", TEXT_MIN_RATIO, "cabeceras y pies"), ("muted", "surface", TEXT_MIN_RATIO, "subtítulos de tarjetas"),
        ("sem_conflict", "paper", TEXT_MIN_RATIO, "evidencia contradictoria"), ("sem_conflict", "surface", TEXT_MIN_RATIO, "evidencia contradictoria"),
        ("sem_insufficient", "paper", TEXT_MIN_RATIO, "respaldo insuficiente"), ("sem_insufficient", "surface", TEXT_MIN_RATIO, "respaldo insuficiente"),
        ("sem_pending", "paper", TEXT_MIN_RATIO, "pendiente de revisión"), ("sem_axis", "paper", TEXT_MIN_RATIO, "aviso de eje"),
        ("primary_text", "paper", TEXT_MIN_RATIO, "rótulos de recomendación"), ("primary_text", "surface", TEXT_MIN_RATIO, "rótulos"),
        ("on_table_head", "table_head", TEXT_MIN_RATIO, "texto de encabezados de tabla"),
        ("primary", "paper", GRAPHIC_MIN_RATIO, "reglas, líneas y primera serie"),
        ("primary", "surface", GRAPHIC_MIN_RATIO, "borde superior de tarjetas"),
        ("secondary", "paper", GRAPHIC_MIN_RATIO, "barras y segunda serie"),
    ]
    if treatment != "restrained" or accent_used:  # ID-01-D02: en restrained solo cuenta un acento explícito
        pairs.append(("accent", "paper", GRAPHIC_MIN_RATIO, "acentos del tratamiento de marca"))
    return pairs


def resolve(obj, base_dir: str, profile_bytes: bytes | None = None, probe=probe_font) -> Resolved:
    """Valida y resuelve un perfil ya cargado. Lanza `IdentityError` si hay errores."""
    findings = []
    _check_structure(obj, findings)
    res = Resolved()
    res.profile_sha256 = hashlib.sha256(profile_bytes).hexdigest() if profile_bytes is not None else None
    if isinstance(obj, dict) and obj.get("identity_version") not in (None, IDENTITY_VERSION) and isinstance(obj.get("identity_version"), str):
        findings = [f for f in findings if f["path"] != "$.identity_version"] + [
            _f("IDN-VERSION", "$.identity_version", f"versión no admitida; admitida: {IDENTITY_VERSION}")]
    if any(f["severity"] == "ERROR" for f in findings):
        raise IdentityError(findings)
    obj = obj or {}
    res.empty = not obj or all(k == "identity_version" for k in obj)
    if res.empty:
        res.findings = [_f("IDN-EMPTY", "$", "perfil vacío: se conserva el comportamiento predeterminado del motor")]
        return res
    res.contrast_policy = obj.get("contrast_policy", "fallback")
    org = (obj.get("organization") or {}).get("name")
    res.org_name = org
    res.metadata = dict(obj.get("metadata") or {})
    treatment = (obj.get("brand") or {}).get("treatment")
    if treatment:
        res.treatment, res.treatment_source = treatment, "explicit"

    # --- colores suministrados y derivados
    colors = {k: _expand(v) for k, v in (obj.get("colors") or {}).items()}
    sup = dict(obj.get("colors") or {})
    t = res.tokens
    if "background" in colors:
        _set(res, "paper", colors["background"], "explicit", supplied=sup["background"])
    if "heading" in colors:
        _set(res, "heading", colors["heading"], "explicit", supplied=sup["heading"])
    if "text" in colors:
        _set(res, "text", colors["text"], "explicit", supplied=sup["text"])
    if "surface" in colors:
        _set(res, "surface", colors["surface"], "explicit", supplied=sup["surface"])
        if "background" not in colors and "heading" not in colors:
            pass
    paper, heading = t["paper"], t["heading"]
    if "background" in colors or "heading" in colors:
        if "surface" not in colors:
            _set(res, "surface", mix(paper, heading, 0.025), "derived", "mezcla 2,5 % de «heading» sobre «background»")
        _set(res, "surface_2", mix(paper, heading, 0.05), "derived", "mezcla 5 % de «heading» sobre «background»")
    elif "surface" in colors:
        _set(res, "surface_2", mix(colors["surface"], heading, 0.03), "derived", "mezcla 3 % de «heading» sobre «surface»")
    if "primary" in colors:
        for tok in ("primary", "primary_text", "table_head"):
            _set(res, tok, colors["primary"], "explicit" if tok == "primary" else "derived",
                 None if tok == "primary" else "igual a «primary» (rol de texto/encabezado; se verifica el contraste)",
                 supplied=sup["primary"] if tok == "primary" else None)
    if "secondary" in colors:
        _set(res, "secondary", colors["secondary"], "explicit", supplied=sup["secondary"])
    elif "primary" in colors:
        _set(res, "secondary", mix(colors["primary"], t["paper"], 0.22), "derived", "mezcla 22 % de «background» sobre «primary»")
    if "accent" in colors:
        _set(res, "accent", colors["accent"], "explicit", supplied=sup["accent"])
    elif "secondary" in colors or "primary" in colors:
        _set(res, "accent", t["secondary"], "derived", "igual a «secondary»")
    if "primary" in colors or "secondary" in colors:
        base_c = t["secondary"]
        for tok, amt in (("seg2", 0.38), ("seg3", 0.68), ("seg4", 0.84), ("seg5", 0.92)):
            _set(res, tok, mix(base_c, t["paper"], amt), "derived", f"mezcla {int(amt * 100)} % de «background» sobre «secondary»")
    _derive_on_head(res)

    _enforce_contrast(res, colors)

    # --- logotipo
    logo_cfg = obj.get("logo")
    if logo_cfg:
        lf = []
        res.logo = load_logo(base_dir, logo_cfg.get("path"), "$.logo.path", lf)
        if logo_cfg.get("path_on_dark"):
            res.logo_dark = load_logo(base_dir, logo_cfg["path_on_dark"], "$.logo.path_on_dark", lf)
        res.findings += lf
        if res.logo is not None:
            res.logo["alt"] = logo_cfg.get("alt") or org or "Logotipo"
            if res.logo_dark is not None:
                res.logo_dark["alt"] = res.logo["alt"]
            if res.treatment == "expressive" and res.logo_dark is None:
                res.findings.append(_f("IDN-LOGO-PLATE", "$.logo", "tratamiento con banda de color y sin variante para fondo oscuro: "
                                                                      "el logotipo se coloca sobre una placa del color de fondo"))
    # --- tipografía
    for role, fam in (obj.get("typography") or {}).items():
        info = dict(probe(fam))
        info["role"] = role
        info["requested"] = fam
        if info["status"] == "available":
            info["effective"] = fam
        else:
            info["effective"] = DEFAULT_FONTS[role][0]
            res.findings.append(_f("IDN-FONT-UNAVAILABLE", f"$.typography.{role}",
                                   f"«{fam}» no se encontró en este sistema: se usa «{info['effective']}» (respaldo del motor)"))
        res.fonts[role] = info
    res.findings = sorted(res.findings + findings, key=lambda f: (f["severity"] != "ERROR", f["code"], f["path"]))
    if any(f["severity"] == "ERROR" for f in res.findings):
        raise IdentityError(res.findings)
    return res


def _derive_on_head(res):
    """Texto de cabeceras de tabla: el más contrastado entre blanco y la tinta «heading» (con la paleta predeterminada
    se conserva el valor histórico)."""
    head = res.tokens["table_head"]
    if head == DEFAULT_TOKENS["table_head"]:
        res.tokens["on_table_head"] = DEFAULT_TOKENS["on_table_head"]
        res.provenance["on_table_head"] = {"source": "default"}
        return
    white, dark = "#ffffff", res.tokens["heading"]
    best = max([(contrast_ratio(white, head), white), (contrast_ratio(dark, head), dark)])
    _set(res, "on_table_head", best[1], "derived", "el más contrastado entre blanco y «heading»")


def _measure(res):
    checks, failures = [], []
    for fg, bg, minimum, use in _pairs_to_check(res.tokens, res.treatment, res.accent_in_use()):
        ratio = contrast_ratio(res.tokens[fg], res.tokens[bg])
        checks.append({"foreground": fg, "background": bg, "ratio": round(ratio, 2), "minimum": minimum, "usage": use,
                       "result": "PASS" if ratio >= minimum else "FAIL"})
        if ratio < minimum:
            failures.append((fg, bg, minimum, use, ratio))
    return checks, failures


def _enforce_contrast(res, colors):
    """Verifica los pares de uso real y sustituye, rol por rol, lo que no cumple (nunca altera el color suministrado)."""
    policy = res.contrast_policy
    for _ in range(60):  # cada vuelta resuelve un rol; hay menos de 30 pares
        checks, failures = _measure(res)
        if not failures:
            break
        if policy == "strict":
            res.findings += [_f("IDN-CONTRAST-STRICT", "$.colors", f"«{fg}» sobre «{bg}»: razón {ratio:.2f} < {minimum} ({use})")
                             for fg, bg, minimum, use, ratio in failures]
            raise IdentityError(res.findings)
        fixed = False
        for fg, bg, minimum, use, ratio in failures:
            if fg == "on_table_head":  # derivado: el que no sirve es el fondo de la cabecera
                blame = "table_head" if res.tokens["table_head"] != DEFAULT_TOKENS["table_head"] else None
            else:
                blame = fg if res.provenance[fg]["source"] != "default" else bg if res.provenance[bg]["source"] != "default" else None
            if blame is None or res.tokens[blame] == DEFAULT_TOKENS[blame]:
                continue
            supplied = res.provenance[blame].get("supplied") or res.tokens[blame]
            other = res.tokens[bg if blame == fg else fg] if fg != "on_table_head" else res.tokens["on_table_head"]
            variant = _variant_for(res.tokens[blame], other, minimum)
            safe = _safe_alternative(blame)
            old = res.tokens[blame]
            _set(res, blame, safe[0], "default", safe[1], supplied=supplied)
            res.provenance[blame]["fallback_from"] = old
            _derive_on_head(res)
            res.decisions.append({"token": blame, "supplied": supplied, "ratio": round(ratio, 2), "minimum": minimum,
                                  "usage": use, "applied": safe[0], "applied_rule": safe[1],
                                  "proposed_variant": variant, "variant_applied": False})
            res.findings.append(_f("IDN-CONTRAST-FALLBACK", "$.colors",
                                   f"«{blame}» ({supplied}) no cumple el contraste ({use}: {ratio:.2f} < {minimum}); se usa {safe[0]} "
                                   f"({safe[1]}). Variante propuesta, sin aplicar: {variant or 'ninguna dentro de los límites'}"))
            fixed = True
            break
        if not fixed:
            break
    checks, failures = _measure(res)
    if failures:  # ni con las alternativas seguras: configuración imposible
        res.findings += [_f("IDN-CONTRAST-STRICT", "$.colors", f"sin alternativa segura: «{fg}» sobre «{bg}» razón {ratio:.2f} < {minimum}")
                         for fg, bg, minimum, _use, ratio in failures]
        raise IdentityError(res.findings)
    res.contrast_checks = checks
    _check_series(res)
    res.contrast_checks = _measure(res)[0]


def _safe_alternative(token):
    """Alternativa segura por rol (nunca modifica el color suministrado: lo sustituye solo en ese rol)."""
    if token in ("primary_text", "table_head"):
        return DEFAULT_TOKENS["heading"], "tinta editorial «heading» predeterminada"
    return DEFAULT_TOKENS[token], f"valor predeterminado del motor para «{token}»"


def _check_series(res):
    if res.provenance["seg2"]["source"] != "derived":
        return
    seq = [res.tokens["primary"], res.tokens["secondary"], res.tokens["seg2"], res.tokens["seg3"]]
    weak = [(i, contrast_ratio(seq[i], seq[i + 1])) for i in range(3) if contrast_ratio(seq[i], seq[i + 1]) < SERIES_ADJACENT_MIN]
    if not weak:
        return
    old = {k: res.tokens[k] for k in ("secondary", "seg2", "seg3", "seg4", "seg5")}
    p, paper = res.tokens["primary"], res.tokens["paper"]
    for tok, amt in (("secondary", 0.30), ("seg2", 0.52), ("seg3", 0.74), ("seg4", 0.87), ("seg5", 0.94)):
        _set(res, tok, mix(p, paper, amt), "derived", f"serie de respaldo: mezcla {int(amt * 100)} % de «background» sobre «primary»")
    res.decisions.append({"token": "series", "reason": "series contiguas casi indistinguibles", "weak_pairs": [(i, round(r, 2)) for i, r in weak],
                          "applied": "escala de respaldo derivada de «primary»", "previous": old})
    res.findings.append(_f("IDN-SERIES-FALLBACK", "$.colors", "«primary» y «secondary» producen series contiguas casi iguales "
                                                              f"(razón < {SERIES_ADJACENT_MIN}); se usa una escala derivada de «primary»"))


# ------------------------------------------------------------------------------------------------------ carga
def load_identity(path: str, probe=probe_font) -> Resolved:
    """Lee, valida y resuelve un perfil de identidad desde un archivo. `IdentityError` ante errores."""
    with open(path, "rb") as fh:
        data = fh.read(MAX_PROFILE_BYTES + 1)
    obj, findings = parse_profile_bytes(data)
    if findings:
        raise IdentityError(findings)
    return resolve(obj, os.path.dirname(os.path.abspath(path)), data, probe)


# ---------------------------------------------------------------------------------------------------- esquema
def _schema_node(spec):
    t = spec["type"]
    node = {"type": t}
    if "doc" in spec:
        node["description"] = spec["doc"]
    if t == "string":
        for k_in, k_out in (("enum", "enum"), ("pattern", "pattern"), ("max", "maxLength")):
            if k_in in spec:
                node[k_out] = list(spec[k_in]) if k_in == "enum" else spec[k_in]
        node["minLength"] = 1
    else:
        node["properties"] = {k: _schema_node(v) for k, v in spec["keys"].items()}
        node["additionalProperties"] = False
        if spec.get("required"):
            node["required"] = list(spec["required"])
    return node


def build_json_schema() -> dict:
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "corporate-identity-0.1",
            "title": "Perfil de identidad corporativa (ID-01, preliminar)", "type": "object",
            "description": "Contrato independiente de report-input. Un perfil vacío conserva el comportamiento predeterminado.",
            "properties": {k: _schema_node(v) for k, v in SPEC.items()}, "additionalProperties": False,
            "x-checked-only-by-validator": ["ruta y contenido del logotipo", "contraste", "disponibilidad tipográfica"]}


def schema_text() -> str:
    return json.dumps(build_json_schema(), ensure_ascii=False, indent=2) + "\n"


# -------------------------------------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if args == ["--print-schema"]:
            sys.stdout.write(schema_text())
            return 0
        if len(args) != 1 or args[0].startswith("-"):
            sys.stderr.write("Uso: identity.py PERFIL.json | --print-schema\n")
            return 3
        if not os.path.isfile(args[0]):
            sys.stderr.write("No se puede leer el perfil.\n")
            return 3
        try:
            res = load_identity(args[0])
        except IdentityError as exc:
            sys.stdout.write(json.dumps({"status": "invalid_identity", "findings": exc.findings}, ensure_ascii=False, indent=2) + "\n")
            return 2
        sys.stdout.write(json.dumps({"status": "ok", "identity": res.summary()}, ensure_ascii=False, indent=2) + "\n")
        return 0
    except OSError:
        sys.stderr.write("Error de lectura.\n")
        return 3
    except Exception:  # defecto interno
        sys.stderr.write("Error interno de identity: es un defecto.\n")
        return 4


if __name__ == "__main__":
    sys.exit(main())
