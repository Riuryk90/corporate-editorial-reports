#!/usr/bin/env python3
"""Gráficos SVG en milímetros para el informe por preguntas (**[EXPERIMENTAL]**, CER-MACRO-05). Solo biblioteca estándar.

El lienzo (`viewBox`) coincide con el tamaño impreso en mm, así el texto nunca se encoge. Sin ejes numéricos: cada marca
lleva su cifra, ya formateada por quien llama (aquí no se formatea ni se calcula ninguna cifra visible). Las escalas de
barras parten de cero; el gráfico de puntos no dibuja barras y puede usar una escala acotada.
"""

from __future__ import annotations

import html

PT = 0.3528
esc = lambda v: html.escape(str(v), quote=True)


def _svg(width, height, body, label):
    return (f'<svg class="chart" width="{width:.1f}mm" height="{height:.1f}mm" viewBox="0 0 {width:.1f} {height:.1f}" '
            f'role="img" aria-label="{esc(label)}">{"".join(body)}</svg>')


def _text(x, y, text, pt, fill, anchor="start", weight=400, cls=""):
    extra = f' class="{cls}"' if cls else ""
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{pt * PT:.3f}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}"{extra}>{esc(text)}</text>')


def _rect(x, y, w, h, fill, opacity=1):
    op = f' opacity="{opacity}"' if opacity != 1 else ""
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{max(0, w):.2f}" height="{max(0, h):.2f}" fill="{fill}"{op}/>'


def _line(x1, y1, x2, y2, stroke, width=0.25, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{stroke}" stroke-width="{width}"{d}/>'


def wrap(text: str, width_mm: float, pt: float, lines: int = 2) -> list:
    """Parte un texto en como mucho `lines` líneas según un ancho medio de carácter; nunca recorta con puntos suspensivos."""
    limit = max(6, int(width_mm / (pt * PT * 0.53)))
    out, current = [], ""
    for word in str(text).split():
        candidate = f"{current} {word}".strip()
        if len(candidate) <= limit or not current:
            current = candidate
        else:
            out.append(current)
            current = word
    out.append(current)
    if len(out) > lines:
        out = out[:lines - 1] + [" ".join(out[lines - 1:])]
    return out


def _label(x, y, text, width, pt, fill, weight=400, anchor="start"):
    parts = wrap(text, width, pt)
    first = y - (len(parts) - 1) * pt * PT * 0.58
    return [_text(x, first + i * pt * PT * 1.16, part, pt, fill, anchor, weight) for i, part in enumerate(parts)]


def _scale(values, length):
    low, high = min(0.0, min(values)), max(0.0, max(values))
    span = (high - low) or 1.0
    return (lambda v: (v - low) / span * length), (0.0 - low) / span * length


# ------------------------------------------------------------------------------------------------ ranking
def ranked(rows, width, height, p, heads, label="Ranking", max_step=None):
    """rows: {label, value, old, text, change, focus}. Barra = período final; marca = período inicial; cambio a la derecha."""
    top = 8.0
    few = len(rows) <= 4                          # pocas filas: barras y filas más altas en lugar de dejar la página vacía
    step = min(max_step or (30.0 if few else 19.0), (height - top) / max(1, len(rows)))
    name_w, change_w, value_w = min(52.0, width * 0.27), 27.0, 27.0
    bar_w = width - name_w - change_w - value_w - 6
    values = [r["value"] for r in rows] + [r["old"] for r in rows if r.get("old") is not None]
    at, zero = _scale(values, bar_w)
    x0 = name_w + 3
    body = [_text(x0, 3.6, heads[0], 8.5, p["muted"]), _text(width, 3.6, heads[1], 8.5, p["muted"], "end"),
            _line(0, 5.6, width, 5.6, p["rule"], 0.3)]
    for i, r in enumerate(rows):
        y = top + i * step
        mid = y + step / 2
        if r.get("focus"):
            body.append(_rect(0, y + 0.3, width, step - 0.6, p["wash"]))
        body += _label(1.5, mid + 1.4, r["label"], name_w - 2, 10.5 if r.get("focus") else 10, p["text"],
                       700 if r.get("focus") else 400)
        thickness = min(12.0 if few else 7.6, step * 0.5)
        left, right = sorted((at(r["value"]), zero))
        body.append(_rect(x0 + left, mid - thickness / 2, right - left, thickness, p["focus"] if r.get("focus") else p["other"]))
        end = x0 + right
        if r.get("old") is not None:
            xo = x0 + at(r["old"])
            end = max(end, xo)                       # la cifra nunca queda cruzada por la marca del período inicial
            body.append(_line(xo, mid - thickness / 2 - 1.2, xo, mid + thickness / 2 + 1.2, p["ink"], 0.55))
        body.append(_text(end + 2, mid + 1.6, r["text"], 12 if r.get("focus") else 10.5,
                          p["ink"], weight=700 if r.get("focus") else 600))
        body.append(_text(width - 1, mid + 1.4, r.get("change") or "", 9.5, p["muted"], "end"))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.2))
    return _svg(width, top + step * len(rows) + 0.5, body, label)


