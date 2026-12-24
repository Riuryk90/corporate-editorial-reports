#!/usr/bin/env python3
"""Dirección artística: elige qué fotografía acompaña cada página y registra por qué descarta las demás (**[EXPERIMENTAL]**, CER-MACRO-09).

Solo actúa si el plan trae `art_direction`. No lee ni escribe cifras, afirmaciones ni texto del informe: asigna fotos.
La «pertinencia» es coincidencia entre lo que la página pide y lo que el catálogo declara; no comprueba el significado.
Lo objetivo (ppp, recorte, sujeto conservado, casi duplicados) se mide; el resto lo anota quien mira la imagen.
No busca, descarga ni genera imágenes. Pillow es opcional: sin él no se miden nitidez, color ni duplicados.

Uso: python -I -B -X utf8 tools/art_direction.py measure catalogo.json --out catalogo-medido.json
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import photo_library  # noqa: E402
from txt_intake import plain  # noqa: E402

FUNCTIONS = ("identidad", "humana", "operacion", "estrategica")
AUTHENTICITY = {"documental": 3, "editorial": 2, "escenificada": 0}
CLICHES = ("apreton_manos", "reunion_escenificada", "pose_camara", "celebracion_exagerada", "senalar_graficos",
           "persona_computador", "intercambiable")
RELATIONS = {"directa": 3, "sectorial": 2, "metafora": 1}
MIN_PPI, REFERENCE_PPI = 150.0, 300.0       # rechazo y preferencia; hipótesis de partida, no estándares
PAGE_SLOTS = ("side", "wide", "band")        # composiciones alternativas de una página interior, en orden de prueba
MIN_SUBJECT = 0.75                         # parte de la caja del sujeto que debe sobrevivir al recorte
MIN_KEEP = 0.95                             # parte de cada región protegida (`keep`) que debe sobrevivir
CLIPPED = 0.06                              # parte de la imagen en negro o blanco puros a partir de la cual se avisa
MIN_SUBJECT_BAND = 0.40                     # la banda es 4,8:1: recortar en alto es propio del formato
MIN_PERSON_BAND = 0.60                      # salvo que el sujeto sea una persona: media figura se lee como error
NEAR_DUPLICATE_BITS = 10                    # distancia de Hamming entre dHash de 64 bits
LOW_SHARPNESS = 40.0                        # varianza del laplaciano a 1024 px; depende del contenido: solo avisa y desempata
HEAVY_COMPRESSION = 100.0                   # media de la tabla de cuantización JPEG de luminancia (calidad < ~25)
OUTPUT_PPI = {"pantalla": 150, "impresion": 300}
SPEC_KEYS = {"sector", "audience", "objective", "subjects", "output", "cover", "back", "territory"}
SIDE_KEYS = {"function", "subjects", "concepts"}


# ------------------------------------------------------------------------------------------------ medidas objetivas
def _edges(gray):
    """Respuesta del laplaciano de una imagen en grises, sin el borde que el filtro no calcula."""
    ImageFilter = photo_library.PILImageFilter
    edges = gray.filter(ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1, offset=128))
    return edges.crop((1, 1, edges.width - 1, edges.height - 1))


def metrics(path: str, box=None) -> dict | None:
    """Señales técnicas de una imagen (nitidez, luz, contraste, saturación, calidez, dHash); None sin Pillow."""
    if photo_library.PILImage is None:
        return None
    ImageStat = photo_library.PILImageStat
    with open(path, "rb") as fh:
        data = fh.read()
    with photo_library.PILImage.open(io.BytesIO(data)) as source:
        tables = getattr(source, "quantization", None) or {}          # solo dice algo de la última compresión
        source.draft("RGB", (1024, 1024))
        image = photo_library.PILImageOps.exif_transpose(source).convert("RGB")
    image.thumbnail((1024, 1024))
    gray = image.convert("L")
    edges = _edges(gray)
    histogram, total = gray.histogram(), gray.width * gray.height
    stat, red_blue = ImageStat.Stat(gray), ImageStat.Stat(image).mean
    small = gray.resize((9, 8), photo_library.PILImage.LANCZOS).tobytes()
    bits = "".join("1" if small[9 * y + x] > small[9 * y + x + 1] else "0" for y in range(8) for x in range(8))
    extra = {"shadows_clipped": round(sum(histogram[:4]) / total, 3), "highlights_clipped": round(sum(histogram[-4:]) / total, 3)}
    if 0 in tables:
        extra["compression"] = round(sum(tables[0]) / len(tables[0]), 1)
    if box:
        x0, y0, x1, y1 = (round(box[0] * gray.width), round(box[1] * gray.height), round(box[2] * gray.width),
                          round(box[3] * gray.height))
        if x1 - x0 > 8 and y1 - y0 > 8:
            extra["subject_sharpness"] = round(ImageStat.Stat(_edges(gray.crop((x0, y0, x1, y1)))).var[0], 1)
    return {**extra, "sharpness": round(ImageStat.Stat(edges).var[0], 1), "brightness": round(stat.mean[0] / 255, 3),
            "contrast": round(stat.stddev[0] / 255, 3),
            "saturation": round(ImageStat.Stat(image.convert("HSV").getchannel("S")).mean[0] / 255, 3),
            "warmth": round((red_blue[0] - red_blue[2]) / 255, 3), "dhash": f"{int(bits, 2):016x}"}


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def retention(pixels, slot: str, box, focal) -> float:
    """Parte de la caja del sujeto que queda dentro del recorte que hará `photo_library.data_uri`."""
    if not box:
        return 1.0
    width, height = photo_library.slot_size(slot)
    image, hole = pixels[0] / pixels[1], width / height
    cw, ch = (hole / image, 1.0) if image > hole else (1.0, image / hole)
    left, top = min(1 - cw, max(0.0, focal[0] - cw / 2)), min(1 - ch, max(0.0, focal[1] - ch / 2))
    x0, y0, x1, y1 = box
    inside = max(0.0, min(x1, left + cw) - max(x0, left)) * max(0.0, min(y1, top + ch) - max(y0, top))
    area = (x1 - x0) * (y1 - y0)
    return inside / area if area > 0 else 1.0


def _centre(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def least_subject(slot: str, photo: dict) -> float:
    if slot != "band":
        return MIN_SUBJECT
    return MIN_PERSON_BAND if photo.get("people") == "principal" else MIN_SUBJECT_BAND


def kept_regions(photo: dict, slot: str, focal) -> float:
    """La peor conservación entre las regiones protegidas (`keep`); 1 si no se declararon."""
    return min((retention(photo["pixels"], slot, box, focal) for box in photo.get("keep") or []), default=1.0)


def _edge_focals(pixels, slot: str, boxes) -> list:
    """Encuadres que hacen coincidir un borde del recorte con el borde de una región: los únicos en que puede caber justo."""
    width, height = photo_library.slot_size(slot)
    image, hole = pixels[0] / pixels[1], width / height
    cw, ch = (hole / image, 1.0) if image > hole else (1.0, image / hole)
    axes = []
    for size, low, high in ((cw, 0, 2), (ch, 1, 3)):
        starts = {b[low] for b in boxes} | {b[high] - size for b in boxes}
        starts.add((max(b[high] for b in boxes) - size + min(b[low] for b in boxes)) / 2)
        axes.append(sorted({min(1 - size, max(0.0, s)) + size / 2 for s in starts}))
    return [(x, y) for x in axes[0] for y in axes[1]]


def framing(photo: dict, slot: str) -> tuple:
    """(motivo por el que no puede usarse en ese hueco o '', punto focal para él)."""
    unfit = photo_library.unfit(photo, slot)
    if unfit:
        return unfit, photo["focal"]
    ppi = photo_library.effective_ppi(photo["pixels"], slot)
    if ppi < MIN_PPI:
        return f"{ppi:.0f} ppp efectivos en este hueco (mínimo {MIN_PPI:.0f}); no se amplía", photo["focal"]
    focal = best_focal(photo, slot)
    kept = retention(photo["pixels"], slot, photo.get("subject_box"), focal)
    if kept < least_subject(slot, photo):
        return f"el recorte conserva solo el {100 * kept:.0f} % del sujeto", focal
    if kept_regions(photo, slot, focal) < MIN_KEEP:
        return "el recorte corta una región que debe conservarse (`keep`)", focal
    return "", focal


def usable_slot(photo: dict, need: dict) -> tuple:
    """(hueco en que cabe sin perder contenido o None, motivo del hueco previsto). En una página interior, si no cabe en
    el hueco del plan se prueban las otras composiciones antes de descartar la fotografía; portada y contraportada no tienen
    alternativa."""
    others = [s for s in PAGE_SLOTS if s != need["slot"]] if need["where"].startswith("page:") else []
    why = framing(photo, need["slot"])[0]
    if not why:
        return need["slot"], ""
    return next((s for s in others if not framing(photo, s)[0]), None), why


def best_focal(photo: dict, slot: str):
    """El punto focal que más sujeto conserva en ese hueco. Con regiones protegidas se prueban más encuadres y manda que
    ninguna quede cortada; a igualdad, el más cercano al punto anotado."""
    subject = photo.get("subject_box")
    options = [photo["focal"]] + ([_centre(subject)] if subject else [])
    keep = photo.get("keep") or []
    if keep:
        every = keep + ([subject] if subject else [])
        union = [min(b[0] for b in every), min(b[1] for b in every), max(b[2] for b in every), max(b[3] for b in every)]
        options += [_centre(b) for b in keep] + [_centre(union)] + [(x / 8, y / 8) for x in range(9) for y in range(9)]
        near = lambda f: -abs(f[0] - photo["focal"][0]) - abs(f[1] - photo["focal"][1])
        if all(kept_regions(photo, slot, f) < MIN_KEEP for f in options):   # la rejilla puede saltarse una ventana estrecha
            options += _edge_focals(photo["pixels"], slot, every)
        return max(options, key=lambda f: (round(min(kept_regions(photo, slot, f), MIN_KEEP), 3),
                                           round(retention(photo["pixels"], slot, subject, f), 2), near(f)))
    return max(options, key=lambda f: retention(photo["pixels"], slot, subject, f))


# ------------------------------------------------------------------------------------------------ plan
def _words(value) -> list:
    return [plain(x) for x in value if isinstance(x, str)] if isinstance(value, list) else []


def elsewhere(photo: dict, territory: str) -> bool:
    """La imagen muestra un lugar identificable distinto del territorio del informe. Sin dato en alguno de los dos, no."""
    shown, ours = plain(photo.get("place_shown") or ""), plain(territory or "")
    if not shown or not ours:
        return False
    return not (set(shown.replace(",", " ").split()) & set(ours.replace(",", " ").split()))


def check_spec(spec) -> str:
    """'' si el bloque `art_direction` está bien formado; si no, qué falla."""
    if not isinstance(spec, dict) or set(spec) - SPEC_KEYS:
        return f"`art_direction` admite {', '.join(sorted(SPEC_KEYS))}"
    if spec.get("output", "pantalla") not in OUTPUT_PPI:
        return "`art_direction.output` debe ser pantalla o impresion"
    if spec.get("territory") is not None and not isinstance(spec["territory"], str):
        return "`art_direction.territory` debe ser un texto (país, región o ciudad del informe)"
    if spec.get("subjects") is not None and not isinstance(spec["subjects"], list):
        return "`art_direction.subjects` debe ser una lista"
    for side in ("cover", "back"):
        value = spec.get(side)
        if value is None:
            continue
        if not isinstance(value, dict) or set(value) - SIDE_KEYS:
            return f"`art_direction.{side}` admite {', '.join(sorted(SIDE_KEYS))}"
        if value.get("function") not in (None, *FUNCTIONS):
            return f"`art_direction.{side}.function` debe ser una de: {', '.join(FUNCTIONS)}"
    return ""


def _need(where: str, slot: str, spec: dict, pinned=None, order: int = 0) -> dict:
    return {"where": where, "slot": slot, "function": spec.get("function"), "subjects": _words(spec.get("subjects")),
            "concepts": _words(spec.get("concepts")), "pinned": pinned, "order": order}


def needs(plan: dict, direction: dict) -> list:
    """Huecos que el plan quiere cubrir, en orden de lectura."""
    from compose import SLOT_OF
    out, doc = [], _words(direction.get("subjects"))
    cover, back = direction.get("cover") or {}, direction.get("back") or {}
    for side, spec, slot, style_of in (("cover", cover, "cover", plan["cover"].get("style", "full")),
                                       ("back", back, "back", plan["back"].get("style", "panel"))):
        if style_of in ("type", "light") or plan[side].get("photo") is False:
            continue
        need = _need(side, "wide" if style_of == "split" else slot, spec, plan[side].get("photo") or None,
                     0 if side == "cover" else 2)
        need["subjects"] = need["subjects"] or doc
        out.append(need)
    summary = plan.get("summary")
    if summary and summary.get("photo"):
        out.append(_need("summary", "band", summary["photo"], summary["photo"].get("id"), 1))
    wanted = (plan.get("index") or {}).get("photo")
    if (summary is None or summary.get("layout") == "own_page") and wanted is not False:
        need = _need("index", "strip", cover, wanted or None, 3)
        need["subjects"], need["function"] = need["subjects"] or doc, None
        out.append(need)
    for number, page in enumerate(plan["pages"], 1):
        if page["photo"]:
            out.append(_need(f"page:{number}", SLOT_OF[page["photo"]["placement"]], page["photo"],
                             page["photo"].get("id"), 10 + number))
    return out


# ------------------------------------------------------------------------------------------------ selección
def relation(photo: dict, need: dict, doc_subjects: list) -> tuple:
    """(nivel, coincidencias): directa (lo que se ve es de lo que trata la página), sectorial, metafora o ninguna ('').

    Ser del mundo del informe basta en portada, contraportada, índice y resumen. En una página interior no: además tiene que
    compartir una idea con ella, para que una vista genérica del sector no rellene una página que habla de otra cosa.
    """
    seen = set(_words(photo.get("subjects")))
    direct = seen & set(need["subjects"])
    if direct:
        return "directa", len(direct)
    world = seen & set(doc_subjects)
    ideas = set(photo.get("concepts") or []) & set(need["concepts"])
    if world and (ideas or not need["where"].startswith("page:")):
        return "sectorial", len(world) + len(ideas)
    return ("metafora", len(ideas)) if ideas else ("", 0)


def reject(photo: dict, need: dict, doc_subjects: list, chosen: list, preference, avoid: bool, territory: str = "") -> str:
    """Primer motivo por el que la imagen no puede ocupar ese hueco ('' si puede)."""
    if "menores" in photo["tags"]:
        return "incluye menores: no se usa sin consentimiento comprobado"
    if avoid and photo["tags"] & photo_library.AVOID_TAGS:
        return "la solicitud excluye ese tipo de imagen"
    slot, why = usable_slot(photo, need)
    if slot is None:
        return why
    if need["function"] in ("identidad", "operacion") and elsewhere(photo, territory):
        return f"muestra {photo['place_shown']}: no puede presentarse como propia de {territory}"
    for other in chosen:
        if other["id"] == photo["id"]:
            return "ya se usa en otra página"
        if photo.get("sha256") and photo.get("sha256") == other.get("sha256"):
            return f"copia exacta de {other['id']}, ya usada"
        a, b = (photo.get("metrics") or {}).get("dhash"), (other.get("metrics") or {}).get("dhash")
        if a and b and hamming(a, b) <= NEAR_DUPLICATE_BITS:
            return f"casi duplicada de {other['id']}, ya usada"
    level, _hits = relation(photo, need, doc_subjects)
    if not level:
        return "sin relación declarada con la página (IMG-01)"
    if preference == "institucional" and need["where"].startswith("page:") and level == "metafora":
        return "preferencia institucional: en páginas interiores no basta una metáfora"
    if photo.get("cliches") and level != "directa":
        return f"cliché ({', '.join(photo['cliches'])}) sin relación directa (IMG-11)"
    return ""


CRITERIA = ("sin cliché", "relación con la página", "metáfora justificada", "lugar coherente", "función pedida",
            "coincidencias", "autenticidad", "tema no repetido", "300 ppp o más", "nitidez", "encuadre previsto",
            "sujeto conservado", "coherencia cromática")


def rank(photo: dict, need: dict, doc_subjects: list, chosen: list, territory: str = "") -> tuple:
    """Clave de orden (mayor es mejor), criterio a criterio como en `CRITERIA`. No hay puntuación única."""
    level, hits = relation(photo, need, doc_subjects)
    measured = photo.get("metrics") or {}
    others = [o["metrics"] for o in chosen if o.get("metrics")]
    distance = 0.0
    if measured and others:
        distance = sum(abs(measured[k] - sum(m[k] for m in others) / len(others)) for k in ("warmth", "saturation"))
    themes = {o.get("theme") for o in chosen}
    slot = usable_slot(photo, need)[0] or need["slot"]
    return (0 if photo.get("cliches") else 1, RELATIONS[level],
            0 if level == "metafora" and not (photo.get("metaphor") or {}).get("property") else 1,
            0 if elsewhere(photo, territory) else 1,
            1 if need["function"] and need["function"] in (photo.get("functions") or []) else 0, min(hits, 3),
            AUTHENTICITY.get(photo.get("authenticity"), 1), 0 if photo.get("theme") in themes else 1,
            1 if photo_library.effective_ppi(photo["pixels"], slot) >= REFERENCE_PPI else 0,
            0 if measured and measured["sharpness"] < LOW_SHARPNESS else 1, 1 if slot == need["slot"] else 0,
            round(retention(photo["pixels"], slot, photo.get("subject_box"), best_focal(photo, slot)), 1),
            -round(distance, 1))


def _lost_on(winner: tuple, other: tuple) -> str:
    return next((CRITERIA[i] for i, (a, b) in enumerate(zip(winner, other)) if a != b), "empate: va antes en el catálogo")


def select(plan: dict, direction: dict, photos: list, preference=None, avoid: bool = False, skip=()) -> dict:
    """Asigna fotos a los huecos del plan. Devuelve el registro: asignadas, descartadas con motivo y lo que faltó.

    Primero lo fijado en el plan, después la portada y después los huecos con menos candidatas.
    `skip`: huecos que el documento no tendrá (sin portada, sin índice, sin banda de resumen).
    """
    doc = _words(direction.get("subjects"))
    territory = direction.get("territory") or ""
    by_id = {p["id"]: p for p in photos}
    for photo in photos:
        if photo.get("metrics") is None:
            photo["metrics"] = metrics(photo["path"], photo.get("subject_box"))
    pending, chosen, assigned, missing, warnings = [n for n in needs(plan, direction) if n["where"] not in skip], [], {}, [], []

    def eligible(need):
        return [p for p in photos if not reject(p, need, doc, chosen, preference, avoid, territory)]

    def take(need, photo, origin):
        key = rank(photo, need, doc, chosen, territory) if relation(photo, need, doc)[0] else None
        rows, winner = [], key
        for other in photos:
            if other is photo:
                continue
            why = reject(other, need, doc, chosen, preference, avoid, territory)
            if why:
                rows.append({"photo": other["id"], "stage": "descartada", "reason": why})
            elif winner is not None:
                rows.append({"photo": other["id"], "stage": "candidata",
                             "reason": f"perdió en «{_lost_on(winner, rank(other, need, doc, chosen, territory))}»"})
            else:
                rows.append({"photo": other["id"], "stage": "candidata", "reason": "el plan fijó otra"})
        level = relation(photo, need, doc)[0] or "ninguna"
        slot, moved = usable_slot(photo, need)
        slot = slot or need["slot"]                              # una foto fijada que no cabe se avisa arriba
        focal = best_focal(photo, slot)
        measured = photo.get("metrics") or {}
        notes = []
        if slot != need["slot"]:
            notes.append(f"en «{need['slot']}» {moved}: se usa la composición «{slot}»")
        if measured and measured["sharpness"] < LOW_SHARPNESS:
            notes.append("nitidez baja: revisar a tamaño real")
        if measured.get("compression", 0) > HEAVY_COMPRESSION:
            notes.append("compresión fuerte: revisar artefactos a tamaño real")
        if photo.get("cliches"):
            notes.append(f"cliché admitido por relación directa: {', '.join(photo['cliches'])}")
        if level == "metafora":
            words = photo.get("metaphor") or {}
            notes.append(f"metáfora: comparte «{words['property']}»; otra lectura posible: "
                         f"«{words.get('alternative_reading', 'no anotada')}»" if words.get("property")
                         else "metáfora sin propiedad declarada: explique qué comparte con el mensaje o retírela")
        if elsewhere(photo, territory):
            notes.append(f"muestra {photo['place_shown']}, no {territory}: que el texto no la presente como propia")
        if max(measured.get("highlights_clipped", 0), measured.get("shadows_clipped", 0)) > CLIPPED:
            notes.append("hay zonas sin detalle por exposición: revisar a tamaño real")
        if "subject_sharpness" in measured and measured["subject_sharpness"] < measured["sharpness"] / 2:
            notes.append("el sujeto está menos nítido que el resto (puede ser intencional): revisar a tamaño real")
        ppi = photo_library.effective_ppi(photo["pixels"], slot)
        assigned[need["where"]] = {
            "photo": photo["id"], "slot": slot, "origin": origin, "relation": level,
            "function": need["function"], "shared_concepts": len(set(photo.get("concepts") or []) & set(need["concepts"])),
            "ppi_after_crop": round(ppi), "subject_kept": round(
                retention(photo["pixels"], slot, photo.get("subject_box"), focal), 2),
            "authenticity": photo.get("authenticity"), "license": photo["license"],
            "distribution": photo["distribution"], "sha256": photo.get("sha256"),
            "annotated_by": photo.get("annotated_by"), **({"notes": notes} if notes else {}),
            "others": rows}
        photo["focal"] = focal
        photo.setdefault("focal_by_slot", {})[slot] = focal
        chosen.append(photo)

    for need in [n for n in pending if n["pinned"]]:
        pending.remove(need)
        photo = by_id.get(need["pinned"])
        if photo is None:
            continue                                            # la composición informa PLAN-PHOTO
        why = reject(photo, need, doc, chosen, preference, avoid, territory)
        if why:
            warnings.append({"code": "ART-CHOICE", "severity": "WARNING", "where": need["where"],
                             "message": f"{need['where']}: el plan fija «{photo['id']}», que no pasaría la selección: {why}"})
        take(need, photo, "fijada en el plan")
    while pending:
        cover = next((n for n in pending if n["where"] == "cover"), None)
        need = cover or min(pending, key=lambda n: (len(eligible(n)), n["order"]))
        pending.remove(need)
        options = eligible(need)
        if not options:
            missing.append({k: need[k] for k in ("where", "slot", "function", "subjects", "concepts")}
                           | {"rejected": [{"photo": p["id"],
                                             "reason": reject(p, need, doc, chosen, preference, avoid, territory)}
                                           for p in photos]})
            continue
        take(need, max(options, key=lambda p: rank(p, need, doc, chosen, territory)), "selección")
    return {"direction": {k: direction.get(k) for k in ("sector", "audience", "objective", "subjects", "output")},
            "preference": preference, "photos_available": len(photos), "assigned": assigned, "needs": missing,
            "warnings": warnings, "note": "Pertinencia por etiquetas declaradas en el catálogo; no comprueba el significado. "
                                          "Licencias declaradas, no verificadas.",
            "not_tested": ["marcas de agua, compresión y autenticidad no se detectan: las juzga quien mira la imagen"]}


REQUESTED = {"premium": "fotografía en la mayoría de las páginas", "visual": "fotografía en todas las páginas"}


def coverage(preference, sections: list, photos: list, selection=None, needed=(), placements=()) -> dict:
    """Si la preferencia fotográfica se cumplió y, si no, por qué en cada página; qué pasó con cada imagen del catálogo.

    `sections`: (clase, número de pregunta, HTML) de cada página, en orden. `met` es None si no se pidió una cantidad."""
    empty, shown = [], []
    assigned = (selection or {}).get("assigned") or {}
    missing = {n["where"]: n for n in (selection or {}).get("needs") or []}
    for number, (kind, question, html) in enumerate(sections, 1):
        if 'data-photo="' in html:
            shown.append(number)
            continue
        key = f"page:{question}" if kind == "question" else kind
        if not photos:
            reason = "no se entregó un catálogo de fotografías"
        elif key in assigned and not assigned[key].get("placed"):
            reason = f"la composición medida prescindió de «{assigned[key]['photo']}» para que el contenido quepa y se lea"
        elif key in missing:
            reason = "ninguna imagen del catálogo es admisible para este hueco: " + "; ".join(
                dict.fromkeys(r["reason"] for r in missing[key]["rejected"] if r["reason"]))
        elif selection is None and any(n["page"] == number for n in needed):
            reason = "ninguna imagen del catálogo sin usar comparte concepto y sirve para el hueco"
        else:
            reason = ("el plan no pide fotografía para esta página" if selection is not None
                      else "la composición de esta página no lleva fotografía")
        empty.append({"page": number, "reason": reason})
    rows = [r for a in assigned.values() for r in a.get("others") or []] \
        + [dict(r, stage="descartada") for n in missing.values() for r in n["rejected"]]
    images = []
    for photo in photos:
        ident = photo["id"]
        pages = [p["page"] for p in placements if p["photo"] == ident]
        own = [r for r in rows if r["photo"] == ident]
        if pages:
            state, reasons = "colocada", []
        elif any(a["photo"] == ident for a in assigned.values()):
            state, reasons = "asignada y retirada al componer", []
        elif own:
            state = "evaluada y no elegida" if any(r["stage"] == "candidata" for r in own) else "evaluada y descartada"
            reasons = list(dict.fromkeys(r["reason"] for r in own if r["reason"]))
        elif selection is not None:
            state, reasons = "no considerada", ["no hubo hueco para el que evaluarla"]
        else:
            state, reasons = "sin registro de evaluación", ["sin dirección artística el motor no anota los descartes"]
        images.append({"photo": ident, "state": state, "pages": pages, "reasons": reasons,
                       "license": photo.get("license"), "distribution": photo.get("distribution")})
    met = (2 * len(shown) > len(sections) if preference == "premium" else len(shown) == len(sections)
           if preference == "visual" else None)
    return {"preference": preference, "requested": REQUESTED.get(preference), "pages": len(sections),
            "pages_with_photo": shown, "met": met, "pages_without_photo": empty, "photos": images}


def coverage_check(found: dict):
    """El control PHOTO-COVERAGE, o None si no se pidió una cantidad de fotografías."""
    if found["met"] is None:
        return None
    detail = f"se pidió {found['requested']}: hay en {len(found['pages_with_photo'])} de {found['pages']}"
    if found["met"]:
        return {"id": "PHOTO-COVERAGE", "result": "PASS", "detail": detail}
    reasons = {}
    for item in found["pages_without_photo"]:
        reasons.setdefault(item["reason"], []).append(str(item["page"]))
    return {"id": "PHOTO-COVERAGE", "result": "WARN",
            "detail": detail + ". No se cumple: " + " | ".join(f"p.{', '.join(n)}: {r}" for r, n in reasons.items())}


def apply(plan: dict, log: dict, photos: list) -> None:
    """Escribe en el plan normalizado las fotos asignadas; donde no hay candidata, la composición prescinde de ella."""
    from compose import SLOT_OF
    by_id = {p["id"]: p for p in photos}
    got = lambda where: (log["assigned"].get(where) or {}).get("photo")
    for side, without in (("cover", "type"), ("back", "light")):
        if got(side):
            plan[side] = dict(plan[side], photo=got(side))
        elif plan[side].get("style") not in ("type", "light"):
            plan[side] = dict(plan[side], style=without, photo=False)       # sin motivo vectorial de relleno
    summary = plan.get("summary")
    if summary and summary.get("photo"):
        summary["photo"] = dict(summary["photo"], id=got("summary")) if got("summary") else None
    for number, page in enumerate(plan["pages"], 1):
        if not page["photo"]:
            continue
        ident = got(f"page:{number}")
        if not ident:
            page["photo"] = None
            continue
        photo = by_id[ident]
        # Cada composición admitida lleva su propio encuadre, comprobado también contra las regiones protegidas.
        fits = []
        for place, slot in SLOT_OF.items():
            why, focal = framing(photo, slot)
            if not why:
                fits.append(place)
                photo.setdefault("focal_by_slot", {}).setdefault(slot, focal)
        item = log["assigned"][f"page:{number}"]
        found = 2 if item["relation"] == "directa" else 0 if item["relation"] == "ninguna" else max(1, item["shared_concepts"])
        placement = page["photo"]["placement"]
        if fits and placement not in fits:
            placement = next((p for p in fits if SLOT_OF[p] == item["slot"]), fits[0])
        page["photo"] = dict(page["photo"], id=ident, placement=placement, fits=fits, found=found)  # lo que pondera la composición
    plan["index_photo"] = got("index") or False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Medidas técnicas de un catálogo de fotografías (experimental).")
    parser.add_argument("command", choices=("measure",))
    parser.add_argument("catalog")
    parser.add_argument("--out", required=True, metavar="JSON")
    args = parser.parse_args(argv)
    photos, findings = photo_library.load(args.catalog)
    with open(args.catalog, "rb") as fh:
        doc = json.loads(fh.read().decode("utf-8-sig"))
    measured = {}
    for photo in photos:
        with open(photo["path"], "rb") as fh:
            measured[photo["id"]] = (metrics(photo["path"], photo.get("subject_box")),
                                     hashlib.sha256(fh.read()).hexdigest())
    for item in doc.get("photos") or []:
        ident = str(item.get("id") or item.get("file"))
        if ident in measured:
            item["metrics"], item["sha256"] = measured[ident]
    if isinstance(doc.get("folder"), str):
        source = os.path.join(os.path.dirname(os.path.abspath(args.catalog)), doc["folder"])
        doc["folder"] = os.path.relpath(source, os.path.dirname(os.path.abspath(args.out)))
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    print(f"{len(measured)} imágenes medidas; {len(findings)} omitidas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
