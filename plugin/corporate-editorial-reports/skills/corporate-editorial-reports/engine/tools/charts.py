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


def _data(element: str, text: str) -> str:
    """Liga la marca con la cifra que se lee junto a ella, para poder comprobar que la geometría le corresponde."""
    return element.replace("/>", f' data-t="{esc(text)}"/>', 1) if text else element


def _svg(width, height, body, label, kind="", **data):
    extra = "".join(f' data-{k}="{v}"' for k, v in [("chart", kind), *data.items()] if v != "")
    return (f'<svg class="chart"{extra} width="{width:.1f}mm" height="{height:.1f}mm" viewBox="0 0 {width:.1f} {height:.1f}" '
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


def _name_width(rows, name_w, width):
    """Un nombre largo no se monta sobre sus barras: la columna crece hasta que quepa en dos líneas (hasta el 40 % del ancho)."""
    for r in rows:
        pt = 10.5 if r.get("focus") else 10
        longest = max(len(line) for line in wrap(r["label"], name_w - 2, pt))
        if longest > max(6, int((name_w - 2) / (pt * PT * 0.53))):
            name_w = min(width * 0.4, max(name_w, longest * pt * PT * 0.55 + 3))
    return name_w


def _scale(values, length):
    low, high = min(0.0, min(values)), max(0.0, max(values))
    span = (high - low) or 1.0
    return (lambda v: (v - low) / span * length), (0.0 - low) / span * length


# ------------------------------------------------------------------------------------------------ ranking
def _key(x, y, entry, p):
    """Muestra de la leyenda: (texto, color, hueca, forma)."""
    text, colour, hollow, shape = entry
    fill, stroke = (p["paper"], p["ink"]) if hollow else (colour, colour)
    if shape == "dot":
        mark = f'<circle cx="{x + 1.5:.2f}" cy="{y - 1.3:.2f}" r="1.5" fill="{fill}" stroke="{stroke}" stroke-width="0.4"/>'
    else:
        mark = (f'<rect x="{x:.2f}" y="{y - 2.6:.2f}" width="4.6" height="2.7" fill="{fill}" stroke="{stroke}" '
                f'stroke-width="0.3"/>')
    return mark.replace("/>", ' data-key="1"/>') + _text(x + 6, y, text, 8.5, p["text"])


def _legend(entries, width, p):
    """Leyenda con las mismas formas y colores que las marcas; pasa de línea si no cabe. (cuerpo, alto)."""
    body, x, y = [], 0.0, 3.6
    for entry in entries:
        need = 6 + len(entry[0]) * 1.62 + 5
        if x and x + need - 5 > width:
            x, y = 0.0, y + 4.6
        body.append(_key(x, y, entry, p))
        x += need
    return body, y + 1.4


def _keys(rows, heads, p, shape):
    """Qué significa cada marca: hueca el período inicial; rellena el final, con el color de la entidad propia aparte."""
    focus = next((r["label"] for r in rows if r.get("focus")), None)
    if focus is None:
        return [(str(heads[0]), p["other"], True, shape), (str(heads[1]), p["other"], False, shape)]
    out = [(str(heads[0]), p["other"], True, shape), (f"{heads[1]}, {focus}", p["focus"], False, shape)]
    if len(rows) > 1:
        out.append((f"{heads[1]}, otras entidades", p["other"], False, shape))
    return out


def common_scale(groups) -> bool:
    """¿Pueden compartir escala los gráficos vecinos? Solo si el mayor de uno no aplasta al otro (hasta cinco veces)."""
    peaks = [max(max(abs(r["value"]), abs(r.get("old") or 0)) for r in rows) for rows in groups]
    return min(peaks) > 0 and max(peaks) / min(peaks) <= 5


def ranked(rows, width, height, p, heads, label="Ranking", max_step=None, peers=(), ref=None):
    """rows: {label, value, old, text, old_text, change, focus}. Dos barras por fila, desde cero y cada una con su cifra:
    hueca = período inicial, rellena = período final. heads: (inicial, final, cambio)."""
    if p.get("style", "classic") != "classic":
        import charts_pro
        return charts_pro.ranked(rows, width, height, p, heads, label, max_step, peers, ref)
    few = len(rows) <= 4                          # pocas filas: barras y filas más altas en lugar de dejar la página vacía
    legend, legend_h = _legend(_keys(rows, heads, p, "bar"), width - 24, p)
    top = legend_h + 3.0
    step = min(max_step or (30.0 if few else 19.0), (height - top) / max(1, len(rows)))
    cramped = step < 8.4                          # menos alto que esto y las dos cifras de una fila se pisan
    compact = step < 10.5
    name_w, change_w = _name_width(rows, min(52.0, width * 0.27), width), 24.0
    # `peers`: filas de los gráficos vecinos en la misma unidad; misma reserva de cifras y misma escala
    together = list(rows) + [r for group in peers for r in group]
    value_w = max(len(t) for r in together for t in (r["text"], r.get("old_text") or "")) * 1.95 + 3
    bar_w = max(8.0, width - name_w - change_w - value_w - 6)
    values = [r["value"] for r in together] + [r["old"] for r in together if r.get("old") is not None]
    at, zero = _scale(values, bar_w)
    x0 = name_w + 3
    body = legend + [_text(width - 1, 3.6, heads[2], 8.5, p["muted"], "end"),
                     _line(0, top - 1.4, width, top - 1.4, p["rule"], 0.3)]
    thick = min(8.0 if few else 5.0, step * (0.36 if compact else 0.3))
    for i, r in enumerate(rows):
        y = top + i * step
        mid = y + step / 2
        focus = r.get("focus")
        colour = p["focus"] if focus else p["other"]
        if focus:
            body.append(_rect(0, y + 0.2, width, step - 0.4, p["wash"]))
        body += _label(1.5, mid + 1.4, r["label"], name_w - 2, 10.5 if focus else 10, p["text"], 700 if focus else 400)
        pair = [(r["value"], r["text"], False)]
        if r.get("old") is not None:
            pair.insert(0, (r["old"], r.get("old_text") or "", True))
        gap = 0.4 if compact else 0.9
        start = mid - (len(pair) * thick + (len(pair) - 1) * gap) / 2
        for k, (value, text, hollow) in enumerate(pair):
            bar_y = start + k * (thick + gap)
            left, right = sorted((at(value), zero))
            if hollow:
                body.append(_data(f'<rect x="{x0 + left:.2f}" y="{bar_y + 0.15:.2f}" width="{max(0.0, right - left):.2f}" '
                                  f'height="{thick - 0.3:.2f}" fill="{p["paper"]}" stroke="{p["ink"]}" stroke-width="0.3"/>',
                                  text))
                size = 8.2 if compact else 9.0
            else:
                body.append(_data(_rect(x0 + left, bar_y, right - left, thick, colour), text))
                size = (9.0 if compact else 11.5) if focus else (8.6 if compact else 10.5)
            body.append(_text(x0 + right + 1.8, bar_y + thick / 2 + size * 0.125, text, size,
                              p["muted"] if hollow else p["ink"], weight=400 if hollow else 700 if focus else 600))
        body.append(_text(width - 1, mid + 1.4, r.get("change") or "", 9.5, p["ink"] if focus else p["muted"], "end",
                          700 if focus else 400))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.2))
    out = _svg(width, top + step * len(rows) + 0.5, body, label, "ranked", step=f"{step:.2f}", zero=f"{x0 + zero:.2f}")
    return out.replace("<svg ", '<svg data-cramped="1" ', 1) if cramped else out     # el medidor lo cuenta como «no cabe»


