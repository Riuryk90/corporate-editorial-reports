#!/usr/bin/env python3
"""¿La geometría de cada gráfico dice lo mismo que las cifras escritas junto a ella? (**[EXPERIMENTAL]**, CER-QUALITY-01-R1)

Lee el SVG del informe (sin navegador). Cada marca de datos lleva en `data-t` la cifra que se lee a su lado; se interpreta
esa cifra escrita, no el número interno del motor, y se compara con el largo o la posición dibujados, admitiendo el
redondeo de lo escrito. Un informe anterior a estas marcas queda sin comprobar, no aprobado.

Dos controles de código, sin navegador (RA-04): `geometry` (coordenadas declaradas contra cifras escritas, dentro del lienzo)
y `structure`/`css_hides` (el SVG y las hojas de estilo no usan mecanismos conocidos para ocultar o tapar). Ninguno prueba lo
que se ve: eso es el control visual de `layout_probe`, en el navegador.
"""

from __future__ import annotations

import re

import series as series_mod
import txt_intake

_VALUE = re.compile(r"^\s*(\()?\s*([+\u2212-])?\s*(\d{1,3}(?:[.\u00a0\u202f]\d{3})+|\d+)(?:,(\d+))?\s*\)?\s*(.*?)\s*$")
_HORIZONTAL = ("ranked", "diverging", "share")
_VERTICAL = ("columns", "bridge")
_POSITION = ("dumbbell", "slope")          # «scatter» tiene dos ejes y se comprueba aparte
SLACK_MM = 0.15


def parse_value(text: str):
    """(valor, unidad, medio paso del último decimal escrito) o None."""
    found = _VALUE.match(text or "")
    if not found:
        return None
    opened, sign, whole, decimals, unit = found.groups()
    value = float(re.sub(r"\D", "", whole) + ("." + decimals if decimals else ""))
    if opened or sign in ("-", "\u2212"):
        value = -value
    return value, unit.strip("()"), 0.5 * 10 ** -len(decimals or "")


def _number(node, name: str) -> float:
    return float(node.attrs.get(name) or 0)


def charts_of(page) -> list:
    """Gráficos de una página: tipo, atributos, marcas de datos, claves de leyenda y textos."""
    out = []
    for svg in page.walk():
        if svg.tag != "svg" or not svg.has_class("chart"):
            continue
        marks, keys, texts, refs, paths, row, ticks, hl, diffs = [], [], [], [], [], [], [], [], []
        words, lkeys, moved = [], [], []
        for node in svg.walk():
            style = str(node.attrs.get("style") or "").replace(" ", "").lower()
            if (node is not svg and (node.tag in ("svg", "use", "foreignobject") or "transform" in node.attrs)) \
                    or "transform:" in style or "display:none" in style or "visibility:hidden" in style:
                moved.append(node.tag)
            if node.tag == "text":
                words.append({"x": _number(node, "x"), "y": _number(node, "y"), "anchor": node.attrs.get("text-anchor") or "start",
                              "t": "".join(k for k in node.kids if isinstance(k, str)), "attrs": node.attrs})
            if node.tag == "line" and "data-key" in node.attrs:
                lkeys.append({"x2": _number(node, "x2"), "y": _number(node, "y1"), "stroke": node.attrs.get("stroke"),
                              "dashed": bool(node.attrs.get("stroke-dasharray"))})
            if node.tag == "polyline":
                paths.append({"points": [tuple(float(v) for v in pair.split(",")) for pair in
                                         (node.attrs.get("points") or "").split()],
                              "series": node.attrs.get("data-series"), "projection": "data-projection" in node.attrs,
                              "dashed": bool(node.attrs.get("stroke-dasharray")), "stroke": node.attrs.get("stroke")})
            if node.tag == "text" and "data-row" in node.attrs:
                row.append({"x": _number(node, "data-row"),
                            "t": "".join(k for k in node.kids if isinstance(k, str))})
            if node.tag == "line" and "data-tick" in node.attrs:
                ticks.append({"t": node.attrs["data-tick"], "y": _number(node, "y1"),
                              "value": parse_value(node.attrs["data-tick"])})
            if node.tag == "text" and "data-hl" in node.attrs:
                hl.append({"x": _number(node, "data-hl"), "t": "".join(k for k in node.kids if isinstance(k, str))})
            if node.tag == "text" and "data-hl-diff" in node.attrs:
                start, end = node.attrs["data-hl-diff"].split(":")
                diffs.append({"from": float(start), "to": float(end),
                              "value": parse_value("".join(k for k in node.kids if isinstance(k, str)))})
            if node.tag == "line" and "data-ref" in node.attrs:
                refs.append({"t": node.attrs["data-ref"], "x": _number(node, "x1"), "value": parse_value(node.attrs["data-ref"])})
            if node.tag == "text":
                texts.append("".join(k for k in node.kids if isinstance(k, str)))
            if node.tag not in ("rect", "circle"):
                continue
            if "data-key" in node.attrs:
                keys.append(node.attrs.get("fill"))
            elif "data-t" in node.attrs:
                marks.append({"t": node.attrs["data-t"], "fill": node.attrs.get("fill"), "x": _number(node, "x"),
                              "y": _number(node, "y"), "w": _number(node, "width"), "h": _number(node, "height"),
                              "cx": _number(node, "cx"), "cy": _number(node, "cy"), "value": parse_value(node.attrs["data-t"]),
                              **({"y_t": node.attrs["data-y"], "y_value": parse_value(node.attrs["data-y"])}
                                 if "data-y" in node.attrs else {}),
                              **({"time": _number(node, "data-x"), "series": node.attrs.get("data-series"),
                                  "projected": "data-f" in node.attrs, "spark": node.attrs.get("data-spark")}
                                 if "data-x" in node.attrs else {})})
        out.append({"type": svg.attrs.get("data-chart") or "", "attrs": svg.attrs, "marks": marks, "keys": keys,
                    "texts": texts, "refs": refs, "paths": paths, "row": row, "ticks": ticks, "hl": hl, "diffs": diffs,
                    "words": words, "lkeys": lkeys, "moved": moved, "hidden": _structure(svg)})
    return out


