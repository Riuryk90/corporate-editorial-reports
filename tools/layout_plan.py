#!/usr/bin/env python3
"""Plan de maquetación multipágina (FUNC-05.1, [PROPUESTO], preliminar).

Convierte un modelo `report-semantic` v0.1 (salida de FUNC-04) en un
`layout-plan` provisional: qué página contiene qué sección y bloque. Es una
**función pura y determinista**: no lee ni escribe archivos, no usa red, no
redacta texto y no aprueba nada.

La paginación es **planificada, no fluida**: cada página tiene un presupuesto
de espacio (en unidades de ≈ 5 mm de alto útil, valores provisionales); una
sección no se parte entre páginas. Si una sección no cabe se informa un
hallazgo `LAY-OVERFLOW-STATIC` (ERROR); no se recorta nada en silencio.

Patrones de REF-DOCS-01 usados como plantillas: PAT-02 (índice), PAT-03
(cabecera/folio/pie), PAT-06 (banda de cifras), PAT-07 (figura con
título-afirmación), PAT-09 (tabla con unidad y total), PAT-14 (texto),
PAT-15 (cierre), PAT-16 (densidad). Son referencias de diseño, no copias.
"""

from __future__ import annotations

import json
import math

PLAN_VERSION = "0.1"

# Tamaño que fija Edge/Chromium para A4 (sonda FUNC-05 Bloque 0). La tolerancia
# de 1 pt es PROVISIONAL (decisión del propietario para 05.1); el A4 estricto
# se informa, no se exige.
PAGE_SIZE = {
    "name": "A4",
    "css_width_pt": 595.92,
    "css_height_pt": 841.92,
    "strict_width_pt": 595.28,
    "strict_height_pt": 841.89,
    "tolerance_pt": 1.0,
    "tolerance_status": "provisional",
}

# Geometría efectiva (FUNC-05.3B). La unidad de coste es de ≈ 5 mm; el cuerpo de una página mide
# 251 mm ≈ 50,2 u. El presupuesto es **único** para las tres densidades: la densidad no cambia la
# página, cambia cuánto ocupa cada bloque de texto (`DENSITY_TEXT_SCALE`, medido en Edge). Así la
# capacidad nunca supera el cuerpo físico y más densidad nunca cabe menos. PROVISIONAL (D-5).
UNIT_MM = 5.0
BODY_HEIGHT_MM = 251.0
PAGE_BUDGET = 48.0
CAPACITY = {"low": PAGE_BUDGET, "balanced": PAGE_BUDGET, "high": PAGE_BUDGET}
PX_PER_UNIT = 96.0 / 25.4 * UNIT_MM  # píxeles CSS por unidad de coste

# Factor de altura de los bloques de texto respecto de `low`, por tipo de bloque. Medido en Edge 159
# sobre el escenario sintético extendido (alto de cada bloque en `balanced` y `high` dividido por el
# de `low`); se toma el **máximo observado por tipo** y se redondea hacia arriba (conservador). Los
# tipos que no cambian de tamaño con la densidad (figuras, tablas, tarjetas de indicadores, listas
# de limitaciones, fuentes) no figuran: su factor es 1,0. Sin muestra → 1,0.
DENSITY_TEXT_SCALE = {
    "low": {},
    "balanced": {"finding": 0.99, "callout": 1.0, "recommendation": 1.0, "methodology": 0.92, "note": 1.0},
    "high": {"finding": 0.93, "callout": 0.97, "recommendation": 0.97, "methodology": 0.84, "note": 0.98},
}

# Página de índice (PG-02): parte fija (título, panel de estado, leyenda) y cada entrada del contenido,
# medidas en Edge 159 con 11, 17, 23 y 27 entradas (pendiente 7,35 mm por entrada; fijo ≈ 117 mm).
# Antes de 05.3B esta página no tenía comprobación: con ≥ 23 secciones desbordaba hasta 70 mm.
INDEX_FIXED = 23.8
INDEX_ENTRY = 1.48
INDEX_TITLE_CHARS = 78     # caracteres por línea de una entrada (10,5 pt, ≈ 150 mm útiles)