# ------------------------------------------------------------------------------------------------ puntos (antes → después)
def dumbbell(rows, width, height, p, heads, label="Antes y después", max_step=None):
    """rows: {label, value, old, text, old_text, change, focus}. Punto hueco = inicial; punto lleno = final."""
    top = 9.0
    step = min(max_step or (30.0 if len(rows) <= 4 else 19.0), (height - top) / max(1, len(rows)))
    name_w, change_w = min(52.0, width * 0.27), 27.0
    track = width - name_w - change_w - 36
    values = [r["value"] for r in rows] + [r["old"] for r in rows]
    low, high = min(values), max(values)
    span = (high - low) or max(abs(high), 1.0)
    at = lambda v: (v - low) / span * track if high != low else track / 2
    x0 = name_w + 18
    body = [f'<circle cx="{name_w + 5:.1f}" cy="2.7" r="1.3" fill="{p["paper"]}" stroke="{p["ink"]}" stroke-width="0.4"/>',
            _text(name_w + 8, 3.8, heads[0], 8.5, p["muted"]),
            f'<circle cx="{name_w + 28:.1f}" cy="2.7" r="1.5" fill="{p["ink"]}"/>', _text(name_w + 31, 3.8, heads[1], 8.5, p["muted"]),
            _text(width, 3.8, heads[2], 8.5, p["muted"], "end"), _line(0, 6.4, width, 6.4, p["rule"], 0.3)]
    for i, r in enumerate(rows):
        y = top + i * step
        mid = y + step / 2
        focus = r.get("focus")
        colour = p["focus"] if focus else p["other"]
        if focus:
            body.append(_rect(0, y + 0.3, width, step - 0.6, p["wash"]))
        body += _label(1.5, mid + 1.4, r["label"], name_w - 2, 10.5 if focus else 10, p["text"], 700 if focus else 400)
        a, b = x0 + at(r["old"]), x0 + at(r["value"])
        body.append(_line(x0 - 4, mid, x0 + track + 4, mid, p["soft"], 0.2, "0.6 1"))
        body.append(_line(a, mid, b, mid, colour, 2.2 if focus else 1.6))
        body.append(f'<circle cx="{a:.2f}" cy="{mid:.2f}" r="1.7" fill="{p["paper"]}" stroke="{p["ink"]}" stroke-width="0.5"/>')
        body.append(f'<circle cx="{b:.2f}" cy="{mid:.2f}" r="{2.4 if focus else 2}" fill="{colour}"/>')
        left_text, right_text = (r["old_text"], r["text"]) if a <= b else (r["text"], r["old_text"])
        weights = (400, 700) if a <= b else (700, 400)
        body.append(_text(min(a, b) - 3.2, mid + 1.4, left_text, 9.5 if weights[0] == 400 else 10.5,
                          p["muted"] if weights[0] == 400 else p["ink"], "end", weights[0]))
        body.append(_text(max(a, b) + 3.2, mid + 1.4, right_text, 9.5 if weights[1] == 400 else 10.5,
                          p["muted"] if weights[1] == 400 else p["ink"], "start", weights[1]))
        body.append(_text(width - 1, mid + 1.4, r.get("change") or "", 9.5, p["muted"], "end"))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.2))
    return _svg(width, top + step * len(rows) + 0.5, body, label)


# ------------------------------------------------------------------------------------------------ columnas
def columns(points, width, height, p, label="Comparación entre períodos", value_pt=20):
    """points: {period, value, text}. La última columna se destaca."""
    base = height - 8
    top = value_pt * PT + 4
    slot = width / len(points)
    bar = min(34.0, slot * 0.56)
    at, zero = _scale([q["value"] for q in points], base - top)
    y_zero = base - zero
    body = [_line(0, y_zero, width, y_zero, p["rule"], 0.35)]
    for i, q in enumerate(points):
        x = slot * i + (slot - bar) / 2
        y = base - at(q["value"])
        last = i == len(points) - 1
        body.append(_rect(x, min(y, y_zero), bar, abs(y_zero - y), p["focus"] if last else p["other"]))
        size = value_pt if last else max(9.0, value_pt * 0.72)
        body.append(_text(x + bar / 2, min(y, y_zero) - 2.2, q["text"], size, p["ink"], "middle", 700 if last else 400, "serif"))
        body.append(_text(x + bar / 2, height - 1.8, q["period"], 10, p["muted"], "middle", 700 if last else 400))
    return _svg(width, height, body, label)


