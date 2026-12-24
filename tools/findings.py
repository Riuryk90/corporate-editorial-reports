#!/usr/bin/env python3
"""Descubrimiento y priorización de hallazgos (**[EXPERIMENTAL]**, CER-EVOLUTION-01, E2). Solo biblioteca estándar.

Propone al redactor una lista corta y explicable **antes** de escribir. El orden sale de reglas visibles (pregunta del
usuario, cambio adverso, alertas, magnitud relativa al propio informe): no es significación estadística ni materialidad,
que nadie ha declarado. Con dos períodos hay variación, nunca tendencia; una asociación no es causa. No imprime nada en
el informe ni cambia hechos.
"""

from __future__ import annotations

import re
import statistics

import claims
import series as series_mod
import stats_core
import txt_intake
import evidence_map
import pageplan
from txt_intake import plain

VERSION = "0.1"
MIN_PEERS_OUTLIER = 5          # con menos entidades no se clasifica ninguna como atípica
OUTLIER_Z = 3.5                # referencia del método de la mediana (NIST); no es un umbral del negocio
TOP = 5
_STOP = set("de del la las los el en y o a por para con sin un una que se su sus al como mas menos cual cuales quien "
            "nuestro nuestra esta este estan vs frente entre donde".split())
_ADDITIVE = ("count", "money")          # categorías de claims.unit_kind que se pueden sumar
# Unidades que nombran una población o un volumen de actividad: sirven para preguntar si el alza se explica por el tamaño.
_VOLUME = {"estudiantes", "alumnos", "personas", "clientes", "empleados", "trabajadores", "socios", "afiliados", "visitantes",
           "pasajeros", "usuarios", "habitaciones", "envios", "pedidos", "operaciones", "transacciones"}


def _words(text: str) -> set:
    return {w.rstrip("s") for w in re.findall(r"[a-zñ0-9]{3,}", plain(text)) if w not in _STOP}


def _asked(name: str, questions: list) -> bool:
    words = _words(name)
    return any(words & _words(q) for q in questions)


def _sign(value) -> int:
    return 0 if value == 0 else 1 if value > 0 else -1


def _size(row) -> float:
    """Magnitud comparable de un cambio: variación relativa; en tasas, puntos porcentuales sobre su nivel."""
    if row["pct"] is not None:
        return abs(float(row["pct"]))
    base = abs(float(row["old"]["value"]))
    return 100 * abs(float(row["delta"])) / base if base else 0.0


def _additive(unit: str) -> bool:
    return claims.unit_kind(unit) in _ADDITIVE


def mix_reversals(intake: dict, table: dict) -> list:
    """Tasa que se mueve en un sentido en todas las entidades y en el contrario en su agregado (efecto de mezcla)."""
    out = []
    rates = [n for n, rows in table.items() if len(rows) > 1 and all(r["new"]["unit"] == "%" for r in rows.values())]
    bases = [n for n, rows in table.items() if rows and _additive(next(iter(rows.values()))["new"]["unit"])]
    for rate in rates:
        rows = table[rate]
        for num in bases:
            for den in bases:
                if num == den or not set(rows) <= set(table[num]) & set(table[den]):
                    continue
                fits = all(table[den][e][s]["value"] and abs(100 * float(table[num][e][s]["value"]) / float(
                    table[den][e][s]["value"]) - float(rows[e][s]["value"])) <= 0.6 for e in rows for s in ("old", "new"))
                if not fits:
                    continue
                ways = {_sign(r["delta"]) for r in rows.values()}
                total = {s: 100 * sum(float(table[num][e][s]["value"]) for e in rows) /
                         sum(float(table[den][e][s]["value"]) for e in rows) for s in ("old", "new")}
                whole = _sign(round(total["new"] - total["old"], 6))
                if len(ways) == 1 and whole and ways != {whole} and 0 not in ways:
                    out.append({"rate": rate, "num": num, "den": den, "old": round(total["old"], 2),
                                "new": round(total["new"], 2), "entities": list(rows),
                                "each": "bajan" if ways == {-1} else "suben", "total": "sube" if whole > 0 else "baja"})
    return out


def outliers(rows: dict) -> tuple:
    """(entidades cuyo cambio se aparta del resto, motivo si no se puede clasificar). No borra ni corrige nada."""
    if len(rows) < MIN_PEERS_OUTLIER:
        return [], f"menos de {MIN_PEERS_OUTLIER} entidades"
    moves = {e: (float(r["pct"]) if r["pct"] is not None else float(r["delta"])) for e, r in rows.items()}
    middle = statistics.median(moves.values())
    spread = statistics.median(abs(v - middle) for v in moves.values())
    if not spread:
        return [], "dispersión mediana cero"
    return [(e, round(0.6745 * (v - middle) / spread, 1)) for e, v in moves.items()
            if abs(0.6745 * (v - middle) / spread) > OUTLIER_Z], ""


