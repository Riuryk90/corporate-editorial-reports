#!/usr/bin/env python3
"""Plan de páginas del informe por preguntas: preguntas, forma gráfica y texto verificable (**[EXPERIMENTAL]**, CER-MACRO-05).

Todo lo visible sale del modelo semántico (FUNC-04) y del libro de evidencia (FUNC-03): aquí se decide **qué** mostrar y
**cómo**, nunca **cuánto** vale algo. No infiere causas, relaciones ni polaridad: «mejor» solo si los datos la declaran, y
una composición solo si el archivo la declara y la suma coincide. Solo biblioteca estándar.
"""

from __future__ import annotations

import re
from decimal import Decimal

import number_policy
import txt_intake

MAX_ENTITIES, MAX_PANELS, MAX_OVERVIEW_COLS, MAX_CHANGES = 10, 6, 6, 7

# (clave, patrón sobre la etiqueta sin acentos, pregunta, conceptos visuales, prioridad, tema). El orden decide la asignación.
THEMES = (
    ("targets", r"\bmeta\b|\bobjetivo\b", "¿Hacia dónde apunta la visión declarada?", ("vision", "futuro", "camino", "horizonte"), 18, "Visión"),
    ("commissions", r"comision", "¿Qué aportaron las comisiones?", ("intercambio", "puente", "conexion", "colaboracion"), 11, "Comisiones"),
    ("digital", r"digital|\bapp\b|en linea|online", "¿Avanzó la adopción de los canales digitales?",
     ("transformacion", "movimiento", "conexion", "futuro"), 9, "Canales digitales"),
    ("customers", r"cliente", "¿Cuántos clientes hay y cómo cambió la base?", ("comunidad", "encuentro", "crecimiento", "colaboracion"), 8, "Clientes"),
    ("satisfaction", r"\bnps\b|satisfac|reclamo", "¿Cómo evaluaron los clientes la experiencia?", ("cuidado", "compromiso", "encuentro"), 15, "Experiencia"),
    ("efficiency", r"eficiencia|costo.?ingreso|gasto.*ingreso|cost.?to.?income|gastos? (de )?(apoyo|administracion|operacion)",
     "¿Cuánto cuesta generar el ingreso?", ("disciplina", "precision", "tiempo", "ballet", "compromiso"), 3, "Eficiencia"),
    ("quality", r"morosidad|\bmora\b|vencid|deteriorad", "¿Cómo está la calidad de la cartera?",
     ("riesgo", "equilibrio", "precision", "vigilancia"), 5, "Riesgo de crédito"),
    ("time", r"tiempo|plazo (de|para)|\bsla\b|\b(dias|horas) (de|para|en)\b", "¿Cuánto tiempo toma atender a los clientes?",
     ("tiempo", "disciplina", "ballet", "compromiso"), 14, "Tiempos de atención"),
    ("provisions", r"provision|cobertura", "¿Cuánta protección hay frente al riesgo de crédito?", ("proteccion", "riesgo", "solidez"), 13, "Cobertura"),
    ("capital", r"capital|cet ?1|basilea|solvencia|\btier\b|patrimonio efectivo", "¿Qué tan sólido es el capital?",
     ("solidez", "resiliencia", "cimientos", "montana"), 6, "Capital"),
    ("profitability", r"\broe\b|\broa\b|rentabilidad|utilidad|resultado (del ejercicio|neto)|ganancia",
     "¿Qué rentabilidad dejó cada período?", ("cumbre", "crecimiento", "cosecha", "logro"), 2, "Rentabilidad"),
    ("margin", r"margen|\bnim\b", "¿Qué margen financiero se obtuvo?", ("equilibrio", "precision", "estabilidad"), 10, "Margen"),
    ("liquidity", r"liquidez|\blcr\b|\bnsfr\b", "¿Cómo cambió la posición de liquidez?", ("flujo", "agua", "estabilidad"), 12, "Liquidez"),
    ("loans", r"colocacion|cartera|credito|prestamo", "¿Cómo evolucionó la cartera de colocaciones?",
     ("expansion", "crecimiento", "camino", "desarrollo"), 4, "Colocaciones"),
    ("deposits", r"deposito|captacion", "¿Cómo cambió la captación de depósitos?", ("estabilidad", "solidez", "cimientos", "agua"), 7, "Depósitos"),
    ("network", r"sucursal|emplead|dotacion|cajero", "¿Cómo cambió la red de atención?", ("comunidad", "red", "conexion"), 16, "Red"),
    ("income", r"ingreso|venta|facturacion", "¿Creció el ingreso entre los dos períodos?",
     ("crecimiento", "expansion", "ascenso", "desafio"), 1, "Ingresos"),
)
# Si hay más preguntas que páginas, temas afines comparten página (solo si todo lo de ambos cabe en la figura).
MERGES = (
    ("quality", "provisions", "¿Cómo está la cartera y cuánto está protegida?", "Riesgo y cobertura"),
    ("income", "commissions", "¿Creció el ingreso y qué aportaron las comisiones?", "Ingresos y comisiones"),
    ("efficiency", "time", "¿Cuánto cuesta generar el ingreso y cuánto se tarda en atender?", "Eficiencia y tiempos"),
    ("customers", "digital", "¿Cómo cambió la base de clientes y su uso digital?", "Clientes y canales"),
    ("loans", "deposits", "¿Cómo evolucionaron las colocaciones y los depósitos?", "Cartera y depósitos"),
    ("profitability", "margin", "¿Qué rentabilidad y margen dejó cada período?", "Rentabilidad y margen"),
    ("capital", "liquidity", "¿Qué tan sólidos son el capital y la liquidez?", "Capital y liquidez"),
)
OVERVIEW_CONCEPTS = ("competencia", "desafio", "deporte", "vision")
CHANGES_CONCEPTS = ("movimiento", "transformacion", "cambio", "camino")
LAYOUTS = ("ranking", "dumbbell", "duo", "matrix", "diverging", "hero", "multiples", "table", "bridge", "conclusions", "method")
ORDINAL = lambda n: f"{n}.º"


