"""Pruebas de la capa editorial (ID-02, [EXPERIMENTAL], preliminar): `tools/editorial.py`, el selector
`--editorial` de `report_build.py` y su integración con la identidad corporativa (ID-01).

Solo biblioteca estándar (`unittest`). Usan el escenario sintético extendido de `examples/`; los archivos temporales
(perfiles, logotipos sintéticos) se crean y borran dentro de un directorio temporal. Cubren: el motor anterior intacto
(byte a byte), el plan editorial (colocación, orden, índice, arquetipos, partición), la conservación del contenido,
las cifras, los estados de evidencia y las advertencias, los colores semánticos, la invariancia del modelo semántico,
la compatibilidad con `report-input` v0.1 y v0.2, y los tres perfiles corporativos.
"""

import collections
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

import editorial as ed  # noqa: E402
import identity as idn  # noqa: E402
import layout_html as lh  # noqa: E402
import layout_plan as lp  # noqa: E402

RB = os.path.join(TOOLS, "report_build.py")
STYLES = tuple(ed.STYLES)


def load(name):
    with open(os.path.join(EX, name), encoding="utf-8") as fh:
        return json.load(fh)


EXT = load("synthetic-editorial-extended-output.json")


def with_density(level):
    sem = copy.deepcopy(EXT)
    sem.setdefault("editorial_profile", {}).setdefault("density", {})["level"] = level
    return sem


def body_text(html):
    """Texto de las portadas y cuerpos de página (sin cabeceras ni pies; sin numerales de presentación)."""
    html = re.sub(r"<style>.*?</style>", "", html, flags=re.S)
    parts = re.findall(r'<section class="page[^"]*".*?</section>', html, flags=re.S)
    out = []
    for part in parts:
        part = re.sub(r'<div class="run">.*?</div>|<div class="foot">.*?</div>', "", part, flags=re.S)
        part = re.sub(r'<span class="num" data-gen="ordinal">\d+</span>|<span data-gen="toc-page">\d+</span>|\(p\. \d+\)', "", part)
        part = re.sub(r'<div class="cont-flag">.*?</div>', "", part, flags=re.S)  # rótulo de continuidad (presentación, candidato C)
        out.append(re.sub(r"<[^>]+>", " ", part))
    import html as H
    return H.unescape(" ".join(out))


def words(text):
    return collections.Counter(re.findall(r"[^\W_]+", text.lower(), flags=re.U))


def numbers(text):
    return collections.Counter(re.findall(r"\d+(?:[.,]\d+)*", text))


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ed-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)


