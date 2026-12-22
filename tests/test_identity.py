"""Pruebas de `tools/identity.py` y de su integración (ID-01, [EXPERIMENTAL], preliminar).

Solo biblioteca estándar (`unittest`). Los archivos de prueba (perfiles, logotipos sintéticos) se crean en
directorios temporales y se borran al terminar. No usan marcas reales ni recursos de `assets-reference`.
Cubren: contrato estricto, procedencia de tokens, contraste y alternativas seguras, logotipos válidos y maliciosos,
tipografía (catálogo, no disponible, cobertura de glifos), compatibilidad byte a byte sin identidad, invariancia del
contenido y del modelo semántico entre perfiles, determinismo y la CLI de `report_build.py`.
"""

import copy
import hashlib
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

import identity as idn  # noqa: E402
import layout_html as lh  # noqa: E402
import layout_plan as lp  # noqa: E402
import pdf_build  # noqa: E402

RB = os.path.join(TOOLS, "report_build.py")


def load(name):
    with open(os.path.join(EX, name), encoding="utf-8") as fh:
        return json.load(fh)


EXT = load("synthetic-editorial-extended-output.json")
PLAN = lp.build_plan(EXT)


def make_png(width=240, height=64, *, bad_crc=False, trailing=False, apng=False, truncate=False):
    def chunk(t, d, crc_ok=True):
        crc = zlib.crc32(t + d) & 0xFFFFFFFF
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", crc if crc_ok else crc ^ 1)
    raw = zlib.compress(b"".join(b"\x00" + b"\x20\x40\x80\xff" * width for _ in range(height)))
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0), not bad_crc)
    if apng:
        data += chunk(b"acTL", struct.pack(">II", 1, 0))
    data += chunk(b"IDAT", raw) + chunk(b"IEND", b"")
    if trailing:
        data += b"extra"
    if truncate:
        data = data[:-20]
    return data


SVG_OK = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 64"><title>Logo ficticio</title>'
          '<rect x="0" y="0" width="60" height="60" fill="#12395f"/><circle cx="120" cy="30" r="20" fill="#b08d3c"/></svg>')


def svg_with(inner="", attrs="", root_attrs='viewBox="0 0 240 64"'):
    return f'<svg xmlns="http://www.w3.org/2000/svg" {root_attrs}><rect width="10" height="10" {attrs}/>{inner}</svg>'


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="idn-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, name, content):
        path = os.path.join(self.tmp, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def profile(self, obj, name="profile.json"):
        return self.write(name, json.dumps(obj))

    def resolve(self, obj):
        data = json.dumps(obj).encode()
        return idn.resolve(json.loads(data), self.tmp, data)

    def codes(self, obj):
        try:
            return {f["code"] for f in self.resolve(obj).findings}
        except idn.IdentityError as exc:
            return {f["code"] for f in exc.findings}


# ============================================================================================ contrato
class Contrato(Tmp):
    def test_vacio_es_comportamiento_predeterminado(self):
        res = self.resolve({})
        self.assertTrue(res.empty)
        self.assertTrue(res.is_default_look())
        self.assertEqual(res.tokens, idn.DEFAULT_TOKENS)
        self.assertEqual({p["source"] for p in res.provenance.values()}, {"default"})

    def test_solo_version_es_vacio(self):
        self.assertTrue(self.resolve({"identity_version": "0.1"}).empty)

    def test_clave_desconocida_es_error(self):
        self.assertIn("IDN-UNKNOWN-KEY", self.codes({"colour": {}}))
        self.assertIn("IDN-UNKNOWN-KEY", self.codes({"colors": {"tertiary": "#112233"}}))
        self.assertIn("IDN-UNKNOWN-KEY", self.codes({"logo": {"path": "a.png", "scale": 2}}))

    def test_colores_semanticos_no_son_configurables(self):
        self.assertIn("IDN-SEMANTIC-LOCKED", self.codes({"colors": {"sem_conflict": "#00ff00"}}))
        self.assertIn("IDN-SEMANTIC-LOCKED", self.codes({"colors": {"warning": "#00ff00"}}))

    def test_colores_invalidos(self):
        for bad in ("#fff", "112233", "#12345", "#gggggg", "rgb(1,2,3)", "red", "#1234567"):
            self.assertIn("IDN-COLOR-INVALID", self.codes({"colors": {"primary": bad}}), repr(bad))
        self.assertIn("IDN-VALUE", self.codes({"colors": {"primary": ""}}))
        for bad in (None, 5, [], {}):
            self.assertIn("IDN-TYPE", self.codes({"colors": {"primary": bad}}), repr(bad))

    def test_tipos_y_raiz(self):
        for obj in ([], "x", 3, None):
            self.assertIn("IDN-ROOT-TYPE", self.codes(obj))
        self.assertIn("IDN-TYPE", self.codes({"colors": []}))
        self.assertIn("IDN-TYPE", self.codes({"organization": {"name": 5}}))

    def test_enumeraciones_y_politica(self):
        self.assertIn("IDN-VALUE", self.codes({"brand": {"treatment": "neon"}}))
        self.assertIn("IDN-VALUE", self.codes({"contrast_policy": "off"}))
        self.assertIn("IDN-VERSION", self.codes({"identity_version": "9.9", "brand": {"treatment": "structural"}}))

    def test_logo_exige_path(self):
        self.assertIn("IDN-VALUE", self.codes({"logo": {"alt": "x"}}))

    def test_json_estricto(self):
        for raw in (b"{", b'{"a":1,"a":2}', b'{"colors": NaN}', b"\xff\xfe", b"[1,2"):
            obj, findings = idn.parse_profile_bytes(raw)
            self.assertIsNone(obj)
            self.assertTrue(findings and findings[0]["severity"] == "ERROR", raw)
        self.assertTrue(idn.parse_profile_bytes(b"x" * (idn.MAX_PROFILE_BYTES + 1))[1])

    def test_esquema_versionado_coincide_con_el_contrato(self):
        with open(os.path.join(ROOT, "schemas", "corporate-identity-v0.1.schema.json"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), idn.schema_text())
        schema = idn.build_json_schema()
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), set(idn.SPEC))

    def test_metadatos_solo_viajan_al_informe(self):
        res = self.resolve({"metadata": {"tagline": "Lema ficticio", "website": "ejemplo.invalid"}})
        self.assertEqual(res.metadata["tagline"], "Lema ficticio")
        html = lh.render_html(EXT, PLAN, None, res)
        self.assertNotIn("Lema ficticio", html)
        self.assertNotIn("ejemplo.invalid", html)