class QuestionError(ValueError):
    pass


class Figures:
    """Formatea todas las cifras y recuerda cada cadena emitida (para la revisión: ninguna cifra sin origen)."""

    def __init__(self, observations):
        self.decimals, self.emitted = {}, []
        for o in observations:
            places = max(0, -o["value"].as_tuple().exponent)
            key = (txt_intake.plain(o["indicator"]), o["unit"])
            self.decimals[key] = min(4, max(self.decimals.get(key, 0), places))

    def dec(self, indicator, unit) -> int:
        return self.decimals.get((txt_intake.plain(indicator), unit), 1)

    def _keep(self, text):
        self.emitted.append(text)
        return text

    def amount(self, value: Decimal, indicator, unit) -> str:
        return self._keep(number_policy.present_quantity(format(value, "f"), unit, self.dec(indicator, unit)))

    def value(self, o) -> str:
        return self.amount(o["value"], o["indicator"], o["unit"])

    def delta(self, value: Decimal, indicator, unit) -> str:
        return self._keep(number_policy.present_quantity(format(value, "f"), "pp" if unit == "%" else unit,
                                                         self.dec(indicator, unit), variation=True))

    def pct(self, value: Decimal) -> str:
        places = 2 if value != 0 and abs(value) < Decimal("0.05") else 1
        return self._keep(number_policy.present_quantity(format(value, "f"), "%", places, variation=True))


def lower_first(text: str) -> str:
    """Minúscula inicial salvo siglas (ROE, CET1)."""
    return text[0].lower() + text[1:] if len(text) > 1 and text[1].islower() else text


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


# ------------------------------------------------------------------------------------------------ datos comparables
def comparable(intake: dict, links: dict, semantic: dict) -> dict:
    """{indicador: {entidad: fila}}. Valores y cambios son los del modelo semántico; lo controvertido no se compara."""
    old, new = (p[2] for p in intake["periods"])
    model = {m["id"]: m for m in semantic.get("indicators") or []}
    ids = intake["ids"]
    table = {}
    for (entity, indicator), ops in links.items():
        row = {"delta": None, "pct": None, "trace": [], "ids": {}, "gap": None}
        for side, period in (("old", old), ("new", new)):
            did = ids.get((entity, indicator, period))
            item = model.get(did) or {}
            if item.get("value") is None:
                break
            source = intake["by_id"][did]
            row[side] = dict(source, value=Decimal(item["value"]), status=item.get("traceability_status"))
            row["ids"][side] = did
        else:
            for op, vid in ops.items():
                got = model.get(vid) or {}
                if got.get("value") is None and got.get("computed") is None:
                    continue
                key = "pct" if op == "pct_change" else "delta"
                row[key] = Decimal(got["computed"] if got.get("computed") is not None else got["value"])
                row["trace"].append(vid)
                row["ids"][key] = vid
            if row["delta"] is not None:
                table.setdefault(indicator, {})[entity] = row
    focus = intake["focus"]
    for indicator, rows in table.items():      # nunca se ordenan ni se restan cifras de unidades distintas entre entidades
        units = [r["new"]["unit"] for r in rows.values()]
        if len(set(units)) > 1:
            keep = rows[focus]["new"]["unit"] if focus in rows else max(units, key=units.count)
            table[indicator] = {e: r for e, r in rows.items() if r["new"]["unit"] == keep}
    return table


