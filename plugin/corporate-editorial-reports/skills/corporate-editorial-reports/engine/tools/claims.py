#!/usr/bin/env python3
"""Afirmaciones estructuradas: el redactor declara qué quiere decir y el motor lo calcula y lo redacta (**[EXPERIMENTAL]**, CER-MACRO-07).

Cada afirmación tiene un veredicto: `verified` (la sustentan los datos), `refuted` (el redactor esperaba otra cosa) o
`insufficient` (los datos no permiten decidirlo). La frase la escribe este módulo, así que no puede decir más de lo calculado.
Verifica cifras, órdenes y composiciones declaradas; no verifica fuentes, causas ni el texto libre que la acompañe.
"""

from __future__ import annotations

import re
from decimal import Decimal

import number_policy
import pageplan
import series
import txt_intake

OPERATIONS = ("value", "change", "judgement", "compare_change", "compare_level", "gap", "rank", "extreme", "largest_change",
              "share", "count", "ratio", "cause",
              "series", "forecast", "scenario", "relation", "rate", "decompose", "distribution", "concentration", "outlier",
              "between")
_KEYS = {"id", "op", "indicator", "entity", "period", "subject", "reference", "metric", "expect", "end", "scope", "direction",
         "part", "total", "of", "what", "per", "per_label", "horizon", "success", "volume", "price", "sample", "from", "to"}
_ID = re.compile(r"A\d{1,3}")
_THRESHOLDS = {"most": Decimal("0.5"), "nearly_all": Decimal("0.8"), "all": Decimal("0.99")}
_CONNECTORS = re.compile(r"(?i)\b(y|e|mientras( que)?|en cambio|adem[aá]s|pero)\b|[\s,;:.\u2014-]+")


class SpecError(ValueError):
    """La afirmación está mal formada (no es un problema de datos)."""


class Insufficient(Exception):
    pass


def only_claims(text: str, verified: set) -> bool:
    """True si el texto es solo afirmaciones verificadas unidas por conectores sin contenido factual."""
    refs = re.findall(r"\{([A-Za-z0-9_.]+)\}", text or "")
    rest = _CONNECTORS.sub("", re.sub(r"\{[A-Za-z0-9_.]+\}", " ", text or ""))
    return bool(refs) and not rest and all(r in verified for r in refs)


def _join(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]


class _Context:
    def __init__(self, intake, table, fig, indicators, entities, declared=None, pairs=0, texts=(), organization=None):
        self.intake, self.table, self.fig = intake, table, fig
        self.declared, self.pairs = declared or {}, pairs      # supuestos declarados por una persona; relaciones pedidas
        self.texts, self.organization = texts or (), organization      # archivos y emisor: identifican lo que se declara
        self.indicators, self.entities = indicators, entities                 # {I01: nombre}, {E0: nombre}
        self.focus = pageplan.focus_of(intake)
        self.old, self.new = (p[2] for p in intake["periods"])
        self.totals = {t["total"]: t for t in pageplan.verified_totals(intake, table, signed=True)}
        self.series = txt_intake.series_points(intake)                        # {(entidad, indicador): puntos}

    def indicator(self, code):
        if code not in self.indicators:
            raise SpecError(f"indicador inexistente: {code}")
        return self.indicators[code]

    def entity(self, code):
        if code is None:
            return self.focus
        if code not in self.entities:
            raise SpecError(f"entidad inexistente: {code}")
        return self.entities[code]

    def row(self, name, entity):
        if entity not in self.table[name]:
            raise Insufficient(f"{entity} no tiene {name} en ambos períodos")
        return self.table[name][entity]

    def side(self, label):
        if label is None:
            return "new"
        if label in (self.old, "old"):
            return "old"
        if label in (self.new, "new"):
            return "new"
        raise Insufficient(f"el período «{label}» no está en los datos ({self.old} y {self.new})")

    def name(self, indicator):
        return pageplan.lower_first(indicator)

    def who(self, entity):
        return "" if entity == self.focus else f" de {entity}"

    def pct(self, value):
        return self.fig._keep(self.fig.pct(value))


def _moved(c, name, row):
    return c.fig._keep(c.fig.delta(row["delta"], name, row["new"]["unit"]))


def _metric(c, spec, name, row):
    metric = spec.get("metric", "pct")
    if metric not in ("pct", "abs"):
        raise SpecError("`metric` debe ser «pct» o «abs»")
    if metric == "pct":
        if row["pct"] is None:
            raise Insufficient(f"{name} no tiene variación relativa calculable")
        return metric, row["pct"], c.pct(row["pct"])
    return metric, row["delta"], _moved(c, name, row)


def _expect(result, spec, allowed, out, exact=False):
    """Si el redactor declaró qué esperaba y los datos dicen otra cosa, la afirmación queda refutada. Con `exact`, lo
    esperado es el conjunto completo de ganadores: nombrar solo uno de un empate también queda refutado."""
    wanted = spec.get("expect")
    if wanted is None:
        return
    if allowed and wanted not in allowed:
        raise SpecError(f"`expect` debe ser uno de: {', '.join(map(str, allowed))}")
    if exact:
        listed = wanted if isinstance(wanted, list) else [wanted]
        agrees = all(isinstance(w, str) for w in listed) and set(listed) == set(result)
    else:
        agrees = wanted in (result if isinstance(result, list) else [result])
    if not agrees:
        out["status"] = "refuted"
        out["reason"] = f"se esperaba «{wanted}» y los datos dan «{result}»"


