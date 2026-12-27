#!/usr/bin/env python3
"""Afirmaciones estadísticas: serie, proyección, relación, proporciones, descomposición y resumen entre entidades
(**[EXPERIMENTAL]**, CER-FINAL-VALIDATION).

Igual que `claims.py`: el redactor pide qué calcular, el motor decide si el método se aplica y escribe la frase. Cada una
deja además un registro `stat` (método, tamaño, parámetros, supuestos y límites) que va al mapa de evidencia y a la hoja de
revisión. Un resultado calculado no es una interpretación ni una recomendación, y ninguno atribuye causas.
"""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal

import claims
import number_policy
import pageplan
import series as series_mod
import stats_core as stats
import txt_intake

WHAT = ("cumulative", "cagr", "streak", "trend", "peak", "low", "acceleration", "yoy", "average", "moving_average",
        "anomaly", "seasonality")
_MONTHS = txt_intake._MONTHS


# ---- utilidades -------------------------------------------------------------------------------------------------------
def _num(c, value, places: int) -> str:
    return c.fig._keep(number_policy.present_number(format(Decimal(str(value)), "f"), places))


def _coef(c, value: float) -> str:
    """Coeficiente con signo «−» (no entre paréntesis, que aquí se leería como otra cosa)."""
    shown = number_policy.present_number(format(Decimal(str(abs(value))), "f"), 2)
    return c.fig._keep(("−" if value < 0 and shown not in ("0,00", "<0,01") else "") + shown)


SENTENCE = 269          # una frase calculada cabe sola en una frase del informe (límite de la frase menos su punto)


def _fit(core: str, extras: list) -> tuple:
    """(frase, lo que no cupo). Lo que no cabe no se pierde: pasa a la nota de cálculo que el motor imprime."""
    text, left = core, []
    for extra in extras:
        if not left and len(text) + 2 + len(extra) <= SENTENCE:
            text += "; " + extra
        else:
            left.append(extra)
    return text, left


def _count(c, value: int) -> str:
    return c.fig._keep(str(value))


def _amount(c, value, name, unit) -> str:
    return c.fig.amount(Decimal(str(value)), name, unit)


def _change(c, value, name, unit) -> str:
    return c.fig.delta(Decimal(str(value)), name, unit)


def _p(c, p: float) -> str:
    return c.fig._keep("p < 0,001" if p < 0.001 else "p = " + number_policy.present_number(format(Decimal(str(p)), "f"), 3))


SEAL = "d2"      # formato de la huella de una declaración; las anteriores (sin prefijo) solo identificaban cifras