def theme_of(indicator: str):
    label = txt_intake.plain(indicator)
    return next((t for t in THEMES if re.search(t[1], label)), None)


def polarity_of(rows: dict):
    found = {r[side]["polarity"] for r in rows.values() for side in ("old", "new")} - {None}
    return found.pop() if len(found) == 1 else None


def ranking(rows: dict, polarity) -> list:
    return sorted(rows.items(), key=lambda kv: (kv[1]["new"]["value"], kv[0]), reverse=polarity != "lower")


def focus_of(intake: dict):
    return intake["focus"] or (intake["entities"][0] if len(intake["entities"]) == 1 else None)


def verified_totals(intake: dict, table: dict, signed: bool = False) -> list:
    """Composiciones declaradas cuya suma coincide en ambos períodos para la entidad propia. Con `signed`, también las
    que restan cuentas (`signs`); la ruta automática y las participaciones solo usan las sumas."""
    focus = focus_of(intake)
    found = {}
    for t in intake.get("totals") or []:
        if t["entity"] == focus and t.get("derivation"):
            found.setdefault(t["total"], []).append(t)
    old, new = (p[2] for p in intake["periods"])
    out = []
    for total, records in found.items():
        by_period = {r["period"]: r for r in records}
        names = [total] + records[0]["parts"]
        if set(by_period) >= {old, new} and all(focus in table.get(n, {}) for n in names) \
                and (signed or not records[0].get("signs")):
            out.append({"total": total, "parts": records[0]["parts"],
                        "signs": records[0].get("signs") or [1] * len(records[0]["parts"]),
                        "derivations": [by_period[old]["derivation"],
                                                                                   by_period[new]["derivation"]]})
    return out


# ------------------------------------------------------------------------------------------------ selección de preguntas
def _page(key, question, indicators, concepts, priority, topic, kind):
    return {"key": key, "question": question, "indicators": list(indicators), "concepts": list(concepts), "priority": priority,
            "topic": topic, "kind": kind, "layout": None, "headline": None, "photo": None}


def _custom(brief: dict, table: dict, competitive: bool) -> list:
    custom = []
    for i, q in enumerate(brief.get("questions") or [], 1):
        if not isinstance(q, dict) or not isinstance(q.get("text"), str) or not isinstance(q.get("indicators", []), list):
            raise QuestionError("cada pregunta propia necesita `text` e `indicators`")
        layout = q.get("layout")
        if layout is not None and layout not in LAYOUTS:
            raise QuestionError(f"composición desconocida «{layout}»; admitidas: {', '.join(LAYOUTS)}")
        indicators = q.get("indicators") or []
        absent = [n for n in indicators if n not in table]
        if absent or (not indicators and layout not in ("conclusions", "method", "matrix", "diverging")):
            raise QuestionError(f"la pregunta «{q['text']}» pide indicadores sin datos en ambos períodos: "
                                f"{', '.join(map(str, absent)) or 'ninguno indicado'}")
        theme = theme_of(indicators[0]) if indicators else None
        kind = {"matrix": "overview", "diverging": "changes", "conclusions": "conclusions", "method": "method",
                "bridge": "composition"}.get(layout, "compare" if competitive else "panels")
        if kind in ("overview", "changes") and not indicators:
            indicators = list(table)[:MAX_OVERVIEW_COLS] if kind == "overview" else list(table)
        page = _page(f"custom:{i}", q["text"], indicators, q.get("concepts") or (theme[3] if theme else CHANGES_CONCEPTS),
                     -1 + i / 100, q.get("topic") or (theme[5] if theme else {"conclusions": "Conclusiones",
                                                                              "method": "Método"}.get(kind, "Análisis")), kind)
        page.update(layout=layout, headline=q.get("headline"), photo=q.get("photo"), custom=True,
                    topic_given=bool(q.get("topic")))
        custom.append(page)
    return custom


