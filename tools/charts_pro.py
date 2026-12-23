#!/usr/bin/env python3
"""Lenguaje gráfico editorial propio (**[EXPERIMENTAL]**, CER-EVOLUTION-01). Solo biblioteca estándar.

Dos variantes sobre la misma geometría exacta que `charts.py` (que queda intacto como variante clásica):
`editorial` (sobria: jerarquía, color, etiquetas directas, período anterior como barra fantasma) y `premium` (además,
cambios en etiquetas de color, líneas de referencia declaradas y conectores). Reglas que no cambian:
- las longitudes parten de cero y son proporcionales; las posiciones son lineales;
- verde y rojo (propios) solo cuando los datos dicen qué es mejor; sin eso, tonos neutros;
- el color nunca va solo: hay cifra, signo, flecha o leyenda;
- este módulo no formatea ni calcula ninguna cifra visible.
"""

from __future__ import annotations

import charts
import identity as identity_mod
from charts import PT, _data, _label, _line, _rect, _scale, _svg, _text, esc, wrap

GOOD, BAD = "#1d7563", "#ad432b"


def tones(p: dict) -> dict:
    paper, primary, focus = p["paper"], p["primary"], p["focus"]
    mix = identity_mod.mix
    return {"focus": focus, "other": mix(primary, paper, 0.34), "ghost": mix(primary, paper, 0.76), "good": GOOD, "bad": BAD,
            "neutral": mix(primary, paper, 0.2), "band": mix(focus, paper, 0.9), "stripe": mix(primary, paper, 0.962),
            "parts": [primary, focus, mix(primary, paper, 0.42), mix(focus, paper, 0.55), p["muted"]]}


def _premium(p) -> bool:
    return p.get("style") == "premium"


def _tone(t: dict, good, fallback: str) -> str:
    return t["good"] if good is True else t["bad"] if good is False else fallback


def _pt_width(text: str, pt: float, weight: int = 600) -> float:
    """Ancho aproximado en mm (media de carácter); el medidor del navegador confirma que nada se pise."""
    return len(text) * pt * PT * (0.56 if weight >= 700 else 0.53)


def _arrow(x, y, up: bool, colour: str, size: float = 1.15) -> str:
    """Triángulo de dirección dibujado (no depende de la tipografía). (x, y) es el centro."""
    d = f"M{x - size:.2f} {y + size * .7:.2f}L{x:.2f} {y - size * .9:.2f}L{x + size:.2f} {y + size * .7:.2f}Z" if up else \
        f"M{x - size:.2f} {y - size * .7:.2f}L{x:.2f} {y + size * .9:.2f}L{x + size:.2f} {y - size * .7:.2f}Z"
    return f'<path d="{d}" fill="{colour}"/>'


def _change(body, right, mid, text, direction, good, p, t, strong: bool, size: float = 9.5):
    """Cambio entre períodos alineado a la derecha: flecha de dirección y texto; en premium, sobre etiqueta de color."""
    if not text:
        return
    colour = _tone(t, good, p["ink"] if strong else p["muted"])
    width = _pt_width(text, size, 700) * 1.08 + (4.2 if direction else 0.0)
    pill = _premium(p) and strong and direction
    if pill:
        back = _tone(t, good, t["neutral"])
        body.append(f'<rect x="{right - width - 3.2:.2f}" y="{mid - 2.9:.2f}" width="{width + 4.4:.2f}" height="5.8" rx="2.9" '
                    f'fill="{back}"/>')
        colour = "#ffffff"
    body.append(_text(right - 0.4, mid + size * PT * 0.36, text, size, colour, "end", 700 if strong else 600))
    if direction:
        body.append(_arrow(right - width + 0.9, mid - 0.1, direction > 0, colour))


_SHEEN = ('<defs><linearGradient id="cer-sheen-{0}" x1="0" y1="0" x2="{1}" y2="{2}"><stop offset="0" stop-color="#ffffff" '
          'stop-opacity="{3}"/><stop offset="0.55" stop-color="#ffffff" stop-opacity="0"/><stop offset="1" stop-color="#000000" '
          'stop-opacity="0.13"/></linearGradient></defs>')


def _bar(x, y, w, h, colour, p, down: bool = True) -> str:
    """Barra de datos. En premium, extremo redondeado y un velo de luz encima: da volumen sin tocar largo ni posición.
    `down`: el velo corre de arriba abajo (barras horizontales) o de izquierda a derecha (columnas)."""
    bar = _rect(x, y, w, h, colour)
    if not _premium(p) or w < 1.6 or h < 1.6:
        return bar
    return bar.replace("/>", ' rx="0.8"/>', 1)