# ------------------------------------------------------------------------------------------------ puntos (antes → después)
def _columns_width(rows):
    number_w = max(17.0, max(len(t) for r in rows for t in (r["text"], r["old_text"])) * 2.0 + 3)     # según el texto
    change_w = max(22.0, max(len(r.get("change") or "") for r in rows) * 1.75 + 3)
    return number_w, change_w


def stacks(rows, width) -> bool:
    """¿Las cifras dejan tan poca pista que el nombre tiene que ir sobre su fila?"""
    number_w, change_w = _columns_width(rows)
    return width - min(52.0, width * 0.27) - 2 * number_w - change_w - 12 < 22.0


def dumbbell(rows, width, height, p, heads, label="Antes y después", max_step=None, stacked=False):
    """rows: {label, value, old, text, old_text, change, focus}. Las cifras van en dos columnas fijas (inicial, final): junto
    a los puntos se leerían al revés cuando el valor baja. Punto hueco = inicial; flecha y punto lleno = final."""
    if p.get("style", "classic") != "classic":
        import charts_pro
        return charts_pro.dumbbell(rows, width, height, p, heads, label, max_step, stacked)
    legend, legend_h = _legend(_keys(rows, heads, p, "dot"), width, p)
    top = legend_h + 8.0
    step = min(max_step or (30.0 if len(rows) <= 4 else 19.0), (height - top) / max(1, len(rows)))
    number_w, change_w = _columns_width(rows)
    name_w = _name_width(rows, min(52.0, width * 0.27), width)
    # no queda pista: el nombre va sobre su fila (`stacked`: lo pide un gráfico vecino, para que los dos se lean igual)
    above = stacked or stacks(rows, width)
    if above:
        name_w = 0.0
    cramped = above and step < 11.0 or width - name_w - 2 * number_w - change_w - 12 < 10.0
    old_x, new_x = name_w + number_w, name_w + 2 * number_w                  # bordes derechos de las columnas
    track = max(4.0, width - new_x - change_w - 12)
    values = [r["value"] for r in rows] + [r["old"] for r in rows]
    low, high = min(values), max(values)
    span = (high - low) or max(abs(high), 1.0)
    at = lambda v: (v - low) / span * track if high != low else track / 2
    x0 = new_x + 9
    head_y = legend_h + 3.6
    body = legend + [_text(old_x, head_y, heads[0], 8.5, p["muted"], "end"),
                     _text(new_x, head_y, heads[1], 8.5, p["ink"], "end", 700),
                     _text(width, head_y, heads[2], 8.5, p["muted"], "end"),
                     _line(0, head_y + 2.6, width, head_y + 2.6, p["rule"], 0.3)]
    for i, r in enumerate(rows):
        y = top + i * step
        mid = y + step / 2 + (1.8 if above else 0.0)
        focus = r.get("focus")
        colour = p["focus"] if focus else p["other"]
        if focus:
            body.append(_rect(0, y + 0.3, width, step - 0.6, p["wash"]))
        if above:
            body.append(_text(1.5, y + 4.4, r["label"], 10.5 if focus else 10, p["text"], "start",       # mismo cuerpo
                              700 if focus else 400))                                              # que al lado
        else:
            body += _label(1.5, mid + 1.4, r["label"], name_w - 2, 10.5 if focus else 10, p["text"], 700 if focus else 400)
        a, b = x0 + at(r["old"]), x0 + at(r["value"])
        body.append(_line(x0 - 4, mid, x0 + track + 4, mid, p["soft"], 0.2, "0.6 1"))
        body.append(_line(a, mid, b, mid, colour, 2.2 if focus else 1.6))
        body.append(_data(f'<circle cx="{a:.2f}" cy="{mid:.2f}" r="1.7" fill="{p["paper"]}" stroke="{p["ink"]}" '
                          f'stroke-width="0.5"/>', r["old_text"]))
        body.append(_data(f'<circle cx="{b:.2f}" cy="{mid:.2f}" r="{2.4 if focus else 2}" fill="{colour}"/>', r["text"]))
        if abs(b - a) > 6.5:                                         # flecha hacia el valor final
            way = 1 if b > a else -1
            tip = b - way * (2.6 if focus else 2.2)
            body.append(f'<path d="M{tip - way * 2.2:.2f} {mid - 1.7:.2f}L{tip:.2f} {mid:.2f}L{tip - way * 2.2:.2f} '
                        f'{mid + 1.7:.2f}Z" fill="{colour}"/>')
        body.append(_text(old_x, mid + 1.4, r["old_text"], 9.5, p["muted"], "end"))
        body.append(_text(new_x, mid + 1.4, r["text"], 10.5, p["ink"], "end", 700))
        body.append(_text(width - 1, mid + 1.4, r.get("change") or "", 9.5, p["muted"], "end"))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.2))
    out = _svg(width, top + step * len(rows) + 0.5, body, label, "dumbbell", step=f"{step:.2f}",
               mode="above" if above else "beside")
    return out.replace("<svg ", '<svg data-cramped="1" ', 1) if cramped else out