def plan_questions(brief: dict, intake: dict, table: dict) -> tuple:
    """(páginas, preguntas no usadas, faltantes)."""
    wanted = brief["content_pages"]
    focus = focus_of(intake)
    competitive = intake["benchmark"] == "competitive"
    order = list(dict.fromkeys(o["indicator"] for o in intake["observations"] if o["indicator"] in table))
    custom = _custom(brief, table, competitive)
    used = {n for p in custom if p["kind"] in ("compare", "panels", "composition") for n in p["indicators"]}
    totals = [t for t in verified_totals(intake, table) if t["total"] not in used]
    in_totals = {n for t in totals for n in [t["total"]] + t["parts"]}
    pages = []
    for t in totals:
        theme = theme_of(t["total"])
        page = _page(f"composition:{t['total']}", f"¿Qué explica el cambio en {lower_first(t['total'])}?", [t["total"]] + t["parts"],
                     theme[3] if theme else CHANGES_CONCEPTS, (theme[4] if theme else 4) + 0.2,
                     theme[5] if theme else t["total"], "composition")
        pages.append(page)
    groups = {}
    for indicator in order:
        if indicator in in_totals:   # ya se explica en la página de su composición
            continue
        theme = theme_of(indicator)
        groups.setdefault(theme[0] if theme else f"other:{indicator}", []).append(indicator)
    for key, indicators in groups.items():
        theme = next((t for t in THEMES if t[0] == key), None)
        for part, start in enumerate(range(0, len(indicators), MAX_OVERVIEW_COLS)):   # ninguna página omite columnas
            pages.append(_page(f"{key}:{part}" if part else key,
                               theme[2] if theme else f"¿Cómo cambió «{indicators[0]}»?",
                               indicators[start:start + MAX_OVERVIEW_COLS], theme[3] if theme else ("cambio", "movimiento"),
                               (theme[4] if theme else 30) + part / 10, theme[5] if theme else indicators[0],
                               "compare" if competitive else "panels"))
    if competitive and len(order) >= 2:
        who = focus or "cada entidad"
        pages.append(_page("overview", f"¿Dónde se ubica {who} frente a las entidades declaradas?" if focus
                           else "¿Cómo se ordenan las entidades declaradas?", order[:MAX_OVERVIEW_COLS], OVERVIEW_CONCEPTS, 0,
                           "Posición competitiva", "overview"))
    if focus is not None and len([i for i in order if focus in table[i]]) >= 3:
        pages.append(_page("changes", "¿Qué cambió más entre los dos períodos?", order, CHANGES_CONCEPTS, 1.5,
                           "Movimiento del período", "changes"))
    kinds_taken = {p["kind"] for p in custom}
    pages = custom + [p for p in pages if p["kind"] not in kinds_taken & {"overview", "changes"}
                      and (p["kind"] in ("overview", "changes") or not set(p["indicators"]) <= used)]
    # Menos páginas que las pedidas: cada indicador adicional de un tema responde su propia pregunta (mismos datos).
    while wanted and len(pages) < wanted:
        candidates = [p for p in pages if p["kind"] in ("compare", "panels") and len(p["indicators"]) > 1 and not p.get("custom")]
        if not candidates:
            break
        source = max(candidates, key=lambda p: (len(p["indicators"]), -p["priority"]))
        indicator = source["indicators"].pop()
        pages.append(_page(f"{source['key']}:{indicator}", f"¿Cómo cambió «{indicator}»?", [indicator], source["concepts"],
                           source["priority"] + 0.01 * len(source["indicators"]), source["topic"], source["kind"]))
    capacity = 2 if competitive else MAX_PANELS
    for first, second, question, topic in MERGES:
        if not wanted or len(pages) <= wanted:
            break
        a, b = (next((p for p in pages if p["key"] == k), None) for k in (first, second))
        if a is None or b is None or len(a["indicators"]) + len(b["indicators"]) > capacity:
            continue
        a.update(question=question, topic=topic, indicators=a["indicators"] + b["indicators"], key=f"{first}+{second}",
                 concepts=list(dict.fromkeys(a["concepts"] + b["concepts"])), priority=min(a["priority"], b["priority"]))
        pages.remove(b)
    pages.sort(key=lambda p: p["priority"])
    selected, unused = (pages[:wanted], pages[wanted:]) if wanted else (pages, [])
    # las páginas que resumen otras van al final
    selected.sort(key=lambda p: p["kind"] in ("conclusions", "method"))
    missing = []
    if wanted and len(selected) < wanted:
        have = {theme_of(n)[0] for n in order if theme_of(n)}
        missing = [{"question": t[2], "needs": t[0]} for t in THEMES if t[0] not in have and t[0] != "targets"]
    return selected, unused, missing