def _declaration(c, spec, out, about: str, *, operation: str, roles: list, entities: list, periods: list, universe: str,
                 values: list, transforms: str):
    """La declaración de una persona que respalda un supuesto de independencia, o None. El motor no puede comprobarlo: una
    frase del plan no basta. La declaración queda ligada a **lo que se declara**: conceptos (nombre, unidad, «mejor»,
    composiciones y papel de cada indicador), universo (entidades y emisor), períodos, cifras, operación, transformaciones y
    la fuente identificada (título, archivo y contenido de los archivos). Si algo cambia, deja de valer."""
    names = [name for _role, name in roles]
    plain = {txt_intake.plain(n) for n in names}
    sources = {s["id"]: (s["title"] or "", s["file"]) for s in c.intake["sources"]}
    rows = sorted([o["entity"], o["indicator"], str(o["period"][2]), format(o["value"], "f"), o["unit"],
                   o.get("polarity") or "", *sources.get(o["source"], ("", ""))]
                  for o in txt_intake.all_observations(c.intake)
                  if o["indicator"] in names and o["entity"] in entities and str(o["period"][2]) in periods)
    sets = [[x["total"], x["parts"], x.get("signs") or []] for x in c.intake.get("compositions") or []
            if plain & {txt_intake.plain(n) for n in [x["total"], *x["parts"]]}]
    files = sorted([name, hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()] for name, raw in c.texts)
    owner = c.organization if txt_intake.OWN in entities else None
    sealed = [SEAL, spec.get("op"), spec.get("what"), operation, roles, entities, owner, periods, values, transforms, rows,
              sets, files]
    digest = hashlib.sha256(json.dumps(sealed, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    digest = f"{SEAL}-{digest}"
    # lo mismo que se sella, a la vista de quien declara
    who = [(c.organization or "la organización del informe") if e == txt_intake.OWN else e for e in entities]
    scope = [["Cálculo", operation]]
    scope += [[role, f"{name} (unidad: {', '.join(dict.fromkeys(r[4] for r in rows if r[1] == name))})"]
              for role, name in roles]
    scope += [["Entidad", ", ".join(who)], ["Universo", universe],
              ["Períodos", ", ".join(periods) if len(periods) <= 6 else f"{periods[0]} a {periods[-1]} ({len(periods)})"],
              ["Cifras", "; ".join(": ".join(v) for v in values)], ["Transformaciones", transforms]]
    scope += [["Composición declarada", f"{total} = {' + '.join(parts)}"] for total, parts, _signs in sets]
    scope += [["Fuente", f"{title or 'sin título declarado'} · archivo {name}"]
              for title, name in dict.fromkeys((r[6], r[7]) for r in rows)]
    scope += [["Contenido de los archivos", "; ".join(f"{name} {sha[:12]}" for name, sha in files)]] if files else []
    out["assumption"] = {"claim": spec["id"], "digest": digest, "about": about, "scope": scope, "declared": None}
    found = c.declared.get(spec["id"])
    if found and found.get("digest") == digest:
        out["assumption"]["declared"] = {k: found[k] for k in ("population", "trial", "source")}
    return out["assumption"]["declared"]


# Por qué no hay prueba de tendencia cuando no se detecta dependencia pero tampoco se puede juzgar (RA-05).
_NO_TEST = {"corta": "con menos de {minimum} períodos no se puede revisar si cada valor depende de los anteriores",
            "irregular": "faltan períodos y no se puede revisar si cada valor depende de los anteriores",
            "constante": "la recta lo explica todo y no queda variación con la que revisar la dependencia"}


def _declared_text(found: dict) -> str:
    return (f"independencia declarada por una persona, no comprobada por el motor (población: {found['population']}; "
            f"unidad: {found['trial']}; fuente del supuesto: {found['source']})")


def _points(c, name, entity) -> list:
    points = c.series.get((entity, name))
    if not points:
        raise claims.Insufficient(f"no hay una serie de {name} con unidad constante para {entity}")
    return points


def _proportion(c, part, total, entity) -> list:
    """La serie `part` / `total` en porcentaje, sin redondear."""
    top, base = _points(c, part, entity), _points(c, total, entity)
    if claims.unit_kind(top[0]["unit"]) != "count":
        raise claims.Insufficient(f"{part} no es un recuento: la proporción sobre {total} no se puede leer")
    try:
        return series_mod.proportion(top, base)
    except stats.NotApplicable as exc:
        raise claims.Insufficient(f"{part} sobre {total}: {exc}") from None


def part_pairs(series: dict, entity) -> list:
    """(parte, total) entre los recuentos de una entidad. Que las cifras lo permitan no prueba que lo sea."""
    names = [n for (e, n), pts in series.items() if e == entity and claims.unit_kind(pts[0]["unit"]) == "count"]
    return [(a, b) for a in names for b in names
            if a != b and series_mod.is_part(series[(entity, a)], series[(entity, b)])]


def _series(c, name, entity, total=None):
    points = _proportion(c, name, total, entity) if total else _points(c, name, entity)
    if len(points) < 3:
        raise claims.Insufficient(f"{name} tiene {len(points)} períodos: con dos se describe una variación (use `change`)")
    return points, series_mod.analyze(points, points[-1]["unit"])


def _period(point_or_text) -> str:
    return point_or_text if isinstance(point_or_text, str) else point_or_text["period"][2]


def _join(names: list) -> str:
    return claims._join(names)


def _out(c, out, name, entity, points, result, text, method, *, assumptions=(), limits=(), params=None, n=None, unit=None):
    ids = [p["id"] for p in points if p.get("id")]
    shown = [f"{p['operands'][0]} / {p['operands'][1]}" if "operands" in p else format(p["value"], "f") for p in points]
    out.update(kind="computed", indicator=name, entity=entity, result=result, data=ids,      # toda la evidencia se sella
               unit=unit if unit is not None else (points[-1]["unit"] if points else None), text=text,
               stat={"method": method, "n": n if n is not None else len(points), "params": params or {},
                     "assumptions": list(assumptions), "limits": list(limits),
                     "periods": [p["period"][2] for p in points],
                     "observations": shown})


def _season_name(kind: str, part: int) -> str:
    if kind == "month":
        return _MONTHS[part - 1]
    return f"{'T' if kind == 'quarter' else 'S'}{part}"


# ---- serie de varios períodos --------------------------------------------------------------------------------------------
def _series_claim(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    what = spec.get("what")
    if what not in WHAT:
        raise claims.SpecError("`what` debe ser uno de: " + ", ".join(WHAT))
    total = c.indicator(spec.get("total")) if spec.get("total") else None
    if total == name:
        raise claims.SpecError("`indicator` y `total` deben ser distintos")
    points, data = _series(c, name, entity, total)
    unit, who = data["unit"], c.who(entity)
    low = f"la proporción de {c.name(name)} sobre {c.name(total)}" if total else c.name(name)
    if total:
        out["comparators"] = [total]
    n, chrono = data["n"], data["chronology"]
    span = f"entre {data['cumulative']['from']} y {data['cumulative']['to']}"
    limits = [] if chrono["regular"] else [f"faltan {_count(c, len(chrono['missing']))} períodos; no se interpolan"]
    out["operation"] = f"serie:{what}"

    if what == "cumulative":
        total = data["cumulative"]
        moved = c.pct(total["rel"]) if total["rel"] is not None else _change(c, total["delta"], name, unit)
        first, last = points[0], points[-1]
        text = (f"{low}{who}: de {_amount(c, first['value'], name, unit)} en {total['from']} a "
                f"{_amount(c, last['value'], name, unit)} en {total['to']} ({moved})")
        result = "up" if total["delta"] > 0 else "down" if total["delta"] < 0 else "same"
        _out(c, out, name, entity, [first, last], result, text, "último menos primer período",
             limits=limits + ["no describe lo ocurrido entre ambos extremos"])
        claims._expect(result, spec, ("up", "down", "same"), out)
    elif what == "cagr":
        if "cagr" not in data:
            raise claims.Insufficient(data["abstentions"]["cagr"])
        growth = data["cagr"]
        text = (f"{low}{who} creció a una tasa anual compuesta de {c.pct(growth['value'])} entre {growth['from']} y "
                f"{growth['to']}")
        _out(c, out, name, entity, [points[0], points[-1]], "up" if growth["value"] > 0 else "down", text,
             "tasa anual compuesta (CAGR)", params={"años": str(growth["years"])},
             limits=["resume el recorrido como si el ritmo fuera constante; no es el promedio de las variaciones anuales"])
    elif what == "streak":
        if "streak" not in data:
            raise claims.Insufficient(f"{name} no sube ni baja en todos los pasos de una serie completa")
        run = data["streak"]
        verb = "subió" if run["direction"] == "up" else "bajó"
        text = f"{low}{who} {verb} en los {_count(c, run['steps'])} pasos consecutivos {span}"
        _out(c, out, name, entity, points, run["direction"], text, "signo de cada paso contiguo",
             limits=["una racha descriptiva; no es una prueba de tendencia ni permite proyectar"])
        claims._expect(run["direction"], spec, ("up", "down"), out)
    elif what == "trend":
        if "trend" not in data:
            raise claims.Insufficient(data["abstentions"]["trend"])
        trend = data["trend"]
        slope = _change(c, Decimal(str(trend["slope"])), name, unit)
        lags = ", ".join(f"retardo {k}: {_coef(c, v)}" for k, v in sorted(trend["acf"].items()))
        joint = "".join(f"; Ljung–Box hasta el retardo {t['lags']}: {'con' if t['p_value'] < 0.05 else 'sin'} señal"
                        for t in trend["check"]["portmanteau"])
        independence = ("Mann–Kendall supone observaciones independientes; autocorrelación de los residuos: "
                        + (f"{lags} (límite orientativo {_coef(c, trend['r1_limit'])}){joint}" if lags else
                           "no se pudo revisar")
                        + "; pasar esta revisión no demuestra independencia")
        blocked = trend["abstain"]
        periods = [p["period"][2] for p in points]
        found = None if trend["dependent"] or blocked else _declaration(
            c, spec, out, f"las observaciones de {low}{who} son independientes aparte de la tendencia",
            operation="prueba de tendencia de Mann–Kendall (valor p)",
            roles=[["Indicador", name]] + ([["Total de la proporción", total]] if total else []), entities=[entity],
            periods=periods, universe=f"las {n} observaciones de {low}{who}, de {periods[0]} a {periods[-1]}",
            values=[[p["period"][2], " de ".join(format(x, "f") for x in p["operands"]) if "operands" in p else
                     format(p["value"], "f")] for p in points],
            transforms=("proporción indicador/total de cada período en %, sin redondear; " if total else "cifras declaradas; ")
            + "recta de mínimos cuadrados y diagnóstico de sus residuos; prueba sobre la serie")
        way = "up" if trend["slope"] > 0 else "down" if trend["slope"] < 0 else "none"
        head = f"{low}{who}: en {_count(c, n)} períodos la pendiente media es {slope} por {trend['per']}"
        if trend["dependent"]:
            text = (f"{head}; cada valor depende de los anteriores, así que la prueba de tendencia no permite darle un valor "
                    "p fiable")
        elif blocked:
            why = _NO_TEST[blocked].format(minimum=_count(c, series_mod.DEPENDENCE_MIN))  # cifra del motor: tiene origen
            text = f"{head}; es una descripción, sin prueba de tendencia: {why}"
        elif not found:
            text = f"{head}; es una descripción, sin prueba de tendencia: no consta que las observaciones sean independientes"
        elif trend["direction"] == "none":
            text = (f"{low}{who}: sin una tendencia estadísticamente distinguible en {_count(c, n)} períodos "
                    f"({trend['method'].split(',')[0]}, {_p(c, trend['p_value'])})")
        else:
            way = "creciente" if trend["direction"] == "up" else "decreciente"
            text = (f"{low}{who} muestra una tendencia {way} en {_count(c, n)} períodos ({trend['method'].split(',')[0]}, "
                    f"{_p(c, trend['p_value'])}; pendiente media {slope} por {trend['per']})")
        tested = bool(found)
        result = trend["direction"] if tested else way                # sin prueba, solo el signo de la pendiente
        _out(c, out, name, entity, points, result, text,
             trend["method"] if tested else "pendiente por mínimos cuadrados, sin inferencia",
             params={"pendiente": "mínimos cuadrados", **({"umbral": "p < 0,05"} if tested else {})},
             assumptions=[independence] + ([_declared_text(found)] if tested else []),
             limits=limits + ["una tendencia pasada no garantiza el comportamiento futuro"])
        claims._expect(result, spec, ("up", "down", "none"), out)
    elif what in ("peak", "low"):
        hits = data["peak" if what == "peak" else "low"]
        word = "máximo" if what == "peak" else "mínimo"
        text = (f"{low}{who}: {word} de la serie en {_join([_period(p) for p in hits])} "
                f"({_amount(c, hits[0]['value'], name, unit)})")
        _out(c, out, name, entity, points, [_period(p) for p in hits], text, word, limits=limits)
    elif what == "acceleration":
        if "acceleration" not in data:
            raise claims.Insufficient("los dos últimos pasos no van en el mismo sentido o la serie tiene huecos")
        acc = data["acceleration"]
        shown = [c.pct(v) if acc["measure"] == "rel" else _change(c, v, name, unit) for v in (acc["now"], acc["before"])]
        rising = data["steps"][-1]["delta"] > 0
        noun = "el alza" if rising else "la caída"
        verb = {"accelerating": "se aceleró", "slowing": "se frenó", "steady": "mantuvo su ritmo"}[acc["state"]]
        text = f"{noun} de {low}{who} {verb}: {shown[0]} en el último paso frente a {shown[1]} en el anterior"
        _out(c, out, name, entity, points[-3:], acc["state"], text, "comparación de los dos últimos pasos contiguos",
             limits=["dos pasos no establecen un patrón"])
        claims._expect(acc["state"], spec, ("accelerating", "slowing", "steady"), out)
    elif what == "yoy":
        if not data.get("yoy"):
            raise claims.Insufficient("no hay un período equivalente del año anterior (o la serie es anual)")
        step = data["yoy"][-1]
        moved = c.pct(step["rel"]) if step["rel"] is not None else _change(c, step["delta"], name, unit)
        text = f"{low}{who} en {step['to']} frente a {step['from']}: {moved}"
        used = [p for p in points if p["period"][2] in (step["from"], step["to"])]
        result = "up" if step["delta"] > 0 else "down" if step["delta"] < 0 else "same"
        _out(c, out, name, entity, used, result, text, "comparación con el mismo período del año anterior")
        claims._expect(result, spec, ("up", "down", "same"), out)
    elif what == "average":
        if unit == "%":
            raise claims.Insufficient("el promedio simple de porcentajes no pondera por su base: use el acumulado o cada período")
        text = f"{low}{who} promedió {_amount(c, data['mean'], name, unit)} en los {_count(c, n)} períodos observados {span}"
        _out(c, out, name, entity, points, str(data["mean"]), text, "media aritmética de los períodos", limits=limits)
    elif what == "moving_average":
        if "moving_average" not in data:
            raise claims.Insufficient(data["abstentions"]["moving_average"])
        window = data["moving_average"]["window"]
        first, last = data["moving_average"]["values"][0], data["moving_average"]["values"][-1]
        text = (f"la media móvil de {_count(c, window)} períodos de {low}{who} pasó de {_amount(c, first['value'], name, unit)} "
                f"({first['period']}) a {_amount(c, last['value'], name, unit)} ({last['period']})")
        _out(c, out, name, entity, points, str(last["value"]), text, "media móvil", params={"ventana": window},
             limits=["suaviza los cambios recientes: no sustituye a los valores observados"])
    elif what == "anomaly":
        if "anomalies" not in data:
            raise claims.Insufficient(data["abstentions"]["anomaly"])
        found = data["anomalies"]
        if found:
            step = max(found, key=lambda s: abs(s["score"]))
            what_change = "interanual " if data["anomaly_basis"] == "interanual" else ""
            text = (f"el cambio {what_change}de {low}{who} entre {step['from']} y {step['to']} "
                    f"({_change(c, step['delta'], name, unit)}) es inusual frente al resto de la serie: conviene verificar su origen")
        else:
            text = f"ningún cambio entre períodos de {low}{who} es inusual frente al resto de la serie"
        _out(c, out, name, entity, points, [f"{s['from']}→{s['to']}" for s in found], text,
             f"z modificado (MAD) sobre los cambios {data['anomaly_basis']}", params={"umbral": "3,5"},
             limits=["una señal para investigar: no indica error, fraude ni problema"])
    elif what == "seasonality":
        season = data["seasonality"]
        if season is None:
            raise claims.Insufficient(data["abstentions"]["seasonality"])
        if season["recurrent"]:
            parts = []
            if season["peak"]:
                parts.append(f"el máximo en {_season_name(chrono['class'], season['peak'])}")
            if season["low"]:
                parts.append(f"el mínimo en {_season_name(chrono['class'], season['low'])}")
            text = (f"{low}{who} repite {_join(parts)} (respecto de su recta de tendencia) en los "
                    f"{_count(c, season['cycles'])} años completos")
        else:
            text = f"{low}{who} no muestra un patrón estacional recurrente en {_count(c, season['cycles'])} años completos"
        _out(c, out, name, entity, points, "recurrent" if season["recurrent"] else "none", text,
             "posición del año con el máximo y el mínimo, tras quitar la recta de tendencia",
             params={"ciclos": season["cycles"]},
             limits=["pocos ciclos: es un patrón observado, no una estacionalidad demostrada"])


# ---- proyecciones y escenarios ------------------------------------------------------------------------------------------
def _horizon(spec) -> int:
    value = spec.get("horizon", 1)
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise claims.SpecError("`horizon` es un número entero de períodos (1, 2…)")
    return value


def _forecast(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    points = _points(c, name, entity)
    unit = points[-1]["unit"]
    try:
        model = series_mod.forecast(points, _horizon(spec))
    except stats.NotApplicable as exc:
        raise claims.Insufficient(str(exc)) from None
    target = model["projection"][-1]
    error_unit = "pp" if unit == "%" else unit
    how = model["method_name"] if model["beats_naive"] else "repite el último valor: ningún otro método lo mejora"
    text = (f"proyección de referencia de {c.name(name)}{c.who(entity)} para {target['period']}: "
            f"{_amount(c, target['value'], name, unit)} ({how}; error medio fuera de muestra "
            f"{_amount(c, model['mae'], name, error_unit)} en {_count(c, model['tests'])} contrastes)")
    out["operation"] = "proyección"
    _out(c, out, name, entity, points, str(target["value"]), text, model["method_name"],
         params={"horizonte": model["horizon"], "contrastes": model["tests"]}, assumptions=model["assumptions"],
         limits=["es una proyección, no un hecho", "el error observado no es un intervalo de confianza"])
    out["projection"] = model


def _scenario(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    points = _points(c, name, entity)
    unit = points[-1]["unit"]
    try:
        model = series_mod.scenarios(points, _horizon(spec))
    except stats.NotApplicable as exc:
        raise claims.Insufficient(str(exc)) from None
    ends = [case["values"][-1] for case in model["cases"]]
    values = sorted(e["value"] for e in ends)
    text = (f"escenarios condicionados de {c.name(name)}{c.who(entity)} para {ends[0]['period']}: de "
            f"{_amount(c, values[0], name, unit)} a {_amount(c, values[-1], name, unit)} si se repitiera la menor o la mayor "
            f"variación observada entre períodos; con la variación media, {_amount(c, ends[1]['value'], name, unit)}")
    out["operation"] = "escenario"
    _out(c, out, name, entity, points, str(ends[1]["value"]), text, "repetición de variaciones observadas",
         params={"horizonte": model["horizon"]}, assumptions=[model["condition"]],
         limits=["no es un pronóstico ni asigna probabilidades"])
    out["scenarios"] = model


# ---- relación entre dos indicadores --------------------------------------------------------------------------------------
def txt_intake_points(c, name, entity):
    return (c.series or {}).get((entity, name)) or []


def _relation(c, spec, out):
    first, second = c.indicator(spec.get("indicator")), c.indicator(spec.get("per"))
    if first == second:
        raise claims.SpecError("`indicator` y `per` deben ser distintos")
    entity = c.entity(spec.get("entity"))
    total = c.indicator(spec.get("total")) if spec.get("total") else None
    if total and total in (first, second):
        raise claims.SpecError("`total` es el total de `per`: debe ser un tercer indicador")
    a = _points(c, first, entity)
    b = _proportion(c, second, total, entity) if total else _points(c, second, entity)
    other = f"la proporción de {c.name(second)} sobre {c.name(total)}" if total else c.name(second)
    try:
        model = series_mod.relation(a, b)
    except stats.NotApplicable as exc:
        raise claims.Insufficient(str(exc)) from None
    levels, changes = model["levels"], model["changes"]
    product, resembles = None, False
    for third in () if total else c.indicators.values():
        points = txt_intake_points(c, third, entity)
        if third not in (first, second) and points:
            trio = {first: a, second: b, third: points}
            product = series_mod.product_factor(trio)
            if product in (first, second):
                factors = [n for n in (first, second, third) if n != product]
                break
            product = None
            resembles = resembles or series_mod.product_hint(trio) in (first, second)
    subject = f"{c.name(first)} y {other}{c.who(entity)}"
    step = "cambios interanuales" if model["lag"] > 1 else "pasos"
    r = _coef(c, levels["r"])
    swing = changes.get("without") if changes.get("influential") else None
    alone = None
    if swing:                                    # el coeficiente de los cambios se sostiene en un solo paso
        alone = (f"de {c.fig._keep(swing['from'])} a {c.fig._keep(swing['to'])}", _coef(c, swing["r"]))
    said = False                                 # ¿la frase ya advierte que todo depende de una observación?
    if product:
        text = (f"{c.name(first)} y {c.name(second)}{c.who(entity)} están ligados por construcción: "
                f"{c.name(product)} equivale a {c.name(factors[0])} por {c.name(factors[1])}, de modo que su asociación es "
                "aritmética y no es un hallazgo")
        kind = "mechanical"
    elif "r" not in changes:
        text = f"{subject}: coeficiente {r} en {_count(c, model['n'])} períodos; no hay cambios suficientes para descartar una tendencia común"
        kind = "unclear"
    elif "single_step" in changes:
        only = changes["single_step"]
        span = c.fig._keep(f"de {only['from']} a {only['to']}")
        text = (f"{subject}: toda la variación conjunta está en un solo paso, {span}; sin él no queda variación, así que no "
                "se puede afirmar ni descartar una asociación")
        kind, said = "unclear", True
    elif "sparse" in changes:
        text = (f"{subject}: casi todos los pasos son iguales y solo {_count(c, changes['sparse'])} se apartan; con tan poco "
                "movimiento no se puede afirmar ni descartar una asociación")
        kind, said = "unclear", True
    elif abs(levels["r"]) >= 0.5 and (abs(changes["r"]) < 0.3 or swing and abs(swing["r"]) < 0.3):
        dr = _coef(c, changes["r"])
        if alone:
            text = (f"{subject} comparten tendencia (coeficiente {r}); el de sus cambios ({dr}) depende de un solo paso, "
                    f"{alone[0]}: sin él es {alone[1]}")
            said = True
        else:
            text = (f"{subject} comparten tendencia (coeficiente {r}), pero no sus cambios de un período a otro "
                    f"(coeficiente {dr}): no indica relación directa")
        kind = "common_trend"
    elif swing and (swing["r"] * changes["r"] <= 0 or abs(swing["r"]) < 0.6 <= abs(changes["r"])):
        text = (f"{subject}: el coeficiente de sus cambios ({_coef(c, changes['r'])} en {_count(c, changes['n'])} {step}) "
                f"depende de un solo paso, {alone[0]}: sin él es {alone[1]}; no sostiene una asociación")
        kind, said = "none", True
    elif abs(changes["r"]) >= 0.6 and changes.get("joint"):
        pair = changes["joint"]
        spans = " y ".join(c.fig._keep(f"de {s['from']} a {s['to']}") for s in (pair["first"], pair["second"]))
        text = (f"{subject}: el coeficiente de sus cambios ({_coef(c, changes['r'])}) descansa en dos pasos, {spans}; sin "
                f"ellos es {_coef(c, pair['r'])}: no sostiene una asociación")
        kind, said = "none", True
    elif abs(changes["r"]) >= 0.6 and changes["p_value"] < 0.01:        # criterio de prudencia del proyecto, no una prueba
        way = "en el mismo sentido" if changes["r"] > 0 else "en sentido contrario"
        text = (f"los cambios de {subject} se mueven {way} (coeficiente {_coef(c, changes['r'])} en "
                f"{_count(c, changes['n'])} {step}); es una asociación exploratoria, no una causa")
        kind = "associated"
    else:
        weak = ("sin una asociación clara entre sus cambios" if abs(changes["r"]) < 0.5 else
                "la coincidencia entre sus cambios no basta para sostener una asociación")
        text = f"{subject}: {weak} (coeficiente {_coef(c, changes['r'])} en {_count(c, changes['n'])} {step})"
        kind = "none"
    limits = ["correlación no es causalidad", "posibles variables de confusión no observadas",
              "si se examinan varios pares, alguna asociación puede aparecer por azar"]
    extras = []
    if levels["influential"] or changes.get("influential"):
        limits.append("sensible a una sola observación")
        if not said:
            extras.append(f"sin el paso {alone[0]} es {alone[1]}" if alone else
                          "el resultado cambia mucho al quitar una sola observación")
    if model["unpaired"]:
        limits.append(f"{model['unpaired']} períodos sin pareja quedaron fuera")
    caveats = []                                    # advertencias que van siempre a la nota de cálculo
    if changes.get("dependent"):
        caveats.append("los cambios dependen de los anteriores, así que el coeficiente solo describe")
    if resembles:
        caveats.append("uno se parece al producto de otros dos indicadores, pero sus unidades no documentan esa identidad")
    if c.pairs > 1:
        caveats.append(f"se examinaron {_count(c, c.pairs)} pares y alguno puede coincidir por azar")
    limits += caveats
    if not total and kind != "mechanical":          # una cantidad que es parte de otra no habla de su proporción
        for part, whole in part_pairs(c.series, entity):
            if part in (first, second) and whole not in (first, second):
                extras.append(f"se mide la cantidad de {c.name(part)}, no su proporción sobre {c.name(whole)}")
                break
    text, left = _fit(text, extras)
    note = None
    if kind != "mechanical":                        # todo coeficiente y toda abstención tienen un destino visible
        note = f"Cálculo de {subject}: Pearson {r} en niveles ({_count(c, model['n'])} períodos)"
        if "r" not in changes:
            note += f"; sin coeficiente de los cambios porque {changes['abstention']}"
            if levels["influential"]:
                note += "; el de niveles cambia mucho al quitar una sola observación"
        elif "single_step" in changes or "sparse" in changes:
            note += "; refleja unos pocos saltos y no se informa coeficiente de los cambios"
        else:
            note += (f" y {_coef(c, changes['r'])} en sus cambios ({_count(c, changes['n'])} {step}; Spearman "
                     f"{_coef(c, changes['rho'])})")
            if alone:
                note += f"; sin el paso {alone[0]}, {alone[1]}"
        note += "".join(f"; {x}" for x in [*left, *caveats]) + ". Correlación no es causa."
    out["operation"] = "correlación"
    _out(c, out, first, entity, a, kind, text, "Pearson y Spearman en niveles y en primeras diferencias",
         params={"pearson_niveles": round(levels["r"], 4), "spearman_niveles": round(levels["rho"], 4),
                 "pearson_cambios": round(changes["r"], 4) if "r" in changes else None,
                 **({"sin_el_paso": f"{swing['from']} a {swing['to']}", "pearson_cambios_sin_el_paso": round(swing["r"], 4)}
                    if swing else {})},
         assumptions=levels["assumptions"], limits=limits, n=model["n"])
    if note:
        out["stat"]["note"] = note
    out["data"] = [i for i in model["ids"] if i]                    # IA-02: sin recortes
    claims._expect(kind, spec, ("associated", "common_trend", "none", "unclear", "mechanical"), out)


# Unidades que cuentan casos sueltos: solo con ellas la cifra declarada es un tamaño de muestra.
_CASES = frozenset((
    "casos personas clientes encuestados respuestas encuestas unidades piezas transacciones operaciones solicitudes "
    "reclamos pedidos envíos envios cuentas registros pacientes estudiantes trabajadores empleados visitas tickets "
    "incidentes muestras ensayos inspecciones contratos créditos creditos vuelos viajes entregas").split())


# ---- proporciones (recuentos) --------------------------------------------------------------------------------------------
def _rate(c, spec, out):
    success, total = c.indicator(spec.get("success")), c.indicator(spec.get("total"))
    entity = c.entity(spec.get("entity"))
    other = spec.get("reference")
    a, b = c.row(success, entity), c.row(total, entity)
    if claims.unit_kind(a["new"]["unit"]) != "count" or a["new"]["unit"] != b["new"]["unit"]:
        raise claims.Insufficient(f"{success} y {total} deben ser recuentos en la misma unidad")
    if other is not None:
        if other not in c.entities or c.entities[other] == entity:
            raise claims.SpecError("`reference` debe ser otra entidad (E1…)")
        label = c.entities[other]
        groups = [(entity, a["new"], b["new"], a["ids"]["new"], b["ids"]["new"]),
                  (label, c.row(success, label)["new"], c.row(total, label)["new"], c.row(success, label)["ids"]["new"],
                   c.row(total, label)["ids"]["new"])]
        period = c.new
    else:
        groups = [(c.old, a["old"], b["old"], a["ids"]["old"], b["ids"]["old"]),
                  (c.new, a["new"], b["new"], a["ids"]["new"], b["ids"]["new"])]
        period = c.new
    for label, part, whole, *_ids in groups:                     # siempre, se pida o no inferencia
        if not whole["value"]:
            raise claims.Insufficient(f"en {label}, {total} es cero y {success} es {part['value']}: la proporción no está "
                                      "definida")
        if not 0 <= part["value"] <= whole["value"]:
            raise claims.Insufficient(f"en {label}, {success} ({part['value']}) no es una parte de {total} "
                                      f"({whole['value']}): no es una proporción; compare las cifras o use `ratio`")
    shares = [c.fig._keep(c.fig.amount(g[1]["value"] / g[2]["value"] * 100, "participación", "%")) for g in groups]
    exact = [g[1]["value"] / g[2]["value"] for g in groups]
    change = (exact[1] - exact[0]) * 100
    diff = c.fig._keep(number_policy.present_quantity(format(change, "f"), "pp", 1, variation=True))
    subject = f"{c.name(success)} sobre {c.name(total)}{c.who(entity) if other is None else ''}"
    text = f"{subject}: {shares[0]} en {groups[0][0]} y {shares[1]} en {groups[1][0]} ({diff})"
    values = [g[i]["value"] for g in groups for i in (1, 2)]
    result, why = None, None
    if spec.get("sample") is None:
        why = ("sin intervalo ni prueba: no se declaró que los casos sean una muestra independiente (un recuento completo "
               "no tiene error de muestreo)")
    elif spec["sample"] != "independent":
        raise claims.SpecError("`sample` solo admite «independent»")
    elif a["new"]["unit"].strip().casefold() not in _CASES:
        why = (f"sin intervalo: «{a['new']['unit']}» no es un recuento de casos individuales, así que la cifra no es el "
               "tamaño de la muestra")
    elif any(v != v.to_integral_value() for v in values):
        why = "sin intervalo: hay cifras no enteras, que no son recuentos de casos"
    else:
        compared = [entity] + ([groups[1][0]] if other else [])
        when = [str(c.new)] if other else [str(c.old), str(c.new)]
        who = " y ".join((c.organization or "la organización del informe") if e == txt_intake.OWN else e for e in compared)
        found = _declaration(
            c, spec, out, f"cada caso de {total} es independiente y {success} es un subconjunto de esos casos",
            operation="comparación de dos proporciones de grupos independientes (prueba e intervalo del 95 %)",
            roles=[["Éxito (numerador)", success], ["Total (denominador y universo)", total]], entities=compared,
            periods=when, universe=f"los casos de «{total}» de {who} en {' y '.join(when)}",
            values=[[str(g[0]), f"{g[1]['value']} de {g[2]['value']}"] for g in groups],
            transforms="cociente éxito/total sin redondear en cada grupo; diferencia en puntos porcentuales; z de dos "
                       "proporciones o Fisher exacta e intervalo de Newcombe sobre los recuentos")
        if not found:
            why = ("sin intervalo ni prueba: que el plan diga que la muestra es independiente no lo acredita; hace falta "
                   "la declaración de una persona en la hoja de revisión")
        else:
            try:
                result = stats.two_proportions(groups[1][1]["value"], groups[1][2]["value"], groups[0][1]["value"],
                                               groups[0][2]["value"])
            except stats.NotApplicable as exc:
                raise claims.Insufficient(str(exc)) from None
    limits = ["el tamaño del efecto y su importancia para el negocio son un juicio aparte",
              "el motor no puede comprobar que los éxitos sean un subconjunto del total"]
    if result:
        low, high = (c.fig._keep(number_policy.present_quantity(format(Decimal(str(v * 100)), "f"), "pp", 1, variation=True))
                     for v in (result["low"], result["high"]))
        verdict = ("difícil de atribuir solo al azar de la muestra" if result["p_value"] < 0.05 else
                   "compatible con la variación normal de una muestra de este tamaño")
        text += (f"; si cada caso es independiente, intervalo del {c.fig._keep('95 %')}: {low} a {high}, {verdict}")
        outcome = "different" if result["p_value"] < 0.05 else "unclear"
        method, assumptions = result["method"], [_declared_text(found), *result["assumptions"]]
        limits.insert(0, "no rechazar la diferencia no demuestra que las proporciones sean iguales")
    else:
        outcome = "up" if change > 0 else "down" if change < 0 else "same"
        method, assumptions = "proporciones declaradas, sin inferencia", []
        limits.insert(0, why)
    out.update(kind="computed", indicator=success, entity=entity, comparators=[total] + ([groups[1][0]] if other else []),
               period=period, unit="pp", operation="proporciones", result=outcome,
               data=[g[3] for g in groups] + [g[4] for g in groups], text=text,
               stat={"method": method, "n": [str(groups[0][2]["value"]), str(groups[1][2]["value"])],
                     "params": {"diferencia en pp": f"{change:.6f}".replace(".", ","),
                                **({"p": round(result["p_value"], 6)} if result else {})},
                     "assumptions": assumptions, "limits": limits,
                     "periods": [c.old, c.new] if other is None else [c.new],
                     "observations": [f"{g[1]['value']}/{g[2]['value']}" for g in groups]})
    claims._expect(out["result"], spec, ("different", "unclear", "up", "down", "same"), out)


# ---- dos períodos concretos de la serie ------------------------------------------------------------------------------------
def _between(c, spec, out):
    name, entity = c.indicator(spec.get("indicator")), c.entity(spec.get("entity"))
    per = c.indicator(spec.get("per")) if spec.get("per") else None
    wanted = [spec.get("from"), spec.get("to")]
    if per == name or not all(isinstance(x, str) and x for x in wanted) or wanted[0] == wanted[1]:
        raise claims.SpecError("`from` y `to` son dos períodos distintos de la serie, y `per`, otro indicador")

    def pick(points):
        found = []
        for label in wanted:
            hit = [p for p in points if p["period"][2] == label]
            if not hit:
                raise claims.Insufficient(f"el período «{label}» no está en la serie")
            found.append(hit[0])
        return found

    points, who, low = _points(c, name, entity), c.who(entity), c.name(name)
    first, last = pick(points)
    exact = lambda v: f"{v:.6f}".replace(".", ",")
    base_ids, operands = [], [format(first["value"], "f"), format(last["value"], "f")]
    if per is None:
        unit = first["unit"]
        old, new = first["value"], last["value"]
        moved = [_change(c, new - old, name, unit)]
        if not series_mod.is_percent_like(unit) and old > 0:
            moved.append(c.pct((new - old) / old * 100))
        shown = [_amount(c, v, name, unit) for v in (old, new)]
        label, method = low, "cifras declaradas en los dos períodos"
    else:
        base = _points(c, per, entity)
        low_base, high_base = pick(base)
        base_ids = [low_base["id"], high_base["id"]]
        operands = [f"{first['value']} / {low_base['value']}", f"{last['value']} / {high_base['value']}"]
        unit, per_unit = first["unit"], low_base["unit"]
        if low_base["value"] <= 0 or high_base["value"] <= 0:
            raise claims.Insufficient(f"{per} vale cero o es negativo: el cociente no se puede leer")
        if claims.unit_kind(unit) == "count" and series_mod.is_part(points, base):
            old, new = (first["value"] / low_base["value"] * 100, last["value"] / high_base["value"] * 100)
            shown = [_amount(c, v, name, "%") for v in (old, new)]
            moved = [_change(c, new - old, name, "%")]
            label, unit = f"{low} sobre {c.name(per)}", "%"
        else:
            if claims.ratio_kind(unit, per_unit) != "por_unidad":
                raise claims.Insufficient(f"{name} ({unit}) y {per} ({per_unit}) no tienen unidades que se puedan dividir")
            if why := claims.scale_unknown(unit, per_unit):
                raise claims.Insufficient(why)
            factor = Decimal(1 if claims.unit_kind(unit) == "money" else claims.magnitude(unit))
            old, new = (first["value"] / low_base["value"] * factor, last["value"] / high_base["value"] * factor)
            scale = {1000: "cada mil", 10 ** 6: "cada millón de", 10 ** 9: "cada mil millones de"}.get(claims.magnitude(per_unit))
            if scale is None and 0 < min(abs(old), abs(new)) < Decimal("0.01"):
                old, new, scale = old * 1000, new * 1000, "cada mil"
            places = claims._places(old, new)
            shown = [number_policy.present_number(format(v, "f"), places) for v in (old, new)]
            if claims.unit_kind(unit) == "money":
                shown = [number_policy.join_unit(s, unit) for s in shown]
            shown = [c.fig._keep(s) for s in shown]
            moved = [c.pct((new - old) / old * 100)] if old > 0 else []
            label = f"{low} por {scale or 'unidad de'} {c.name(per)}"
        method = "cociente de las cifras declaradas, sin redondear antes de calcular"
    text = f"{label}{who}: {shown[0]} en {wanted[0]} y {shown[1]} en {wanted[1]} ({'; '.join(moved)})"
    result = "up" if new > old else "down" if new < old else "same"
    out.update(kind="computed", indicator=name, entity=entity, comparators=[per] if per else [], unit=unit,
               period=wanted[1], operation="dos períodos", result=result, text=text,
               data=[i for i in (first["id"], last["id"], *base_ids) if i],
               stat={"method": method, "n": 2,
                     "params": {"antes": exact(old), "ahora": exact(new),
                                **({"diferencia en pp": exact(new - old)} if unit == "%" else
                                   {"cambio %": exact((new - old) / old * 100)} if old else {})},
                     "assumptions": [], "limits": ["dos períodos describen un cambio, no su causa ni una tendencia"],
                     "periods": list(wanted), "observations": operands})
    claims._expect(result, spec, ("up", "down", "same"), out)


# ---- descomposición volumen × precio ---------------------------------------------------------------------------------------
def _same_word(a: str, b: str) -> bool:
    """¿La misma palabra en singular o plural? («transacción» y «transacciones»)."""
    def forms(word):
        base = txt_intake.plain(word)
        return {base} | ({base[:-1]} if base.endswith("s") else set()) | ({base[:-2]} if base.endswith("es") else set())
    return bool(forms(a) & forms(b))


def _unit_factor(total: str, volume: str, price: str, units: list) -> Decimal:
    """Factor de total = volumen × precio según las unidades **declaradas**: importe en una moneda, recuento (con escala
    escrita o sin ella) y precio en la misma moneda por unidad. Si no se sabe la escala o no son coherentes, abstención con
    el motivo; una potencia de diez no se deduce nunca de las cifras (RA-02)."""
    t, q, p = (series_mod.parse_unit(u) for u in units)
    for name, unit, found in zip((total, volume, price), units, (t, q, p)):
        if found["problem"]:
            raise claims.Insufficient(f"escala o moneda desconocida: «{unit}» ({name}) es ambigua, porque {found['problem']}; "
                                      "escríbala completa, por ejemplo «miles de USD» o «millones de USD»")
    if t["kind"] != "money" or t["per"]:
        raise claims.Insufficient(f"{total} («{units[0]}») no es un importe en una moneda declarada")
    if p["kind"] != "money":
        raise claims.Insufficient(f"{price} («{units[2]}») no es un precio en una moneda declarada")
    if (p["currency"], p["noun"]) != (t["currency"], t["noun"]):
        raise claims.Insufficient(f"{price} («{units[2]}») no está en la misma moneda que {total} («{units[0]}»)")
    if q["kind"] not in ("count", "measure", "time") or q["per"]:
        raise claims.Insufficient(f"{volume} («{units[1]}») no es un recuento de unidades")
    counted = (q["noun"].split() or [""])[0]
    priced = (p["per"] or "").split()
    if priced:                                           # «USD por envío»: tiene que ser lo que cuenta el volumen
        # un recuento admite «por unidad», su unidad o una palabra del nombre; una medida física, solo su propia unidad
        known = [counted] if q["kind"] != "count" else [w for w in (counted, "unidad", *volume.split()) if w]
        if not any(_same_word(priced[0], w) for w in known):
            raise claims.Insufficient(f"{price} se declara por «{p['per']}» y {volume} se mide en «{units[1]}»: no consta "
                                      "que sean la misma unidad")
    elif q["kind"] != "count":
        raise claims.Insufficient(f"{volume} se mide en «{units[1]}» y {price} no dice por qué unidad es el precio")
    return Decimal(1).scaleb(q["scale"] + p["scale"] - t["scale"])


def _decompose(c, spec, out):
    total, volume, price = (c.indicator(spec.get(k)) for k in ("total", "volume", "price"))
    entity = c.entity(spec.get("entity"))
    rows = [c.row(n, entity) for n in (total, volume, price)]
    t, q, p = rows
    for name, row in zip((total, volume, price), rows):
        if row["old"]["unit"] != row["new"]["unit"]:
            raise claims.Insufficient(f"{name} cambia de unidad entre períodos")
    factor = _unit_factor(total, volume, price, [r["new"]["unit"] for r in rows])
    exact, unit = True, t["new"]["unit"]
    for side, label in (("old", c.old), ("new", c.new)):
        amount, count, each = (r[side]["value"] for r in rows)
        if count <= 0 or each <= 0:
            raise claims.Insufficient(f"en {label}, {volume} o {price} es cero o negativo: no hay volumen y precio que separar")
        product = factor * count * each
        gap = abs(amount - product)
        half_q, half_p = series_mod._resolution(count) / 2, series_mod._resolution(each) / 2
        slack = series_mod._resolution(amount) / 2 + factor * (count * half_p + each * half_q + half_q * half_p)
        if gap > slack or gap > abs(amount) * Decimal("0.005"):         # redondeo de las cifras, y nunca más de un 0,5 %
            shown = [number_policy.present_number(format(x, "f"), min(6, max(0, -x.normalize().as_tuple().exponent)))
                     for x in (product, amount)]
            raise claims.Insufficient(f"en {label}, {volume} × {price} da {shown[0]} {unit} según las unidades declaradas y "
                                      f"{total} es {shown[1]}: no coinciden dentro del redondeo de las cifras")
        exact = exact and gap <= series_mod._resolution(amount) / 2
    part = stats.price_volume(q["old"]["value"], p["old"]["value"], q["new"]["value"], p["new"]["value"])
    volume_effect = factor * (q["new"]["value"] - q["old"]["value"]) * p["old"]["value"]
    price_effect = factor * (p["new"]["value"] - p["old"]["value"]) * q["new"]["value"]
    delta = t["delta"]
    residual = delta - volume_effect - price_effect
    stated = f"factor {format(factor, 'f')} según las unidades declaradas: {' y '.join(r['new']['unit'] for r in rows[1:])} → {unit}"
    text = (f"del cambio de {c.name(total)}{c.who(entity)} ({_change(c, delta, total, unit)}), "
            f"{_change(c, volume_effect, total, unit)} corresponden al volumen ({c.name(volume)}) y "
            f"{_change(c, price_effect, total, unit)} al precio ({c.name(price)})")
    if not exact:
        text += (f"; {_change(c, residual, total, unit)} quedan sin explicar: las cifras no cumplen exactamente "
                 "total = volumen × precio")
    out.update(kind="computed", indicator=total, entity=entity, comparators=[volume, price], operation="volumen y precio",
               unit=unit, result="volume" if abs(volume_effect) > abs(price_effect) else
               "price" if abs(price_effect) > abs(volume_effect) else "none",
               data=[r["ids"][s] for r in rows for s in ("old", "new")], derivations=[x for r in rows for x in r["trace"]],
               text=text, stat={"method": part["method"], "n": 2, "params": {"escala": format(factor, "f")},
                                "assumptions": [(f"{total} = {volume} × {price} en ambos períodos (comprobado)" if exact else
                                                 f"{total} ≈ {volume} × {price}: no concilia exactamente y no se sabe por qué")
                                                + f"; {stated}"],
                                "limits": ["otra convención repartiría de otro modo el término conjunto",
                                           "describe la aritmética del cambio, no por qué cambiaron"],
                                "periods": [c.old, c.new],
                                "observations": [str(r[s]["value"]) for r in rows for s in ("old", "new")]})


# ---- entre entidades ------------------------------------------------------------------------------------------------------
def _cross(c, spec, minimum: int, what: str):
    name = c.indicator(spec.get("indicator"))
    side = c.side(spec.get("period"))
    rows = c.table[name]
    if len(rows) < minimum:
        raise claims.Insufficient(f"{what} necesita al menos {minimum} entidades con {name} y hay {len(rows)}")
    units = {r[side]["unit"] for r in rows.values()}
    if len(units) != 1:
        raise claims.Insufficient(f"las entidades no usan la misma unidad en {name}")
    return name, side, rows, units.pop(), (c.new if side == "new" else c.old)


def _cross_out(c, out, name, rows, side, period, unit, result, text, method, limits, params=None):
    out.update(kind="computed", indicator=name, entity=None, period=period, unit=unit, scope=list(rows), result=result,
               data=[r["ids"][side] for r in rows.values()], text=text,
               stat={"method": method, "n": len(rows), "params": params or {}, "assumptions": [], "limits": limits,
                     "periods": [period], "observations": [str(r[side]["value"]) for r in rows.values()]})


def _spread_claim(c, spec, out):
    name, side, rows, unit, period = _cross(c, spec, 5, "resumir la distribución")
    values = [r[side]["value"] for r in rows.values()]
    what = spec.get("what", "median")
    if what not in ("median", "quartiles"):
        raise claims.SpecError("`what` debe ser median o quartiles")
    if what == "median":
        middle = _amount(c, stats.median(values), name, unit)
        text = f"la mediana de {c.name(name)} entre las {_count(c, len(rows))} entidades en {period} es {middle}"
        result, method = middle, "mediana entre entidades"
    else:
        q1, q3 = (_amount(c, stats.quantile(values, q), name, unit) for q in (0.25, 0.75))
        text = (f"la mitad central de las {_count(c, len(rows))} entidades en {c.name(name)} en {period} va de {q1} a {q3}")
        result, method = [q1, q3], "cuartiles (interpolación lineal) entre entidades"
    out["operation"] = f"distribución:{what}"
    _cross_out(c, out, name, rows, side, period, unit, result, text, method,
               ["describe solo las entidades comparadas, no el mercado"])


def _concentration(c, spec, out):
    name, side, rows, unit, period = _cross(c, spec, 3, "medir concentración")
    if claims.unit_kind(unit) not in ("money", "count"):
        raise claims.Insufficient(f"{name} ({unit}) no es una magnitud que se pueda repartir entre entidades")
    try:
        shape = stats.concentration([r[side]["value"] for r in rows.values()])
    except stats.NotApplicable as exc:
        raise claims.Insufficient(str(exc)) from None
    leader = max(rows, key=lambda e: (rows[e][side]["value"], e))
    share = c.fig._keep(c.fig.amount(Decimal(str(shape["top1"] * 100)), "participación", "%"))
    top3 = c.fig._keep(c.fig.amount(Decimal(str(shape["top3"] * 100)), "participación", "%"))
    text = (f"en {c.name(name)}, {leader} reúne el {share} del total de las {_count(c, len(rows))} entidades comparadas en "
            f"{period}" + (f" y las tres mayores, el {top3}" if len(rows) > 3 else ""))
    out["operation"] = "concentración"
    _cross_out(c, out, name, rows, side, period, unit, [share, top3], text, "participación sobre la suma del grupo y HHI",
               ["es la concentración del grupo comparado, no del mercado"], {"HHI": round(shape["hhi"])})
    out["entity"] = leader


def _outlier(c, spec, out):
    name, side, rows, unit, period = _cross(c, spec, 8, "señalar atípicos")
    entities = list(rows)
    try:
        found = stats.modified_z_outliers([rows[e][side]["value"] for e in entities])
    except stats.NotApplicable as exc:
        raise claims.Insufficient(str(exc)) from None
    who = [entities[i] for i in found["flagged"]]
    if who:
        shown = ", ".join(f"{e} ({c.fig.value(rows[e][side])})" for e in who)
        verb = "se apartan" if len(who) > 1 else "se aparta"
        text = f"en {c.name(name)} en {period}, {shown} {verb} del resto: conviene verificar el dato antes de interpretarlo"
    else:
        text = f"en {c.name(name)} en {period}, ninguna entidad se aparta de forma inusual del resto"
    out["operation"] = "atípicos entre entidades"
    _cross_out(c, out, name, rows, side, period, unit, who, text, found["method"],
               ["una señal para investigar, no un error ni un problema demostrado", "pocas entidades: criterio orientativo"])


OPERATIONS = {"series": _series_claim, "forecast": _forecast, "scenario": _scenario, "relation": _relation, "rate": _rate,
              "decompose": _decompose, "distribution": _spread_claim, "concentration": _concentration, "outlier": _outlier,
              "between": _between}


# ---- catálogo de lo aplicable (para la hoja de hechos) -------------------------------------------------------------------
def catalogue(intake: dict, table: dict, fig, indicators: dict, entities: dict) -> dict:
    """Qué análisis se sostienen con estos datos, con la frase que escribiría el motor, y por qué no los demás."""
    codes = {name: code for code, name in indicators.items()}
    focus = pageplan.focus_of(intake)
    specs, seen = [], len(fig.emitted)

    def ask(**spec):
        specs.append(dict(spec, id=f"A{len(specs) + 1}"))

    if intake.get("series_periods"):
        for name in table:
            if focus not in table[name]:
                continue
            for what in WHAT:
                ask(op="series", indicator=codes[name], what=what)
            ask(op="forecast", indicator=codes[name], horizon=1)
            ask(op="scenario", indicator=codes[name], horizon=1)
        mine = [n for n in table if focus in table[n]]
        for i, first in enumerate(mine[:6]):
            for second in mine[i + 1:6]:
                ask(op="relation", indicator=codes[first], per=codes[second])
        pairs = [(a, b) for a, b in part_pairs(txt_intake.series_points(intake), focus) if a in codes and b in codes]
        for part, whole in pairs[:3]:                  # la proporción como serie propia: evolución, rarezas y relaciones
            for what in ("cumulative", "anomaly", "trend", "yoy"):
                ask(op="series", indicator=codes[part], total=codes[whole], what=what)
            for other in mine[:6]:
                if other not in (part, whole):
                    ask(op="relation", indicator=codes[other], per=codes[part], total=codes[whole])
    for name, rows in table.items():
        if len(rows) >= 3:
            ask(op="concentration", indicator=codes[name])
        if len(rows) >= 5:
            ask(op="distribution", indicator=codes[name], what="median")
        if len(rows) >= 8:
            ask(op="outlier", indicator=codes[name])
    counts = [n for n in table if focus in table[n] and claims.unit_kind(table[n][focus]["new"]["unit"]) == "count"]
    for part in counts:
        for whole in counts:
            a, b = table[part][focus], table[whole][focus]
            if part != whole and a["new"]["unit"] == b["new"]["unit"] \
                    and all(0 <= a[s]["value"] <= b[s]["value"] for s in ("old", "new")):
                ask(op="rate", success=codes[part], total=codes[whole])
    names = [n for n in table if focus in table[n]][:12]
    for total in names:
        for i, volume in enumerate(names):
            for price in names[i + 1:]:
                if total not in (volume, price):
                    ask(op="decompose", total=codes[total], volume=codes[volume], price=codes[price])

    import claims as engine
    usable, refused, jumps = [], [], []
    for start in range(0, len(specs), 80):
        for item, spec in zip(engine.evaluate(specs[start:start + 80], intake, table, fig, indicators, entities),
                              specs[start:start + 80]):
            request = {k: v for k, v in spec.items() if k != "id"}
            if item["status"] == "verified":
                extra = ({"p": item["stat"]["params"].get("p_cambios"), "kind": item["result"]}
                         if spec["op"] == "relation" else {})
                usable.append({"pedir": request, "frase": item["text"], **extra})
                if spec.get("what") == "anomaly" and item["result"]:
                    jumps += [(spec["indicator"], step.split("→")) for step in item["result"]]
            elif spec["op"] not in ("decompose",):
                refused.append({"pedir": request, "motivo": item["reason"]})
    # junto a cada salto, las cifras de sus dos períodos, también como proporción o por unidad de volumen
    specs.clear()
    whole_of = {codes[a]: codes[b] for a, b in part_pairs(txt_intake.series_points(intake), focus)
                if a in codes and b in codes} if jumps else {}
    for code, (start, end) in jumps[:12]:
        wanted = [{"indicator": code}] + [{"indicator": part, "per": whole} for part, whole in whole_of.items()] \
            + [{"indicator": code, "per": whole} for whole in sorted(set(whole_of.values())) if code not in whole_of
               and code != whole]
        for extra in wanted:
            request = {"op": "between", "from": start, "to": end, **extra}
            if all({k: v for k, v in s.items() if k != "id"} != request for s in specs):
                ask(**request)
    for item, spec in zip(engine.evaluate(specs[:80], intake, table, fig, indicators, entities), specs[:80]):
        if item["status"] == "verified":
            usable.append({"pedir": {k: v for k, v in spec.items() if k != "id"}, "frase": item["text"]})
    del fig.emitted[seen:]
    tried = [x for x in usable + refused if x["pedir"]["op"] == "relation"]
    found = [x for x in usable if x["pedir"]["op"] == "relation" and x.get("p") is not None]
    if found:                      # una familia de pares: solo quedan como candidatos los que resisten la corrección
        family = [x.get("p") if x.get("p") is not None else 1.0 for x in tried]
        verdicts = {id(x): v["rejected"] for x, v in zip(tried, stats.holm(family, 0.05))}
        usable = [x for x in usable if x["pedir"]["op"] != "relation" or (x.get("kind") != "mechanical" and
                  (x.get("kind") != "associated" or verdicts[id(x)]))]
    for x in usable:
        x.pop("p", None)
        x.pop("kind", None)
    reasons = {}
    for item in refused:
        key = item["motivo"]
        reasons.setdefault(key, []).append(" ".join(str(v) for v in item["pedir"].values()))
    return {"periodos_de_la_serie": [p[2] for p in intake.get("series_periods") or intake["periods"]],
            "aplicables": usable, "no_aplicables": [{"motivo": k, "pedidos": v[:12]} for k, v in reasons.items()],
            "pares_examinados": len(tried), "como_usar": "Copie `pedir` en `claims` del plan con un `id`; el motor escribe la frase. Para hablar de tendencia "
                         "cite {A} de `trend` o `streak` en la misma frase; proyecciones y escenarios solo como tales. Una "
                         "proporción exige que un recuento sea parte del otro: confírmelo antes de pedir `rate`."}
