#!/usr/bin/env python3
"""Análisis de series de varios períodos (**[EXPERIMENTAL]**, CER-FINAL-VALIDATION).

Trabaja sobre una serie de un indicador y una entidad. Comprueba la cronología (huecos, frecuencia) antes de calcular:
los cambios paso a paso solo se calculan entre períodos contiguos, y lo que requiere una serie regular se abstiene si hay
huecos. No suaviza ni rellena: un período ausente se informa, nunca se interpola. Ningún resultado describe causas.
"""

from __future__ import annotations

import re
from decimal import Decimal

import stats_core as stats

PER_YEAR = {"year": 1, "semester": 2, "quarter": 4, "month": 12}
UNIT_NAMES = {"year": "año", "semester": "semestre", "quarter": "trimestre", "month": "mes"}
TREND_MIN, FORECAST_MIN, SEASON_CYCLES, ANOMALY_STEPS = 5, 8, 3, 8


def position(period) -> int:
    """Posición absoluta del período en su frecuencia (años × períodos por año + orden)."""
    kind, (year, part), _label = period
    return year * PER_YEAR[kind] + (part - 1 if part else 0)


_MONTH_NAMES = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre",
                "Noviembre", "Diciembre")


def _resolution(value: Decimal) -> Decimal:
    return Decimal(1).scaleb(min(0, value.as_tuple().exponent))


def aligned(top: list, base: list) -> list:
    """Pares (punto de `top`, punto de `base`) del mismo período."""
    other = {position(p["period"]): p for p in base}
    return [(p, other[position(p["period"])]) for p in top if position(p["period"]) in other]


def is_part(top: list, base: list) -> bool:
    """¿`top` puede ser parte de `base`? Misma unidad, los mismos períodos y nunca mayor que el total."""
    pairs = aligned(top, base)
    return bool(pairs) and len(pairs) == len(top) and all(
        a["unit"] == b["unit"] and b["value"] > 0 and 0 <= a["value"] <= b["value"] for a, b in pairs)


def proportion(top: list, base: list) -> list:
    """Serie de porcentajes `top` / `base` sin redondear. Cada punto conserva sus operandos y la resolución que permite el
    redondeo de las cifras de partida (para no tomar por rareza una diferencia menor que ese redondeo)."""
    if not is_part(top, base):
        raise stats.NotApplicable("no es parte del total (misma unidad, mismos períodos y nunca mayor)")
    out = []
    for a, b in aligned(top, base):
        share = a["value"] / b["value"]
        out.append({"period": a["period"], "value": share * 100, "unit": "%", "id": a["id"], "base_id": b["id"],
                    "operands": (a["value"], b["value"]),
                    "resolution": 100 * (_resolution(a["value"]) + share * _resolution(b["value"])) / b["value"]})
    return out


def label_at(kind: str, index: int) -> str:
    year, part = divmod(index, PER_YEAR[kind])
    if kind == "year":
        return str(year)
    if kind == "month":
        return f"{_MONTH_NAMES[part]} {year}"
    return f"{'S' if kind == 'semester' else 'T'}{part + 1} {year}"


def chronology(periods: list) -> dict:
    """{class, labels, missing, regular, per_year} de los períodos presentes."""
    ordered = sorted(set(periods), key=position)
    kind = ordered[0][0]
    present = {position(p) for p in ordered}
    missing = [label_at(kind, i) for i in range(min(present), max(present) + 1) if i not in present]
    return {"class": kind, "labels": [p[2] for p in ordered], "missing": missing, "regular": not missing,
            "per_year": PER_YEAR[kind]}


def _rel(before: Decimal, after: Decimal, unit: str):
    """Variación relativa en %, solo con base positiva y si el indicador no es ya un porcentaje, pp o puntos básicos."""
    return None if is_percent_like(unit) or before <= 0 else (after - before) / before * 100


def _step(a, b, unit):
    return {"from": a["period"][2], "to": b["period"][2], "delta": b["value"] - a["value"], "rel": _rel(a["value"], b["value"], unit)}


