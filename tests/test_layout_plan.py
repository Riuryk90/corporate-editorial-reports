"""Pruebas de `tools/layout_plan.py` (FUNC-05.1, [PROPUESTO], preliminar).

Solo biblioteca estándar (`unittest`). Usan los ejemplos sintéticos del repositorio
(`examples/synthetic-editorial-*-output.json`, salida de FUNC-04) y modelos
construidos en memoria. No escriben archivos.
"""

import copy
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import layout_plan as lp  # noqa: E402


def load(name):
    with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as fh:
        return json.load(fh)


EXT = load("synthetic-editorial-extended-output.json")
BASE = load("synthetic-editorial-output.json")

EXPECTED_EXT_PAGES = [
    ("cover", []), ("index", []), ("content", ["SEC-01"]), ("content", ["SEC-02", "SEC-03"]),
    ("content", ["SEC-04", "SEC-05"]), ("content", ["SEC-06"]), ("content", ["SEC-07", "SEC-08", "SEC-09"]),
    ("closing", ["SEC-AUTO-methodology", "SEC-AUTO-sources_annexes"]),
]


def all_block_ids(sem):
    return [b["id"] for s in sem["sections"] for b in s["blocks"]]


def placed_ids(plan):
    return [b for p in plan["pages"] for b in p["block_ids"]] + [b for p in plan["pages"] for b in p["absorbed"]]


def big_section_model(n_findings):
    """Modelo mínimo con una sección que no cabe en una página."""
    sem = copy.deepcopy(BASE)
    sec = copy.deepcopy(sem["sections"][0])
    base_finding = next(b for b in sec["blocks"] if b["type"] == "finding")
    blocks = [b for b in sec["blocks"] if b["type"] == "heading"]
    for i in range(n_findings):
        f = copy.deepcopy(base_finding)
        f["id"] = f"BIG.finding.{i}"
        f["content"]["text"] = "Texto sintético de relleno " * 12
        blocks.append(f)
    sec["blocks"] = blocks
    sem["sections"] = [sec]
    return sem


class ExtendedScenario(unittest.TestCase):
    def setUp(self):
        self.plan = lp.build_plan(EXT)

    def test_ocho_paginas_en_el_orden_previsto(self):
        got = [(p["kind"], p["section_ids"]) for p in self.plan["pages"]]
        self.assertEqual(got, EXPECTED_EXT_PAGES)
        self.assertEqual([p["n"] for p in self.plan["pages"]], list(range(1, 9)))
        self.assertEqual([p["id"] for p in self.plan["pages"]], [f"PG-{i:02d}" for i in range(1, 9)])

    def test_sin_hallazgos_y_limite_de_paginas(self):
        self.assertEqual(self.plan["findings"], [])
        self.assertEqual(self.plan["constraints"]["page_limit"], {"value": 12, "pages": 8, "status": "PASS"})

    def test_cobertura_total_sin_duplicados(self):
        placed = placed_ids(self.plan)
        self.assertEqual(sorted(placed), sorted(all_block_ids(EXT)))
        self.assertEqual(len(placed), len(set(placed)))
        self.assertEqual(self.plan["unplaced"], [])

    def test_bloques_absorbidos_por_las_figuras(self):
        by = {}
        for a in self.plan["absorbed"]:
            by.setdefault(a["as"], []).append(a["block_id"])
        self.assertEqual(len(by["figure_title"]), 4)
        self.assertEqual(len(by["figure_data"]), 3)
        self.assertEqual(by["figure_total"], ["SEC-05.metric.T-01"])
        for a in self.plan["absorbed"]:
            self.assertTrue(a["into"].startswith(a["block_id"].split(".")[0]))  # misma sección

    def test_cuatro_figuras_numeradas_en_orden(self):
        figs = self.plan["figures"]
        self.assertEqual([f["number"] for f in figs], [1, 2, 3, 4])
        self.assertEqual([f["page"] for f in figs], [4, 4, 5, 5])

    def test_indice_con_paginas_reales(self):
        toc = {t["section_id"]: t["page"] for t in self.plan["toc"]}
        self.assertEqual(len(toc), 11)
        self.assertEqual(toc["SEC-01"], 3)
        self.assertEqual(toc["SEC-AUTO-sources_annexes"], 8)
        for t in self.plan["toc"]:
            self.assertTrue(t["title"])

    def test_el_resumen_ejecutivo_tiene_pagina_propia(self):
        page = next(p for p in self.plan["pages"] if "SEC-01" in p["section_ids"])
        self.assertEqual(page["section_ids"], ["SEC-01"])

    def test_metodologia_empieza_pagina_nueva(self):
        page = next(p for p in self.plan["pages"] if "SEC-AUTO-methodology" in p["section_ids"])
        self.assertEqual(page["section_ids"][0], "SEC-AUTO-methodology")

    def test_presupuesto_no_excedido_en_ninguna_pagina(self):
        for p in self.plan["pages"]:
            if p["capacity"] is not None:
                self.assertLessEqual(p["cost"], p["capacity"], p["id"])

    def test_patrones_por_pagina(self):
        pats = {p["n"]: p["pattern_ids"] for p in self.plan["pages"]}
        self.assertEqual(pats[1], [])
        self.assertIn("PAT-02", pats[2])
        self.assertIn("PAT-06", pats[3])
        self.assertIn("PAT-09", pats[3])
        self.assertIn("PAT-07", pats[4])
        self.assertIn("PAT-09", pats[5])  # tabla con total de la composición
        self.assertIn("PAT-15", pats[8])
        for n in range(2, 9):
            self.assertIn("PAT-03", pats[n])
        for n in range(3, 9):
            self.assertIn("PAT-16", pats[n])

    def test_densidad_declarada(self):
        self.assertEqual(self.plan["density"], {"level": "low", "capacity_units": 48.0, "status": "provisional"})

    def test_tamano_de_pagina_y_tolerancia_provisional(self):
        size = self.plan["page_size"]
        self.assertEqual((size["css_width_pt"], size["css_height_pt"]), (595.92, 841.92))
        self.assertEqual(size["tolerance_pt"], 1.0)
        self.assertEqual(size["tolerance_status"], "provisional")