# ------------------------------------------------------------------------------------------------ control estructural
_FAINT = 0.35                          # opacidad por debajo de la cual una marca se da por no visible
_SOLID = 0.6                           # opacidad desde la cual una forma tapa lo que hay debajo
_BLANK = ("none", "transparent")
_WHITE = ("#fff", "#ffffff", "white", "rgb(255,255,255)")        # el papel del motor es blanco fijo
_BANNED = ("style", "script", "image", "mask", "clippath", "filter", "animate", "set")


def _share(value, default: float = 1.0) -> float:
    text = str(value if value is not None else "").strip()
    try:
        return float(text[:-1]) / 100 if text.endswith("%") else float(text)
    except ValueError:
        return default


def _declared(attrs) -> dict:
    """Atributos de presentación y, por encima, lo que diga `style`."""
    out = {k: str(v if v is not None else "").strip().lower() for k, v in attrs.items()}
    for item in str(attrs.get("style") or "").split(";"):
        key, sep, value = item.partition(":")
        if sep:
            out[key.strip().lower()] = value.replace("!important", "").strip().lower()
    return out


def _hiding(decl: dict) -> list:
    out = [key for key in ("clip-path", "mask", "mask-image", "-webkit-mask-image", "filter")
           if decl.get(key) not in (None, "", "none")]
    out += [key for key in ("opacity", "fill-opacity", "stroke-opacity") if key in decl and _share(decl[key]) < _FAINT]
    if decl.get("display") == "none" or decl.get("visibility") in ("hidden", "collapse"):
        out.append("display/visibility")
    return out


def _box(node, decl, width: float, height: float):
    """(x0, y0, x1, y1) de un rectángulo, un círculo o una línea, en unidades del lienzo."""
    def at(key, whole):
        text = decl.get(key) or "0"
        return _share(text, 0.0) * (whole if text.endswith("%") else 1.0)
    if node.tag == "rect":
        x, y = at("x", width), at("y", height)
        return x, y, x + at("width", width), y + at("height", height)
    if node.tag == "circle":
        r = at("r", width)
        return at("cx", width) - r, at("cy", height) - r, at("cx", width) + r, at("cy", height) + r
    w = _share(decl.get("stroke-width"), 1.0) / 2
    xs, ys = (at("x1", width), at("x2", width)), (at("y1", height), at("y2", height))
    flat = ys[0] == ys[1]
    return min(xs) - (0 if flat else w), min(ys) - (w if flat else 0), max(xs) + (0 if flat else w), max(ys) + (w if flat else 0)