def _series_findings(intake, table, mine, code, fig, add, discarded) -> None:
    """Lo que solo se ve con la serie completa: tendencia o racha, cambios inusuales, estacionalidad y contradicciones entre
    la comparación principal y el recorrido."""
    points = txt_intake.series_points(intake)
    focus = pageplan.focus_of(intake)
    steady = []                                            # tendencias sin señal adversa: se cuentan juntas, una vez
    for name, row in mine.items():
        serie = points.get((focus, name))
        if not serie or len(serie) < 3:
            continue
        try:
            data = series_mod.analyze(serie, serie[-1]["unit"])
        except stats_core.NotApplicable as exc:
            discarded.append({"indicator": name, "reason": f"serie sin analizar: {exc}"})
            continue
        polarity = pageplan.polarity_of(table[name])
        sign = 0 if not polarity else 1 if polarity == "higher" else -1
        claim = lambda what: {"op": "series", "indicator": code.get(name), "what": what}
        total, recent = _sign(data["cumulative"]["delta"]), _sign(row["delta"])
        span = f"{data['cumulative']['from']} a {data['cumulative']['to']}"
        if total and recent and total != recent:
            add("recorrido contra último cambio", [name], f"{name}: la comparación principal y el recorrido {span} van en "
                "sentido contrario", {"contradicción de lectura": 4}, claim("cumulative"),
                ["diga ambas cosas: una sola induce a error"], alert=True)
        trend = data.get("trend")
        if trend and trend["direction"] != "none":
            adverse = bool(sign) and (1 if trend["direction"] == "up" else -1) != sign
            if adverse:
                add("tendencia", [name], f"{name}: tendencia {'creciente' if trend['direction'] == 'up' else 'decreciente'} "
                    f"en {data['n']} períodos", {"persistencia": 3, "cambio adverso": 2}, claim("trend"),
                    ["una tendencia pasada no anticipa la siguiente"], alert=True)
            else:
                steady.append((name, trend["direction"], data["n"]))
        elif data.get("streak"):
            add("racha", [name], f"{name}: {data['streak']['steps']} pasos seguidos en el mismo sentido", {"persistencia": 2},
                claim("streak"), ["descriptiva: no es una prueba de tendencia"])
        if data.get("anomalies"):
            step = max(data["anomalies"], key=lambda s: abs(s["score"]))
            add("cambio inusual", [name], f"{name}: el cambio entre {step['from']} y {step['to']} "
                f"({fig.delta(step['delta'], name, serie[-1]['unit'])}) es inusual frente al resto de la serie",
                {"alerta": 4}, claim("anomaly"), ["verifique definición, fuente y método antes de interpretarlo"], alert=True)
        season = data.get("seasonality")
        if season and season["recurrent"]:
            add("estacionalidad", [name], f"{name}: patrón que se repite cada año; compare con el mismo período",
                {"evita una lectura equivocada": 2}, claim("seasonality"), ["pocos ciclos: patrón observado, no demostrado"])
    if steady:
        add("tendencias sin señal adversa", [n for n, _d, _k in steady], "Con tendencia en la serie y sin señal adversa: "
            + ", ".join(f"{n} ({'creciente' if d == 'up' else 'decreciente'})" for n, d, _k in steady), {"persistencia": 2},
            {"op": "series", "indicator": code.get(steady[0][0]), "what": "trend"},
            ["cite cada tendencia con su propia afirmación `trend`"])


