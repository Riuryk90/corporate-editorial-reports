#!/usr/bin/env python3
"""Selector editorial adaptativo (CER-MACRO-04, **[EXPERIMENTAL]**, sin ratificar).

Capa posterior al modelo `report-semantic` v0.1: clasifica cada bloque, recomienda el componente con que presentarlo y
explica por qué. Función pura y determinista: no lee ni escribe archivos, no usa red, no redacta contenido del informe, no
inventa datos ni relaciones y **no modifica el modelo semántico** (solo produce un modelo de maquetación).

Límites deliberados:
- No infiere importancia empresarial, polaridad ni significado. «Indicador estratégico» solo si el modelo lo sitúa en el
  resumen ejecutivo o el usuario lo declara; si no, la relevancia es desconocida y la recomendación es **provisional**.
- Solo ofrece conversiones que no pierden información: cifras simples → tabla; figura → su alternativa tabular.
- Una cifra que sale de una tarjeta queda en una tabla del mismo apartado, con el mismo identificador, valor, unidad,
  período y estado (lo comprueba `integrity.selection`).

Usado solo por el estilo `candidate-c-adaptive`; `classic`, `candidate-a`, `candidate-b` y `candidate-c` no lo llaman.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

import number_format as nf

SELECTION_VERSION = "0.1"
OVERRIDE_KEYS = ("selection_version", "cards", "strategic", "components", "cover", "min_pt")
REDUNDANT_MIN = 9    # hasta 8 cifras repetidas en una tabla se conservan como resumen visual; desde 9, se referencian
CARD_MAX = 12        # más cifras homogéneas que esto se leen mejor como registro tabular
BAND_MIN = 5         # desde 5 cifras, banda compacta
MAX_IDS = 2000

KIND_LABELS = {
    "strategic_indicator": "Indicador estratégico", "operational_indicator": "Indicador operativo",
    "time_series": "Serie temporal", "category_comparison": "Comparación entre categorías", "benchmark": "Benchmark",
    "tabular_record": "Registro tabular", "finding": "Hallazgo", "warning": "Advertencia declarada por el modelo",
    "narrative": "Texto narrativo", "recommendation": "Recomendación", "method_note": "Nota metodológica",
    "decorative_image": "Imagen decorativa", "informative_image": "Imagen informativa",
}
ALLOWED = {
    "strategic_indicator": ("card", "band", "table"),
    "operational_indicator": ("card", "band", "table"),
    "time_series": ("chart", "table"),
    "category_comparison": ("chart", "table"),
    "benchmark": ("benchmark",),
    "tabular_record": ("table",),
    "finding": ("narrative",),
    "warning": ("warning",),
    "narrative": ("narrative",),
    "recommendation": ("recommendation",),
    "method_note": ("note",),
}


class SelectionError(ValueError):
    """Archivo de selección inválido o conversión no admitida."""


def parse_overrides(obj) -> dict:
    """Valida un archivo de selección ya cargado. Claves desconocidas o valores fuera de las opciones: error."""
    if obj is None:
        return {}
    if not isinstance(obj, dict):
        raise SelectionError("la selección debe ser un objeto JSON")
    unknown = sorted(set(obj) - set(OVERRIDE_KEYS))
    if unknown:
        raise SelectionError("claves de selección desconocidas: " + ", ".join(map(str, unknown[:5])))
    if obj.get("selection_version", SELECTION_VERSION) != SELECTION_VERSION:
        raise SelectionError(f"`selection_version` admitida: {SELECTION_VERSION}")
    out = {}
    for key in ("cards", "strategic"):
        ids = obj.get(key, [])
        if not isinstance(ids, list) or len(ids) > MAX_IDS or not all(isinstance(i, str) and i for i in ids):
            raise SelectionError(f"`{key}` debe ser una lista de identificadores")
        out[key] = frozenset(ids)
    comps = obj.get("components", {})
    if not isinstance(comps, dict) or len(comps) > MAX_IDS or not all(isinstance(v, str) for v in comps.values()):
        raise SelectionError("`components` debe asociar identificadores de bloque con un componente")
    out["components"] = dict(comps)
    if obj.get("cover", "light") not in ("light", "dark"):
        raise SelectionError("`cover` debe ser «light» o «dark»")
    out["cover"] = obj.get("cover", "light")
    pt = obj.get("min_pt")
    if pt not in (None, 8):
        raise SelectionError("`min_pt` solo admite 8 (variante experimental de legibilidad)")
    out["min_pt"] = pt
    return out


def _members(block):
    c = block.get("content") or {}
    return (c.get("members") or []) if block["type"] == "metric_group" else [c]


def _is_simple(m) -> bool:
    """Cifra que una fila de tabla representa sin pérdida: valor propio, sin comparación ni disputa."""
    return (m.get("kind") == "value" and m.get("value") is not None and m.get("declared") in (None, m.get("value"))
            and m.get("computed") is None and m.get("calculation_status") in (None, "NOT_APPLICABLE")
            and m.get("value_status") in (None, "declared"))


def _num(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _row_key(ident, value, unit, period, label):
    return (str(ident), _num(value), str(unit or "").strip(), str(period or ""), str(label or ""))


def table_keys(block) -> set:
    """Claves (id, valor, unidad, período, etiqueta) de las filas de una tabla o de la alternativa de una figura."""
    c = block.get("content") or {}
    if block["type"] == "table":
        rows = c.get("rows") or []
        columns = {col.get("key") for col in c.get("columns") or []}
    else:
        tab = c.get("tabular_alternative") or {}
        rows = tab.get("rows") or []
        columns = {col.get("key") for col in tab.get("columns") or []}
    if not {"label", "value"} <= columns:
        return set()
    return {_row_key(r.get("data_id"), r.get("value"), r.get("unit"), r.get("period"), r.get("label")) for r in rows}


def _member_key(m):
    return _row_key(m.get("id"), m.get("value"), m.get("unit"), m.get("period"), m.get("label"))


def classify(block, role, overrides) -> tuple:
    """(clase de contenido, motivo, provisional)."""
    btype, c = block["type"], block.get("content") or {}
    if btype in ("metric", "metric_group"):
        if any(m.get("id") in overrides.get("strategic", ()) for m in _members(block)):
            return "strategic_indicator", "declarado estratégico por el usuario", False
        if role == "executive_summary":
            return "strategic_indicator", "el modelo lo sitúa en el resumen ejecutivo", False
        return "operational_indicator", "relevancia no declarada: recomendación editorial provisional", True
    if btype == "chart_spec":
        periods = {p.get("period") for p in c.get("points") or []}
        if c.get("suggested_type") == "line" or len(periods - {None}) > 1:
            return "time_series", "puntos en distintos períodos", False
        return "category_comparison", "categorías de un mismo período", False
    if btype == "table":
        return "tabular_record", "filas homogéneas del modelo", False
    if btype == "benchmark":
        return "benchmark", "comparadores declarados en la configuración", False
    if btype == "finding":
        return "finding", "afirmación del modelo con su estado de evidencia", False
    if btype == "callout":
        return "warning", "el modelo marca conflicto o respaldo insuficiente: no se puede ocultar", False
    if btype == "recommendation":
        return "recommendation", "recomendación declarada en la entrada", False
    if btype in ("note", "methodology", "source_reference"):
        return "method_note", "metodología, limitaciones o fuentes", False
    return "narrative", "texto del modelo", False


def _decision(block, section, kind, component, reason, provisional, override=False):
    return {"block": block["id"], "section": section["id"], "content": kind, "content_label": KIND_LABELS[kind],
            "component": component, "reason": reason, "provisional": provisional, "override": override,
            "allowed": list(ALLOWED[kind])}


def select(sem: dict, overrides=None, *, figure_fits=lambda _content: True) -> list:
    """Decisiones por bloque (sin encabezados). `figure_fits(content)` lo aporta el planificador (geometría)."""
    ov = overrides or {}
    comps = ov.get("components") or {}
    known = {b["id"] for s in sem["sections"] for b in s["blocks"]}
    missing = sorted(set(comps) - known)
    if missing:
        raise SelectionError("`components` nombra bloques que no existen: " + ", ".join(missing[:3]))
    member_ids = {m.get("id") for s in sem["sections"] for b in s["blocks"] if b["type"] in ("metric", "metric_group")
                  for m in _members(b)}
    for key in ("cards", "strategic"):
        absent = sorted(set(ov.get(key) or ()) - member_ids)
        if absent:
            raise SelectionError(f"`{key}` nombra indicadores que no existen: " + ", ".join(absent[:3]))
    out = []
    for section in sem["sections"]:
        role = section.get("role")
        charts = {}  # block_id → componente decidido (una figura que pasa a tabla también admite referencias)
        for block in section["blocks"]:
            if block["type"] != "chart_spec":
                continue
            c = block.get("content") or {}
            kind, why, prov = classify(block, role, ov)
            tab = (c.get("tabular_alternative") or {}).get("rows")
            convertible = bool(tab) and not c.get("total") and not c.get("excluded_data")
            want = comps.get(block["id"])
            if want is not None:
                if want not in ALLOWED[kind] or (want == "table" and not convertible):
                    raise SelectionError(f"«{want}» no se admite para {block['id']}")
                charts[block["id"]] = _decision(block, section, kind, want, "elegido por el usuario", False, True)
            elif convertible and not figure_fits(c):
                charts[block["id"]] = _decision(block, section, kind, "table",
                                                "demasiados puntos o etiquetas largas para un gráfico legible", False)
            else:
                charts[block["id"]] = _decision(block, section, kind, "chart", why + ": el gráfico muestra la relación", prov)
        tabular = set()
        for block in section["blocks"]:
            if block["type"] == "table" or (block["type"] == "chart_spec" and charts[block["id"]]["component"] == "table"):
                tabular |= table_keys(block)
        for block in section["blocks"]:
            btype = block["type"]
            if btype == "heading":
                continue
            if btype == "chart_spec":
                out.append(charts[block["id"]])
                continue
            kind, why, prov = classify(block, role, ov)
            want = comps.get(block["id"])
            if btype not in ("metric", "metric_group"):
                if want is not None and want not in ALLOWED[kind]:
                    raise SelectionError(f"«{want}» no se admite para {block['id']}")
                out.append(_decision(block, section, kind, want or ALLOWED[kind][0], why, prov, want is not None))
                continue
            members = _members(block)
            simple = all(_is_simple(m) for m in members)
            chosen = [m for m in members if m.get("id") in ov.get("cards", ())]
            repeated = [m for m in members if _is_simple(m) and m not in chosen and _member_key(m) in tabular]
            if want is not None:
                if want not in ALLOWED[kind] or (want == "table" and not simple):
                    raise SelectionError(f"«{want}» no se admite para {block['id']}: las comparaciones y cifras en disputa "
                                         "necesitan su tarjeta" if want == "table" else f"«{want}» no se admite para {block['id']}")
                out.append(_decision(block, section, kind, want, "elegido por el usuario", False, True))
                continue
            if chosen and len(chosen) == len(members):
                out.append(_decision(block, section, kind, "card", "el usuario pidió estas tarjetas", False, True))
            elif len(members) >= REDUNDANT_MIN and len(repeated) + len(chosen) == len(members):
                d = _decision(block, section, kind, "reference",
                              f"{len(repeated)} cifras ya figuran en una tabla del apartado; sin selección aprobada no se "
                              "destacan unas sobre otras", False, bool(chosen))
                d["referenced"] = [m["id"] for m in repeated]
                d["kept"] = [m["id"] for m in chosen]
                out.append(d)
            elif len(members) > CARD_MAX and simple and not chosen:
                out.append(_decision(block, section, kind, "table", f"{len(members)} cifras homogéneas: registro tabular", False))
            elif len(members) >= BAND_MIN and all(m.get("kind") != "change" for m in members):
                out.append(_decision(block, section, kind, "band", why + ": banda compacta de cifras", prov))
            else:
                out.append(_decision(block, section, kind, "card", why + (": comparación con su detalle"
                                     if any(m.get("kind") == "change" for m in members) else ": pocas cifras, tarjetas"), prov))
    return out


def _state_note(rows):
    if any(r.get("evidence_state") == "TRACEABLE" for r in rows):
        return [{"code": "LMT-ROWS-TRACEABLE",
                 "message": "Las filas sin rótulo de estado son: trazable, no verificado."}]
    return []


def _as_table(block, members, note):
    rows = [{"data_id": m.get("id"), "label": m.get("label") or m.get("id"), "period": m.get("period"), "value": m.get("value"),
             "unit": m.get("unit"), "nature": m.get("nature"), "evidence_state": m.get("traceability_status")} for m in members]
    columns = [{"key": "label", "title": "Indicador"}, {"key": "period", "title": "Período"}, {"key": "value", "title": "Valor"},
               {"key": "unit", "title": "Unidad"}, {"key": "nature", "title": "Naturaleza"}]
    return {**{k: block[k] for k in ("id", "priority", "appears_from", "evidence", "evidence_state") if k in block},
            "type": "table", "purpose": "exact_values", "content": {"columns": columns, "rows": rows},
            "limitations": list(block.get("limitations") or []) + note + _state_note(rows)}


def apply(sem: dict, decisions: list) -> dict:
    """Modelo de maquetación según las decisiones. La conversión figura → tabla la realiza `editorial.adapt_figures`."""
    by_block = {d["block"]: d for d in decisions}
    sections = []
    for section in sem["sections"]:
        blocks, referenced = [], []
        for block in section["blocks"]:
            d = by_block.get(block["id"])
            if block["type"] not in ("metric", "metric_group") or d is None:
                if block["type"] == "chart_spec" and d is not None:
                    block = {**block, "selected": d["component"]}
                blocks.append(block)
                continue
            comp = d["component"]
            if comp == "reference":
                referenced += [m for m in _members(block) if m.get("id") in set(d["referenced"])]
                kept = [m for m in _members(block) if m.get("id") in set(d["kept"])]
                if kept:
                    blocks.append({**block, "content": {**block["content"], "members": kept}, "selected": "card"})
            elif comp == "table":
                blocks.append(_as_table(block, _members(block), [{
                    "code": "LMT-CARDS-AS-TABLE",
                    "message": "Indicadores presentados como tabla; cada fila conserva su identificador."}]))
            else:
                blocks.append({**block, "selected": comp})
        if referenced:
            wanted = {_member_key(m) for m in referenced}
            out = []
            for block in blocks:
                if block["type"] in ("table", "chart_spec") and wanted and (table_keys(block) & wanted) \
                        and (block["type"] == "table" or block.get("selected") == "table"):
                    here = table_keys(block) & wanted
                    wanted -= here
                    note = {"code": "LMT-CARDS-IN-TABLE",
                            "message": f"{len(here)} cifras de este apartado figuran en esta tabla y no se repiten como "
                                       "tarjetas. No se destaca ninguna sin una selección aprobada."}
                    block = {**block, "referenced_ids": sorted(k[0] for k in here),
                             "limitations": list(block.get("limitations") or []) + [note]
                             + _state_note((block.get("content") or {}).get("rows") or [])}
                out.append(block)
            if wanted:
                raise SelectionError("cifras referenciadas sin tabla de destino (defecto)")
            blocks = out
        sections.append({**section, "blocks": blocks})
    return {**sem, "sections": sections}


# ------------------------------------------------------------------ precisión común a texto, tarjetas, tablas y figuras
_TEXT_FIGURE = re.compile(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+)\s*(%|pp|pb|puntos porcentuales|[A-Z]{3,5})?")


def _groups(sem: dict):
    """Grupos de cifras tal como los formatea el renderizador: (id de bloque, [(valor, unidad, None), …])."""
    for section in sem["sections"]:
        for block in section["blocks"]:
            c = block.get("content") or {}
            if block["type"] in ("metric", "metric_group"):
                by_unit = {}
                for m in _members(block):
                    for value in (m.get("value"), m.get("declared"), m.get("computed")):
                        by_unit.setdefault(m.get("unit"), []).append(value)
                    cmp_ = m.get("compares") or {}
                    for side in ("reference", "current"):
                        e = cmp_.get(side) or {}
                        by_unit.setdefault(e.get("unit"), []).append(e.get("value"))
                for unit, values in by_unit.items():
                    yield block["id"], [(str(v), unit, None) for v in values if v is not None and unit]
            elif block["type"] == "chart_spec":
                unit = c.get("unit")
                values = [p.get("value") for p in c.get("points") or []]
                values += [(c.get("total") or {}).get("value")]
                yield block["id"], [(str(v), unit, None) for v in values if v is not None and unit]
            elif block["type"] == "table":
                by_unit = {}
                for r in c.get("rows") or []:
                    if r.get("value") is not None and r.get("unit"):
                        by_unit.setdefault(r["unit"], []).append((str(r["value"]), r["unit"], None))
                for items in by_unit.values():
                    yield block["id"], items


def _key(value, unit):
    return (_num(value), str(unit or "").strip())


def text_floors(sem: dict) -> dict:
    """{(valor, unidad): decimales} de las cifras que el **texto** del modelo ya escribe con decimales."""
    values = {}
    for _bid, items in _groups(sem):
        for value, unit, _m in items:
            values.setdefault(str(unit).strip(), set()).add(_num(value))
    floors = {}
    for section in sem["sections"]:
        for block in section["blocks"]:
            text = str((block.get("content") or {}).get("text") or "")
            for number, unit in _TEXT_FIGURE.findall(text):
                plain = Decimal(number.replace(".", "").replace(",", "."))
                places = max(0, -plain.as_tuple().exponent)
                unit = {"puntos porcentuales": "pp"}.get(unit, unit)
                for value in values.get(unit, ()):
                    if value is None or not places:
                        continue
                    if value.copy_abs().quantize(Decimal(1).scaleb(-places)) == plain:
                        key = (value, unit)
                        floors[key] = max(floors.get(key, 0), min(places, nf.decimals_of(str(value))))
    return floors


def apply_precision(sem: dict, presentation) -> dict:
    """Fija en `presentation.floors` los decimales comunes por cifra en todo el documento y añade una nota visible donde dos
    cifras distintas siguen mostrándose iguales. No cambia valores; nunca supera los decimales de origen ni el tope contextual."""
    presentation.protect = True
    presentation.floors = dict(text_floors(sem))
    groups = list(_groups(sem))
    for _ in range(4):
        changed = False
        for _bid, items in groups:
            if not items:
                continue
            n = presentation.decimals_for(items)
            for value, unit, _m in items:
                key = _key(value, unit)
                if n > presentation.floors.get(key, 0):
                    presentation.floors[key] = n
                    changed = True
        if not changed:
            break
    notes = {}
    for bid, items in groups:
        if not items:
            continue
        n = presentation.decimals_for(items)
        seen = {}
        for value, unit, _m in items:
            dec = _num(value)
            if dec is None:
                continue
            shown = dec.quantize(Decimal(1).scaleb(-n)) if dec.adjusted() < 20 else dec
            other = seen.setdefault((unit, shown), dec)
            # un cálculo con muchos decimales y su cifra declarada no son dos cifras que distinguir
            if other != dec and abs(nf.decimals_of(str(other)) - nf.decimals_of(str(dec))) < 4:
                notes.setdefault(bid, set()).add((str(other), str(dec), str(unit)))
    if not notes:
        return sem
    sections = []
    for section in sem["sections"]:
        blocks = []
        for block in section["blocks"]:
            if block["id"] in notes:
                pairs = sorted(notes[block["id"]])[:3]
                detail = "; ".join(f"{a.replace('.', ',')} y {b.replace('.', ',')} {u}" for a, b, u in pairs)
                block = {**block, "limitations": list(block.get("limitations") or []) + [{
                    "code": "LMT-PRECISION-INSUFFICIENT",
                    "message": f"Cifras distintas que se muestran iguales con la precisión disponible. Valores de origen: {detail}."}]}
            blocks.append(block)
        sections.append({**section, "blocks": blocks})
    return {**sem, "sections": sections}


def summary(decisions: list) -> dict:
    counts = {}
    for d in decisions:
        counts[d["component"]] = counts.get(d["component"], 0) + 1
    return {"version": SELECTION_VERSION, "status": "experimental", "components": dict(sorted(counts.items())),
            "provisional": sum(1 for d in decisions if d["provisional"]),
            "overrides": sum(1 for d in decisions if d["override"]), "decisions": decisions}