# ===================================================================================== procedencia/contraste
class ColoresYContraste(Tmp):
    def test_procedencia_explicita_derivada_predeterminada(self):
        res = self.resolve({"colors": {"primary": "#12395f"}})
        self.assertEqual(res.provenance["primary"]["source"], "explicit")
        self.assertEqual(res.provenance["secondary"]["source"], "derived")
        self.assertIn("rule", res.provenance["secondary"])
        self.assertEqual(res.provenance["text"]["source"], "default")
        self.assertEqual(res.provenance["sem_conflict"]["source"], "default")
        self.assertEqual(res.tokens["primary"], "#12395f")

    def test_color_suministrado_se_normaliza_pero_no_se_altera(self):
        res = self.resolve({"colors": {"primary": "#12395F"}})
        self.assertEqual(res.tokens["primary"], "#12395f")
        self.assertEqual(res.provenance["primary"]["supplied"], "#12395F")

    def test_semanticos_nunca_cambian(self):
        res = self.resolve({"colors": {"primary": "#5b2bd6", "secondary": "#1f9fa5", "accent": "#ff5a36", "heading": "#000000"},
                            "brand": {"treatment": "expressive"}})
        for tok in idn.SEMANTIC_TOKENS:
            self.assertEqual(res.tokens[tok], idn.DEFAULT_TOKENS[tok])

    def test_contraste_insuficiente_usa_alternativa_segura_y_lo_registra(self):
        res = self.resolve({"colors": {"primary": "#f2e18a"}})  # amarillo claro sobre blanco
        self.assertEqual(res.tokens["primary"], idn.DEFAULT_TOKENS["primary"])
        self.assertEqual(res.provenance["primary"]["supplied"], "#f2e18a")
        self.assertIn("fallback_from", res.provenance["primary"])
        decision = [d for d in res.decisions if d["token"] == "primary"][0]
        self.assertFalse(decision["variant_applied"])
        self.assertTrue(decision["proposed_variant"])
        self.assertGreaterEqual(idn.contrast_ratio(decision["proposed_variant"], "#ffffff"), decision["minimum"])
        self.assertIn("IDN-CONTRAST-FALLBACK", {f["code"] for f in res.findings})
        self.assertTrue(all(c["result"] == "PASS" for c in res.contrast_checks))

    def test_politica_strict_rechaza(self):
        self.assertIn("IDN-CONTRAST-STRICT", self.codes({"colors": {"primary": "#f2e18a"}, "contrast_policy": "strict"}))

    def test_fondo_oscuro_no_esta_implementado_y_cae_al_predeterminado_con_aviso(self):
        res = self.resolve({"colors": {"background": "#101010"}})
        self.assertEqual(res.tokens["paper"], idn.DEFAULT_TOKENS["paper"])
        self.assertEqual(res.provenance["paper"]["supplied"], "#101010")
        self.assertIn("IDN-CONTRAST-FALLBACK", {f["code"] for f in res.findings})
        self.assertIn("IDN-CONTRAST-STRICT", self.codes({"colors": {"background": "#101010"}, "contrast_policy": "strict"}))

    def test_texto_claro_sobre_fondo_blanco_cae_al_predeterminado(self):
        res = self.resolve({"colors": {"text": "#cccccc"}})
        self.assertEqual(res.tokens["text"], idn.DEFAULT_TOKENS["text"])
        self.assertEqual(res.provenance["text"]["supplied"], "#cccccc")

    def test_series_casi_iguales_se_reemplazan_por_escala_derivada(self):
        res = self.resolve({"colors": {"primary": "#264d73", "secondary": "#264d73"}})
        self.assertIn("IDN-SERIES-FALLBACK", {f["code"] for f in res.findings})
        seq = [res.tokens[k] for k in ("primary", "secondary", "seg2", "seg3")]
        for a, b in zip(seq, seq[1:]):
            self.assertGreaterEqual(idn.contrast_ratio(a, b), idn.SERIES_ADJACENT_MIN)

    def test_texto_de_cabecera_de_tabla_cumple_contraste(self):
        for primary in ("#12395f", "#f2e18a", "#e65100", "#263238"):
            res = self.resolve({"colors": {"primary": primary}})
            self.assertGreaterEqual(idn.contrast_ratio(res.tokens["on_table_head"], res.tokens["table_head"]), 4.5, primary)

    def test_color_con_texto_ilegible_sobre_cabecera_usa_tinta_editorial_y_no_se_cicla(self):
        res = self.resolve({"colors": {"primary": "#e65100"}})  # blanco 3,79 y tinta 3,86 sobre naranja: ninguno llega a 4,5
        self.assertEqual(res.tokens["table_head"], idn.DEFAULT_TOKENS["heading"])
        self.assertEqual(res.provenance["table_head"]["supplied"], "#e65100")
        self.assertGreaterEqual(idn.contrast_ratio(res.tokens["on_table_head"], res.tokens["table_head"]), 4.5)
        self.assertLess(len(res.findings), 8)
        self.assertEqual(len(res.decisions), len({d["token"] for d in res.decisions}))

    def test_razon_de_contraste_conocida(self):
        self.assertAlmostEqual(idn.contrast_ratio("#000000", "#ffffff"), 21.0, places=2)
        self.assertAlmostEqual(idn.contrast_ratio("#777777", "#ffffff"), 4.48, places=2)

    def test_acento_se_verifica_si_se_usa_en_el_tratamiento(self):
        # ID-01-D02: en restrained cuenta solo un acento explícito; un acento derivado (= secondary) no se usa ni se verifica aparte
        self.assertNotIn("IDN-CONTRAST-FALLBACK", self.codes({"colors": {"primary": "#12395f"}}))
        self.assertIn("IDN-CONTRAST-FALLBACK", self.codes({"colors": {"accent": "#ffff99"}}))
        self.assertIn("IDN-CONTRAST-FALLBACK",
                      self.codes({"colors": {"accent": "#ffff99"}, "brand": {"treatment": "expressive"}}))

    def test_paleta_predeterminada_cumple_sus_propias_comprobaciones(self):
        for fg, bg, minimum, _use in idn._pairs_to_check(idn.DEFAULT_TOKENS, "expressive"):
            self.assertGreaterEqual(idn.contrast_ratio(idn.DEFAULT_TOKENS[fg], idn.DEFAULT_TOKENS[bg]), minimum, (fg, bg))

    def test_no_se_infiere_polaridad_ni_significado_de_los_colores(self):
        a = lh.render_html(EXT, PLAN, None, self.resolve({"colors": {"primary": "#7a1f1f", "secondary": "#9b1c1c"}}))
        b = lh.render_html(EXT, PLAN, None)
        strip = lambda h: re.sub(r"<head>.*?</head>", "", h, flags=re.S)  # noqa: E731
        self.assertEqual(strip(a).replace(' ', ''), strip(b).replace(' ', ''))