# ------------------------------------------------------------------------------------------------ columnas
def columns(points, width, height, p, label="Comparación entre períodos", value_pt=20, extent=None, change=None):
    """points: {period, value, text}. La última columna se destaca. `extent`: valores de otros gráficos con la misma escala."""
    if p.get("style", "classic") != "classic":
        import charts_pro
        return charts_pro.columns(points, width, height, p, label, value_pt, extent, change)
    base = height - 8
    top = value_pt * PT + 4
    slot = width / len(points)
    bar = min(34.0, slot * 0.56)
    at, zero = _scale([q["value"] for q in points] + list(extent or []), base - top)
    y_zero = base - zero
    body = [_line(0, y_zero, width, y_zero, p["rule"], 0.35)]
    for i, q in enumerate(points):
        x = slot * i + (slot - bar) / 2
        y = base - at(q["value"])
        last = i == len(points) - 1
        body.append(_data(_rect(x, min(y, y_zero), bar, abs(y_zero - y), p["focus"] if last else p["other"]), q["text"]))
        size = value_pt if last else max(9.0, value_pt * 0.72)
        body.append(_text(x + bar / 2, min(y, y_zero) - 2.2, q["text"], size, p["ink"], "middle", 700 if last else 400, "serif"))
        body.append(_text(x + bar / 2, height - 1.8, q["period"], 10, p["muted"], "middle", 700 if last else 400))
    return _svg(width, height, body, label, "columns")