def diverging(rows, width, height, p, label="Cambios", max_step=None, highlight=0):
    """rows: {label, value, text}. Barras desde un cero central; el signo no implica juicio."""
    step = min(max_step or (30.0 if len(rows) <= 4 else 15.0), height / max(1, len(rows)))
    wide = lambda rows_: max((len(r["text"]) * 2.15 + 3 for r in rows_), default=0.0)     # sitio para la cifra a cada lado
    scaled = max_step is not None or wide(rows) > 27.0
    if scaled:          # cifras largas o ruta redactada: escala según el texto de cada lado
        name_w = min(80.0, width * 0.34)
        left_w, right_w = wide([r for r in rows if r["value"] < 0]), wide([r for r in rows if r["value"] >= 0])
        down = max((-r["value"] for r in rows if r["value"] < 0), default=0.0)
        up = max((r["value"] for r in rows if r["value"] >= 0), default=0.0)
        scale = max(10.0, width - name_w - left_w - right_w - 2) / ((down + up) or 1.0)
        zero = name_w + 2 + left_w + down * scale
    else:
        name_w = min(92.0, width * 0.38)
        track = width - name_w - 54
        low = any(r["value"] < 0 for r in rows)
        zero = name_w + 26 + (track / 2 if low else 0)
        scale = (track / 2 if low else track) / (max(abs(r["value"]) for r in rows) or 1.0)
    body = []
    for i, r in enumerate(rows):
        y = i * step
        mid = y + step / 2
        body += _label(0, mid + 1.4, r["label"], name_w - 2, 10, p["text"])
        length = abs(r["value"]) * scale
        x = zero if r["value"] >= 0 else zero - length
        strong = r.get("focus", i == highlight)
        body.append(_rect(x, mid - min(3.6, step * 0.3), length, min(7.2, step * 0.6), p["focus"] if strong else p["other"]))
        if r["value"] >= 0:
            body.append(_text(zero + length + 2, mid + 1.6, r["text"], 11, p["ink"], "start", 700 if strong else 600))
        else:
            body.append(_text(zero - length - 2, mid + 1.6, r["text"], 11, p["ink"], "end", 700 if strong else 600))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.2))
    body.append(_line(zero, 0, zero, step * len(rows), p["ink"], 0.4))
    return _svg(width, step * len(rows) + 0.5, body, label)


# ------------------------------------------------------------------------------------------------ puente de contribución
def bridge(start, steps, end, width, height, p, label="Contribución al cambio"):
    """start/end: {label, value, text}; steps: {label, value(delta), text}. Requiere que las partes sumen el total."""
    items = [start] + steps + [end]
    slot = width / len(items)
    bar = min(28.0, slot * 0.62)
    base, top = height - 16, 9.0
    running, spans = start["value"], [(0.0, start["value"])]
    for s in steps:
        spans.append((running, running + s["value"]))
        running += s["value"]
    spans.append((0.0, end["value"]))
    values = [v for pair in spans for v in pair]
    low, high = min(0.0, min(values)), max(values)   # el eje nunca se corta: con cambios diminutos se usa otra forma
    span = (high - low) or 1.0
    y_of = lambda v: base - (v - low) / span * (base - top)
    body = [_line(0, base, width, base, p["rule"], 0.35)]
    for i, (item, (a, b)) in enumerate(zip(items, spans)):
        x = slot * i + (slot - bar) / 2
        total = i in (0, len(items) - 1)
        colour = p["ink"] if total else p["focus"] if item["value"] >= 0 else p["neg"]
        y1, y2 = sorted((y_of(a), y_of(b)))
        body.append(_rect(x, y1, bar, max(0.6, y2 - y1), colour))
        body.append(_text(x + bar / 2, y1 - 2, item["text"], 11.5 if total else 10.5, p["ink"], "middle", 700))
        for j, part in enumerate(wrap(item["label"], slot - 2, 9, 3)):
            body.append(_text(x + bar / 2, base + 4.2 + j * 3.6, part, 9, p["muted"] if not total else p["text"], "middle"))
        if i < len(items) - 1:
            join = y_of(b if i else start["value"])
            body.append(_line(x + bar, join, x + slot, join, p["muted"], 0.2, "0.8 0.8"))
    return _svg(width, height, body, label)


