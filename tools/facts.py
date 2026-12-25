#!/usr/bin/env python3
"""Hoja de hechos: cada cifra que un redactor puede citar, con identificador y procedencia (**[EXPERIMENTAL]**, CER-MACRO-06).

El agente que redacta no escribe cifras: cita `{hecho}` y el motor pone el texto. «declarado» es lo que está en los archivos;
«calculado» es un cambio, una posición, una brecha o un recuento derivado de ellos. Este módulo no interpreta nada.
"""

from __future__ import annotations

from decimal import Decimal

import pageplan

DECLARED, COMPUTED = "declarado", "calculado"


def indicator_ids(intake: dict, table: dict) -> dict:
    """{I01: nombre} en el orden en que los indicadores aparecen en los datos."""
    order = []
    for o in intake["observations"]:
        if o["indicator"] in table and o["indicator"] not in order:
            order.append(o["indicator"])
    return {f"I{n:02d}": name for n, name in enumerate(order, 1)}


def entity_ids(intake: dict) -> dict:
    """{E0: entidad propia (si se conoce), E1…: el resto}."""
    focus = pageplan.focus_of(intake)
    out = {"E0": focus} if focus else {}
    for n, name in enumerate((e for e in intake["entities"] if e != focus), 1):
        out[f"E{n}"] = name
    return out


def gap_requests(intake: dict, table: dict) -> list:
    """Brecha de la entidad propia frente a quien encabeza (o al segundo, si encabeza ella), por indicador."""
    focus = intake["focus"]
    wanted = []
    if not focus or intake["benchmark"] != "competitive":
        return wanted
    for name, rows in table.items():
        if focus not in rows or len(rows) < 2:
            continue
        order = pageplan.ranking(rows, pageplan.polarity_of(rows))
        other = order[1][0] if order[0][0] == focus else order[0][0]
        wanted.append({"indicator": name, "other": other, "op": "delta_pp" if rows[focus]["new"]["unit"] == "%" else "delta",
                       "inputs": [rows[other]["ids"]["new"], rows[focus]["ids"]["new"]]})
    return wanted


def _sign(value) -> int:
    return 0 if value == 0 else 1 if value > 0 else -1