def _structure(svg) -> list:
    """Mecanismos del propio SVG que impiden ver una marca, una línea o una clave. [] si no hay ninguno conocido."""
    size = str(svg.attrs.get("viewbox") or "").replace(",", " ").split()
    width, height = (_share(size[2], 0.0), _share(size[3], 0.0)) if len(size) == 4 else (0.0, 0.0)
    opacity = {}                                                     # degradado → su mayor opacidad
    for node in svg.walk():
        if node.tag in ("lineargradient", "radialgradient"):
            opacity[node.attrs.get("id")] = max((_share(_declared(k.attrs).get("stop-opacity")) for k in node.walk()
                                                 if k.tag == "stop"), default=0.0)
    out, shown = [], []                                              # shown: (caja, nombre) de las marcas ya pintadas

    def walk(node, above: float):
        decl = _declared(node.attrs)
        if node.tag in _BANNED:
            out.append(f"el gráfico contiene <{node.tag}>, que puede ocultar lo dibujado")
            return
        if node.tag == "defs":
            return
        level = above * _share(decl.get("opacity"))
        data = "data-t" in node.attrs or "data-key" in node.attrs or node.tag == "polyline"
        name = f"la marca «{node.attrs['data-t']}»" if "data-t" in node.attrs else \
            "una clave de la leyenda" if "data-key" in node.attrs else "una línea" if node.tag == "polyline" else \
            f"<{node.tag}>"
        if (data or node.tag in ("svg", "g", "text")) and (_hiding(decl) or level < _FAINT):
            out.append(f"{name}: oculto por {', '.join(_hiding(decl) or ['opacidad heredada'])}")
        if node.tag in ("rect", "circle", "line", "polyline"):
            fill = "none" if node.tag in ("line",) else decl.get("fill", "#000")
            stroke = decl.get("stroke", "none")
            if stroke in _BLANK or _share(decl.get("stroke-width"), 1.0) == 0:
                stroke = "none"
            if data and stroke == "none" and (fill in _BLANK or node.tag == "polyline"):
                out.append(f"{name}: sin relleno ni trazo que se vean")
            elif data and fill.replace(" ", "") in _WHITE and stroke in ("none",) + _WHITE:
                out.append(f"{name}: blanco sobre el papel blanco")
            elif data and fill == "none" and stroke.replace(" ", "") in _WHITE:
                out.append(f"{name}: trazo blanco sobre el papel blanco")
            if "data-t" in node.attrs and "data-key" not in node.attrs:
                own = _box(node, decl, width, height)
                if own[2] - own[0] > 0.05 and own[3] - own[1] > 0.05:
                    shown.append((own, name))
            elif not data and node.tag != "polyline":
                if fill.startswith("url("):
                    ink = opacity.get(fill[fill.find("#") + 1:].strip("\"') "), 0.0)
                else:
                    ink = 0.0 if fill in _BLANK else _share(decl.get("fill-opacity"))
                if node.tag == "line" and stroke != "none" and _share(decl.get("stroke-width"), 1.0) > 5:
                    ink = _share(decl.get("stroke-opacity"))
                if ink * level >= _SOLID:
                    x0, y0, x1, y1 = _box(node, decl, width, height)
                    out.extend(f"una forma pintada después tapa {n}" for b, n in shown
                               if x0 <= b[0] + .05 and y0 <= b[1] + .05 and x1 >= b[2] - .05 and y1 >= b[3] - .05)
        for kid in node.kids:
            if not isinstance(kid, str):
                walk(kid, level)

    walk(svg, 1.0)
    return list(dict.fromkeys(out))


_SUBJECT = re.compile(r"(?:^|[\s>+~])(\*|svg|g|rect|circle|polyline|path|line|text|\.chart|\[data-[\w-]+(?:=[^\]]*)?\])"
                      r"(?:[.#:\[][^\s>+~]*)?$", re.I)