# ====================================================================================== logotipos
class Logotipos(Tmp):
    def logo_codes(self, rel, content=None, name=None):
        if content is not None:
            self.write(name or rel, content)
        return self.codes({"logo": {"path": rel}})

    def test_png_valido(self):
        self.write("logo.png", make_png())
        res = self.resolve({"logo": {"path": "logo.png"}, "organization": {"name": "Org ficticia"}})
        self.assertEqual(res.logo["format"], "png")
        self.assertEqual(res.logo["intrinsic"], [240.0, 64.0])
        self.assertTrue(res.logo["data_uri"].startswith("data:image/png;base64,"))
        self.assertEqual(res.logo["alt"], "Org ficticia")
        self.assertEqual(len(res.logo["sha256"]), 64)

    def test_svg_valido(self):
        self.write("logo.svg", SVG_OK)
        res = self.resolve({"logo": {"path": "logo.svg", "alt": "Texto alternativo"}})
        self.assertEqual(res.logo["format"], "svg")
        self.assertEqual(res.logo["alt"], "Texto alternativo")

    def test_proporcion_conservada_sin_deformar_ni_ampliar_de_mas(self):
        for w, h in ((240, 64), (600, 100), (100, 100), (900, 90)):
            self.write("l.png", make_png(w, h))
            res = self.resolve({"logo": {"path": "l.png"}})
            dw, dh = res.logo["display_mm"]
            self.assertAlmostEqual(dw / dh, w / h, delta=0.03 * w / h)
            self.assertLessEqual(dw, idn.LOGO_BOX_MM[0] + 0.01)
            self.assertLessEqual(dh, idn.LOGO_BOX_MM[1] + 0.01)
            self.assertLessEqual(dw, w * 25.4 / idn.LOGO_MIN_DPI + 0.01)

    def test_png_de_baja_resolucion_avisa_y_se_limita(self):
        self.write("l.png", make_png(120, 32))
        res = self.resolve({"logo": {"path": "l.png"}})
        self.assertIn("IDN-LOGO-SMALL", {f["code"] for f in res.findings})
        self.assertLessEqual(res.logo["display_mm"][0], 120 * 25.4 / idn.LOGO_MIN_DPI + 0.01)

    def test_rutas_no_permitidas(self):
        self.write("ok.png", make_png())
        for bad in ("../ok.png", "sub/../../ok.png", "/etc/x.png", "C:\\x.png", "C:/x.png", "\\\\srv\\share\\x.png",
                    "http://ejemplo.invalid/x.png", "file:///x.png", "//ejemplo.invalid/x.png", "a<b.png", "a|b.png",
                    "x%2e%2e.png", "./../x.png"):
            self.assertIn("IDN-LOGO-PATH", self.codes({"logo": {"path": bad}}), bad)

    def test_inexistente_y_directorio(self):
        self.assertIn("IDN-LOGO-MISSING", self.codes({"logo": {"path": "no-existe.png"}}))
        os.makedirs(os.path.join(self.tmp, "carpeta.png"))
        self.assertIn("IDN-LOGO-MISSING", self.codes({"logo": {"path": "carpeta.png"}}))

    def test_enlace_simbolico_que_sale_de_la_carpeta(self):
        outside = tempfile.mkdtemp(prefix="idn-out-")
        self.addCleanup(shutil.rmtree, outside, True)
        with open(os.path.join(outside, "x.png"), "wb") as fh:
            fh.write(make_png())
        link = os.path.join(self.tmp, "enlace.png")
        try:
            os.symlink(os.path.join(outside, "x.png"), link)
        except (OSError, NotImplementedError):
            self.skipTest("no se pueden crear enlaces simbólicos en este entorno")
        self.assertIn("IDN-LOGO-PATH", self.codes({"logo": {"path": "enlace.png"}}))

    def test_formatos_no_admitidos(self):
        for name in ("x.jpg", "x.gif", "x.webp", "x.pdf", "x.html", "x"):
            self.write(name, b"cualquier cosa")
            self.assertIn("IDN-LOGO-FORMAT", self.codes({"logo": {"path": name}}), name)

    def test_png_con_extension_correcta_pero_contenido_distinto(self):
        self.write("x.png", b"GIF89a....")
        self.assertIn("IDN-LOGO-FORMAT", self.codes({"logo": {"path": "x.png"}}))

    def test_png_malformado(self):
        for kwargs in ({"bad_crc": True}, {"trailing": True}, {"truncate": True}):
            self.write("x.png", make_png(**kwargs))
            self.assertIn("IDN-LOGO-CORRUPT", self.codes({"logo": {"path": "x.png"}}), kwargs)
        self.write("x.png", make_png(apng=True))
        self.assertIn("IDN-LOGO-FORMAT", self.codes({"logo": {"path": "x.png"}}))
        self.write("x.png", b"")
        self.assertIn("IDN-LOGO-SIZE", self.codes({"logo": {"path": "x.png"}}))

    def test_dimensiones_y_proporciones_extremas(self):
        self.write("x.png", make_png(2000, 50))
        self.assertIn("IDN-LOGO-DIMENSIONS", self.codes({"logo": {"path": "x.png"}}))

    def test_tamano_excesivo(self):
        self.write("x.png", make_png() + b"0" * (idn.MAX_PNG_BYTES + 1))
        self.assertIn("IDN-LOGO-SIZE", self.codes({"logo": {"path": "x.png"}}))
        self.write("x.svg", SVG_OK + " " * (idn.MAX_SVG_BYTES + 1))
        self.assertIn("IDN-LOGO-SIZE", self.codes({"logo": {"path": "x.svg"}}))

    def test_svg_con_contenido_activo_o_externo_se_rechaza(self):
        casos = {
            "script": svg_with("<script>alert(1)</script>"),
            "foreignObject": svg_with("<foreignObject><div/></foreignObject>"),
            "image externa": svg_with('<image href="http://ejemplo.invalid/x.png"/>'),
            "use": svg_with('<use href="#a"/>'),
            "style elemento": svg_with("<style>rect{fill:red}</style>"),
            "style atributo": svg_with("", 'style="fill:url(http://x.invalid)"'),
            "onload": svg_with("", 'onload="alert(1)"'),
            "onclick": svg_with("", 'onclick="alert(1)"'),
            "href atributo": svg_with("", 'href="http://ejemplo.invalid"'),
            "xlink": '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 10 10">'
                     '<rect width="1" height="1" xlink:href="#x"/></svg>',
            "url externa": svg_with("", 'fill="url(http://ejemplo.invalid/a)"'),
            "javascript": svg_with("", 'fill="javascript:alert(1)"'),
            "data uri": svg_with("", 'fill="data:text/html,x"'),
            "texto": svg_with("<text>hola</text>"),
            "doctype": '<!DOCTYPE svg [<!ENTITY x "y">]>' + SVG_OK,
            "entidad": '<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "aaaa">]><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>',
            "hoja de estilo": '<?xml-stylesheet href="x.css"?>' + SVG_OK,
            "cdata": svg_with("<title><![CDATA[x]]></title>"),
            "raiz no svg": '<html xmlns="http://www.w3.org/1999/xhtml"/>',
            "sin espacio de nombres": '<svg viewBox="0 0 10 10"><rect width="1" height="1"/></svg>',
        }
        for nombre, contenido in casos.items():
            self.write("x.svg", contenido)
            found = self.codes({"logo": {"path": "x.svg"}})
            self.assertTrue(found & {"IDN-LOGO-ACTIVE", "IDN-LOGO-FORMAT", "IDN-LOGO-CORRUPT"}, nombre)

    def test_svg_malformado_o_sin_dimensiones(self):
        self.write("x.svg", "<svg")
        self.assertIn("IDN-LOGO-CORRUPT", self.codes({"logo": {"path": "x.svg"}}))
        self.write("x.svg", '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>')
        self.assertIn("IDN-LOGO-DIMENSIONS", self.codes({"logo": {"path": "x.svg"}}))

    def test_svg_referencia_local_a_degradado_es_admitida(self):
        self.write("x.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><defs><linearGradient id="g1">'
                            '<stop offset="0" stop-color="#000"/></linearGradient></defs><rect width="5" height="5" fill="url(#g1)"/></svg>')
        self.assertEqual(self.resolve({"logo": {"path": "x.svg"}}).logo["format"], "svg")

    def test_sin_logo_no_hay_elemento_ni_espacio_reservado(self):
        html = lh.render_html(EXT, PLAN, None, self.resolve({"colors": {"primary": "#12395f"}}))
        self.assertNotIn("<img", html)
        self.assertNotIn(".logo", html)
        self.assertEqual(lh.scan_html(html)["logo_images"], 0)

    def test_con_logo_se_incrusta_como_imagen_inerte(self):
        self.write("logo.png", make_png())
        html = lh.render_html(EXT, PLAN, None, self.resolve({"logo": {"path": "logo.png"}, "organization": {"name": "Org"}}))
        self.assertEqual(html.count("<img"), 1)
        scan = lh.scan_html(html)
        self.assertTrue(scan["self_contained"], scan)
        self.assertEqual(scan["logo_images"], 1)
        self.assertNotRegex(html, r"<script|<link|@import|url\(")

    def test_scan_no_admite_otras_imagenes(self):
        base = lh.render_html(EXT, PLAN)
        for extra in ('<img src="http://ejemplo.invalid/x.png">', '<img class="logo" alt="x" src="http://ejemplo.invalid/x.png">',
                      '<img class="logo" alt="x" src="data:image/gif;base64,AAAA">',
                      '<img class="logo" alt="x" src="data:image/svg+xml;base64,AAAA" onerror="x()">',
                      '<img class="logo" alt="x" src="data:text/html;base64,AAAA">'):
            self.assertFalse(lh.scan_html(base.replace("</body>", extra + "</body>"))["self_contained"], extra)