class BaseExample(unittest.TestCase):
    def test_el_ejemplo_base_se_planifica(self):
        plan = lp.build_plan(BASE)
        self.assertEqual(len(plan["pages"]), 5)
        self.assertEqual(plan["figures"], [])
        self.assertEqual(plan["findings"], [])
        self.assertEqual(sorted(placed_ids(plan)), sorted(all_block_ids(BASE)))
        self.assertEqual(plan["pages"][-1]["kind"], "closing")
        self.assertEqual(plan["constraints"]["page_limit"]["status"], "PASS")


class Determinism(unittest.TestCase):
    def test_dos_ejecuciones_identicas(self):
        self.assertEqual(lp.plan_to_json(lp.build_plan(EXT)), lp.plan_to_json(lp.build_plan(EXT)))

    def test_funcion_pura_no_modifica_la_entrada(self):
        sem = copy.deepcopy(EXT)
        lp.build_plan(sem)
        self.assertEqual(sem, EXT)

    def test_json_valido_y_utf8(self):
        text = lp.plan_to_json(lp.build_plan(EXT))
        self.assertEqual(json.loads(text)["layout_plan_version"], "0.1")
        self.assertTrue(text.endswith("\n"))


class Density(unittest.TestCase):
    def plan_with(self, level):
        sem = copy.deepcopy(EXT)
        sem["editorial_profile"]["density"]["level"] = level
        return lp.build_plan(sem)

    def test_mas_densidad_nunca_aumenta_las_paginas(self):
        counts = [len(self.plan_with(l)["pages"]) for l in ("low", "balanced", "high")]
        self.assertEqual(counts[0], 8)
        self.assertTrue(counts[0] >= counts[1] >= counts[2], counts)

    def test_presupuesto_unico_y_nunca_mayor_que_el_cuerpo_fisico(self):
        body_units = lp.BODY_HEIGHT_MM / lp.UNIT_MM
        caps = [lp.CAPACITY[l] for l in ("low", "balanced", "high")]
        self.assertEqual(caps, [lp.PAGE_BUDGET] * 3)
        self.assertLessEqual(max(caps), body_units)
        self.assertLessEqual(caps[0], caps[1])
        self.assertLessEqual(caps[1], caps[2])  # monótona: más densidad nunca cabe menos

    def test_la_escala_de_densidad_es_monotona_y_solo_reduce(self):
        order = ("low", "balanced", "high")
        types = set().union(*(lp.DENSITY_TEXT_SCALE[l] for l in order))
        for t in types:
            factors = [lp.DENSITY_TEXT_SCALE[l].get(t, 1.0) for l in order]
            self.assertTrue(all(0.5 <= f <= 1.0 for f in factors), (t, factors))
            self.assertEqual(factors, sorted(factors, reverse=True), (t, factors))
        self.assertEqual(lp.DENSITY_TEXT_SCALE["low"], {})
        for fixed in ("chart_spec", "table", "metric_group", "source_reference", "bullet_list", "heading"):
            self.assertNotIn(fixed, types)  # no cambian de tamaño con la densidad (medido)

    def test_el_coste_nunca_sube_con_la_densidad(self):
        for s in EXT["sections"]:
            for b in s["blocks"]:
                costs = [lp.block_cost(b, density=l) for l in ("low", "balanced", "high")]
                self.assertTrue(costs[0] >= costs[1] >= costs[2], (b["id"], costs))
                if b["type"] == "chart_spec":
                    self.assertEqual(len(set(costs)), 1)

    def test_el_plan_nunca_excede_el_presupuesto_salvo_aviso(self):
        for level in ("low", "balanced", "high"):
            plan = self.plan_with(level)
            for p in plan["pages"]:
                if p["kind"] == "content":
                    self.assertLessEqual(p["cost"], lp.PAGE_BUDGET, (level, p["id"]))

    def test_densidad_desconocida_advierte_y_usa_balanced(self):
        plan = self.plan_with("ultra")
        self.assertEqual(plan["density"]["level"], "balanced")
        self.assertEqual([f["code"] for f in plan["findings"]], ["LAY-DENSITY-UNKNOWN"])
        self.assertFalse(lp.has_errors(plan))


