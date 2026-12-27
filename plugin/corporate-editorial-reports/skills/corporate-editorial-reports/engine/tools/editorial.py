#!/usr/bin/env python3
"""Capa editorial de maquetación (ID-02, **[EXPERIMENTAL]**, preliminar; sin commit).

Dos direcciones editoriales ensayables sobre el mismo modelo `report-semantic` v0.1:

- `candidate-a`  editorial contemporáneo: encabezados colgantes, márgenes espejados, cifras protagonistas;
- `candidate-b`  institucional contemporáneo: banda de encabezado, estructura analítica, densidad y consistencia.

No es el comportamiento predeterminado: `report_build.py --editorial classic` (por defecto) sigue produciendo el
HTML del motor anterior, byte a byte. Este módulo **no lee ni escribe archivos**, no usa red, no redacta texto, no
inventa datos ni relaciones: reutiliza los renderizadores de bloque de `layout_html` (mismas cifras, estados,
advertencias y atributos `data-*`) y solo cambia la estructura de página, el planificador y el CSS. Los valores
numéricos de retícula y escala son **hipótesis provisionales** (D-4 y D-5 siguen pendientes de aprobación humana).

Funciones: `build_plan(sem, style_key)` (plan propio, determinista, con arquetipos) y
`render_document(lh, sem, plan, ctx, style)` (documento HTML completo; lo invoca `layout_html.render_html`).
"""

from __future__ import annotations

import html as _html
import re

import identity as idn
import layout_plan as lp
import photo as ph

EDITORIAL_VERSION = "0.2"
LABEL_CONTINUED = "Continuación"
STATUS = "experimental"

# Densidad → escala tipográfica del CSS editorial (la misma idea que el motor anterior, con piso de 7,5 pt).
FLOOR_PT = 7.5

STYLES = {
    "candidate-a": {
        "key": "candidate-a", "css_class": "ed-a", "label": "Candidato A · editorial contemporáneo",
        "capacity": 49.2, "section_gap": 1.5, "opener_extra": 1.9, "page_penalty": 40.0, "split_penalty": 7.0, "colophon_slack": 2.0,
        # Encabezado colgante: columna de ≈ 42 mm; alto = numeral + líneas de título (unidades de ≈ 5 mm).
        "head": {"mode": "hanging", "wide": 2.0, "wide_open": 2.7, "num": 1.2, "num_open": 3.0, "line": 1.4, "line_open": 1.55, "cpl": 13, "cpl_open": 11},
        "scale": {"finding": 1.05, "metric_group": 1.15, "metric": 1.2, "table": 0.92, "chart_spec": 1.1, "callout": 0.92,
                  "recommendation": 0.98, "methodology": 1.12, "bullet_list": 0.95, "note": 1.02,
                  "source_reference": 1.5, "paragraph": 1.0},
    },
    "candidate-b": {
        "key": "candidate-b", "css_class": "ed-b", "label": "Candidato B · institucional contemporáneo",
        "capacity": 49.2, "section_gap": 1.2, "opener_extra": 1.5, "page_penalty": 40.0, "split_penalty": 7.0, "colophon_slack": 2.0,
        "head": {"mode": "band", "base": 2.3, "open": 3.7, "cpl": 58},
        "scale": {"finding": 0.9, "metric_group": 1.03, "metric": 1.03, "table": 0.82, "chart_spec": 0.93, "callout": 0.82,
                  "recommendation": 0.82, "methodology": 0.88, "bullet_list": 0.8, "note": 0.86,
                  "source_reference": 1.0, "paragraph": 0.95},
    },
    "candidate-c": {
        "key": "candidate-c", "css_class": "ed-c", "label": "Candidato C · editorial refinado (base B + elementos de A)",
        "table_split": True, "fill_figures": True, "multi_index": True, "two_col_low": True, "flag_cost": 1.7, "note_cost": 3.0, "wrap_cost": True, "exec_block_extra": 0.5, "title_needs_evidence": True, "capacity": 48.4, "section_gap": 1.3, "opener_extra": 1.6, "page_penalty": 40.0, "split_penalty": 7.0, "colophon_slack": 2.0,
        "head": {"mode": "band", "base": 2.3, "open": 3.5, "cpl": 58},
        "kpi_split": True, "extra_archetypes": True, "photos": True,
        "scale": {"finding": 0.9, "metric_group": 1.0, "metric": 1.0, "table": 0.82, "chart_spec": 0.93, "callout": 0.82,
                  "recommendation": 0.82, "methodology": 0.88, "bullet_list": 0.8, "note": 0.86,
                  "source_reference": 1.0, "paragraph": 0.95},
        # Densidad editorial (no solo tamaño de letra): multiplicadores de coste por tipo de bloque; el CSS cambia además
        # columnas de indicadores, relleno de tablas, tamaño de gráficos y columnas de listas (ver CSS_C).
        "density_mult": {"low": {"default": 1.08, "metric_group": 1.35, "metric": 1.35, "chart_spec": 1.1, "table": 1.1, "finding": 1.12},
                         "balanced": {},
                         "high": {"default": 0.92, "chart_spec": 0.88, "table": 0.93, "bullet_list": 0.62, "metric_group": 0.97}},
    },
}

# CER-MACRO-04 [EXPERIMENTAL]: candidato C + selector de componentes y composición adaptativa. Es un estilo aparte para que
# «candidate-c» y los anteriores sigan produciendo exactamente lo mismo.
_C = STYLES["candidate-c"]
STYLES["candidate-c-adaptive"] = {
    **_C, "key": "candidate-c-adaptive", "family": "candidate-c", "adaptive": True, "css_class": "ed-c ed-ad",
    "label": "Candidato C adaptativo · selector de componentes y flujo editorial",
    # calibración medida con Edge 159 (bloques que la estimación de C dejaba cortos)
    "scale": {**_C["scale"], "note": _C["scale"]["note"] * 1.08, "recommendation": _C["scale"]["recommendation"] * 1.2},
    "density_mult": {**_C["density_mult"],
                     "high": {"default": 0.95, "chart_spec": 0.9, "table": 0.97, "bullet_list": 0.66, "metric_group": 0.99,
                              "finding": 1.14}},
    "high_bonus": False,   # sin el 3,5 % extra de capacidad de la densidad alta: con él hubo recortes medidos
    "summary_joins_below": 0.45,   # un resumen más corto que esto no fuerza salto de página
    "opener_limit": 0.74, "opener_penalty": 8.0, "sparse_below": 0.2, "sparse_penalty": 12.0,
}

SIDE_COLUMN_FACTOR = 1.22
PHOTO_CAPACITY_FACTOR = 0.95  # [PROVISIONAL] la estimación estática subestima ≈4–5 % en páginas con bandas/columna; se mide con navegador
WIDE_FIRST = ("metric", "metric_group", "chart_spec", "table")

# Grupos de roles: una apertura de capítulo marca el primer apartado de cada grupo.
GROUP_OF = {"executive_summary": "summary", "findings": "findings", "analysis": "analysis", "implications": "analysis",
            "recommendations": "recommendations", "methodology": "method", "sources_annexes": "method"}


class EditorialError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


def get_style(key):
    if key not in STYLES:
        raise EditorialError("EDT-STYLE", f"estilo editorial desconocido «{key}»; admitidos: classic, {', '.join(STYLES)}")
    return STYLES[key]


# ----------------------------------------------------------------------------------------------- planificador
def _group(sec):
    return GROUP_OF.get(sec.get("role"), f"role:{sec.get('role')}")


def section_info(sections):
    """Ordinal (presentación: «01», «02»…) y apertura de capítulo por sección. No añade contenido del informe."""
    info, prev = {}, None
    for i, sec in enumerate(sections, 1):
        g = _group(sec)
        info[sec["id"]] = {"ordinal": f"{i:02d}", "group": g, "chapter_start": g != prev}
        prev = g
    return info