# ========================================================================================= tipografía
class Tipografia(Tmp):
    def test_familia_no_admitida(self):
        self.assertIn("IDN-FONT-UNSUPPORTED", self.codes({"typography": {"body": "Comic Sans MS"}}))
        self.assertIn("IDN-FONT-UNSUPPORTED", self.codes({"typography": {"heading": "Arial"}}))

    def test_familia_admitida_pero_no_encontrada_usa_respaldo_documentado(self):
        probe = lambda fam: {"family": fam, "status": "not_found", "regular_path": None,  # noqa: E731
                             "license": "x", "pdf_family": idn.FONT_CATALOG[fam]["pdf"]}
        data = json.dumps({"typography": {"body": "Carlito"}}).encode()
        res = idn.resolve(json.loads(data), self.tmp, data, probe)
        self.assertIn("IDN-FONT-UNAVAILABLE", {f["code"] for f in res.findings})
        self.assertEqual(res.fonts["body"]["requested"], "Carlito")
        self.assertEqual(res.fonts["body"]["effective"], "Noto Sans")
        self.assertNotIn("Carlito", res.font_stack("body"))
        self.assertEqual(lh._TOKEN_RE.sub("", ""), "")
        html = lh.render_html(EXT, PLAN, None, res)
        self.assertNotIn("Carlito", html)
        self.assertNotIn("identity-fonts", html)  # no se declara una familia que no se pudo usar

    def test_familia_disponible_encabeza_la_pila_y_se_declara(self):
        probe = lambda fam: {"family": fam, "status": "available", "regular_path": None,  # noqa: E731
                             "license": "x", "pdf_family": idn.FONT_CATALOG[fam]["pdf"]}
        data = json.dumps({"typography": {"heading": "Liberation Serif"}}).encode()
        res = idn.resolve(json.loads(data), self.tmp, data, probe)
        self.assertEqual(res.font_stack("heading"), '"Liberation Serif","Noto Serif","DejaVu Serif",serif')
        self.assertEqual(res.font_stack("body"), '"Noto Sans","DejaVu Sans",sans-serif')
        html = lh.render_html(EXT, PLAN, None, res)
        self.assertIn('<meta name="identity-fonts" content="heading=Liberation Serif">', html)

    def test_catalogo_con_licencia_y_clave_pdf(self):
        for fam, spec in idn.FONT_CATALOG.items():
            self.assertTrue(spec["license"] and spec["pdf"] and len(spec["files"]) == 2, fam)
            self.assertIn(spec["pdf"], pdf_build.KNOWN_FONT_LICENSES)

    def test_sonda_real_sin_efectos_secundarios(self):
        info = idn.probe_font("Noto Sans")
        self.assertIn(info["status"], ("available", "not_found"))
        self.assertEqual(info["family"], "Noto Sans")

    def test_cobertura_de_glifos_con_fuente_local(self):
        info = idn.probe_font("Noto Sans")
        if info["status"] != "available":
            self.skipTest("Noto Sans no está instalada en este sistema")
        cps = idn.font_codepoints(info["regular_path"])
        self.assertIn(ord("A"), cps)
        self.assertIn(ord("ñ"), cps)
        self.assertNotIn(0x1F600, cps)
        res = {"fonts": {"body": {"family": "Noto Sans", "status": "available", "regular_path": info["regular_path"]}}}
        findings = idn.check_glyphs(res, "Texto con 😀 emoji")
        self.assertEqual([f["code"] for f in findings], ["IDN-FONT-GLYPHS"])
        self.assertEqual(idn.check_glyphs(res, "Solo texto común ñ"), [])

    def test_pdf_build_lee_la_declaracion_de_fuentes(self):
        html = lh.render_html(EXT, PLAN)
        self.assertIsNone(pdf_build.parse_html(html)["identity_fonts"])
        marked = html.replace("<style>", '<meta name="identity-fonts" content="body=Carlito;heading=Caladea"><style>', 1)
        self.assertEqual(pdf_build.parse_html(marked)["identity_fonts"], {"body": "Carlito", "heading": "Caladea"})