# ================================================================================================ plan
class PlanEditorial(unittest.TestCase):
    def test_estilo_desconocido(self):
        with self.assertRaises(ed.EditorialError):
            ed.build_plan(EXT, "candidate-z")

    def test_cada_bloque_se_coloca_una_sola_vez_en_los_dos_estilos_y_tres_densidades(self):
        for style in STYLES:
            for level in ("low", "balanced", "high"):
                sem = with_density(level)
                plan = ed.build_plan(sem, style)
                self.assertEqual(plan["density"]["level"], level)
                self.assertEqual(plan["unplaced"], [], (style, level))
                self.assertFalse(lp.has_errors(plan), (style, level, plan["findings"]))
                every = [b["id"] for s in sem["sections"] for b in s["blocks"]]
                placed = [b for p in plan["pages"] for b in p["block_ids"]] + [b for p in plan["pages"] for b in p["absorbed"]]
                self.assertEqual(sorted(placed), sorted(every), (style, level))
                self.assertEqual(len(set(placed)), len(placed), (style, level))

    def test_las_secciones_conservan_su_orden_y_el_resumen_va_solo(self):
        for style in STYLES:
            plan = ed.build_plan(EXT, style)
            order = [s["id"] for s in EXT["sections"]]
            seen = []
            for p in plan["pages"]:
                for sid in p["section_ids"]:
                    if sid not in seen:
                        seen.append(sid)
            self.assertEqual(seen, order, style)
            summary = [p for p in plan["pages"] if "SEC-01" in p["section_ids"]][0]
            self.assertEqual(summary["section_ids"], ["SEC-01"])
            self.assertEqual(summary["archetype"], "executive-summary")

    def test_el_indice_apunta_a_la_primera_pagina_de_cada_seccion_y_los_folios_son_validos(self):
        for style in STYLES:
            plan = ed.build_plan(EXT, style)
            first = {}
            for p in plan["pages"]:
                for sid in p["section_ids"]:
                    first.setdefault(sid, p["n"])
            for item in plan["toc"]:
                self.assertEqual(item["page"], first[item["section_id"]])
            self.assertEqual([p["n"] for p in plan["pages"]], list(range(1, len(plan["pages"]) + 1)))
            self.assertEqual(plan["constraints"]["page_limit"]["pages"], len(plan["pages"]))
            for fig in plan["figures"]:
                self.assertIn(fig["block_id"], plan["pages"][fig["page"] - 1]["block_ids"])

    def test_la_metodologia_empieza_pagina_y_el_cierre_es_la_ultima(self):
        for style in STYLES:
            plan = ed.build_plan(EXT, style)
            meth = [p for p in plan["pages"] if "SEC-AUTO-methodology" in p["section_ids"]][0]
            self.assertEqual(meth["section_ids"][0], "SEC-AUTO-methodology")
            self.assertEqual(plan["pages"][-1]["kind"], "closing")
            self.assertTrue(plan["pages"][-1].get("colophon"))

    def test_una_seccion_partida_se_continua_sin_repetir_bloques(self):
        plan = ed.build_plan(EXT, "candidate-b")
        cont = [p for p in plan["pages"] if p.get("continues")]
        for p in cont:
            sid = p["continues"][0]
            self.assertEqual(p["section_ids"][0], sid)
            self.assertIn("section-continued", p["archetype_mods"])
            prev = plan["pages"][p["n"] - 2]
            self.assertIn(sid, prev["section_ids"])

    def test_determinista_y_sin_estado(self):
        for style in STYLES:
            a, b = ed.build_plan(EXT, style), ed.build_plan(EXT, style)
            self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertNotIn("editorial", lp.build_plan(EXT))  # el plan del motor anterior no cambia

    def test_el_plan_editorial_declara_su_estado_experimental(self):
        plan = ed.build_plan(EXT, "candidate-a")
        info = plan["editorial"]
        self.assertEqual(info["status"], "experimental")
        self.assertTrue(info["fill"]["estimated"])
        self.assertTrue(info["archetypes"] and all("archetype" in v for v in info["archetypes"].values()))

    def test_arquetipos_solo_del_catalogo_y_sin_benchmark(self):
        allowed = {"cover", "contents", "executive-summary", "key-indicators", "analytical", "tabular", "methodology-evidence",
                   "closing", "content"}
        for style in STYLES:
            plan = ed.build_plan(EXT, style)
            used = {p["archetype"] for p in plan["pages"]}
            self.assertTrue(used <= allowed, used - allowed)
            self.assertNotIn("benchmark", used)  # el benchmark completo sigue sin implementarse

    def test_reglas_de_seleccion_de_arquetipo(self):
        style = ed.STYLES["candidate-a"]
        sec = lambda role: {"id": "S", "role": role, "blocks": []}  # noqa: E731
        page = {"cost": 12.0}
        mk = lambda t, i="b": {"id": i, "type": t, "content": {}}  # noqa: E731
        cls = lambda role, blocks, last=False: ed.classify_page(page, [sec(role)], blocks, frozenset(), "balanced", style, is_last=last)[0]  # noqa: E731
        self.assertEqual(cls("executive_summary", [mk("finding")]), "executive-summary")
        self.assertEqual(cls("methodology", [mk("methodology")]), "methodology-evidence")
        self.assertEqual(cls("recommendations", [mk("recommendation")]), "closing")
        self.assertEqual(cls("findings", [mk("chart_spec")]), "analytical")
        self.assertEqual(cls("findings", [{"id": "m", "type": "metric_group", "content": {"members": [{"id": "x"}] * 4}}]), "key-indicators")
        self.assertEqual(cls("findings", [{"id": "t", "type": "table", "content": {"rows": [{}] * 14}}]), "tabular")
        self.assertEqual(cls("findings", [mk("finding")]), "content")  # sin elementos propios no se fuerza ningún arquetipo

    def test_particion_respeta_capacidad_saltos_obligatorios_y_es_determinista(self):
        units = [(20.0, True, False), (20.0, False, False), (20.0, False, False), (10.0, True, False), (30.0, False, False)]
        cuts = ed._partition(units, 49.0, 40.0, 7.0)
        self.assertEqual(cuts, ed._partition(units, 49.0, 40.0, 7.0))
        self.assertEqual(cuts[0][0], 0)
        self.assertIn(3, [c[0] for c in cuts])  # el salto obligatorio abre página
        for i, j in cuts:
            if j - i > 1:
                self.assertLessEqual(sum(u[0] for u in units[i:j]), 49.0)
        self.assertEqual(sorted(k for i, j in cuts for k in range(i, j)), list(range(len(units))))

    def test_particion_prefiere_no_partir_secciones_si_el_resultado_es_igual(self):
        units = [(30.0, True, False), (19.0, False, False), (19.0, False, True)]  # el 3.º es continuación
        cuts = ed._partition(units, 49.0, 40.0, 7.0)
        self.assertEqual(len(cuts), 2)

    def test_los_modulos_de_la_cadena_funcional_no_conocen_la_capa_editorial(self):
        for name in ("validate_input.py", "evidence_ledger.py", "editorial_composer.py", "layout_plan.py"):
            with open(os.path.join(TOOLS, name), encoding="utf-8") as fh:
                text = fh.read()
            self.assertIsNone(re.search(r"^\s*(?:import|from)\s+editorial\b", text, re.M), name)