def build(intake: dict, table: dict, fig, gaps: dict, organization: str) -> dict:
    """{id: {text, kind, label, indicator, entity, sign, data, derivations}}. `gaps`: {indicador: {value, other, derivation}}."""
    old, new = (p[2] for p in intake["periods"])
    indicators, entities = indicator_ids(intake, table), entity_ids(intake)
    by_name = {name: key for key, name in entities.items()}
    focus = pageplan.focus_of(intake)
    facts = {}

    def add(ident, text, label, kind=COMPUTED, indicator=None, entity=None, sign=None, data=(), derivations=(), **extra):
        facts[ident] = {"text": fig._keep(text), "kind": kind, "label": label, "indicator": indicator, "entity": entity,
                        "sign": sign, "data": list(data), "derivations": sorted(set(derivations)), **extra}

    add("old", old, "período inicial", DECLARED)
    add("new", new, "período final", DECLARED)
    add("org", organization, "organización del informe", DECLARED)
    for key, name in entities.items():
        add(f"{key}.name", name, "nombre de la entidad", DECLARED, entity=name)
    lead = lead_old = improved = worsened = with_polarity = compared = 0
    traces_all, data_all = [], []
    for code, name in indicators.items():
        rows = table[name]
        polarity = pageplan.polarity_of(rows)
        add(f"{code}.name", pageplan.lower_first(name), "nombre del indicador", DECLARED, indicator=name)
        many = len(rows) > 1
        order_new = [e for e, _ in pageplan.ranking(rows, polarity)]
        order_old = sorted(rows, key=lambda e: (rows[e]["old"]["value"], e), reverse=polarity != "lower")
        if many and polarity:
            add(f"{code}.leader", order_new[0], f"quién encabeza {name} en {new}", indicator=name, entity=order_new[0],
                data=[r["ids"]["new"] for r in rows.values()])
        if many:                        # «la cifra más alta» no es un juicio; «encabezar» exige saber qué es mejor
            highest = max(rows, key=lambda e: (rows[e]["new"]["value"], e))
            add(f"{code}.highest", highest, f"entidad con la cifra más alta de {name} en {new}", indicator=name,
                entity=highest, data=[r["ids"]["new"] for r in rows.values()])
        for entity, row in rows.items():
            prefixes = [f"{code}.{by_name[entity]}"] + ([code] if entity == focus else [])
            data_new, data_old, trace = [row["ids"]["new"]], [row["ids"]["old"]], row["trace"]
            all_new = [r["ids"]["new"] for r in rows.values()]
            all_old = [r["ids"]["old"] for r in rows.values()]
            data_all += data_new + data_old
            traces_all += trace
            for prefix in prefixes:
                base = {"indicator": name, "entity": entity}
                add(f"{prefix}.new", fig.value(row["new"]), f"{name} · {entity} · {new}", DECLARED, data=data_new, **base)
                add(f"{prefix}.old", fig.value(row["old"]), f"{name} · {entity} · {old}", DECLARED, data=data_old, **base)
                for side, data_side, period in (("new", data_new, new), ("old", data_old, old)):
                    if row[side]["value"] < 0:          # cuentas que restan (provisiones): la magnitud para la prosa
                        add(f"{prefix}.{side}_abs", fig.amount(abs(row[side]["value"]), name, row[side]["unit"]),
                            f"magnitud de {name} · {entity} · {period}", data=data_side, **base)
                add(f"{prefix}.delta", fig.delta(row["delta"], name, row["new"]["unit"]), f"cambio de {name} · {entity}",
                    sign=_sign(row["delta"]), data=data_old + data_new, derivations=trace, polarity=polarity, **base)
                unit = "pp" if row["new"]["unit"] == "%" else row["new"]["unit"]
                add(f"{prefix}.delta_abs", fig.amount(abs(row["delta"]), name, unit), f"magnitud del cambio de {name} · {entity}",
                    sign=_sign(row["delta"]), data=data_old + data_new, derivations=trace, polarity=polarity, **base)
                if row["pct"] is not None:
                    add(f"{prefix}.pct", fig.pct(row["pct"]), f"variación relativa de {name} · {entity}", sign=_sign(row["pct"]),
                        data=data_old + data_new, derivations=trace, polarity=polarity, **base)
                    add(f"{prefix}.pct_abs", fig.pct(abs(row["pct"])).lstrip("+"), f"magnitud de la variación de {name} · {entity}",
                        sign=_sign(row["pct"]), data=data_old + data_new, derivations=trace, polarity=polarity, **base)
                if many:
                    rule = "de mejor a peor" if polarity else "de mayor a menor"
                    add(f"{prefix}.rank", pageplan.ORDINAL(order_new.index(entity) + 1),
                        f"posición de {entity} en {name} en {new} ({rule}, de {len(rows)})", value=order_new.index(entity) + 1,
                        data=all_new, judged=bool(polarity), **base)
                    add(f"{prefix}.rank_old", pageplan.ORDINAL(order_old.index(entity) + 1),
                        f"posición de {entity} en {name} en {old} (de {len(rows)})", value=order_old.index(entity) + 1,
                        data=all_old, **base)
        if focus in rows:
            row = rows[focus]
            if many:
                compared += 1
                lead += bool(polarity) and order_new[0] == focus
                lead_old += bool(polarity) and order_old[0] == focus
                add(f"{code}.among", str(len(rows)), f"entidades comparadas en {name}", indicator=name, data=[])
            if polarity:
                with_polarity += 1
                word = pageplan.verdict(row, polarity)
                improved += word == "mejora"
                worsened += word == "retroceso"
            gap = gaps.get(name)
            if gap:
                add(f"{code}.gap", fig.delta(gap["value"], name, row["new"]["unit"]),
                    f"diferencia de {focus} con {gap['other']} en {name}, {new}", indicator=name, entity=focus,
                    sign=_sign(gap["value"]), data=[row["ids"]["new"], rows[gap["other"]]["ids"]["new"]],
                    derivations=[gap["derivation"]], other=gap["other"])
                add(f"{code}.gap_abs", fig.amount(abs(gap["value"]), name, "pp" if row["new"]["unit"] == "%" else row["new"]["unit"]),
                    f"diferencia sin signo de {focus} con {gap['other']} en {name}, {new}", indicator=name, entity=focus,
                    data=[row["ids"]["new"], rows[gap["other"]]["ids"]["new"]], derivations=[gap["derivation"]],
                    other=gap["other"])
                add(f"{code}.other", gap["other"], f"entidad con la que se mide la brecha de {name}", indicator=name,
                    entity=gap["other"], data=[])
    for found in pageplan.verified_totals(intake, table):
        total = table[found["total"]][focus]
        for part in found["parts"]:
            code = next(c for c, n in indicators.items() if n == part)
            for side, period in (("new", new), ("old", old)):
                if total[side]["value"]:
                    share = table[part][focus][side]["value"] / total[side]["value"] * Decimal(100)
                    text = fig.amount(share, f"peso de {part}", "%")
                    add(f"{code}.share_{side}", text, f"peso de {part} en {found['total']}, {period}", indicator=part,
                        entity=focus, data=[table[part][focus]["ids"][side], total["ids"][side]])
    moves = [(facts[f"{c}.rank"]["value"], facts[f"{c}.rank_old"]["value"]) for c in indicators if f"{c}.rank" in facts]
    for ident, value, label in (("count.indicators", len(indicators), "indicadores con los dos períodos"),
                                ("count.rank_up", sum(a < b for a, b in moves), "indicadores en los que sube de posición"),
                                ("count.rank_down", sum(a > b for a, b in moves), "indicadores en los que baja de posición"),
                                ("count.compared", compared, "indicadores con comparadores"),
                                ("count.lead", lead, f"indicadores que encabeza en {new}"),
                                ("count.lead_old", lead_old, f"indicadores que encabezaba en {old}"),
                                ("count.polarity", with_polarity, "indicadores con «mejor» declarado"),
                                ("count.improved", improved, "indicadores que mejoran según la regla declarada"),
                                ("count.worsened", worsened, "indicadores que retroceden según la regla declarada"),
                                ("count.entities", len(intake["entities"]), "entidades en los datos")):
        add(ident, str(value), label, value=value, data=data_all, derivations=traces_all)
    return facts


