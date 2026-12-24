"""Inspección editorial, cocientes entre indicadores y correcciones de CER-QUALITY-01. Datos ficticios."""

import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import chart_check  # noqa: E402
import charts  # noqa: E402
import claims  # noqa: E402
import layout_probe  # noqa: E402
import pdf_build  # noqa: E402
import quality  # noqa: E402
import quality_diff  # noqa: E402
from test_claims import one, run  # noqa: E402

PALETTE = {"paper": "#ffffff", "ink": "#07111f", "text": "#1c2430", "muted": "#5c6675", "rule": "#20406a",
           "soft": "#dde2ea", "wash": "#f4f1e8", "focus": "#a8842c", "other": "#9ab0c0",
           "parts": ["#10334f", "#7e9db0", "#b4c6d3", "#d5dee6"]}


def page(body, kind="question", foot="Fuente."):
    return (f'<section class="page plan" data-kind="{kind}"><div class="content"><div class="cbody">{body}</div>'
            f'<div class="foot"><span>{foot}</span></div></div></section>')


def found(body, **kwargs):
    checks = quality.static_checks(quality.pages_of(page(body, **kwargs)))
    return {c["id"]: c for c in checks}


class Ratios(unittest.TestCase):
    def test_count_per_count_is_computed_for_both_periods(self):
        item = one({"id": "A1", "op": "ratio", "indicator": "I06", "per": "I05"})
        self.assertEqual(item["status"], "verified")
        self.assertIn("por unidad de sucursales: de 2,25 a 2,50", item["text"])
        self.assertEqual(len(item["data"]), 4)
        self.assertNotIn("no atribuye", item["text"])

    def test_money_per_unit_warns_that_it_is_only_a_quotient(self):
        item = one({"id": "A1", "op": "ratio", "indicator": "I03", "per": "I05", "expect": "up"})
        self.assertEqual(item["status"], "verified")
        self.assertIn("MUSD", item["text"])
        self.assertIn("no atribuye ese monto a cada unidad", item["text"])

    def test_money_over_money_is_a_share_in_points(self):
        item = one({"id": "A1", "op": "ratio", "indicator": "I02", "per": "I03"})
        self.assertIn("como proporción de ingresos, sin cambio: 16,7", item["text"])

    def test_percentages_are_not_divided(self):
        item = one({"id": "A1", "op": "ratio", "indicator": "I04", "per": "I05"})
        self.assertEqual(item["status"], "insufficient")

    def test_wrong_expectation_blocks_the_report(self):
        result = run({"id": "A1", "op": "ratio", "indicator": "I06", "per": "I05", "expect": "down"})
        self.assertEqual(result["claims"][0]["status"], "refuted")
        self.assertIsNone(result["html"])

    def test_quotient_reads_in_singular_only_when_it_is_safe(self):
        self.assertEqual(claims.one_of("cajeros automáticos"), "cajero automático")
        self.assertIsNone(claims.one_of("camiones"))
        self.assertIsNone(claims.one_of("centros de datos"))
        self.assertEqual(claims.one_of("camiones", "camión"), "camión")
        self.assertEqual(claims.one_of("centros de datos", "centro de datos"), "centro de datos")
        for wrong in ("cliente atendido", "cajero", "cajeros automáticos nuevos"):
            with self.assertRaises(claims.SpecError):
                claims.one_of("cajeros automáticos", wrong)
        item = one({"id": "A1", "op": "ratio", "indicator": "I05", "per": "I06"})
        self.assertNotIn("unidad de", item["text"])

    def test_a_tiny_quotient_is_read_per_thousand_not_as_zero(self):
        import test_claims
        files = [(f"{year}.txt", (f"Período: {year}\nEntidad: Empresa Demo\nIndicador | Unidad | Valor | Mejor\n"
                                  f"Ingresos | MUSD | {money} | mayor\nKilómetros recorridos | km | {km} |\n").encode())
                 for year, money, km in ((2025, "6,42", "2.140.000"), (2026, "7,38", "2.455.000"))]
        with mock.patch.object(test_claims, "DATA", files):
            doc = {"version": "0.2", "claims": [{"id": "A1", "op": "ratio", "indicator": "I01", "per": "I02"}],
                   "summary": {"headline": "{A1}", "basis": [], "statements": []},
                   "pages": [{"question": "¿Cuánto cuesta cada kilómetro?", "headline": "{A1}", "composition": "stack",
                              "exhibits": [{"chart": "table", "indicators": ["I01", "I02"]}], "statements": []}]}
            from test_planned import build
            text = build(doc, files=files)["claims"][0]["text"]
        self.assertIn("por cada millón de kilómetros recorridos: de 3,00\u202fMUSD a 3,01\u202fMUSD", text)

    def test_quotient_of_a_measure_keeps_its_unit(self):
        import claims
        for unit in ("t", "m3", "tco2e", "litros", "mwh", "km", "horas"):
            self.assertTrue(claims._MEASURE.fullmatch(unit), unit)
        for unit in ("equipos", "clientes", "envíos", "miles", "personas"):
            self.assertFalse(claims._MEASURE.fullmatch(unit), unit)

    def test_one_is_written_in_singular_and_long_names_get_room(self):
        import charts
        import claims
        self.assertEqual(claims._agree("queda 1\u00a0incidentes por encima; 11 incidentes; 0,1 puntos; 1\u00a0miles"),
                         "queda 1\u00a0incidente por encima; 11 incidentes; 0,1 puntos; 1\u00a0miles")
        rows = [{"label": "Hostales Ficticios Puerto Claro", "focus": True}]
        self.assertGreater(charts._name_width(rows, 35.0, 130.0), 40.0)
        self.assertEqual(charts._name_width([{"label": "Banco Uno"}], 35.0, 130.0), 35.0)

    def test_quotient_says_what_arithmetic_cannot_know(self):
        stock = one({"id": "A1", "op": "ratio", "indicator": "I06", "per": "I05"})
        self.assertIn("saldo de cierre o un promedio", " ".join(stock["caveats"]))
        self.assertIn("no declarados", stock["caveats"][0])

    def test_unchanged_denominator_is_flagged(self):
        item = one({"id": "A1", "op": "ratio", "indicator": "I05", "per": "I06"})      # los cajeros no cambian
        self.assertIn("solo repite la del numerador", item["caveats"][-1])
        shown = quality.derived_checks([item])[0]
        self.assertEqual((shown["result"], "A1" in shown["detail"]), ("REVIEW", True))
        self.assertEqual(quality.technical_score([shown])["coverage_pct"], 0)

    def test_same_indicator_is_a_spec_error(self):
        result = run({"id": "A1", "op": "ratio", "indicator": "I05", "per": "I05"})
        self.assertIsNone(result["html"])

    def test_candidates_only_offer_compatible_units(self):
        table = {name: {"E": {"new": {"unit": unit}}} for name, unit in
                 (("Ingresos totales", "MUSD"), ("Costos", "MUSD"), ("Clientes", "miles"), ("Mora", "%"))}
        codes = {f"I{n}": name for n, name in enumerate(table, 1)}
        pairs = {(c["indicator"], c["per"]) for c in claims.ratio_candidates(table, codes)}
        self.assertIn(("I2", "I1"), pairs)                      # costos sobre ingresos totales
        self.assertIn(("I2", "I3"), pairs)                      # costos por clientes
        self.assertFalse([p for p in pairs if "I4" in p])       # un porcentaje no entra


