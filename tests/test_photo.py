"""Pruebas de la capa fotográfica (PH-01, [EXPERIMENTAL], preliminar): `tools/photo.py`, la opción `--photos` de
`report_build.py` y su integración editorial (candidato C). Solo biblioteca estándar; las imágenes son sintéticas
(JPEG/PNG diminutos generados aquí; no se usa ninguna fotografía real ni archivos del propietario).

Cubren: lectura y validación de imagen, eliminación de metadatos, geometría de superficie (unión sobre la página
completa), contraste garantizado, validación de la configuración (rutas confinadas, formatos, alternativa textual,
fotografía informativa vinculada, origen/licencia, excepciones individuales), integración con el constructor (opt-in,
solo candidato C, motor clásico intacto, conservación del contenido) y autocontención del HTML.
"""

import base64
import collections
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
EX = os.path.join(ROOT, "examples")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import layout_html as lh  # noqa: E402
import photo as ph  # noqa: E402

RB = os.path.join(TOOLS, "report_build.py")
INPUT = os.path.join(EX, "synthetic-editorial-extended-input-v02.json")

JPEG_B64 = (  # 16×12, color plano, sintético
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//"
    "2wBDAQ0ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCAAMABADASIAAhEBAxEB/8QA"
    "HwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkK"
    "FhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXG"
    "x8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAEC"
    "AxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOE"
    "hYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDkaKKK7DlP"
    "/9k=")


def jpeg(extra_segments=()):
    raw = base64.b64decode(JPEG_B64)
    inject = b"".join(b"\xff" + bytes([m]) + struct.pack(">H", len(d) + 2) + d for m, d in extra_segments)
    return raw[:2] + inject + raw[2:]


def png(extra_chunks=(), w=16, h=12):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    rows = b"".join(b"\x00" + b"\x1e\x3c\x5a" * w for _ in range(h))
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    for t, d in extra_chunks:
        out += chunk(t, d)
    return out + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def words(text):
    return collections.Counter(re.findall(r"[^\W_]+", text.lower(), flags=re.U))


def page_text(html, kinds=None):
    html = re.sub(r"<style>.*?</style>", "", html, flags=re.S)
    out = []
    for part in re.findall(r'<section class="page[^"]*".*?</section>', html, flags=re.S):
        if kinds is not None and not any(f'data-kind="{k}"' in part[:400] for k in kinds):
            continue
        part = re.sub(r'<div class="run">.*?</div>|<div class="foot">.*?</div>', "", part, flags=re.S)
        part = re.sub(r'<span class="num" data-gen="ordinal">\d+</span>|<span data-gen="toc-page">\d+</span>|\(p\. \d+\)', "", part)
        part = re.sub(r'<div class="cont-flag">.*?</div>', "", part, flags=re.S)
        part = re.sub(r"<img [^>]*>|<figcaption>.*?</figcaption>", "", part, flags=re.S)  # imagen y su nota: no son contenido del informe
        out.append(re.sub(r"<[^>]+>", " ", part))
    import html as H
    return H.unescape(" ".join(out))


