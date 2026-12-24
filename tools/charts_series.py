#!/usr/bin/env python3
"""Gráficos de series: líneas en el tiempo, proyección o escenarios, y mini series (**[EXPERIMENTAL]**, CER-FINAL-VALIDATION).

Reglas: el eje horizontal es el tiempo real (un período ausente deja su hueco y corta la línea); no se suaviza; lo observado
va en trazo continuo y con punto relleno, lo proyectado en trazo discontinuo y con punto hueco; no se dibujan bandas de
incertidumbre (no hay un intervalo que las justifique). Cada marca lleva su cifra (`data-t`) y su posición temporal (`data-x`)
para que `chart_check` compruebe la geometría. Este módulo no calcula ni formatea cifras visibles.
"""

from __future__ import annotations

import math
from decimal import Decimal

import charts
import charts_pro
from charts import PT, _data, _line, _svg, _text, esc


def _width(text: str, pt: float) -> float:
    return len(text) * pt * PT * 0.55


def _strip(text: str) -> str:
    """La cifra sin unidad, para la fila de valores bajo el eje (la unidad se declara una vez)."""
    for sep in ("\u202f", " "):
        if sep in text:
            return text.split(sep)[0]
    return text


def _tint(colour: str, paper: str, share: float = 0.09) -> str:
    """El color muy aclarado sobre el papel, como color sólido (el contraste del texto encima se puede medir)."""
    a, b = colour.lstrip("#"), paper.lstrip("#")
    if len(a) != 6 or len(b) != 6:
        return paper
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * share + int(b[i:i + 2], 16) * (1 - share)):02x}" for i in (0, 2, 4))


def _domain(values):
    low, high = min(values), max(values)
    zero = low >= 0 and low <= 0.35 * high            # el cero cabe sin aplastar la serie: se usa
    if zero:
        low = 0.0
    span = (high - low) or abs(high) or 1.0
    return (low if zero else low - span * 0.12), high + span * 0.12, zero


def _scaler(values, top: float, bottom: float):
    low_pad, high_pad, zero = _domain(values)
    return (lambda v: bottom - (v - low_pad) / (high_pad - low_pad) * (bottom - top)), zero


def tick_values(values) -> list:
    """De tres a cinco cifras redondas (1, 2, 2,5 o 5 × 10ⁿ) dentro del eje vertical que usará el gráfico."""
    low, high, _zero = _domain([float(v) for v in values])
    rough = Decimal(str((high - low) / 4))
    base = Decimal(1).scaleb(rough.adjusted())
    step = next(base * m for m in (Decimal(1), Decimal(2), Decimal("2.5"), Decimal(5), Decimal(10)) if base * m >= rough)
    first = math.ceil(Decimal(str(low)) / step)
    return [step * k for k in range(first, first + 8) if float(step * k) <= high]


