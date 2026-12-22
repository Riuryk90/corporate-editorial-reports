"""Pruebas del componente de benchmark ejecutivo (M3, [EXPERIMENTAL], preliminar): `tools/benchmark.py`, el bloque
`benchmark` del estilo C y la opción `--benchmark` de `report_build.py`. Solo biblioteca estándar; datos sintéticos
ficticios. Regla SEM-08 inicial: los comparadores se declaran; nunca se elige uno automáticamente bajo incertidumbre."""

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
EX = os.path.join(ROOT, "examples")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import benchmark as bm  # noqa: E402
import editorial as ed  # noqa: E402
import layout_html as lh  # noqa: E402

RB = os.path.join(TOOLS, "report_build.py")
INPUT = os.path.join(EX, "synthetic-editorial-extended-input-v02.json")
METHOD = "Ingresos operativos consolidados"


def ent(i, value, unit="MUSD", period="2026", method=METHOD, name=None, **kw):
    d = {"id": i, "name": name or f"Entidad {i}", "value": value, "unit": unit, "period": period, "methodology": method}
    d.update(kw)
    return d


def bench(universe, entity="E0", roles=None, polarity="higher_is_better", **kw):
    b = {"id": "B1", "title": "Prueba", "metric": {"label": "Ingresos 2026", "unit": "MUSD", "period": "2026", "methodology": METHOD, "polarity": polarity},
         "entity": entity, "universe": universe}
    if roles is not None:
        b["roles"] = roles
    b.update(kw)
    return b