def _block_cost(block, absorbed_ids, density, style):
    if block["type"] == "heading":
        return 0.0  # el encabezado se cuenta aparte (`_section_cost`)
    base = lp.block_cost(block, absorbed_ids=absorbed_ids, density=density)
    mult = (style.get("density_mult") or {}).get(density) or {}
    cost = base * style["scale"].get(block["type"], 1.0) * mult.get(block["type"], mult.get("default", 1.0))
    if style.get("two_col_low") and density == "low" and block["type"] == "metric_group":
        # densidad baja del candidato C: tarjetas en 2 columnas → filas de a 2; medido ≈ 10,7 u por fila de tarjetas de variación
        members = (block.get("content") or {}).get("members") or []
        per_row = 10.7 if any(m.get("kind") == "change" for m in members) else 7.0 * 1.35
        cost = max(1, -(-len(members) // 2)) * per_row
    if style.get("note_cost") and block["type"] in ("metric_group", "metric"):
        # notas de discrepancia «[n] …» bajo el bloque (la estimación del motor anterior no las cuenta; medido: ≈ 3 u cada una)
        members = ((block.get("content") or {}).get("members")) if block["type"] == "metric_group" else [block.get("content") or {}]
        members = members or []
        cost += style["note_cost"] * sum(1 for m in members
                                         if m.get("calculation_status") == "MISMATCH" and m.get("computed") is not None and m.get("declared") is not None)
        if any(m.get("kind") != "change" and m.get("value") is None and m.get("declared") is not None for m in members):
            cost += 3.4 * max(1, -(-len(members) // 4))   # tarjeta de cifra en disputa/no confirmada (declarada + estado): ≈ 3,4 u más que la simple
    if style.get("adaptive"):
        if block["type"] == "table" and len((block.get("content") or {}).get("rows") or []) > 6 \
                and not _wrap_extra(block, density):
            # calibración medida: las tablas largas quedaban cortas en la estimación. Con etiquetas largas el exceso de líneas
            # ya se suma aparte, y este factor llegaba a hacer indivisible el último tramo de una tabla muy alta
            cost *= 1.08
        if block.get("selected") == "band":
            cost *= 0.82
        if block.get("compact"):
            cost *= 0.87
    if style.get("wrap_cost"):
        cost += _wrap_extra(block, density)
        if block["type"] == "metric_group":  # medido: a partir de la 4.ª fila cada fila de tarjetas ocupa ≈ 1 u más de lo estimado
            rows = -(-len((block.get("content") or {}).get("members") or []) // 4)
            cost += (rows if block.get("split_cards") else max(0, rows - 3)) * 1.0
    return round(cost, 4)


# Texto largo (M5): las tarjetas y las tablas envuelven líneas cuando las etiquetas son largas; la estimación base se calibró con
# etiquetas «típicas». Se suma solo el EXCESO de líneas respecto de una referencia. Constantes medidas con Edge 159 (provisionales).
LINE_U = 0.72                       # una línea de 7,6–8 pt ≈ 0,72 u (u ≈ 5 mm)
CARD_CPL = {1: 110, 2: 58, 3: 36, 4: 26}   # caracteres por línea del texto «Base · Actual» según columnas de tarjetas
CARD_LABEL_LONG = 60
CARD_GROUP_RESERVE = 8.0   # u reservadas para encabezado y apertura: un grupo de tarjetas que no quepa en el resto se parte
CARD_REF_CHARS = 100                # texto base de referencia (etiquetas de ≈ 30 caracteres)
TABLE_LABEL_CPL, TABLE_UNIT_CPL = 46, 15


def _lines(n, cpl):
    return max(1, -(-int(n) // cpl))


def _wrap_extra(block, density):
    content = block.get("content") or {}
    if block["type"] == "metric_group":
        members = content.get("members") or []
        k = min(len(members), 4) or 1
        cpl = CARD_CPL[k]
        extra = 0.0
        for a in range(0, len(members), 4):
            worst = 0
            for m in members[a:a + 4]:
                cmp_ = m.get("compares") or {}
                if not cmp_:
                    long_label = len(str(m.get("label") or ""))
                    if long_label > CARD_LABEL_LONG:  # etiqueta larga sin comparación: también ocupa líneas
                        worst = max(worst, _lines(long_label, int(CARD_CPL[k] * 0.85)) - 1)
                    continue
                ref, cur = cmp_.get("reference") or {}, cmp_.get("current") or {}
                txt = 14 + sum(len(str(x.get("label") or "")) + len(str(x.get("value") or "")) + len(str(x.get("unit") or "")) + 4 for x in (ref, cur))
                lbl = len(str(cur.get("label") or ref.get("label") or ""))
                over = (_lines(txt, cpl) - _lines(CARD_REF_CHARS, cpl)) + (_lines(lbl, int(cpl * 0.85)) - 1 if lbl > 40 else 0)
                worst = max(worst, over)
            extra += max(0, worst) * LINE_U
        return extra
    if block["type"] == "table":
        extra = 0.0
        for r in content.get("rows") or []:
            n = max(_lines(len(str(r.get("label") or "")), TABLE_LABEL_CPL), _lines(len(str(r.get("unit") or "")), TABLE_UNIT_CPL))
            extra += (n - 1) * LINE_U
        return extra
    return 0.0


def _title_of(sec):
    for b in sec["blocks"]:
        if b["type"] == "heading":
            return str((b.get("content") or {}).get("text") or "")
    return ""


# Figuras que no caben o cuyas etiquetas quedarían recortadas (CER-MACRO-02): se presentan como tabla con continuación.
# Límites medidos con Edge 159; por debajo de ellos la figura no cambia.
FIGURE_MAX_POINTS = {"bar": 20, "proportional": 12}
FIGURE_MAX_LABEL_LINE = {"horizontal": 34, "vertical": 24, "proportional": 40}


def _figure_fits(content) -> bool:
    kind, points = content.get("suggested_type"), content.get("points") or []
    if kind not in FIGURE_MAX_POINTS:
        return True
    if len(points) > FIGURE_MAX_POINTS[kind]:
        return False
    vary = len({p.get("period") for p in points}) > 1
    if kind == "proportional":
        return all(len(str(p.get("label") or "")) <= FIGURE_MAX_LABEL_LINE[kind] for p in points)
    import layout_html as lh  # importación diferida: layout_html importa este módulo
    horizontal = content.get("orientation") == "horizontal"
    wrap = 24 if horizontal else 18
    limit = FIGURE_MAX_LABEL_LINE["horizontal" if horizontal else "vertical"]
    return all(len(line) <= limit for p in points for line in lh._wrap(lh._cat_label(p, vary), wrap))


def _card_chunks(block, density, style):
    """Grupo de tarjetas que no cabe en una página → grupos consecutivos (12, 8, 4 o 2 tarjetas; el mayor que quepa)."""
    budget = style["capacity"] - CARD_GROUP_RESERVE
    members = (block.get("content") or {}).get("members") or []
    if len(members) < 3 or _block_cost(block, (), density, style) <= budget:
        return [block]
    for size in (12, 8, 4, 2):
        parts = [{**block, "id": block["id"] if k == 0 else f"{block['id']}~{k + 1}", "split_cards": True,
                  "content": {**block["content"], "members": members[a:a + size]}}
                 for k, a in enumerate(range(0, len(members), size))]
        if all(_block_cost(p, (), density, style) <= budget for p in parts):
            break
    return parts


def adapt_figures(sem: dict, style_key: str) -> dict:
    """Modelo **de maquetación** con las figuras inmaquetables convertidas en tablas (solo estilos con división de
    tablas). El modelo semántico original no se modifica; la tabla usa la alternativa tabular de la propia figura y
    conserva sus advertencias y fuentes como notas. No se convierten figuras con total o datos excluidos."""
    style = get_style(style_key)
    if not style.get("table_split"):
        return sem
    density = ((sem.get("editorial_profile") or {}).get("density") or {}).get("level", "balanced")
    sections, changed = [], False
    for sec in sem["sections"]:
        blocks = []
        for block in sec["blocks"]:
            c = block.get("content") or {}
            if (style.get("adaptive") and block["type"] == "chart_spec" and c.get("suggested_type") == "line"
                    and len(c.get("points") or []) <= 4 and block.get("selected") != "table"):
                blocks.append({**block, "compact": True})
                changed = True
                continue
            if block["type"] == "metric_group":
                parts = _card_chunks(block, density, style)
                changed = changed or len(parts) > 1
                blocks += parts
                continue
            tab = c.get("tabular_alternative") or {}
            if (block["type"] != "chart_spec" or (_figure_fits(c) and block.get("selected") != "table") or not tab.get("rows")
                    or c.get("total") or c.get("excluded_data")):
                blocks.append(block)
                continue
            changed = True
            notes = [{"code": "LMT-FIGURE-AS-TABLE",
                      "message": "Datos de una figura presentados como tabla: por su extensión o sus etiquetas no caben en un gráfico legible."}]
            notes += [{"code": w.get("code"), "message": w.get("message")} for w in c.get("warnings") or []]
            titles = [s.get("title") or s.get("id") for s in (sem.get("sources") or [])
                      if s.get("id") in {x.get("id") for x in c.get("sources") or []}]
            if titles:
                notes.append({"code": "LMT-FIGURE-SOURCES", "message": "Fuentes declaradas: " + "; ".join(map(str, titles)) + "."})
            blocks.append({**{k: block[k] for k in ("id", "priority", "appears_from", "evidence", "evidence_state") if k in block},
                           "type": "table", "purpose": "exact_values",
                           "content": {"columns": tab["columns"], "rows": tab["rows"]},
                           "limitations": list(block.get("limitations") or []) + notes})
        sections.append({**sec, "blocks": blocks})
    return {**sem, "sections": sections} if changed else sem


TABLE_SPLIT_FRACTION = 0.33   # una tabla cuyo coste supera esta fracción de la página puede continuar en otra página (candidato C)
TABLE_GROUP_ROWS = 4          # las partes se forman de a 4 filas; nunca queda una fila sola (el resto <2 se une a la última parte)
TABLE_HEADER_REPEAT = 1.6     # coste del encabezado repetido en la parte continuada (u)


def _table_pieces(block, cost, fixed_notes=False):
    """Partes de una tabla larga: [(id_de_parte, coste)]. El id de parte es `bloque@desde:hasta/total` (filas). Costes
    repartidos con la misma proporción que el coste estático del bloque (encabezado una vez, filas, notas al final)."""
    n = len(((block.get("content") or {}).get("rows")) or [])
    base = lp._base_cost(block)
    scale = cost / base if base else 1.0
    notes = base - 3.6 - 1.2 * n
    fixed = 0.0
    if fixed_notes and base > notes and scale > 1:
        # las notas no crecen con las etiquetas largas: el exceso de coste se reparte entre encabezado y filas, no en el
        # último tramo (que si no puede quedar indivisible)
        scale, fixed, notes = (cost - notes) / (base - notes), notes, 0.0
    cuts, a = [], 0
    while a < n:
        b = min(n, a + TABLE_GROUP_ROWS)
        if n - b < 2:
            b = n
        cuts.append((a, b))
        a = b
    out = []
    for k, (a, b) in enumerate(cuts):
        c = 1.2 * (b - a) + (3.6 if k == 0 else TABLE_HEADER_REPEAT) + (notes if k == len(cuts) - 1 else 0.0)
        out.append((f"{block['id']}@{a}:{b}/{n}", round(c * scale + (fixed if k == len(cuts) - 1 else 0.0), 4)))
    return out


def _section_units(sec, placeable, absorbed_ids, density, style, opener, cap=None):
    """Unidades de colocación de una sección: (ids de bloque, coste). La primera lleva el encabezado y el primer bloque
    (el encabezado nunca queda solo al pie de una página); cada bloque restante es una unidad. Los bloques absorbidos
    por una figura no forman unidad (van con su figura). Costes en unidades de ≈ 5 mm, calibrados con Edge 159."""
    import math
    head_blocks = [b for b in placeable if b["type"] == "heading"]
    rest = [b for b in placeable if b["type"] != "heading" and b["id"] not in absorbed_ids]
    costs = [_block_cost(b, absorbed_ids, density, style) for b in rest]
    if style.get("exec_block_extra") and sec.get("role") == "executive_summary":
        # medido (M5, 11 páginas de resumen con 5–7 bloques): el resumen ejecutivo ocupa ≈ 0,5 u más por bloque de lo estimado
        costs = [c + style["exec_block_extra"] for c in costs]
    # Las transiciones de varios gráficos a una tabla necesitan una línea de reserva.
    if (style.get("family", style["key"]) == "candidate-c" and sum(b["type"] == "chart_spec" for b in rest) >= 2
            and any(b["type"] == "table" for b in rest)):
        costs = [c + (1.0 if b["type"] == "table" else 0) for b, c in zip(rest, costs)]
    if style.get("adaptive") and sum(b["type"] == "source_reference" for b in rest) >= 4:
        costs = [c * 0.6 if b["type"] == "source_reference" else c for b, c in zip(rest, costs)]  # dos columnas
    pieces = []  # [(id, coste)] por unidad; las tablas largas se dividen por filas solo en el estilo que lo admite
    for b, c in zip(rest, costs):
        rows = ((b.get("content") or {}).get("rows")) or []
        if style.get("table_split") and cap and b["type"] == "table" and c > TABLE_SPLIT_FRACTION * cap and len(rows) >= 2 * TABLE_GROUP_ROWS:
            pieces += _table_pieces(b, c, fixed_notes=bool(style.get("adaptive")))
        else:
            pieces.append((b["id"], c))
    ids_ = [p[0] for p in pieces]
    costs = [p[1] for p in pieces]
    h = style["head"]
    title = _title_of(sec)
    if h["mode"] == "hanging":
        lines = max(1, math.ceil(len(title) / (h["cpl_open"] if opener else h["cpl"])))
        head = (h["num_open"] if opener else h["num"]) + lines * (h["line_open"] if opener else h["line"])
        if rest and rest[0]["type"] not in WIDE_FIRST:
            first = max(head, costs[0])
        else:  # primer bloque ancho: el encabezado pasa a una sola línea (numeral + título) sobre todo el ancho
            first = (h["wide_open"] if opener else h["wide"]) + (costs[0] if rest else 0.0)
    else:
        lines = max(1, math.ceil(len(title) / h["cpl"]))
        first = (h["open"] if opener else h["base"]) + 1.4 * (lines - 1) + (costs[0] if rest else 0.0)
    first += style["opener_extra"] if opener else 0.0
    units = [([b["id"] for b in head_blocks] + ([ids_[0]] if rest else []), round(first, 2))]
    for bid, c in zip(ids_[1:], costs[1:]):
        units.append(([bid], round(c, 2)))
    units[-1] = (units[-1][0], round(units[-1][1] + style["section_gap"], 2))
    return units


TOC_ENTRIES_LAST, TOC_ENTRIES_FULL = 14, 28   # con paneles (última página) / sin paneles


def _toc_chunks(n):
    """Reparte `n` entradas del índice en páginas: la última lleva los paneles (≤ 14 entradas); las demás, ≤ 28."""
    if n <= TOC_ENTRIES_LAST:
        return [(0, n)]
    k = 2
    while n > TOC_ENTRIES_FULL * (k - 1) + TOC_ENTRIES_LAST:
        k += 1
    last = max(1, min(TOC_ENTRIES_LAST, round(n / k)))
    rest = n - last
    sizes, left = [], rest
    for i in range(k - 1):
        size = -(-left // (k - 1 - i))
        sizes.append(size)
        left -= size
    sizes.append(last)
    out, a = [], 0
    for size in sizes:
        out.append((a, a + size))
        a += size
    return out


def _partition(units, cap, page_penalty, split_penalty, flag_cost=0.0, extra=None):
    """Partición óptima de unidades consecutivas en páginas: minimiza páginas, espacio sobrante al cuadrado y particiones
    de sección (cada corte dentro de una sección penaliza). Determinista (empates → la primera página más larga).
    `units[k] = (coste, salto_obligatorio_antes, es_continuacion[, abre_capitulo])`. `extra` (estilo adaptativo) penaliza
    abrir un capítulo al pie de una página y dejar una página casi vacía sin un salto obligatorio que lo explique."""
    n = len(units)
    INF = float("inf")
    best = [INF] * (n + 1)
    prev = [0] * (n + 1)
    best[0] = 0.0
    for j in range(1, n + 1):
        total = 0.0
        for i in range(j - 1, -1, -1):
            if i + 1 < j and units[i + 1][1]:
                break
            total += units[i][0]
            shown = total + (flag_cost if units[i][2] else 0.0)   # rótulo de continuidad al inicio de la página
            if shown > cap and j - i > 1:
                break
            slack = max(0.0, cap - shown)
            cost = (best[i] + page_penalty + (slack * slack / cap) * (0.35 if j == n else 1.0)
                    + (split_penalty if units[i][2] else 0.0))
            if extra:
                before = 0.0
                for k in range(i, j):
                    if k > i and len(units[k]) > 3 and units[k][3] and before > extra["opener_limit"] * cap:
                        cost += extra["opener_penalty"]
                    before += units[k][0]
                if j < n and not units[j][1] and shown < extra["sparse_below"] * cap:
                    cost += extra["sparse_penalty"]
            if cost < best[j] - 1e-9 or (abs(cost - best[j]) <= 1e-9 and i < prev[j]):
                best[j], prev[j] = cost, i
    cuts, j = [], n
    while j > 0:
        cuts.append((prev[j], j))
        j = prev[j]
    return list(reversed(cuts))


def _titles_with_evidence(base, sections):
    """M5: el motor anterior usa el primer hallazgo de una sección con una sola figura como título de la figura. Cuando los datos
    de ese hallazgo no están en la figura (p. ej. un resumen ejecutivo con indicadores varios), el título describiría otra cosa:
    en el candidato C el hallazgo se conserva como bloque propio y la figura lleva su rótulo neutro. El modelo no se altera."""
    blocks = {b["id"]: b for s_ in sections for b in s_["blocks"]}
    drop, title_of = set(), dict(base.get("title_of") or {})
    for chart_id, finding_id in list(title_of.items()):
        ch, fd = blocks.get(chart_id) or {}, blocks.get(finding_id) or {}
        shown = set((ch.get("content") or {}).get("data_ids") or []) | set(ch.get("evidence") or [])
        if not (set(fd.get("evidence") or []) & shown):
            drop.add(finding_id)
            del title_of[chart_id]
    if not drop:
        return base
    out = dict(base)
    out["title_of"] = title_of
    out["absorbed"] = [a for a in base["absorbed"] if a["block_id"] not in drop]
    return out


AUDIT_CAPACITY_FACTOR = 0.955   # medido (M5): el modo auditoría añade ≈ 3–5 % de altura por página (ids, cálculo, estado)


def build_plan(sem: dict, style_key: str, photos=None, mode: str = "reader") -> dict:
    """Plan editorial (determinista). Parte del plan del motor anterior (absorciones, título de figuras, índice) y
    sustituye la paginación por una partición propia con costes del estilo; asigna arquetipos."""
    style = get_style(style_key)
    base = lp.build_plan(sem)
    sections = lp._validate_semantic(sem)
    if style.get("title_needs_evidence"):
        base = _titles_with_evidence(base, sections)
    density = base["density"]["level"]
    cap = round(style["capacity"] * (PHOTO_CAPACITY_FACTOR if photos is not None else 1.0)
                * (AUDIT_CAPACITY_FACTOR if mode == "audit" else 1.0), 2)  # márgenes provisionales: fotografía (PH-01) y modo auditoría (M5)
    if style.get("family", style["key"]) == "candidate-c" and density == "high" and mode == "reader" and photos is None and style.get("high_bonus", True):
        cap = round(cap * 1.035, 2)
    absorbed_ids = frozenset(a["block_id"] for a in base["absorbed"])
    info = section_info(sections)

    findings = [f for f in base["findings"] if not (f.get("code") == "LAY-OVERFLOW-STATIC" and f.get("section_id"))
                and not (style.get("multi_index") and f.get("code") == "LAY-OVERFLOW-STATIC" and f.get("section_id") is None
                         and "índice" in str(f.get("message")))]   # C reparte un índice largo en varias páginas
    unplaced = []
    all_units, prev_role, prev_cost = [], None, 0.0   # cada unidad: dict(sid, k, ids, cost, forced)
    for idx, sec in enumerate(sections):
        placeable = []
        for blk in sec["blocks"]:
            if blk["type"] in lp.KNOWN_BLOCK_TYPES:
                placeable.append(blk)
            else:
                unplaced.append({"block_id": blk["id"], "reason": f"tipo de bloque desconocido: {blk['type']}"})
                findings.append({"code": "LAY-UNKNOWN-BLOCK", "severity": "ERROR", "block_id": blk["id"],
                                 "message": f"Tipo de bloque no soportado: {blk['type']}."})
        role = sec.get("role")
        forced0 = (idx == 0 or role in lp.BREAK_BEFORE_ROLES or role in lp.OWN_PAGE_ROLES or prev_role in lp.OWN_PAGE_ROLES)
        if (style.get("adaptive") and idx and prev_role in lp.OWN_PAGE_ROLES and prev_cost < style["summary_joins_below"] * cap
                and role not in lp.BREAK_BEFORE_ROLES and role not in lp.OWN_PAGE_ROLES):
            forced0 = False   # CER-MACRO-04: un resumen de pocas líneas no deja el resto de la página en blanco
        prev_role = role
        su = _section_units(sec, placeable, absorbed_ids, density, style, info[sec["id"]]["chapter_start"], cap)
        if photos is not None:  # PH-01: la fotografía consume espacio de la página donde empieza la sección
            su = _photo_cost(su, sec, photos)
        prev_cost = sum(c for _i, c in su)
        for k, (ids, c) in enumerate(su):
            all_units.append({"sid": sec["id"], "k": k, "ids": ids, "cost": c, "forced": forced0 and k == 0,
                              "opener": k == 0 and info[sec["id"]]["chapter_start"]})
        if style.get("extra_archetypes"):  # candidato C: una sección puede continuar en otra página; solo es error una unidad indivisible
            for k, (_ids, c) in enumerate(su):
                if c > cap:
                    findings.append({"code": "LAY-OVERFLOW-STATIC", "severity": "ERROR", "section_id": sec["id"],
                                     "message": f"La unidad indivisible {k + 1} de la sección {sec['id']} ({round(c, 2)} u) excede el presupuesto de página ({cap} u)."})
        elif sum(c for _i, c in su) > cap:
            findings.append({"code": "LAY-OVERFLOW-STATIC", "severity": "ERROR", "section_id": sec["id"],
                             "message": f"La sección {sec['id']} ({round(sum(c for _i, c in su), 2)} u) excede el presupuesto de página ({cap} u)."})

    pages = [dict(base["pages"][0]), dict(base["pages"][1])]
    pages[0]["archetype"], pages[1]["archetype"] = "cover", "contents"
    if style.get("multi_index"):  # índice largo: varias páginas; los paneles de estado y leyenda van en la última
        chunks = _toc_chunks(len(sections))
        if len(chunks) > 1:
            for k, (a, b) in enumerate(chunks):
                pg = pages[1] if k == 0 else dict(pages[1])
                pg.update({"n": 2 + k, "id": f"PG-{2 + k:02d}", "toc_chunk": [a, b], "toc_panels": k == len(chunks) - 1, "archetype": "contents"})
                if k:
                    pages.append(pg)
    blocks_by_id = {b["id"]: b for s_ in sections for b in s_["blocks"]}
    absorbed_into = {}
    for a_ in base["absorbed"]:
        absorbed_into.setdefault(a_["into"], []).append(a_["block_id"])
    triples = [(u["cost"], u["forced"], u["k"] > 0, u["opener"]) for u in all_units]
    flag = style.get("flag_cost", 0.0)
    for i, j in _partition(triples, cap, style["page_penalty"], style["split_penalty"], flag,
                           style if style.get("adaptive") else None):
        chunk = all_units[i:j]
        sids = []
        for u in chunk:
            if u["sid"] not in sids:
                sids.append(u["sid"])
        page = {"n": len(pages) + 1, "id": f"PG-{len(pages) + 1:02d}", "kind": "content", "pattern_ids": [],
                "section_ids": sids, "block_ids": [], "absorbed": [],
                "cost": round(sum(u["cost"] for u in chunk) + (flag if chunk[0]["k"] > 0 else 0.0), 2), "capacity": cap, "_rendered": [],
                "continues": [chunk[0]["sid"]] if chunk[0]["k"] > 0 else []}
        for u in chunk:
            for bid in u["ids"]:
                if "@" in bid:  # parte de una tabla larga: el bloque figura una vez por página con su rango de filas
                    bid, rng = bid.split("@")
                    ab_, rest_ = rng.split(":")
                    bb_, tot_ = rest_.split("/")
                    sl = page.setdefault("table_slices", {}).setdefault(bid, {"rows": [int(ab_), int(bb_)], "of": int(tot_)})
                    sl["rows"][1] = int(bb_)
                    if bid in page["block_ids"]:
                        continue
                blk = blocks_by_id[bid]
                page["block_ids"].append(bid)
                page["_rendered"].append(blk)
                for ab in absorbed_into.get(bid, []):
                    page["absorbed"].append(ab)
                    page["_rendered"].append(blocks_by_id[ab])
        for bid_, sl in list((page.get("table_slices") or {}).items()):
            if sl["rows"] == [0, sl["of"]]:
                del page["table_slices"][bid_]   # la tabla completa cabe: no es una parte
        if not page.get("table_slices"):
            page.pop("table_slices", None)
        pages.append(page)

    last = pages[-1]
    if last["cost"] + lp.COLOPHON_COST <= cap + style["colophon_slack"]:
        last["cost"] = round(last["cost"] + lp.COLOPHON_COST, 2)
        last["colophon"] = True
    else:
        n = len(pages) + 1
        pages.append({"n": n, "id": f"PG-{n:02d}", "kind": "content", "pattern_ids": [], "section_ids": [], "block_ids": [],
                      "absorbed": [], "cost": lp.COLOPHON_COST, "capacity": cap, "colophon": True, "_rendered": [], "continues": []})
        last = pages[-1]
    last["kind"] = "closing"
    if photos is not None:
        _attach_photos(pages, photos, sections, cap)
    sec_by_id = {s["id"]: s for s in sections}
    for page in pages[2:]:
        if page["kind"] in ("backcover", "index"):
            continue
        rend = page["_rendered"]
        has_total = any(b["type"] == "chart_spec" and (b.get("content") or {}).get("total") for b in rend)
        page["pattern_ids"] = lp._patterns(rend, page["absorbed"], first=False, last=page is pages[-1], has_total_table=has_total)
        arche, mods = classify_page(page, [sec_by_id[s] for s in page["section_ids"]], rend, absorbed_ids, density, style,
                                    is_last=page is pages[-1])
        mods += ["chapter-opener"] if any(info[s]["chapter_start"] and s not in page["continues"] for s in page["section_ids"]) else []
        if page["continues"]:
            mods.append("section-continued")
        page["archetype"], page["archetype_mods"] = arche, mods
        page["fill"] = round(min(page["cost"], cap) / cap, 3)
        page.pop("_rendered", None)

    placed = {b for p in pages for b in p["block_ids"]} | {b for p in pages for b in p["absorbed"]}
    unplaced_ids = {u["block_id"] for u in unplaced}
    for sec in sections:
        for blk in sec["blocks"]:
            if blk["id"] not in placed and blk["id"] not in unplaced_ids:
                unplaced.append({"block_id": blk["id"], "reason": "sin página asignada"})
                findings.append({"code": "LAY-BLOCK-UNPLACED", "severity": "ERROR", "block_id": blk["id"],
                                 "message": "El bloque no tiene página asignada."})

    page_of_section = {}
    for p in pages:
        for sid in p["section_ids"]:
            page_of_section.setdefault(sid, p["n"])  # una sección partida figura en la página donde empieza
    toc = [{"section_id": s["id"], "title": lp._section_title(s), "page": page_of_section.get(s["id"])} for s in sections]
    figures = []
    for p in pages:
        for sid in p["section_ids"]:
            for blk in sec_by_id[sid]["blocks"]:
                if blk["type"] == "chart_spec" and blk["id"] in p["block_ids"]:
                    figures.append({"number": len(figures) + 1, "block_id": blk["id"], "page": p["n"]})

    constraints = dict(base["constraints"])
    limit = constraints["page_limit"]["value"]
    constraints["page_limit"] = {"value": limit, "pages": len(pages), "status": "N/A"}
    if isinstance(limit, int) and not isinstance(limit, bool):
        ok = len(pages) <= limit
        constraints["page_limit"]["status"] = "PASS" if ok else "FAIL"
        if not ok:
            findings.append({"code": "LAY-PAGE-LIMIT", "severity": "ERROR",
                             "message": f"El plan tiene {len(pages)} páginas y el límite es {limit}."})

    plan = dict(base)
    if photos is not None:
        plan["photos"] = {"usage": photos.usage, "placements": [p for p in photos.placements if p.get("_placed")],
                          "unplaced": [p for p in photos.placements if not p.get("_placed")]}
    plan.update({"pages": pages, "toc": toc, "figures": figures, "unplaced": unplaced, "constraints": constraints,
                 "findings": findings, "density": {"level": density, "capacity_units": cap, "status": "provisional"}})
    content = [p for p in pages if p["kind"] in ("content", "closing") and p.get("fill") is not None]
    plan["editorial"] = {
        "style": style["key"], "version": EDITORIAL_VERSION, "status": STATUS,
        "sections": info,
        "archetypes": {p["id"]: {"archetype": p["archetype"], "mods": p.get("archetype_mods", [])} for p in pages},
        "fill": {"mean": round(sum(p["fill"] for p in content) / len(content), 3) if content else None,
                 "min": min((p["fill"] for p in content), default=None), "estimated": True},
    }
    return plan


def _photo_cost(units, sec, photos):
    """Coste de la fotografía en la página donde empieza la sección: banda (alto/5 mm) o estrechamiento por columna lateral."""
    role = sec.get("role")
    out = list(units)
    pl = photos.placement("opening", sec["id"])
    if pl:
        out[0] = (out[0][0], round(out[0][1] + ph.BAND_HEIGHT_MM["opening"] / 5.0 + 1.6, 2))
    pl = photos.placement("analytic", sec["id"])
    if pl:
        out[0] = (out[0][0], round(out[0][1] + ph.BAND_HEIGHT_MM["analytic"] / 5.0 + 0.8, 2))
    if role == "executive_summary" and photos.placement("summary"):
        out = [(ids, round(c * SIDE_COLUMN_FACTOR, 2)) for ids, c in out]  # el cuerpo se estrecha (≈ 126 mm frente a 170 mm)
    return out


def _attach_photos(pages, photos, sections, cap):
    """Asigna cada colocación a su página y añade la contraportada fotográfica si hay `closing`."""
    first_of = {}
    for p in pages:
        for sid in p["section_ids"]:
            first_of.setdefault(sid, p)
    sec_exec = next((s["id"] for s in sections if s.get("role") == "executive_summary"), None)
    for pl in photos.placements:
        pl["_placed"] = True
        if pl["slot"] == "cover":
            pages[0]["photo"] = pl
        elif pl["slot"] == "summary" and sec_exec in first_of:
            first_of[sec_exec].setdefault("photos", []).append(pl)
        elif pl["slot"] in ("opening", "analytic") and pl["section_id"] in first_of:
            first_of[pl["section_id"]].setdefault("photos", []).append(pl)
        elif pl["slot"] == "closing":
            n = len(pages) + 1
            pages.append({"n": n, "id": f"PG-{n:02d}", "kind": "backcover", "pattern_ids": [], "section_ids": [], "block_ids": [],
                          "absorbed": [], "cost": 0.0, "capacity": cap, "_rendered": [], "continues": [], "archetype": "photo-closing",
                          "archetype_mods": [], "photo": pl, "fill": None})
        else:
            pl["_placed"] = False


def classify_page(page, secs, rendered, absorbed_ids, density, style, *, is_last):
    """Arquetipo de una página de contenido (ver ARCHETYPE-CATALOG.md; reglas por orden de precedencia)."""
    roles = {s.get("role") for s in secs}
    total = max(page["cost"], 1e-9)

    def weight(types):
        return sum(_block_cost(b, absorbed_ids, density, style) for b in rendered if b["type"] in types) / total
    mods = []
    if "executive_summary" in roles:
        return "executive-summary", mods
    if style.get("extra_archetypes") and roles and roles <= {"sources_annexes"}:
        return "annex", (["closing-colophon"] if is_last else mods)
    if roles & {"methodology", "sources_annexes"}:
        return "methodology-evidence", (["closing-colophon"] if is_last else mods)
    if any(b["type"] == "benchmark" for b in rendered):
        return "benchmark", mods
    if "recommendations" in roles:
        return "closing", mods
    if any(b["type"] == "chart_spec" for b in rendered):
        return "analytical", mods
    if weight({"metric", "metric_group"}) >= 0.40:
        return "key-indicators", mods
    if weight({"table"}) >= 0.40:
        return "tabular", mods
    if style.get("extra_archetypes"):  # candidato C: arquetipos por contenido disponible, nunca por cantidad de páginas
        if roles and roles <= {"sources_annexes"}:
            return "annex", mods
        if weight({"paragraph", "finding", "bullet_list", "callout", "note"}) >= 0.70:
            return ("findings" if "findings" in roles and sum(b["type"] in ("finding", "callout") for b in rendered) >= 2 else "narrative"), mods
    return "content", mods


# ----------------------------------------------------------------------------------------------- CSS
_TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")

_COMMON = """
.ed .sec{break-inside:auto}
.ed h3{font-size:10pt}
.ed .badge{font-size:7.6pt}
.ed .meta{font-size:7.6pt;margin:0 0 1.2mm}
.ed .lims{font-size:7.6pt}
.ed .dnote{font-size:7.6pt}
.ed .fig .fnote{font-size:7.6pt}
.ed .fig .fkey{font-size:8pt}
.ed svg .tick,.ed svg .unit{font-size:10.7px}
.ed .cards{container-type:inline-size}
.ed .card{container-type:inline-size;min-width:0}
.ed .card .det{margin-top:1.6mm}
.ed .card .det .sub{font-size:7.6pt;line-height:1.32;margin-top:.6mm;color:{{muted}}}
.ed .card .det .sub .badge{font-size:7.6pt}
.ed .num{font-variant-numeric:lining-nums tabular-nums;white-space:nowrap}
.ed .cv-tags .tag{margin:0 3mm 2mm 0}
.ed .logo{object-fit:contain;display:block}
.d-high.ed .body{font-size:8.6pt}.d-low.ed .body{font-size:9.8pt}
"""

CSS_A = """
/* ===== candidato A · editorial contemporáneo (márgenes espejados, encabezados colgantes) ===== */
.ed-a .run,.ed-a .foot,.ed-a .body{left:24mm;right:15mm}
.ed-a .page:nth-of-type(even) .run,.ed-a .page:nth-of-type(even) .foot,.ed-a .page:nth-of-type(even) .body{left:15mm;right:24mm}
.ed-a .page:nth-of-type(even) .run,.ed-a .page:nth-of-type(even) .foot{flex-direction:row-reverse}
.ed-a .body{top:25mm;font-size:9.4pt;line-height:1.46}
.ed-a .run{top:11mm;border-bottom-width:.5pt;font-size:7.6pt;letter-spacing:.03em;text-transform:none}
.ed-a .foot{font-size:7.6pt}
.ed-a .cover{padding:0}
.ed-a .cv-logo{position:absolute;left:24mm;top:20mm}
.ed-a .cv-tags{position:absolute;left:24mm;right:15mm;top:44mm}
.ed-a .cv-main{position:absolute;left:24mm;right:15mm;top:86mm}
.ed-a .cv-main .acc{width:24mm;height:3.4pt;background:{{acc}};margin:0 0 9mm}
.ed-a .cover h1{font-size:36pt;line-height:1.08;margin:0 0 7mm;font-weight:600;letter-spacing:-.012em}
.ed-a .cover .org{font-size:12.5pt;color:{{ink_2}};margin:0}
.ed-a .cv-meta{position:absolute;left:24mm;right:15mm;bottom:22mm}
.ed-a .cv-meta dl{display:grid;grid-template-columns:34mm minmax(0,1fr);gap:1.8mm 5mm;margin:0;padding:4mm 0 0;
  border-top:{{rule_w}} solid {{heading}};font-size:9pt}
.ed-a .cv-meta dt{color:{{muted}}}
.ed-a .cv-meta dd{margin:0}
.ed-a h2{font-size:17pt;line-height:1.14;border:0;padding:0;margin:0;font-weight:600;letter-spacing:-.006em}
.ed-a h3{font-size:10.5pt;margin:2.5mm 0 1.2mm}
.ed-a .sec{display:grid;grid-template-columns:42mm minmax(0,1fr);column-gap:5mm;margin:0 0 7.5mm;align-items:start}
.ed-a .sec>*{grid-column:2;min-width:0}
.ed-a .sec>.sh{grid-column:1}
.ed-a .sec>.cards,.ed-a .sec>figure,.ed-a .sec>table,.ed-a .sec>.dnote,.ed-a .sec>p.fnote,.ed-a .sec>.lims{grid-column:1/-1}
.ed-a .sec.wf>.sh{grid-column:1/-1;display:flex;align-items:baseline;gap:4mm;margin:0 0 2.6mm;padding:0 0 1.4mm;border-bottom:.5pt solid {{rule}}}
.ed-a .sec.wf .sh .num{margin:0;display:inline}
.ed-a .sec.wf.open .sh .num{margin:0}
.ed-a .sec.wf h2,.ed-a .sec.wf.open h2{font-size:17pt}
.ed-a .sec.wf.open .sh .num{font-size:30pt}
.ed-a .sh .num{display:block;font-family:{{font_heading}};font-weight:300;font-size:12pt;line-height:1;color:{{primary_text}};margin:0 0 1.4mm}
.ed-a .sec.open{margin-top:5mm}
.ed-a .sec.open::before{content:"";grid-column:1/-1;border-top:{{rule_w}} solid {{primary}};margin:0 0 4.5mm}
.ed-a .sec.open .sh .num{font-size:34pt;color:{{acc}};margin:0 0 2mm;letter-spacing:-.02em}
.ed-a .sec:not(.wf) h2{font-size:min(17pt,calc(176pt / var(--hl,10)))}
.ed-a .sec.open:not(.wf) h2{font-size:min(19pt,calc(190pt / var(--hl,10)))}
.ed-a .sh+.finding p:first-child,.ed-a .sec[data-role="executive_summary"] .sh+.finding p:first-child{font-size:12pt;line-height:1.38}
.ed-a .finding{margin:0 0 2.6mm}
.ed-a .finding p{margin:0 0 .8mm}
.ed-a .callout{background:transparent;border-left-width:2.4pt;padding:1.4mm 0 1.2mm 3.6mm;margin:0 0 3mm}
.ed-a .callout .kind{font-size:8pt;letter-spacing:.04em;text-transform:uppercase}
.ed-a .reco{border:0;border-left:3pt solid {{primary}};padding:1.4mm 0 1.2mm 4mm;margin:0 0 3mm}
.ed-a .reco p:nth-child(2){font-size:11pt;line-height:1.38}
.ed-a .cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:3mm 6mm;margin:1mm 0 3.5mm}
.ed-a .cards.k1{grid-template-columns:minmax(0,60%)}
.ed-a .cards.k2{grid-template-columns:repeat(2,minmax(0,1fr))}
.ed-a .cards.k3{grid-template-columns:repeat(3,minmax(0,1fr))}
.ed-a .card{background:transparent;padding:2mm 0 0;border-top-width:1.4pt}
.ed-a .card:not(.dis){border-top-color:{{primary}}}
.ed-a .card .lbl{font-size:8pt;font-weight:600;min-height:0;color:{{ink_2}};margin:0 0 1.2mm;letter-spacing:.01em}
.ed-a .card .val{font-family:{{font_heading}};font-size:min(27pt,calc(168cqw / var(--n,6)));font-weight:400;line-height:1.08;color:{{heading}}}
.ed-a .card .val.na{font-size:12pt;font-weight:700}
.ed-a .card .val.na,.ed-a [data-archetype="key-indicators"] .card .val.na{font-size:13.5pt;line-height:1.2;font-weight:700}
.ed-a [data-archetype="key-indicators"] .card .val{font-size:min(32pt,calc(176cqw / var(--n,6)))}
.ed-a table{font-size:8.3pt;margin:0 0 3.5mm}
.ed-a caption{font-size:8.3pt;color:{{ink_2}};padding:0 0 1.2mm}
.ed-a th{background:transparent;color:{{heading}};border-bottom:1.1pt solid {{heading}};padding:.9mm 3mm .9mm 0;font-size:7.8pt}
.ed-a td{padding:1mm 3mm 1mm 0}
.ed-a tr.total td{background:transparent}
.ed-a .fig{margin:0 0 4.5mm}
.ed-a .fig figcaption{font-family:{{font_heading}};font-size:11pt;font-weight:600;margin:0 0 2mm}
.ed-a .panel{background:transparent;border:0;border-top:.75pt solid {{heading}};padding:2.4mm 0 0;margin:0 0 4mm}
.ed-a [data-archetype="contents"] .body{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:9mm;align-content:start}
.ed-a [data-archetype="contents"] .body>h2,.ed-a [data-archetype="contents"] .body>.toc{grid-column:1/-1}
.ed-a .toc li{font-size:11.5pt;margin:0 0 2.6mm;font-family:{{font_heading}}}
.ed-a .toc{margin:5mm 0 9mm}
.ed-a .src{padding:1.3mm 0}
.ed-a .colophon{font-size:7.6pt}
"""

CSS_B = """
/* ===== candidato B · institucional contemporáneo (simétrico, banda de encabezado, estructura analítica) ===== */
.ed-b .body{top:26mm;font-size:9.2pt;line-height:1.42}
.ed-b .run{top:10mm;border-bottom:{{rule_w}} solid {{primary}};font-size:7.6pt;letter-spacing:.02em}
.ed-b .foot{font-size:7.6pt}
.ed-b .cover{padding:0}
.ed-b .cv-logo{position:absolute;left:20mm;top:12mm}
.ed-b .cv-band{position:absolute;left:0;right:0;top:50mm;height:74mm;background:{{table_head}};color:{{on_table_head}};
  padding:0 20mm;display:flex;flex-direction:column;justify-content:center}
.ed-b .cover h1{font-size:28pt;line-height:1.14;margin:0 0 4mm;color:{{on_table_head}};font-weight:700}
.ed-b .cover .org{font-size:11pt;margin:0;color:{{on_table_head}}}
.ed-b .cv-tags{position:absolute;left:20mm;right:20mm;top:134mm}
.ed-b .cv-meta{position:absolute;left:20mm;right:20mm;bottom:24mm}
.ed-b .cv-meta dl{display:grid;grid-template-columns:36mm minmax(0,1fr);gap:0;margin:0;font-size:9.4pt;border-top:{{rule_w}} solid {{primary}}}
.ed-b .cv-meta dt,.ed-b .cv-meta dd{padding:2.1mm 0;border-bottom:.5pt solid {{rule}};margin:0}
.ed-b .cv-meta dt{color:{{muted}};padding-right:4mm}
.ed-b h2{font-size:16pt;line-height:1.2;border:0;padding:0;margin:0;font-weight:700}
.ed-b h3{margin:2.6mm 0 1.2mm}
.ed-b .sec{display:block;margin:0 0 5.6mm}
.ed-b .sh{display:flex;align-items:baseline;gap:3.2mm;border-bottom:{{rule_w}} solid {{primary}};padding:0 0 1.5mm;margin:0 0 3mm}
.ed-b .sh .num{font-family:{{font_body}};font-weight:700;font-size:9.5pt;letter-spacing:.06em;color:{{primary_text}}}
.ed-b .sec.open .sh{background:{{surface}};border-bottom:0;border-top:3.2pt solid {{primary}};padding:3mm 4mm 2.6mm;margin:0 0 3.4mm}
.ed-b .sec.open .sh .num{font-size:20pt;letter-spacing:0;font-weight:400;font-family:{{font_heading}}}
.ed-b .sec.open h2{font-size:17.5pt}
.ed-b .sh+.finding p:first-child{font-size:10.6pt;line-height:1.4}
.ed-b .finding{margin:0 0 2.4mm}
.ed-b .finding p{margin:0 0 .8mm}
.ed-b .callout{border-left-width:3pt;padding:1.6mm 3.4mm;margin:0 0 2.8mm}
.ed-b .callout .kind{font-size:8pt;letter-spacing:.04em;text-transform:uppercase}
.ed-b .reco{border-width:1.4pt;padding:2.2mm 3.6mm;margin:0 0 2.8mm}
.ed-b .cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2.6mm;margin:0 0 3mm}
.ed-b .cards.k1{grid-template-columns:minmax(0,50%)}
.ed-b .cards.k2{grid-template-columns:repeat(2,minmax(0,1fr))}
.ed-b .cards.k3{grid-template-columns:repeat(3,minmax(0,1fr))}
.ed-b .card{padding:2.2mm 2.6mm 2mm;border-top-width:2.4pt}
.ed-b .card:not(.dis){border-top-color:{{primary}}}
.ed-b .card .lbl{font-size:8pt;min-height:0;margin:0 0 1.4mm;letter-spacing:.01em}
.ed-b .card .val{font-family:{{font_heading}};font-size:min(22pt,calc(160cqw / var(--n,6)));line-height:1.1;font-weight:700}
.ed-b .card .val.na{font-size:11pt}
.ed-b .card .val.na,.ed-b [data-archetype="key-indicators"] .card .val.na{font-size:12.5pt;line-height:1.2}
.ed-b [data-archetype="key-indicators"] .card .val{font-size:min(27pt,calc(168cqw / var(--n,6)))}
.ed-b table{font-size:8.1pt;margin:0 0 3mm}
.ed-b th{font-size:7.8pt;padding:1.1mm 2mm}
.ed-b td{padding:.9mm 2mm}
.ed-b tbody tr:nth-child(even) td{background:{{surface}}}
.ed-b tr.total td{background:{{surface_2}}}
.ed-b .fig{margin:0 0 4mm}
.ed-b .fig figcaption{font-size:9.6pt;margin:0 0 1.6mm}
.ed-b .panel{padding:2.4mm 3.4mm;margin:0 0 3.4mm}
.ed-b [data-archetype="contents"] .body{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:7mm;align-content:start}
.ed-b [data-archetype="contents"] .body>h2,.ed-b [data-archetype="contents"] .body>.toc{grid-column:1/-1}
.ed-b h2{margin:0}
.ed-b .toc{margin:4mm 0 7mm}
.ed-b .toc li{font-size:10.4pt;padding:0 0 1.6mm;border-bottom:.5pt solid {{rule_soft}};margin:0 0 1.6mm}
.ed-b .colophon{font-size:7.6pt}
"""


CSS_C = """
/* ===== candidato C · editorial refinado: base B (estabilidad) + elementos de A (numeral, serif en cifras, filete de apertura) ===== */
.ed-c .body{top:26mm;font-size:9.2pt;line-height:1.44}
.ed-c .run{top:10mm;border-bottom:{{rule_w}} solid {{primary}};font-size:7.6pt;letter-spacing:.02em}
.ed-c .foot{font-size:7.6pt}
.ed-c .cover{padding:0}
.ed-c .cv-logo{position:absolute;left:20mm;top:12mm}
.ed-c .cv-band{position:absolute;left:0;right:0;top:46mm;height:82mm;background:{{table_head}};color:{{on_table_head}};
  padding:0 20mm;display:flex;flex-direction:column;justify-content:center}
.ed-c .cv-band .acc{width:22mm;height:3.4pt;background:{{on_table_head}};margin:0 0 7mm}
.ed-c .cover h1{font-family:{{font_heading}};font-size:29pt;line-height:1.1;margin:0 0 4.5mm;color:{{on_table_head}};font-weight:600;letter-spacing:-.01em}
.ed-c .cover .org{font-size:11pt;margin:0;color:{{on_table_head}}}
.ed-c .cv-tags{position:absolute;left:20mm;right:20mm;top:138mm}
.ed-c .cv-meta{position:absolute;left:20mm;right:20mm;bottom:24mm}
.ed-c .cv-meta dl{display:grid;grid-template-columns:36mm minmax(0,1fr);gap:0;margin:0;font-size:9.4pt;border-top:{{rule_w}} solid {{primary}}}
.ed-c .cv-meta dt,.ed-c .cv-meta dd{padding:2.1mm 0;border-bottom:.5pt solid {{rule}};margin:0}
.ed-c .cv-meta dt{color:{{muted}};padding-right:4mm}
.ed-c h2{font-size:16pt;line-height:1.2;border:0;padding:0;margin:0;font-weight:600;letter-spacing:-.005em}
.ed-c h3{margin:2.6mm 0 1.2mm}
.ed-c .sec{display:block;margin:0 0 5.6mm}
.ed-c .sh{display:flex;align-items:baseline;gap:3.2mm;border-bottom:.75pt solid {{rule}};padding:0 0 1.5mm;margin:0 0 3mm}
.ed-c .sh .num{font-weight:700;font-size:9.5pt;letter-spacing:.06em;color:{{primary_text}}}
.ed-c .sec.open{margin-top:2.5mm}
.ed-c .sec.open .sh{border-top:{{rule_w}} solid {{primary}};border-bottom:.75pt solid {{rule}};padding:3mm 0 2mm;margin:0 0 3.6mm}
.ed-c .sec.open .sh .num{font-family:{{font_heading}};font-weight:300;font-size:30pt;line-height:.9;letter-spacing:-.02em;color:{{acc}}}
.ed-c .sec.open h2{font-size:18pt}
.ed-c .cont-flag{font-size:7.4pt;letter-spacing:.07em;text-transform:uppercase;color:{{muted}};border-bottom:.5pt solid {{rule_soft}};margin:0 0 2.6mm;padding:0 0 1mm}
.ed-c .sh+.finding p:first-child{font-size:10.8pt;line-height:1.4}
.ed-c .finding{margin:0 0 2.4mm}
.ed-c .finding p{margin:0 0 .8mm}
.ed-c .callout{border-left-width:3pt;padding:1.6mm 3.4mm;margin:0 0 2.8mm}
.ed-c .callout .kind{font-size:8pt;letter-spacing:.04em;text-transform:uppercase}
.ed-c .reco{border:0;border-left:3.4pt solid {{primary}};background:{{surface}};padding:2.2mm 3.6mm;margin:0 0 2.8mm}
.ed-c .cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2.6mm;margin:0 0 3mm}
.ed-c .cards.k1{grid-template-columns:minmax(0,55%)}
.ed-c .cards.k2{grid-template-columns:repeat(2,minmax(0,1fr))}
.ed-c .cards.k3{grid-template-columns:repeat(3,minmax(0,1fr))}
.ed-c .card{padding:2.2mm 2.6mm 2mm;border-top-width:2pt;background:{{surface}}}
.ed-c .card:not(.dis){border-top-color:{{primary}}}
.ed-c .card .lbl{font-size:8pt;font-weight:600;min-height:0;margin:0 0 1.2mm;color:{{ink_2}};letter-spacing:.01em}
.ed-c .card .val{font-family:{{font_heading}};font-size:min(27pt,calc(168cqw / var(--n,6)));line-height:1.06;font-weight:400;color:{{heading}}}
.ed-c .card .val .vn{white-space:nowrap}
.ed-c .card .val .vu{display:block;font-family:{{font_body}};font-size:8.4pt;font-weight:600;line-height:1.25;margin-top:.5mm;color:{{ink_2}};letter-spacing:0}
.ed-c .card .val.na,.ed-c [data-archetype="key-indicators"] .card .val.na{font-size:12.5pt;line-height:1.2;font-weight:700}
.ed-c [data-archetype="key-indicators"] .card .val{font-size:min(32pt,calc(176cqw / var(--n,6)))}
.ed-c .card .det .sub{font-size:7.4pt;line-height:1.3;margin-top:.5mm}
.ed-c .card .det .sub.base{color:{{muted}}}
.ed-c table{font-size:8.1pt;margin:0 0 3mm}
.ed-c th{font-size:7.8pt;padding:1.1mm 2.2mm 1.1mm 2mm}
.ed-c td{padding:.9mm 2.2mm .9mm 2mm}
.ed-c td.num,.ed-c th.num{white-space:nowrap}
.ed-c tr{break-inside:avoid}
.ed-c tbody tr:nth-child(even) td{background:{{surface}}}
.ed-c tr.total td{background:{{surface_2}};font-weight:700;border-top:1.2pt solid {{heading}}}
.ed-c .fig{margin:0 0 4mm}
.ed-c .fig figcaption{font-size:9.8pt;font-weight:600;margin:0 0 1.6mm}
.ed-c .panel{padding:2.4mm 3.4mm;margin:0 0 3.4mm}
.ed-c [data-archetype="contents"] .body{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:7mm;align-content:start}
.ed-c [data-archetype="contents"] .body>h2,.ed-c [data-archetype="contents"] .body>.toc{grid-column:1/-1}
.ed-c .toc{margin:4mm 0 7mm}
.ed-c .toc li{font-size:10.4pt;padding:0 0 1.6mm;border-bottom:.5pt solid {{rule_soft}};margin:0 0 1.6mm}
.ed-c .colophon{font-size:7.6pt}
/* densidad editorial: columnas de indicadores, relleno, tamaño de gráficos y columnas de listas, no solo la letra */
.ed-c.d-low .body{font-size:9.8pt;line-height:1.54}
.ed-c.d-low .cards,.ed-c.d-low .cards.k3,.ed-c.d-low .cards.k4{grid-template-columns:repeat(2,minmax(0,1fr));gap:3.4mm}
.ed-c.d-low .card{padding:3mm 3.4mm 2.6mm}
.ed-c.d-low .card .val{font-size:min(30pt,calc(190cqw / var(--n,6)))}
.ed-c.d-low .card .val.na{font-size:13.5pt}
.ed-c.d-low td{padding:1.15mm 2.2mm 1.15mm 2mm}
.ed-c.d-low .sec{margin-bottom:7.6mm}
.ed-c.d-low .sh+.finding p:first-child{font-size:11.6pt}
.ed-c.d-high .body{font-size:8.5pt;line-height:1.36}
.ed-c.d-high .cards{gap:2mm}
.ed-c.d-high .card{padding:1.8mm 2.2mm 1.6mm}
.ed-c.d-high .card .det .sub{font-size:7.2pt}
.ed-c.d-high table{font-size:7.8pt}
.ed-c.d-high td{padding:.55mm 2mm}
.ed-c.d-high th{padding:.8mm 2mm}
.ed-c.d-high .fig svg{width:86%}
.ed-c.d-high .sec{margin-bottom:4.4mm}
.ed-c.d-high .sec[data-role="methodology"] ul{column-count:2;column-gap:7mm}
.ed-c.d-high .sec[data-role="methodology"] li{break-inside:avoid}
.ed-c table[data-table-part="cont"] caption{color:{{muted}}}
.ed-c .bm-m{font-size:9pt;margin:0 0 3mm;color:{{muted}}}
.ed-c .bm-cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2.4mm;margin:0 0 4mm}
.ed-c .bm-card{background:#f6f8fa;border-top:2pt solid {{acc}};padding:2.4mm 2.6mm;min-width:0;break-inside:avoid}
.ed-c .bm-card.bm-ent{border-top-color:{{heading}};background:#eef2f6}
.ed-c .bm-card.bm-prop{border-top-style:dashed}
.ed-c .bm-card.bm-na{border-top-color:#9aa5b1;color:{{muted}}}
.ed-c .bm-ct{font-size:7.4pt;letter-spacing:.04em;text-transform:uppercase;color:{{muted}};margin:0 0 1.2mm;min-height:7mm}
.ed-c .bm-cn{font-size:9.4pt;font-weight:700;line-height:1.2;min-height:9.6mm}
.ed-c .bm-cv{font-family:{{font_heading}};font-size:17pt;line-height:1.1;margin:1.2mm 0 1.2mm;color:{{heading}}}
.ed-c .bm-card .sub{font-size:7.6pt;line-height:1.3;color:{{muted}}}
.ed-c .bm-tag{font-size:7.2pt;font-weight:700;margin-top:1.2mm;color:{{heading}}}
.ed-c .bm-t{margin:0 0 3mm}
.ed-c .bm-t tr.bm-ent-row td{font-weight:700;background:#eef2f6}
.ed-c .bm-t tr.bm-ex td{color:{{muted}}}
.ed-c .bm-n{font-size:7.6pt;line-height:1.35}
/* fotografía (PH-01, opt-in): a sangre en portada/contraportada con panel de protección; columna lateral; banda panorámica */
.ed-c .ph{display:block;object-fit:cover}
.ed-c .page.has-photo{background:#0b1f33;color:#fff}
.ed-c .ph-full{position:absolute;left:0;top:0;width:100%;height:100%}
.ed-c .cv-ov{position:absolute;left:0;right:0;bottom:0;top:96mm;background:linear-gradient(to bottom,rgba(8,24,44,0) 0,rgba(8,24,44,.82) 26mm,rgba(8,24,44,.82) 100%)}
.ed-c .has-photo .cv-logo{background:#fff;padding:2.4mm 3mm;left:20mm;top:12mm}
.ed-c .cv-ph{position:absolute;left:20mm;right:20mm;top:128mm;bottom:20mm;display:flex;flex-direction:column;justify-content:flex-end;color:#fff}
.ed-c .cv-ph .acc{width:22mm;height:3.4pt;background:#fff;margin:0 0 6mm}
.ed-c .cv-ph h1{font-family:{{font_heading}};font-size:28pt;line-height:1.1;margin:0 0 3.5mm;color:#fff;font-weight:600}
.ed-c .cv-ph .org{font-size:11pt;margin:0 0 6mm;color:#fff}
.ed-c .cv-ph .cv-tags{position:static;margin:0 0 7mm}
.ed-c .cv-ph .tag{background:#fff;border-color:#fff;color:#12263a}
.ed-c .cv-ph .tag.na{background:#fff;border-color:#fff;color:#8c1d1d}
.ed-c .cv-ph .cv-meta{position:static}
.ed-c .cv-ph .cv-meta dl{border-top:1pt solid #fff;font-size:9pt}
.ed-c .cv-ph .cv-meta dt{color:#dbe4ec}
.ed-c .cv-ph .cv-meta dt,.ed-c .cv-ph .cv-meta dd{border-bottom:.5pt solid rgba(255,255,255,.55);padding:1.6mm 0;color:#fff}
.ed-c .cv-ph .cv-meta dt{color:#dbe4ec}
.ed-c .backcover .cv-ov{top:120mm}
.ed-c .backcover .cv-ph{top:150mm;bottom:28mm}
.ed-c .backcover .foot{color:#dbe4ec;border-top-color:rgba(255,255,255,.6)}
.ed-c .ph-side{position:absolute;top:0;right:0;width:60mm;height:100%}
.ed-c .ph-side .ph{width:100%;height:100%}
.ed-c .has-side .run,.ed-c .has-side .foot,.ed-c .has-side .body{right:66mm}
.ed-c .has-side .cards,.ed-c .has-side .cards.k3,.ed-c .has-side .cards.k4{grid-template-columns:repeat(2,minmax(0,1fr))}
.ed-c .phband{margin:0 0 5mm}
.ed-c .phband .ph{width:100%;height:var(--h)}
.ed-c .cover .cv-band{top:43mm;height:87mm}
.ed-c .cover .cv-band .acc{width:14mm;height:2pt}
.ed-c .cover .cv-tags .tag{background:#fff;color:#142d40;border:1px solid currentColor;padding:1mm 2mm}
.ed-c .cover .cv-tags .tag.na{color:#891e30}
.ed-c .card .lbl{letter-spacing:.025em;font-size:8.5pt}
.ed-c .card .val{font-weight:600;letter-spacing:-.025em}
.ed-c .card .val .vu{font-size:9pt;letter-spacing:.015em}
.ed-c .card .sub,.ed-c .card .det,.ed-c .foot,.ed-c .run,.ed-c .bm-tag,.ed-c .bm-ct,.ed-c .phband figcaption{font-size:8pt}
.ed-c .card .det{padding-top:1mm;border-top:.5pt solid {{rule}}}
.ed-c .bm-cards:has(> :nth-child(3):last-child){grid-template-columns:repeat(3,minmax(0,1fr))}
.ed-c.d-high .cards{gap:2mm;margin-bottom:2mm}
.ed-c.d-high .card{padding:1.7mm 2mm}
.ed-c.d-high tbody td{padding-top:1mm;padding-bottom:1mm}
.ed-c .phband figcaption{font-size:7.4pt;line-height:1.3;color:{{muted}};margin:1.2mm 0 0}
"""


CSS_ADAPTIVE = """
/* ===== CER-MACRO-04 [EXPERIMENTAL]: banda de cifras, fuentes en dos columnas, pisos de lectura y variantes ===== */
.ed-ad .cards.band{gap:2.2mm;margin:0 0 2.6mm}
.ed-ad .cards.band .card{padding:1.6mm 2mm 1.4mm;background:transparent;border-top-width:1.2pt}
.ed-ad .cards.band .card .val{font-size:min(19pt,calc(140cqw / var(--n,6)))}
.ed-ad .sec[data-role="sources_annexes"]:has(.src~.src~.src~.src){column-count:2;column-gap:7mm}
.ed-ad .sec[data-role="sources_annexes"]>.sh,.ed-ad .sec[data-role="sources_annexes"]>.cont-flag,
.ed-ad .sec[data-role="sources_annexes"]>table,.ed-ad .sec[data-role="sources_annexes"]>figure{column-span:all}
.ed-ad .sec[data-role="sources_annexes"] .src{break-inside:avoid}
.ed-ad.d-high .body{font-size:8.8pt;line-height:1.36}
.ed-ad.d-high table{font-size:8.1pt}
.ed-ad.d-high .card .det .sub{font-size:7.6pt}
.ed-ad.d-high .fig svg{width:93%}
.ed-ad.pt8 .badge,.ed-ad.pt8 .meta,.ed-ad.pt8 .lims,.ed-ad.pt8 .dnote,.ed-ad.pt8 .fnote,.ed-ad.pt8 .fig .fnote,.ed-ad.pt8 .fig .fkey,
.ed-ad.pt8 .run,.ed-ad.pt8 .foot,.ed-ad.pt8 .colophon,.ed-ad.pt8 .cont-flag,.ed-ad.pt8 .card .det .sub,.ed-ad.pt8 .card .det .sub .badge,
.ed-ad.pt8 .card .sub,.ed-ad.pt8 .card .lbl,.ed-ad.pt8 th,.ed-ad.pt8 td,.ed-ad.pt8 caption,.ed-ad.pt8 .bm-ct,.ed-ad.pt8 .bm-card .sub,
.ed-ad.pt8 .bm-tag,.ed-ad.pt8 .bm-n,.ed-ad.pt8 .phband figcaption{font-size:8pt}
.ed-ad.pt8 .fig svg{width:100%}
.ed-ad.pt8 .fig svg text{font-size:11px}
.ed-ad.cv-dark .cover{background:{{table_head}};color:{{on_table_head}}}
.ed-ad.cv-dark .cover .cv-logo{background:#fff;padding:2.4mm 3mm}
.ed-ad.cv-dark .cover .cv-logo.on-dark{background:transparent;padding:0}
.ed-ad.cv-dark .cover .cv-band{background:transparent;color:{{on_table_head}};border-top:.75pt solid;border-bottom:.75pt solid}
.ed-ad.cv-dark .cover .cv-band h1,.ed-ad.cv-dark .cover .cv-band .org{color:{{on_table_head}}}
.ed-ad.cv-dark .cover .cv-band .acc{background:{{on_table_head}}}
.ed-ad.cv-dark .cover .cv-meta dl{border-top-color:currentColor}
.ed-ad.cv-dark .cover .cv-meta dt{color:{{on_table_head}};border-bottom-color:currentColor}
.ed-ad.cv-dark .cover .cv-meta dd{color:{{on_table_head}};border-bottom-color:currentColor}
"""


def _tokens(lh):
    ident = lh._ID
    tokens = dict(ident.tokens if ident is not None else idn.DEFAULT_TOKENS)
    if ident is not None:
        tokens["font_body"], tokens["font_heading"] = ident.font_stack("body"), ident.font_stack("heading")
    else:
        tokens["font_body"] = ",".join(['"Noto Sans"', '"DejaVu Sans"', "sans-serif"])
        tokens["font_heading"] = ",".join(['"Noto Serif"', '"DejaVu Serif"', "serif"])
    treatment = ident.treatment if ident is not None else "restrained"
    # Acento: solo si el perfil lo suministró explícito (ID-01-D02) o el tratamiento lo usa y su contraste ya se verificó.
    use_accent = ident is not None and (ident.accent_in_use() or treatment != "restrained")
    tokens["acc"] = tokens["accent"] if use_accent else tokens["primary"]
    tokens["rule_w"] = {"restrained": "1.2pt", "expressive": "1.6pt", "structural": "2.4pt"}[treatment]
    return tokens


def _logo_rule(lh, left_mm, top_mm):
    ident = lh._ID
    if ident is None or not ident.logo:
        return ""
    w, h = ident.logo["display_mm"]
    return f".ed .cover .logo{{width:{w:.2f}mm;height:{h:.2f}mm}}\n"


def editorial_css(lh, style) -> str:
    tokens = _tokens(lh)
    css = (_COMMON + {"candidate-a": CSS_A, "candidate-b": CSS_B, "candidate-c": CSS_C}[style.get("family", style["key"])]
           + (CSS_ADAPTIVE if style.get("adaptive") else "") + _logo_rule(lh, 0, 0))
    return _TOKEN_RE.sub(lambda m: tokens[m.group(1)], css)


# ----------------------------------------------------------------------------------------------- páginas
def _cover(lh, sem, style, photos=None, pl=None):
    rep = sem["report"]
    esc, L = lh.esc, lh.LABELS
    tags = []
    if rep.get("synthetic"):
        tags.append(f'<span class="tag">{esc(L["badge_synthetic"])}</span>')
    if lh._approved(sem):
        tags.append(f'<span class="tag">{esc(L["badge_approval_recorded"])}</span>')
    else:
        tags.append(f'<span class="tag na">{esc(L["badge_not_approved_long"])}</span>')
    rows = []
    for key, val in ((L["cover_period"], (rep.get("period") or {}).get("label")), (L["cover_audience"], rep.get("audience")),
                     (L["cover_confidentiality"], lh.CONFIDENTIALITY.get(rep.get("confidentiality"), rep.get("confidentiality"))),
                     (L["cover_purpose"], rep.get("purpose")), (L["cover_issue_date"], lh._PRES.issue_date),
                     (L["cover_version"], lh._PRES.version)):
        if val:
            rows.append(f"<dt>{esc(key)}</dt><dd>{esc(val)}</dd>")
    logo = lh._logo_img(lh._ID)
    logo = f'<div class="cv-logo">{logo}</div>' if logo else ""
    if logo and style.get("adaptive") and (pl is None or photos is None) and (sem.get("layout_options") or {}).get("cover") == "dark" \
            and lh._ID.logo_dark is not None and lh._ID.tokens["on_table_head"].lower() in ("#fff", "#ffffff"):
        # variante declarada «para fondo oscuro»: sin recuadro blanco, solo si el fondo corporativo es realmente oscuro
        logo = (f'<div class="cv-logo on-dark"><img class="logo" alt="{esc(lh._ID.logo["alt"])}" '
                f'src="{lh._ID.logo_dark["data_uri"]}"></div>')
    if photos is not None and pl is not None:  # portada fotográfica a sangre (excepción explícita; texto sobre panel protegido)
        a = photos.assets[pl["asset"]]
        title = f'<h1>{esc(rep.get("title"))}</h1><div class="org">{esc(rep.get("organization"))}</div>'
        return (f'<section class="page cover has-photo" id="PG-01" data-page="1" data-kind="cover" data-archetype="cover" '
                f'data-archetype-mods="photo-full-bleed" data-photo="cover:full_bleed:{pl["surface_pct"]:.2f}">'
                f'{ph.image_tag(a, "ph-full", 210, 297)}<div class="cv-ov" data-ph-overlay="cover"></div>{logo}'
                f'<div class="cv-ph"><div class="acc"></div>{title}<div class="cv-tags">{"".join(tags)}</div>'
                f'<div class="cv-meta"><dl>{"".join(rows)}</dl></div></div></section>')
    title = f'<h1>{esc(rep.get("title"))}</h1><div class="org">{esc(rep.get("organization"))}</div>'
    head = f'<section class="page cover" id="PG-01" data-page="1" data-kind="cover" data-archetype="cover">'
    if style["key"] == "candidate-a":
        return (f'{head}{logo}<div class="cv-tags">{"".join(tags)}</div>'
                f'<div class="cv-main"><div class="acc"></div>{title}</div>'
                f'<div class="cv-meta"><dl>{"".join(rows)}</dl></div></section>')
    acc = '<div class="acc"></div>' if style.get("family", style["key"]) == "candidate-c" else ""
    return (f'{head}{logo}<div class="cv-band">{acc}{title}</div><div class="cv-tags">{"".join(tags)}</div>'
            f'<div class="cv-meta"><dl>{"".join(rows)}</dl></div></section>')


def _backcover(lh, sem, plan, page, photos):
    rep = sem["report"]
    esc, L = lh.esc, lh.LABELS
    pl = page["photo"]
    a = photos.assets[pl["asset"]]
    _head, foot = lh._running(sem, page["n"], len(plan["pages"]))
    tag = (f'<span class="tag">{esc(L["badge_approval_recorded"])}</span>' if lh._approved(sem)
           else f'<span class="tag na">{esc(L["badge_not_approved_long"])}</span>')
    return (f'<section class="page backcover has-photo" id="{esc(page["id"])}" data-page="{page["n"]}" data-kind="backcover" '
            f'data-archetype="photo-closing" data-photo="closing:full_bleed:{pl["surface_pct"]:.2f}">'
            f'{ph.image_tag(a, "ph-full", 210, 297)}<div class="cv-ov" data-ph-overlay="closing"></div>'
            f'<div class="cv-ph"><div class="acc"></div><h1>{esc(rep.get("title"))}</h1><div class="org">{esc(rep.get("organization"))}</div>'
            f'<div class="cv-tags">{tag}</div></div>{foot}</section>')


def _running(lh, sem, n, total, style, page_title):
    head, foot = lh._running(sem, n, total)
    if style.get("family", style["key"]) in ("candidate-b", "candidate-c") and page_title:  # continuidad de cabeceras: la sección de la página (texto del modelo)
        head = re.sub(r'(<div class="run"><span>.*?</span><span>)(.*?)(</span></div>)',
                      lambda m: m.group(1) + lh.esc(page_title) + m.group(3), head, count=1, flags=re.S)
    return head, foot


def _section_title(sec):
    for b in sec["blocks"]:
        if b["type"] == "heading":
            return (b.get("content") or {}).get("text")
    return None


def _content_page(lh, sem, plan, ctx, page, style, photos=None):
    info = plan["editorial"]["sections"]
    first = ctx.sections[page["section_ids"][0]] if page["section_ids"] else None
    head, foot = _running(lh, sem, page["n"], ctx.total_pages, style, _section_title(first) if first else None)
    parts = []
    ctx.slices = page.get("table_slices") or {}
    for sid in page["section_ids"]:
        sec, si = ctx.sections[sid], info[sid]
        inner, first_block = [], True
        for blk in sec["blocks"]:
            if blk["id"] in ctx.absorbed or blk["id"] not in page["block_ids"]:
                continue
            html = lh.RENDERERS[blk["type"]](blk, ctx)
            if first_block and blk["type"] == "heading":
                hl = max([5] + [len(w) for w in str(_title_of(sec)).split()])  # palabra más larga: ajusta el título colgante
                html = f'<div class="sh" style="--hl:{hl}"><span class="num" data-gen="ordinal">{si["ordinal"]}</span>{html}</div>'
            first_block = False
            if style.get("adaptive") and blk.get("selected") == "band":
                html = html.replace('class="cards kpis k', 'class="cards band kpis k', 1)
            inner.append(html)
        cont = sid in (page.get("continues") or [])
        shown = [ctx.blocks[b] for b in page["block_ids"] if ctx.blocks[b] in sec["blocks"] and ctx.blocks[b]["type"] != "heading"]
        wide = " wf" if shown and shown[0]["type"] in WIDE_FIRST and not cont else ""
        cls = ("sec cont" if cont else ("sec open" if si["chapter_start"] else "sec")) + wide
        if cont and style.get("extra_archetypes"):  # marca de continuidad (texto de presentación + título del propio modelo)
            inner.insert(0, f'<div class="cont-flag">{lh.esc(LABEL_CONTINUED)} · {lh.esc(_title_of(sec))}</div>')
        ident = "" if cont else f' id="{lh.esc(sid)}"'  # una sección partida no repite su `id`
        parts.append(f'<div class="{cls}"{ident} data-section-id="{lh.esc(sid)}" '
                     f'data-role="{lh.esc(sec.get("role") or "")}" data-ordinal="{si["ordinal"]}">{"".join(inner)}</div>')
    colophon = (f'<p class="colophon">{lh.esc(lh.LABELS["colophon"] if lh._audit() else lh.LABELS["colophon_reader"])}</p>'
                if page.get("colophon") else "")
    mods = " ".join(page.get("archetype_mods") or [])
    side, band, pdata = "", "", []
    for pl in (page.get("photos") or []) if photos is not None else []:
        a = photos.assets[pl["asset"]]
        pdata.append(f'{pl["slot"]}:{pl["treatment"]}:{pl["surface_pct"]:.2f}')
        if pl["treatment"] == "side_column":
            side = f'<div class="ph-side" data-ph-box="summary">{ph.image_tag(a, "side", 60, 297)}</div>'
        else:
            h = ph.BAND_HEIGHT_MM[pl["page_type"]]
            cap = f'<figcaption>{lh.esc(a.caption)}</figcaption>' if a.caption else ""
            band += (f'<figure class="phband" style="--h:{h:.0f}mm" data-ph-box="{pl["slot"]}">'
                     f'{ph.image_tag(a, "band", ph.BAND_W, h)}{cap}</figure>')
        mods = (mods + " photo-" + pl["treatment"].replace("_", "-")).strip()
    page_cls = "page has-side" if side else "page"
    photo_attr = f' data-photo="{lh.esc(" ".join(pdata))}"' if pdata else ""
    parts.insert(0, band) if band else None
    return (f'<section class="{page_cls}" id="{lh.esc(page["id"])}" data-page="{page["n"]}" data-kind="{lh.esc(page["kind"])}"{photo_attr} '
            f'data-archetype="{lh.esc(page["archetype"])}" data-archetype-mods="{lh.esc(mods)}" '
            f'data-patterns="{lh.esc(" ".join(page.get("pattern_ids") or []))}" '
            f'data-sections="{lh.esc(" ".join(page["section_ids"]))}">'
            f'{side}{head}<div class="body">{"".join(parts)}{colophon}</div>{foot}</section>')


def _option_classes(sem, style) -> str:
    """Clases de las variantes pedidas en el archivo de selección (portada oscura, piso de 8 pt). Solo estilo adaptativo."""
    if not style.get("adaptive"):
        return ""
    opts = sem.get("layout_options") or {}
    return (" cv-dark" if opts.get("cover") == "dark" else "") + (" pt8" if opts.get("min_pt") == 8 else "")


def render_document(lh, sem, plan, ctx, style, photos=None) -> str:
    """Documento HTML editorial completo (invocado por `layout_html._render_html` con un estilo `STYLES[...]`)."""
    if not isinstance(plan.get("editorial"), dict) or plan["editorial"].get("style") != style["key"]:
        raise lh.LayoutError("LAY-PLAN", "el plan no es un plan editorial de este estilo (use editorial.build_plan)")
    first_page = {}
    for p in plan["pages"]:
        for sid in p["section_ids"]:
            first_page.setdefault(sid, p["n"])
    ctx.page_of_section = first_page  # las secciones partidas se citan por su primera página
    out = []
    for page in plan["pages"]:
        if page["kind"] == "cover":
            out.append(_cover(lh, sem, style, photos, plan["pages"][0].get("photo")))
        elif page["kind"] == "backcover":
            out.append(_backcover(lh, sem, plan, page, photos))
        elif page["kind"] == "index":
            out.append(lh._index(sem, plan, ctx, page if page.get("toc_chunk") else None).replace('data-kind="index">', 'data-kind="index" data-archetype="contents">', 1))
        else:
            out.append(_content_page(lh, sem, plan, ctx, page, style, photos))
    title = sem["report"].get("title") or "Informe"
    return ("<!DOCTYPE html>\n"
            f'<html lang="es-CL" data-layout="ID-02" data-layout-version="{lh.LAYOUT_VERSION}" '
            f'data-editorial="{lh.esc(style["key"])}" data-editorial-version="{EDITORIAL_VERSION}">\n'
            f'<head><meta charset="utf-8"><title>{lh.esc(title)}</title>'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="editorial-style" content="{lh.esc(style["key"])}">'
            + (f'<meta name="photo-usage" content="{lh.esc(photos.usage)}">' if photos is not None else "") +
            f"{lh._identity_meta(lh._ID)}"
            f"<style>{lh._css()}{editorial_css(lh, style)}</style></head>\n"
            f'<body class="d-{lh.esc(plan.get("density", {}).get("level", "balanced"))} ed {style["css_class"]}{_option_classes(sem, style)}">\n'
            + "\n".join(out) + "\n</body>\n</html>\n")
