#!/usr/bin/env python3
"""Composiciones alternativas para una misma página: se generan, se miden en el navegador y se elige una (**[EXPERIMENTAL]**, CER-MACRO-07).

Solo se exploran las páginas con `"composition": "auto"` o con `"alternatives"`; el resto se compone como pide el plan.
Los criterios son geométricos (cabida, superficie usada, franja vacía, tamaño de las exhibiciones, escala de la letra,
variedad) y de pertinencia declarada de la fotografía. No miden belleza: la elección final es de una persona.
"""

from __future__ import annotations

import copy

from txt_intake import plain

MAX_PHOTO_PENALTY = 20.0
_DIMENSIONS = ("composition", "scale", "photo")


def explored(page: dict) -> bool:
    return page["composition"] == "auto" or bool(page["alternatives"])


def relevance(spec: dict | None, photo: dict | None) -> int:
    """Conceptos que la página declara y la fotografía tiene catalogados (0 = relación no demostrada)."""
    if not spec or not photo:
        return 0
    if "found" in spec:                      # la dirección artística ya estableció la relación (ver art_direction.apply)
        return spec["found"]
    have = {plain(c) for c in photo.get("concepts") or []} | {plain(photo.get("theme") or "")}
    return len({plain(c) for c in spec.get("concepts") or []} & (have - {""}))


def applicable(page: dict) -> list:
    """Composiciones que tienen sentido para este contenido."""
    exhibits, figures, statements = bool(page["exhibits"]), bool(page["figures"]), len(page["statements"])
    out = ["stack"]
    if exhibits and (figures or statements):
        out += ["split", "split-right"]
    if exhibits and page["lead"]:
        out.append("editorial")
    if figures and statements <= 2:
        out.append("hero")
    if statements >= 2 and not exhibits:
        out.append("cards")
        if any(s.get("basis") for s in page["statements"]):
            out.append("register")
    return out


# Cuánto pesa una fotografía pertinente según la preferencia declarada (menor es mejor). Sin concepto compartido no hay
# preferencia que la admita, y ninguna compensa que no quepa o que estruje una tabla: eso se sigue midiendo aparte.
def _photo_term(found: int, preference) -> float:
    found = min(found, 2)
    return {"institucional": 20.0 - 4.0 * found, "premium": -6.0 - 4.0 * found,
            "visual": -18.0 - 4.0 * found}.get(preference, 8.0 - 4.0 * found)


def candidates(page: dict, preference=None) -> list:
    declared = page["composition"]
    names = applicable(page) if declared == "auto" else list(dict.fromkeys([declared, *page["alternatives"]]))
    photos = [True] if page["photo"] else [False]
    if page["photo"] and page["photo"].get("optional"):
        photos = [True, False]
    scales = [page["scale"]] if page["scale"] else ["normal", "grande"]
    out = [{"composition": c, "scale": s, "photo": p} for c in names for s in scales for p in photos
           if not (c == "register" and p and False in photos and preference != "visual")]   # junto a sus premisas estorba
    if preference in ("premium", "visual") and True in photos and False in photos:
        others = [x for x in ("side-right", "band") if x != page["photo"]["placement"]     # otro encuadre puede caber
                  and x in page["photo"].get("fits", (x,))]                    # y la imagen tiene que servir también ahí
        out += [dict(c, placement=x) for x in others for c in list(out) if c["photo"] and "placement" not in c]
    return out


def apply(page: dict, choice: dict) -> dict:
    out = copy.deepcopy(page)
    out["composition"], out["scale"] = choice["composition"], choice["scale"]
    if not choice["photo"]:
        out["photo"] = None
    elif choice.get("placement"):
        out["photo"]["placement"] = choice["placement"]
    return out