def run(universe, **kw):
    return bm.evaluate_config({"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [bench(universe, **kw)]})[0]


def codes(r, sev=None):
    return [f["code"] for f in r["findings"] if sev is None or f["severity"] == sev]


BASE = [ent("E0", "92"), ent("E1", "140.5"), ent("E2", "104"), ent("E3", "71.2"), ent("E4", "58.9")]


class Evaluacion(unittest.TestCase):
    def test_roles_declarados_y_vecinos(self):
        r = run(BASE, roles={"next_superior": "E2", "next_inferior": "E3", "leader": "E1"})
        self.assertEqual(r["status"], "OK")
        self.assertEqual({k: v["id"] for k, v in r["roles"].items()}, {"next_superior": "E2", "next_inferior": "E3", "leader": "E1"})
        self.assertTrue(all(v["status"] == "DECLARED" for v in r["roles"].values()))
        self.assertEqual([e["rank"] for e in r["entries"]], [3, 1, 2, 4, 5])
        self.assertEqual(r["comparable"], 5)
        self.assertEqual(len(r["entries"]), len(BASE))                        # el universo completo se conserva

    def test_sin_declaracion_es_propuesta_no_eleccion(self):
        r = run(BASE)
        self.assertEqual(r["status"], "NEEDS_DECISION")
        for role, rid in (("next_superior", "E2"), ("next_inferior", "E3"), ("leader", "E1")):
            self.assertEqual((r["roles"][role]["status"], r["roles"][role]["id"], r["roles"][role]["origin"]), ("COMPUTED", rid, "proposal"))
        self.assertIn("BMK-PROPOSAL", codes(r, "WARNING"))

    def test_polaridad_menor_es_mejor_invierte_el_orden(self):
        r = run(BASE, polarity="lower_is_better")
        self.assertEqual(r["ordering"], "value_ascending")
        self.assertEqual(r["roles"]["leader"]["id"], "E4")
        self.assertEqual(r["roles"]["next_superior"]["id"], "E3")
        self.assertEqual(r["roles"]["next_inferior"]["id"], "E2")

    def test_sin_polaridad_el_orden_es_por_valor_y_no_se_habla_de_lider(self):
        r = run(BASE, polarity=None)
        self.assertEqual(r["leader_label"], "highest_value")
        self.assertEqual(run(BASE)["leader_label"], "leader")

    def test_entidad_primera_o_ultima(self):
        first = run([ent("E0", "200")] + BASE[1:])
        self.assertEqual(first["roles"]["next_superior"]["status"], "NOT_APPLICABLE")
        self.assertEqual(first["roles"]["leader"]["id"], "E0")
        last = run([ent("E0", "10")] + BASE[1:])
        self.assertEqual(last["roles"]["next_inferior"]["status"], "NOT_APPLICABLE")
        self.assertEqual(last["roles"]["next_superior"]["id"], "E4")

    def test_empates_no_se_resuelven_en_silencio(self):
        r = run([ent("E0", "92"), ent("E1", "140"), ent("E2", "104"), ent("E5", "104"), ent("E3", "71")])
        self.assertEqual(r["roles"]["next_superior"]["status"], "AMBIGUOUS")
        self.assertEqual(r["roles"]["next_superior"]["candidates"], ["E2", "E5"])
        self.assertIn("BMK-AMBIGUOUS", codes(r))
        self.assertEqual({e["rank"] for e in r["entries"] if e["id"] in ("E2", "E5")}, {2})
        self.assertEqual([e["rank"] for e in r["entries"] if e["id"] == "E3"], [5])    # posiciones «1, 2, 2, 4, 5»…
        declared = run([ent("E0", "92"), ent("E1", "140"), ent("E2", "104"), ent("E5", "104"), ent("E3", "71")], roles={"next_superior": "E5"})
        self.assertEqual(declared["roles"]["next_superior"]["status"], "DECLARED")        # lo declarado resuelve el empate
        tied_entity = run([ent("E0", "92"), ent("E6", "92"), ent("E1", "140"), ent("E3", "71")])
        self.assertEqual(tied_entity["entries"][0]["tie_with"], ["E6"])

    def test_declarado_que_no_es_el_vecino_inmediato(self):
        r = run(BASE, roles={"next_superior": "E1"})
        self.assertEqual(r["roles"]["next_superior"]["status"], "DECLARED_NOT_ADJACENT")
        self.assertEqual(r["roles"]["next_superior"]["computed_id"], "E2")
        self.assertIn("BMK-NOT-ADJACENT", codes(r, "WARNING"))

    def test_compatibilidad_unidad_periodo_metodologia_y_dato_ausente(self):
        u = BASE + [ent("X1", "99", unit="EUR"), ent("X2", "99", period="2025"), ent("X3", "99", method="Otra metodología"),
                    ent("X4", "99", method=""), ent("X5", None), ent("X6", "no-numero"), ent("X7", "inf")]
        r = run(u)
        reasons = {e["id"]: e["reasons"] for e in r["entries"] if e["status"] == "excluded"}
        self.assertEqual(reasons, {"X1": ["INCOMPATIBLE_UNIT"], "X2": ["INCOMPATIBLE_PERIOD"], "X3": ["INCOMPATIBLE_METHODOLOGY"],
                                   "X4": ["METHODOLOGY_NOT_DECLARED"], "X5": ["MISSING_VALUE"], "X6": ["MISSING_VALUE"], "X7": ["MISSING_VALUE"]})
        self.assertEqual(r["comparable"], 5)
        self.assertEqual(r["excluded"], 7)
        self.assertEqual(len(r["entries"]), 12)
        self.assertTrue(all(e["rank"] is None for e in r["entries"] if e["status"] == "excluded"))

    def test_universo_insuficiente(self):
        r = run([ent("E0", "92"), ent("E1", "140")])
        self.assertEqual(r["status"], "INSUFFICIENT")
        self.assertIn("BMK-INSUFFICIENT", codes(r))
        self.assertTrue(all(v["status"] == "NOT_COMPUTED" for v in r["roles"].values()))

    def test_diferencias_entre_porcentajes_en_puntos_y_sin_relativa_con_base_no_positiva(self):
        import layout_html as lh
        self.assertEqual(lh._bm_diff("10.0", "12.5", "%", 1), "+2,5\u202fpp (relativa: +25,0\u00a0%)")
        self.assertEqual(lh._bm_diff("100", "110", "MUSD", 1), "+10,0\u202fMUSD (+10,0\u00a0%)")
        self.assertEqual(lh._bm_diff("-5", "5", "MUSD", 1), "+10,0\u202fMUSD")
        self.assertEqual(lh._bm_diff("0", "5", "MUSD", 1), "+5,0\u202fMUSD")
        self.assertEqual(lh._bm_diff("1.2", "1.5", "pp", 1), "+0,3\u202fpp")

    def test_un_mismo_comparador_no_puede_ser_superior_e_inferior(self):
        r = run(BASE, roles={"next_superior": "E2", "next_inferior": "E2"})
        self.assertIn("BMK-ROLE-REPEATED", codes(r, "ERROR"))
        self.assertNotIn("BMK-ROLE-REPEATED", codes(run(BASE, roles={"next_superior": "E1", "leader": "E1"})))

    def test_sin_fuente_no_se_presenta_como_hecho(self):
        r = run(BASE)
        self.assertEqual(sum(1 for f in r["findings"] if f["code"] == "BMK-NO-SOURCE"), len(BASE))
        self.assertIn("BMK-PROPOSAL", codes(r))
        self.assertEqual(r["status"], "NEEDS_DECISION")

    def test_errores_bloqueantes(self):
        self.assertIn("BMK-DUP-ID", codes(run(BASE + [ent("E1", "1")]), "ERROR"))
        self.assertIn("BMK-NO-ENTITY", codes(run(BASE, entity="ZZ"), "ERROR"))
        self.assertIn("BMK-ENTITY-NOT-COMPARABLE", codes(run([ent("E0", "92", unit="EUR")] + BASE[1:]), "ERROR"))
        self.assertIn("BMK-ROLE-UNKNOWN", codes(run(BASE, roles={"leader": "ZZ"}), "ERROR"))
        self.assertIn("BMK-ROLE-NOT-COMPARABLE", codes(run(BASE + [ent("X1", "300", unit="EUR")], roles={"leader": "X1"}), "ERROR"))
        self.assertIn("BMK-ROLE-IS-ENTITY", codes(run(BASE, roles={"next_superior": "E0"}), "ERROR"))
        self.assertEqual(run(BASE, entity="ZZ")["status"], "ERROR")
        self.assertIn("BMK-SOURCE", codes(bm.evaluate_config({"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [bench([ent("E0", "1", source_id="SRC-99")] + BASE[1:])]},
                                                            source_ids={"SRC-01"})[0], "ERROR"))
        self.assertIn("BMK-DUP-NAME", codes(run(BASE + [ent("E9", "5", name="Entidad E1")]), "WARNING"))

    def test_esquema(self):
        for cfg in ({}, {"schema_version": "x", "benchmarks": []}, {"schema_version": bm.CONFIG_SCHEMA}, {"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [{}]},
                    {"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [bench(BASE, polarity="raro")]},
                    {"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [bench(BASE, roles={"campeón": "E1"})]},
                    {"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [bench(BASE), bench(BASE)]},
                    {"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [dict(bench(BASE), metric={"label": "x"})]},
                    {"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [bench([{"name": "sin id"}])]},
                    {"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [bench([ent(f"E{i}", "1") for i in range(bm.MAX_ENTRIES + 1)])]}):
            with self.assertRaises(bm.BenchmarkError, msg=str(cfg)[:60]):
                bm.evaluate_config(cfg)

    def test_decimal_exacto_y_diferencia(self):
        r = run([ent("E0", "0.1"), ent("E1", "0.3"), ent("E2", "0.2"), ent("E3", "0.0")])
        self.assertEqual([e["rank"] for e in r["entries"]], [3, 1, 2, 4])
        d, pct = bm.difference("0.1", "0.3")
        self.assertEqual(str(d), "0.2")
        self.assertEqual(round(pct), 200)
        self.assertEqual(bm.difference("0", "5")[1], None)
        self.assertEqual(bm.difference("x", "5"), (None, None))

    def test_determinista_y_sin_estado(self):
        a = json.dumps(run(BASE, roles={"leader": "E1"}), sort_keys=True)
        self.assertEqual(a, json.dumps(run(BASE, roles={"leader": "E1"}), sort_keys=True))


class Maquetacion(unittest.TestCase):
    with open(os.path.join(EX, "synthetic-editorial-extended-output-v02.json"), encoding="utf-8") as _fh:
        sem = json.load(_fh)

    def results(self, **kw):
        return [run(BASE, roles={"next_superior": "E2", "next_inferior": "E3", "leader": "E1"}, **kw)]

    def test_augment_no_muta_el_original_y_respeta_after_section(self):
        original = json.dumps(self.sem, sort_keys=True)
        res = self.results(after_section="SEC-03")
        out = bm.augment(self.sem, res)
        self.assertEqual(json.dumps(self.sem, sort_keys=True), original)
        ids = [s["id"] for s in out["sections"]]
        self.assertEqual(ids[ids.index("SEC-03") + 1], "SEC-BM-B1")
        res = self.results()
        ids = [s["id"] for s in bm.augment(self.sem, res)["sections"]]
        self.assertEqual(ids[ids.index("SEC-BM-B1") + 1], "SEC-08")
        with self.assertRaises(bm.BenchmarkError):
            bm.augment(self.sem, [run(BASE, after_section="SEC-99")])

    def test_el_bloque_se_coloca_una_vez_y_conserva_el_universo_en_las_tres_densidades(self):
        for level in ("low", "balanced", "high"):
            sem = bm.augment(self.sem, self.results())
            sem.setdefault("editorial_profile", {}).setdefault("density", {})["level"] = level
            plan = ed.build_plan(sem, "candidate-c")
            self.assertFalse([f for f in plan["findings"] if f["severity"] == "ERROR"], (level, plan["findings"]))
            self.assertEqual(plan["unplaced"], [])
            html = lh.render_html(sem, plan, None, None, ed.get_style("candidate-c"))
            self.assertEqual(html.count('data-type="benchmark"'), 1)
            self.assertEqual(len(re.findall(r'data-bm-entry="', html)), len(BASE))
            self.assertEqual(sum(p["archetype"] == "benchmark" for p in plan["pages"]), 1)
            for name in ("Entidad E1", "Entidad E2", "Entidad E3", "Entidad E4"):
                self.assertIn(name, html)

    def test_cifras_diferencias_y_criterios_visibles(self):
        sem = bm.augment(self.sem, self.results())
        plan = ed.build_plan(sem, "candidate-c")
        html = lh.render_html(sem, plan, None, None, ed.get_style("candidate-c"))
        text = re.sub(r"<[^>]+>", " ", html[html.index('<div class="bm"'):])
        flat = text.replace("\u00a0", " ").replace("\u202f", " ")
        for must in ("140,5 MUSD", "104,0 MUSD", "71,2 MUSD", "58,9 MUSD", "92,0 MUSD", "+12,0 MUSD", "+48,5 MUSD", "Posición 3 de 5",
                     "misma unidad (MUSD)", "mismo período (2026)", "no verificados", "Comparador declarado"):
            self.assertIn(must, flat, must)
        self.assertIn("\u221220,8", text)   # menos tipográfico, no guion
        self.assertNotIn("INCOMPATIBLE", html)     # los códigos internos no se filtran al lector

    def test_propuesta_ambiguedad_y_extremos_se_rotulan(self):
        r = [run([ent("E0", "92"), ent("E1", "140"), ent("E2", "104"), ent("E5", "104"), ent("E3", "71")])]
        sem = bm.augment(self.sem, r)
        html = lh.render_html(sem, ed.build_plan(sem, "candidate-c"), None, None, ed.get_style("candidate-c"))
        self.assertIn("Empate entre", html)
        self.assertIn("requiere declaración", html)
        self.assertIn("Propuesta (no declarada)", html)
        self.assertIn("pendientes de declaración", html)
        r = [run([ent("E0", "200")] + BASE[1:])]
        sem = bm.augment(self.sem, r)
        html = lh.render_html(sem, ed.build_plan(sem, "candidate-c"), None, None, ed.get_style("candidate-c"))
        self.assertIn("No aplica: la entidad ocupa el primer lugar", html)

    def test_clasico_a_y_b_no_ven_el_componente(self):
        plan = ed.build_plan(self.sem, "candidate-b")
        self.assertNotIn("benchmark", json.dumps(plan))
        self.assertNotIn('data-type="benchmark"', lh.render_html(self.sem, plan, None, None, ed.get_style("candidate-b")))


class Integracion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def cfg(self, **kw):
        b = bench(BASE, roles={"next_superior": "E2", "next_inferior": "E3", "leader": "E1"}, after_section="SEC-03")
        b.update(kw)
        p = os.path.join(self.tmp, "bm.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"schema_version": bm.CONFIG_SCHEMA, "benchmarks": [b]}, fh)
        return p

    def build(self, *extra, expect=0):
        out = os.path.join(self.tmp, "out" + str(len(os.listdir(self.tmp))))
        p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", RB, INPUT, "--out", out, *extra], capture_output=True, cwd=ROOT)
        self.assertEqual(p.returncode, expect, p.stdout.decode("utf-8", "replace")[:500] + p.stderr.decode("utf-8", "replace"))
        return out, p

    @staticmethod
    def read(path):
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    def test_opt_in_solo_candidato_c_y_semantica_intacta(self):
        self.build("--benchmark", self.cfg(), expect=3)
        self.build("--editorial", "candidate-b", "--benchmark", self.cfg(), expect=3)
        plain, _ = self.build("--editorial", "candidate-c")
        withb, _ = self.build("--editorial", "candidate-c", "--benchmark", self.cfg())
        r0 = json.loads(self.read(os.path.join(plain, "build-report.json")))
        r1 = json.loads(self.read(os.path.join(withb, "build-report.json")))
        self.assertEqual(r0["semantic_sha256"], r1["semantic_sha256"])
        self.assertNotIn("benchmark", r0)
        self.assertEqual(r1["benchmark"]["status"], "experimental")
        self.assertIn("no verificados", r1["benchmark"]["notice"])
        self.assertEqual({x["id"]: x["result"] for x in r1["results"]}["BLD-BENCHMARK"], "PASS")
        self.assertTrue(r1["inputs"]["benchmark_sha256"])
        self.assertFalse(r1["approved"])
        html = self.read(os.path.join(withb, "report.html"))
        self.assertTrue(lh.scan_html(html)["self_contained"])
        self.assertEqual(html.count('data-type="benchmark"'), 1)
        self.assertNotIn(self.tmp, json.dumps(r1))
        self.assertEqual(r1["layout"]["unplaced_blocks"], 0)

    def test_errores_bloquean_con_mensaje_claro(self):
        for cfg in (self.cfg(entity="ZZ"), self.cfg(roles={"leader": "ZZ"}), self.cfg(after_section="SEC-99")):
            out, p = self.build("--editorial", "candidate-c", "--benchmark", cfg, expect=2)
            self.assertIn("invalid_benchmark", p.stdout.decode("utf-8"))
            self.assertFalse(os.path.exists(os.path.join(out, "report.html")))
        out, p = self.build("--editorial", "candidate-c", "--benchmark", self.cfg(universe=[ent("E0", "1", source_id="SRC-99")] + BASE[1:]), expect=2)
        self.assertIn("BMK-SOURCE", p.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