class RejectedInputs(unittest.TestCase):
    def assertCode(self, sem, code):
        with self.assertRaises(lp.LayoutError) as ctx:
            lp.build_plan(sem)
        self.assertEqual(ctx.exception.code, code)

    def test_no_es_objeto(self):
        for bad in (None, [], "x", 3):
            self.assertCode(bad, "LAY-INPUT-TYPE")

    def test_modelo_distinto(self):
        sem = copy.deepcopy(EXT)
        sem["model"] = {"name": "report-semantic", "version": "9.9"}
        self.assertCode(sem, "LAY-MODEL")
        sem["model"] = {"name": "otro", "version": "0.1"}
        self.assertCode(sem, "LAY-MODEL")
        sem.pop("model")
        self.assertCode(sem, "LAY-MODEL")

    def test_sin_secciones(self):
        sem = copy.deepcopy(EXT)
        sem["sections"] = []
        self.assertCode(sem, "LAY-SECTIONS")

    def test_sin_report(self):
        sem = copy.deepcopy(EXT)
        del sem["report"]
        self.assertCode(sem, "LAY-REPORT")

    def test_seccion_o_bloque_mal_formados(self):
        sem = copy.deepcopy(EXT)
        sem["sections"][0] = {"id": "X"}
        self.assertCode(sem, "LAY-SECTION-SHAPE")
        sem = copy.deepcopy(EXT)
        sem["sections"][0]["blocks"][0] = {"type": "heading"}
        self.assertCode(sem, "LAY-BLOCK-SHAPE")

    def test_identificadores_duplicados(self):
        sem = copy.deepcopy(EXT)
        sem["sections"][1]["id"] = sem["sections"][0]["id"]
        self.assertCode(sem, "LAY-DUP-SECTION")
        sem = copy.deepcopy(EXT)
        sem["sections"][1]["blocks"][0]["id"] = sem["sections"][0]["blocks"][0]["id"]
        self.assertCode(sem, "LAY-DUP-BLOCK")