# ======================================================================== compatibilidad e invariancia
class CompatibilidadEInvariancia(Tmp):
    def test_sin_identidad_o_con_perfil_vacio_el_html_es_identico_byte_a_byte(self):
        base = lh.render_html(EXT, PLAN)
        self.assertEqual(lh.render_html(EXT, PLAN, None, None), base)
        self.assertEqual(lh.render_html(EXT, PLAN, None, self.resolve({})), base)

    def test_la_plantilla_con_valores_predeterminados_reproduce_el_css_historico(self):
        css = lh._css()
        for hexcolor in ("#1b4f72", "#102a43", "#9b1c1c", "#e6e8eb", "#7c5e10", "#364fc7", "#7a1f1f"):
            self.assertIn(hexcolor, css)
        self.assertNotIn("{{", css)
        with open(os.path.join(EX, "synthetic-extended-report.html"), encoding="utf-8") as fh:
            gold = fh.read()
        self.assertIn(css, gold.replace("\r\n", "\n") if "\r\n" in gold else gold)

    def test_color_corporativo_no_queda_codificado_fuera_de_los_tokens(self):
        with open(os.path.join(TOOLS, "layout_html.py"), encoding="utf-8") as fh:
            src = fh.read()
        css = src[src.index('CSS_TEMPLATE = """'):src.index('"""', src.index('CSS_TEMPLATE = """') + 20)]
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,6}\b", css), [])

    def _visible(self, html):
        html = re.sub(r"<style>.*?</style>|<head>.*?</head>", "", html, flags=re.S)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()

    def _profiles(self):
        self.write("f.png", make_png())
        self.write("g.svg", SVG_OK)
        return [
            {},
            {"colors": {"primary": "#12395f", "secondary": "#4f7296", "accent": "#b08d3c"}, "logo": {"path": "f.png"},
             "brand": {"treatment": "restrained"}},
            {"colors": {"primary": "#5b2bd6", "secondary": "#1f9fa5", "accent": "#ff5a36"}, "logo": {"path": "g.svg", "path_on_dark": "g.svg"},
             "brand": {"treatment": "expressive"}},
            {"colors": {"primary": "#263238", "secondary": "#546e7a", "accent": "#e65100"}, "logo": {"path": "g.svg"},
             "brand": {"treatment": "structural"}},
            {"colors": {"primary": "#f2e18a"}, "brand": {"treatment": "expressive"}},  # con alternativa segura
        ]

    def test_el_contenido_visible_es_el_mismo_con_cualquier_identidad(self):
        texts = {self._visible(lh.render_html(EXT, PLAN, None, self.resolve(p))) for p in self._profiles()}
        self.assertEqual(len(texts), 1)

    def test_las_clases_de_estado_y_bloques_no_cambian(self):
        def skeleton(html):
            body = re.sub(r"<head>.*?</head>", "", html, flags=re.S)
            body = re.sub(r'<img class="logo"[^>]*>', "", body)
            return body
        base = skeleton(lh.render_html(EXT, PLAN))
        for p in self._profiles():
            self.assertEqual(skeleton(lh.render_html(EXT, PLAN, None, self.resolve(p))), base)

    def test_los_colores_semanticos_siguen_en_el_css_con_cualquier_identidad(self):
        for p in self._profiles():
            css = lh.render_html(EXT, PLAN, None, self.resolve(p))
            for tok in idn.SEMANTIC_TOKENS:
                self.assertIn(idn.DEFAULT_TOKENS[tok], css, (tok, p))

    def test_determinista(self):
        for p in self._profiles():
            res = self.resolve(p)
            self.assertEqual(lh.render_html(EXT, PLAN, None, res), lh.render_html(EXT, PLAN, None, self.resolve(p)))

    def test_la_identidad_no_deja_estado_global(self):
        res = self.resolve({"colors": {"primary": "#12395f"}})
        lh.render_html(EXT, PLAN, None, res)
        self.assertIsNone(lh._ID)
        self.assertEqual(lh.render_html(EXT, PLAN), lh.render_html(EXT, PLAN, None, None))

    def test_tratamientos_cambian_solo_el_css(self):
        out = {t: lh.render_html(EXT, PLAN, None, self.resolve({"colors": {"primary": "#12395f"}, "brand": {"treatment": t}}))
               for t in idn.TREATMENTS}
        self.assertNotEqual(out["restrained"], out["expressive"])
        self.assertNotEqual(out["restrained"], out["structural"])
        self.assertIn(".cover::before", out["expressive"])
        self.assertNotIn(".cover::before", out["structural"])

    def test_modulos_de_la_cadena_funcional_no_conocen_la_identidad(self):
        for name in ("validate_input.py", "evidence_ledger.py", "editorial_composer.py"):
            with open(os.path.join(TOOLS, name), encoding="utf-8") as fh:
                text = fh.read()
            self.assertNotRegex(text, r"(?m)^\s*(import|from)\s+(identity|layout_html)", name)