def score(choice: dict, metrics: dict, page: dict, photo: dict | None, previous: dict | None,
          preference=None) -> tuple:
    """(puntuación, detalle): menor es mejor. Cada sumando queda a la vista."""
    parts = {"hueco_interior": round(100 * (1 - metrics["fill"]), 1),
             "franja_sobre_el_pie": round(0.8 * max(0.0, metrics["gap"] - 8.0), 1)}
    if page["exhibits"]:
        parts["exhibicion_pequena"] = round(max(0.0, 14000.0 - metrics["exhibit_area"]) / 350.0, 1)
    parts["letra_normal"] = 4.0 if choice["scale"] == "normal" else 0.0
    if page.get("role") == "conclusions" and choice["composition"] != "register" \
            and any(s.get("basis") for s in page["statements"]):
        parts["decide_sin_ver_premisas"] = 40.0 if preference in ("premium", "visual") else 14.0   # no se cede a una foto
    if metrics.get("wrapped"):                       # celdas partidas en tres líneas o más: tabla estrujada
        parts["tabla_estrujada"] = round(min(36.0, 3.0 * metrics["wrapped"]), 1)
    if previous and previous["composition"] == choice["composition"]:
        parts["repite_composicion"] = 12.0
    if page["composition"] not in ("auto", choice["composition"]):
        parts["cambia_lo_pedido"] = 3.0
    if choice["photo"] and photo:
        found = relevance(page["photo"], photo)
        parts["foto_frente_a_espacio"] = _photo_term(found, preference) if found else MAX_PHOTO_PENALTY
        if previous and previous.get("theme") and previous["theme"] == photo.get("theme"):
            parts["repite_tema_de_foto"] = 8.0
    return round(sum(parts.values()), 1), parts


def choose(plan: dict, photos: list, render, measure, preference=None) -> list:
    """Elige composición para cada página explorada y la escribe en `plan`. Devuelve el registro de la decisión.

    `render(trials, boxes, fitted)` -> (documento, [problemas por candidata]); `trials` es [(índice, página, etiqueta)].
    """
    trials, meta = [], []
    for index, page in enumerate(plan["pages"], 1):
        if explored(page):
            for n, choice in enumerate(candidates(page, preference)):
                trials.append((index, apply(page, choice), f"c{index}x{n}"))
                meta.append((index, choice, f"c{index}x{n}"))
    if not trials:
        return []
    measured = None
    if measure is not None:
        doc, _problems = render(trials, {}, {})
        first = measure(doc)
        if first is not None:
            doc, problems = render(trials, first["boxes"], first["fitted"])
            measured = measure(doc)
    log, previous = [], None
    by_id = {p["id"]: p for p in photos}
    for index, page in enumerate(plan["pages"], 1):
        photo = by_id.get((page["photo"] or {}).get("id"))
        if not explored(page):
            previous = {"composition": page["composition"], "theme": photo.get("theme") if photo else None}
            continue
        rows = []
        for position, (number, choice, tag) in enumerate(meta, 1):
            if number != index:
                continue
            if measured is None:
                rows.append({**choice, "rejected": "sin navegador: no se midió"})
                continue
            boxes = [wh for key, wh in measured["boxes"].items() if key.rsplit("-", 1)[0] == tag]
            metrics = {"fill": measured["fill"].get(position, 0.0), "gap": measured["gaps"].get(position, 0.0),
                       "exhibit_area": sum(w * h for w, h in boxes), "wrapped": measured["wrapped"].get(position, 0)}
            rejected = ("no cabe" if position in measured["tight"] else
                        "; ".join(problems[position - 1]) if problems[position - 1] else "")
            total, parts = score(choice, metrics, page, photo, previous, preference)
            rows.append({**choice, "fill": round(metrics["fill"], 3), "gap_mm": round(metrics["gap"], 1), "score": total,
                         "terms": parts, **({"rejected": rejected} if rejected else {})})
        valid = [r for r in rows if "rejected" not in r]
        if valid:
            best = min(valid, key=lambda r: r["score"])        # empates: la primera en orden de generación
        else:
            fallback = page["composition"] if page["composition"] != "auto" else ("split" if page["exhibits"] else "stack")
            best = {"composition": fallback, "scale": page["scale"] or "normal", "photo": bool(page["photo"])}
        chosen = {k: best[k] for k in (*_DIMENSIONS, "placement") if k in best}
        plan["pages"][index - 1] = apply(page, chosen)
        previous = {"composition": chosen["composition"],
                    "theme": photo.get("theme") if photo and chosen["photo"] else None}
        log.append({"page": index, "chosen": chosen, "measured": bool(valid), "relevance": relevance(page["photo"], photo)
                    if page["photo"] else None, "candidates": rows})
    return log