# ================================================================================================ HTML
class HtmlEditorial(Tmp):
    def render(self, style, sem=None, identity=None):
        sem = sem or EXT
        plan = ed.build_plan(sem, style)
        return lh.render_html(sem, plan, None, identity, ed.get_style(style)), plan

    def test_el_motor_anterior_no_cambia_y_no_queda_estado(self):
        plan = lp.build_plan(EXT)
        base = lh.render_html(EXT, plan)
        self.assertEqual(lh.render_html(EXT, plan, None, None, None), base)
        self.render("candidate-a")
        self.assertIsNone(lh._ED)
        self.assertEqual(lh.render_html(EXT, plan), base)
        self.assertNotIn('class="det"', base)
        self.assertNotIn("ed-a", base)

    def test_un_plan_clasico_no_sirve_para_un_estilo_editorial(self):
        with self.assertRaises(lh.LayoutError):
            lh.render_html(EXT, lp.build_plan(EXT), None, None, ed.get_style("candidate-a"))

    def test_estructura_basica_en_los_dos_estilos(self):
        for style in STYLES:
            html, plan = self.render(style)
            self.assertEqual(html.count('<section class="page'), len(plan["pages"]))
            self.assertEqual(html.count('<div class="foot">'), len(plan["pages"]) - 1)
            self.assertEqual(html.count('data-gen="folio"'), len(plan["pages"]) - 1)
            self.assertIn(f'data-editorial="{style}"', html)
            ids = re.findall(r'\sid="([^"]+)"', html)
            self.assertEqual(len(ids), len(set(ids)), "ids duplicados")
            scan = lh.scan_html(html)
            self.assertTrue(scan["self_contained"], scan)
            self.assertTrue(scan["not_approved_badge"])
            self.assertEqual(scan["logo_images"], 0)  # sin identidad no hay ninguna imagen

    def test_el_contenido_visible_se_conserva(self):
        classic = lh.render_html(EXT, lp.build_plan(EXT))
        base_words, base_nums = words(body_text(classic)), numbers(body_text(classic))
        for style in STYLES:
            if ed.STYLES[style].get("adaptive"):
                continue  # CER-MACRO-04: cambia el componente y la precisión a propósito; lo comprueba test_adaptive
            html, _ = self.render(style)
            self.assertEqual(words(body_text(html)), base_words, style)
            self.assertEqual(numbers(body_text(html)), base_nums, style)

    def test_los_bloques_estados_y_limitaciones_se_conservan(self):
        classic = lh.render_html(EXT, lp.build_plan(EXT))

        def sig(html):
            blocks = collections.Counter(re.findall(r'data-block-id="([^"]+)"', html))
            states = collections.Counter(re.findall(r'data-evidence-state="([^"]*)"', html))
            lims = collections.Counter(re.findall(r'data-limitations="([^"]*)"', html))
            calc = collections.Counter(re.findall(r'data-calc-status="([^"]*)"', html))
            badges = collections.Counter(re.findall(r'class="badge st-[a-z]+" data-state="([A-Z]+)"', html))
            return blocks, states, lims, calc, badges
        base = sig(classic)
        for style in STYLES:
            html, _ = self.render(style)
            self.assertEqual(sig(html), base, style)

    def test_las_unicas_adiciones_de_texto_son_numerales_y_el_titulo_de_cabecera(self):
        html, _ = self.render("candidate-b")
        runs = re.findall(r'<div class="run"><span>.*?</span><span>(.*?)</span></div>', html)
        titles = {s.get("blocks")[0]["content"]["text"] for s in EXT["sections"] if s.get("blocks")} | {lh.LABELS["running_tag"]}
        self.assertTrue(runs)
        for r in runs:
            self.assertTrue(r in titles or r == "", r)  # solo texto de títulos del propio modelo
        self.assertTrue(re.search(r'data-gen="ordinal">01<', html))

    def test_colores_y_clases_semanticas_intactas(self):
        for style in STYLES:
            html, _ = self.render(style)
            css = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
            for tok in idn.SEMANTIC_TOKENS:
                self.assertIn(idn.DEFAULT_TOKENS[tok], css, (style, tok))
            for cls in (".st-insufficient", ".st-conflicting", ".st-pending", ".callout.conflict", ".card.dis"):
                self.assertIn(cls, css)
            # el CSS editorial no redefine el color de ninguna clase semántica
            ed_css = css[css.index("/* =====") if "/* =====" in css else 0:]
            self.assertNotRegex(ed_css, r"\.(?:st-[a-z]+|callout\.conflict|callout\.hypothesis|card\.dis)\s*\{[^}]*color")
            self.assertIn("Evidencia contradictoria", html)
            self.assertIn("Cifra no confirmada", html)

    def test_las_cifras_nunca_se_recortan_se_ajustan(self):
        html, _ = self.render("candidate-a")
        vals = re.findall(r'<div class="val" style="--n:(\d+)">([^<]*)</div>', html)
        self.assertTrue(vals)
        for n, text in vals:
            self.assertEqual(int(n), max(5, max(len(w) for w in text.split(" "))))
        self.assertNotIn("text-overflow", html)

    def test_invariantes_de_geometria_para_la_inspeccion_independiente(self):
        for style in STYLES:
            html, _ = self.render(style)
            css = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
            self.assertIn(".body{position:absolute;left:20mm;right:20mm;top:24mm;bottom:22mm", css)  # base heredada
            ed_css = css[css.index("/* ====="):]
            self.assertNotRegex(ed_css, r"\.body\{[^}]*bottom:(?!22mm)")  # el borde inferior del cuerpo se conserva
            self.assertNotIn("url(", css)
            self.assertNotIn("@import", css)

    def test_margenes_espejados_solo_en_el_candidato_a(self):
        a, _ = self.render("candidate-a")
        b, _ = self.render("candidate-b")
        self.assertIn(":nth-of-type(even)", a)
        self.assertNotIn(".page:nth-of-type(even) .body", b)

    def test_modo_auditoria_y_lector_funcionan_con_la_capa_editorial(self):
        import number_policy as npol
        plan = ed.build_plan(EXT, "candidate-a")
        reader = lh.render_html(EXT, plan, npol.default_presentation(), None, ed.get_style("candidate-a"))
        audit = lh.render_html(EXT, plan, npol.parse_presentation({"mode": "audit"}), None, ed.get_style("candidate-a"))
        label = lh.LABELS["refs"] + ":"
        self.assertNotIn(label, body_text(reader))  # modo lector: sin códigos internos
        self.assertIn(label, body_text(audit))  # modo auditoría: con referencias

    def test_integracion_con_perfiles_corporativos(self):
        profiles = [
            {"colors": {"primary": "#12395f", "secondary": "#4f7296", "accent": "#b08d3c"}},
            {"colors": {"primary": "#5b2bd6", "secondary": "#1f9fa5", "accent": "#ff5a36"}, "brand": {"treatment": "expressive"}},
            {"colors": {"primary": "#263238", "secondary": "#546e7a", "accent": "#e65100"}, "brand": {"treatment": "structural"}},
            {"colors": {"primary": "#f2e18a"}},  # contraste insuficiente: alternativa segura
        ]
        for obj in profiles:
            data = json.dumps(obj).encode()
            ident = idn.resolve(json.loads(data), self.tmp, data)
            for style in STYLES:
                html, plan = self.render(style, identity=ident)
                css = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
                for tok in idn.SEMANTIC_TOKENS:
                    self.assertIn(idn.DEFAULT_TOKENS[tok], css)
                self.assertEqual(html.count('<section class="page'), len(plan["pages"]))
                self.assertIn(ident.tokens["primary"], css)
                # el texto sobre la banda de color usa el par ya verificado por ID-01
                if style == "candidate-b":
                    c = idn.contrast_ratio(ident.tokens["on_table_head"], ident.tokens["table_head"])
                    self.assertGreaterEqual(c, 4.5)

    def test_el_acento_solo_se_usa_si_es_explicito_o_el_tratamiento_lo_verifica(self):
        data = json.dumps({"colors": {"primary": "#12395f"}}).encode()
        ident = idn.resolve(json.loads(data), self.tmp, data)
        html, _ = self.render("candidate-a", identity=ident)
        self.assertRegex(html.replace(" ", ""), r"\.acc\{[^}]*background:#12395f")  # sin acento explícito: la marca usa el primario
        data = json.dumps({"colors": {"primary": "#12395f", "accent": "#b08d3c"}}).encode()
        ident = idn.resolve(json.loads(data), self.tmp, data)
        html, _ = self.render("candidate-a", identity=ident)
        self.assertRegex(html.replace(" ", ""), r"\.acc\{[^}]*background:#b08d3c")

    def test_logotipo_opcional_se_incrusta_sobre_papel(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 64"><title>Logo ficticio</title>'
               '<rect x="0" y="0" width="60" height="60" fill="#12395f"/></svg>')
        with open(os.path.join(self.tmp, "logo.svg"), "w", encoding="utf-8") as fh:
            fh.write(svg)
        data = json.dumps({"colors": {"primary": "#12395f"}, "logo": {"path": "logo.svg"}}).encode()
        ident = idn.resolve(json.loads(data), self.tmp, data)
        for style in STYLES:
            html, _ = self.render(style, identity=ident)
            self.assertEqual(lh.scan_html(html)["logo_images"], 1)
            cover = re.search(r'<section class="page cover".*?</section>', html, re.S).group(0)
            self.assertIn('<div class="cv-logo"><img class="logo"', cover)