def _light(x, y, w, h, p, down: bool = True) -> str:
    if not _premium(p) or w < 1.6 or h < 1.6:
        return ""
    name, x2, y2, top = ("v", 0, 1, 0.24) if down else ("h", 1, 0, 0.2)
    return _SHEEN.format(name, x2, y2, top) + (f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="0.8" '
                                               f'fill="url(#cer-sheen-{name})"/>')


def _halo(element: str, paper: str) -> str:
    """Filo del color del papel bajo las letras: una línea de referencia que pase por detrás no las tacha."""
    return element.replace("<text ", f'<text stroke="{paper}" stroke-width="1.1" paint-order="stroke" '
                                    f'stroke-linejoin="round" ', 1)


def _sign(value) -> int:
    return 0 if value == 0 else 1 if value > 0 else -1


# ------------------------------------------------------------------------------------------------ ranking
def ranked(rows, width, height, p, heads, label="Ranking", max_step=None, peers=(), ref=None):
    """Barra llena = período final; barra fina clara debajo = período inicial, cada una con su cifra. `ref`: {value, text,
    label}: línea de referencia ya formateada por quien llama (p. ej., la mediana de las entidades mostradas)."""
    t, premium = tones(p), _premium(p)
    few = len(rows) <= 4
    entries = [(str(heads[0]), t["ghost"], False, "bar")]
    focus_name = next((r["label"] for r in rows if r.get("focus")), None)
    if focus_name is None:
        entries.append((str(heads[1]), t["other"], False, "bar"))
    else:
        entries.append((f"{heads[1]}, {focus_name}", t["focus"], False, "bar"))
        if len(rows) > 1:
            entries.append((f"{heads[1]}, otras entidades", t["other"], False, "bar"))
    legend, legend_h = charts._legend(entries, width - 24, p)
    if ref and (not premium or (height - legend_h - 5.0) / max(1, len(rows)) < 10.5):
        ref = None                      # sin holgura no se aprietan las filas para meter una referencia
    top = legend_h + (5.0 if ref else 3.0)
    if len(rows) <= 3:                  # con dos o tres filas el gráfico ocupa su caja en vez de dejar media página vacía
        max_step = max(max_step or 0.0, 48.0 if len(rows) <= 2 else 36.0)
    step = min(max_step or (30.0 if few else 19.0), (height - top) / max(1, len(rows)))
    cramped, compact = step < 8.4, step < 10.5
    rank_w = 6.0 if len(rows) > 2 else 0.0
    name_w = charts._name_width(rows, min(52.0, width * 0.27), width - rank_w)
    together = list(rows) + [r for group in peers for r in group]
    change_w = max(20.0, max(_pt_width(r.get("change") or "", 9.5, 700) for r in together) + 9.0)
    value_w = max(_pt_width(x, 12, 700) for r in together for x in (r["text"], r.get("old_text") or "")) + 3
    bar_w = max(8.0, width - rank_w - name_w - change_w - value_w - 5)
    above = bar_w < width * 0.24 and step >= 16        # cifras largas: el nombre va arriba y la pista recupera su ancho
    inline = False                                     # ni así cabe: el cambio sube a la línea del nombre
    if above:
        bar_w = width - rank_w - change_w - value_w - 5
        longest = max(_pt_width(r["label"], 10.5, 700) for r in together)
        inline = bar_w < width * 0.24 and rank_w + longest + change_w + 4 <= width
        if inline:
            bar_w = width - rank_w - value_w - 5
        bar_w = max(8.0, bar_w)
    values = [r["value"] for r in together] + [r["old"] for r in together if r.get("old") is not None]
    if ref:
        values.append(ref["value"])
    at, zero = _scale(values, bar_w)
    x0 = rank_w + 1.8 if above else rank_w + name_w + 3
    body = legend + [_text(width - 1, 3.6, heads[2], 8.5, p["muted"], "end"),
                     _line(0, top - 1.4, width, top - 1.4, p["ink"], 0.45)]
    thick = min(12.0 if len(rows) <= 3 else 8.6 if few else 6.4, step * (0.46 if compact else 0.42))
    thin = max(1.3, thick * 0.36)
    gaps = []
    for i, r in enumerate(rows):
        y = top + i * step
        focus = r.get("focus")
        has_old = r.get("old") is not None
        mid = y + step / 2
        if focus:
            body.append(_rect(0, y + 0.25, width, step - 0.5, t["band"]))
            body.append(_rect(0, y + 0.25, 1.1, step - 0.5, t["focus"]))
        elif premium and i % 2 == 1:
            body.append(_rect(0, y + 0.25, width, step - 0.5, t["stripe"]))
        if rank_w:
            body.append(_text(3.6, mid + 1.4, str(i + 1), 9 if not focus else 11, p["ink"] if focus else p["text"],
                              "middle", 700))
        gap = 0.5
        block = thick + (gap + thin if has_old else 0.0)
        start = mid - block / 2 + (2.4 if above else 0.0)
        if above:
            body.append(_text(x0, start - 1.6, r["label"], 10.5 if focus else 10, p["ink"] if focus else p["text"],
                              weight=700 if focus else 400))
        else:
            body += _label(rank_w + 1.8, mid + 1.4, r["label"], name_w - 2, 10.5 if focus else 10,
                           p["ink"] if focus else p["text"], 700 if focus else 400)
        left, right = sorted((at(r["value"]), zero))
        colour = t["focus"] if focus else t["other"]
        body.append(_data(_bar(x0 + left, start, right - left, thick, colour, p), r["text"]))
        body.append(_light(x0 + left, start, right - left, thick, p))
        size = (9.6 if compact else 12.0) if focus else (8.6 if compact else 10.5)     # nunca menor que en la clásica
        labelled = [(x0 + right + 1.8, x0 + right + 1.8 + _pt_width(r["text"], size, 700))]     # al cuerpo que se dibuja
        value_y = start + thick / 2 + size * PT * 0.36
        body.append(_text(x0 + right + 1.8, value_y, r["text"], size, p["ink"], weight=700 if focus else 600))
        if has_old:
            o_left, o_right = sorted((at(r["old"]), zero))
            old_y = start + thick + gap
            body.append(_data(_rect(x0 + o_left, old_y, o_right - o_left, thin, t["ghost"]), r.get("old_text") or ""))
            old_size = 8.2 if compact else 9.0
            labelled.append((x0 + o_right + 1.8, x0 + o_right + 1.8 + _pt_width(r.get("old_text") or "", old_size)))
            body.append(_text(x0 + o_right + 1.8, old_y + thin + 0.7, r.get("old_text") or "", old_size, p["muted"]))
        direction = _sign(r["value"] - r["old"]) if has_old else 0
        _change(body, width - 1, start - 2.8 if inline else mid, r.get("change") or "", direction, r.get("good"), p, t,
                bool(focus))
        if r.get("tag") and step >= 13:
            if inline:                  # junto al nombre: la columna derecha queda para la cifra
                after = x0 + _pt_width(r["label"], 10.5 if focus else 10, 700) + 3
                if after + _pt_width(r["tag"], 8.5, 700) < width - change_w:
                    body.append(_text(after, start - 1.6, r["tag"], 8.5, p["ink"], weight=700))
            else:
                body.append(_text(width - 1, mid - 3.8, r["tag"], 8.5, p["ink"], "end", 700))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.15))
        if ref:                                 # la referencia se dibuja por tramos y no tacha ninguna cifra
            at_x = x0 + at(ref["value"])
            over_name = above and at_x <= x0 + _pt_width(r["label"], 10.5 if focus else 10, 700) + 2
            cut = start + thick + gap / 2 if has_old else mid       # entre la cifra actual y la anterior
            zones = [(start - 0.4 if over_name else y, cut, labelled[0]), (cut, y + step, labelled[-1])]
            gaps += [(a, b) for a, b, (low, high) in zones           # con holgura: la medida del texto es aproximada
                     if not low - 1 <= at_x <= low + (high - low) * 1.12 + 1]
    bottom = top + step * len(rows)
    if ref:
        x = x0 + at(ref["value"])
        line = _line(x, top - 1.4, x, top, p["ink"], 0.35, "1 1")
        body.append(line.replace("/>", f' data-ref="{esc(ref["text"])}"/>'))
        body += [_line(x, a, x, b, p["ink"], 0.35, "1 1") for a, b in gaps]
        note = f'{ref["label"]} {ref["text"]}'
        anchor = "end" if x + _pt_width(note, 8.5) > width - change_w else "start"
        body.append(_text(x + (-1.2 if anchor == "end" else 1.2), top - 1.9, note, 8.5, p["ink"], anchor, 600))
    out = _svg(width, bottom + 0.5, body, label, "ranked", step=f"{step:.2f}", zero=f"{x0 + zero:.2f}")
    return out.replace("<svg ", '<svg data-cramped="1" ', 1) if cramped else out