def css_hides(css: str) -> list:
    """Reglas de las hojas de estilo que apuntan a un gráfico (su último selector es un elemento SVG, `.chart`, `[data-…]`
    o `*`) y ocultan lo que alcanzan. Incluye las de impresión, que son las del PDF. No sustituye al control visual."""
    out = []
    text = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        decl = _declared({"style": body})
        for selector in selectors.split(","):
            selector = selector.split(";")[-1].strip()
            found = _SUBJECT.search(selector)
            if not found or selector.startswith("@"):
                continue
            target = found[1].lower()
            why = _hiding(decl)
            if decl.get("fill") in _BLANK and (target in ("rect", "circle") or target.startswith("[data-")):
                why.append("fill:none")
            if decl.get("stroke") in _BLANK and target in ("polyline", "line"):
                why.append("stroke:none")
            if decl.get("transform") not in (None, "", "none"):
                why.append("transform")
            if why:
                out.append(f"la regla «{selector[:40]}» aplica {', '.join(why)} a un gráfico")
    return list(dict.fromkeys(out))


def structure(chart) -> list:
    """Problemas estructurales de un gráfico leído con `charts_of`."""
    return chart.get("hidden") or []


def scale_of(chart) -> float | None:
    """Milímetros por unidad en un gráfico de barras (ajuste por el origen)."""
    horizontal = chart["type"] in _HORIZONTAL
    pairs = [((m["w"] + (0.6 if chart["type"] == "share" else 0.0)) if horizontal else m["h"], abs(m["value"][0]))
             for m in chart["marks"] if m["value"]]
    pairs = [(s, v) for s, v in pairs if s > 0.6 and v]
    total = sum(v * v for _s, v in pairs)
    return sum(s * v for s, v in pairs) / total if total else None


def _linear(points, rising: bool, label: str) -> list:
    """points: (valor escrito, posición, medio paso, texto). La posición debe ser lineal y crecer (o decrecer) con el valor."""
    n = len(points)
    if n < 2:
        return []
    mean_v, mean_p = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    spread = sum((p[0] - mean_v) ** 2 for p in points)
    if not spread:
        return []
    slope = sum((p[0] - mean_v) * (p[1] - mean_p) for p in points) / spread
    out = [f"{label}: las posiciones no siguen el sentido de los valores"] if (slope <= 0 if rising else slope >= 0) else []
    out += [f"«{text}» está fuera de su posición en {label}" for value, position, step, text in points
            if abs(position - (mean_p + slope * (value - mean_v))) > SLACK_MM + abs(slope) * step]
    return out


def _canvas(chart) -> list:
    """El lienzo (`viewBox`) es el tamaño impreso en mm, desde el origen, y las marcas caen dentro. Otro lienzo cambia dónde
    y a qué tamaño se ve cada coordenada aunque las coordenadas sean correctas."""
    box = str(chart["attrs"].get("viewbox") or "").replace(",", " ").split()
    sizes = [re.fullmatch(r"\s*(\d+(?:\.\d+)?)mm\s*", str(chart["attrs"].get(k) or "")) for k in ("width", "height")]
    if not all(sizes) or len(box) != 4:
        return ["el lienzo del gráfico no se puede comprobar: faltan viewBox o tamaño en milímetros"]
    width, height = float(sizes[0][1]), float(sizes[1][1])
    if any(abs(_share(a, -1.0) - b) > SLACK_MM for a, b in zip(box, (0.0, 0.0, width, height))):
        return ["el lienzo (viewBox) no corresponde al tamaño con que se imprime el gráfico"]
    out = []
    for m in chart["marks"]:
        x0, y0, x1, y1 = (m["x"], m["y"], m["x"] + m["w"], m["y"] + m["h"]) if m["w"] or m["h"] else \
            (m["cx"], m["cy"], m["cx"], m["cy"])
        if x0 < -0.5 or y0 < -0.5 or x1 > width + 0.5 or y1 > height + 0.5:
            out.append(f"la marca «{m['t']}» queda fuera del lienzo")
    return out