def discover(intake: dict, table: dict, brief: dict, fig, indicators: dict, entities: dict) -> dict:
    """`indicators`: {I01: nombre}; `entities`: {E0: nombre}. Devuelve hallazgos ordenados, descartes y preguntas sin respuesta."""
    focus = pageplan.focus_of(intake)
    code = {v: k for k, v in indicators.items()}
    who = {v: k for k, v in entities.items()}
    old, new = (p[2] for p in intake["periods"])
    questions = [q if isinstance(q, str) else str(q.get("question") or "") for q in
                 list(brief.get("user_questions") or []) + list(brief.get("questions") or [])]
    questions += [brief.get("purpose") or ""]
    mine = {n: rows[focus] for n, rows in table.items() if focus in rows}
    sizes = sorted(_size(r) for r in mine.values())
    found, discarded = [], []

    def add(family, names, statement, score, claim=None, reservations=(), headline=None, entity=None, alert=False):
        parts = dict(score)
        if any(_asked(n, questions) for n in names):
            parts["pregunta del usuario"] = 3
        found.append({"family": family, "indicators": list(names), "entity": entity or focus, "statement": statement,
                      "score": sum(parts.values()), "why": parts, "alert": alert,
                      **({"claim": claim} if claim else {}), **({"headline_hint": headline} if headline else {}),
                      "reservations": list(reservations)})

    def magnitude(row) -> int:
        if len(sizes) < 2 or not _size(row):
            return 0
        return round(2 * sum(s < _size(row) for s in sizes) / (len(sizes) - 1))

    def moved(name, row) -> str:
        change = fig.pct(row["pct"]) if row["pct"] is not None else fig.delta(row["delta"], name, row["new"]["unit"])
        return f"{name}: {fig.value(row['old'])} en {old}, {fig.value(row['new'])} en {new} ({change})"

    long = intake.get("series_periods")
    series = [f"comparación de {old} y {new}; la serie completa se analiza aparte" if long else
              "dos períodos: es una variación, no una tendencia"]
    seen_data = {}
    for name, row in mine.items():
        rows = table[name]
        key = tuple(sorted((e, str(r["old"]["value"]), str(r["new"]["value"])) for e, r in rows.items()))
        if key in seen_data:
            discarded.append({"indicator": name, "reason": f"mismas cifras que «{seen_data[key]}»: no es un segundo hallazgo"})
            continue
        seen_data[key] = name
        polarity = pageplan.polarity_of(rows)
        verdict = pageplan.verdict(row, polarity)
        base = {"magnitud relativa": magnitude(row)}
        if verdict == "retroceso":
            base["cambio adverso"] = 2
        add("cambio", [name], moved(name, row), base, {"op": "change", "indicator": code.get(name)},
            series + ([] if polarity else ["no declara qué es mejor: no lo califique"]))
        if len(rows) > 1 and polarity:
            order = [e for e, _ in pageplan.ranking(rows, polarity)]
            before = sorted(rows, key=lambda e: (rows[e]["old"]["value"], e), reverse=polarity != "lower")
            now, was = order.index(focus) + 1, before.index(focus) + 1
            if now != was:
                add("posición", [name], f"{focus} pasa del lugar {was} al {now} de {len(rows)} en {name}",
                    {"cambio de posición": 1, "cambio adverso": 2 if now > was else 0},
                    {"op": "rank", "indicator": code.get(name)}, ["la posición depende también de las demás"])
            leader = order[0]
            if leader != focus:
                gap = rows[focus]["new"]["value"] - rows[leader]["new"]["value"]
                add("brecha", [name], f"Distancia de {focus} con {leader} en {name}, {new}: "
                    f"{fig.delta(gap, name, row['new']['unit'])}", {"brecha con quien encabeza": 1},
                    {"op": "gap", "indicator": code.get(name), "reference": who.get(leader)},
                    ["la brecha no dice cuál sería una meta razonable"])
        if len(rows) > 1:
            odd, why_not = outliers(rows)
            for entity, z in odd:
                add("atípico entre pares", [name], f"El cambio de {entity} en {name} se aparta del de las demás "
                    f"(puntaje robusto {z})", {"alerta": 2}, {"op": "change", "indicator": code.get(name), "entity":
                    who.get(entity)}, ["revise el dato antes de interpretarlo; no se excluye"], entity=entity, alert=True)
            if why_not and len(rows) >= MIN_PEERS_OUTLIER:
                discarded.append({"indicator": name, "reason": f"atípicos sin clasificar: {why_not}"})

    money = [(n, r) for n, r in mine.items() if claims.unit_kind(r["new"]["unit"]) == "money" and r["pct"] is not None]
    for cost, c in money:
        for income, i in money:
            if c["new"]["unit"] == i["new"]["unit"] and not evidence_map.conflict(cost, income) \
                    and pageplan.polarity_of(table[cost]) == "lower" \
                    and pageplan.polarity_of(table[income]) == "higher" and c["pct"] > i["pct"] >= 0 and c["pct"] > 0:
                add("contraste", [cost, income], f"{cost} crece {fig.pct(c['pct'])} y {income} {fig.pct(i['pct'])}",
                    {"contraste adverso": 3}, {"op": "compare_change", "subject": code.get(cost), "reference": code.get(income)},
                    ["compara ritmos, no explica por qué", "confirme que ambos tienen el mismo alcance"],
                    headline=f"{cost} crece a mayor ritmo que {pageplan.lower_first(income)}", alert=True)

    volumes = [(n, r) for n, r in mine.items() if plain(r["new"]["unit"]) in _VOLUME and r["pct"] is not None]
    for name, row in mine.items():
        if not volumes or row["pct"] is None or row["delta"] <= 0 or pageplan.polarity_of(table[name]) != "lower" \
                or claims.unit_kind(row["new"]["unit"]) != "count":
            continue
        base_name, base_row = max(volumes, key=lambda item: item[1]["new"]["value"])
        if base_name != name and row["pct"] > base_row["pct"]:
            add("contraste de volumen", [name, base_name], f"{name} varía {fig.pct(row['pct'])} y {base_name} "
                f"{fig.pct(base_row['pct'])}: el alza no se corresponde con el cambio de volumen", {"contraste adverso": 3},
                {"op": "compare_change", "subject": code.get(name), "reference": code.get(base_name), "metric": "pct",
                 "expect": "greater"},
                [f"como tasa solo vale si «{name}» se cuenta sobre esa misma población: confírmelo", "no explica por qué"],
                alert=True)

    if long:
        _series_findings(intake, table, mine, code, fig, add, discarded)

    for total in pageplan.verified_totals(intake, table, signed=True):
        name = total["total"]
        way = mine[name]["delta"]
        moves = [(p, s * mine[p]["delta"]) for p, s in zip(total["parts"], total["signs"]) if p in mine]
        if not moves or not way:
            continue
        same = [m for m in moves if m[1] * way > 0]
        counter = [p for p, v in moves if v * way < 0]
        if same:
            main = max(same, key=lambda m: abs(m[1]))
            add("contribución", [name, main[0]], f"De las partes de {name}, {main[0]} es la que más aporta a su cambio "
                f"({fig.delta(main[1], main[0], mine[main[0]]['new']['unit'])})" +
                (f"; en sentido contrario: {', '.join(counter)}" if counter else ""),
                {"explica el total": 2, "contrapeso": 1 if counter else 0},
                reservations=["contribución contable: no es la causa del cambio"])

    for item in mix_reversals(intake, table):
        add("mezcla", [item["rate"], item["num"], item["den"]], f"{item['rate']} {item['each']} en todas las entidades y sin "
            f"embargo {item['total']} en el conjunto ({item['old']} % a {item['new']} %): cambió la composición de "
            f"«{item['den']}»", {"alerta de mezcla": 5}, reservations=["no afirme que todos mejoran o empeoran a partir del "
            "total", "el conjunto es el de las entidades entregadas"], alert=True)

    for c in claims.ratio_candidates(table, indicators):
        num, den = indicators.get(c["indicator"]), indicators.get(c["per"])
        if num in mine and den in mine and not mine[den]["delta"]:
            discarded.append({"indicator": f"{num} / {den}", "reason": f"«{den}» no cambia: el cociente repite a «{num}»"})

    found.sort(key=lambda f: (-f["score"], f["family"], f["indicators"]))
    lead, used = [], set()
    for f in found:                      # la lista corta no repite indicador; lo demás queda disponible
        key = f["indicators"][0]
        if key in used and not f["alert"]:
            continue
        used.update(f["indicators"][:1])
        lead.append(f)
        if len(lead) == TOP:
            break
    for n, f in enumerate(found, 1):
        f["id"] = f"H{n}"
    unanswered = [f"«{n}»: sin «mejor» declarado no se puede decir si el cambio es bueno o malo" for n in mine
                  if not pageplan.polarity_of(table[n])]
    if not long:
        unanswered.append(f"solo hay {old} y {new}: no se puede hablar de tendencia ni de estacionalidad")
    for q in questions:
        flat = plain(q)
        if re.search(r"\bpor que\b|\bcausa|\bmotivo|\brazon|\bconfirmar que\b.*\b(redujo|mejoro|aumento|subio|bajo)", flat):
            unanswered.append(f"«{q}»: los datos muestran qué cambió, no por qué")
        if not long and re.search(r"\btendencia|\bmensual|\bultimos \w+ (meses|anos)|\bevolucion historica", flat):
            unanswered.append(f"«{q}»: se necesitan más períodos de los que hay")
        if re.search(r"\bmeta|\bobjetivo|\bcumpli|\bpresupuesto", flat) and not any(
                re.search(r"meta|objetivo|presupuesto", plain(n)) for n in table):
            unanswered.append(f"«{q}»: no hay meta ni presupuesto en los datos")
    return {"version": VERSION, "top": [f["id"] for f in lead], "findings": found, "discarded": discarded,
            "unanswered": list(dict.fromkeys(unanswered)),
            "note": "Orden de lectura propuesto por reglas visibles; no es materialidad ni significación estadística."}