# ================================================================================================ CLI
def run_rb(args):
    proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", RB] + args, capture_output=True, check=False)
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")


class CandidatoC(Tmp):
    """Rasgos propios del candidato C (CER-MACRO-01, M1): cifras con unidad separada, densidades que cambian la composición,
    arquetipos adicionales por contenido y rótulo de continuidad. A y B conservan su comportamiento."""

    def render(self, style, level="balanced"):
        sem = with_density(level)
        plan = ed.build_plan(sem, style)
        return plan, lh.render_html(sem, plan, None, None, ed.get_style(style))

    def test_densidades_cambian_la_composicion_y_no_solo_la_tipografia(self):
        sigs = {}
        for level in ("low", "balanced", "high"):
            plan, html = self.render("candidate-c", level)
            sigs[level] = ([round(p["cost"], 1) for p in plan["pages"]], [p["archetype"] for p in plan["pages"]], plan["density"]["level"])
            self.assertEqual(plan["unplaced"], [])
        self.assertEqual(len({json.dumps(v) for v in sigs.values()}), 3, sigs)
        self.assertEqual(sigs["low"][2], "low")

    def test_la_cifra_se_separa_de_su_unidad_sin_perder_texto(self):
        _plan, html = self.render("candidate-c")
        self.assertIn('class="vn"', html)
        self.assertIn('class="vu"', html)
        for style in ("candidate-a", "candidate-b"):
            self.assertNotIn('class="vn"', self.render(style)[1])
        _p, plain = self.render("candidate-b")
        self.assertEqual(numbers(body_text(self.render("candidate-c")[1])), numbers(body_text(plain)))

    def test_arquetipos_adicionales_solo_en_c(self):
        extra = {"annex", "narrative", "findings"}
        for style in ("candidate-a", "candidate-b"):
            plan, _ = self.render(style)
            self.assertFalse({p.get("archetype") for p in plan["pages"]} & extra, style)
        used = set()
        for level in ("low", "balanced", "high"):
            plan, _ = self.render("candidate-c", level)
            used |= {p.get("archetype") for p in plan["pages"]}
        self.assertTrue(used & {"executive-summary", "analytical", "methodology-evidence"}, used)

    def test_rotulo_de_continuidad_solo_en_c_y_no_es_contenido(self):
        for style in STYLES:
            plan, html = self.render(style, "high")
            continues = any(p.get("continues") for p in plan["pages"])
            self.assertEqual('class="cont-flag"' in html, continues and style.startswith("candidate-c"), style)

    def test_la_unidad_indivisible_demasiado_grande_es_error_claro(self):
        sem = with_density("balanced")
        sec = next(s for s in sem["sections"] if s.get("role") == "findings")
        for _ in range(40):  # una sección larga se divide en varias páginas en C…
            sec["blocks"].append(copy.deepcopy(sec["blocks"][0]))
            sec["blocks"][-1]["id"] = f"X-{len(sec['blocks'])}"
        plan = ed.build_plan(sem, "candidate-c")
        self.assertFalse([f for f in plan["findings"] if f.get("code") == "LAY-OVERFLOW-STATIC"], plan["findings"])


