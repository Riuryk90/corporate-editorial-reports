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
MIN_SUBJECT = 0.75                          # parte de la caja del sujeto que debe sobrevivir al recorte
MIN_SUBJECT_BAND = 0.40                     # la banda es 4,8:1: recortar en alto es propio del formato
MIN_PERSON_BAND = 0.60                      # salvo que el sujeto sea una persona: media figura se lee como error
NEAR_DUPLICATE_BITS = 10                    # distancia de Hamming entre dHash de 64 bits
LOW_SHARPNESS = 40.0                        # varianza del laplaciano a 1024 px; depende del contenido: solo avisa y desempata
OUTPUT_PPI = {"pantalla": 150, "impresion": 300}
SPEC_KEYS = {"sector", "audience", "objective", "subjects", "output", "cover", "back"}
SIDE_KEYS = {"function", "subjects", "concepts"}


# ------------------------------------------------------------------------------------------------ medidas objetivas
def metrics(path: str) -> dict | None:
    """Señales técnicas de una imagen (nitidez, luz, contraste, saturación, calidez, dHash); None sin Pillow."""
    if photo_library.PILImage is None:
        return None
    ImageFilter, ImageStat = photo_library.PILImageFilter, photo_library.PILImageStat
    with open(path, "rb") as fh:
        data = fh.read()
    with photo_library.PILImage.open(io.BytesIO(data)) as source:
        source.draft("RGB", (1024, 1024))
        image = photo_library.PILImageOps.exif_transpose(source).convert("RGB")
    image.thumbnail((1024, 1024))
    gray = image.convert("L")
    edges = gray.filter(ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1, offset=128))
    edges = edges.crop((1, 1, edges.width - 1, edges.height - 1))       # el filtro no calcula el borde
    stat, red_blue = ImageStat.Stat(gray), ImageStat.Stat(image).mean
    small = gray.resize((9, 8), photo_library.PILImage.LANCZOS).tobytes()
    bits = "".join("1" if small[9 * y + x] > small[9 * y + x + 1] else "0" for y in range(8) for x in range(8))
    return {"sharpness": round(ImageStat.Stat(edges).var[0], 1), "brightness": round(stat.mean[0] / 255, 3),
            "contrast": round(stat.stddev[0] / 255, 3),
            "saturation": round(ImageStat.Stat(image.convert("HSV").getchannel("S")).mean[0] / 255, 3),
            "warmth": round((red_blue[0] - red_blue[2]) / 255, 3), "dhash": f"{int(bits, 2):016x}"}


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def retention(pixels, slot: str, box, focal) -> float:
    """Parte de la caja del sujeto que queda dentro del recorte que hará `photo_library.data_uri`."""
    if not box:
        return 1.0
    width, height = photo_library.SLOTS[slot]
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


def best_focal(photo: dict, slot: str):
    """El punto focal (el anotado o el centro del sujeto) que más sujeto conserva en ese hueco."""
    options = [photo["focal"]] + ([_centre(photo["subject_box"])] if photo.get("subject_box") else [])
    return max(options, key=lambda f: retention(photo["pixels"], slot, photo.get("subject_box"), f))


# ------------------------------------------------------------------------------------------------ plan
def _words(value) -> list:
    return [plain(x) for x in value if isinstance(x, str)] if isinstance(value, list) else []


def check_spec(spec) -> str:
    """'' si el bloque `art_direction` está bien formado; si no, qué falla."""
    if not isinstance(spec, dict) or set(spec) - SPEC_KEYS:
        return f"`art_direction` admite {', '.join(sorted(SPEC_KEYS))}"
    if spec.get("output", "pantalla") not in OUTPUT_PPI:
        return "`art_direction.output` debe ser pantalla o impresion"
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


def reject(photo: dict, need: dict, doc_subjects: list, chosen: list, preference, avoid: bool) -> str:
    """Primer motivo por el que la imagen no puede ocupar ese hueco ('' si puede)."""
    slot = need["slot"]
    if "menores" in photo["tags"]:
        return "incluye menores: no se usa sin consentimiento comprobado"
    if avoid and photo["tags"] & photo_library.AVOID_TAGS:
        return "la solicitud excluye ese tipo de imagen"
    unfit = photo_library.unfit(photo, slot)
    if unfit:
        return unfit
    ppi = photo_library.effective_ppi(photo["pixels"], slot)
    if ppi < MIN_PPI:
        return f"{ppi:.0f} ppp efectivos en este hueco (mínimo {MIN_PPI:.0f}); no se amplía"
    kept = retention(photo["pixels"], slot, photo.get("subject_box"), best_focal(photo, slot))
    if kept < least_subject(slot, photo):
        return f"el recorte conserva solo el {100 * kept:.0f} % del sujeto"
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


CRITERIA = ("sin cliché", "relación con la página", "función pedida", "coincidencias", "autenticidad", "tema no repetido",
            "300 ppp o más", "nitidez", "sujeto conservado", "coherencia cromática")