# ------------------------------------------------------------------------------------------------ forma gráfica
def choose_layout(page: dict, intake: dict, table: dict) -> tuple:
    """(composición, motivo). Reglas por naturaleza de los datos y objetivo de la pregunta (ver CHART-SELECTION-RULES)."""
    kind, names = page["kind"], page["indicators"]
    competitive = intake["benchmark"] == "competitive"
    auto = None
    if kind == "overview":
        auto = ("matrix", "varios indicadores de varias entidades: tabla con la posición en cada uno")
    elif kind == "changes":
        auto = ("diverging", "cambios de signo distinto de una entidad: barras desde un cero común")
    elif kind == "composition":
        focus = focus_of(intake)
        total = max(abs(table[names[0]][focus][s]["value"]) for s in ("old", "new"))
        move = max(abs(table[n][focus]["delta"]) for n in names[1:])
        auto = (("bridge", "partes declaradas que suman el total: puente de contribución al cambio")
                if total and move >= total * Decimal("0.04") else
                ("table", "los cambios son muy pequeños frente al total: una tabla jerárquica los muestra sin distorsión"))
    elif kind in ("conclusions", "method"):
        auto = (kind, "página solicitada")
    else:
        first = table[names[0]]
        if competitive and len(first) > 1:
            if len(names) >= 3:
                auto = ("matrix", "tres o más indicadores entre entidades: tabla")
            elif len(names) == 2:
                auto = ("duo", "dos indicadores relacionados por tema: dos rankings en paralelo")
            elif first[next(iter(first))]["new"]["unit"] == "%":
                auto = ("dumbbell", "porcentaje entre entidades: interesa el desplazamiento en puntos entre períodos")
            else:
                auto = ("ranking", "magnitud entre entidades: ranking del período final con la marca del inicial")
        elif len(names) == 1:
            auto = ("hero", "un solo indicador de una entidad: cifra protagonista")
        elif len(names) <= MAX_PANELS:
            auto = ("multiples", "indicadores de unidades distintas de una entidad: pequeños múltiples")
        else:
            auto = ("table", "demasiados indicadores para gráficos pequeños: tabla")
    wanted = page.get("layout")
    if (wanted or auto[0]) == "matrix" and len(names) > MAX_OVERVIEW_COLS:
        raise QuestionError(f"la pregunta «{page['question']}» pide {len(names)} indicadores en una tabla; admite "
                            f"{MAX_OVERVIEW_COLS}: repártalos en dos preguntas")
    if wanted in (None, auto[0]):
        return auto
    rows = table[names[0]] if names else {}
    fits = {"ranking": len(names) == 1 and len(rows) > 1, "dumbbell": len(names) == 1 and len(rows) > 1,
            "duo": len(names) == 2 and len(rows) > 1, "hero": len(names) == 1, "matrix": competitive and bool(names),
            "multiples": 1 <= len(names) <= MAX_PANELS, "table": bool(names), "diverging": kind == "changes",
            "bridge": kind == "composition", "conclusions": kind == "conclusions", "method": kind == "method"}
    if not fits.get(wanted):
        raise QuestionError(f"la composición «{wanted}» no es adecuada para los datos de «{page['question']}»")
    return wanted, "pedida por el usuario y compatible con los datos"


# ------------------------------------------------------------------------------------------------ respuestas
def _sentence(fig: Figures, indicator: str, row: dict, subject: str = "") -> str:
    """Sin verbo que deba concordar con el nombre del indicador: «Indicador: de X a Y (cambio)»."""
    old, new = row["old"], row["new"]
    lead = f"{subject} · {indicator}" if subject else indicator
    if row["delta"] == 0:
        return f"{lead}: sin cambio, {fig.value(new)}."
    change = fig.delta(row["delta"], indicator, new["unit"])
    if row["pct"] is not None:
        change += f"; {fig.pct(row['pct'])}"
    return f"{lead}: de {fig.value(old)} a {fig.value(new)} ({change})."


def verdict(row: dict, polarity) -> str:
    if polarity is None or row["delta"] == 0:
        return ""
    better = (row["delta"] > 0) == (polarity == "higher")
    return "mejora" if better else "retroceso"


def leader_of(rows: dict, polarity):
    """Quién tiene el mejor valor. None si los datos no declaran qué es mejor: la cifra más alta no es «la mejor»."""
    return ranking(rows, polarity)[0][0] if polarity else None


def position(rows: dict, entity: str, polarity) -> tuple:
    order = [name for name, _ in ranking(rows, polarity)]
    return order.index(entity) + 1, len(order)


def gap_requests(pages: list, intake: dict, table: dict) -> list:
    """Brechas frente a quien encabeza (o al segundo, si la entidad propia encabeza): se calculan en el libro de evidencia."""
    focus = intake["focus"]
    wanted = []
    if not focus or intake["benchmark"] != "competitive":
        return wanted
    seen = set()
    for page in pages:
        if page["layout"] not in ("ranking", "dumbbell", "duo"):
            continue
        for name in page["indicators"][:2]:
            rows = table[name]
            if focus not in rows or len(rows) < 2 or name in seen:
                continue
            seen.add(name)
            order = ranking(rows, polarity_of(rows))
            other = order[1][0] if order[0][0] == focus else order[0][0]
            wanted.append({"indicator": name, "other": other, "op": "delta_pp" if rows[focus]["new"]["unit"] == "%" else "delta",
                           "inputs": [rows[other]["ids"]["new"], rows[focus]["ids"]["new"]]})
    return wanted