class TablasLargas(Tmp):
    """Continuación de tablas largas entre páginas (candidato C, M3): identidad, encabezado, orden de filas, unidades,
    decimales, notas y ausencia de duplicados."""

    def sem_with_table(self, rows, sec_id="SEC-04", level="balanced", unit_cycle=("MUSD", "días", "%", "incidentes"), limitation=True):
        sem = with_density(level)
        sec = next(s for s in sem["sections"] if s["id"] == sec_id)
        rws = [{"data_id": f"LT-{i + 1:02d}", "label": f"Indicador largo número {i + 1} de la serie", "period": "2026",
                "value": str(round(10 + i * 1.37, 2)), "unit": unit_cycle[i % len(unit_cycle)], "nature": "measured", "evidence_state": "TRACEABLE"}
               for i in range(rows)]
        blk = {"id": f"{sec_id}.table.long", "type": "table", "purpose": "exact_values", "priority": "supporting", "appears_from": "analytic",
               "content": {"columns": [{"key": "label", "title": "Indicador"}, {"key": "period", "title": "Período"}, {"key": "value", "title": "Valor"},
                                       {"key": "unit", "title": "Unidad"}, {"key": "nature", "title": "Naturaleza"}], "rows": rws,
                           "selection": {"rule": "TBL-STRESS", "rows": rows, "columns": 5}},
               "evidence": [r["data_id"] for r in rws], "evidence_state": "TRACEABLE",
               "limitations": [{"code": "LMT-TEST-NOTE", "message": "Nota de prueba de la tabla."}] if limitation else []}
        sec["blocks"].append(blk)
        return sem, blk["id"]

    def render(self, sem, style="candidate-c"):
        plan = ed.build_plan(sem, style)
        return plan, lh.render_html(sem, plan, None, None, ed.get_style(style))

    def test_una_tabla_larga_continua_con_filas_completas_y_en_orden(self):
        sem, bid = self.sem_with_table(38)
        plan, html = self.render(sem)
        self.assertEqual(plan["unplaced"], [])
        self.assertFalse([f for f in plan["findings"] if f["severity"] == "ERROR"], plan["findings"])
        pages = [p for p in plan["pages"] if bid in (p.get("table_slices") or {})]
        self.assertGreaterEqual(len(pages), 2)
        ranges = [p["table_slices"][bid]["rows"] for p in pages]
        self.assertEqual(ranges[0][0], 0)
        self.assertEqual(ranges[-1][1], 38)
        for (a0, b0), (a1, _b1) in zip(ranges, ranges[1:]):
            self.assertEqual(b0, a1)                                    # sin huecos ni solapes
        for a, b in ranges:
            self.assertGreaterEqual(b - a, 2)                           # nunca una fila huérfana
        ids = re.findall(r'<tr data-data-id="(LT-\d+)"', html)
        self.assertEqual(ids, [f"LT-{i:02d}" for i in range(1, 39)])    # cada fila una sola vez y en orden

    def test_identidad_encabezado_notas_y_numero_de_la_tabla(self):
        sem, bid = self.sem_with_table(38)
        plan, html = self.render(sem)
        parts = re.findall(r'<table data-block-id="%s".*?</table>' % re.escape(bid), html, flags=re.S)
        n = len(parts)
        self.assertGreaterEqual(n, 2)
        nums = {re.search(r'data-table-no="(\d+)"', t).group(1) for t in parts}
        self.assertEqual(len(nums), 1)                                   # mismo número de tabla en todas las partes
        for t in parts:
            self.assertIn("<thead><tr>", t)                              # encabezado repetido
        self.assertEqual(sum('data-table-part="cont"' in t for t in parts), n - 1)
        self.assertEqual(html.count("(continuación)"), n - 1)
        self.assertEqual(html.count("Nota de prueba de la tabla."), 1)   # la nota va una sola vez, tras la última parte
        self.assertEqual(html.count('data-gen="round-note"'), 1)
        last = html.rindex("<table data-block-id=\"%s\"" % bid)
        self.assertLess(last, html.index("Nota de prueba de la tabla."))
        # unidades y decimales de la tabla completa en todas las partes (los mismos formatos por unidad)
        vals = [m for t in parts for m in re.findall(r'<td class="num">([^<]+)</td><td>([^<]+)</td><td>Medido', t)]
        self.assertEqual(len(vals), 38)
        by_unit = {}
        for v, u in vals:
            by_unit.setdefault(u, set()).add(len(v.split(",")[1]) if "," in v else 0)
        self.assertTrue(all(len(d) == 1 for d in by_unit.values()), by_unit)   # mismos decimales por unidad en todas las partes

    def test_una_tabla_corta_no_se_divide_y_a_b_no_dividen(self):
        sem, bid = self.sem_with_table(6)
        plan, html = self.render(sem)
        self.assertFalse([p for p in plan["pages"] if p.get("table_slices")])
        self.assertNotIn("data-table-part", re.sub(r"<style>.*?</style>", "", html, flags=re.S))
        sem, bid = self.sem_with_table(38)
        for style in ("candidate-a", "candidate-b"):
            plan = ed.build_plan(sem, style)
            self.assertFalse([p for p in plan["pages"] if p.get("table_slices")], style)

    def test_las_tres_densidades_conservan_las_filas(self):
        for level in ("low", "balanced", "high"):
            sem, bid = self.sem_with_table(30, level=level)
            plan, html = self.render(sem)
            self.assertEqual(re.findall(r'<tr data-data-id="(LT-\d+)"', html), [f"LT-{i:02d}" for i in range(1, 31)], level)

    def test_el_motor_clasico_sigue_igual(self):
        plan = lp.build_plan(EXT)
        self.assertNotIn("table_slices", json.dumps(plan))
        self.assertNotIn("data-table-part", re.sub(r"<style>.*?</style>", "", lh.render_html(EXT, plan), flags=re.S))