class NegativeControls(unittest.TestCase):
    """Cada mutación debe ser detectada: no se recorta ni se pierde nada en silencio."""

    def test_nc_tipo_de_bloque_desconocido(self):
        sem = copy.deepcopy(EXT)
        sem["sections"][0]["blocks"].append({"id": "X.mystery", "type": "mystery", "content": {}})
        plan = lp.build_plan(sem)
        self.assertTrue(lp.has_errors(plan))
        self.assertEqual([f["code"] for f in plan["findings"]], ["LAY-UNKNOWN-BLOCK"])
        self.assertEqual(plan["unplaced"][0]["block_id"], "X.mystery")

    def test_nc_seccion_que_no_cabe_es_error_no_recorte(self):
        plan = lp.build_plan(big_section_model(40))
        codes = [f["code"] for f in plan["findings"]]
        self.assertIn("LAY-OVERFLOW-STATIC", codes)
        self.assertTrue(lp.has_errors(plan))
        placed = placed_ids(plan)
        self.assertEqual(len(placed), 41)  # nada se pierde: 1 encabezado + 40 hallazgos

    def test_nc_limite_de_paginas_superado(self):
        sem = copy.deepcopy(EXT)
        sem["report"]["scope"]["page_limit"] = 5
        plan = lp.build_plan(sem)
        self.assertEqual(plan["constraints"]["page_limit"]["status"], "FAIL")
        self.assertIn("LAY-PAGE-LIMIT", [f["code"] for f in plan["findings"]])
        self.assertTrue(lp.has_errors(plan))

    def test_nc_sin_limite_declarado_es_na(self):
        sem = copy.deepcopy(EXT)
        sem["report"]["scope"]["page_limit"] = None
        self.assertEqual(lp.build_plan(sem)["constraints"]["page_limit"]["status"], "N/A")

    def test_nc_sin_total_no_hay_bloque_total_absorbido(self):
        sem = copy.deepcopy(EXT)
        chart = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec" and b["content"]["total"])
        chart["content"]["total"] = None
        plan = lp.build_plan(sem)
        self.assertNotIn("figure_total", [a["as"] for a in plan["absorbed"]])
        self.assertEqual(sorted(placed_ids(plan)), sorted(all_block_ids(sem)))  # la métrica se coloca sola

    def test_nc_dos_figuras_en_una_seccion_no_absorben_titulo(self):
        sem = copy.deepcopy(EXT)
        sec = sem["sections"][1]
        chart = next(b for b in sec["blocks"] if b["type"] == "chart_spec")
        clone = copy.deepcopy(chart)
        clone["id"] = chart["id"] + ".copia"
        sec["blocks"].append(clone)
        plan = lp.build_plan(sem)
        self.assertNotIn(sec["id"], [a["block_id"].split(".")[0] for a in plan["absorbed"] if a["as"] == "figure_title"])