def narrate(page: dict, intake: dict, table: dict, fig: Figures, pages: list) -> dict:
    """{headline, answer, detail}: titular en forma nominal, respuesta trazable y lectura breve. Solo hechos calculables."""
    focus = focus_of(intake)
    old, new = (p[2] for p in intake["periods"])
    names = page["indicators"]
    kind = page["kind"]
    if kind == "overview":
        ranked = [(n, ranking(table[n], polarity_of(table[n]))) for n in names if len(table[n]) > 1]
        declared = [n for n, _ in ranked if polarity_of(table[n])]
        detail = ("«Encabezar» es el mejor valor donde los datos declaran qué es mejor "
                  f"({len(declared)} de {len(ranked)}); en el resto es la cifra más alta, sin juicio.")
        if len(declared) < len(ranked):
            detail = (f"«Encabezar» solo se usa donde los datos declaran qué es mejor ({len(declared)} de {len(ranked)}); "
                      "el resto no se puntúa.")
        compared = sum(len(rows) > 1 for rows in table.values())
        if compared > len(names):
            detail += f" La tabla recoge {len(names)} de los {compared} indicadores comparados."
        if focus and not declared:
            mine = [(n, order) for n, order in ranked if focus in dict(order)]
            tops = [n for n, order in mine if order[0][0] == focus]
            answer = (f"{focus} tiene la cifra más alta en {len(tops)} de {len(mine)} indicadores comparados en {new}; los datos "
                      "no declaran qué es mejor.")
            headline = f"Posiciones en {len(mine)} indicadores comparados"
        elif focus:
            tops = [n for n, order in ranked if polarity_of(table[n]) and order[0][0] == focus]
            mine = [(n, order) for n, order in ranked if polarity_of(table[n]) and focus in dict(order)]
            if tops:
                answer = f"{focus} encabeza {len(tops)} de {len(mine)} indicadores comparados en {new}: {', '.join(tops)}."
                headline = f"Encabeza {len(tops)} de {len(mine)} indicadores comparados"
            else:
                places = [([x for x, _ in order].index(focus) + 1, len(order), n) for n, order in mine]
                place, among, where = min(places)
                answer = (f"{focus} no encabeza ninguno de los {len(mine)} indicadores comparados en {new}; su mejor posición es "
                          f"el lugar {place} de {among} en {where}.")
                headline = f"Mejor posición: {ORDINAL(place)} de {among} en {lower_first(where)}"
        else:
            answer = "; ".join(f"{order[0][0]} encabeza {n}" if polarity_of(table[n]) else
                               f"{order[0][0]} tiene la cifra más alta de {n}" for n, order in ranked[:3]) + f" ({new})."
            headline = f"Posiciones en {len(ranked)} indicadores comparados"
            detail = "No se indicó la entidad propia: se muestran las posiciones de todas."
        return {"headline": headline, "answer": answer, "detail": detail}
    if kind == "changes":
        mine = {n: table[n][focus] for n in names if focus in table[n]}
        relative = sorted(((n, r) for n, r in mine.items() if r["pct"] is not None), key=lambda kv: -abs(kv[1]["pct"]))
        points = sorted(((n, r) for n, r in mine.items() if r["new"]["unit"] == "%"), key=lambda kv: -abs(kv[1]["delta"]))
        parts = []
        if relative:
            parts.append(f"el mayor movimiento relativo es {relative[0][0]} ({fig.pct(relative[0][1]['pct'])}"
                         + _ties(relative, "pct") + ")")
        if points:
            parts.append(f"entre los porcentajes, {points[0][0]} ({fig.delta(points[0][1]['delta'], points[0][0], '%')}"
                         + _ties(points, "delta") + ")")
        answer = f"De {old} a {new}, " + " y ".join(parts) + "." if parts else "No hay cambios calculables."
        if not parts:                       # todas las cifras parten de cero: no existe variación relativa que ordenar
            name, row = max(mine.items(), key=lambda kv: abs(kv[1]["delta"]))
            if not row["delta"]:
                return {"headline": "Sin variación entre los dos períodos", "detail": "Sin juicio sobre las cifras.",
                        "answer": f"De {old} a {new} ninguna cifra cambia y, al partir de cero, no hay variaciones relativas."}
            moved = fig.delta(row["delta"], name, row["new"]["unit"])
            return {"headline": f"Mayor movimiento en cifras: {lower_first(name)} ({moved})",
                    "answer": f"De {old} a {new}, el mayor movimiento en cifras es {name} ({moved}). Las cifras de partida "
                              "son cero: no existe variación relativa.",
                    "detail": "Cambios en magnitud, sin juicio sobre si son favorables."}
        lead = relative[0] if relative else points[0]
        headline = f"Mayor movimiento: {lower_first(lead[0])} ({fig.pct(lead[1]['pct']) if relative else fig.delta(lead[1]['delta'], lead[0], '%')})"
        return {"headline": headline, "answer": answer, "detail": "Cambios en magnitud, sin juicio sobre si son favorables."}
    if kind == "composition":
        total = table[names[0]][focus]
        unit = total["new"]["unit"]
        parts = sorted(((n, table[n][focus]) for n in names[1:]), key=lambda kv: -abs(kv[1]["delta"]))
        name, biggest = parts[0]
        if not biggest["delta"]:            # ninguna parte se movió: no hay «mayor movimiento» que nombrar
            return {"headline": f"{cap(lower_first(names[0]))}: sin cambio en el total ni en sus partes",
                    "answer": f"{_sentence(fig, names[0], total)} Ninguna de sus partes declaradas cambió.",
                    "detail": "Las partes declaradas suman exactamente el total en ambos períodos (suma recalculada)."}
        headline = (f"{cap(lower_first(names[0]))}: {fig.delta(total['delta'], names[0], unit)}; "
                    f"mayor movimiento en {lower_first(name)}")
        answer = (f"{_sentence(fig, names[0], total)} La parte que más se movió es {name} "
                  f"({fig.delta(biggest['delta'], name, unit)}).")
        return {"headline": headline, "answer": answer,
                "detail": "Las partes declaradas suman exactamente el total en ambos períodos (suma recalculada)."}
    if kind == "conclusions":
        others = [p for p in pages if p["kind"] not in ("conclusions", "method")]
        answer = "Lo principal: " + "; ".join(p["headline"] for p in others[:3]) + "."
        return {"headline": "Lo que dejan los dos períodos", "answer": answer,
                "detail": "Resumen de las páginas anteriores: no añade datos ni juicios nuevos."}
    if kind == "method":
        return {"headline": "Cómo se obtuvo cada cifra",
                "answer": "Las cifras proceden de los archivos entregados; los cambios se recalculan y se registran.", "detail": ""}
    rows = table[names[0]]
    polarity = polarity_of(rows)
    first = names[0]
    if focus and focus in rows:
        row = rows[focus]
        answer = _sentence(fig, first, row)      # sin repetir la entidad: el informe es sobre ella (portada e índice)
        extra = [_sentence(fig, n, table[n][focus]) for n in names[1:2] if focus in table[n]]
        if page["layout"] in ("duo", "multiples", "table") and extra:
            answer += " " + extra[0]
        detail = []
        word = verdict(row, polarity)
        if word:
            detail.append(f"Según la regla declarada, es {'una mejora' if word == 'mejora' else 'un retroceso'}.")
        if len(rows) > 1:
            place, among = position(rows, focus, polarity)
            detail.append(f"En {new} ocupa el lugar {place} de {among} ({'de mejor a peor' if polarity else 'de mayor a menor'}).")
            headline = (f"Primer lugar en {lower_first(first)}" if place == 1 else
                        f"Último lugar en {lower_first(first)}" if place == among else
                        f"{ORDINAL(place)} de {among} en {lower_first(first)}")
            if not polarity:          # sin «mejor» declarado, un puesto es un orden de tamaño: se dice así
                headline = f"{first}: {ORDINAL(place)} de {among} de mayor a menor"
            if page["layout"] == "duo" and focus in table[names[1]]:
                p2, n2 = position(table[names[1]], focus, polarity_of(table[names[1]]))
                both = f"{ORDINAL(place)} de {among}" if (p2, n2) == (place, among) else \
                    f"{ORDINAL(place)} y {ORDINAL(p2)} de {among}" if n2 == among else f"{ORDINAL(place)} de {among} y {ORDINAL(p2)} de {n2}"
                covered = "+" in page["key"] or page.get("topic_given") or (
                    theme_of(first) is not None and theme_of(names[1]) is not None and theme_of(first)[0] == theme_of(names[1])[0])
                headline = (f"{both} en {lower_first(page['topic'])}" if covered else
                            f"{ORDINAL(place)} de {among} en {lower_first(first)} y {ORDINAL(p2)} de {n2} en {lower_first(names[1])}")
        else:
            headline = (f"{first}: sin cambio" if row["delta"] == 0 else
                        f"{first}: {fig.delta(row['delta'], first, row['new']['unit'])} frente a {old}")
    elif len(rows) > 1:
        order = ranking(rows, polarity)
        best, last = order[0], order[-1]
        word = ("el mejor valor declarado", "el menos favorable") if polarity else ("la cifra más alta", "la más baja")
        answer = (f"En {new}, {word[0]} de {first} es de {best[0]} ({fig.value(best[1]['new'])}) y {word[1]}, de "
                  f"{last[0]} ({fig.value(last[1]['new'])}).")
        detail = [] if polarity else ["No se declaró si más es mejor."]
        headline = f"{best[0]} encabeza {lower_first(first)}" if polarity else f"{best[0]}: la cifra más alta de {lower_first(first)}"
    else:
        only = next(iter(rows))
        answer = _sentence(fig, first, rows[only], only if len(intake["entities"]) > 1 else "")
        word = verdict(rows[only], polarity)
        detail = [f"Según la regla declarada, es {'una mejora' if word == 'mejora' else 'un retroceso'}."] if word else []
        headline = f"{first}: {fig.value(rows[only]['new'])}"
    if page["layout"] == "duo" and focus and focus in rows and focus in table[names[1]]:
        lines = []                     # con dos gráficos, cada juicio y cada lugar dice de qué indicador habla
        for name in names[:2]:
            sense = polarity_of(table[name])
            notes = [w for w in (verdict(table[name][focus], sense),) if w]
            if len(table[name]) > 1:
                place, among = position(table[name], focus, sense)
                notes.append(f"lugar {place} de {among} " + ("de mejor a peor" if sense else "de mayor a menor"))
            if notes:
                lines.append(f"{name}: {', '.join(notes)}.")
        detail = [f"En {new}. " + " ".join(lines)] if lines else []
    if page["layout"] in ("multiples", "table") and len(names) > 1:
        headline = _moves_headline(page, names, table, focus, fig, old)
    return {"headline": headline, "answer": answer, "detail": " ".join(d for d in detail if d)}