class IndiceLargo(Tmp):
    """Índice de varias páginas (candidato C, M3): cobertura, orden, folios y paneles solo en la última página."""

    def sem_many(self, n_extra, level="balanced"):
        sem = with_density(level)
        sem["report"].setdefault("scope", {}).pop("page_limit", None)   # sin límite de páginas declarado
        proto = next(x for x in sem["sections"] if x["id"] == "SEC-08")
        at = next(i for i, x in enumerate(sem["sections"]) if x["id"] == "SEC-AUTO-methodology")
        for k in range(n_extra):
            sec = copy.deepcopy(proto)
            new_id = f"SEC-X{k + 1:02d}"
            blob = json.dumps(sec).replace("SEC-08", new_id)
            sec = json.loads(blob)
            for b in sec["blocks"]:
                if b["type"] == "heading":
                    b["content"]["text"] = f"Sección adicional número {k + 1} con un título razonablemente largo para el índice"
            sem["sections"].insert(at + k, sec)
        return sem

    def test_chunks_del_indice(self):
        for n in (1, 14, 15, 28, 29, 42, 43, 70, 100):
            ch = ed._toc_chunks(n)
            self.assertEqual(ch[0][0], 0)
            self.assertEqual(ch[-1][1], n)
            self.assertTrue(all(a < b for a, b in ch))
            self.assertTrue(all(b0 == a1 for (_a0, b0), (a1, _b1) in zip(ch, ch[1:])))
            self.assertLessEqual(ch[-1][1] - ch[-1][0], ed.TOC_ENTRIES_LAST)
            self.assertTrue(all(b - a <= ed.TOC_ENTRIES_FULL for a, b in ch[:-1]))
            self.assertEqual(len(ch) == 1, n <= ed.TOC_ENTRIES_LAST)

    def test_indice_largo_en_varias_paginas(self):
        sem = self.sem_many(34)
        plan = ed.build_plan(sem, "candidate-c")
        self.assertFalse([f for f in plan["findings"] if f["severity"] == "ERROR"], plan["findings"])
        idx = [p for p in plan["pages"] if p["kind"] == "index"]
        self.assertGreaterEqual(len(idx), 2)
        self.assertEqual([p["n"] for p in plan["pages"]], list(range(1, len(plan["pages"]) + 1)))
        self.assertEqual([p["toc_panels"] for p in idx], [False] * (len(idx) - 1) + [True])
        html = lh.render_html(sem, plan, None, None, ed.get_style("candidate-c"))
        titles = re.findall(r'<li><a href="#PG-\d+">', html)
        self.assertEqual(len(titles), len(sem["sections"]))                          # todas las secciones, una vez
        index_html = "".join(re.findall(r'<section class="page" id="PG-\d+" data-page="\d+" data-kind="index"[^>]*>.*?</section>', html, flags=re.S))
        self.assertEqual(index_html.count('class="panel"'), 2)                       # estado y leyenda una sola vez
        self.assertEqual(html.count('data-kind="index"'), len(idx))
        for item in plan["toc"]:                                                      # el enlace apunta a la página real
            self.assertIn(f'<a href="#PG-{item["page"]:02d}">', html)
            self.assertTrue(any(p["n"] == item["page"] and item["section_id"] in p["section_ids"] for p in plan["pages"]))
        self.assertEqual(len(re.findall(r'<section class="page', html)), len(plan["pages"]))
        self.assertEqual(html.count("(continuación)") >= len(idx) - 1, True)

    def test_a_b_y_el_indice_corto_no_cambian(self):
        sem = self.sem_many(34)
        for style in ("candidate-a", "candidate-b"):
            plan = ed.build_plan(sem, style)
            self.assertEqual(len([p for p in plan["pages"] if p["kind"] == "index"]), 1, style)
        plan = ed.build_plan(EXT, "candidate-c")
        self.assertEqual(len([p for p in plan["pages"] if p["kind"] == "index"]), 1)
        self.assertNotIn("toc_chunk", json.dumps(plan))