class FigureGeometry(unittest.TestCase):
    def chart(self, kind, n, orientation=None, total=False):
        c = {"suggested_type": kind, "points": [{"label": f"p{i}", "value": "1"} for i in range(n)]}
        if orientation:
            c["orientation"] = orientation
        if total:
            c["total"] = {"derivation_id": "T", "value": "1", "unit": "u", "calculation_status": "EXACT_MATCH"}
        return {"id": "C", "type": "chart_spec", "content": c}

    def test_alto_del_svg_por_tipo(self):
        h = lp.figure_svg_height
        self.assertEqual(h(self.chart("line", 5)["content"]), 232)
        self.assertEqual(h(self.chart("bar", 5, "vertical")["content"]), 232)
        self.assertEqual(h(self.chart("bar", 6, "horizontal")["content"]), 232)   # 52 + 30 × 6
        self.assertEqual(h(self.chart("bar", 14, "horizontal")["content"]), 472)  # crece con las categorías
        self.assertEqual(h(self.chart("proportional", 4)["content"]), 176)       # 76 + 24 × 4 + 4
        self.assertEqual(h(self.chart("proportional", 9)["content"]), 296)

    def test_el_coste_de_la_figura_sigue_a_su_geometria(self):
        few = lp.block_cost(self.chart("bar", 6, "horizontal"))
        many = lp.block_cost(self.chart("bar", 14, "horizontal"))
        self.assertAlmostEqual(many - few, (472 - 232) / lp.PX_PER_UNIT, places=6)
        self.assertGreater(lp.block_cost(self.chart("proportional", 8)), lp.block_cost(self.chart("proportional", 4)))
        self.assertGreater(lp.block_cost(self.chart("proportional", 4, total=True)), lp.block_cost(self.chart("proportional", 4)))

    def test_notas_visibles_de_la_figura(self):
        k = lp.figure_key_items
        self.assertEqual(k(self.chart("line", 5)["content"]), ["axis"])
        self.assertEqual(k(self.chart("bar", 5, "vertical")["content"]), [])  # sin períodos en los puntos
        pts = {"points": [{"label": "a", "value": "1", "period": "2026"}]}
        self.assertEqual(k({"suggested_type": "bar", **pts}), ["period"])
        self.assertEqual(k({"suggested_type": "proportional", "total": {"x": 1}, **pts}), ["period", "calc"])

    def test_un_grafico_con_mas_categorias_suma_exactamente_su_altura_extra(self):
        sem = copy.deepcopy(EXT)
        chart = next(b for s in sem["sections"] for b in s["blocks"] if b["id"] == "SEC-04.chart_spec.bar-H-06")
        chart["content"]["points"] = chart["content"]["points"] * 3  # 18 categorías
        extra = (52 + 30 * 18 - 232) / lp.PX_PER_UNIT
        total = lambda plan: sum(p["cost"] for p in plan["pages"])
        self.assertAlmostEqual(total(lp.build_plan(sem)) - total(lp.build_plan(copy.deepcopy(EXT))), extra, delta=0.05)

    def test_la_geometria_del_plan_es_la_del_html(self):
        import layout_html as lh
        sem = copy.deepcopy(EXT)
        for b in (b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec"):
            html = lh.render_html(sem, lp.build_plan(sem))
            self.assertIn(f'viewBox="0 0 640 {lp.figure_svg_height(b["content"])}"', html)


class IndexLimit(unittest.TestCase):
    def with_sections(self, extra):
        sem = copy.deepcopy(EXT)
        src = next(s for s in sem["sections"] if s["id"] == "SEC-08")
        for i in range(extra):
            n = copy.deepcopy(src)
            n["id"] = f"SEC-08-X{i}"
            for b in n["blocks"]:
                b["id"] = f"{b['id']}-X{i}"
            sem["sections"].append(n)
        return sem

    def test_el_indice_actual_cabe(self):
        self.assertFalse(lp.has_errors(lp.build_plan(copy.deepcopy(EXT))))
        self.assertLess(lp.INDEX_FIXED + 11 * lp.INDEX_ENTRY, lp.BODY_HEIGHT_MM / lp.UNIT_MM)

    def test_demasiadas_secciones_para_el_indice_son_error_estatico(self):
        plan = lp.build_plan(self.with_sections(12))  # 9 + 12 = 21 entradas
        errs = [f for f in plan["findings"] if f["code"] == "LAY-OVERFLOW-STATIC"]
        self.assertTrue(errs)
        self.assertIn("índice", errs[0]["message"])

    def test_el_limite_del_indice_es_estricto(self):
        fits = max(n for n in range(0, 20) if not any(
            f["code"] == "LAY-OVERFLOW-STATIC" and "índice" in f["message"]
            for f in lp.build_plan(self.with_sections(n))["findings"]))
        self.assertGreaterEqual(fits + 9, 15)  # al menos 15 secciones caben (medido: 17 con títulos cortos)
        self.assertLessEqual(lp.INDEX_FIXED + (fits + 9) * lp.INDEX_ENTRY, lp.BODY_HEIGHT_MM / lp.UNIT_MM)


class CostModel(unittest.TestCase):
    def test_el_coste_es_determinista_y_no_negativo(self):
        for s in EXT["sections"]:
            for b in s["blocks"]:
                c = lp.block_cost(b)
                self.assertGreaterEqual(c, 0.0)
                self.assertEqual(c, lp.block_cost(b))

    def test_bloque_absorbido_cuesta_cero(self):
        b = EXT["sections"][1]["blocks"][1]
        self.assertEqual(lp.block_cost(b, absorbed_ids=frozenset([b["id"]])), 0.0)


if __name__ == "__main__":
    unittest.main()