# ------------------------------------------------------------------------------------------------ puntos (antes → después)
def dumbbell(rows, width, height, p, heads, label="Antes y después", max_step=None, stacked=False):
    t, premium = tones(p), _premium(p)
    legend, legend_h = charts._legend(charts._keys(rows, heads, dict(p, other=t["other"], focus=t["focus"]), "dot"), width, p)
    top = legend_h + 8.0
    if len(rows) <= 3:
        max_step = max(max_step or 0.0, 48.0 if len(rows) <= 2 else 36.0)
    step = min(max_step or (30.0 if len(rows) <= 4 else 19.0), (height - top) / max(1, len(rows)))
    number_w, change_w = charts._columns_width(rows)
    number_w, change_w = number_w + 2.5, change_w + 4.0          # la cifra final va más grande que en la variante clásica
    name_w = charts._name_width(rows, min(52.0, width * 0.27), width)
    above = stacked or width - min(52.0, width * 0.27) - 2 * number_w - change_w - 12 < 22.0
    if above:
        name_w = 0.0
    cramped = above and step < 11.0 or width - name_w - 2 * number_w - change_w - 12 < 10.0
    old_x, new_x = name_w + number_w, name_w + 2 * number_w
    track = max(4.0, width - new_x - change_w - 12)
    values = [r["value"] for r in rows] + [r["old"] for r in rows]
    low, high = min(values), max(values)
    span = (high - low) or max(abs(high), 1.0)
    at = lambda v: (v - low) / span * track if high != low else track / 2
    x0 = new_x + 9
    head_y = legend_h + 3.6
    body = legend + [_text(old_x, head_y, heads[0], 8.5, p["muted"], "end"),
                     _text(new_x, head_y, heads[1], 9, p["ink"], "end", 700),
                     _text(width, head_y, heads[2], 8.5, p["muted"], "end"),
                     _line(0, head_y + 2.6, width, head_y + 2.6, p["ink"], 0.45)]
    for i, r in enumerate(rows):
        y = top + i * step
        mid = y + step / 2 + (1.8 if above else 0.0)
        focus = r.get("focus")
        colour = t["focus"] if focus else t["other"]
        if focus:
            body.append(_rect(0, y + 0.3, width, step - 0.6, t["band"]))
            body.append(_rect(0, y + 0.3, 1.1, step - 0.6, t["focus"]))
        elif premium and i % 2 == 1:
            body.append(_rect(0, y + 0.3, width, step - 0.6, t["stripe"]))
        if above:                       # el nombre acompaña a sus puntos aunque la fila sea alta
            body.append(_text(2.4, max(y + 4.4, mid - 6.0), r["label"], 10.5 if focus else 10,
                              p["ink"] if focus else p["text"], "start", 700 if focus else 400))
        else:
            body += _label(2.4, mid + 1.4, r["label"], name_w - 2, 10.5 if focus else 10,
                           p["ink"] if focus else p["text"], 700 if focus else 400)
        a, b = x0 + at(r["old"]), x0 + at(r["value"])
        body.append(_line(x0 - 4, mid, x0 + track + 4, mid, p["rule"], 0.2))
        big = 2.7 if focus else 2.2
        if premium and abs(b - a) > 0.5:          # estela: crece hacia el valor final; no altera ninguna posición
            body.append(f'<path d="M{a:.2f} {mid - 0.4:.2f}L{b:.2f} {mid - big * 0.8:.2f}L{b:.2f} {mid + big * 0.8:.2f}'
                        f'L{a:.2f} {mid + 0.4:.2f}Z" fill="{colour}" opacity="0.55"/>')
        else:
            body.append(_line(a, mid, b, mid, colour, 2.4 if focus else 1.8))
        body.append(_data(f'<circle cx="{a:.2f}" cy="{mid:.2f}" r="1.7" fill="{p["paper"]}" stroke="{p["ink"]}" '
                          f'stroke-width="0.45"/>', r["old_text"]))
        body.append(_data(f'<circle cx="{b:.2f}" cy="{mid:.2f}" r="{big}" fill="{colour}"/>', r["text"]))
        body.append(_text(old_x, mid + 1.4, r["old_text"], 9.5, p["muted"], "end"))
        body.append(_text(new_x, mid + 1.4, r["text"], 12 if focus else 10.5, p["ink"], "end", 700))
        _change(body, width - 1, mid, r.get("change") or "", _sign(r["value"] - r["old"]), r.get("good"), p, t, bool(focus))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.15))
    out = _svg(width, top + step * len(rows) + 0.5, body, label, "dumbbell", step=f"{step:.2f}",
               mode="above" if above else "beside")
    return out.replace("<svg ", '<svg data-cramped="1" ', 1) if cramped else out