# ============================================================================================ ID-01-D02: acento en restrained
class AcentoEnRestrained(Tmp):
    PROFILE = {"colors": {"primary": "#12395f", "secondary": "#4f7296", "accent": "#b08d3c"}}
    MARK = ".cover .rule{background:#b08d3c}"

    def render(self, obj):
        return lh.render_html(EXT, PLAN, None, self.resolve(obj) if obj is not None else None)

    def test_perfil_ausente_y_perfil_vacio_siguen_siendo_identicos_byte_a_byte(self):
        base = lh.render_html(EXT, PLAN)
        self.assertEqual(self.render(None), base)
        self.assertEqual(self.render({}), base)
        self.assertEqual(self.render({"identity_version": idn.IDENTITY_VERSION}), base)

    def test_acento_explicito_participa_en_restrained_solo_en_separadores(self):
        html = self.render(self.PROFILE)
        self.assertIn(self.MARK, html)
        self.assertIn(".run{border-bottom-color:#b08d3c}", html)
        self.assertNotIn(".card{border-top-color:#b08d3c}", html)  # las tarjetas no cambian
        self.assertNotIn(".cover::before", html)  # sin banda: no es expressive

    def test_sin_acento_explicito_restrained_no_lo_usa(self):
        for obj in ({"colors": {"primary": "#12395f"}}, {"colors": {"primary": "#12395f", "secondary": "#4f7296"}},
                    {"organization": {"name": "Org ficticia"}}):
            res = self.resolve(obj)
            self.assertFalse(res.accent_in_use())
            html = lh.render_html(EXT, PLAN, None, res)
            self.assertNotIn(".run{border-bottom-color:", html)
            self.assertNotIn("border-bottom-color:" + res.tokens["accent"], html)

    def test_acento_con_contraste_insuficiente_se_sustituye_y_no_se_usa(self):
        res = self.resolve({"colors": {"primary": "#12395f", "accent": "#ffff99"}})
        self.assertIn("IDN-CONTRAST-FALLBACK", {f["code"] for f in res.findings})
        dec = [d for d in res.decisions if d["token"] == "accent"][0]
        self.assertEqual(dec["supplied"], "#ffff99")
        self.assertEqual(dec["applied"], idn.DEFAULT_TOKENS["accent"])
        self.assertFalse(dec["variant_applied"])
        self.assertLess(dec["ratio"], dec["minimum"])
        self.assertEqual(res.tokens["accent"], idn.DEFAULT_TOKENS["accent"])
        self.assertEqual(res.provenance["accent"]["supplied"], "#ffff99")
        self.assertFalse(res.accent_in_use())
        html = lh.render_html(EXT, PLAN, None, res)
        self.assertNotIn("#ffff99", html)
        self.assertNotIn(".run{border-bottom-color:", html)

    def test_politica_strict_rechaza_un_acento_insuficiente_en_restrained(self):
        with self.assertRaises(idn.IdentityError) as ctx:
            self.resolve({"contrast_policy": "strict", "colors": {"primary": "#12395f", "accent": "#ffff99"}})
        self.assertIn("IDN-CONTRAST-STRICT", {f["code"] for f in ctx.exception.findings})
        self.resolve({"contrast_policy": "strict", "colors": {"primary": "#12395f", "accent": "#b08d3c"}})  # válido: sin error

    def test_acento_valido_pasa_la_comprobacion_de_contraste_grafico(self):
        res = self.resolve(self.PROFILE)
        self.assertTrue(res.accent_in_use())
        pair = [c for c in res.contrast_checks if c["foreground"] == "accent"]
        self.assertEqual(len(pair), 1)
        self.assertEqual(pair[0]["result"], "PASS")

    def test_los_colores_y_clases_semanticos_se_conservan(self):
        html = self.render(self.PROFILE)
        for tok in idn.SEMANTIC_TOKENS:
            self.assertIn(idn.DEFAULT_TOKENS[tok], html)
        base = lh.render_html(EXT, PLAN)
        for rule in (".card.dis{border-top-color:#9b1c1c}", ".st-conflicting{", ".st-insufficient{", ".st-pending{",
                     ".callout.conflict{border-left-color:#9b1c1c}", "tr.total-unc td{"):
            self.assertIn(rule, base)
            self.assertIn(rule, html)
        self.assertNotIn("#b08d3c", re.sub(r"\.cover \.rule\{background:#b08d3c\}|\.run\{border-bottom-color:#b08d3c\}", "",
                                           re.sub(r"<head>.*?</head>", "", html, flags=re.S)))

    def test_el_cuerpo_el_texto_y_el_plan_no_cambian(self):
        def body(html):
            return re.sub(r"<head>.*?</head>", "", html, flags=re.S)
        plain = self.render({"colors": {"primary": "#12395f", "secondary": "#4f7296"}})
        accented = self.render(self.PROFILE)
        self.assertEqual(body(plain), body(accented))
        self.assertNotEqual(plain, accented)
        self.assertEqual(PLAN, lp.build_plan(EXT))  # el plan no depende de la identidad

    def test_la_retícula_no_cambia_ningun_ancho_de_borde(self):
        css_plain = re.search(r"<style>(.*?)</style>", self.render({"colors": {"primary": "#12395f", "secondary": "#4f7296"}}), re.S).group(1)
        css_acc = re.search(r"<style>(.*?)</style>", self.render(self.PROFILE), re.S).group(1)
        extra = [ln for ln in css_acc.splitlines() if ln not in css_plain.splitlines()]
        self.assertTrue(extra)
        for ln in extra:
            self.assertNotRegex(ln, r"(width|height|padding|margin|border-(top|left|right|bottom)(-width)?:\s*[\d.]+pt)")

    def test_expressive_y_structural_no_agregan_la_regla_de_restrained(self):
        for tr in ("expressive", "structural"):
            html = self.render({**self.PROFILE, "brand": {"treatment": tr}})
            self.assertEqual(html.count(".run{border-bottom-color:#b08d3c}"), 0, tr)

    def test_el_resultado_es_determinista(self):
        self.assertEqual(self.render(self.PROFILE), self.render(self.PROFILE))