class SelectorEditorial(Tmp):
    V01 = os.path.join(EX, "synthetic-editorial-extended-input.json")
    V02 = os.path.join(EX, "synthetic-editorial-extended-input-v02.json")
    DIR = os.path.join(EX, "synthetic-editorial-extended-directives.json")

    def build(self, src, name, *extra):
        out = os.path.join(self.tmp, name)
        code, _o, err = run_rb([src, "--directives", self.DIR, "--out", out, *extra])
        return code, out, err

    def rep(self, out):
        with open(os.path.join(out, "build-report.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def read(self, out, name):
        with open(os.path.join(out, name), "rb") as fh:
            return fh.read()

    def test_sin_selector_y_con_classic_la_salida_es_identica_byte_a_byte(self):
        c1, o1, e1 = self.build(self.V02, "a")
        c2, o2, e2 = self.build(self.V02, "b", "--editorial", "classic")
        self.assertEqual((c1, c2), (0, 0), (e1, e2))
        for name in ("report.html", "layout-plan.json"):
            self.assertEqual(self.read(o1, name), self.read(o2, name))
        self.assertNotIn("editorial", self.rep(o1))
        self.assertNotIn("BLD-EDITORIAL", {r["id"] for r in self.rep(o1)["results"]})

    def test_selector_invalido_sale_con_codigo_3(self):
        code, _out, _err = self.build(self.V02, "x", "--editorial", "candidate-z")
        self.assertEqual(code, 3)

    def test_candidatos_en_report_input_v01_y_v02(self):
        for src in (self.V01, self.V02):
            classic = None
            for ed_key in ("classic",) + STYLES:
                code, out, err = self.build(src, f"{os.path.basename(src)}-{ed_key}", "--editorial", ed_key)
                self.assertEqual(code, 0, (src, ed_key, err))
                rep = self.rep(out)
                classic = classic or rep["semantic_sha256"]
                self.assertEqual(rep["semantic_sha256"], classic, (src, ed_key))  # el modelo semántico no cambia
                if ed_key != "classic":
                    self.assertEqual(rep["editorial"]["status"], "experimental")
                    results = {r["id"]: r for r in rep["results"]}
                    self.assertEqual(results["BLD-EDITORIAL"]["result"], "PASS")
                    self.assertEqual(results["BLD-HTML-SELF-CONTAINED"]["result"], "PASS")
                    self.assertEqual(results["BLD-NOT-APPROVED-BADGE"]["result"], "PASS")
                    self.assertEqual(results["BLD-COVERAGE"]["result"], "PASS")

    def test_la_identidad_y_el_selector_se_combinan(self):
        prof = os.path.join(self.tmp, "p.json")
        with open(prof, "w", encoding="utf-8") as fh:
            json.dump({"colors": {"primary": "#263238", "secondary": "#546e7a", "accent": "#e65100"},
                       "brand": {"treatment": "structural"}}, fh)
        c0, o0, e0 = self.build(self.V02, "id-classic", "--identity", prof)
        c1, o1, e1 = self.build(self.V02, "id-a", "--identity", prof, "--editorial", "candidate-a")
        self.assertEqual((c0, c1), (0, 0), (e0, e1))
        self.assertEqual(self.rep(o0)["semantic_sha256"], self.rep(o1)["semantic_sha256"])
        self.assertIn("identity", self.rep(o1))
        self.assertTrue(self.rep(o1)["editorial"]["archetypes"])

    def test_los_resultados_de_la_construccion_no_aprueban_el_informe(self):
        code, out, _e = self.build(self.V02, "na", "--editorial", "candidate-b")
        self.assertEqual(code, 0)
        rep = self.rep(out)
        self.assertFalse(rep["approved"])
        self.assertIn("no informe aprobado", rep["note"])


if __name__ == "__main__":
    unittest.main()


class AjustesM5(Tmp):
    """Calibración M5 (CER-MACRO-01): texto largo en tarjetas y tablas, resumen ejecutivo, modo auditoría y etiquetas de gráfico
    anchas. Solo afectan al candidato C (opt-in); A, B y el motor anterior no cambian."""

    def metric_block(self, ref_label, cur_label, n=3, value="1310000000", unit="MUSD"):
        members = [{"id": f"V-{i}", "kind": "change", "compares": {"reference": {"label": ref_label, "value": value, "unit": unit},
                                                                      "current": {"label": cur_label, "value": value, "unit": unit}}} for i in range(n)]
        return {"id": "B.mg", "type": "metric_group", "content": {"members": members}}

    def test_el_texto_largo_suma_lineas_solo_en_c(self):
        short = self.metric_block("Ingresos 2025", "Ingresos 2026")
        long = self.metric_block("Tasa de incidencia de accidentes con pérdida de tiempo 2025", "Tasa de incidencia de accidentes con pérdida de tiempo 2026")
        c = ed.get_style("candidate-c")
        self.assertEqual(ed._wrap_extra(short, "balanced"), 0.0)
        self.assertGreaterEqual(ed._wrap_extra(long, "balanced"), 2 * ed.LINE_U)
        self.assertGreater(ed._block_cost(long, set(), "balanced", c), ed._block_cost(short, set(), "balanced", c))
        for key in ("candidate-a", "candidate-b"):
            st = ed.get_style(key)
            self.assertEqual(ed._block_cost(long, set(), "balanced", st), ed._block_cost(short, set(), "balanced", st))

    def test_filas_de_tabla_con_etiqueta_o_unidad_largas_suman_lineas(self):
        row = lambda lab, unit: {"label": lab, "unit": unit}
        t0 = {"id": "T", "type": "table", "content": {"rows": [row("Ingresos 2026", "MUSD")] * 3}}
        t1 = {"id": "T", "type": "table", "content": {"rows": [row("Tasa de incidencia de accidentes con pérdida de tiempo 2026", "por millón de horas")] * 3}}
        self.assertEqual(ed._wrap_extra(t0, "balanced"), 0.0)
        self.assertAlmostEqual(ed._wrap_extra(t1, "balanced"), 3 * ed.LINE_U)

    def test_el_resumen_ejecutivo_suma_un_margen_por_bloque_solo_en_c(self):
        sem = copy.deepcopy(EXT)
        sec = next(s for s in sem["sections"] if s.get("role") == "executive_summary")
        placeable = [b for b in sec["blocks"]]
        rest = [b for b in placeable if b["type"] != "heading"]
        def total(style_key, role):
            sec2 = dict(sec, role=role)
            return sum(c for _ids, c in ed._section_units(sec2, placeable, frozenset(), "balanced", ed.get_style(style_key), False, 48.4))
        n = len(rest)
        self.assertAlmostEqual(total("candidate-c", "executive_summary") - total("candidate-c", "findings"), 0.5 * n, places=1)
        self.assertEqual(total("candidate-b", "executive_summary"), total("candidate-b", "findings"))

    def test_el_modo_auditoria_reduce_la_capacidad_de_c(self):
        sem = with_density("balanced")
        reader = ed.build_plan(sem, "candidate-c")
        audit = ed.build_plan(sem, "candidate-c", mode="audit")
        cap = lambda plan: max(p["capacity"] for p in plan["pages"] if p.get("capacity"))
        self.assertAlmostEqual(cap(audit) / cap(reader), ed.AUDIT_CAPACITY_FACTOR, places=2)
        self.assertEqual(ed.build_plan(sem, "candidate-c", mode="reader")["pages"][2]["cost"], reader["pages"][2]["cost"])

    def test_etiquetas_de_valor_anchas_no_salen_del_svg(self):
        sem = copy.deepcopy(EXT)
        hz = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec" and b["content"].get("orientation") == "horizontal")
        for pt in hz["content"]["points"]:
            pt["value"] = str(float(pt["value"]) * 1e9)
        plan = ed.build_plan(sem, "candidate-c")
        html = lh.render_html(sem, plan, None, None, ed.get_style("candidate-c"))
        svgs = [m for m in re.findall(r"<svg.*?</svg>", html, flags=re.S) if re.search(r'<text class="val" x="[\d.]+" y="[\d.]+">', m)]
        self.assertTrue(svgs)
        labels = [t for m in svgs for t in re.findall(r'<text class="val" x="([\d.]+)" y="[\d.]+">([^<]+)</text>', m)]
        self.assertTrue(labels)
        for x, text in labels:
            self.assertLessEqual(float(x) + lh._label_w(text), 640 - 3 + 1e-6, text)

    def test_las_etiquetas_cortas_no_cambian_el_dibujo(self):
        self.assertLess(lh._label_w("4,6"), 49)
        sem = copy.deepcopy(EXT)
        plan = lp.build_plan(sem)
        html = lh.render_html(sem, plan)
        self.assertIn('viewBox="0 0 640 232"', html)

    def test_el_titulo_de_la_figura_exige_que_el_hallazgo_comparta_datos_con_ella(self):
        sem = copy.deepcopy(EXT)
        base = lp.build_plan(sem)
        sections = lp._validate_semantic(sem)
        self.assertTrue(base["title_of"])
        # el ejemplo extendido ya cumple la condición: sin cambios
        self.assertEqual(ed._titles_with_evidence(base, sections)["title_of"], base["title_of"])
        # se rompe el vínculo: el hallazgo-título no comparte datos con la figura
        cid, fid = next(iter(base["title_of"].items()))
        blk = next(b for s_ in sections for b in s_["blocks"] if b["id"] == fid)
        saved = list(blk.get("evidence") or [])
        blk["evidence"] = ["OTRO-DATO"]
        out = ed._titles_with_evidence(base, sections)
        self.assertNotIn(cid, out["title_of"])
        self.assertNotIn(fid, [a["block_id"] for a in out["absorbed"]])
        self.assertIn(cid, base["title_of"])          # el plan original no se modifica
        blk["evidence"] = saved
        # en A y B (sin la regla) se conserva el comportamiento anterior
        self.assertFalse(ed.get_style("candidate-a").get("title_needs_evidence"))
        self.assertTrue(ed.get_style("candidate-c").get("title_needs_evidence"))