def read(path, mode="r"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
        return fh.read()


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ph-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        os.makedirs(os.path.join(self.tmp, "img"))
        for name, data in (("a.jpg", jpeg()), ("b.png", png()), ("c.jpg", jpeg())):
            with open(os.path.join(self.tmp, "img", name), "wb") as fh:
                fh.write(data)

    def cfg(self, **over):
        c = {"schema_version": "photo-config-0.1", "usage": "private_test", "root": "img",
             "assets": [{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": "owner_private_test"},
                        {"id": "B", "path": "b.png", "kind": "contextual", "origin": "owner_private_test", "alt": "Imagen de prueba"}],
             "placements": [{"slot": "cover", "asset": "A"}],
             "exceptions": [{"slot": "cover", "declared_surface_pct": 100, "justification": "Portada fotográfica a sangre."}]}
        c.update(over)
        return c

    def write(self, c, name="photos.json"):
        p = os.path.join(self.tmp, name)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(c, fh)
        return p

    def load(self, c, **kw):
        return ph.load_config(self.write(c), known_source_ids=kw.pop("ids", {"SRC-01"}), section_ids=kw.pop("sections", {"SEC-01", "SEC-02"}), **kw)

    def codes(self, ps, severity=None):
        return [f["code"] for f in ps.findings if severity is None or f["severity"] == severity]


# ================================================================================================ imagen
class Imagen(unittest.TestCase):
    def test_jpeg_valido_dimensiones(self):
        mime, size, data, stripped = ph.read_image(jpeg())
        self.assertEqual((mime, size, stripped), ("image/jpeg", (16, 12), []))
        self.assertEqual(data, jpeg())

    def test_jpeg_elimina_exif_xmp_iptc_y_comentarios_sin_tocar_la_imagen(self):
        dirty = jpeg([(0xE1, b"Exif\x00\x00GPS-lat-secreto"), (0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x/>"),
                      (0xED, b"Photoshop 3.0\x00iptc"), (0xFE, b"comentario privado")])
        mime, size, clean, stripped = ph.read_image(dirty)
        self.assertEqual(stripped, ["COMENTARIO", "EXIF", "IPTC", "XMP"])
        self.assertEqual(clean, jpeg())
        self.assertNotIn(b"secreto", clean)
        self.assertNotIn(b"privado", clean)
        self.assertEqual(size, (16, 12))

    def test_jpeg_conserva_el_perfil_icc_y_jfif(self):
        icc = jpeg([(0xE2, b"ICC_PROFILE\x00\x01\x01data")])
        self.assertEqual(ph.read_image(icc)[3], [])

    def test_png_elimina_texto_y_exif(self):
        dirty = png([(b"tEXt", b"Author\x00Alguien"), (b"eXIf", b"MM\x00*"), (b"iTXt", b"x\x00\x00\x00\x00\x00hola")])
        mime, size, clean, stripped = ph.read_image(dirty)
        self.assertEqual((mime, size), ("image/png", (16, 12)))
        self.assertEqual(stripped, ["EXIF", "TEXTO"])
        self.assertEqual(clean, png())

    def test_formatos_no_admitidos_y_archivos_corruptos(self):
        for data, code in ((b"<svg xmlns='http://www.w3.org/2000/svg'/>", "PHO-FORMAT"), (b"GIF89a" + b"\x00" * 20, "PHO-FORMAT"),
                           (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "PHO-FORMAT"), (b"", "PHO-FORMAT"),
                           (jpeg()[:-40], "PHO-INVALID"), (b"\xff\xd8\xff", "PHO-INVALID"), (png()[:-20], "PHO-INVALID"),
                           (b"\x89PNG\r\n\x1a\n", "PHO-INVALID")):
            with self.assertRaises(ph.PhotoError) as cm:
                ph.read_image(data)
            self.assertEqual(cm.exception.code, code, data[:12])


# ================================================================================================ geometría y contraste
class Geometria(unittest.TestCase):
    def test_union_no_cuenta_dos_veces_lo_solapado(self):
        self.assertAlmostEqual(ph.union_area([(0, 0, 100, 100), (50, 50, 100, 100)]), 17500.0)
        self.assertAlmostEqual(ph.union_area([(0, 0, 10, 10), (0, 0, 10, 10)]), 100.0)
        self.assertEqual(ph.union_area([(0, 0, 0, 10)]), 0.0)

    def test_superficie_sobre_la_pagina_completa_con_overlay(self):
        self.assertEqual(ph.surface_pct([(0, 0, 210, 297)]), 100.0)
        self.assertEqual(ph.surface_pct([(0, 0, 210, 297), (0, 100, 210, 197)]), 100.0)  # el overlay dentro de la foto no suma
        self.assertEqual(ph.surface_pct([(150, 0, 60, 297)]), round(100 * 60 / 210, 2))
        self.assertLess(ph.surface_pct([ph.box_for("opening", "panoramic_band")]), 50.0)
        self.assertLess(ph.surface_pct([ph.box_for("analytic", "panoramic_band")]), 50.0)
        # un overlay fuera de la foto (p. ej. un panel de texto junto a la banda) sí suma a la superficie
        self.assertGreater(ph.surface_pct([(20, 0, 170, 78), (20, 78, 170, 40)]), ph.surface_pct([(20, 0, 170, 78)]))

    def test_contraste_garantizado_del_panel_de_proteccion(self):
        self.assertGreaterEqual(ph.guaranteed_contrast((255, 255, 255)), 4.5)
        self.assertLess(ph.guaranteed_contrast((255, 255, 255), alpha=0.3), 4.5)   # un panel débil no lo garantiza
        self.assertEqual(ph.contrast((0, 0, 0), (255, 255, 255)), 21.0)


# ================================================================================================ configuración
class Configuracion(Tmp):
    def test_configuracion_valida(self):
        ps = self.load(self.cfg())
        self.assertFalse(ps.has_errors(), ps.findings)
        pl = ps.placement("cover")
        self.assertEqual((pl["treatment"], pl["surface_pct"], pl["page_type"]), ("full_bleed", 100.0, "cover"))
        self.assertEqual(pl["exception"]["approval_status"], "declarada en el archivo de configuración; no verificada")
        self.assertIn("sin verificar", ps.assets["A"].summary()["license_status"])

    def test_rutas_confinadas(self):
        for bad in ("../x.jpg", "/etc/a.jpg", "C:/a.jpg", "sub/../../a.jpg", "", None):
            c = self.cfg(assets=[{"id": "A", "path": bad, "kind": "decorative", "origin": "owner_private_test"}])
            with self.assertRaises(ph.PhotoError) as cm:
                self.load(c)
            self.assertEqual(cm.exception.code, "PHO-PATH", bad)

    def test_enlace_simbolico_que_escapa_de_la_raiz(self):
        outside = tempfile.mkdtemp(prefix="ph-out-")
        self.addCleanup(shutil.rmtree, outside, True)
        with open(os.path.join(outside, "x.jpg"), "wb") as fh:
            fh.write(jpeg())
        try:
            os.symlink(os.path.join(outside, "x.jpg"), os.path.join(self.tmp, "img", "link.jpg"))
        except (OSError, NotImplementedError):
            self.skipTest("los enlaces simbólicos no están permitidos en este entorno")
        c = self.cfg(assets=[{"id": "A", "path": "link.jpg", "kind": "decorative", "origin": "owner_private_test"}])
        with self.assertRaises(ph.PhotoError) as cm:
            self.load(c)
        self.assertEqual(cm.exception.code, "PHO-PATH")

    def test_recurso_ausente_falla_u_omite_segun_on_missing(self):
        c = self.cfg(assets=[{"id": "A", "path": "no-existe.jpg", "kind": "decorative", "origin": "owner_private_test"}])
        ps = self.load(c)
        self.assertEqual(self.codes(ps, "ERROR"), ["PHO-MISSING"])
        ps = self.load(dict(c, on_missing="omit"))
        self.assertFalse(ps.has_errors())
        self.assertIn("PHO-OMITTED", self.codes(ps))
        self.assertEqual(ps.placements, [])

    def test_svg_y_archivo_invalido_se_rechazan(self):
        for name, data, code in (("v.svg", b"<svg/>", "PHO-FORMAT"), ("t.jpg", jpeg()[:-30], "PHO-INVALID")):
            with open(os.path.join(self.tmp, "img", name), "wb") as fh:
                fh.write(data)
            c = self.cfg(assets=[{"id": "A", "path": name, "kind": "decorative", "origin": "owner_private_test"}])
            with self.assertRaises(ph.PhotoError) as cm:
                self.load(c)
            self.assertEqual(cm.exception.code, code)

    def test_esquema_y_campos(self):
        for c in ({"schema_version": "x"}, [], self.cfg(usage="publico"), self.cfg(on_missing="x"),
                  self.cfg(assets=[{"id": "A", "path": "a.jpg", "kind": "raro", "origin": "owner_private_test"}]),
                  self.cfg(assets=[{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": "raro"}]),
                  self.cfg(assets=[{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": "unknown"}] * 2),
                  self.cfg(placements=[{"slot": "lateral", "asset": "A"}]),
                  self.cfg(placements=[{"slot": "cover", "asset": "Z"}]),
                  self.cfg(root="no-existe"),
                  self.cfg(assets=[{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": "unknown", "focal": {"x": 2, "y": 0.5}}])):
            with self.assertRaises(ph.PhotoError, msg=str(c)[:80]):
                self.load(c)
        p = os.path.join(self.tmp, "mal.json")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("{no es json")
        with self.assertRaises(ph.PhotoError):
            ph.load_config(p)

    def test_alternativa_textual_y_marca_decorativa(self):
        c = self.cfg(assets=[{"id": "B", "path": "b.png", "kind": "contextual", "origin": "owner_private_test"}],
                     placements=[{"slot": "summary", "asset": "B"}], exceptions=[])
        self.assertIn("PHO-ALT", self.codes(self.load(c), "ERROR"))
        c = self.cfg(assets=[{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": "owner_private_test", "alt": "no debe ir"}],
                     placements=[{"slot": "summary", "asset": "A"}], exceptions=[])
        ps = self.load(c)
        self.assertEqual(ps.assets["A"].alt, "")
        self.assertIn("PHO-ALT", self.codes(ps, "WARNING"))
        tag = ph.image_tag(ps.assets["A"], "x", 10, 10)
        self.assertIn('alt=""', tag)
        self.assertIn('aria-hidden="true"', tag)

    def test_fotografia_informativa_exige_una_fuente_existente(self):
        a = {"id": "B", "path": "b.png", "kind": "informative", "origin": "owner_private_test", "alt": "Planta de operación"}
        c = self.cfg(assets=[a], placements=[{"slot": "summary", "asset": "B"}], exceptions=[])
        self.assertIn("PHO-INFO-UNLINKED", self.codes(self.load(c), "ERROR"))
        self.assertIn("PHO-INFO-UNLINKED", self.codes(self.load(self.cfg(assets=[dict(a, source_id="SRC-99")], placements=c["placements"], exceptions=[])), "ERROR"))
        ok = self.load(self.cfg(assets=[dict(a, source_id="SRC-01")], placements=c["placements"], exceptions=[]))
        self.assertNotIn("PHO-INFO-UNLINKED", self.codes(ok))

    def test_distribucion_exige_licencia_y_nunca_se_da_por_verificada(self):
        for origin in ("owner_private_test", "licensed_declared", "unknown"):
            c = self.cfg(usage="distribution", assets=[{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": origin}])
            self.assertIn("PHO-LICENSE", self.codes(self.load(c), "ERROR"), origin)
        c = self.cfg(usage="distribution", assets=[{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": "original_work"}])
        ps = self.load(c)
        self.assertNotIn("PHO-LICENSE", self.codes(ps))
        self.assertIn("sin verificar", ps.assets["A"].summary()["license_status"])
        self.assertIn("no publicar", self.load(self.cfg()).summary()["notice"])

    def test_origen_desconocido_en_prueba_privada_es_advertencia(self):
        c = self.cfg(assets=[{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": "unknown"}])
        ps = self.load(c)
        self.assertFalse(ps.has_errors())
        self.assertIn("PHO-ORIGIN", self.codes(ps, "WARNING"))

    def test_metadatos_eliminados_se_registran(self):
        with open(os.path.join(self.tmp, "img", "m.jpg"), "wb") as fh:
            fh.write(jpeg([(0xE1, b"Exif\x00\x00GPS")]))
        c = self.cfg(assets=[{"id": "A", "path": "m.jpg", "kind": "decorative", "origin": "owner_private_test"}])
        ps = self.load(c)
        self.assertIn("PHO-METADATA", self.codes(ps, "WARNING"))
        self.assertNotIn(b"GPS", ps.assets["A"].data)
        self.assertEqual(ps.assets["A"].summary()["metadata_stripped"], ["EXIF"])

    def test_excepciones_individuales_y_superficie(self):
        c = self.cfg(exceptions=[])
        self.assertIn("PHO-EXC", self.codes(self.load(c), "ERROR"))                         # portada sin excepción
        c = self.cfg(exceptions=[{"slot": "cover", "declared_surface_pct": 100, "justification": " "}])
        self.assertIn("PHO-EXC", self.codes(self.load(c), "ERROR"))                         # sin justificación
        c = self.cfg(exceptions=[{"slot": "cover", "declared_surface_pct": 55, "justification": "x"}])
        self.assertIn("PHO-EXC-MISMATCH", self.codes(self.load(c), "ERROR"))                # superficie declarada ≠ medida
        c = self.cfg(placements=[{"slot": "closing", "asset": "A"}])                       # la excepción de la portada no vale para el cierre
        self.assertIn("PHO-EXC", self.codes(self.load(c), "ERROR"))
        c = self.cfg(placements=[{"slot": "summary", "asset": "B"}], exceptions=[])         # interior estándar < 50 %: sin excepción
        ps = self.load(c)
        self.assertFalse(ps.has_errors(), ps.findings)
        self.assertLess(ps.placement("summary")["surface_pct"], 50.0)

    def test_tratamientos_y_secciones(self):
        for slot, treat in (("cover", "side_column"), ("closing", "panoramic_band"), ("summary", "full_bleed"), ("analytic", "full_bleed")):
            c = self.cfg(placements=[{"slot": slot, "asset": "A", "treatment": treat, "section_id": "SEC-01"}], exceptions=[])
            self.assertIn("PHO-TREATMENT", self.codes(self.load(c), "ERROR"), (slot, treat))
        c = self.cfg(placements=[{"slot": "opening", "asset": "A", "section_id": "SEC-99"}], exceptions=[])
        self.assertIn("PHO-SLOT-SECTION", self.codes(self.load(c), "ERROR"))
        c = self.cfg(placements=[{"slot": "opening", "asset": "A"}], exceptions=[])
        self.assertIn("PHO-SLOT-SECTION", self.codes(self.load(c), "ERROR"))

    def test_resolucion_recorte_y_repeticion(self):
        c = self.cfg(placements=[{"slot": "opening", "section_id": "SEC-01", "asset": "A"}, {"slot": "analytic", "section_id": "SEC-02", "asset": "A"}],
                     exceptions=[])
        ps = self.load(c)
        self.assertIn("PHO-RES", self.codes(ps, "WARNING"))
        self.assertIn("PHO-DUP", self.codes(ps, "WARNING"))
        self.assertFalse(ps.has_errors())

    def test_el_resumen_es_determinista(self):
        a = json.dumps(self.load(self.cfg()).summary(), sort_keys=True)
        b = json.dumps(self.load(self.cfg()).summary(), sort_keys=True)
        self.assertEqual(a, b)
        self.assertNotIn(self.tmp, a)   # sin rutas absolutas del equipo en el informe


# ================================================================================================ integración
class Integracion(Tmp):
    def build(self, *extra, expect=0):
        out = os.path.join(self.tmp, "out" + str(len(os.listdir(self.tmp))))
        p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", RB, INPUT, "--out", out, *extra], capture_output=True, cwd=ROOT)
        self.assertEqual(p.returncode, expect, p.stdout.decode("utf-8", "replace")[:600] + p.stderr.decode("utf-8", "replace"))
        return out, p

    def photos(self, extra_assets=(), placements=None, exceptions=None):
        c = self.cfg(assets=[{"id": "A", "path": "a.jpg", "kind": "decorative", "origin": "owner_private_test"},
                             {"id": "B", "path": "b.png", "kind": "contextual", "origin": "owner_private_test", "alt": "Imagen contextual de prueba",
                              "caption": "Imagen ilustrativa."}, *extra_assets],
                     placements=placements if placements is not None else [
                         {"slot": "cover", "asset": "A"}, {"slot": "summary", "asset": "B"},
                         {"slot": "opening", "section_id": "SEC-07", "asset": "A"}, {"slot": "analytic", "section_id": "SEC-03", "asset": "B"},
                         {"slot": "closing", "asset": "A"}],
                     exceptions=exceptions if exceptions is not None else [
                         {"slot": "cover", "declared_surface_pct": 100, "justification": "Portada a sangre."},
                         {"slot": "closing", "declared_surface_pct": 100, "justification": "Cierre a sangre."}])
        return self.write(c)

    def test_las_fotografias_son_opt_in_y_el_motor_clasico_no_cambia(self):
        pf = self.photos()
        self.build("--photos", pf, expect=3)                                   # sin --editorial: no hay estilo con fotografía
        self.build("--editorial", "candidate-a", "--photos", pf, expect=3)
        self.build("--editorial", "candidate-b", "--photos", pf, expect=3)
        a, _ = self.build()
        b, _ = self.build("--editorial", "candidate-c")
        self.assertNotIn(b"data-photo", read(os.path.join(a, "report.html"), "rb"))
        self.assertNotIn(b"data-photo", read(os.path.join(b, "report.html"), "rb"))
        self.assertNotIn("photos", json.loads(read(os.path.join(b, "build-report.json"))))

    def test_informe_con_fotografias(self):
        out, _ = self.build("--editorial", "candidate-c", "--photos", self.photos())
        html = read(os.path.join(out, "report.html"))
        scan = lh.scan_html(html)
        self.assertTrue(scan["self_contained"], scan)
        self.assertEqual(scan["photo_images"], 5)
        self.assertTrue(scan["not_approved_badge"])
        self.assertIn('<meta name="photo-usage" content="private_test">', html)
        rep = json.loads(read(os.path.join(out, "build-report.json")))
        self.assertFalse(rep["approved"])
        self.assertEqual(len(rep["photos"]["placements"]), 5)
        self.assertEqual({r["id"]: r["result"] for r in rep["results"]}["BLD-PHOTOS"], "PASS")
        self.assertIn("declarados, no verificados", [r for r in rep["results"] if r["id"] == "BLD-PHOTOS"][0]["detail"])
        for p in rep["photos"]["placements"]:
            if p["page_type"] in ("executive_summary", "analytic", "opening"):
                self.assertLess(p["surface_pct"], 50.0)
        self.assertEqual(rep["layout"]["unplaced_blocks"], 0)
        self.assertNotIn(self.tmp, json.dumps(rep))
        self.assertTrue(rep["inputs"]["photos_sha256"])
        # la imagen incrustada no contiene metadatos y las decorativas no tienen alt
        self.assertIn('alt="" ', html)
        self.assertEqual(html.count('data-photo-kind="decorative"'), 3)

    def test_la_fotografia_no_cambia_el_contenido_del_informe(self):
        plain, _ = self.build("--editorial", "candidate-c")
        pics, _ = self.build("--editorial", "candidate-c", "--photos", self.photos())
        h0 = read(os.path.join(plain, "report.html"))
        h1 = read(os.path.join(pics, "report.html"))
        ids = lambda h: sorted(re.findall(r'data-block-id="([^"]+)"', h))
        self.assertEqual(ids(h0), ids(h1))
        kinds = ("cover", "index", "content", "closing")
        t0 = words(page_text(h0, kinds))
        t1 = words(page_text(h1, kinds))
        self.assertEqual(t0, t1)                                   # ni se pierde ni se añade texto fuera de la contraportada (la nota «Imagen ilustrativa.» es de la foto)
        extra = words(page_text(h1)) - t1
        self.assertTrue(set(extra) <= {"informe", "integral", "de", "operaciones", "2022", "2026", "escenario", "sintético", "ficticio",
                                       "logística", "demo", "ficticia", "s", "a", "no", "aprobado", "evidencia", "trazable", "verificada",
                                       "imagen", "ilustrativa"}, extra)
        sem0 = json.loads(read(os.path.join(plain, "build-report.json")))["semantic_sha256"]
        sem1 = json.loads(read(os.path.join(pics, "build-report.json")))["semantic_sha256"]
        self.assertEqual(sem0, sem1)                               # FUNC-02/03/04 no ven las fotografías

    def test_foto_ausente_falla_el_informe_u_se_omite(self):
        miss = [{"id": "Z", "path": "falta.jpg", "kind": "decorative", "origin": "owner_private_test"}]
        pf = self.photos(extra_assets=miss, placements=[{"slot": "summary", "asset": "Z"}], exceptions=[])
        out, p = self.build("--editorial", "candidate-c", "--photos", pf, expect=2)
        self.assertIn("PHO-MISSING", p.stdout.decode("utf-8"))
        c = json.loads(read(pf))
        c["on_missing"] = "omit"
        pf2 = self.write(c, "photos-omit.json")
        out, _ = self.build("--editorial", "candidate-c", "--photos", pf2)
        h = read(os.path.join(out, "report.html"))
        self.assertEqual(lh.scan_html(h)["photo_images"], 0)
        self.assertNotIn("data-photo=", h)

    def test_errores_de_configuracion_no_generan_informe(self):
        for cfg in (self.cfg(exceptions=[]), self.cfg(usage="distribution"),
                    self.cfg(placements=[{"slot": "opening", "asset": "A", "section_id": "SEC-77"}], exceptions=[])):
            out, p = self.build("--editorial", "candidate-c", "--photos", self.write(cfg, "bad.json"), expect=2)
            self.assertFalse(os.path.exists(os.path.join(out, "report.html")))
            self.assertIn("invalid_photos", p.stdout.decode("utf-8"))

    def test_scan_html_rechaza_imagenes_ajenas(self):
        base = "<html><body><section class=\"page\">{}</section></body></html>"
        ok = '<img class="ph x" alt="" src="data:image/png;base64,AAAA" style="object-position:50.0% 50.0%" data-photo-id="A" data-photo-kind="decorative">'
        self.assertTrue(lh.scan_html(base.format(ok))["self_contained"])
        for bad in ('<img class="ph x" alt="" src="https://x.test/a.jpg" style="object-position:50.0% 50.0%" data-photo-id="A" data-photo-kind="decorative">',
                    '<img src="data:image/png;base64,AAAA">', '<img class="ph" alt="" src="data:image/svg+xml;base64,AAAA" style="object-position:1% 1%" data-photo-id="A" data-photo-kind="decorative">',
                    '<img class="ph" alt="" src="file:///C:/a.jpg" style="object-position:1% 1%" data-photo-id="A" data-photo-kind="decorative">',
                    '<div style="background:url(a.jpg)"></div>'):
            self.assertFalse(lh.scan_html(base.format(bad))["self_contained"], bad)


if __name__ == "__main__":
    unittest.main()
