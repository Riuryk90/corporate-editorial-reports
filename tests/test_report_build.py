"""Pruebas de integración de `tools/report_build.py` (FUNC-05.1, [PROPUESTO], preliminar).

Solo biblioteca estándar (`unittest`). Ejecutan la CLI real como subproceso
(JSON → FUNC-02 → FUNC-03 → FUNC-04 → plan → HTML). Los únicos archivos que se
crean viven en directorios temporales del sistema y se borran al terminar.
"""

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
EX = os.path.join(ROOT, "examples")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import layout_plan  # noqa: E402
import report_build  # noqa: E402

CLI = os.path.join(TOOLS, "report_build.py")
EXT_IN = os.path.join(EX, "synthetic-editorial-extended-input.json")
EXT_DIR = os.path.join(EX, "synthetic-editorial-extended-directives.json")
BASE_IN = os.path.join(EX, "synthetic-report-input.json")
GOLD_PLAN = os.path.join(EX, "synthetic-extended-layout-plan.json")
GOLD_HTML = os.path.join(EX, "synthetic-extended-report.html")
OUTPUTS = ("build-report.json", "layout-plan.json", "report.html")


def run(args, stdin=None):
    proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", CLI] + args, input=stdin,
                          capture_output=True, check=False)
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="rb-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def out(self, name="out"):
        return os.path.join(self.tmp, name)


class Success(Base):
    def test_extendido_genera_los_tres_archivos(self):
        out = self.out()
        code, stdout, stderr = run([EXT_IN, "--directives", EXT_DIR, "--out", out])
        self.assertEqual(code, 0, stderr)
        self.assertEqual(sorted(os.listdir(out)), sorted(OUTPUTS))
        report = json.loads(stdout)
        self.assertEqual(report, json.loads(read(os.path.join(out, "build-report.json")).decode("utf-8")))

    def test_build_report_contenido(self):
        out = self.out()
        run([EXT_IN, "--directives", EXT_DIR, "--out", out])
        rep = json.loads(read(os.path.join(out, "build-report.json")).decode("utf-8"))
        self.assertEqual(rep["status"], "html_generated")
        self.assertIs(rep["approved"], False)
        self.assertEqual(rep["layout"]["pages"], 8)
        self.assertEqual(rep["layout"]["figures"], 4)
        self.assertEqual(rep["layout"]["unplaced_blocks"], 0)
        self.assertEqual(rep["layout"]["findings"], [])
        results = {r["id"]: r["result"] for r in rep["results"]}
        self.assertEqual(results, {
            "BLD-COVERAGE": "PASS", "BLD-PAGE-LIMIT": "PASS", "BLD-HTML-SELF-CONTAINED": "PASS", "BLD-CONSERVATION": "PASS",
            "BLD-NOT-APPROVED-BADGE": "PASS", "BLD-OVERFLOW-MEASURED": "NOT_TESTED", "BLD-PDF": "NOT_TESTED",
            "BLD-A4-TOLERANCE": "NOT_TESTED"})
        for r in rep["results"]:
            self.assertIn(r["result"], ("PASS", "FAIL", "BLOCKED", "NOT_TESTED", "N/A"))
        self.assertEqual(rep["inputs"]["input_sha256"], sha(read(EXT_IN)))
        self.assertEqual(rep["inputs"]["directives_sha256"], sha(read(EXT_DIR)))
        for name in ("layout-plan.json", "report.html"):
            self.assertEqual(rep["outputs"][name]["sha256"], sha(read(os.path.join(out, name))))
        self.assertEqual(rep["stages"]["validator"]["delivery_readiness"]["approved"], False)
        self.assertEqual(rep["stages"]["ledger"]["by_traceability_status"]["VERIFIED"], 0)
        self.assertEqual(rep["layout"]["page_size"]["tolerance_status"], "provisional")

    def test_salida_identica_a_los_archivos_de_oro(self):
        out = self.out()
        run([EXT_IN, "--directives", EXT_DIR, "--out", out])
        self.assertEqual(read(os.path.join(out, "layout-plan.json")), read(GOLD_PLAN))
        self.assertEqual(read(os.path.join(out, "report.html")), read(GOLD_HTML))

    def test_a11_dos_construcciones_son_identicas(self):
        a, b = self.out("a"), self.out("b")
        run([EXT_IN, "--directives", EXT_DIR, "--out", a])
        run([EXT_IN, "--directives", EXT_DIR, "--out", b])
        for name in OUTPUTS:
            self.assertEqual(read(os.path.join(a, name)), read(os.path.join(b, name)), name)

    def test_salida_utf8_sin_bom_y_fin_de_linea_lf(self):
        out = self.out()
        run([EXT_IN, "--directives", EXT_DIR, "--out", out])
        for name in OUTPUTS:
            data = read(os.path.join(out, name))
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), name)
            self.assertNotIn(b"\r", data, name)
            data.decode("utf-8")

    def test_ejemplo_base_sin_directivas(self):
        out = self.out()
        code, stdout, stderr = run([BASE_IN, "--out", out])
        self.assertEqual(code, 0, stderr)
        rep = json.loads(stdout)
        self.assertEqual(rep["layout"]["pages"], 5)
        self.assertIsNone(rep["inputs"]["directives_sha256"])

    def test_entrada_estandar(self):
        out = self.out()
        code, stdout, stderr = run(["-", "--directives", EXT_DIR, "--out", out], stdin=read(EXT_IN))
        self.assertEqual(code, 0, stderr)
        self.assertEqual(read(os.path.join(out, "report.html")), read(GOLD_HTML))

    def test_exit_cero_no_significa_aprobado(self):
        code, stdout, _ = run([EXT_IN, "--directives", EXT_DIR, "--out", self.out()])
        self.assertEqual(code, 0)
        self.assertIs(json.loads(stdout)["approved"], False)
        self.assertIn("no informe aprobado", json.loads(stdout)["note"])

    def test_strict_devuelve_uno_pero_escribe(self):
        out = self.out()
        code, _, _ = run([EXT_IN, "--directives", EXT_DIR, "--out", out, "--strict"])
        self.assertEqual(code, 1)
        self.assertEqual(sorted(os.listdir(out)), sorted(OUTPUTS))