def _moves_headline(page: dict, names: list, table: dict, focus, fig: Figures, old: str) -> str:
    """El titular dice qué cambió: cada indicador con su cambio (dos), o el mayor movimiento relativo (tres o más)."""
    moves = []
    for name in names:
        rows = table[name]
        row = rows[focus] if focus in rows else next(iter(rows.values()))
        unit = row["new"]["unit"]
        if row["delta"] == 0:
            moves.append((0, f"{lower_first(name)} sin cambio"))
        elif unit == "%" or row["pct"] is None:
            moves.append((0, f"{lower_first(name)} {fig.delta(row['delta'], name, unit)}"))
        else:
            moves.append((abs(row["pct"]), f"{lower_first(name)} {fig.pct(row['pct'])}"))
    if len(moves) == 2:
        text = f"{cap(moves[0][1])} y {moves[1][1]}"
        if len(text) <= 90:
            return text
    return f"{cap(lower_first(page['topic']))}: destaca {max(moves, key=lambda m: m[0])[1]}"


def _ties(ordered: list, key: str) -> str:
    """Un empate en el mayor movimiento se dice: el primero de la lista no es «el» mayor."""
    top = abs(ordered[0][1][key])
    others = sum(abs(row[key]) == top for _n, row in ordered[1:])
    return f"; igual magnitud en otros {others}" if others > 1 else "; igual magnitud en otro más" if others else ""