# ------------------------------------------------------------------------------------------------ pendientes entre dos períodos
def _spread(wanted, gap, low, high):
    """Posiciones verticales sin solaparse, lo más cerca posible de las pedidas."""
    order = sorted(range(len(wanted)), key=wanted.__getitem__)
    out = list(wanted)
    floor = low
    for i in order:
        out[i] = max(out[i], floor)
        floor = out[i] + gap
    ceiling = high
    for i in reversed(order):
        out[i] = min(out[i], ceiling)
        ceiling = out[i] - gap
    return out


def slope(rows, width, height, p, heads, label="Pendiente entre períodos"):
    """rows: {label, value, old, text, old_text, focus}. Posición, no longitud: la escala puede no partir de cero y se dice."""
    top, bottom = 10.0, height - 3.0
    values = [r["value"] for r in rows] + [r["old"] for r in rows]
    low, high = min(values), max(values)
    span = (high - low) or max(abs(high), 1.0)
    y_of = lambda v: bottom - (v - low) / span * (bottom - top) if high != low else (top + bottom) / 2
    old_w = max(len(r["old_text"]) for r in rows) * 1.8 + 3           # ancho estimado de la cifra inicial
    new_w = max(len(r["text"]) for r in rows) * 2.0 + 5
    name_w = min(58.0, width * 0.3)
    x0, x1 = name_w + old_w + 3, width - new_w
    gap = 4.3
    left = _spread([y_of(r["old"]) for r in rows], gap, top, bottom)
    right = _spread([y_of(r["value"]) for r in rows], gap, top, bottom)
    body = [_text(x0, 4.2, heads[0], 9, p["muted"], "middle", 700), _text(x1, 4.2, heads[1], 9, p["muted"], "middle", 700),
            _line(x0, 6.4, x0, bottom + 2, p["rule"], 0.3), _line(x1, 6.4, x1, bottom + 2, p["rule"], 0.3)]
    for r, yl, yr in sorted(zip(rows, left, right), key=lambda t: bool(t[0].get("focus"))):
        focus = r.get("focus")
        colour = p["focus"] if focus else p["other"]
        body.append(_line(x0, y_of(r["old"]), x1, y_of(r["value"]), colour, 1.3 if focus else 0.55))
        for x, y in ((x0, y_of(r["old"])), (x1, y_of(r["value"]))):
            body.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{1.8 if focus else 1.2}" fill="{colour}"/>')
        weight = 700 if focus else 400
        ink = p["ink"] if focus else p["text"]
        body.append(_text(x0 - old_w - 3, yl + 1.3, r["label"], 9, ink, "end", weight))
        body.append(_text(x0 - 3, yl + 1.3, r["old_text"], 9.5, p["muted"], "end", weight))
        body.append(_text(x1 + 3, yr + 1.3, r["text"], 10.5 if focus else 9.5, ink, "start", 700 if focus else 600))
    return _svg(width, height, body, label)


# ------------------------------------------------------------------------------------------------ composición de un total
def share(periods, width, height, p, label="Composición"):
    """periods: {period, parts: [{label, value, text, share_text}]}. Barras al 100 %: partes declaradas que suman el total."""
    names = [q["label"] for q in periods[0]["parts"]]
    colours = [p["focus"], p["ink"], p["other"], p["muted"], p["rule"], p["neg"]]
    legend_h = 6.2 * len(names) + 2
    room = max(24.0, height - legend_h - 2)
    bar_h = min(22.0, (room - 8 * len(periods)) / max(1, len(periods)))
    body, y = [], 0.0
    for block in periods:
        total = sum(q["value"] for q in block["parts"]) or 1.0
        body.append(_text(0, y + 4.4, block["period"], 10, p["muted"], "start", 700))
        x, y = 0.0, y + 6
        for i, q in enumerate(block["parts"]):
            w = q["value"] / total * width
            body.append(_rect(x, y, max(0.0, w - 0.6), bar_h, colours[i % len(colours)]))
            if w > 17:
                body.append(_text(x + 2.2, y + bar_h / 2 + 1.5, q["share_text"], 10.5, "#ffffff" if i < 4 else p["ink"],
                                  "start", 700))
            x += w
        y += bar_h + 3
    y += 2
    for i, name in enumerate(names):
        body.append(_rect(0, y, 3.4, 3.4, colours[i % len(colours)]))
        body.append(_text(5.5, y + 3, name, 9.5, p["text"]))
        for j, block in enumerate(periods):
            body.append(_text(width - (len(periods) - 1 - j) * 34, y + 3, block["parts"][i]["text"], 9.5,
                              p["ink"] if j else p["muted"], "end", 700 if j else 400))
        y += 6.2
    return _svg(width, y + 1, body, label)
