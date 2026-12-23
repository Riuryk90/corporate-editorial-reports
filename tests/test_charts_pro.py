"""Lenguaje gráfico nuevo (editorial y premium): la geometría sigue diciendo lo mismo que las cifras escritas."""

import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))

import chart_check  # noqa: E402
import charts  # noqa: E402
import charts_pro  # noqa: E402
import premium  # noqa: E402
import quality  # noqa: E402

STYLES = ("editorial", "premium")
HEADS = ("2025", "2026", "Cambio")


def palette(style):
    return dict(premium.palette(None), style=style)


def drawn(svg):
    return chart_check.charts_of(quality.pages_of(
        f'<!DOCTYPE html><html><body><section class="page">{svg}</section></body></html>')[0])[0]


def row(label, value, old, focus=False, good=None, unit="MUSD"):
    text = lambda v: f"{v:,.1f}".replace(",", "@").replace(".", ",").replace("@", ".").replace("-", "\u2212") + f" {unit}"
    return {"label": label, "value": float(value), "old": float(old), "text": text(value), "old_text": text(old),
            "change": ("+" if value >= old else "") + text(value - old), "focus": focus, "good": good}


# Ceros, negativos, etiquetas largas y diferencias de magnitud en el mismo juego.
ROWS = [row("Entidad propia", 1240.5, 980.0, True, True),
        row("Cooperativa de Ahorro y Crédito del Valle Central Limitada", 860.0, 1010.0, good=False),
        row("Sin actividad", 0.0, 35.0), row("Con pérdida", -120.0, 40.0, good=False), row("Otra", 310.0, 300.0, good=True)]
MOVES = [{"label": r["label"], "value": r["value"] - r["old"], "text": r["change"], "good": r["good"]} for r in ROWS]
POINTS = [{"period": "2025", "value": 120.0, "text": "120,0 MUSD"}, {"period": "2026", "value": 156.0, "text": "156,0 MUSD"}]
NEGATIVE = [{"period": "2025", "value": 40.0, "text": "40,0 MUSD"}, {"period": "2026", "value": -25.0, "text": "\u221225,0 MUSD"}]
BRIDGE = ({"label": "Total 2025", "value": 500.0, "text": "500,0 MUSD"},
          [{"label": "Margen", "value": 90.0, "text": "+90,0 MUSD", "good": True},
           {"label": "Gastos", "value": -140.0, "text": "\u2212140,0 MUSD", "good": False}],
          {"label": "Total 2026", "value": 450.0, "text": "450,0 MUSD"})
PARTS = [{"period": y, "parts": [{"label": "Uno", "value": a, "text": f"{a} MUSD", "share_text": f"{a},0 %"},
                                 {"label": "Dos", "value": 100 - a, "text": f"{100 - a} MUSD", "share_text": f"{100 - a},0 %"}]}
         for y, a in (("2025", 30), ("2026", 55))]
SCATTER = [{"label": n, "x": x, "y": y, "x_text": f"{x:.0f} MUSD", "y_text": f"{y:.0f} %", "focus": n == "A"}
           for n, x, y in (("A", 100.0, 40.0), ("B", 220.0, 55.0), ("C", 340.0, 35.0), ("D", 460.0, 62.0))]


def every(style):
    p = palette(style)
    ref = {"value": 310.0, "label": "Mediana", "text": "310,0 MUSD"}
    change = {"text": "+36,0 MUSD (+30,0 %)", "good": True}
    return [charts.ranked(ROWS, 200, 110, p, HEADS, ref=ref), charts.dumbbell(ROWS, 250, 100, p, HEADS),
            charts.columns(POINTS, 90, 80, p, change=change), charts.columns(NEGATIVE, 90, 80, p),
            charts.diverging(MOVES, 180, 80, p, highlight=-1), charts.bridge(*BRIDGE, 170, 95, p),
            charts.slope(ROWS, 180, 100, p, HEADS), charts.share(PARTS, 160, 80, p),
            charts_pro.scatter(SCATTER, 170, 110, p, ("Ingresos", "Margen"),
                               refs={"x": {"value": 280.0, "text": "280 MUSD"}, "y": {"value": 47.5, "text": "48 %"}})]