def rank(photo: dict, need: dict, doc_subjects: list, chosen: list) -> tuple:
    """Clave de orden (mayor es mejor), criterio a criterio como en `CRITERIA`. No hay puntuación única."""
    level, hits = relation(photo, need, doc_subjects)
    measured = photo.get("metrics") or {}
    others = [o["metrics"] for o in chosen if o.get("metrics")]
    distance = 0.0
    if measured and others:
        distance = sum(abs(measured[k] - sum(m[k] for m in others) / len(others)) for k in ("warmth", "saturation"))
    themes = {o.get("theme") for o in chosen}
    return (0 if photo.get("cliches") else 1, RELATIONS[level],
            1 if need["function"] and need["function"] in (photo.get("functions") or []) else 0, min(hits, 3),
            AUTHENTICITY.get(photo.get("authenticity"), 1), 0 if photo.get("theme") in themes else 1,
            1 if photo_library.effective_ppi(photo["pixels"], need["slot"]) >= REFERENCE_PPI else 0,
            0 if measured and measured["sharpness"] < LOW_SHARPNESS else 1,
            round(retention(photo["pixels"], need["slot"], photo.get("subject_box"), best_focal(photo, need["slot"])), 1),
            -round(distance, 1))


def _lost_on(winner: tuple, other: tuple) -> str:
    return next((CRITERIA[i] for i, (a, b) in enumerate(zip(winner, other)) if a != b), "empate: va antes en el catálogo")


def select(plan: dict, direction: dict, photos: list, preference=None, avoid: bool = False, skip=()) -> dict:
    """Asigna fotos a los huecos del plan. Devuelve el registro: asignadas, descartadas con motivo y lo que faltó.

    Primero lo fijado en el plan, después la portada y después los huecos con menos candidatas.
    `skip`: huecos que el documento no tendrá (sin portada, sin índice, sin banda de resumen).
    """
    doc = _words(direction.get("subjects"))
    by_id = {p["id"]: p for p in photos}
    for photo in photos:
        if photo.get("metrics") is None:
            photo["metrics"] = metrics(photo["path"])
    pending, chosen, assigned, missing, warnings = [n for n in needs(plan, direction) if n["where"] not in skip], [], {}, [], []

    def eligible(need):
        return [p for p in photos if not reject(p, need, doc, chosen, preference, avoid)]

    def take(need, photo, origin):
        key = rank(photo, need, doc, chosen) if relation(photo, need, doc)[0] else None
        rows, winner = [], key
        for other in photos:
            if other is photo:
                continue
            why = reject(other, need, doc, chosen, preference, avoid)
            if why:
                rows.append({"photo": other["id"], "stage": "descartada", "reason": why})
            elif winner is not None:
                rows.append({"photo": other["id"], "stage": "candidata",
                             "reason": f"perdió en «{_lost_on(winner, rank(other, need, doc, chosen))}»"})
            else:
                rows.append({"photo": other["id"], "stage": "candidata", "reason": "el plan fijó otra"})
        level = relation(photo, need, doc)[0] or "ninguna"
        focal = best_focal(photo, need["slot"])
        measured = photo.get("metrics") or {}
        notes = []
        if measured and measured["sharpness"] < LOW_SHARPNESS:
            notes.append("nitidez baja: revisar a tamaño real")
        if photo.get("cliches"):
            notes.append(f"cliché admitido por relación directa: {', '.join(photo['cliches'])}")
        ppi = photo_library.effective_ppi(photo["pixels"], need["slot"])
        assigned[need["where"]] = {
            "photo": photo["id"], "slot": need["slot"], "origin": origin, "relation": level,
            "function": need["function"], "shared_concepts": len(set(photo.get("concepts") or []) & set(need["concepts"])),
            "effective_ppi": round(ppi), "subject_kept": round(
                retention(photo["pixels"], need["slot"], photo.get("subject_box"), focal), 2),
            "authenticity": photo.get("authenticity"), "license": photo["license"],
            "distribution": photo["distribution"], "sha256": photo.get("sha256"),
            "annotated_by": photo.get("annotated_by"), **({"notes": notes} if notes else {}),
            "others": rows}
        photo["focal"] = focal
        chosen.append(photo)

    for need in [n for n in pending if n["pinned"]]:
        pending.remove(need)
        photo = by_id.get(need["pinned"])
        if photo is None:
            continue                                            # la composición informa PLAN-PHOTO
        why = reject(photo, need, doc, chosen, preference, avoid)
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
                           | {"rejected": [{"photo": p["id"], "reason": reject(p, need, doc, chosen, preference, avoid)}
                                           for p in photos]})
            continue
        take(need, max(options, key=lambda p: rank(p, need, doc, chosen)), "selección")
    return {"direction": {k: direction.get(k) for k in ("sector", "audience", "objective", "subjects", "output")},
            "preference": preference, "photos_available": len(photos), "assigned": assigned, "needs": missing,
            "warnings": warnings, "note": "Pertinencia por etiquetas declaradas en el catálogo; no comprueba el significado. "
                                          "Licencias declaradas, no verificadas."}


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
        fits = [place for place, slot in SLOT_OF.items()
                if not photo_library.unfit(photo, slot) and photo_library.effective_ppi(photo["pixels"], slot) >= MIN_PPI
                and retention(photo["pixels"], slot, photo.get("subject_box"), photo["focal"]) >= least_subject(slot, photo)]
        item = log["assigned"][f"page:{number}"]
        found = 2 if item["relation"] == "directa" else 0 if item["relation"] == "ninguna" else max(1, item["shared_concepts"])
        page["photo"] = dict(page["photo"], id=ident, fits=fits, found=found)     # lo que pondera la composición medida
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
            measured[photo["id"]] = (metrics(photo["path"]), hashlib.sha256(fh.read()).hexdigest())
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