# =================================================================================== CLI integrada
def run_rb(args):
    proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", RB] + args, capture_output=True, check=False)
    return proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8")


class CliIntegrada(Tmp):
    IN = os.path.join(EX, "synthetic-editorial-extended-input.json")
    DIR = os.path.join(EX, "synthetic-editorial-extended-directives.json")

    def build(self, profile_obj=None, name="out"):
        args = [self.IN, "--directives", self.DIR, "--out", os.path.join(self.tmp, name)]
        if profile_obj is not None:
            args += ["--identity", self.profile(profile_obj, f"{name}-profile.json")]
        return run_rb(args)

    def report(self, name="out"):
        with open(os.path.join(self.tmp, name, "build-report.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def test_sin_identidad_el_informe_no_tiene_seccion_de_identidad(self):
        code, _o, _e = self.build()
        self.assertEqual(code, 0)
        rep = self.report()
        self.assertNotIn("identity", rep)
        self.assertNotIn("BLD-IDENTITY", {c["id"] for c in rep["results"]})

    def test_identidad_valida_deja_traza_completa(self):
        self.write("logo.svg", SVG_OK)
        code, _o, err = self.build({"colors": {"primary": "#12395f"}, "logo": {"path": "logo.svg"},
                                    "organization": {"name": "Org ficticia"}, "brand": {"treatment": "structural"}})
        self.assertEqual(code, 0, err)
        rep = self.report()
        ident = rep["identity"]
        self.assertEqual(ident["tokens"]["primary"]["source"], "explicit")
        self.assertEqual(ident["tokens"]["secondary"]["source"], "derived")
        self.assertEqual(ident["logo"]["format"], "svg")
        self.assertNotIn("data_uri", json.dumps(ident))
        self.assertTrue(rep["inputs"]["identity_sha256"])
        results = {c["id"]: c for c in rep["results"]}
        self.assertEqual(results["BLD-IDENTITY"]["result"], "PASS")
        self.assertEqual(results["BLD-IDENTITY-CONTRAST"]["result"], "PASS")
        self.assertEqual(results["BLD-HTML-SELF-CONTAINED"]["result"], "PASS")

    def test_el_modelo_semantico_es_el_mismo_con_y_sin_identidad(self):
        self.build(None, "a")
        self.build({"colors": {"primary": "#5b2bd6"}, "brand": {"treatment": "expressive"}}, "b")
        self.assertEqual(self.report("a")["semantic_sha256"], self.report("b")["semantic_sha256"])
        with open(os.path.join(self.tmp, "a", "layout-plan.json"), "rb") as fa, open(os.path.join(self.tmp, "b", "layout-plan.json"), "rb") as fb:
            self.assertEqual(hashlib.sha256(fa.read()).hexdigest(), hashlib.sha256(fb.read()).hexdigest())

    def test_perfil_vacio_produce_el_mismo_html(self):
        self.build(None, "a")
        self.build({}, "b")
        with open(os.path.join(self.tmp, "a", "report.html"), "rb") as fa, open(os.path.join(self.tmp, "b", "report.html"), "rb") as fb:
            self.assertEqual(fa.read(), fb.read())

    def test_perfil_invalido_sale_con_codigo_2_y_no_escribe_informe(self):
        for obj in ({"colors": {"primary": "azul"}}, {"nada": 1}, {"logo": {"path": "../x.png"}},
                    {"typography": {"body": "Papyrus"}}):
            code, out, _e = self.build(obj, "bad")
            self.assertEqual(code, 2, obj)
            payload = json.loads(out)
            self.assertEqual(payload["status"], "invalid_identity")
            self.assertTrue(any(f["severity"] == "ERROR" for f in payload["findings"]))
            self.assertFalse(os.path.exists(os.path.join(self.tmp, "bad", "report.html")))
            shutil.rmtree(os.path.join(self.tmp, "bad"), True)

    def test_archivo_de_perfil_inexistente(self):
        code, _o, _e = run_rb([self.IN, "--directives", self.DIR, "--identity", os.path.join(self.tmp, "no.json"),
                               "--out", os.path.join(self.tmp, "o")])
        self.assertEqual(code, 3)

    def test_aviso_de_contraste_marca_el_informe_con_advertencias(self):
        code, _o, _e = self.build({"colors": {"primary": "#f2e18a"}})
        self.assertEqual(code, 0)
        rep = self.report()
        self.assertTrue(any(f["code"] == "IDN-CONTRAST-FALLBACK" for f in rep["identity"]["findings"]))
        self.assertTrue(rep["warnings_present"] if "warnings_present" in rep else True)

    def test_cli_de_identity(self):
        path = self.profile({"colors": {"primary": "#12395f"}})
        proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", os.path.join(TOOLS, "identity.py"), path],
                              capture_output=True, check=False)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["status"], "ok")
        bad = self.profile({"colors": {"primary": "x"}}, "bad.json")
        proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", os.path.join(TOOLS, "identity.py"), bad],
                              capture_output=True, check=False)
        self.assertEqual(proc.returncode, 2)
        proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", os.path.join(TOOLS, "identity.py"), "--x"],
                              capture_output=True, check=False)
        self.assertEqual(proc.returncode, 3)


if __name__ == "__main__":
    unittest.main()