class Fixes(unittest.TestCase):
    ROWS = [{"label": "Operador Ficticio del Sur", "old": 4200.0, "value": 5300.0, "old_text": "4.200 personas",
             "text": "5.300 personas", "change": "+1.100 personas", "focus": True}]

    def test_long_figures_move_the_name_above_instead_of_overlapping(self):
        narrow = charts.dumbbell(self.ROWS, 125.0, 60.0, PALETTE, ("2025", "2026", "Cambio"), "Viajeros")
        wide = charts.dumbbell(self.ROWS, 260.0, 60.0, PALETTE, ("2025", "2026", "Cambio"), "Viajeros")
        self.assertIn('x="1.50"', narrow)
        self.assertNotIn("data-cramped", narrow)
        self.assertNotIn("data-cramped", wide)

    def test_roomy_tables_do_not_shrink_the_large_scale(self):
        html = run({"id": "A1", "op": "change", "indicator": "I05"})["html"]
        roomy, large = html.index(".fin.airy td{font-size:11.5pt}"), html.index(".big .exbody .fin.airy td{font-size:13pt}")
        self.assertGreater(large, roomy)        # misma especificidad: manda la que va después

    def test_segment_labels_keep_contrast(self):
        for colour in PALETTE["parts"] + ["#777777"]:
            chosen = charts._readable(colour, PALETTE["ink"])
            light, dark = sorted((charts._luminance(colour), charts._luminance(chosen)), reverse=True)
            self.assertGreaterEqual((light + 0.05) / (dark + 0.05), 4.4, colour)


    def test_method_page_declares_the_quotients(self):
        ratio = run({"id": "A1", "op": "ratio", "indicator": "I06", "per": "I05"})
        plain = run({"id": "A1", "op": "change", "indicator": "I05"})
        self.assertIn("Los cocientes mostrados dividen dos cifras declaradas", ratio["html"])
        self.assertNotIn("Los cocientes mostrados", plain["html"])