class Presentation(Base):
    """FUNC-05.6: `--presentation` (modo, decimales, fecha/versión). No toca el contrato ni las directivas de FUNC-04."""

    def write(self, obj, name="presentacion.json"):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False))
        return path

    def test_sin_presentacion_el_modo_es_lector_y_el_resultado_es_el_de_oro(self):
        out = self.out()
        code, stdout, _ = run([EXT_IN, "--directives", EXT_DIR, "--out", out])
        self.assertEqual(code, 0)
        rep = json.loads(stdout)
        self.assertEqual(rep["presentation"]["mode"], "reader")
        self.assertIsNone(rep["inputs"]["presentation_sha256"])
        self.assertEqual(read(os.path.join(out, "report.html")), read(GOLD_HTML))

    def test_modo_auditoria_cambia_solo_el_html(self):
        pres = self.write({"mode": "audit"})
        out = self.out()
        code, stdout, stderr = run([EXT_IN, "--directives", EXT_DIR, "--presentation", pres, "--out", out])
        self.assertEqual(code, 0, stderr)
        rep = json.loads(stdout)
        self.assertEqual(rep["presentation"]["mode"], "audit")
        self.assertEqual(rep["inputs"]["presentation_sha256"], sha(read(pres)))
        self.assertEqual(read(os.path.join(out, "layout-plan.json")), read(GOLD_PLAN))
        html = read(os.path.join(out, "report.html")).decode("utf-8")
        self.assertIn("Ref.: C-01", html)
        self.assertNotEqual(html.encode("utf-8"), read(GOLD_HTML))

    def test_fecha_y_version_de_la_presentacion_llegan_a_la_portada(self):
        pres = self.write({"issue_date": "21 de diciembre de 2026", "version": "Borrador 0.1"})
        out = self.out()
        code, _, stderr = run([EXT_IN, "--directives", EXT_DIR, "--presentation", pres, "--out", out])
        self.assertEqual(code, 0, stderr)
        html = read(os.path.join(out, "report.html")).decode("utf-8")
        self.assertIn("<dt>Fecha de emisión</dt><dd>21 de diciembre de 2026</dd>", html)

    def test_clave_desconocida_se_informa_y_se_ignora(self):
        pres = self.write({"colores": 1})
        code, stdout, _ = run([EXT_IN, "--directives", EXT_DIR, "--presentation", pres, "--out", self.out()])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(stdout)["presentation"]["warnings"]), 1)

    def test_presentacion_invalida_no_escribe_nada(self):
        for bad in ('{"mode": "otro"}', "no es json", '{"decimals": {"by_unit": {"%": 99}}}', "[]"):
            out = self.out(f"o{abs(hash(bad))}")
            code, _, stderr = run([EXT_IN, "--directives", EXT_DIR, "--presentation", self.write(bad), "--out", out])
            self.assertEqual(code, 3, bad)
            self.assertIn("presentación", stderr)
            self.assertFalse(os.path.exists(out) and os.listdir(out), bad)

    def test_presentacion_inexistente_es_error_de_uso(self):
        code, _, _ = run([EXT_IN, "--presentation", os.path.join(self.tmp, "no-existe.json"), "--out", self.out()])
        self.assertEqual(code, 3)

    def test_el_contrato_de_entrada_no_cambia(self):
        schema = os.path.join(ROOT, "schemas", "report-input.schema.json")
        with open(schema, encoding="utf-8") as fh:
            props = json.load(fh)["properties"]["report"]["properties"]
        for key in ("issue_date", "version", "date"):
            self.assertNotIn(key, props)  # la fecha y la versión son presentación, no contrato