# ------------------------------------------------------------------------------------------------ columnas
def columns(points, width, height, p, label="Comparación entre períodos", value_pt=20, extent=None, change=None):
    """`change`: {text, good} ya formateado; se muestra sobre la última columna."""
    t, premium = tones(p), _premium(p)
    base = height - 8
    top = value_pt * PT + 4 + (7.5 if change else 0.0)
    slot = width / len(points)
    bar = min(40.0, slot * 0.62)
    at, zero = _scale([q["value"] for q in points] + list(extent or []), base - top)
    y_zero = base - zero
    body = []
    heights = []
    for i, q in enumerate(points):
        x = slot * i + (slot - bar) / 2
        y = base - at(q["value"])
        last = i == len(points) - 1
        heights.append((x, min(y, y_zero)))
        body.append(_data(_bar(x, min(y, y_zero), bar, abs(y_zero - y), t["focus"] if last else t["ghost"], p), q["text"]))
        body.append(_light(x, min(y, y_zero), bar, abs(y_zero - y), p, down=False))
        size = value_pt * (1.1 if last and premium else 1.0) if last else max(9.0, value_pt * 0.72)
        body.append(_text(x + bar / 2, min(y, y_zero) - 2.2, q["text"], size, p["ink"] if last else p["muted"], "middle",
                          700 if last else 400, "serif"))
        body.append(_text(x + bar / 2, height - 1.8, q["period"], 10, p["ink"] if last else p["muted"], "middle",
                          700 if last else 400))
    body.append(_line(0, y_zero, width, y_zero, p["ink"], 0.45))
    if change and change.get("text"):
        x, y = heights[-1]
        text = change["text"]
        direction = _sign(points[-1]["value"] - points[0]["value"])
        size = 11.0 if _pt_width(text, 11, 700) + 9.0 <= width else 9.0
        w = _pt_width(text, size, 700) + 8.0
        center = max(w / 2 + 0.5, min(x + bar / 2, width - w / 2 - 0.5))      # la etiqueta no sale del gráfico
        yy = max(3.6, y - value_pt * PT - 6.4)
        back = _tone(t, change.get("good"), t["neutral"])
        body.append(f'<rect x="{center - w / 2:.2f}" y="{yy - 3.4:.2f}" width="{w:.2f}" height="6.8" rx="3.4" fill="{back}"/>')
        body.append(_arrow(center - w / 2 + 3.4, yy - 0.1, direction >= 0, "#ffffff", 1.3))
        body.append(_text(center + 2.4, yy + 1.4, text, size, "#ffffff", "middle", 700))
        if premium and len(points) == 2 and points[0]["value"] > 0 and points[1]["value"] > 0:
            x_old, y_old = heights[0]           # guía desde la altura anterior: hace visible el escalón
            body.append(_line(x_old + bar, y_old, x, y_old, p["ink"], 0.3, "1 1"))
    return _svg(width, height, body, label, "columns")