def _value(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    side = c.side(spec.get("period"))
    row = c.row(name, entity)
    period = c.new if side == "new" else c.old
    out.update(kind="declared", indicator=name, entity=entity, period=period, unit=row[side]["unit"],
               result=str(row[side]["value"]), data=[row["ids"][side]])
    out["text"] = f"{c.name(name)}{c.who(entity)} en {period}: {c.fig.value(row[side])}"


def _change(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    row = c.row(name, entity)
    direction = "up" if row["delta"] > 0 else "down" if row["delta"] < 0 else "same"
    out.update(kind="computed", indicator=name, entity=entity, unit=row["new"]["unit"], result=direction,
               data=[row["ids"]["old"], row["ids"]["new"]], derivations=row["trace"])
    moved = c.pct(row["pct"]) if row["pct"] is not None else _moved(c, name, row)
    out["text"] = (f"{c.name(name)}{c.who(entity)}, sin cambio: {c.fig.value(row['new'])}" if direction == "same" else
                   f"{c.name(name)}{c.who(entity)}: de {c.fig.value(row['old'])} a {c.fig.value(row['new'])} ({moved})")
    _expect(direction, spec, ("up", "down", "same"), out)


def _judgement(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    row, polarity = c.row(name, entity), pageplan.polarity_of(c.table[name])
    out.update(kind="computed", indicator=name, entity=entity, polarity=polarity,
               data=[row["ids"]["old"], row["ids"]["new"]], derivations=row["trace"])
    if polarity is None:
        raise Insufficient(f"los datos no declaran qué es mejor en {name}")
    result = "same" if row["delta"] == 0 else "better" if pageplan.verdict(row, polarity) == "mejora" else "worse"
    out.update(result=result, text=f"el cambio de {c.name(name)}{c.who(entity)} ({_moved(c, name, row)}) "
               + {"better": "es una mejora según la regla declarada", "worse": "es un retroceso según la regla declarada",
                  "same": "es nulo"}[result])
    _expect(result, spec, ("better", "worse", "same"), out)


def _compare_change(c, spec, out):
    name, entity = c.indicator(spec.get("subject")), c.entity(spec.get("entity"))
    row = c.row(name, entity)
    other = spec.get("reference")
    if other in c.entities:
        other_name, other_entity, label = name, c.entities[other], c.entities[other]
    else:
        other_name, other_entity, label = c.indicator(other), entity, None
    against = c.row(other_name, other_entity)
    metric, a, a_text = _metric(c, spec, name, row)
    _m, b, b_text = _metric(c, spec, other_name, against)
    if metric == "abs" and row["new"]["unit"] != against["new"]["unit"]:
        raise Insufficient(f"{name} ({row['new']['unit']}) y {other_name} ({against['new']['unit']}) tienen unidades distintas")
    result = "equal" if abs(a) == abs(b) else "greater" if abs(a) > abs(b) else "less"
    kind = "relativo" if metric == "pct" else "en monto"
    target = f"de {label}" if label else f"de {c.name(other_name)}"
    out.update(kind="comparison", indicator=name, entity=entity, comparators=[label or other_name], result=result,
               operation=f"|cambio {kind}|", data=[row["ids"]["old"], row["ids"]["new"], against["ids"]["old"],
                                                   against["ids"]["new"]], derivations=row["trace"] + against["trace"])
    subject = f"{c.name(name)}{c.who(entity)}"
    out["text"] = (f"el cambio {kind} de {subject} ({a_text}) " +
                   (f"tiene la misma magnitud que el {target}" if result == "equal" else
                    f"es {'mayor' if result == 'greater' else 'menor'} en magnitud que el {target}") + f" ({b_text})")
    _expect(result, spec, ("greater", "less", "equal"), out)


def _compare_level(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    side = c.side(spec.get("period"))
    row = c.row(name, entity)
    other = spec.get("reference")
    if other in c.entities:
        against, label = c.row(name, c.entities[other]), c.entities[other]
    else:
        other_name = c.indicator(other)
        against, label = c.row(other_name, entity), c.name(other_name)
    if row[side]["unit"] != against[side]["unit"]:
        raise Insufficient(f"las unidades {row[side]['unit']} y {against[side]['unit']} no son comparables")
    a, b = row[side]["value"], against[side]["value"]
    result = "equal" if a == b else "greater" if a > b else "less"
    period = c.new if side == "new" else c.old
    out.update(kind="comparison", indicator=name, entity=entity, comparators=[label], period=period, unit=row[side]["unit"],
               result=result, data=[row["ids"][side], against["ids"][side]])
    mine, theirs, past = c.fig.value(row[side]), c.fig.value(against[side]), side == "old"
    if other in c.entities:
        verb = "quedaba" if past else "queda"
        how = {"equal": "igualado con", "greater": "por encima de", "less": "por debajo de"}[result]
        out["text"] = f"en {c.name(name)}, {entity} {verb} {how} {label} en {period}: {mine} frente a {theirs}"
    else:
        how = {"equal": "igual a", "greater": "mayor que", "less": "menor que"}[result]
        verb = "era" if past else "es"
        out["text"] = (f"en {period}, la cifra de {c.name(name)}{c.who(entity)} ({mine}) {verb} {how} la de {label} "
                       f"({theirs})")
    _expect(result, spec, ("greater", "less", "equal"), out)


def _gap(c, spec, out):
    """Distancia cuantificada con otra entidad. No califica si es poca: «casi» exigiría un criterio que los datos no dan."""
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    side = c.side(spec.get("period"))
    other = spec.get("reference")
    if other not in c.entities or c.entities[other] == entity:
        raise SpecError("`reference` debe ser otra entidad (E1…)")
    label = c.entities[other]
    row, against = c.row(name, entity), c.row(name, label)
    if row[side]["unit"] != against[side]["unit"]:
        raise Insufficient(f"las unidades {row[side]['unit']} y {against[side]['unit']} no son comparables")
    difference = row[side]["value"] - against[side]["value"]
    unit = "pp" if row[side]["unit"] == "%" else row[side]["unit"]
    amount = c.fig._keep(c.fig.amount(abs(difference), name, unit))
    period = c.new if side == "new" else c.old
    past = side == "old"
    out.update(kind="computed", indicator=name, entity=entity, comparators=[label], period=period, unit=unit,
               result=str(difference), operation="entidad − referencia", data=[row["ids"][side], against["ids"][side]])
    if not difference:
        out["text"] = f"{entity} {'estaba' if past else 'está'} igualado con {label} en {c.name(name)} en {period}"
    else:
        out["text"] = (f"{entity} {'quedaba' if past else 'queda'} {amount} {'por encima' if difference > 0 else 'por debajo'} "
                       f"de {label} en {c.name(name)} en {period}")


def _ordered(c, name, side):
    polarity = pageplan.polarity_of(c.table[name])
    rows = c.table[name]
    if len(rows) < 2:
        raise Insufficient(f"solo hay una entidad con {name}: no hay orden que establecer")
    return polarity, sorted(rows, key=lambda e: rows[e][side]["value"], reverse=polarity != "lower")


def _rank(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    side = c.side(spec.get("period"))
    row = c.row(name, entity)
    polarity, order = _ordered(c, name, side)
    rows = c.table[name]
    mine = row[side]["value"]
    better = [e for e in order if rows[e][side]["value"] != mine and order.index(e) < order.index(entity)]
    place = len(better) + 1
    tied = [e for e in order if e != entity and rows[e][side]["value"] == mine]
    rule = "de mejor a peor" if polarity else "de mayor a menor"
    period = c.new if side == "new" else c.old
    out.update(kind="comparison", indicator=name, entity=entity, period=period, polarity=polarity, scope=order,
               result=place, data=[rows[e]["ids"][side] for e in order])
    past = side == "old"
    verb = (f"{'compartía' if past else 'comparte'} con {_join(tied)} el {place}.º puesto" if tied else
            f"{'fue' if past else 'es'} {place}.º")
    out["text"] = f"{entity} {verb} de {len(order)} en {c.name(name)} en {period}, {rule}"
    _expect(place, spec, None, out)


def _extreme(c, spec, out):
    name = c.indicator(spec.get("indicator"))
    side = c.side(spec.get("period"))
    end = spec.get("end", "highest")
    if end not in ("highest", "lowest", "best", "worst"):
        raise SpecError("`end` debe ser highest, lowest, best o worst")
    if spec.get("of", "level") == "change":
        return _extreme_change(c, spec, out, name, end)
    polarity, order = _ordered(c, name, side)
    rows = c.table[name]
    if end in ("best", "worst") and polarity is None:
        raise Insufficient(f"los datos no declaran qué es mejor en {name}: solo se puede hablar de la cifra más alta o más baja")
    high = (end == "highest") or (end == "best" and polarity == "higher") or (end == "worst" and polarity == "lower")
    target = (max if high else min)(rows[e][side]["value"] for e in order)
    who = [e for e in order if rows[e][side]["value"] == target]
    codes = [k for k, v in c.entities.items() if v in who]
    words = {"highest": "la cifra más alta", "lowest": "la cifra más baja", "best": "el mejor valor", "worst": "el peor valor"}
    period = c.new if side == "new" else c.old
    out.update(kind="comparison", indicator=name, entity=who[0], period=period, polarity=polarity, scope=order,
               result=codes, data=[rows[e]["ids"][side] for e in order])
    verb = (("compartían" if side == "old" else "comparten") if len(who) > 1 else
            ("tenía" if side == "old" else "tiene"))
    out["text"] = f"{_join(who)} {verb} {words[end]} de {c.name(name)} en {period} ({c.fig.value(rows[who[0]][side])})"
    _expect(codes, spec, None, out, exact=True)


def _largest_change(c, spec, out):
    entity = c.entity(spec.get("entity"))
    scope = spec.get("scope", "all")
    where = "entre los indicadores"
    if scope == "all":
        names = list(c.table)
    elif isinstance(scope, str):
        total = c.indicator(scope)
        if total not in c.totals:
            raise Insufficient(f"{total} no tiene una composición declarada que cuadre")
        names, where = c.totals[total]["parts"], f"entre las partes de {c.name(total)}"
    elif isinstance(scope, list) and len(scope) > 1:
        names = [c.indicator(code) for code in scope]
        where = f"entre {_join([c.name(n) for n in names])}"
    else:
        raise SpecError("`scope` debe ser «all», el identificador de un total o una lista de indicadores")
    metric, direction = spec.get("metric", "pct"), spec.get("direction", "any")
    if metric not in ("pct", "abs") or direction not in ("up", "down", "any"):
        raise SpecError("`metric` es pct o abs; `direction` es up, down o any")
    rows = {n: c.table[n][entity] for n in names if entity in c.table[n]}
    if metric == "abs" and len({r["new"]["unit"] for r in rows.values()}) != 1:
        raise Insufficient("el alcance mezcla unidades: compare en variación relativa o reduzca el alcance")
    values = {n: (r["pct"] if metric == "pct" else r["delta"]) for n, r in rows.items()}
    left_out = [n for n, v in values.items() if v is None]
    values = {n: v for n, v in values.items() if v is not None and not (direction == "up" and v <= 0)
              and not (direction == "down" and v >= 0)}
    if not values:
        raise Insufficient("ningún indicador del alcance se mueve en esa dirección")
    peak = max(abs(v) for v in values.values())
    who = [n for n, v in values.items() if abs(v) == peak]
    codes = [k for k, v in c.indicators.items() if v in who]
    noun = {"up": ("el mayor", "aumento"), "down": ("la mayor", "caída"), "any": ("el mayor", "cambio")}[direction]
    kind = ("relativ" + ("a" if direction == "down" else "o")) if metric == "pct" else "en monto"
    if left_out and metric == "pct":
        where += " con variación relativa"
    shown = [c.pct(rows[n]["pct"]) if metric == "pct" else _moved(c, n, rows[n]) for n in who]
    out.update(kind="comparison", indicator=who[0], entity=entity, scope=names, result=codes,
               operation=f"máximo |cambio| ({metric}, {direction})",
               data=[r["ids"][s] for r in rows.values() for s in ("old", "new")],
               derivations=[t for r in rows.values() for t in r["trace"]])
    phrase = f"{noun[0]} {noun[1]} {kind} {where}"
    out["text"] = (f"{phrase} es {'la' if noun[0] == 'la mayor' else 'el'} de {c.name(who[0])} ({shown[0]})" if len(who) == 1 else
                   f"{phrase}: empatan {_join([c.name(n) for n in who])} ({shown[0]})")
    _expect(codes, spec, None, out, exact=True)


def _share(c, spec, out):
    total = c.indicator(spec.get("total"))
    wanted = spec.get("part")
    parts = [c.indicator(p) for p in (wanted if isinstance(wanted, list) else [wanted])]
    of = spec.get("of", "change")
    if of not in ("change", "level"):
        raise SpecError("`of` debe ser change o level")
    found = c.totals.get(total)
    if not found or any(p not in found["parts"] for p in parts):
        raise Insufficient(f"no hay una composición declarada que relacione {_join(parts)} con {total}")
    signs = dict(zip(found["parts"], found["signs"]))
    focus = c.focus
    whole = c.table[total][focus]
    if of == "change":
        base = whole["delta"]
        value = sum(signs[p] * c.table[p][focus]["delta"] for p in parts)
    else:
        if any(s < 0 for s in signs.values()):
            raise Insufficient("un total con restas no tiene participaciones por nivel")
        base = whole["new"]["value"]
        value = sum(c.table[p][focus]["new"]["value"] for p in parts)
    if not base:
        raise Insufficient(f"el {'cambio' if of == 'change' else 'valor'} de {total} es cero")
    ratio = value / base
    if ratio < 0 or ratio > 1:
        raise Insufficient("hay aportes de signo contrario: un porcentaje del total sería engañoso")
    against = [p for p in found["parts"] if p not in parts and of == "change"
               and signs[p] * c.table[p][focus]["delta"] * base < 0]
    share = c.fig._keep(c.fig.amount(ratio * 100, "participación", "%"))
    reached = [k for k, limit in _THRESHOLDS.items() if ratio >= limit]
    joint = " conjunto" if len(parts) > 1 else ""
    listed = _join([c.name(p) for p in parts])
    rows = [c.table[n][focus] for n in [total] + parts]
    out.update(kind="computed", indicator=total, entity=focus, comparators=parts, result=str(ratio), operation="parte / total",
               data=[r["ids"][s] for r in rows for s in ("old", "new")], derivations=[t for r in rows for t in r["trace"]]
               + found["derivations"])
    out["text"] = (f"el aporte{joint} de {listed} equivale al {share} del cambio de {c.name(total)}" if of == "change" else
                   f"el peso{joint} de {listed} en {c.name(total)} de {c.new} es del {share}")
    if against:       # un porcentaje del cambio neto no se presenta sin decir que otras partidas empujan al revés
        out["text"] += f" neto (en sentido contrario: {_join([c.name(p) for p in against])})"
        out["text"] = out["text"].replace(f"del cambio de {c.name(total)} neto", f"del cambio neto de {c.name(total)}")
    _expect(reached, spec, tuple(_THRESHOLDS), out)


def _count(c, spec, out):
    what, entity = spec.get("what"), c.focus
    if what != "lead" and spec.get("period") is not None and what in ("rank_up", "rank_down"):
        raise SpecError("`period` solo aplica a `lead`")
    if what in ("rank_up", "rank_down"):
        return _count_places(c, spec, out, what)
    if what not in ("up", "down", "same", "improved", "worsened", "lead"):
        raise SpecError("`what` debe ser up, down, same, improved, worsened, lead, rank_up o rank_down")
    rows = {n: (c.table[n][entity], pageplan.polarity_of(c.table[n])) for n in c.table if entity in c.table[n]}
    if what in ("improved", "worsened", "lead"):
        rows = {n: v for n, v in rows.items() if v[1] is not None and (what != "lead" or len(c.table[n]) > 1)}
        if not rows:
            raise Insufficient("ningún indicador declara qué es mejor")
    side = c.side(spec.get("period"))
    if side == "old" and what != "lead":
        raise SpecError("`period` solo aplica a `lead`: los demás recuentos son el cambio entre los dos períodos")
    period = c.new if side == "new" else c.old
    if what == "lead":
        hits = [n for n, (_r, p) in rows.items()
                if c.table[n][entity][side]["value"] == (max if p == "higher" else min)(
                    x[side]["value"] for x in c.table[n].values())]
    else:
        test = {"up": lambda r, p: r["delta"] > 0, "down": lambda r, p: r["delta"] < 0, "same": lambda r, p: r["delta"] == 0,
                "improved": lambda r, p: pageplan.verdict(r, p) == "mejora",
                "worsened": lambda r, p: pageplan.verdict(r, p) == "retroceso"}[what]
        hits = [n for n, (r, p) in rows.items() if test(r, p)]
    words = {"up": ("suben", "sube"), "down": ("bajan", "baja"), "same": ("no cambian", "se mantiene sin cambio"),
             "improved": ("mejoran", "mejora"), "worsened": ("retroceden", "retrocede")}
    total = f"{len(rows)} indicadores" + (" evaluables" if what in ("improved", "worsened", "lead") else "")
    compared = [r for n in (rows if what == "lead" else []) for r in c.table[n].values()]
    out.update(kind="computed", entity=entity, scope=list(rows), result=len(hits), operation=what, period=period,
               data=list(dict.fromkeys([r["ids"][s] for r, _p in rows.values() for s in ("old", "new")]
                                       + [r["ids"][side] for r in compared])),
               derivations=[t for r, _p in rows.values() for t in r["trace"]])
    if what == "lead":
        verb = "tenía" if side == "old" else "tiene"
        named = f": {_join([c.name(n) for n in hits])}" if 0 < len(hits) <= 3 else ""
        out["text"] = (f"{entity} {verb} el mejor valor de {period} en {len(hits)} de {total}{named}" if hits else
                       f"{entity} no {verb} el mejor valor de {period} en ninguno de los {total}")
    else:
        out["text"] = f"{len(hits)} de {total} {words[what][0]}" if hits else f"ninguno de los {total} {words[what][1]}"
    _expect(len(hits), spec, None, out)


def _count_places(c, spec, out, what):
    """Indicadores en los que la entidad propia sube o baja de puesto (solo donde hay orden y «mejor» declarado)."""
    entity = c.focus
    rows = [n for n in c.table if entity in c.table[n] and len(c.table[n]) > 1 and pageplan.polarity_of(c.table[n])]
    if not rows:
        raise Insufficient("no hay indicadores con comparadores y «mejor» declarado")

    def place(name, side):
        mine = c.table[name][entity][side]["value"]
        higher = pageplan.polarity_of(c.table[name]) == "higher"
        return 1 + sum((r[side]["value"] > mine) if higher else (r[side]["value"] < mine) for r in c.table[name].values())

    hits = [n for n in rows if (place(n, "new") < place(n, "old") if what == "rank_up" else place(n, "new") > place(n, "old"))]
    out.update(kind="computed", entity=entity, scope=rows, result=len(hits), operation=what,
               data=[r["ids"][s] for n in rows for r in c.table[n].values() for s in ("old", "new")],
               derivations=[t for n in rows for t in c.table[n][entity]["trace"]])
    verb = "sube" if what == "rank_up" else "baja"
    out["text"] = (f"{entity} {verb} de puesto en {len(hits)} de {len(rows)} indicadores comparados" if hits else
                   f"{entity} no {verb} de puesto en ninguno de los {len(rows)} indicadores comparados")
    _expect(len(hits), spec, None, out)


def _extreme_change(c, spec, out, name, end):
    """Qué entidad tiene el mayor o menor cambio de un indicador entre los dos períodos."""
    rows, polarity = c.table[name], pageplan.polarity_of(c.table[name])
    if len(rows) < 2:
        raise Insufficient(f"solo hay una entidad con {name}: no hay comparación")
    if end in ("best", "worst") and polarity is None:
        raise Insufficient(f"los datos no declaran qué es mejor en {name}")
    high = (end == "highest") or (end == "best" and polarity == "higher") or (end == "worst" and polarity == "lower")
    target = (max if high else min)(r["delta"] for r in rows.values())
    if target == 0 or (end == "highest" and target < 0) or (end == "lowest" and target > 0):
        raise Insufficient("ninguna entidad se mueve en esa dirección")
    if end in ("best", "worst") and ((target > 0) == (polarity == "higher")) != (end == "best"):
        raise Insufficient("ninguna entidad " + ("mejora" if end == "best" else "empeora") + " en ese indicador")
    who = [e for e, r in rows.items() if r["delta"] == target]
    codes = [k for k, v in c.entities.items() if v in who]
    noun = "la mayor alza" if target > 0 else "la mayor caída"
    words = {"highest": noun, "lowest": noun, "best": "la mayor mejora", "worst": "el mayor retroceso"}[end]
    out.update(kind="comparison", indicator=name, entity=who[0], polarity=polarity, scope=list(rows), result=codes,
               operation=f"{'máximo' if high else 'mínimo'} cambio entre entidades",
               data=[r["ids"][s] for r in rows.values() for s in ("old", "new")],
               derivations=[t for r in rows.values() for t in r["trace"]])
    verb = "comparten" if len(who) > 1 else "tiene"
    out["text"] = (f"{_join(who)} {verb} {words} de {c.name(name)} entre {c.old} y {c.new} "
                   f"({_moved(c, name, rows[who[0]])})")
    _expect(codes, spec, None, out, exact=True)


# ---- cocientes entre indicadores (CER-QUALITY-01) ---------------------------------------------------------------------
_TIME = frozenset(("horas", "días", "dias", "minutos", "segundos", "meses", "años"))    # la unidad entera es tiempo


def unit_kind(unit: str) -> str:
    """rate (no se divide), time (no se divide), money o count (medidas físicas y «horas trabajadas» se tratan como
    recuentos)."""
    if (unit or "").strip().casefold() in _TIME:
        return "time"
    kind = series.parse_unit(unit)["kind"]
    return "count" if kind in ("measure", "time") else kind


def magnitude(unit: str) -> int:
    """Por cuánto multiplica la escala **escrita** en una unidad de recuento («miles», «millones de casos»). El dinero no se
    convierte: se muestra en su unidad."""
    found = series.parse_unit(unit)
    return 1 if found["kind"] == "money" or found["problem"] else 10 ** found["scale"]


def scale_unknown(unit: str, per_unit: str) -> str | None:
    """Motivo por el que dos recuentos con unidades distintas no se pueden dividir: una escala que no se sabe."""
    for value in (unit, per_unit):
        found = series.parse_unit(value)
        if found["kind"] != "money" and found["problem"] and unit != per_unit:
            return f"la escala de «{value}» es ambigua ({found['problem']}): escríbala como «miles de…» o «millones de…»"
    return None


def ratio_kind(unit: str, per_unit: str):
    """«proporcion» (dinero/dinero misma unidad), «por_unidad» (cuenta/cuenta o dinero/cuenta) o None si no se puede."""
    a, b = unit_kind(unit), unit_kind(per_unit)
    if a == b == "money":
        return "proporcion" if unit == per_unit else None
    return "por_unidad" if b == "count" and a in ("money", "count") else None


def _places(*values) -> int:
    """Decimales para que la cifra menor conserve unas tres cifras significativas."""
    low = min(abs(v) for v in values if v) if any(values) else Decimal(1)
    return 0 if low >= 100 else 1 if low >= 10 else 2 if low >= 1 else 3


def _plain(word: str) -> str:
    return word.casefold().translate(str.maketrans("áéíóúü", "aeiouu"))


def one_of(name: str, proposed=None):
    """«cajero automático» para «cajeros automáticos»; None si no se puede saber sin riesgo.

    Solo se deduce cuando todas las palabras terminan en «-os» o «-as». En los demás casos quien redacta puede proponerlo, y
    solo se acepta si es el mismo nombre sin terminaciones de plural: así no cambia lo que se divide."""
    words = name.split()
    if proposed is None:
        if words and all(len(w) >= 5 and w.endswith(("os", "as")) for w in words):
            return " ".join(w[:-1] for w in words)
        return None
    offered = str(proposed).split()

    def singulars(word):
        base = _plain(word)
        return {base} | ({base[:-1]} if base.endswith("s") else set()) | ({base[:-2]} if base.endswith("es") else set()) \
            | ({base[:-3] + "z"} if base.endswith("ces") else set())

    if len(offered) != len(words) or any(_plain(a) not in singulars(b) for a, b in zip(offered, words)):
        raise SpecError(f"`per_label` debe ser «{name}» en singular, sin cambiar ninguna palabra")
    return " ".join(offered)


def _ratio(c, spec, out):
    """Cociente entre dos indicadores de la misma entidad y período. Solo aritmética: no atribuye el numerador a nada."""
    name, per = c.indicator(spec.get("indicator")), c.indicator(spec.get("per"))
    if name == per:
        raise SpecError("`indicator` y `per` deben ser distintos")
    single = one_of(c.name(per), spec.get("per_label"))
    entity = c.entity(spec.get("entity"))
    top, base = c.row(name, entity), c.row(per, entity)
    unit, per_unit = top["new"]["unit"], base["new"]["unit"]
    kind = ratio_kind(unit, per_unit)
    if kind is None or top["old"]["unit"] != unit or base["old"]["unit"] != per_unit:
        raise Insufficient(f"{name} ({unit}) y {per} ({per_unit}) no tienen unidades que se puedan dividir con sentido")
    if base["old"]["value"] <= 0 or base["new"]["value"] <= 0:
        raise Insufficient(f"{per} vale cero o es negativo: el cociente no se puede leer")
    money = unit_kind(unit) == "money"
    low = unit.strip().casefold()
    if kind == "por_unidad" and (why := scale_unknown(unit, per_unit)):
        raise Insufficient(why)
    top_mag, per_mag = magnitude(unit), magnitude(per_unit)          # escalas escritas en la unidad, nunca deducidas
    scales = {1000: "cada mil", 10 ** 6: "cada millón de", 10 ** 9: "cada mil millones de"}
    values = []
    for side in ("old", "new"):
        value = top[side]["value"] / base[side]["value"]
        if kind == "proporcion":
            value *= 100
        elif not money:
            value *= Decimal(top_mag) / Decimal(per_mag)
        values.append(value)
    group = None
    if kind == "por_unidad" and per_mag == 1:          # «0,000 MUSD por kilómetro» no dice nada
        least = min((abs(v) for v in values if v), default=Decimal(1))
        if least < Decimal("0.01"):
            factor, group = (Decimal(1000), "cada mil") if least * 1000 >= Decimal("0.01") \
                else (Decimal(1000000), "cada millón de")
            values = [v * factor for v in values]
    old, new = values
    places = 1 if kind == "proporcion" else _places(old, new)
    step = Decimal(1).scaleb(-places)
    shown = [number_policy.present_number(format(v, "f"), places) for v in (old, new)]
    fine, fine_step = (old, new), step              # lo que de verdad se escribe, con la escala de «cada mil»
    if kind == "proporcion":
        shown = [number_policy.join_unit(s, "%") for s in shown]
        label = f"{c.name(name)}{c.who(entity)} como proporción de {c.name(per)}"
    else:
        if money:
            shown = [number_policy.join_unit(s, unit) for s in shown]
            scale = scales.get(per_mag, "unidad de")
        else:
            scale = scales.get(per_mag, "unidad de") if top_mag == 1 else "unidad de"
            if scale != "unidad de":
                fine, fine_step = tuple(v * per_mag for v in values), Decimal("0.1")
                shown = [number_policy.present_number(format(v, "f"), 1) for v in fine]
            stem = low[:-1] if low.endswith("s") else low
            if _MEASURE.fullmatch(low) and (len(stem) < 3 or stem not in c.name(name).casefold()):   # «de 4,29» ¿qué?
                shown = [number_policy.join_unit(s, unit) for s in shown]
        scale = group or scale
        each = single if scale == "unidad de" and single else f"{scale} {c.name(per)}"
        label = f"{c.name(name)}{c.who(entity)} por {each}"
    for text in shown:
        c.fig._keep(text)
    difference = number_policy.quantized(new, step) - number_policy.quantized(old, step)
    direction = "up" if difference > 0 else "down" if difference < 0 else "same"
    if kind == "proporcion":
        moved = c.fig._keep(c.fig.delta(difference, name, "%"))
    else:
        moved = c.pct((new - old) / old * 100) if old else ""
    out.update(kind="computed", indicator=name, entity=entity, comparators=[per], unit=unit, operation="cociente",
               result=direction, data=[top["ids"]["old"], top["ids"]["new"], base["ids"]["old"], base["ids"]["new"]],
               derivations=top["trace"] + base["trace"])
    out["text"] = (f"{label}, sin cambio: {shown[1]}" if direction == "same" else
                   f"{label}: de {shown[0]} a {shown[1]}" + (f" ({moved})" if moved else ""))
    if money and kind == "por_unidad":
        out["text"] += " (cociente entre ambas cifras; no atribuye ese monto a cada unidad)"
    # Lo que la aritmética no puede saber: se entrega a quien revisa, no se da por resuelto.
    caveats = ["definición, alcance y población de ambas cifras no declarados en los datos",
               "confirme que numerador y denominador son del mismo tipo (flujo del período o saldo)" if kind == "proporcion"
               else "no consta si el denominador es el saldo de cierre o un promedio del período"]
    if base["old"]["value"] == base["new"]["value"]:
        caveats.append("el denominador no cambió: la variación del cociente solo repite la del numerador")
    out["caveats"] = caveats
    # Lo que se dividió, sin redondear: recalcular con las cifras ya redondeadas puede dar otro porcentaje.
    exact = lambda v: f"{v:.6f}".replace(".", ",")
    out["stat"] = {"method": "cociente de las cifras declaradas, sin redondear antes de calcular",
                   "n": 2, "params": {"antes": exact(fine[0]), "ahora": exact(fine[1]),
                                      **({"cambio %": exact((new - old) / old * 100)} if old else {})},
                   "assumptions": [], "limits": [], "periods": [c.old, c.new],
                   "observations": [f"{top[s]['value']} / {base[s]['value']}" for s in ("old", "new")]}
    note = _ratio_note(c, name, per, label, top, base, fine, fine_step, moved if kind != "proporcion" else "")
    if note:
        out["stat"]["note"] = note
    _expect(direction, spec, ("up", "down", "same"), out)


def _ratio_note(c, name, per, label, top, base, values, step, moved) -> str | None:
    """Lo que la frase del cociente puede dar a entender mal: una parte de un total se lee en porcentaje y puntos
    porcentuales, y una variación relativa calculada sin redondear no sale de las dos cifras redondeadas."""
    sides = ("old", "new")
    part = (top["new"]["unit"] == base["new"]["unit"] and unit_kind(top["new"]["unit"]) == "count"
            and all(0 <= top[s]["value"] <= base[s]["value"] for s in sides))
    if part:
        shares = [top[s]["value"] / base[s]["value"] * 100 for s in sides]
        shown = [c.fig._keep(c.fig.amount(v, "participación", "%")) for v in shares]
        gap = c.fig._keep(number_policy.present_quantity(format(shares[1] - shares[0], "f"), "pp", 1, variation=True))
        return (f"{c.name(name)} sobre {c.name(per)}: {shown[0]} en {c.old} y {shown[1]} en {c.new} ({gap}).")
    old, new = values
    rounded = [number_policy.quantized(v, step) for v in values]
    tenth = Decimal("0.1")
    if not moved or not old or not rounded[0] or number_policy.quantized((new - old) / old * 100, tenth) == \
            number_policy.quantized((rounded[1] - rounded[0]) / rounded[0] * 100, tenth):
        return None
    fine = [c.fig._keep(number_policy.present_number(format(v, "f"), 3)) for v in values]
    return (f"{label}, con tres decimales: {fine[0]} en {c.old} y {fine[1]} en {c.new}; la variación ({moved}) se calcula "
            "antes de redondear.")


def ratio_candidates(table: dict, indicators: dict, limit: int = 40) -> list:
    """Parejas cuyas unidades admiten un cociente. Que sirva para algo lo decide quien redacta."""
    units = {name: next(iter(rows.values()))["new"]["unit"] for name, rows in table.items() if rows}
    codes = {name: code for code, name in indicators.items()}
    out = []
    for top, unit in units.items():
        for per, per_unit in units.items():
            kind = ratio_kind(unit, per_unit)
            if top == per or kind is None or top not in codes or per not in codes:
                continue
            if kind == "proporcion" and unit_kind(unit) == "money" and "total" not in per.casefold():
                continue                                    # una proporción se lee contra un total
            if kind == "por_unidad" and unit_kind(unit) == "count" and unit_kind(per_unit) == "count" \
                    and any(x["indicator"] == codes[per] and x["per"] == codes[top] for x in out):
                continue                                    # el inverso ya está ofrecido
            out.append({"indicator": codes[top], "per": codes[per], "lectura": f"{top} / {per}", "tipo": kind})
    out.sort(key=lambda x: (x["tipo"] != "proporcion", x["indicator"], x["per"]))
    return out[:limit]


def _cause(c, spec, out):
    raise Insufficient("los datos registran cifras, no causas: preséntelo como hipótesis")


_MEASURE = re.compile(r"t|kg|g|km|m|m2|m²|m3|m³|l|ha|h|litros?|toneladas?|horas?|d[ií]as?|[kmgt]wh|[kt]?co2e?")
_ONE = re.compile(r"(?<![\d.,])1([\u00a0\u202f ])([a-záéíóúñ]{4,})")
_ENDINGS = (("llones", "llón"), ("ntes", "nte"), ("iones", "ión"), ("ores", "or"), ("des", "d"), ("os", "o"), ("as", "a"))


def _agree(text: str) -> str:
    """«1 incidentes» → «1 incidente». Solo con terminaciones cuyo singular no admite duda; si no, se deja como está."""
    def one(match):
        word = match[2]
        for plural, singular in _ENDINGS:
            if word.endswith(plural):
                word = word[:-len(plural)] + singular
                break
        return "1" + match[1] + word
    return _ONE.sub(one, text)


def evaluate(specs, intake: dict, table: dict, fig, indicators: dict, entities: dict, declared: dict | None = None,
             texts=(), organization: str | None = None) -> list:
    """[{id, op, status, kind, text, reason, indicator, entity, period, unit, operation, comparators, polarity, result,
    scope, data, derivations}] en el orden pedido. SpecError si una afirmación está mal formada."""
    if specs is None:
        return []
    if not isinstance(specs, list) or len(specs) > 80:
        raise SpecError("`claims` debe ser una lista de como mucho 80 afirmaciones")
    import claims_stats                                  # importa este módulo: se carga al usarlo
    context = _Context(intake, table, fig, indicators, entities, declared,
                       sum(1 for s in specs if isinstance(s, dict) and s.get("op") == "relation"), texts, organization)
    out, seen = [], set()
    for spec in specs:
        if not isinstance(spec, dict) or not _ID.fullmatch(str(spec.get("id", ""))) or spec["id"] in seen:
            raise SpecError("cada afirmación necesita un `id` único del tipo A1, A2…")
        unknown = set(spec) - _KEYS
        if unknown or spec.get("op") not in OPERATIONS:
            raise SpecError(f"{spec['id']}: " + (f"claves no reconocidas: {', '.join(sorted(unknown))}" if unknown else
                                                 f"`op` debe ser una de: {', '.join(OPERATIONS)}"))
        seen.add(spec["id"])
        item = {"id": spec["id"], "op": spec["op"], "status": "verified", "kind": "insufficient", "text": "", "reason": "",
                "indicator": None, "entity": None, "period": context.new, "unit": None, "operation": spec["op"],
                "comparators": [], "polarity": None, "result": None, "scope": [], "data": [], "derivations": []}
        try:
            (claims_stats.OPERATIONS.get(spec["op"]) or globals()["_" + spec["op"]])(context, spec, item)
        except Insufficient as exc:
            item.update(status="insufficient", kind="insufficient", text="", reason=str(exc))
        except SpecError as exc:
            raise SpecError(f"{spec['id']}: {exc}") from None
        item["text"] = _agree(item["text"])
        out.append(item)
    return out
