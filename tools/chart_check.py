#!/usr/bin/env python3
"""¿La geometría de cada gráfico dice lo mismo que las cifras escritas junto a ella? (**[EXPERIMENTAL]**, CER-QUALITY-01-R1)

Lee el SVG del informe (sin navegador). Cada marca de datos lleva en `data-t` la cifra que se lee a su lado; se interpreta
esa cifra escrita, no el número interno del motor, y se compara con el largo o la posición dibujados, admitiendo el
redondeo de lo escrito. Un informe anterior a estas marcas queda sin comprobar, no aprobado.
"""

from __future__ import annotations

import re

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
        marks, keys, texts, refs = [], [], [], []
        for node in svg.walk():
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
                                 if "data-y" in node.attrs else {})})
        out.append({"type": svg.attrs.get("data-chart") or "", "attrs": svg.attrs, "marks": marks, "keys": keys,
                    "texts": texts, "refs": refs})
    return out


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


def geometry(chart) -> list:
    """Discrepancias entre lo dibujado y lo escrito. [] si todo corresponde."""
    kind, marks = chart["type"], [m for m in chart["marks"] if m["value"]]
    out = [f"marca sin cifra legible «{m['t']}»" for m in chart["marks"] if not m["value"]]
    if not marks:
        return out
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
