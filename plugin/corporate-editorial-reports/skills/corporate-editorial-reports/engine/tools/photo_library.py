#!/usr/bin/env python3
"""Biblioteca fotográfica local: catálogo, selección por concepto y preparación (**[EXPERIMENTAL]**, CER-MACRO-05).

`scan` mide cada imagen (tamaño, orientación) y propone etiquetas a partir del nombre del archivo; el significado (concepto,
tono, personas, punto focal, zona para texto) lo anota quien mira la imagen (persona o agente) y lo confirma la persona.
Una fotografía nunca es evidencia. Sin `distribution: true` el informe es de uso privado; ninguna licencia se declara
verificada aquí. Los originales solo se leen; los derivados se crean en memoria, sin metadatos. Pillow es **opcional**:
si no está, las imágenes grandes se omiten con un aviso. Sin red.

Uso: python -I -B -X utf8 tools/photo_library.py scan CARPETA --out catalogo.json
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import contextvars
import hashlib
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import photo as photo_mod  # noqa: E402
import txt_intake  # noqa: E402

try:
    import PIL.Image as PILImage
    import PIL.ImageFilter as PILImageFilter
    import PIL.ImageOps as PILImageOps
    import PIL.ImageStat as PILImageStat
except ImportError:                      # opcional: sin Pillow no se reducen ni se miden imágenes
    PILImage = PILImageFilter = PILImageOps = PILImageStat = None

MAX_PHOTO_BYTES, MAX_SOURCE_BYTES, MAX_PHOTOS_TOTAL = 6 * 1024 * 1024, 60 * 1024 * 1024, 40 * 1024 * 1024
AVOID_TAGS = {"oficina", "traje", "corporativa generica", "generica"}
# huecos de la composición (ancho × alto en mm) y lado mayor al que se reduce el derivado de cada uno
SLOTS = {"cover": (297.0, 210.0), "back": (297.0, 210.0), "side": (104.0, 210.0), "wide": (132.0, 210.0),
         "band": (297.0, 62.0), "strip": (88.0, 210.0)}                                  # A4 horizontal (predeterminado)
TARGET_PPI = 150
_PAGE_SLOTS = contextvars.ContextVar("cer_photo_slots", default=None)


def slot_size(slot: str) -> tuple:
    """Tamaño del hueco en el formato de página que se está componiendo (ver `page_slots`)."""
    return (_PAGE_SLOTS.get() or SLOTS)[slot]


@contextlib.contextmanager
def page_slots(slots: dict | None):
    """Huecos de otro formato mientras dura una construcción: idoneidad, resolución y recorte usan sus proporciones."""
    token = _PAGE_SLOTS.set(slots)
    try:
        yield
    finally:
        _PAGE_SLOTS.reset(token)
_HINTS = {"ballet": ("ballet", "disciplina", "tiempo", "precision"), "dancer": ("disciplina", "movimiento"),
          "road": ("camino", "futuro", "vision", "horizonte"), "mountain": ("montana", "resiliencia", "solidez"),
          "peak": ("cumbre", "desafio"), "snow": ("montana",), "lake": ("agua", "estabilidad"), "chess": ("estrategia", "competencia"),
          "rugby": ("competencia", "desafio", "deporte"), "fencer": ("precision", "equilibrio", "riesgo"),
          "tug": ("competencia", "equilibrio"), "cycling": ("movimiento", "esfuerzo"), "hik": ("ascenso", "resiliencia"),
          "lighthouse": ("vigilancia", "orientacion"), "bridge": ("conexion", "puente"), "plant": ("crecimiento",),
          "field": ("crecimiento", "desarrollo"), "city": ("expansion",), "skyline": ("expansion",),
          "team": ("colaboracion", "comunidad"), "office": ("oficina",), "businessman": ("traje", "oficina")}


class PhotoLibraryError(ValueError):
    pass


def _orientation(w, h):
    return "landscape" if w > h * 1.15 else "portrait" if h > w * 1.15 else "square"


def scan(folder: str) -> dict:
    """Catálogo técnico de una carpeta, con etiquetas *propuestas* por el nombre del archivo (sin revisar)."""
    photos = []
    for name in sorted(os.listdir(folder)):
        if not name.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        path = os.path.join(folder, name)
        if os.path.getsize(path) > MAX_SOURCE_BYTES:
            continue
        with open(path, "rb") as fh:
            data = fh.read()
        try:
            _mime, pixels, _clean, _stripped = photo_mod.read_image(data)
        except photo_mod.PhotoError:
            continue
        stem = txt_intake.plain(re.sub(r"-\d{4}-\d\d-\d\d.*$", "", os.path.splitext(name)[0]))
        concepts, tags = [], []
        for key, values in _HINTS.items():
            if key in stem:
                for value in values:
                    bucket = tags if value in AVOID_TAGS else concepts
                    if value not in bucket:
                        bucket.append(value)
        photos.append({"id": f"IMG-{len(photos) + 1:02d}", "file": name, "title": stem.replace("-", " "),
                       "concepts": concepts, "tags": tags, "category": "conceptual", "focal": [0.5, 0.5],
                       "width": pixels[0], "height": pixels[1], "orientation": _orientation(*pixels),
                       "people": None, "tone": None, "text_zone": None, "license": "unknown", "distribution": False,
                       "reviewed": False, "sha256": hashlib.sha256(data).hexdigest()})
    return {"version": "0.1", "photos": photos}


def _annotations(item: dict) -> dict:
    """Anotaciones de dirección artística (opcionales; ver art_direction.py). Lo mal formado se ignora."""
    words = lambda key: [txt_intake.plain(x) for x in item.get(key) or [] if isinstance(x, str)]
    box = item.get("subject_box")
    ok = isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box) \
        and 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1
    measured = item.get("metrics")
    regions = lambda value: [list(r) for r in value if isinstance(r, list) and len(r) == 4
                             and all(isinstance(v, (int, float)) for v in r) and 0 <= r[0] < r[2] <= 1
                             and 0 <= r[1] < r[3] <= 1] if isinstance(value, list) else []
    metaphor = item.get("metaphor") if isinstance(item.get("metaphor"), dict) else {}
    return {"keep": regions(item.get("keep")),          # regiones que un recorte no debe cortar (rostros, manos, acción)
            "metaphor": {k: str(metaphor[k]).strip() for k in ("property", "alternative_reading", "keep") if metaphor.get(k)},
            "place_shown": str(item.get("place_shown") or "").strip(),     # lugar que se reconoce en la imagen, si se sabe
            "subjects": words("subjects"), "functions": words("functions"), "cliches": words("cliches"),
            "authenticity": item.get("authenticity"), "subject_box": box if ok else None,
            "metrics": measured if isinstance(measured, dict) and "dhash" in measured else None,
            "sha256": item.get("sha256"), "annotated_by": item.get("annotated_by"), "title": item.get("title")}


def load(path: str | None) -> tuple:
    """(catálogo utilizable, hallazgos). El manifiesto es el de `scan` anotado, o uno mínimo {id, file, concepts}."""
    if path is None:
        return [], []
    with open(path, "rb") as fh:
        doc = json.loads(fh.read().decode("utf-8-sig"))
    root = os.path.dirname(os.path.abspath(path))
    if isinstance(doc.get("folder"), str):
        root = os.path.abspath(os.path.join(root, doc["folder"]))
    photos, findings = [], []

    def bad(ident, why):
        findings.append({"code": "IMG-SKIPPED", "severity": "WARNING", "message": f"{ident}: {why}"})

    for item in doc.get("photos") or []:
        ident = str(item.get("id") or item.get("file"))
        file = os.path.realpath(os.path.join(root, str(item.get("file") or "")))
        if not file.startswith(os.path.realpath(root) + os.sep) or not os.path.isfile(file):
            bad(ident, "no existe o está fuera de la carpeta del catálogo")
            continue
        size = os.path.getsize(file)
        if size > MAX_SOURCE_BYTES or (size > MAX_PHOTO_BYTES and PILImage is None):
            bad(ident, "demasiado grande: entregue una copia reducida")
            continue
        pixels = None
        if item.get("width") and item.get("height"):
            pixels = (int(item["width"]), int(item["height"]))
        else:
            with open(file, "rb") as fh:
                try:
                    pixels = photo_mod.read_image(fh.read())[1]
                except photo_mod.PhotoError as exc:
                    bad(ident, exc.message)
                    continue
        focal = item.get("focal") or [0.5, 0.5]
        photos.append({"id": ident, "path": file, "pixels": pixels,
                       "concepts": [txt_intake.plain(c) for c in item.get("concepts") or []],
                       "tags": {txt_intake.plain(c) for c in item.get("tags") or []},
                       "category": item.get("category") or "conceptual", "theme": item.get("theme"),
                       "people": item.get("people"), "tone": item.get("tone"), "crop": item.get("crop"),
                       "focal": (min(1, max(0, float(focal[0]))), min(1, max(0, float(focal[1])))),
                       **_annotations(item),
                       "distribution": item.get("distribution") is True, "license": item.get("license") or "unknown"})
    return photos, findings


def visible_fraction(pixels, slot: str) -> float:
    """Parte de la imagen que sobrevive al recorte «cubrir» en el hueco."""
    w, h = slot_size(slot)
    image, box = pixels[0] / pixels[1], w / h
    return min(image / box, box / image)


def effective_ppi(pixels, slot: str) -> float:
    w, h = slot_size(slot)
    return 25.4 * min(pixels[0] / w, pixels[1] / h)


def score(photo: dict, concepts: list, slot: str | None) -> float:
    """0 si no comparte ningún concepto (no se pone una imagen irrelevante) o si no sirve para el hueco."""
    own = photo["concepts"]
    hits = sum((len(concepts) - i) * (1.0 if isinstance(own, (set, frozenset)) else max(0.5, 1 - 0.1 * list(own).index(c)))
               for i, c in enumerate(concepts) if c in own)
    if not hits or slot is None:
        return hits
    if unfit(photo, slot):
        return 0
    visible, ppi = visible_fraction(photo["pixels"], slot), effective_ppi(photo["pixels"], slot)
    return hits * (0.6 + 0.4 * visible) * (1.0 if ppi >= TARGET_PPI else 0.8)


def unfit(photo: dict, slot: str) -> str:
    """Por qué la imagen no sirve para el hueco ('' si sirve): recorte no admitido, demasiado recortada o poca resolución."""
    if photo.get("crop") and slot not in photo["crop"] and not (slot == "back" and "cover" in photo["crop"]):
        return f"su catálogo no admite el recorte «{slot}»"
    if visible_fraction(photo["pixels"], slot) < 0.3 and not photo.get("crop"):
        return "quedaría visible menos del 30 % de la imagen"
    if effective_ppi(photo["pixels"], slot) < 96:
        return "resolución insuficiente para ese tamaño"
    return ""


def pick(photos: list, concepts, used: set, avoid: bool, slot: str | None = None):
    """La foto sin usar más pertinente; None si ninguna comparte concepto."""
    wanted = [txt_intake.plain(c) for c in concepts]
    best, top = None, 0
    for photo in photos:
        # imágenes con menores de edad nunca se eligen solas: exigen consentimiento que la herramienta no puede comprobar
        if photo["id"] in used or "menores" in photo["tags"] or (avoid and photo["tags"] & AVOID_TAGS):
            continue
        value = score(photo, wanted, slot)
        if value > top:
            best, top = photo, value
    if best:
        used.add(best["id"])
    return best


def data_uri(photo: dict, slot: str, cache: dict, ppi: int = TARGET_PPI) -> str:
    """Derivado en memoria para el hueco: recortado al punto focal, reducido a `ppi` aprox. (nunca ampliado) y sin metadatos."""
    key = (photo["id"], slot, ppi)
    if key in cache:
        return cache[key]
    with open(photo["path"], "rb") as fh:
        data = fh.read()
    if PILImage is not None:
        with PILImage.open(io.BytesIO(data)) as source:
            image = PILImageOps.exif_transpose(source).convert("RGB")
        width, height = slot_size(slot)
        ratio = width / height
        w, h = image.size
        cw, ch = (round(h * ratio), h) if w / h > ratio else (w, round(w / ratio))
        focal = photo.get("focal_by_slot", {}).get(slot) or photo["focal"]      # cada hueco, su encuadre comprobado
        left = min(w - cw, max(0, round(focal[0] * w - cw / 2)))
        top = min(h - ch, max(0, round(focal[1] * h - ch / 2)))
        image = image.crop((left, top, left + cw, top + ch))
        target = round(width / 25.4 * ppi)
        if image.width > target:
            image = image.resize((target, round(target / ratio)), PILImage.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=80, optimize=True)
        mime, clean = "image/jpeg", buffer.getvalue()
    else:
        mime, _pixels, clean, _stripped = photo_mod.read_image(data)
    cache[key] = f"data:{mime};base64," + base64.b64encode(clean).decode("ascii")
    return cache[key]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Catálogo de una carpeta local de fotografías (experimental).")
    parser.add_argument("command", choices=("scan",))
    parser.add_argument("folder")
    parser.add_argument("--out", required=True, metavar="JSON")
    args = parser.parse_args(argv)
    if not os.path.isdir(args.folder):
        sys.stderr.write("La carpeta no existe.\n")
        return 2
    catalog = scan(args.folder)
    catalog["folder"] = os.path.relpath(os.path.abspath(args.folder), os.path.dirname(os.path.abspath(args.out)))
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(catalog, fh, ensure_ascii=False, indent=1)
    print(f"{len(catalog['photos'])} imágenes catalogadas. Revise conceptos, punto focal, personas y licencia antes de usarlas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