class Static(unittest.TestCase):
    def test_marker_without_legend_is_reported(self):
        self.assertEqual(found("<h2>Titular \u25c7</h2>")["QE-SYMBOLS"]["result"], "WARN")
        self.assertEqual(found("<h2>Titular \u25c7</h2>", foot="\u25c7: por revisar.")["QE-SYMBOLS"]["result"], "PASS")

    def test_decimals_follow_the_indicator_not_the_column(self):
        by_indicator = ("<table><tr><th>Indicador</th><th>2026</th></tr><tr><th>A</th><td>1,5 %</td></tr>"
                        "<tr><th>B</th><td>2,12 %</td></tr></table>")
        by_entity = by_indicator.replace("Indicador", "Entidad")
        self.assertEqual(found(by_indicator)["QE-DECIMALS"]["result"], "PASS")
        self.assertEqual(found(by_entity)["QE-DECIMALS"]["result"], "WARN")

    def test_template_residue_fails(self):
        self.assertEqual(found("<p>Valor {I01.new} y NaN</p>")["QE-RESIDUE"]["result"], "FAIL")

    def test_index_must_list_every_content_page(self):
        doc = page('<ol class="toc2"><li><span class="h">Otra cosa</span><span class="pg">9</span></li></ol>', kind="index")
        doc += page('<h2 class="headline">Titular</h2>')
        checks = {c["id"]: c for c in quality.static_checks(quality.pages_of(doc))}
        self.assertEqual(checks["QE-INDEX"]["result"], "FAIL")


