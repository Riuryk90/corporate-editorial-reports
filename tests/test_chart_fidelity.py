"""Fidelidad de los gráficos de serie (CER-RELEASE-CLOSURE-01, IA-09): mutaciones del dibujo que no tocan los datos.

Datos ficticios. Cada mutación cambia lo que se ve y el verificador debe señalarla; los gráficos fieles deben pasar."""

import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import chart_check  # noqa: E402
import charts_series  # noqa: E402
import premium  # noqa: E402
import quality  # noqa: E402
import series  # noqa: E402
import txt_intake  # noqa: E402
from test_series import QUARTERS, SALES  # noqa: E402

FIRST = series.position(txt_intake.parse_period("T1 2023"))
AXIS = [(FIRST + i, name) for i, name in enumerate(QUARTERS)]
LONGER = AXIS + [(FIRST + 12, "T1 2026"), (FIRST + 13, "T2 2026")]


def marks(values):
    return [{"x": FIRST + i, "value": float(v), "text": f"{v} MUSD"} for i, v in enumerate(values)]


def draw(lines=None, axis=AXIS, **kw):
    lines = lines or [{"label": "Uno", "focus": True, "points": marks(SALES)}]
    return charts_series.lines(lines, 240, 90, premium.palette(None), axis, **kw)


def problems(svg):
    page = quality.pages_of(f'<section class="page">{svg}</section>')[0]
    return [w for chart in chart_check.charts_of(page) for w in chart_check.geometry(chart)]


def vertices(svg, change, projection=False):
    pattern = r'<polyline points="([^"]+)"' + (r" data-projection" if projection else r" data-series")
    points = re.search(pattern, svg)[1]
    return svg.replace(points, " ".join(change(points.split())))


class Fidelity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        two = [{"label": "Uno", "focus": True, "points": marks(SALES)},
               {"label": "Dos", "focus": False, "points": marks([v + 30 for v in SALES])}]
        holed = marks(SALES)
        del holed[5]
        scenarios = [{"label": name, "points": [{"x": FIRST + 11 + h, "value": 170 + k * h, "text": f"{170 + k * h} MUSD"}
                                                for h in (1, 2)]}
                     for name, k in (("mayor variación", 12), ("variación media", 6), ("menor variación", -3))]
        ticks = [(v, f"{v} MUSD") for v in (100, 120, 140, 160)]
        rows = [{"label": "Ventas", "points": marks(SALES), "change_text": "+70,0 %", "good": True},
                {"label": "Costos", "points": marks([v + 3 for v in SALES]), "change_text": "+68,0 %", "good": False}]
        cls.charts = {"simple": draw(), "two": draw(two), "gap": draw([{"label": "Uno", "focus": True, "points": holed}]),
                      "scenarios": draw(axis=LONGER, projections=scenarios),
                      "highlight": draw(highlight=(FIRST + 5, FIRST + 6, "+7 MUSD")), "scale": draw(ticks=ticks, row=False),
                      "sparks": charts_series.sparks(rows, 240, 90, premium.palette(None), ("T1 2023", "T4 2025"))}

    def caught(self, name, changed, expected):
        self.assertNotEqual(changed, self.charts[name], "la mutación no cambió el dibujo")
        found = problems(changed)
        self.assertTrue(any(expected in w for w in found), found)

    def test_faithful_charts_pass(self):
        for name, svg in self.charts.items():
            self.assertEqual(problems(svg), [], name)

    def test_removed_or_swapped_vertices(self):
        self.caught("simple", vertices(self.charts["simple"], lambda p: p[:2] + p[9:]), "no recorre en orden")
        self.caught("simple", vertices(self.charts["simple"], lambda p: [p[0], p[2], p[1], *p[3:]]), "no recorre en orden")

    def test_transforms_and_hidden_marks(self):
        svg = self.charts["simple"]
        for changed in (svg.replace("<circle ", '<circle transform="translate(0,-9)" ', 1),
                        svg.replace("<polyline", '<g transform="scale(1,0.5)"/><polyline', 1),
                        svg.replace("<circle ", '<circle style="display: none" ', 1)):
            self.caught("simple", changed, "transformaciones u ocultamientos")

    def test_visible_scale_end_and_axis_labels(self):
        self.caught("scale", self.charts["scale"].replace(">120 MUSD</text>", ">9999 MUSD</text>"), "marca de escala")
        self.caught("simple", self.charts["simple"].replace(">170 MUSD</text>", ">107 MUSD</text>"), "extremo de una línea")
        self.caught("simple", self.charts["simple"].replace(">T2 2023</text>", ">T3 2023</text>"), "no nombra el período")

    def test_swapped_legend_and_end_names(self):
        two = self.charts["two"]
        swapped = two.replace(">Uno</text>", ">_</text>", 1).replace(">Dos</text>", ">Uno</text>", 1).replace(">_<", ">Dos<", 1)
        self.caught("two", swapped, "la leyenda llama")
        first, second = list(re.finditer(r">(Uno|Dos)</text>", two))[-2:]
        swapped = (two[:first.start()] + f">{second[1]}</text>" + two[first.end():second.start()] + f">{first[1]}</text>"
                   + two[second.end():])
        self.caught("two", swapped, "su último dato es")

    def test_projection_from_another_point_and_invented_text(self):
        self.caught("scenarios", vertices(self.charts["scenarios"], lambda p: ["10.00,20.00", *p[1:]], projection=True),
                    "no parte del último dato")
        self.caught("simple", self.charts["simple"].replace("</svg>", '<text x="100" y="20">999 MUSD</text></svg>'),
                    "no corresponde a ninguna cifra")
        self.caught("sparks", self.charts["sparks"].replace(">+70,0 %</text>", ">+170,0 %</text>"),
                    "no corresponde a ninguna cifra")

    def test_lines_without_marks_are_not_passed_over(self):
        self.caught("simple", re.sub(r"<circle [^>]*data-t=[^>]*/>", "", self.charts["simple"]), "sin las marcas")


if __name__ == "__main__":
    unittest.main()