def lines(series: list, width: float, height: float, p: dict, periods: list, label="Evolución", unit="",
          projections=(), row=True, ticks=(), highlight=None) -> str:
    """series: [{label, focus, points: [{x, value, text}]}] (x = posición temporal). `periods`: [(x, rótulo)] de todo el eje,
    incluidos huecos y proyecciones. `projections`: [{label, points: [{x, value, text}]}] que parten del último observado.
    `ticks`: [(valor, texto)] del eje vertical, solo se dibujan si no todas las cifras quedan escritas. `highlight`:
    (x_inicial, x_final, texto de la diferencia) entre dos puntos de la serie principal."""
    t = charts_pro.tones(p)
    main = next((s for s in series if s.get("focus")), series[0])
    colours = {id(main): t["focus"]}
    spare = [p["primary"], t["other"], p["muted"]]
    for s in series:
        if s is not main:
            colours[id(s)] = spare[(len(colours) - 1) % len(spare)]
    observed = [q for s in series for q in s["points"]]
    every = observed + [q for proj in projections for q in proj["points"]]
    end_labels = [q for s in series for q in s["points"][-1:]] + [q for proj in projections for q in proj["points"][-1:]]
    right_w = max([_width(q["text"], 10.5) for q in end_labels] + [_width(s["label"], 8.5) for s in series] +
                  [_width(x["label"], 8.0) for x in projections]) + 4
    left = max(2.0, _width(_strip(main["points"][0]["text"]), 9) / 2 + 1, _width(periods[0][1], 8.0) / 2 + 0.5)
    right = width - right_w
    cell_w = max(_width(_strip(q["text"]), 8.5) for q in main["points"])
    show_row = row and len(periods) <= 14 and (right - left) / max(1, periods[-1][0] - periods[0][0]) >= cell_w + 2.6
    if show_row and len(series) == 1 and not projections:
        ticks = ()                                                  # cada cifra ya está escrita bajo su punto
    tick_w = max((_width(text, 8.0) for _v, text in ticks), default=0.0)
    if ticks:
        left += tick_w + 2.0
        show_row = row and len(periods) <= 14 and (right - left) / max(1, periods[-1][0] - periods[0][0]) >= cell_w + 2.6
    foot = 6.0 + (5.2 if show_row else 0.0)
    legend_h = 0.0
    body = []
    if len(series) > 1 or projections:
        x = 0.0
        for s in series:
            body.append(_line(x, 3.0, x + 5, 3.0, colours[id(s)], 1.3).replace("/>", ' data-key="1"/>'))
            body.append(_text(x + 6.4, 4.0, s["label"], 8.5, p["text"], "start", 700 if s is main else 400))
            x += 6.4 + _width(s["label"], 8.5) + 6
        if projections:
            body.append(_line(x, 3.0, x + 5, 3.0, p["muted"], 0.9, "1.4 1"))
            body.append(_text(x + 6.4, 4.0, "proyectado (no observado)", 8.5, p["text"]))
        legend_h = 7.0
    top, bottom = legend_h + 6.5, height - foot - 1.5
    first_x, last_x = periods[0][0], periods[-1][0]
    at_x = lambda v: left + (v - first_x) / max(1, last_x - first_x) * (right - left)
    at_y, zero = _scaler([float(q["value"]) for q in every], top, bottom)
    body.append(_line(left - 1, bottom + 1.5, right + 1, bottom + 1.5, p["rule"], 0.4))
    for value, text in ticks:
        y = at_y(float(value))
        body.append(_line(tick_w + 1.0, y, right + 1, y, p["rule"], 0.18).replace("/>", f' data-tick="{esc(text)}"/>'))
        body.append(_text(tick_w, y + 1.0, text, 8.0, p["muted"], "end"))
    if highlight:
        start, end, _difference = highlight
        body.append(f'<rect x="{at_x(start):.2f}" y="{top - 3:.2f}" width="{at_x(end) - at_x(start):.2f}" '
                    f'height="{bottom - top + 4.5:.2f}" fill="{_tint(t["focus"], p["paper"])}"/>')
    spacing = (right - left) / max(1, last_x - first_x)
    step = max(1, math.ceil((max(_width(name, 8.0) for _x, name in periods) + 1.5) / spacing))   # sin rótulos pegados
    for i, (x, name) in enumerate(periods):
        if (len(periods) - 1 - i) % step == 0:
            body.append(_text(at_x(x), height - foot + 3.6, name, 8.0, p["muted"], "middle")
                        .replace("<text ", f'<text data-axis="{x}" ', 1))
    if projections:
        cut = (at_x(main["points"][-1]["x"]) + at_x(projections[0]["points"][0]["x"])) / 2
        body.append(_line(cut, top - 3, cut, bottom + 1.5, p["muted"], 0.3, "0.6 1"))
        body.append(_text(cut + 1.2, top - 1.0, "proyección", 8.0, p["muted"]))
    for s in sorted(series, key=lambda s: s is main):
        colour = colours[id(s)]
        runs, run = [], []
        for q in s["points"]:
            if run and q["x"] - run[-1]["x"] > 1:
                runs.append(run)
                run = []
            run.append(q)
        runs.append(run)
        name = esc(s["label"])
        for run in runs:
            if len(run) > 1:
                coords = " ".join(f"{at_x(q['x']):.2f},{at_y(float(q['value'])):.2f}" for q in run)
                body.append(f'<polyline points="{coords}" data-series="{name}" fill="none" stroke="{colour}" '
                            f'stroke-width="{1.2 if s is main else 0.7}" stroke-linejoin="round"/>')
        for q in s["points"]:
            body.append(_data(f'<circle cx="{at_x(q["x"]):.2f}" cy="{at_y(float(q["value"])):.2f}" '
                              f'r="{1.35 if s is main else 0.9}" fill="{colour}" data-x="{q["x"]}" data-series="{name}"/>',
                              q["text"]))
    for proj in projections:
        origin = main["points"][-1]
        coords = [(at_x(origin["x"]), at_y(float(origin["value"])))] + [(at_x(q["x"]), at_y(float(q["value"])))
                                                                        for q in proj["points"]]
        body.append('<polyline points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in coords) + f'" data-projection="1" '
                    f'fill="none" stroke="{t["focus"]}" stroke-width="0.8" stroke-dasharray="1.6 1.1"/>')
        for q in proj["points"]:
            body.append(_data(f'<circle cx="{at_x(q["x"]):.2f}" cy="{at_y(float(q["value"])):.2f}" r="1.3" '
                              f'fill="{p["paper"]}" stroke="{t["focus"]}" stroke-width="0.6" data-x="{q["x"]}" data-f="1"/>',
                              q["text"]))
    # rótulos al final de cada línea, separados entre sí
    if projections:                     # la última cifra observada va junto a su punto, no entre las proyectadas
        tip = main["points"][-1]
        rising = len(main["points"]) < 2 or main["points"][-2]["value"] <= tip["value"]
        body.append(_text(at_x(tip["x"]) - 1.6, at_y(float(tip["value"])) + (-2.4 if rising else 4.8), tip["text"], 10.5,
                          p["ink"], "end", 700))
    ends = [(at_y(float(s["points"][-1]["value"])), at_x(s["points"][-1]["x"]), s["points"][-1]["text"], s["label"],
             p["ink"] if s is main else p["text"], 700 if s is main else 400) for s in series
            if not (projections and s is main)]
    ends += [(at_y(float(x["points"][-1]["value"])), at_x(x["points"][-1]["x"]), x["points"][-1]["text"], x["label"],
              p["muted"], 400) for x in projections]
    order = sorted(range(len(ends)), key=lambda i: ends[i][0])
    spread = charts._spread([ends[i][0] for i in order], 7.6, top + 1, bottom - 2)
    for i, y in zip(order, spread):
        _y0, x, text, name, ink, weight = ends[i]
        body.append(_text(right + 2.4, y + 0.6, text, 10.5 if weight == 700 else 9.5, ink, "start", weight))
        body.append(_text(right + 2.4, y + 4.0, name, 8.0, p["muted"]))
    if highlight:                                  # las dos cifras junto a sus puntos y la diferencia al otro lado
        start, end, difference = highlight
        a, b = (next(q for q in main["points"] if q["x"] == x) for x in (start, end))
        ya, yb = at_y(float(a["value"])), at_y(float(b["value"]))
        rising = b["value"] >= a["value"]
        # al subir, la cifra de partida va debajo y a la derecha: a su izquierda pasa la propia línea
        for q, y, dx, dy, anchor in ((a, ya, 2.6, 4.2, "start") if rising else (a, ya, -2.6, -1.8, "end"),
                                     (b, yb, -2.6, -1.8, "end") if rising else (b, yb, -2.6, 4.2, "end")):
            body.append(f'<circle cx="{at_x(q["x"]):.2f}" cy="{y:.2f}" r="2.4" fill="none" stroke="{t["focus"]}" '
                        'stroke-width="0.5"/>')
            body.append(_text(at_x(q["x"]) + dx, y + dy, q["text"], 9.5, p["ink"], anchor, 700)
                        .replace("<text ", f'<text data-hl="{q["x"]}" ', 1))
        body.append(_text(at_x(end) + 2.6, (ya + yb) / 2 + 1.0, difference, 11.0, p["ink"], "start", 700)
                    .replace("<text ", f'<text data-hl-diff="{start}:{end}" ', 1))
    first = main["points"][0]
    above = len(main["points"]) < 2 or main["points"][1]["value"] <= first["value"]
    y_first = at_y(float(first["value"])) + (-2.6 if above else 4.6)
    body.append(_text(at_x(first["x"]), y_first, first["text"], 9.0, p["ink"], "start" if ticks or at_x(first["x"]) < 12 else "middle", 700))
    if show_row:
        for q in main["points"]:
            body.append(_text(at_x(q["x"]), height - 1.2, _strip(q["text"]), 8.5, p["ink"], "middle", 400)
                        .replace("<text ", f'<text data-row="{q["x"]}" ', 1))
    return _svg(width, height, body, label, "series", zero="1" if zero else "")