# Figuras: alto del SVG en píxeles CSS (el SVG se pinta a ≈ 1 px por unidad de viewBox).
SVG_BASE_H = 232
FIGURE_OVERHEAD = 3.6      # u. de pie, título y márgenes de una figura (calibrado, §CHECKPOINT 05.3B)
FIGURE_KEY_LINE = 1.0      # u. por línea de la nota visible de período / eje / estado de cálculo
SECTION_GAP = 0.8
KNOWN_BLOCK_TYPES = (
    "heading", "paragraph", "bullet_list", "metric", "metric_group", "table",
    "chart_spec", "finding", "recommendation", "callout", "note",
    "methodology", "source_reference", "benchmark",
)

COLOPHON_COST = 2.5
BREAK_BEFORE_ROLES = ("methodology",)
OWN_PAGE_ROLES = ("executive_summary",)


class LayoutError(ValueError):
    """El modelo semántico no se puede maquetar (entrada inválida)."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def figure_svg_height(content: dict) -> int:
    """Alto del SVG de una figura (px). Única fuente de verdad para el plan y para el HTML."""
    n = len(content.get("points") or [])
    kind = content.get("suggested_type")
    if kind == "proportional":
        return 76 + n * 24 + 4
    if kind == "bar" and content.get("orientation") == "horizontal":
        return max(SVG_BASE_H, 52 + 30 * n)
    return SVG_BASE_H


def figure_key_items(content: dict) -> list:
    """Notas visibles bajo la figura: `period` (si el eje no lo muestra), `axis` (eje no nulo), `calc` (total)."""
    items = []
    kind = content.get("suggested_type")
    if kind in ("bar", "proportional") and any(p.get("period") for p in content.get("points") or []):
        items.append("period")
    if kind == "line":  # cota superior: el HTML decide si el eje realmente no parte de cero
        items.append("axis")
    if content.get("total"):
        items.append("calc")
    return items


def _ceil_lines(chars: int, per_line: int) -> int:
    return max(1, math.ceil(chars / per_line))


def _limit_lines(block: dict) -> int:
    """Líneas de limitaciones que se muestran (sin la genérica LMT-NOT-VERIFIED)."""
    total = 0
    for lim in block.get("limitations") or []:
        if lim.get("code") == "LMT-NOT-VERIFIED":
            continue
        longer = 150 if lim.get("code") in ("LMT-CALC-ROUNDED", "LMT-CALC-MISMATCH") else len(str(lim.get("message", "")))
        total += _ceil_lines(longer, 105)
    return total


def block_cost(block: dict, *, absorbed_ids: frozenset = frozenset(), density: str = "low") -> float:
    """Coste estimado de un bloque en unidades de ≈ 5 mm de alto. PROVISIONAL.

    Calibrado midiendo el HTML del escenario sintético extendido en Edge 159; sobrestima
    ligeramente a propósito. El coste de los bloques de texto escala con la densidad según
    `DENSITY_TEXT_SCALE`; el de las figuras sale de la geometría de su SVG. No es un umbral normativo.
    """
    if block["id"] in absorbed_ids:
        return 0.0
    cost = _base_cost(block)
    return round(cost * DENSITY_TEXT_SCALE.get(density, {}).get(block["type"], 1.0), 4)


def _base_cost(block: dict) -> float:
    kind = block["type"]
    content = block.get("content") or {}
    if kind == "heading":
        return 2.2
    if kind == "finding":
        return 1.8 + _ceil_lines(len(str(content.get("text", ""))), 92) + 0.8 * _limit_lines(block)
    if kind == "recommendation":
        return 4.4 + _ceil_lines(len(str(content.get("text", ""))), 92) + 0.8 * _limit_lines(block)
    if kind == "paragraph":
        return 1.0 + _ceil_lines(len(str(content.get("text", ""))), 92)
    if kind == "callout":
        return 4.6 + _ceil_lines(len(str(content.get("text", ""))), 80) + 0.8 * _limit_lines(block)
    if kind in ("metric_group", "metric"):
        members = content.get("members") if kind == "metric_group" else [content]
        members = members or []
        rows = max(1, math.ceil(len(members) / 4))
        change = any(m.get("kind") == "change" for m in members)
        per_row = (13.5 if len(members) > 3 else 10.2) if change else 7.0
        return per_row * rows
    if kind == "table":
        return 3.6 + 1.2 * len(content.get("rows") or []) + 0.8 * _limit_lines(block)
    if kind == "benchmark":  # solo candidato C (`--benchmark`): ficha, tarjetas de roles, universo completo y criterios
        return 24.6 + 1.2 * len(content.get("entries") or [])
    if kind == "chart_spec":
        tab = 0.0
        if content.get("total"):
            tab = 3.0 + 1.2 * (len(content.get("points") or []) + 1)
        return (FIGURE_OVERHEAD + figure_svg_height(content) / PX_PER_UNIT + tab
                + FIGURE_KEY_LINE * len(figure_key_items(content)) + 0.8 * _limit_lines(block))
    if kind == "methodology":
        steps = content.get("steps") or []
        lines = sum(_ceil_lines(len(str(s.get("text", ""))), 95) for s in steps)
        return 6.0 + lines + 0.3 * len(steps)
    if kind == "bullet_list":
        items = content.get("items") or []
        return 2.0 + 0.8 * sum(_ceil_lines(len(str(i.get("text", ""))), 95) for i in items) + 0.1 * len(items)
    if kind == "note":
        items = content.get("items") or []
        return 3.6 + sum(_ceil_lines(len(str(i)), 95) for i in items)
    if kind == "source_reference":
        return 3.4 + 0.8 * _limit_lines(block)
    return 0.0


def _validate_semantic(sem) -> list:
    if not isinstance(sem, dict):
        raise LayoutError("LAY-INPUT-TYPE", "el modelo semántico debe ser un objeto JSON")
    model = sem.get("model") or {}
    if model.get("name") != "report-semantic" or model.get("version") != "0.1":
        raise LayoutError("LAY-MODEL", "se requiere el modelo report-semantic v0.1")
    sections = sem.get("sections")
    if not isinstance(sections, list) or not sections:
        raise LayoutError("LAY-SECTIONS", "el modelo no contiene secciones")
    if not isinstance(sem.get("report"), dict):
        raise LayoutError("LAY-REPORT", "el modelo no contiene `report`")
    seen_s, seen_b = set(), set()
    for sec in sections:
        if not isinstance(sec, dict) or not isinstance(sec.get("blocks"), list) or "id" not in sec:
            raise LayoutError("LAY-SECTION-SHAPE", "sección sin `id` o sin `blocks`")
        if sec["id"] in seen_s:
            raise LayoutError("LAY-DUP-SECTION", f"identificador de sección duplicado: {sec['id']}")
        seen_s.add(sec["id"])
        for blk in sec["blocks"]:
            if not isinstance(blk, dict) or "id" not in blk or "type" not in blk:
                raise LayoutError("LAY-BLOCK-SHAPE", "bloque sin `id` o sin `type`")
            if blk["id"] in seen_b:
                raise LayoutError("LAY-DUP-BLOCK", f"identificador de bloque duplicado: {blk['id']}")
            seen_b.add(blk["id"])
    return sections


def analyze_section(section: dict) -> dict:
    """Decide qué bloques de una sección se absorben en su figura.

    - un `metric_group` cuyos miembros son todos puntos de la figura → `figure_data`;
    - un `metric` que es el total declarado de la figura → `figure_total`;
    - el primer `finding` de una sección con **una sola** figura → `figure_title`
      (título-afirmación de PAT-07; el texto del modelo no se altera).
    """
    blocks = section["blocks"]
    charts = [b for b in blocks if b["type"] == "chart_spec"]
    absorbed = []
    title_of = {}
    if charts:
        for chart in charts:
            content = chart.get("content") or {}
            data_ids = set(content.get("data_ids") or [])
            total_id = (content.get("total") or {}).get("derivation_id")
            for blk in blocks:
                if blk["type"] == "metric_group":
                    ids = {m.get("id") for m in (blk.get("content") or {}).get("members") or []}
                    if ids and ids <= data_ids:
                        absorbed.append({"block_id": blk["id"], "into": chart["id"], "as": "figure_data"})
                elif blk["type"] == "metric" and total_id and (blk.get("content") or {}).get("id") == total_id:
                    absorbed.append({"block_id": blk["id"], "into": chart["id"], "as": "figure_total"})
        if len(charts) == 1:
            chart = charts[0]
            idx = blocks.index(chart)
            for blk in blocks[:idx]:
                if blk["type"] == "finding":
                    absorbed.append({"block_id": blk["id"], "into": chart["id"], "as": "figure_title"})
                    title_of[chart["id"]] = blk["id"]
                    break
    return {"absorbed": absorbed, "title_of": title_of}


def _patterns(blocks_rendered: list, absorbed: list, *, first: bool, last: bool, has_total_table: bool) -> list:
    pats = {"PAT-16"}
    types = {b["type"] for b in blocks_rendered}
    if types & {"metric_group", "metric"}:
        pats.add("PAT-06")
    if "table" in types or has_total_table:
        pats.add("PAT-09")
    if "chart_spec" in types:
        pats.add("PAT-07")
    if types & {"finding", "paragraph", "callout", "recommendation", "bullet_list", "note", "methodology", "source_reference"}:
        pats.add("PAT-14")
    pats.add("PAT-03")
    if last:
        pats.add("PAT-15")
    return sorted(pats)


def build_plan(sem: dict) -> dict:
    """Construye el `layout-plan` (determinista) o lanza `LayoutError`."""
    sections = _validate_semantic(sem)
    findings: list = []
    profile = sem.get("editorial_profile") or {}
    density = (profile.get("density") or {}).get("level", "balanced")
    if density not in CAPACITY:
        findings.append({"code": "LAY-DENSITY-UNKNOWN", "severity": "WARNING",
                         "message": f"Densidad desconocida «{density}»: se usa «balanced»."})
        density = "balanced"
    capacity = CAPACITY[density]

    unplaced = []
    analyses = {}
    absorbed_all = []
    for sec in sections:
        an = analyze_section(sec)
        analyses[sec["id"]] = an
        absorbed_all.extend(an["absorbed"])
    absorbed_ids = frozenset(a["block_id"] for a in absorbed_all)

    pages = [
        {"n": 1, "id": "PG-01", "kind": "cover", "pattern_ids": [], "section_ids": [], "block_ids": [],
         "absorbed": [], "cost": 0.0, "capacity": None},
        {"n": 2, "id": "PG-02", "kind": "index", "pattern_ids": ["PAT-02", "PAT-03"], "section_ids": [],
         "block_ids": [], "absorbed": [], "cost": 0.0, "capacity": None},
    ]
    current = None
    force_new_next = False
    for sec in sections:
        placeable = []
        for blk in sec["blocks"]:
            if blk["type"] not in KNOWN_BLOCK_TYPES:
                unplaced.append({"block_id": blk["id"], "reason": f"tipo de bloque desconocido: {blk['type']}"})
                findings.append({"code": "LAY-UNKNOWN-BLOCK", "severity": "ERROR", "block_id": blk["id"],
                                 "message": f"Tipo de bloque no soportado: {blk['type']}."})
            else:
                placeable.append(blk)
        cost = round(sum(block_cost(b, absorbed_ids=absorbed_ids, density=density) for b in placeable) + SECTION_GAP, 2)
        role = sec.get("role")
        need_new = (
            current is None or force_new_next or role in BREAK_BEFORE_ROLES
            or role in OWN_PAGE_ROLES or current["cost"] + cost > capacity
        )
        if need_new:
            current = {"n": len(pages) + 1, "id": f"PG-{len(pages) + 1:02d}", "kind": "content",
                       "pattern_ids": [], "section_ids": [], "block_ids": [], "absorbed": [],
                       "cost": 0.0, "capacity": capacity, "_rendered": []}
            pages.append(current)
        force_new_next = role in OWN_PAGE_ROLES
        current["section_ids"].append(sec["id"])
        for blk in placeable:
            if blk["id"] in absorbed_ids:
                current["absorbed"].append(blk["id"])
            else:
                current["block_ids"].append(blk["id"])
                current["_rendered"].append(blk)
        current["cost"] = round(current["cost"] + cost, 2)
        if cost > capacity:
            findings.append({"code": "LAY-OVERFLOW-STATIC", "severity": "ERROR", "section_id": sec["id"],
                             "message": f"La sección {sec['id']} ({cost} u) excede el presupuesto de página ({capacity} u)."})

    # Colofón (PAT-15): en la última página si cabe; si no, página propia.
    last = pages[-1]
    if last["kind"] == "content" and last["cost"] + COLOPHON_COST <= capacity:
        last["cost"] = round(last["cost"] + COLOPHON_COST, 2)
        last["colophon"] = True
    else:
        n = len(pages) + 1
        pages.append({"n": n, "id": f"PG-{n:02d}", "kind": "content", "pattern_ids": [], "section_ids": [],
                      "block_ids": [], "absorbed": [], "cost": COLOPHON_COST, "capacity": capacity,
                      "colophon": True, "_rendered": []})
        last = pages[-1]
    last["kind"] = "closing"

    for page in pages:
        if page["kind"] in ("content", "closing"):
            has_total_table = any(
                b["type"] == "chart_spec" and (b.get("content") or {}).get("total") for b in page["_rendered"]
            )
            page["pattern_ids"] = _patterns(page["_rendered"], page["absorbed"], first=False,
                                            last=page is pages[-1], has_total_table=has_total_table)
        page.pop("_rendered", None)

    # Cobertura: todo bloque está colocado, absorbido o en `unplaced`.
    placed = {b for p in pages for b in p["block_ids"]} | {b for p in pages for b in p["absorbed"]}
    unplaced_ids = {u["block_id"] for u in unplaced}
    for sec in sections:
        for blk in sec["blocks"]:
            if blk["id"] not in placed and blk["id"] not in unplaced_ids:
                unplaced.append({"block_id": blk["id"], "reason": "sin página asignada"})
                findings.append({"code": "LAY-BLOCK-UNPLACED", "severity": "ERROR", "block_id": blk["id"],
                                 "message": "El bloque no tiene página asignada."})

    index_cost = INDEX_FIXED + sum(
        INDEX_ENTRY * _ceil_lines(len(_section_title(s)), INDEX_TITLE_CHARS) for s in sections)
    if index_cost > BODY_HEIGHT_MM / UNIT_MM:
        findings.append({"code": "LAY-OVERFLOW-STATIC", "severity": "ERROR", "section_id": None,
                         "message": f"La página de índice ({round(index_cost, 2)} u) excede el cuerpo de página "
                                    f"({BODY_HEIGHT_MM / UNIT_MM:.1f} u): demasiadas secciones para un índice de una página."})

    page_of_section = {sid: p["n"] for p in pages for sid in p["section_ids"]}
    toc = [{"section_id": s["id"], "title": _section_title(s), "page": page_of_section.get(s["id"])} for s in sections]

    figures = []
    for p in pages:
        for sid in p["section_ids"]:
            sec = next(s for s in sections if s["id"] == sid)
            for blk in sec["blocks"]:
                if blk["type"] == "chart_spec" and blk["id"] in p["block_ids"]:
                    figures.append({"number": len(figures) + 1, "block_id": blk["id"], "page": p["n"]})

    limit = ((sem["report"].get("scope") or {}).get("page_limit"))
    constraints = {"page_limit": {"value": limit, "pages": len(pages), "status": "N/A"}}
    if isinstance(limit, int) and not isinstance(limit, bool):
        ok = len(pages) <= limit
        constraints["page_limit"]["status"] = "PASS" if ok else "FAIL"
        if not ok:
            findings.append({"code": "LAY-PAGE-LIMIT", "severity": "ERROR",
                             "message": f"El plan tiene {len(pages)} páginas y el límite es {limit}."})

    return {
        "layout_plan_version": PLAN_VERSION,
        "status": "proposed",
        "source": {"model": "report-semantic", "model_version": "0.1", "report_id": sem["report"].get("id")},
        "page_size": dict(PAGE_SIZE),
        "density": {"level": density, "capacity_units": capacity, "status": "provisional"},
        "pages": pages,
        "toc": toc,
        "figures": figures,
        "absorbed": absorbed_all,
        "title_of": {k: v for an in analyses.values() for k, v in an["title_of"].items()},
        "unplaced": unplaced,
        "constraints": constraints,
        "findings": findings,
    }


def _section_title(section: dict) -> str:
    title = section.get("title")
    if isinstance(title, str) and title.strip():
        return title
    for blk in section.get("blocks", []):
        if blk.get("type") == "heading":
            text = (blk.get("content") or {}).get("text")
            if isinstance(text, str) and text.strip():
                return text
    return str(section.get("id"))


def plan_to_json(plan: dict) -> str:
    """Serialización estable (UTF-8, sangría 2, orden de inserción)."""
    return json.dumps(plan, ensure_ascii=False, indent=2) + "\n"


def has_errors(plan: dict) -> bool:
    return any(f.get("severity") == "ERROR" for f in plan.get("findings", []))