# ------------------------------------------------------------------------------------------------ cambios con signo
def diverging(rows, width, height, p, label="Cambios", max_step=None, highlight=0):
    t, premium = tones(p), _premium(p)
    judged = [r.get("good") for r in rows]
    legend, legend_h = [], 0.0
    if any(g is not None for g in judged):
        entries = [(text, colour, False, "bar") for text, colour, present in (
            ("Favorable", t["good"], True in judged), ("Desfavorable", t["bad"], False in judged),
            ("Sin sentido declarado", t["neutral"], None in judged)) if present]
        legend, legend_h = charts._legend(entries, width, p)
        legend_h += 1.5
    if len(rows) <= 3:
        max_step = max(max_step or 0.0, 32.0)
    step = min(max_step or (30.0 if len(rows) <= 4 else 15.0), (height - legend_h) / max(1, len(rows)))
    wide = lambda rows_: max((_pt_width(r["text"], 11.5, 700) + 3 for r in rows_), default=0.0)
    name_w = min(80.0, width * 0.34)
    left_w, right_w = wide([r for r in rows if r["value"] < 0]), wide([r for r in rows if r["value"] >= 0])
    down = max((-r["value"] for r in rows if r["value"] < 0), default=0.0)
    up = max((r["value"] for r in rows if r["value"] >= 0), default=0.0)
    scale = max(10.0, width - name_w - left_w - right_w - 4) / ((down + up) or 1.0)
    zero = name_w + 2 + left_w + down * scale
    body = list(legend)
    for i, r in enumerate(rows):
        y = legend_h + i * step
        mid = y + step / 2
        strong = r.get("focus", i == highlight)
        if strong:
            body.append(_rect(0, y + 0.25, width, step - 0.5, t["band"]))
        elif premium and i % 2 == 1:
            body.append(_rect(0, y + 0.25, width, step - 0.5, t["stripe"]))
        body += _label(1.8, mid + 1.4, r["label"], name_w - 2, 10.5 if strong else 10, p["ink"] if strong else p["text"],
                       700 if strong else 400)
        length = abs(r["value"]) * scale
        x = zero if r["value"] >= 0 else zero - length
        colour = _tone(t, r.get("good"), t["neutral"] if legend else t["focus"] if strong else t["other"])
        thick = min(12.0 if len(rows) <= 3 else 8.4, step * 0.66)
        body.append(_data(_bar(x, mid - thick / 2, length, thick, colour, p), r["text"]))
        body.append(_light(x, mid - thick / 2, length, thick, p))
        side = 1 if r["value"] >= 0 else -1
        body.append(_text(zero + side * (length + 2), mid + 1.6, r["text"], 11.5, p["ink"], "start" if side > 0 else "end",
                          700))
        body.append(_line(0, y + step, width, y + step, p["soft"], 0.15))
    body.append(_line(zero, legend_h, zero, legend_h + step * len(rows), p["ink"], 0.6))
    return _svg(width, legend_h + step * len(rows) + 0.5, body, label, "diverging", step=f"{step:.2f}", zero=f"{zero:.2f}")