def geometry(chart) -> list:
    """Discrepancias entre lo dibujado y lo escrito. [] si todo corresponde."""
    kind, marks = chart["type"], [m for m in chart["marks"] if m["value"]]
    out = [f"marca sin cifra legible «{m['t']}»" for m in chart["marks"] if not m["value"]]
    out += _canvas(chart) if chart["marks"] else []
    if chart.get("moved"):                  # el motor no desplaza ni oculta marcas: una transformación no se puede comprobar
        out.append(f"el gráfico contiene transformaciones u ocultamientos no admitidos ({', '.join(sorted(set(chart['moved'])))})")
    if not marks:
        return out + (["hay líneas sin las marcas que las justifican"] if kind in ("series", "sparks") and chart.get("paths")
                      else [])
    if kind in ("series", "sparks"):
        return out + _time_chart(chart, marks)
    if kind == "scatter":
        out += _linear([(m["value"][0], m["cx"], m["value"][2], m["t"]) for m in marks], True, "el eje horizontal")
        out += _linear([(m["y_value"][0], m["cy"], m["y_value"][2], m["y_t"]) for m in marks if m.get("y_value")],
                       False, "el eje vertical")
        written = " ".join(chart["texts"])
        return out + [f"la cifra «{t}» de un punto no está escrita en el gráfico" for m in marks
                      for t in (m["t"], m.get("y_t")) if t and t not in written]
    if chart.get("refs"):
        k, zero = scale_of(chart), float(chart["attrs"].get("data-zero") or 0)
        for ref in chart["refs"]:
            if k and ref["value"] and abs(ref["x"] - (zero + k * ref["value"][0])) > SLACK_MM + 0.3 + k * ref["value"][2]:
                out.append(f"la referencia «{ref['t']}» no está en su posición")
    if kind in _HORIZONTAL + _VERTICAL:
        k = scale_of(chart)
        if k is None:
            return out
        for m in marks:
            value, _unit, step = m["value"]
            size = m["w"] + (0.6 if kind == "share" else 0.0) if kind in _HORIZONTAL else m["h"]
            if size <= 0.6:
                continue
            if abs(size - k * abs(value)) > SLACK_MM + k * step:
                out.append(f"«{m['t']}» mide {size:.1f} mm y le corresponden {k * abs(value):.1f}")
        zero = chart["attrs"].get("data-zero")
        if zero and kind in ("ranked", "diverging"):
            zero = float(zero)
            for m in marks:
                base = m["x"] + m["w"] if m["value"][0] < 0 else m["x"]
                if abs(base - zero) > SLACK_MM and m["w"] > 0:
                    out.append(f"«{m['t']}» no parte del cero o está del lado contrario a su signo")
        if kind == "columns":
            ups = {round(m["y"] + m["h"], 1) for m in marks if m["value"][0] > 0}
            if ups and max(ups) - min(ups) > SLACK_MM * 2:
                out.append("las columnas no comparten base")
        if kind == "bridge" and len(marks) == len(chart["marks"]) and len(marks) > 2:
            out += _broken_bridge(marks)
    elif kind in _POSITION:
        axis = "cx" if kind == "dumbbell" else "cy"
        points = [(m["value"][0], m[axis], m) for m in marks]
        n = len(points)
        mean_v, mean_p = sum(v for v, _p, _m in points) / n, sum(p for _v, p, _m in points) / n
        spread = sum((v - mean_v) ** 2 for v, _p, _m in points)
        slope = sum((v - mean_v) * (p - mean_p) for v, p, _m in points) / spread if spread else 0.0
        if spread and (slope <= 0 if kind == "dumbbell" else slope >= 0):
            out.append("las posiciones no crecen en el sentido de los valores")
        for value, position, m in points:
            if abs(position - (mean_p + slope * (value - mean_v))) > SLACK_MM + abs(slope) * m["value"][2]:
                out.append(f"«{m['t']}» está fuera de su posición en la escala")
    for m in marks:
        if (kind != "share" or m["w"] > 17) and m["t"] not in chart["texts"]:
            out.append(f"la cifra «{m['t']}» de una marca no está escrita en el gráfico")
    return out


def _near(point, mark) -> bool:
    return abs(mark["cx"] - point[0]) <= SLACK_MM and abs(mark["cy"] - point[1]) <= SLACK_MM