class Geometry(unittest.TestCase):
    def test_every_form_in_both_styles_matches_its_figures(self):
        for style in STYLES:
            for svg in every(style):
                chart = drawn(svg)
                with self.subTest(style=style, chart=chart["type"]):
                    self.assertTrue(chart["marks"])
                    self.assertEqual(chart_check.geometry(chart), [])
                    self.assertEqual(chart_check.legend(chart), [])
                    self.assertNotIn("nan", svg)

    def test_classic_is_the_default_and_ignores_the_new_style_code(self):
        p = premium.palette(None)
        self.assertEqual(p["style"], "classic")
        bare = {k: v for k, v in p.items() if k != "style"}
        self.assertEqual(charts.ranked(ROWS, 200, 110, p, HEADS), charts.ranked(ROWS, 200, 110, bare, HEADS))
        self.assertNotEqual(charts.ranked(ROWS, 200, 110, p, HEADS), charts.ranked(ROWS, 200, 110, palette("premium"), HEADS))

    def test_green_and_red_only_with_a_declared_direction(self):
        neutral = [dict(r, good=None) for r in ROWS]
        for style in STYLES:
            p = palette(style)
            for svg in (charts.ranked(neutral, 200, 110, p, HEADS), charts.dumbbell(neutral, 250, 100, p, HEADS),
                        charts.diverging([dict(m, good=None) for m in MOVES], 180, 80, p)):
                self.assertNotIn(charts_pro.GOOD, svg)
                self.assertNotIn(charts_pro.BAD, svg)

    def test_a_tampered_bar_and_reference_are_caught(self):
        ref = {"value": 310.0, "label": "Mediana", "text": "310,0 MUSD"}
        svg = charts.ranked(ROWS, 200, 110, palette("premium"), HEADS, ref=ref)
        chart = drawn(svg)
        self.assertEqual(len(chart["refs"]), 1)
        mark = chart["marks"][0]
        self.assertTrue(chart_check.geometry(drawn(svg.replace(f'width="{mark["w"]:.2f}"', f'width="{mark["w"] * 1.4:.2f}"'))))
        moved = svg.replace(f'x1="{chart["refs"][0]["x"]:.2f}"', f'x1="{chart["refs"][0]["x"] + 6:.2f}"')
        self.assertTrue(chart_check.geometry(drawn(moved)))

    def test_a_displaced_scatter_point_is_caught(self):
        svg = every("premium")[-1]
        mark = drawn(svg)["marks"][0]
        for axis in ("cx", "cy"):
            moved = svg.replace(f'{axis}="{mark[axis]:.2f}"', f'{axis}="{mark[axis] + 12:.2f}"', 1)
            self.assertTrue(chart_check.geometry(drawn(moved)), axis)

    def test_coloured_slopes_explain_their_colours(self):
        svg = charts.slope(ROWS, 180, 100, palette("premium"), HEADS)
        self.assertIn("Cambio favorable", svg)
        self.assertIn("Cambio desfavorable", svg)
        neutral = charts.slope([dict(r, good=None) for r in ROWS], 180, 100, palette("premium"), HEADS)
        self.assertNotIn("favorable", neutral)
        self.assertNotIn(charts_pro.GOOD, neutral)

    def test_long_figures_move_the_name_up_so_bars_keep_their_length(self):
        for unit in ("solicitudes", "solicitudes atendidas"):
            rows = [row(n, v, o, f, unit=unit) for n, v, o, f in
                    (("Centro Norte", 13050, 12400, False), ("Centro Sur", 8820, 7100, True),
                     ("Centro Andino", 9940, 9800, False))]
            with self.subTest(unit=unit):
                chart = drawn(charts.ranked(rows, 130, 110, palette("premium"), HEADS))
                self.assertEqual(chart_check.geometry(chart), [])
                self.assertGreater(max(m["w"] for m in chart["marks"]), 130 * 0.2)

    def test_tall_rows_keep_the_name_next_to_its_dots(self):
        rows = [row("Centro Norte", 94.1, 93.8, unit="%"), row("Centro Sur", 89.6, 91.2, True, False, unit="%")]
        for style in STYLES:
            svg = charts.dumbbell(rows, 130, 110, palette(style), HEADS, stacked=True)
            for r in rows:
                name_y = float(re.search(rf'<text x="[\d.]+" y="([\d.]+)"[^>]*>{r["label"]}</text>', svg)[1])
                dots = [float(y) for y in re.findall(r'<circle cx="[\d.]+" cy="([\d.]+)"', svg)]
                self.assertLessEqual(min(y - name_y for y in dots if y > name_y), 8.0, (style, r["label"]))

    def test_the_median_line_never_crosses_a_written_figure(self):
        rows = [row(f"Banco {i}", v, v - 1.5, i == 2, unit="%") for i, v in enumerate((46.3, 51.4, 53.7, 60.0, 30.0), 1)]
        ref = {"value": 53.7, "label": "Mediana", "text": "53,7 %"}
        for style in STYLES:
            svg = charts.ranked(rows, 130, 120, palette(style), HEADS, ref=ref)
            lines = [tuple(map(float, m)) for m in re.findall(r'<line x1="([\d.]+)" y1="([\d.]+)" x2="\1" y2="([\d.]+)"', svg)]
            texts = re.findall(r'<text x="([\d.]+)" y="([\d.]+)" font-size="([\d.]+)"[^>]*text-anchor="start"[^>]*>([^<]*)</text>', svg)
            for x, y1, y2 in lines:
                for tx, ty, size, word in texts:
                    if "%" not in word or word.startswith("Mediana"):
                        continue
                    left, right = float(tx), float(tx) + charts_pro._pt_width(word, float(size) / charts.PT, 700) * 1.1
                    crosses = left < x < right and min(y1, y2) < float(ty) - 0.3 and max(y1, y2) > float(ty) - float(size) * 0.6
                    self.assertFalse(crosses, (style, word, x, y1, y2))

    def test_the_median_line_clears_both_figures_of_a_row_at_any_width(self):
        data = ((1421, 1390), (902, 905), (884, 812), (476, 402), (255, 251))
        rows = [row(f"Banco Ficticio {i}", v, o, i == 3, unit="miles") for i, (v, o) in enumerate(data, 1)]
        ref = {"value": 884.0, "label": "Mediana", "text": "884,0 miles"}
        for width in range(80, 141, 2):
            svg = charts.ranked(rows, width, 110, palette("premium"), HEADS, ref=ref)
            lines = [tuple(map(float, m)) for m in re.findall(r'<line x1="([\d.]+)" y1="([\d.]+)" x2="\1" y2="([\d.]+)"', svg)]
            texts = re.findall(r'<text x="([\d.]+)" y="([\d.]+)" font-size="([\d.]+)"[^>]*text-anchor="start"[^>]*>([^<]*)</text>', svg)
            for x, y1, y2 in lines:
                for tx, ty, size, word in texts:
                    if not word.endswith("miles") or word.startswith("Mediana"):
                        continue
                    right = float(tx) + charts_pro._pt_width(word, float(size) / charts.PT, 700) * 1.1
                    crosses = float(tx) < x < right and min(y1, y2) < float(ty) - 0.3 and max(y1, y2) > float(ty) - float(size) * 0.6
                    self.assertFalse(crosses, (width, word, x, y1, y2))

    def test_no_text_is_cut_off_at_the_left_edge(self):
        for style in STYLES:
            for svg in every(style):
                self.assertNotRegex(svg, r'<text x="-\d')


if __name__ == "__main__":
    unittest.main()