class Score(unittest.TestCase):
    def test_untested_dimensions_do_not_receive_points(self):
        score = quality.technical_score([{"dimension": "graficos", "result": "PASS"},
                                         {"dimension": "color", "result": "NOT_TESTED"},
                                         {"dimension": "tablas", "result": "N/A"}])
        self.assertEqual((score["score"], score["coverage_pct"]), (100.0, 12))
        self.assertEqual(score["dimensions"]["color"], "NOT_TESTED")

    def test_assisted_scores_need_evidence_and_are_not_independent(self):
        with self.assertRaises(ValueError):
            quality.assisted_score({"assessor": "agente", "dimensions": {"color": {"score": 90}}})
        out = quality.assisted_score({"assessor": "agente", "dimensions": {
            "color": {"score": 80, "evidence": "p.1"}, "ritmo": {"score": "NOT_TESTED"}}})
        self.assertEqual((out["score"], out["coverage_pct"], out["independent"]), (80.0, 6, False))

    def test_weights_add_up(self):
        self.assertEqual(sum(w for _n, w in quality.DIMENSIONS), 100)


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="quality-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, name, text):
        with open(os.path.join(self.tmp, name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_integrity_failure_hides_the_score(self):
        self.write("report.html", "<!DOCTYPE html><html><body>" + page("<p>Texto.</p>") + "</body></html>")
        self.write("acceptance-report.json", json.dumps({"checks": [{"id": "NUMBERS-SOURCED", "result": "FAIL",
                                                                     "detail": "x"}]}))
        report = quality.inspect(self.tmp, measure=None)
        self.assertEqual(report["status"], "INTEGRITY_FAILED")
        self.assertIsNone(report["technical"]["score"])
        self.assertFalse(report["approved"])

    def test_cycles_are_counted_up_to_the_limit(self):
        reports = []
        for n in range(quality.MAX_CYCLES):
            self.write("report.html", "<!DOCTYPE html><html><body>" + page(f"<p>Texto {n}.</p>") + "</body></html>")
            reports.append(quality.inspect(self.tmp, measure=None))
        self.assertEqual(quality.inspect(self.tmp, measure=None)["cycle"], quality.MAX_CYCLES)   # sin cambios no suma
        self.assertEqual([r["cycle"] for r in reports], [1, 2, 3])
        self.assertFalse(reports[0]["cycle_limit_reached"])
        self.assertTrue(reports[-1]["cycle_limit_reached"])
        self.assertEqual({c["result"] for c in reports[0]["checks"] if c["id"] == "QE-OVERLAP-TEXT"}, {"NOT_TESTED"})

    @unittest.skipIf(pdf_build.find_edge() is None, "no hay navegador local")
    def test_browser_probe_sees_overlap_low_contrast_and_empty_band(self):
        head = ("<!DOCTYPE html><html><head><meta charset=\"utf-8\"><style>@page{size:297mm 210mm;margin:0}"
                "body{margin:0}.page{position:relative;width:297mm;height:210mm;overflow:hidden}"
                ".cbody{position:absolute;left:10mm;top:10mm;width:270mm;height:190mm}p{position:absolute;margin:0}"
                "</style></head><body>")
        bad = page('<p style="top:0;left:0">Primera frase de prueba</p><p style="top:1mm;left:2mm">Segunda frase encima</p>'
                   '<p style="top:120mm;color:#cccccc">Texto pálido lejos</p>')
        good = page('<p style="top:0">Primera frase</p><p style="top:20mm">Segunda frase</p>'
                    '<p style="top:40mm;background:#07111f;color:#ffffff">Blanco sobre oscuro</p>')
        measured = quality.probe(head + bad + "\n" + good + "\n</body></html>\n")
        self.assertIsNotNone(measured)
        first, second = measured
        self.assertEqual((first["ho"] > 0, first["lc"], first["g"] > quality.GAP_MM), (True, 1, True))
        self.assertEqual((second["ho"], second["lc"], second["o"]), (0, 0, 0))


BARS = [{"label": "Banco Uno", "value": 2000.0, "old": 1000.0, "text": "2.000 MUSD", "old_text": "1.000 MUSD", "focus": True},
        {"label": "Banco Dos", "value": 500.0, "old": 400.0, "text": "500 MUSD", "old_text": "400 MUSD", "focus": False}]
HEADS = ("2025", "2026", "Cambio")
BRIDGE = ({"label": "2025", "value": 120.0, "text": "120 MUSD"},
          [{"label": "Precio", "value": 30.0, "text": "+30 MUSD"}, {"label": "Costo", "value": -12.0, "text": "\u221212 MUSD"},
           {"label": "Volumen", "value": 6.0, "text": "+6 MUSD"}], {"label": "2026", "value": 144.0, "text": "144 MUSD"})


def drawn(svg):
    return chart_check.charts_of(quality.pages_of(page(svg))[0])[0]


class Geometry(unittest.TestCase):
    def test_every_chart_form_matches_its_figures(self):
        moves = [{"label": "Margen", "value": 47.4, "text": "+47,4 MUSD"}, {"label": "Otros", "value": -4.7, "text": "\u22124,7 MUSD"}]
        points = [{"period": "2025", "value": 120.0, "text": "120,0 MUSD"}, {"period": "2026", "value": 156.0, "text": "156,0 MUSD"}]
        parts = [{"period": y, "parts": [{"label": "A", "value": a, "text": f"{a} MUSD", "share_text": f"{a},0 %"},
                                         {"label": "B", "value": 100 - a, "text": f"{100 - a} MUSD", "share_text": f"{100 - a},0 %"}]}
                 for y, a in (("2025", 60), ("2026", 70))]
        built = [charts.ranked(BARS, 130, 60, PALETTE, HEADS), charts.dumbbell(BARS, 250, 60, PALETTE, HEADS),
                 charts.diverging(moves, 150, 40, PALETTE), charts.columns(points, 100, 80, PALETTE),
                 charts.slope(BARS, 160, 90, PALETTE, ("2025", "2026")), charts.share(parts, 160, 90, PALETTE),
                 charts.bridge(*BRIDGE, 160, 90, dict(PALETTE, neg="#a23b3b"))]
        for svg in built:
            chart = drawn(svg)
            self.assertTrue(chart["marks"], chart["type"])
            self.assertEqual(chart_check.geometry(chart), [], chart["type"])
            self.assertEqual(chart_check.legend(chart), [], chart["type"])

    def test_a_bar_that_does_not_match_its_figure_is_caught(self):
        svg = charts.ranked(BARS, 130, 60, PALETTE, HEADS)
        mark = drawn(svg)["marks"][-1]
        tampered = svg.replace(f'width="{mark["w"]:.2f}"', f'width="{mark["w"] * 1.5:.2f}"')
        self.assertTrue(chart_check.geometry(drawn(tampered)))

    def test_a_floating_step_that_does_not_connect_is_caught(self):
        svg = charts.bridge(*BRIDGE, 160, 90, dict(PALETTE, neg="#a23b3b"))
        mark = drawn(svg)["marks"][2]
        moved = svg.replace(f'y="{mark["y"]:.2f}" width="{mark["w"]:.2f}" height="{mark["h"]:.2f}"',
                            f'y="{mark["y"] + 8:.2f}" width="{mark["w"]:.2f}" height="{mark["h"]:.2f}"')
        self.assertNotEqual(moved, svg)
        self.assertTrue(chart_check.geometry(drawn(moved)))

    def test_a_point_out_of_place_is_caught(self):
        svg = charts.dumbbell(BARS, 250, 60, PALETTE, HEADS)
        mark = drawn(svg)["marks"][1]
        self.assertTrue(chart_check.geometry(drawn(svg.replace(f'cx="{mark["cx"]:.2f}"', f'cx="{mark["cx"] - 20:.2f}"'))))

    def test_colour_without_key_is_caught(self):
        svg = charts.ranked(BARS, 130, 60, PALETTE, HEADS)
        chart = drawn(svg)
        chart["marks"][0]["fill"] = "#ff0000"
        self.assertEqual(len(chart_check.legend(chart)), 1)

    def test_neighbouring_bars_share_scale_when_magnitudes_allow(self):
        small = [dict(r, value=r["value"] / 2, old=r["old"] / 2, text=f"{r['value'] / 2:.0f} MUSD",
                      old_text=f"{r['old'] / 2:.0f} MUSD") for r in BARS]
        self.assertTrue(charts.common_scale([BARS, small]))
        self.assertFalse(charts.common_scale([BARS, [dict(r, value=1.0, old=1.0) for r in BARS]]))
        alone = [drawn(charts.ranked(rows, 130, 60, PALETTE, HEADS)) for rows in (BARS, small)]
        self.assertIn("escalas distintas", " ".join(chart_check.parity(alone, "")))
        together = [drawn(charts.ranked(rows, 130, 60, PALETTE, HEADS, peers=[BARS, small])) for rows in (BARS, small)]
        self.assertEqual(chart_check.parity(together, ""), [])

    def test_neighbouring_dot_charts_use_the_same_layout(self):
        short = [dict(r, text="5,0 %", old_text="4,0 %") for r in BARS]
        long = [dict(r, text="5.300 personas", old_text="4.200 personas") for r in BARS]
        self.assertTrue(charts.stacks(long, 125))
        self.assertFalse(charts.stacks(short, 125))
        mixed = [drawn(charts.dumbbell(rows, 125, 60, PALETTE, HEADS)) for rows in (long, short)]
        self.assertIn("sitios distintos", " ".join(chart_check.parity(mixed, "")))
        same = [drawn(charts.dumbbell(rows, 125, 60, PALETTE, HEADS, stacked=True)) for rows in (long, short)]
        self.assertEqual(chart_check.parity(same, ""), [])


@unittest.skipIf(pdf_build.find_edge() is None, "no hay navegador local")
class Differential(unittest.TestCase):
    """El caso real de CER-QUALITY-01: una regla de estilo dejó las tablas holgadas de 13 a 11,5 pt y el inspector no lo vio."""
    RULE = ".big .exbody .fin td,.big .exbody .fin.airy td{font-size:13pt}"

    @classmethod
    def setUpClass(cls):
        from test_planned import build
        from test_claims import DATA, plan
        doc = plan()
        doc["pages"][1] = {"question": "¿Cuántas sucursales y cajeros?", "headline": "La red, entidad por entidad",
                           "composition": "stack", "scale": "grande", "basis": ["A903"],
                           "exhibits": [{"chart": "table", "indicators": ["I05", "I06"]}], "statements": []}
        cls.html = build(doc, files=DATA)["html"]
        cls.tmp = tempfile.mkdtemp(prefix="diff-test-")
        for name, text in (("antes", cls.html), ("despues", cls.html.replace(cls.RULE, ".big .exbody .fin td{font-size:13pt}"))):
            os.mkdir(os.path.join(cls.tmp, name))
            with open(os.path.join(cls.tmp, name, "report.html"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, True)

    def diff(self, after, **kwargs):
        read = lambda name: quality_diff.read(os.path.join(self.tmp, name))
        return quality_diff.compare(read("antes"), read(after), **kwargs)

    def test_identical_versions_have_no_findings(self):
        self.assertEqual(self.diff("antes")["findings"], [])

    def test_the_real_table_shrink_is_reported(self):
        self.assertIn(self.RULE, self.html)
        found = [f for f in self.diff("despues")["findings"] if f["class"] == "regresion"]
        self.assertTrue(any(f["code"] == "D-TYPE" and "table-cell: 13,0 \u2192 11,5 pt" in f["detail"] for f in found), found)

    def test_a_declared_change_is_intentional_and_needs_a_reason(self):
        report = self.diff("despues", expected=[{"code": "D-TYPE", "reason": "prueba"}])
        self.assertEqual((report["totals"]["regresion"], report["totals"]["intencional"] > 0), (0, True))
        with self.assertRaises(ValueError):
            self.diff("despues", expected=[{"code": "D-TYPE"}])

    def test_a_lost_figure_is_a_regression_even_if_declared(self):
        broken = self.html.replace("<td>36\u202foficinas</td>", "<td></td>")
        self.assertNotEqual(broken, self.html)
        os.makedirs(os.path.join(self.tmp, "roto"), exist_ok=True)
        with open(os.path.join(self.tmp, "roto", "report.html"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(broken)
        report = self.diff("roto", expected=[{"code": "D-DATA", "contains": "36 oficinas", "reason": "prueba"}])
        lost = [f for f in report["findings"] if f["code"] == "D-DATA"]
        self.assertEqual([f["class"] for f in lost], ["revision_humana"] * len(lost))
        self.assertTrue(lost)

    def test_each_deliberate_damage_is_named(self):
        css = lambda rule: self.html.replace("</style>", rule + "</style>", 1)
        sections = re.findall(r'<section class="page[^>]*>.*?</section>', self.html, re.S)
        bar = re.search(r'<rect [^>]*?height="([\d.]+)"[^>]*data-t="[^"]+"[^>]*>', self.html)     # un puente: cuenta el alto
        taller = bar.group(0).replace(f'height="{bar.group(1)}"', f'height="{float(bar.group(1)) * 1.6:.2f}"')
        damage = {
            "D-CONTENT": self.html.replace("Cifras no verificadas", "Cifras"),
            "D-SOURCE": re.sub(r"(Fuente: [^.<]*?); [^.<;]+\.", r"\1.", self.html),
            "D-PAGE": self.html.replace(sections[-2], ""),
            "D-CONTRAST": css(".st p,.fin td{color:#eeeeee !important}"),
            "D-OVERLAP": css(".headline{margin-bottom:-16mm !important}"),
            "D-OVERFLOW": css(".st p{position:relative;left:240mm}"),
            "D-MARGINS": css(".headline{margin-left:6mm !important}"),
            "D-VOID": css(".st p,.fin{display:none !important}"),
            "D-CHART": re.sub(r'<svg class="chart".*?</svg>', "", self.html, count=1, flags=re.S),
            "D-GEOMETRY": self.html.replace(bar.group(0), taller, 1),
            "D-TABLE": self.html.replace(re.search(r"<tbody>.*?(<tr[^>]*>.*?</tr>)", self.html, re.S).group(1), "", 1),
        }
        for code, doc in damage.items():
            with self.subTest(code):
                self.assertNotEqual(doc, self.html)
                folder = os.path.join(self.tmp, code)
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, "report.html"), "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(doc)
                self.assertIn(code, {f["code"] for f in self.diff(code)["findings"] if f["class"] != "mejora"})

    def test_rows_of_a_grid_are_not_misaligned_columns(self):
        model = lambda *cards: [{"n": 8, "kind": "question", "cls": "page plan", "layout": "cards", "els": [], "hosts": [],
                                 "charts": [], "photos": [], "shots": [], "panels": [], "gap": 0, "align": [],
                                 "blocks": {"run": [], "headline": [], "foot": [], "cbody": [], "ex": [], "col": [],
                                            "st": [list(c) for c in cards]}}]
        grid = model((10, 10, 50, 20), (70, 10, 50, 20), (10, 40, 50, 20), (70, 40, 50, 20))
        crooked = model((10, 10, 50, 20), (70, 16, 50, 20))
        state = lambda m: {c["id"]: c for c in quality.layout_checks(m)}["QE-COLUMNS"]["result"]
        self.assertEqual(state(grid), "PASS")
        self.assertEqual(state(crooked), "WARN")

    def test_a_removed_chart_does_not_fake_a_smaller_type(self):
        text = {"role": "chart", "text": "Margen", "lead": 0, "fg": None, "bg": None, "r": []}
        side = lambda *pts: {"model": {"els": [dict(text, pt=p) for p in pts], "blocks": {}, "charts": [], "photos": [], "gap": 0}}
        found = []
        with mock.patch.object(layout_probe, "overlaps", return_value=[]), mock.patch.object(layout_probe, "outside", return_value=[]):
            quality_diff._layout(side(10.0, 9.5), side(9.5), lambda code, kind, detail: found.append(code))
        self.assertNotIn("D-TYPE", found)

    def test_inspector_warns_when_a_rebuild_shrinks_type(self):
        folder = os.path.join(self.tmp, "ciclo")
        os.makedirs(folder, exist_ok=True)
        results = []
        for name in ("antes", "despues"):
            shutil.copy(os.path.join(self.tmp, name, "report.html"), folder)
            report = quality.inspect(folder)
            results.append(next(c for c in report["checks"] if c["id"] == "QE-SHRINK"))
        self.assertEqual([c["result"] for c in results], ["N/A", "WARN"])
        self.assertIn("11,5", results[1]["detail"])


@unittest.skipIf(pdf_build.find_edge() is None, "no hay navegador local")
class Layout(unittest.TestCase):
    def test_hierarchy_measure_and_alignment_are_measured(self):
        css = ("@page{size:297mm 210mm;margin:0}body{margin:0;font:10pt sans-serif}.page{position:relative;width:297mm;"
               "height:210mm}.content{position:absolute;left:15mm;top:10mm;width:267mm;height:190mm}p,h2,div{margin:0}"
               ".sts{display:flex;gap:8mm}.st{width:80mm}")
        body = ('<h2 class="headline" style="font-size:9pt">Titular pequeño</h2><div class="cbody"><div class="sts">'
                '<div class="st"><p>Texto de lectura más grande que el titular</p></div>'
                '<div class="st" style="margin-top:6mm"><p>Otra lectura desalineada</p></div></div></div>')
        doc = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css}</style></head><body>'
               f'{page(body)}</body></html>')
        model = layout_probe.measure(doc)
        found = {c["id"]: c for c in quality.layout_checks(model)}
        self.assertEqual(found["QE-HIERARCHY"]["result"], "WARN")
        self.assertEqual(found["QE-COLUMNS"]["result"], "WARN")

    def test_presentation_separates_confirmed_from_to_review(self):
        checks = [{"id": "QE-BOUNDS", "dimension": "composicion", "result": "FAIL", "detail": ""},
                  {"id": "QE-VOID", "dimension": "espacio", "result": "WARN", "detail": ""},
                  {"id": "QE-PDF", "dimension": "tecnica", "result": "NOT_TESTED", "detail": ""}]
        controls = quality.classify(checks)
        self.assertEqual((controls["confirmed_defects"], controls["to_review"], controls["not_tested"], controls["executed"]),
                         (["QE-BOUNDS"], ["QE-VOID"], ["QE-PDF"], 2))
        self.assertEqual([c["basis"] for c in checks[:2]], ["regla comprobada", "hipótesis experimental"])
        self.assertTrue(controls["not_implemented"])


if __name__ == "__main__":
    unittest.main()