class Failures(Base):
    def test_json_mal_formado_es_2_y_no_escribe(self):
        out = self.out()
        code, stdout, _ = run(["-", "--out", out], stdin=b"{no es json")
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))
        self.assertEqual(json.loads(stdout)["status"], "invalid_input")
        self.assertIn("FUNC-02", json.loads(stdout)["stage"])

    def test_estructura_invalida_es_2_y_no_escribe(self):
        out = self.out()
        code, stdout, _ = run(["-", "--out", out], stdin=b"{}")
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))
        self.assertTrue(json.loads(stdout)["findings"])

    def test_entrada_demasiado_grande_es_2(self):
        out = self.out()
        code, stdout, _ = run(["-", "--out", out], stdin=b" " * (1024 * 1024 + 5))
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))
        self.assertEqual(json.loads(stdout)["findings"][0]["code"], "BLD-INPUT-TOO-LARGE")

    def test_archivo_inexistente_es_3(self):
        out = self.out()
        code, stdout, stderr = run([os.path.join(self.tmp, "no-existe.json"), "--out", out])
        self.assertEqual(code, 3)
        self.assertEqual(stdout, "")
        self.assertIn("No se puede leer", stderr)
        self.assertFalse(os.path.exists(out))

    def test_directivas_inexistentes_es_3(self):
        code, _, stderr = run([EXT_IN, "--directives", os.path.join(self.tmp, "x.json"), "--out", self.out()])
        self.assertEqual(code, 3)
        self.assertIn("archivo indicado", stderr)

    def test_directivas_invalidas_es_2(self):
        bad = os.path.join(self.tmp, "bad-directives.json")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("{no es json")
        out = self.out()
        code, stdout, _ = run([EXT_IN, "--directives", bad, "--out", out])
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))
        self.assertIn("FUNC-04", json.loads(stdout)["stage"])

    def test_sin_out_es_uso_incorrecto_3(self):
        code, _, stderr = run([EXT_IN])
        self.assertEqual(code, 3)
        self.assertIn("Uso incorrecto", stderr)

    def test_out_no_vacio_es_3_y_no_se_toca(self):
        out = self.out()
        os.makedirs(out)
        keep = os.path.join(out, "mio.txt")
        with open(keep, "w", encoding="utf-8") as fh:
            fh.write("no tocar")
        code, _, stderr = run([EXT_IN, "--directives", EXT_DIR, "--out", out])
        self.assertEqual(code, 3)
        self.assertIn("no está vacío", stderr)
        self.assertEqual(os.listdir(out), ["mio.txt"])
        self.assertEqual(read(keep), b"no tocar")

    def test_overwrite_solo_reescribe_los_tres_archivos(self):
        out = self.out()
        run([EXT_IN, "--directives", EXT_DIR, "--out", out])
        code, _, _ = run([BASE_IN, "--out", out, "--overwrite"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(read(os.path.join(out, "build-report.json")))["layout"]["pages"], 5)
        with open(os.path.join(out, "ajeno.txt"), "w", encoding="utf-8") as fh:
            fh.write("ajeno")
        code, _, stderr = run([BASE_IN, "--out", out, "--overwrite"])
        self.assertEqual(code, 3)
        self.assertIn("ajenos", stderr)
        self.assertEqual(read(os.path.join(out, "ajeno.txt")), b"ajeno")

    def test_out_es_un_archivo_es_3(self):
        target = os.path.join(self.tmp, "archivo")
        with open(target, "w", encoding="utf-8") as fh:
            fh.write("x")
        code, _, stderr = run([EXT_IN, "--out", target])
        self.assertEqual(code, 3)
        self.assertIn("no es un directorio", stderr)

    def test_ruta_de_entrada_es_directorio_es_3(self):
        code, _, _ = run([self.tmp, "--out", self.out()])
        self.assertEqual(code, 3)

    def test_nc_seccion_que_no_cabe_es_2_y_no_escribe(self):
        out = self.out()
        argv = [EXT_IN, "--directives", EXT_DIR, "--out", out]
        with mock.patch.dict(layout_plan.CAPACITY, {"low": 10.0}):
            buf, err = io.StringIO(), io.StringIO()
            with redirect_stdout(buf), redirect_stderr(err):
                code = report_build.main(argv)
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["status"], "not_layoutable")
        self.assertIn("LAY-OVERFLOW-STATIC", [f["code"] for f in payload["findings"]])

    def test_nc_limite_de_paginas_es_2(self):
        with open(EXT_IN, encoding="utf-8") as fh:
            data = json.load(fh)
        data["constraints"]["page_limit"] = 5
        path = os.path.join(self.tmp, "limit5.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        out = self.out()
        code, stdout, _ = run([path, "--directives", EXT_DIR, "--out", out])
        self.assertEqual(code, 2, stdout[:300])
        self.assertFalse(os.path.exists(out))
        self.assertIn("LAY-PAGE-LIMIT", [f["code"] for f in json.loads(stdout)["findings"]])

    def test_error_interno_es_4_sin_trazas(self):
        buf, err = io.StringIO(), io.StringIO()
        with mock.patch.object(report_build.layout_html, "render_html", side_effect=RuntimeError("secreto-de-entrada")):
            with redirect_stdout(buf), redirect_stderr(err):
                code = report_build.main([EXT_IN, "--directives", EXT_DIR, "--out", self.out()])
        self.assertEqual(code, 4)
        self.assertNotIn("secreto-de-entrada", buf.getvalue() + err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())


class Isolation(unittest.TestCase):
    def test_a12_las_etapas_existentes_no_se_importan_ni_se_modifican(self):
        # El orquestador las usa por subproceso; ningún módulo nuevo las importa.
        for name in ("number_format.py", "number_policy.py", "date_check.py", "identity.py", "layout_plan.py", "layout_html.py", "report_build.py"):
            with open(os.path.join(TOOLS, name), encoding="utf-8") as fh:
                source = fh.read()
            for forbidden in ("import validate_input", "import evidence_ledger", "import editorial_composer",
                              "from validate_input", "from evidence_ledger", "from editorial_composer"):
                self.assertNotIn(forbidden, source, f"{name}: {forbidden}")

    def test_los_modulos_nuevos_son_biblioteca_estandar(self):
        stdlib = set(sys.stdlib_module_names)
        local = {"number_format", "number_policy", "date_check", "identity", "layout_plan", "layout_html", "report_build", "editorial", "photo", "benchmark", "integrity", "pdf_build", "pdf_inspect", "selector", "coherence"}
        for name in ("number_format.py", "number_policy.py", "date_check.py", "identity.py", "layout_plan.py", "layout_html.py", "report_build.py", "editorial.py", "photo.py", "benchmark.py", "integrity.py", "selector.py", "coherence.py"):
            with open(os.path.join(TOOLS, name), encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            for line in lines:
                line = line.strip()
                if line.startswith(("import ", "from ")) and not line.startswith("from __future__"):
                    mod = line.split()[1].split(".")[0]
                    self.assertTrue(mod in stdlib or mod in local, f"{name}: {line}")

    def test_sin_red_ni_fotos_ni_rutas_de_referencia(self):
        for name in ("number_format.py", "number_policy.py", "date_check.py", "identity.py", "layout_plan.py", "layout_html.py", "report_build.py", "editorial.py", "photo.py", "benchmark.py", "integrity.py", "selector.py", "coherence.py"):
            with open(os.path.join(TOOLS, name), encoding="utf-8") as fh:
                source = fh.read().lower()
            for banned in ("urllib", "socket", "http.client", "requests", "assets-reference", ".jpg", ".jpeg", "envato"):
                self.assertNotIn(banned, source, f"{name}: {banned}")


if __name__ == "__main__":
    unittest.main()