def shown_in(page: dict, intake: dict, table: dict) -> set:
    """Observaciones (indicador, entidad) que la figura de la página muestra realmente."""
    focus = intake["focus"] or intake["entities"][0]
    layout, names = page["layout"], page["indicators"]
    if layout == "matrix":
        return {(n, e) for n in names[:MAX_OVERVIEW_COLS] for e in intake["entities"][:MAX_ENTITIES] if e in table[n]}
    if layout == "diverging":
        return {(n, focus) for _t, items, _k in change_groups(page, intake, table) for n, _r in items}
    if layout in ("bridge", "conclusions", "method"):
        return {(n, focus) for n in names} if layout == "bridge" else set()
    if layout in ("hero", "multiples", "table"):
        out = set()
        for n in names:
            who = focus if focus in table[n] else next(iter(table[n]))
            out.add((n, who))
        return out
    return {(n, e) for n in names[:2] for e, _ in ranking(table[n], polarity_of(table[n]))[:MAX_ENTITIES]}


def change_groups(page: dict, intake: dict, table: dict) -> list:
    """(título, filas, clave) de la página de cambios: hasta MAX_CHANGES por grupo, las de mayor magnitud."""
    focus = intake["focus"] or intake["entities"][0]
    mine = [(n, table[n][focus]) for n in page["indicators"] if focus in table[n]]
    groups = (("Variación relativa", [(n, r) for n, r in mine if r["pct"] is not None], "pct"),
              ("Cambio en puntos porcentuales", [(n, r) for n, r in mine if r["new"]["unit"] == "%"], "delta"))
    return [(t, sorted(items, key=lambda kv: -abs(kv[1][key]))[:MAX_CHANGES], key) for t, items, key in groups if items]