# ------------------------------------------------------------------------------------------------ puente de contribución
def bridge(start, steps, end, width, height, p, label="Contribución al cambio"):
    t, premium = tones(p), _premium(p)
    items = [start] + steps + [end]
    slot = width / len(items)
    bar = min(32.0, slot * 0.68)
    base, top = height - 16, 11.0
    running, spans = start["value"], [(0.0, start["value"])]
    for s in steps:
        spans.append((running, running + s["value"]))
        running += s["value"]
    spans.append((0.0, end["value"]))
    values = [v for pair in spans for v in pair]
    low, high = min(0.0, min(values)), max(values)
    span = (high - low) or 1.0
    y_of = lambda v: base - (v - low) / span * (base - top)
    body = []
    for i, (item, (a, b)) in enumerate(zip(items, spans)):
        x = slot * i + (slot - bar) / 2
        total = i in (0, len(items) - 1)
        up = item["value"] >= 0
        colour = (t["ghost"] if i == 0 else t["focus"]) if total else \
            _tone(t, item.get("good"), t["other"] if up else p["muted"])
        y1, y2 = sorted((y_of(a), y_of(b)))
        body.append(_data(_bar(x, y1, bar, max(0.6, y2 - y1), colour, p), item["text"]))
        body.append(_light(x, y1, bar, max(0.6, y2 - y1), p, down=False))
        size = 13 if total else 11
        if premium and not total:
            w = _pt_width(item["text"], 10.5, 700) + 3.6
            body.append(f'<rect x="{x + bar / 2 - w / 2:.2f}" y="{y1 - 7.4:.2f}" width="{w:.2f}" height="5.6" rx="2.8" '
                        f'fill="{_tone(t, item.get("good"), t["neutral"])}"/>')
            body.append(_text(x + bar / 2, y1 - 3.3, item["text"], 10.5, "#ffffff", "middle", 700))
        else:
            body.append(_text(x + bar / 2, y1 - 2, item["text"], size, p["ink"], "middle", 700, "serif" if total else ""))
        for j, part in enumerate(wrap(item["label"], slot - 2, 9, 3)):
            body.append(_text(x + bar / 2, base + 4.2 + j * 3.6, part, 9, p["ink"] if total else p["text"], "middle",
                              700 if total else 400))
        if i < len(items) - 1:
            join = y_of(b if i else start["value"])
            body.append(_line(x + bar, join, x + slot, join, p["ink"], 0.25, "0.8 0.8"))
    body.append(_line(0, base, width, base, p["ink"], 0.45))
    return _svg(width, height, body, label, "bridge")