def sparks(rows: list, width: float, height: float, p: dict, heads: tuple, label="Recorrido de cada indicador") -> str:
    """rows: {label, points: [{x, value, text}], change_text, good}. Cada fila con su propia escala (se declara)."""
    t = charts_pro.tones(p)
    name_w = min(width * 0.3, max(_width(r["label"], 9.5) for r in rows) + 4)
    value_w = max(_width(q["text"], 9.5) for r in rows for q in (r["points"][0], r["points"][-1])) + 5
    change_w = max(_width(r.get("change_text") or "", 9.5) for r in rows) + 6
    spark_x0, spark_x1 = name_w + value_w, width - value_w - change_w - 2
    head_h = 6.0
    row_h = min(17.0, (height - head_h) / len(rows))
    body = [_text(name_w + value_w - 3, 4.0, heads[0], 8.5, p["muted"], "end", 700),
            _text(spark_x1 + 3, 4.0, heads[1], 8.5, p["ink"], "start", 700),
            _text(width, 4.0, "Variación", 8.5, p["muted"], "end", 700)]
    for k, r in enumerate(rows):
        top = head_h + k * row_h
        mid = top + row_h / 2
        body.append(_line(0, top + 0.2, width, top + 0.2, p["rule"], 0.2))
        for j, part in enumerate(charts.wrap(r["label"], name_w - 2, 9.5)):
            body.append(_text(0, mid + 1.2 + (j - (len(charts.wrap(r["label"], name_w - 2, 9.5)) - 1) / 2) * 3.8, part, 9.5,
                              p["ink"], "start", 700))
        pts = r["points"]
        xs = [q["x"] for q in pts]
        values = [float(q["value"]) for q in pts]
        low, high = min(values), max(values)
        span = (high - low) or 1.0
        at_x = lambda v: spark_x0 + 1 + (v - xs[0]) / max(1, xs[-1] - xs[0]) * (spark_x1 - spark_x0 - 2)
        at_y = lambda v: top + row_h - 2.4 - (v - low) / span * (row_h - 4.8)
        run = [(at_x(q["x"]), at_y(float(q["value"]))) for q in pts]
        segments, current = [], [run[0]]
        for (a, b), point in zip(zip(xs, xs[1:]), run[1:]):
            if b - a > 1:
                segments.append(current)
                current = []
            current.append(point)
        segments.append(current)
        for seg in segments:
            if len(seg) > 1:
                body.append('<polyline points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in seg) +
                            f'" data-series="{k}" fill="none" stroke="{t["focus"]}" stroke-width="0.6"/>')
        for i, (q, (x, y)) in enumerate(zip(pts, run)):
            end = i in (0, len(pts) - 1)
            body.append(_data(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{1.0 if end else 0.45}" fill="{t["focus"]}" '
                              f'data-x="{q["x"]}" data-spark="{k}"/>', q["text"]))
        body.append(_text(spark_x0 - 3, mid + 1.2, pts[0]["text"], 9.5, p["muted"], "end"))
        body.append(_text(spark_x1 + 3, mid + 1.2, pts[-1]["text"], 9.5, p["ink"], "start", 700))
        good = r.get("good")
        colour = t["good"] if good is True else t["bad"] if good is False else p["ink"]
        body.append(_text(width, mid + 1.2, r.get("change_text") or "", 9.5, colour, "end", 700))
    return _svg(width, head_h + len(rows) * row_h + 0.5, body, label, "sparks")