def _sequences(chart, marks) -> list:
    """Cada línea recorre, en orden y sin saltarse ninguno, los puntos de un tramo de períodos contiguos; cada proyección
    parte del último observado y sigue período a período."""
    owner = (lambda m: m.get("spark")) if chart["type"] == "sparks" else (lambda m: m.get("series"))
    observed = [m for m in marks if not m.get("projected")]
    runs = []
    for name in dict.fromkeys(owner(m) for m in observed):
        own = sorted((m for m in observed if owner(m) == name), key=lambda m: m["time"])
        run = [own[0]]
        for mark in own[1:]:
            if mark["time"] - run[-1]["time"] > 1:
                runs.append((name, run))
                run = []
            run.append(mark)
        runs.append((name, run))
    out, free = [], [p for p in chart.get("paths") or [] if not p["projection"]]
    for name, run in runs:
        if len(run) < 2:
            continue
        hit = next((p for p in free if p["series"] == name and len(p["points"]) == len(run)
                    and all(map(_near, p["points"], run))), None)
        if hit is None:
            out.append(f"la línea de «{name}» no recorre en orden sus {len(run)} puntos")
        else:
            free.remove(hit)
    if free:
        out.append("hay líneas que no corresponden a ningún tramo de puntos")
    last = {}
    for m in observed:
        if owner(m) not in last or m["time"] > last[owner(m)]["time"]:
            last[owner(m)] = m
    pending = [m for m in marks if m.get("projected")]
    reached = []
    for path in (p for p in chart.get("paths") or [] if p["projection"]):
        start = next((m for m in last.values() if _near(path["points"][0], m)), None) if path["points"] else None
        if start is None:
            out.append("una proyección no parte del último dato observado")
            continue
        for h, point in enumerate(path["points"][1:], 1):
            hit = next((m for m in pending if m["time"] == start["time"] + h and _near(point, m)), None)
            if hit is None:
                out.append("una proyección no sigue sus puntos período a período")
                break
            reached.append(hit)
    if any(m not in reached for m in pending):
        out.append("hay puntos proyectados que ninguna línea recorre")
    return out


_SHORT_MONTHS = [m[:3].casefold() for m in txt_intake._MONTHS]


def _position_of(label: str):
    """Posición temporal que nombra un rótulo de eje, o None."""
    found = txt_intake.parse_period(label)
    if found:
        return series_mod.position(found)
    short = re.fullmatch(r"([a-záéíóú]{3}) (\d\d)", label.strip().casefold())
    if short and short[1] in _SHORT_MONTHS:
        return (2000 + int(short[2])) * 12 + _SHORT_MONTHS.index(short[1])
    return None