# ------------------------------------------------------------------------------------------------ pendientes
def slope(rows, width, height, p, heads, label="Pendiente entre períodos"):
    t, premium = tones(p), _premium(p)
    mine_row = next((r for r in rows if r.get("focus")), None)
    others = [r.get("good") for r in rows if not r.get("focus")]
    legend, legend_h = [], 0.0
    if premium and any(g is not None for g in others):
        entries = [(text, colour, False, "bar") for text, colour, present in (
            (mine_row["label"] if mine_row else "", t["focus"], mine_row is not None),
            ("Cambio favorable", t["good"], True in others), ("Cambio desfavorable", t["bad"], False in others),
            ("Sin sentido declarado", t["ghost"], None in others)) if present]
        legend, legend_h = charts._legend(entries, width, p)
        legend_h += 1.0
    top, bottom = 11.0 + legend_h, height - 3.0
    values = [r["value"] for r in rows] + [r["old"] for r in rows]
    low, high = min(values), max(values)
    span = (high - low) or max(abs(high), 1.0)
    y_of = lambda v: bottom - (v - low) / span * (bottom - top) if high != low else (top + bottom) / 2
    old_w = max(_pt_width(r["old_text"], 9.5, 700) for r in rows) + 3
    new_w = max(_pt_width(r["text"], 10.5, 700) for r in rows) + 5
    name_w = min(58.0, width * 0.3)
    need = max(_pt_width(r["label"], 9.5, 700) for r in rows)
    name_w = max(name_w, min(need + 1.0, width * 0.4))
    focus = next((r for r in rows if r.get("focus")), None)
    tail = min(_pt_width(focus["label"], 9.5, 700) + 3, width * 0.22) if focus else 0.0
    if width - new_w - tail - (name_w + old_w + 3) < 28.0:   # poco recorrido: el nombre queda solo a la izquierda
        tail = 0.0
    x0, x1 = name_w + old_w + 3, width - new_w - tail
    gap = 4.4
    left = charts._spread([y_of(r["old"]) for r in rows], gap, top, bottom)
    right = charts._spread([y_of(r["value"]) for r in rows], gap, top, bottom)
    near = x1 - x0 < max(_pt_width(str(h), 9.5, 700) for h in heads[:2]) + 4       # encabezados hacia fuera si no caben
    body = legend + [_text(x0, legend_h + 4.4, heads[0], 9.5, p["muted"], "end" if near else "middle", 700),
                     _text(x1, legend_h + 4.4, heads[1], 9.5, p["ink"], "start" if near else "middle", 700),
                     _line(x0, legend_h + 7.0, x0, bottom + 2, p["rule"], 0.35),
                     _line(x1, legend_h + 7.0, x1, bottom + 2, p["rule"], 0.35)]
    for r, yl, yr in sorted(zip(rows, left, right), key=lambda item: bool(item[0].get("focus"))):
        mine = r.get("focus")
        colour = t["focus"] if mine else _tone(t, r.get("good"), t["ghost"]) if premium else t["other"]
        if mine and premium:                     # halo alrededor de la serie protagonista
            body.append(_line(x0, y_of(r["old"]), x1, y_of(r["value"]), t["band"], 4.6))
        body.append(_line(x0, y_of(r["old"]), x1, y_of(r["value"]), colour, 1.9 if mine else 0.8 if premium else 0.7))
        for x, y, shown in ((x0, y_of(r["old"]), r["old_text"]), (x1, y_of(r["value"]), r["text"])):
            body.append(_data(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{2.3 if mine else 1.3}" fill="{colour}"/>', shown))
        weight = 700 if mine else 400
        ink = p["ink"] if mine else p["text"]
        body.append(_text(x0 - old_w - 3, yl + 1.3, r["label"], 9.5, ink, "end", weight))
        body.append(_text(x0 - 3, yl + 1.3, r["old_text"], 9.5, p["ink"] if mine else p["muted"], "end", weight))
        body.append(_text(x1 + 3, yr + 1.3, r["text"], 11 if mine else 9.5, ink, "start", 700 if mine else 600))
        if mine and tail and x1 + new_w + 1 + _pt_width(r["label"], 9.5, 700) <= width:   # si no cabe, ya está a la izquierda
            body.append(_text(x1 + new_w + 1, yr + 1.3, r["label"], 9.5, p["accent_ink"] if premium else ink, "start", 700))
    return _svg(width, height, body, label, "slope")


# ------------------------------------------------------------------------------------------------ composición de un total
def share(periods, width, height, p, label="Composición"):
    t, premium = tones(p), _premium(p)
    names = [q["label"] for q in periods[0]["parts"]]
    colours = t["parts"]
    legend_h = 6.4 * len(names) + 2
    room = max(24.0, height - legend_h - 2)
    between = 7.0 if premium else 3.0
    bar_h = min(34.0, (room - (6 + between) * len(periods)) / max(1, len(periods)))
    body, y, edges = [], 0.0, []
    for n, block in enumerate(periods):
        last = n == len(periods) - 1
        total = sum(q["value"] for q in block["parts"]) or 1.0
        body.append(_text(0, y + 4.4, block["period"], 11 if last else 10, p["ink"] if last else p["muted"], "start", 700))
        x, y = 0.0, y + 6
        cuts = [0.0]
        for i, q in enumerate(block["parts"]):
            w = q["value"] / total * width
            body.append(_data(_bar(x, y, max(0.0, w - 0.6), bar_h, colours[i % len(colours)], p), q["share_text"]))
            body.append(_light(x, y, max(0.0, w - 0.6), bar_h, p))
            if w > 17:
                body.append(_text(x + 2.4, y + bar_h / 2 + 1.7, q["share_text"], 12 if last else 10.5,
                                  charts._readable(colours[i % len(colours)], p["ink"]), "start", 700))
            x += w
            cuts.append(x)
        edges.append((cuts, y, y + bar_h))
        y += bar_h + between
    if premium:                         # une los límites de cada parte entre períodos: se ve qué parte ganó o perdió peso
        for (top_cuts, _a, lower), (bottom_cuts, upper, _b) in zip(edges, edges[1:]):
            for a, b in zip(top_cuts[1:-1], bottom_cuts[1:-1]):
                body.append(_line(a, lower, b, upper - 6.2, p["muted"], 0.25, "1 1"))
    y += 2
    for i, name in enumerate(names):
        body.append(_rect(0, y, 3.6, 3.6, colours[i % len(colours)]).replace("/>", ' data-key="1"/>'))
        body.append(_text(5.8, y + 3.1, name, 9.5, p["text"]))
        for j, block in enumerate(periods):
            last = j == len(periods) - 1
            body.append(_text(width - (len(periods) - 1 - j) * 34, y + 3.1, block["parts"][i]["text"],
                              10 if last else 9.5, p["ink"] if last else p["muted"], "end", 700 if last else 400))
        y += 6.4
    return _svg(width, y + 1, body, label, "share")


# ------------------------------------------------------------------------------------------------ dos indicadores por entidad
def scatter(rows, width, height, p, axes, label="Dos indicadores por entidad", refs=None):
    """rows: {label, x, y, x_text, y_text, focus}. `axes`: (título x, título y). `refs`: {x: {value,text}, y: {…}} líneas de
    mediana. Sin línea de tendencia: con estas entidades no se puede afirmar ninguna relación."""
    t = tones(p)
    left, right, top, bottom = 6.0, width - 8.0, 8.0, height - 12.0

    def axis(key, low_px, high_px):
        values = [r[key] for r in rows]
        low, high = min(values), max(values)
        span = (high - low) or max(abs(high), 1.0)
        low, high = low - span * 0.14, high + span * 0.14
        return lambda v: low_px + (v - low) / (high - low) * (high_px - low_px)

    at_x, at_y = axis("x", left + 2, right - 2), axis("y", bottom - 2, top + 2)
    body = [_line(left, bottom, right, bottom, p["ink"], 0.45), _line(left, top, left, bottom, p["ink"], 0.45),
            _text(right, bottom + 5.2, axes[0] + " →", 9, p["ink"], "end", 700),
            _text(left - 1, top - 3.2, "↑ " + axes[1], 9, p["ink"], "start", 700)]
    for key, ref in (refs or {}).items():
        if not ref:
            continue
        if key == "x":
            x = at_x(ref["value"])
            body.append(_line(x, top, x, bottom, p["rule"], 0.35, "1.2 1.2"))
            body.append(_text(x + 1, top + 2.6, f'mediana {ref["text"]}', 8.5, p["muted"]))
        else:
            y = at_y(ref["value"])
            body.append(_line(left, y, right, y, p["rule"], 0.35, "1.2 1.2"))
            body.append(_text(right - 1, y - 1.2, f'mediana {ref["text"]}', 8.5, p["muted"], "end"))
    order = sorted(rows, key=lambda r: bool(r.get("focus")))
    tags = [r for r in order]
    positions = charts._spread([at_y(r["y"]) for r in tags], 7.6, top + 3, bottom - 3)
    for r, ty in zip(tags, positions):
        focus = r.get("focus")
        x, y = at_x(r["x"]), at_y(r["y"])
        colour = t["focus"] if focus else t["other"]
        body.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{3.0 if focus else 2.2}" fill="{colour}" data-t="{esc(r["x_text"])}"'
                    f' data-y="{esc(r["y_text"])}"/>')
        flip = x > (left + right) / 2
        tx = x - 4.2 if flip else x + 4.2
        anchor = "end" if flip else "start"
        if abs(ty - y) > 1.5:
            body.append(_line(x, y, tx + (1 if flip else -1), ty, p["rule"], 0.2))
        body.append(_halo(_text(tx, ty, r["label"], 9.5 if focus else 9, p["ink"] if focus else p["text"], anchor,
                                700 if focus else 400), p["paper"]))
        body.append(_halo(_text(tx, ty + 3.5, f'{r["x_text"]} · {r["y_text"]}', 8.5, p["muted"], anchor), p["paper"]))
    return _svg(width, height, body, label, "scatter")