def diverging(rows, width, height, p, label="Cambios", max_step=None, highlight=0):
    """rows: {label, value, text}. Barras desde un cero central; el signo no implica juicio."""
    if p.get("style", "classic") != "classic":
        import charts_pro
        return charts_pro.diverging(rows, width, height, p, label, max_step, highlight)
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
        body.append(_data(_rect(x, mid - min(3.6, step * 0.3), length, min(7.2, step * 0.6),
                                p["focus"] if strong else p["other"]), r["text"]))
        if r["value"] >= 0:
            body.append(_text(zero + length + 2, mid + 1.6, r["text"], 11, p["ink"], "start", 700 if strong else 600))
        else:
            body.append(_text(zero - length - 2, mid + 1.6, r["text"], 11, p["ink"], "end", 700 if strong else 600))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.2))
    body.append(_line(zero, 0, zero, step * len(rows), p["ink"], 0.4))
    return _svg(width, step * len(rows) + 0.5, body, label, "diverging", step=f"{step:.2f}", zero=f"{zero:.2f}")


# ------------------------------------------------------------------------------------------------ puente de contribución
def bridge(start, steps, end, width, height, p, label="Contribución al cambio"):
    """start/end: {label, value, text}; steps: {label, value(delta), text}. Requiere que las partes sumen el total."""
    if p.get("style", "classic") != "classic":
        import charts_pro
        return charts_pro.bridge(start, steps, end, width, height, p, label)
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
        colour = p["ink"] if total else p["parts"][1] if item["value"] >= 0 else p["neg"]
        y1, y2 = sorted((y_of(a), y_of(b)))
        body.append(_data(_rect(x, y1, bar, max(0.6, y2 - y1), colour), item["text"]))
        body.append(_text(x + bar / 2, y1 - 2, item["text"], 11.5 if total else 10.5, p["ink"], "middle", 700))
        for j, part in enumerate(wrap(item["label"], slot - 2, 9, 3)):
            body.append(_text(x + bar / 2, base + 4.2 + j * 3.6, part, 9, p["muted"] if not total else p["text"], "middle"))
        if i < len(items) - 1:
            join = y_of(b if i else start["value"])
            body.append(_line(x + bar, join, x + slot, join, p["muted"], 0.2, "0.8 0.8"))
    return _svg(width, height, body, label, "bridge")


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
    if p.get("style", "classic") != "classic":
        import charts_pro
        return charts_pro.slope(rows, width, height, p, heads, label)
    top, bottom = 10.0, height - 3.0
    values = [r["value"] for r in rows] + [r["old"] for r in rows]
    low, high = min(values), max(values)
    span = (high - low) or max(abs(high), 1.0)
    y_of = lambda v: bottom - (v - low) / span * (bottom - top) if high != low else (top + bottom) / 2
    old_w = max(len(r["old_text"]) for r in rows) * 1.8 + 3           # ancho estimado de la cifra inicial
    new_w = max(len(r["text"]) for r in rows) * 2.0 + 5
    name_w = min(58.0, width * 0.3)
    need = max(len(r["label"]) * (0.56 if r.get("focus") else 0.53) for r in rows) * 9 * PT      # va en una sola línea
    name_w = max(name_w, min(need + 1.0, width * 0.45))                  # un nombre largo no se sale por la izquierda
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
        for x, y, shown in ((x0, y_of(r["old"]), r["old_text"]), (x1, y_of(r["value"]), r["text"])):
            body.append(_data(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{1.8 if focus else 1.2}" fill="{colour}"/>', shown))
        weight = 700 if focus else 400
        ink = p["ink"] if focus else p["text"]
        body.append(_text(x0 - old_w - 3, yl + 1.3, r["label"], 9, ink, "end", weight))
        body.append(_text(x0 - 3, yl + 1.3, r["old_text"], 9.5, p["muted"], "end", weight))
        body.append(_text(x1 + 3, yr + 1.3, r["text"], 10.5 if focus else 9.5, ink, "start", 700 if focus else 600))
    return _svg(width, height, body, label, "slope")


# ------------------------------------------------------------------------------------------------ composición de un total
def _luminance(colour: str) -> float:
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _readable(back: str, ink: str) -> str:
    """Blanco o tinta de la identidad; negro solo si ninguno llega a 4,5:1 sobre ese fondo."""
    base = _luminance(back) + 0.05
    white, dark = 1.05 / base, base / (_luminance(ink) + 0.05)
    best, colour = max((white, "#ffffff"), (dark, ink))
    return colour if best >= 4.5 else "#000000"


def share(periods, width, height, p, label="Composición"):
    """periods: {period, parts: [{label, value, text, share_text}]}. Barras al 100 %: partes declaradas que suman el total."""
    if p.get("style", "classic") != "classic":
        import charts_pro
        return charts_pro.share(periods, width, height, p, label)
    names = [q["label"] for q in periods[0]["parts"]]
    colours = p["parts"]                          # partes de un total: nunca el color que identifica a la entidad propia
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
            body.append(_data(_rect(x, y, max(0.0, w - 0.6), bar_h, colours[i % len(colours)]), q["share_text"]))
            if w > 17:
                body.append(_text(x + 2.2, y + bar_h / 2 + 1.5, q["share_text"], 10.5,
                                  _readable(colours[i % len(colours)], p["ink"]), "start", 700))
            x += w
        y += bar_h + 3
    y += 2
    for i, name in enumerate(names):
        body.append(_rect(0, y, 3.4, 3.4, colours[i % len(colours)]).replace("/>", ' data-key="1"/>'))
        body.append(_text(5.5, y + 3, name, 9.5, p["text"]))
        for j, block in enumerate(periods):
            body.append(_text(width - (len(periods) - 1 - j) * 34, y + 3, block["parts"][i]["text"], 9.5,
                              p["ink"] if j else p["muted"], "end", 700 if j else 400))
        y += 6.2
    return _svg(width, y + 1, body, label, "share")