def analyze(points: list, unit: str) -> dict:
    """`points`: [{period, value, id}] de un indicador y una entidad, en cualquier orden."""
    ordered = sorted(points, key=lambda p: position(p["period"]))
    if len(ordered) < 2:
        raise stats.NotApplicable("una serie necesita al menos dos períodos")
    kind = ordered[0]["period"][0]
    per_year = PER_YEAR[kind]
    chrono = chronology([p["period"] for p in ordered])
    first, last = ordered[0], ordered[-1]
    steps = [_step(a, b, unit) for a, b in zip(ordered, ordered[1:]) if position(b["period"]) - position(a["period"]) == 1]
    values = [p["value"] for p in ordered]
    out = {"n": len(ordered), "points": ordered, "chronology": chrono, "steps": steps, "unit": unit,
           "cumulative": {"from": first["period"][2], "to": last["period"][2], "delta": last["value"] - first["value"],
                          "rel": _rel(first["value"], last["value"], unit)},
           "peak": [p for p in ordered if p["value"] == max(values)], "low": [p for p in ordered if p["value"] == min(values)],
           "mean": sum(values, Decimal(0)) / len(values), "abstentions": {}}
    skip = out["abstentions"]

    # ---- tasa anual compuesta y crecimiento medio (no son lo mismo y se informan por separado)
    years = Decimal(position(last["period"]) - position(first["period"])) / per_year
    if is_percent_like(unit):
        skip["cagr"] = "un indicador en porcentaje se compara en puntos porcentuales, no con una tasa compuesta"
    elif years <= 1:
        skip["cagr"] = "la tasa anual compuesta necesita más de un año entre el primer y el último período"
    elif first["value"] <= 0 or last["value"] <= 0:
        skip["cagr"] = "la tasa anual compuesta exige valores inicial y final positivos"
    else:
        out["cagr"] = {"value": Decimal(str((float(last["value"] / first["value"]) ** (1 / float(years)) - 1) * 100)),
                       "years": years, "from": first["period"][2], "to": last["period"][2]}
    rels = [s["rel"] for s in steps]
    if chrono["regular"] and rels and all(r is not None for r in rels):
        out["mean_step_rel"] = sum(rels, Decimal(0)) / len(rels)

    # ---- interanual: mismo período del año anterior (comparación que no mezcla estacionalidad)
    if per_year > 1:
        by_position = {position(p["period"]): p for p in ordered}
        out["yoy"] = [_step(by_position[i - per_year], p, unit) for i, p in sorted(by_position.items()) if i - per_year in by_position]

    # ---- dirección, racha y aceleración (solo entre pasos contiguos)
    signs = [(s["delta"] > 0) - (s["delta"] < 0) for s in steps]
    out["direction_changes"] = sum(1 for a, b in zip(signs, signs[1:]) if a and b and a != b)
    if chrono["regular"] and len(steps) >= 2 and (all(x > 0 for x in signs) or all(x < 0 for x in signs)):
        out["streak"] = {"direction": "up" if signs[0] > 0 else "down", "steps": len(steps)}
    if chrono["regular"] and len(steps) >= 2 and signs[-1] and signs[-1] == signs[-2]:
        now, before = steps[-1], steps[-2]
        key = "rel" if now["rel"] is not None and before["rel"] is not None else "delta"
        out["acceleration"] = {"measure": key, "now": now[key], "before": before[key],
                               "state": "accelerating" if abs(now[key]) > abs(before[key]) else
                                        "slowing" if abs(now[key]) < abs(before[key]) else "steady"}

    # ---- media móvil
    window = per_year if per_year > 1 and len(ordered) >= per_year + 1 else 3
    if not chrono["regular"]:
        skip["moving_average"] = "hay períodos faltantes: una media móvil mezclaría distancias distintas"
    elif len(ordered) < window + 1:
        skip["moving_average"] = f"hacen falta al menos {window + 1} períodos"
    else:
        out["moving_average"] = {"window": window, "values": [{"period": ordered[i]["period"][2],
                                 "value": sum(values[i - window + 1:i + 1], Decimal(0)) / window} for i in range(window - 1, len(values))]}

    # ---- tendencia: Mann–Kendall (monotonía) y pendiente por período
    if len(ordered) < TREND_MIN:
        skip["trend"] = (f"con {len(ordered)} períodos se describe la variación, no una tendencia (se necesitan al menos "
                         f"{TREND_MIN})")
    else:
        try:
            test = stats.mann_kendall(values)
            origin = position(first["period"])
            fit = stats.linear_fit([position(p["period"]) - origin for p in ordered], values)
            direction = "up" if test["s"] > 0 else "down" if test["s"] < 0 else "none"
            # Mann–Kendall supone observaciones independientes: se mira lo que la recta no explica. Pasar esta revisión no
            # demuestra independencia; no pasarla, o no poder hacerla, impide dar un valor p.
            check = dependence_check(fit["residuals"], per_year, chrono["regular"])
            informative = not check["dependent"] and check["abstain"] is None
            out["trend"] = {"direction": direction if informative and test["p_value"] < 0.05 else "none",
                            "p_value": test["p_value"], "slope": fit["slope"], "r2": fit["r2"], "n": len(ordered),
                            "method": test["method"], "per": UNIT_NAMES[kind], "r1": check["acf"].get(1),
                            "acf": check["acf"], "r1_limit": check["limit"], "dependent": check["dependent"],
                            "abstain": check["abstain"], "check": check}
        except stats.NotApplicable as exc:
            skip["trend"] = str(exc)

    out["seasonality"] = _seasonality(ordered, per_year, chrono, skip)
    if out["seasonality"] and out["seasonality"]["recurrent"] and out.pop("acceleration", None):
        skip["acceleration"] = ("la serie tiene un patrón estacional: comparar dos trimestres o meses seguidos confundiría la "
                                "estación con el ritmo (compare interanual)")

    # ---- cambios inusuales: z modificado sobre los cambios. Con patrón estacional, sobre los interanuales, para no
    # señalar como rareza lo que ocurre todos los años; y nunca sobre diferencias del tamaño del redondeo declarado.
    seasonal = bool(out["seasonality"] and out["seasonality"]["recurrent"])
    changes = out.get("yoy", []) if seasonal else steps
    out["anomaly_basis"] = "interanual" if seasonal else "entre períodos contiguos"
    if len(changes) < ANOMALY_STEPS:
        skip["anomaly"] = (f"hacen falta al menos {ANOMALY_STEPS} cambios {out['anomaly_basis']} para juzgar si uno es "
                           "inusual")
    else:
        try:
            deltas = [s["delta"] for s in changes]
            derived = sorted(p["resolution"] for p in ordered if "resolution" in p)
            if derived:
                # proporciones: su redondeo es mayor que sus decimales; la MAD no baja de 1,5 veces esa resolución
                floor = float(derived[len(derived) // 2]) * 1.5
                middle = stats.median(deltas)
                spread = max(float(stats.mad(deltas)), floor)
                scores = [0.6745 * (float(d) - float(middle)) / spread for d in deltas]
                out["anomalies"] = [dict(changes[i], score=z) for i, z in enumerate(scores) if abs(z) > 3.5]
            else:
                resolution = Decimal(1).scaleb(min(0, min(v.as_tuple().exponent for v in values)))
                if stats.mad(deltas) < float(resolution) * 1.5:
                    raise stats.NotApplicable("los cambios son del tamaño del redondeo de las cifras: no se distingue una "
                                              "rareza")
                found = stats.modified_z_outliers(deltas)
                out["anomalies"] = [dict(changes[i], score=found["scores"][i]) for i in found["flagged"]]
        except stats.NotApplicable as exc:
            skip["anomaly"] = str(exc)
    return out


def _seasonality(ordered, per_year, chrono, skip):
    """Patrón recurrente: la misma posición del año es el máximo (sobre la recta de tendencia) en todos los años completos,
    con una amplitud claramente mayor que el ruido. Exige tres ciclos completos sin huecos."""
    if per_year == 1:
        skip["seasonality"] = "una serie anual no tiene estacionalidad que medir"
        return None
    if not chrono["regular"]:
        skip["seasonality"] = "hay períodos faltantes"
        return None
    cycles = {}
    for p in ordered:
        cycles.setdefault(p["period"][1][0], []).append(p)
    full = [year for year, pts in cycles.items() if len(pts) == per_year]
    if len(full) < SEASON_CYCLES:
        skip["seasonality"] = (f"hacen falta {SEASON_CYCLES} años completos para distinguir estacionalidad y hay {len(full)}")
        return None
    origin = position(ordered[0]["period"])
    xs = [position(p["period"]) - origin for p in ordered]
    fit = stats.linear_fit(xs, [p["value"] for p in ordered])
    residual = {p["period"][2]: fit["residuals"][i] for i, p in enumerate(ordered)}
    season = {}
    for year in full:
        for p in cycles[year]:
            season.setdefault(p["period"][1][1], []).append(residual[p["period"][2]])
    index = {k: sum(v) / len(v) for k, v in season.items()}
    noise = [residual[p["period"][2]] - index[p["period"][1][1]] for year in full for p in cycles[year]]
    spread = (sum(e * e for e in noise) / len(noise)) ** 0.5
    amplitude = max(index.values()) - min(index.values())
    level = abs(sum(float(p["value"]) for p in ordered) / len(ordered)) or 1.0
    peaks = {max(cycles[y], key=lambda p: residual[p["period"][2]])["period"][1][1] for y in full}
    lows = {min(cycles[y], key=lambda p: residual[p["period"][2]])["period"][1][1] for y in full}
    recurrent = amplitude > 2 * spread and amplitude > 0.01 * level and (len(peaks) == 1 or len(lows) == 1)
    return {"recurrent": recurrent, "cycles": len(full), "peak": peaks.pop() if recurrent and len(peaks) == 1 else None,
            "low": lows.pop() if recurrent and len(lows) == 1 else None, "amplitude": amplitude, "noise": spread}


# ---- pronóstico de referencia y escenarios ------------------------------------------------------------------------------
def _predict(method, history, horizon, per_year):
    values = [float(v) for v in history]
    if method == "naive":
        return values[-1]
    if method == "seasonal":
        return values[-per_year + (horizon - 1) % per_year]
    if method == "moving":
        return sum(values[-3:]) / 3
    fit = stats.linear_fit(range(len(values)), values)
    return fit["intercept"] + fit["slope"] * (len(values) - 1 + horizon)


METHOD_NAMES = {"naive": "ingenuo (repite el último valor)", "seasonal": "estacional ingenuo (mismo período del año anterior)",
                "moving": "media móvil de tres períodos", "linear": "recta de tendencia"}


def forecast(points: list, horizon: int = 1) -> dict:
    """Pronóstico de un paso o varios, elegido por error **fuera de muestra** (origen móvil, sin información futura).
    Si ningún método mejora en un 10 % al ingenuo, se usa el ingenuo como referencia y se dice."""
    ordered = sorted(points, key=lambda p: position(p["period"]))
    kind = ordered[0]["period"][0]
    per_year = PER_YEAR[kind]
    if not chronology([p["period"] for p in ordered])["regular"]:
        raise stats.NotApplicable("hay períodos faltantes: no se pronostica sobre una serie irregular")
    if len(ordered) < FORECAST_MIN:
        raise stats.NotApplicable(f"con {len(ordered)} períodos no hay historia suficiente para pronosticar (mínimo "
                                  f"{FORECAST_MIN})")
    limit = min(per_year if per_year > 1 else 2, max(1, len(ordered) // 4))
    if not 1 <= horizon <= limit:
        raise stats.NotApplicable(f"el horizonte admisible con esta historia es de 1 a {limit} períodos")
    values = [p["value"] for p in ordered]
    methods = ["naive", "moving", "linear"] + (["seasonal"] if per_year > 1 and len(values) >= 2 * per_year else [])
    start = max(per_year if "seasonal" in methods else 4, len(values) // 2)
    scores = {}
    for method in methods:
        errors = [float(values[t + horizon - 1]) - _predict(method, values[:t], horizon, per_year)
                  for t in range(start, len(values) - horizon + 1)]
        if len(errors) < 3:
            raise stats.NotApplicable("quedan muy pocos períodos para contrastar el error fuera de muestra")
        scores[method] = {"mae": sum(abs(e) for e in errors) / len(errors),
                          "rmse": (sum(e * e for e in errors) / len(errors)) ** 0.5, "tests": len(errors)}
    best = min(methods, key=lambda m: (scores[m]["mae"], methods.index(m)))
    beats = scores[best]["mae"] < 0.9 * scores["naive"]["mae"]
    chosen = best if beats else "naive"
    last = position(ordered[-1]["period"])
    return {"method": chosen, "method_name": METHOD_NAMES[chosen], "beats_naive": beats and chosen != "naive",
            "horizon": horizon, "scores": scores, "mae": scores[chosen]["mae"], "rmse": scores[chosen]["rmse"],
            "tests": scores[chosen]["tests"], "n": len(values),
            "projection": [{"period": label_at(kind, last + h), "value": Decimal(str(_predict(chosen, values, h, per_year)))}
                           for h in range(1, horizon + 1)],
            "assumptions": ["la serie se comporta como en los períodos observados", "no hay cambios de método ni de alcance"]}


def scenarios(points: list, horizon: int = 1) -> dict:
    """Escenarios **condicionados** (no pronósticos): qué valor resultaría si se repitiera la variación media, la mayor o
    la menor observada entre períodos contiguos."""
    ordered = sorted(points, key=lambda p: position(p["period"]))
    steps = [b["value"] - a["value"] for a, b in zip(ordered, ordered[1:])
             if position(b["period"]) - position(a["period"]) == 1]
    if len(steps) < 3:
        raise stats.NotApplicable("hacen falta al menos tres pasos contiguos para acotar escenarios")
    kind, last = ordered[0]["period"][0], ordered[-1]
    end = position(last["period"])
    return {"horizon": horizon, "last": last["value"],
            "cases": [{"name": name, "step": step,
                       "values": [{"period": label_at(kind, end + h), "value": last["value"] + step * h}
                                  for h in range(1, horizon + 1)]}
                      for name, step in (("mayor variación observada", max(steps)),
                                         ("variación media observada", sum(steps, Decimal(0)) / len(steps)),
                                         ("menor variación observada", min(steps)))],
            "condition": "cada caso supone que la variación indicada se repite; no estima su probabilidad"}


# ---- relación entre dos series -------------------------------------------------------------------------------------------
def dependence(values, per_year: int = 1) -> tuple:
    """({retardo: autocorrelación}, límite orientativo 2/√n) en los retardos 1, 2 y el estacional que la serie permite.
    Criterio del proyecto para detectar dependencia; su ausencia no prueba que las observaciones sean independientes."""
    out = {}
    for lag in sorted({1, 2, per_year} - {0}):
        if lag == 1 or lag <= len(values) // 4:
            try:
                out[lag] = stats.autocorrelation(values, lag)
            except stats.NotApplicable:
                continue
    return out, 2 / len(values) ** 0.5 if values else 0.0


# NIST e-Handbook 6.4.4.5 (Chatfield): al menos 50 observaciones para estimar autocorrelaciones; con menos, no detectar
# dependencia no informa nada. El horizonte largo alcanza ciclos de 12 períodos (tres ciclos caben de sobra).
DEPENDENCE_MIN, LONG_CYCLE = 50, 12


def dependence_check(residuals: list, per_year: int = 1, regular: bool = True) -> dict:
    """¿Se puede dar un valor p sobre esta serie? Mira los residuos de la recta, con ambos signos: retardos 1, 2 y el
    estacional (|r| > 2/√n); cada retardo hasta el horizonte largo (límite corregido por el número de retardos mirados); y
    Ljung–Box con h = min(10, n/5), o min(2m, n/5) con estacionalidad (Hyndman y Athanasopoulos, FPP3), y con el horizonte
    largo. `dependent`: hay señal. `abstain`: por qué no se puede juzgar, o None. Sin señal no queda probada la
    independencia."""
    n = len(residuals)
    acf, limit = dependence(residuals, per_year)
    out = {"n": n, "acf": acf, "limit": limit, "signals": [], "portmanteau": [], "dependent": False, "abstain": None}
    if not regular:
        out["abstain"] = "irregular"            # con huecos, «retardo» no significa nada: ni se diagnostica
        return out
    short = min(10 if per_year == 1 else 2 * per_year, n // 5)
    long_ = max(short, min(n // 3, max(LONG_CYCLE, 2 * per_year)))
    out["signals"] = [f"retardo {k}" for k, v in sorted(acf.items()) if abs(v) > limit]
    try:
        strict = stats.normal_ppf(1 - 0.025 / max(1, long_)) / n ** 0.5
        for lag in range(3, long_ + 1):
            value = stats.autocorrelation(residuals, lag)
            if lag not in acf and abs(value) > strict:
                out["signals"].append(f"retardo {lag}")
                acf[lag] = value
        for lags in sorted({short, long_} - {0}):
            test = stats.ljung_box(residuals, lags)
            out["portmanteau"].append(test)
            if test["p_value"] < 0.05:
                out["signals"].append(f"Ljung–Box hasta el retardo {lags}")
    except stats.NotApplicable:
        if len(set(residuals)) < 2:
            out["abstain"] = "constante"        # la recta lo explica todo: no queda nada que diagnosticar
    out["dependent"] = bool(out["signals"])
    if not out["dependent"] and out["abstain"] is None and n < DEPENDENCE_MIN:
        out["abstain"] = "corta"
    return out


# ---- unidades: solo se interpreta lo que está declarado sin ambigüedad -----------------------------------------------------
_SCALE_WORDS = {"mil": 3, "miles": 3, "millar": 3, "millares": 3, "millón": 6, "millon": 6, "millones": 6}
_CODES = {"usd": "USD", "us$": "USD", "u$s": "USD", "eur": "EUR", "€": "EUR", "gbp": "GBP", "£": "GBP", "clp": "CLP",
          "cop": "COP", "mxn": "MXN", "pen": "PEN", "brl": "BRL", "r$": "BRL", "ars": "ARS", "uf": "UF", "utm": "UTM",
          "jpy": "JPY", "cny": "CNY", "chf": "CHF", "cad": "CAD", "aud": "AUD"}
_CURRENCY_WORDS = {"peso": "pesos", "pesos": "pesos", "dólar": "dólares", "dolar": "dólares", "dólares": "dólares",
                   "dolares": "dólares", "euro": "EUR", "euros": "EUR", "sol": "soles", "soles": "soles", "real": "reales",
                   "reales": "reales"}
_PERCENT = frozenset(("%", "pp", "pb", "pbs", "bp", "bps", "‰", "puntos básicos", "puntos basicos",
                      "puntos porcentuales", "por ciento", "porcentaje"))
_PLAIN_RATES = frozenset(("veces", "índice", "indice", "puntos", "ratio", "x"))
_TIME_WORDS = frozenset(("hora", "horas", "día", "días", "dia", "dias", "minuto", "minutos", "segundo", "segundos", "semana",
                         "semanas", "mes", "meses", "año", "años"))
_MEASURE_WORDS = frozenset(("m", "mm", "m2", "m²", "m3", "m³", "km", "kg", "g", "t", "tonelada", "toneladas", "litro",
                            "litros", "l", "ha", "h", "kw", "mw", "gw", "kwh", "mwh", "gwh", "co2e", "tco2e", "metros",
                            "kilómetros", "kilometros", "hectáreas", "hectareas", "barriles", "onzas", "quintales"))
_GLUED = re.compile(r"(?<![\w$])(k|mm|m|bn|b)(us\$|u\$s|r\$|\$|€|£|usd|eur|clp|cop|mxn|pen|brl|ars|gbp|uf)(?![a-zá-ú])")
_TOKEN = re.compile(r"us\$|u\$s|r\$|\$|€|£|[^\s()\[\],;$€£]+")


def is_percent_like(unit: str) -> bool:
    """Porcentajes, puntos porcentuales y puntos básicos: se comparan por diferencia, nunca con una variación relativa."""
    return " ".join(str(unit or "").casefold().split()) in _PERCENT


def parse_unit(unit: str) -> dict:
    """{kind, currency, scale, noun, per, problem} de una unidad **declarada**. kind: rate, money, time, measure o count.
    `scale` es el exponente de diez que la unidad escribe (miles 3, millones 6); `problem`, por qué la escala o la moneda no
    se pueden saber («M$», «MUSD», «$», «billones»). Nada se deduce de las cifras."""
    low = " ".join(str(unit or "").casefold().split())
    out = {"kind": "rate", "currency": None, "scale": 0, "noun": "", "per": None, "problem": None}
    if low in _PERCENT or low in _PLAIN_RATES or "%" in low or re.fullmatch(r"(puntos?|índice|indice|ratio|x)\s*\(.*\)", low):
        return out
    main, *per = re.split(r"\s+por\s+|\s*/\s*", low, maxsplit=1)
    words = [w for w in _TOKEN.findall(_GLUED.sub(r"\1 \2 ", main)) if w not in ("de", "en")]
    codes = [_CODES[w] for w in words if w in _CODES]
    dollar = "$" in words
    # un nombre de moneda solo cuenta si encabeza la unidad («millones de pesos»): «toneladas reales» no es dinero
    head = next((w for w in words if w not in _SCALE_WORDS and w != "$"), "")
    named = [_CURRENCY_WORDS[head]] if head in _CURRENCY_WORDS else []
    currency = codes or named
    rest, used = [], False
    for word in words:
        if word in _SCALE_WORDS:
            out["scale"] += _SCALE_WORDS[word]
        elif word in _CODES or word == "$":
            continue
        elif not codes and not used and named and word == head:
            used = True
        else:
            rest.append(word)
    money = bool(codes or dollar or named)
    others = [w for w in rest if w not in ("k", "m", "mm", "b", "bn")]
    if money or others:                                   # «m» o «mm» sueltos son metros o milímetros
        if "k" in rest:
            out["scale"] += 3
        if "mm" in rest and money:
            out["scale"] += 6
        elif {"m", "mm", "b", "bn"} & set(rest):
            out["problem"] = "«M», «MM» o «B» significan cosas distintas según el país y el sector"
        rest = others
    if {"billón", "billon", "billones"} & set(rest):
        out["problem"] = "«billón» vale 10¹² en español y 10⁹ en inglés"
    if len(set(currency)) > 1:
        out["problem"] = "declara más de una moneda"
    out.update(noun=" ".join(rest), per=per[0].strip() if per else None)
    if money:
        out["kind"], out["currency"] = "money", currency[0] if currency else None
        if not currency:
            out["problem"] = out["problem"] or "«$» no dice de qué moneda"
    else:
        first = rest[0] if rest else ""
        out["kind"] = "time" if first in _TIME_WORDS else "measure" if first in _MEASURE_WORDS else "count"
    return out


def _unit_shape(unit: str) -> tuple:
    """(dimensión, exponentes de escala declarados) de una unidad; sin exponente si es ambigua o no dice nada."""
    if not str(unit or "").strip():
        return "", ()
    u = parse_unit(unit)
    if u["kind"] == "rate":
        return ("%", (-2,)) if str(unit).strip() == "%" else ("", ())
    scales = () if u["problem"] else (u["scale"],)
    if u["kind"] == "money":
        return (" ".join(filter(None, (u["currency"] or "$", u["noun"]))), scales)
    return ("tiempo" if u["kind"] == "time" else "cuenta"), scales


def product_factor(series: dict) -> str | None:
    """¿Una de las tres series es el producto de las otras dos porque así lo dicen sus unidades y sus cifras?

    Sirve para no presentar como hallazgo una asociación que es pura aritmética (p. ej., ingresos = operaciones × comisión).
    Exige tres cosas: unidades que se multipliquen con sentido (cantidad × importe o tiempo unitario, o una base × un
    porcentaje), la escala que esas unidades implican y conciliación período a período dentro del redondeo de las cifras.
    Que un cociente sea casi constante no basta. `series`: {nombre: puntos}. Devuelve el nombre del producto o None."""
    hint = product_hint(series)
    if hint is None:
        return None
    points = {name: {p["period"]: p for p in pts} for name, pts in series.items()}
    shared = set.intersection(*(set(v) for v in points.values()))
    a, b = (n for n in points if n != hint)
    total, first, second = (_unit_shape(next(iter(points[n].values()))["unit"]) for n in (hint, a, b))
    kinds = sorted((first[0], second[0]))
    documented = (total[0] not in ("", "%", "cuenta") and kinds in (sorted((total[0], "cuenta")), sorted((total[0], "%")))) \
        or (total[0] == "cuenta" and kinds == ["%", "cuenta"])
    if not documented:
        return None
    for scale in {x + y - t for x in first[1] for y in second[1] for t in total[1]}:
        factor = Decimal(1).scaleb(scale)
        if all(_reconciles(points[hint][k]["value"], points[a][k]["value"], points[b][k]["value"], factor) for k in shared):
            return hint
    return None


def _reconciles(total: Decimal, x: Decimal, y: Decimal, factor: Decimal) -> bool:
    """total = factor · x · y dentro de lo que permite el redondeo de las tres cifras, y nunca con más de un 2 % de desvío."""
    half_x, half_y = _resolution(x) / 2, _resolution(y) / 2
    slack = _resolution(total) / 2 + factor * (abs(x) * half_y + abs(y) * half_x + half_x * half_y)
    gap = abs(total - factor * x * y)
    return gap <= slack and gap <= abs(total) * Decimal("0.02")


def product_hint(series: dict) -> str | None:
    """Nombre de la serie que se comporta como producto de las otras dos (cociente casi constante), sin probar que lo sea."""
    values = {name: {p["period"]: float(p["value"]) for p in pts} for name, pts in series.items()}
    shared = set.intersection(*(set(v) for v in values.values()))
    if len(shared) < 4:
        return None
    for total in values:
        x, y = (values[n] for n in values if n != total)
        if any(not x[k] * y[k] for k in shared):
            continue
        ratios = [values[total][k] / (x[k] * y[k]) for k in shared]
        if min(ratios) > 0 and max(ratios) / min(ratios) - 1 < 0.02:
            return total
    return None


MOVING_STEPS = 4          # con menos pasos distintos del habitual, un coeficiente describe sucesos sueltos


def _joint(dx, dy, first, r, step):
    """Segundo paso que, retirado junto con el más influyente, deshace un coeficiente que parecía firme."""
    if abs(r) < 0.6:
        return None
    for k in range(len(dx)):
        if k == first:
            continue
        keep = [i for i in range(len(dx)) if i not in (first, k)]
        try:
            other = stats.pearson([dx[i] for i in keep], [dy[i] for i in keep])
        except stats.NotApplicable:
            other = 0.0
        if other * r <= 0 or abs(other) < 0.3:
            return {"first": step(first), "second": step(k), "r": other}
    return None


def relation(a: list, b: list) -> dict:
    """Correlación entre dos series emparejadas por período: en niveles y en primeras diferencias. Si solo aparece en niveles,
    lo más probable es una tendencia común."""
    left = {position(p["period"]): p for p in a}
    right = {position(p["period"]): p for p in b}
    shared = sorted(set(left) & set(right))
    x, y = [left[i]["value"] for i in shared], [right[i]["value"] for i in shared]
    levels = stats.correlation(x, y)
    seasonal = False
    for series_points in (a, b):
        kind = series_points[0]["period"][0]
        chrono = chronology([p["period"] for p in series_points])
        pattern = _seasonality(sorted(series_points, key=lambda p: position(p["period"])), PER_YEAR[kind], chrono, {})
        seasonal = seasonal or bool(pattern and pattern["recurrent"])
    lag = PER_YEAR[a[0]["period"][0]] if seasonal else 1          # con estacionalidad, cambios interanuales
    pairs = [(i - lag, i) for i in shared if i - lag in left and i - lag in right]
    dx = [left[j]["value"] - left[i]["value"] for i, j in pairs]
    dy = [right[j]["value"] - right[i]["value"] for i, j in pairs]
    try:
        changes = stats.correlation(dx, dy)
        step = lambda k: {"from": left[pairs[k][0]]["period"][2], "to": left[pairs[k][1]]["period"][2]}
        swings, broken = [], []
        for k in range(len(dx)):
            try:
                swings.append((stats.pearson(dx[:k] + dx[k + 1:], dy[:k] + dy[k + 1:]), k))
            except stats.NotApplicable:
                broken.append(k)                    # sin ese paso no queda variación: todo el resultado descansa en él
        if broken:
            changes["single_step"] = step(broken[0])
        if swings:                                   # el paso cuya ausencia más mueve el coeficiente
            other, k = max(swings, key=lambda s: abs(s[0] - changes["r"]))
            changes["without"] = {**step(k), "r": other}
            changes["joint"] = _joint(dx, dy, k, changes["r"], step)
        moving = min(len(v) - max(v.count(x) for x in set(v)) for v in (dx, dy))
        if moving < MOVING_STEPS:                    # casi todos los pasos son iguales: deciden unos pocos
            changes["sparse"] = moving
        changes["dependent"] = any(abs(r) > limit for acf, limit in (dependence(dx), dependence(dy)) for r in acf.values())
    except stats.NotApplicable as exc:
        changes = {"abstention": str(exc)}
    return {"n": len(shared), "levels": levels, "changes": changes, "lag": lag,
            "unpaired": len(set(left) ^ set(right)),
            "ids": [left[i]["id"] for i in shared] + [right[i]["id"] for i in shared]}