def _written(chart, marks) -> list:
    """Lo que se lee: rótulos del eje, escala, leyenda y cifras de los extremos, contra lo que hay dibujado."""
    out, words, offsets = [], chart.get("words") or [], set()
    for word in words:
        if "data-axis" in word["attrs"]:
            x, named = float(word["attrs"]["data-axis"]), _position_of(word["t"])
            if named is not None:
                offsets.add(named - x)
            if named is None or (x >= 1900 and named != x) or len(offsets) > 1:    # el motor sitúa en la posición real
                out.append(f"el rótulo «{word['t']}» no nombra el período que ocupa ese lugar del eje")
            elif any(m.get("time") == x and abs(m["cx"] - word["x"]) > SLACK_MM for m in marks):
                out.append(f"el rótulo «{word['t']}» no está bajo sus puntos")
    for tick in chart.get("ticks") or []:
        if not any(w["anchor"] == "end" and abs(w["y"] - tick["y"] - 1.0) <= 0.3 and w["t"] == tick["t"] for w in words):
            out.append(f"la marca de escala «{tick['t']}» no está escrita junto a su línea")
    shown = {w["t"] for w in words}
    owner = (lambda m: m.get("spark")) if chart["type"] == "sparks" else (lambda m: m.get("series"))
    ends = {}
    for m in sorted((m for m in marks if not m.get("projected")), key=lambda m: m["time"]):
        ends.setdefault(owner(m), [m, m])[1] = m
    for name, (first, final) in ends.items():
        for mark in ([first, final] if chart["type"] == "sparks" else [final]):
            if mark["t"] not in shown:
                out.append(f"la cifra «{mark['t']}» del extremo de una línea no está escrita")
    colours = {p["stroke"]: p["series"] for p in chart.get("paths") or [] if p["series"] is not None and not p["projection"]}
    for key in chart.get("lkeys") or []:
        if key["dashed"] or key["stroke"] not in colours:
            continue
        label = next((w["t"] for w in words if abs(w["x"] - key["x2"] - 1.4) <= 0.3 and abs(w["y"] - key["y"] - 1.0) <= 0.3), None)
        if label != colours[key["stroke"]]:
            out.append(f"la leyenda llama «{label}» a la línea de «{colours[key['stroke']]}»")
    if chart["type"] == "series":
        for word in words:                        # cifra y nombre junto al final de cada línea deben ser de la misma
            if word["anchor"] == "start" and word["t"] in ends:
                above = [w for w in words if abs(w["x"] - word["x"]) <= 0.3 and 0 < word["y"] - w["y"] <= 4.0
                         and parse_value(w["t"])]
                if above and above[0]["t"] != ends[word["t"]][1]["t"]:
                    out.append(f"junto a «{word['t']}» se escribe «{above[0]['t']}» y su último dato es "
                               f"«{ends[word['t']][1]['t']}»")
    allowed = {m["t"] for m in marks} | {t["t"] for t in chart.get("ticks") or []} | {r["t"] for r in chart.get("refs") or []}
    changes = _changes(chart, marks) if chart["type"] == "sparks" else set()
    for word in words:
        value = parse_value(word["t"])
        if value and value[1] and word["t"] not in allowed and "data-hl-diff" not in word["attrs"] \
                and "data-axis" not in word["attrs"] and word["t"] not in changes:
            out.append(f"el texto «{word['t']}» no corresponde a ninguna cifra dibujada")
    return out


def _changes(chart, marks) -> set:
    """Textos de la columna de variación que sí se deducen de los extremos de alguna mini serie."""
    ends = {}
    for m in sorted(marks, key=lambda m: m["time"]):
        ends.setdefault(m.get("spark"), [m, m])[1] = m
    good = set()
    for word in chart.get("words") or []:
        value = parse_value(word["t"])
        if not value or word["anchor"] != "end":
            continue
        for first, final in ends.values():
            a, b = first["value"][0], final["value"][0]
            slack = first["value"][2] + final["value"][2]
            expected = [(b - a, slack)]
            if a:
                expected.append(((b - a) / abs(a) * 100, 100 * slack / abs(a) * (1 + abs(b / a))))
            if any(abs(value[0] - e) <= s + value[2] + 1e-9 for e, s in expected):
                good.add(word["t"])
    return good