def magnitudes(intake: dict, table: dict) -> dict:
    """Valores de la entidad propia para comprobar comparaciones y superlativos de la redacción."""
    focus = pageplan.focus_of(intake)
    rows = {n: r[focus] for n, r in table.items() if focus in r}
    ranks = {}          # puesto de la entidad propia donde hay «mejor» declarado; un empate en el primero cuenta como primero
    for name, row in rows.items():
        polarity = pageplan.polarity_of(table[name])
        if polarity and len(table[name]) > 1:
            mine = row["new"]["value"]
            ranks[name] = 1 + sum((r["new"]["value"] < mine) if polarity == "lower" else (r["new"]["value"] > mine)
                                  for r in table[name].values())
    return {"ranks": ranks, "changes": {n: (r["delta"], r["pct"], r["new"]["unit"]) for n, r in rows.items()},
            "levels": {n: r["new"]["value"] for n, r in rows.items()},
            "totals": {t["total"]: dict(zip(t["parts"], t["signs"]))
                       for t in pageplan.verified_totals(intake, table, signed=True)},
            "others": [e for e in intake["entities"] if e != focus], "focus": focus,
            "periods": [p[2] for p in intake["periods"]],
            "polarity": {n: pageplan.polarity_of(rows) for n, rows in table.items()},
            "table": {n: {e: (r["old"]["value"], r["new"]["value"]) for e, r in rows.items()} for n, rows in table.items()},
            "by_id": {i: (o["entity"], o["indicator"]) for i, o in (intake.get("by_id") or {}).items()}}


def sheet(intake: dict, table: dict, facts: dict) -> dict:
    """La hoja que lee el redactor: catálogo corto, hechos y señales (sin juicio)."""
    indicators, entities = indicator_ids(intake, table), entity_ids(intake)
    focus = pageplan.focus_of(intake)
    signals = []
    for code, name in indicators.items():
        rows = table[name]
        if focus not in rows:
            continue
        row, polarity = rows[focus], pageplan.polarity_of(rows)
        entry = {"id": code, "indicador": name, "unidad": row["new"]["unit"],
                 "mejor": {"higher": "mayor", "lower": "menor"}.get(polarity, "no declarado"),
                 "movimiento": "sube" if row["delta"] > 0 else "baja" if row["delta"] < 0 else "sin cambio",
                 "veredicto": pageplan.verdict(row, polarity) or "sin juicio"}
        if len(rows) > 1:
            entry["posicion"] = f"{facts[code + '.rank_old']['text']} → {facts[code + '.rank']['text']} de {len(rows)}"
        signals.append(entry)
    extra = {}
    if intake.get("statement"):
        extra = {"estados_financieros": intake["statement"],
                 "codigos_de_cuenta": {code: intake["account_codes"].get(name) for code, name in indicators.items()}}
    return {**extra, "periodos": [facts["old"]["text"], facts["new"]["text"]], "entidad_propia": focus,
            "benchmark": intake["benchmark"], "entidades": entities, "indicadores": indicators, "senales": signals,
            "composiciones_verificadas": [{"total": t["total"], "partes": t["parts"],
                                           **({"signos": t["signs"]} if -1 in t["signs"] else {})}
                                          for t in pageplan.verified_totals(intake, table, signed=True)],
            "hechos": {k: {"texto": v["text"], "tipo": v["kind"], "que_es": v["label"]} for k, v in facts.items()}}