def _time_chart(chart, marks) -> list:
    """Líneas en el tiempo: el eje horizontal es lineal en el tiempo, el vertical en la cifra, las líneas pasan por sus
    puntos, lo proyectado se distingue (discontinuo) y la fila de cifras coincide con sus marcas."""
    out = []
    groups = {}
    for m in marks:
        groups.setdefault(m.get("spark"), []).append(m)
    out += _sequences(chart, marks) + _written(chart, marks)
    for name, group in groups.items():
        label = "la mini serie" if chart["type"] == "sparks" else "la escala"
        out += _linear([(m["time"], m["cx"], 0.0, m["t"]) for m in group], True, "el eje del tiempo")
        rules = [(t["value"][0], t["y"], t["value"][2], t["t"]) for t in chart.get("ticks") or []]
        out += _linear([(m["value"][0], m["cy"], m["value"][2], m["t"]) for m in group] + rules, False, label)
    for path in chart.get("paths") or []:
        if path["projection"] != path["dashed"]:
            out.append("una línea proyectada sin trazo discontinuo, o una observada con él")
        own = [m for m in marks if (m.get("projected") if path["projection"] else not m.get("projected"))
               and (path["series"] is None or m.get("series") == path["series"] or m.get("spark") == path["series"])]
        vertices = path["points"][1:] if path["projection"] else path["points"]
        if any(not any(abs(m["cx"] - x) <= SLACK_MM and abs(m["cy"] - y) <= SLACK_MM for m in own) for x, y in vertices):
            out.append("una línea no pasa por sus puntos")
    by_time = {m["time"]: m for m in marks if not m.get("projected") and m.get("fill") and m.get("series") is not None}
    focus = [m for m in marks if not m.get("projected")]
    for cell in chart.get("row") or []:
        if not any(m["time"] == cell["x"] and m["t"].startswith(cell["t"]) for m in focus):
            out.append(f"la cifra «{cell['t']}» de la fila no corresponde a ningún punto de ese período")
    observed = {m["time"]: m for m in focus}
    for cell in chart.get("hl") or []:
        if not any(m["time"] == cell["x"] and m["t"] == cell["t"] for m in focus):
            out.append(f"la cifra destacada «{cell['t']}» no corresponde al punto de ese período")
    for diff in chart.get("diffs") or []:
        same = [m for m in focus if m.get("series") is not None and any(c["x"] == m["time"] and c["t"] == m["t"]
                                                                       for c in chart.get("hl") or [])]
        ends = {m["time"]: m["value"] for m in same}
        if diff["from"] not in ends or diff["to"] not in ends or diff["value"] is None:
            out.append("la diferencia destacada no tiene sus dos cifras")
            continue
        a, b = ends[diff["from"]], ends[diff["to"]]
        if abs((b[0] - a[0]) - diff["value"][0]) > a[2] + b[2] + diff["value"][2]:
            out.append("la diferencia destacada no es la resta de sus dos cifras")
    return out


def _broken_bridge(marks) -> list:
    """En un puente cada tramo parte del nivel donde quedó el anterior, sube o baja según su signo y llega al total."""
    first = marks[0]
    level = first["y"] if first["value"][0] >= 0 else first["y"] + first["h"]
    out = []
    for m in marks[1:-1]:
        up = m["value"][0] >= 0
        start = m["y"] + m["h"] if up else m["y"]
        if abs(start - level) > 0.6 + SLACK_MM:           # 0,6 mm es el largo mínimo con que se dibuja un tramo ínfimo
            out.append(f"«{m['t']}» no parte de donde acaba el tramo anterior")
        level = m["y"] if up else m["y"] + m["h"]
    last = marks[-1]
    end = last["y"] if last["value"][0] >= 0 else last["y"] + last["h"]
    if abs(end - level) > 0.6 * (len(marks) - 2) + SLACK_MM:
        out.append("los tramos no llegan al total final")
    return out


def legend(chart) -> list:
    """Colores usados en marcas de datos que la leyenda del propio gráfico no explica."""
    if not chart["keys"]:
        return []
    return sorted({f"color {m['fill']} sin clave" for m in chart["marks"] if m["fill"] not in chart["keys"]})


def parity(charts: list, page_text: str) -> list:
    """Gráficos del mismo tipo en una página: misma disposición y, con la misma unidad, misma escala o aviso."""
    out = []
    for kind in ("ranked", "dumbbell"):
        group = [c for c in charts if c["type"] == kind]
        if len(group) < 2:
            continue
        modes = {c["attrs"].get("data-mode", "") for c in group}
        steps = [float(c["attrs"].get("data-step") or 0) for c in group]
        if len(modes) > 1:
            out.append(f"gráficos «{kind}» vecinos con el nombre en sitios distintos")
        if max(steps) - min(steps) > 0.5:
            out.append(f"gráficos «{kind}» vecinos con filas de distinta altura")
    bars = [c for c in charts if c["type"] in _HORIZONTAL[:2] + _VERTICAL[:1]]
    by_unit = {}
    for chart in bars:
        units = {m["value"][1] for m in chart["marks"] if m["value"]}
        k = scale_of(chart)
        if len(units) == 1 and k:
            by_unit.setdefault((chart["type"], units.pop()), []).append(k)
    for (kind, unit), scales in by_unit.items():
        if len(scales) > 1 and max(scales) / min(scales) > 1.02 and "con su escala" not in page_text:
            out.append(f"gráficos «{kind}» en {unit or 'la misma unidad'} con escalas distintas y sin aviso")
    return out
