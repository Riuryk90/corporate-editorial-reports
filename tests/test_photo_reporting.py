"""Fotografía y contraste: el informe no declara más de lo que midió (CER-RELEASE-CLOSURE-01: H-2, H-3, H-4).

Datos e imágenes ficticios. Las pruebas que necesitan navegador o Pillow se omiten de forma visible si faltan."""

import base64
import io
import os
import sys
import tempfile
import unittest
import zlib
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

import art_direction  # noqa: E402
import layout_probe  # noqa: E402
import pdf_build  # noqa: E402
import photo_contrast  # noqa: E402
import photo_library  # noqa: E402
import question_report  # noqa: E402

PICTURE = ('<figure class="ph" data-photo="f1" style="position:absolute;left:0;top:0;width:100mm;height:60mm;margin:0">'
           '<img alt="" style="width:100%;height:100%" src="data:image/gif;base64,R0lGODlhAQABAIAAAP///wAAACwAAAAAAQABAAACAkQBADs=">'
           "</figure>")
BROWSER = photo_library.PILImage is not None and pdf_build.find_edge() is not None


def page(inner):
    return ('<!DOCTYPE html><html><head><style>body{margin:0}section.page{position:relative;width:100mm;height:60mm;'
            f'background:#fff}}</style></head><body><section class="page">{inner}</section></body></html>')


A, B = b"\xff\xd8imagen-A\xff\xd9", b"\xff\xd8imagen-B\xff\xd9"     # dos «JPEG» distintos: solo importan sus bytes
FULL = (1754, 1240, 841.89, 595.28)                                # píxeles y puntos de dibujo: A4 apaisada a 150 ppp


def report(*images):
    """Documento con una fotografía por página: la n-ésima imagen, identificada f1, f2…"""
    return "".join(f'<section class="page"><figure class="ph full" data-photo="f{n}"><img src="data:image/jpeg;base64,'
                   f'{base64.b64encode(data).decode()}" alt=""></figure></section>' for n, data in enumerate(images, 1))


def pdf(*pages):
    """PDF mínimo y completo. Por página: (bytes, ancho px, alto px, ancho pt, alto pt[, filtro]) o None. La misma imagen
    en dos páginas es un solo objeto, como en el navegador."""
    objects, images, kids = {}, {}, []

    def add(body, stream=None):
        number = len(objects) + 3
        extra = b"" if stream is None else b"\nstream\n" + stream + b"\nendstream"
        objects[number] = body.encode() + extra
        return number

    for spec in pages:
        resources, content = "", b""
        if spec:
            data, width, height, w_pt, h_pt, *kind = spec
            filt, stored = ("FlateDecode", zlib.compress(data)) if kind else ("DCTDecode", data)
            key = (stored, width, height)
            images[key] = images.get(key) or add(f"<</Type /XObject /Subtype /Image /Width {width} /Height {height} "
                                                 f"/Filter /{filt} /Length {len(stored)}>>", stored)
            resources = f"/XObject <</I0 {images[key]} 0 R>>"
            content = f"q {w_pt} 0 0 {h_pt} 0 0 cm /I0 Do Q".encode()
        contents = add(f"<</Length {len(content)}>>", content)
        kids.append(add(f"<</Type /Page /Parent 2 0 R /Resources <<{resources}>> /Contents {contents} 0 R>>"))
    objects[1] = b"<</Type /Catalog /Pages 2 0 R>>"
    objects[2] = ("<</Type /Pages /Kids [" + " ".join(f"{k} 0 R" for k in kids) + "]>>").encode()
    return b"%PDF-1.4\n" + b"".join(b"%d 0 obj\n%s\nendobj\n" % (n, body) for n, body in sorted(objects.items()))


class Resolution(unittest.TestCase):
    def check(self, data, document, *items):
        kept = [{"page": n, "photo": f"f{n}", "embedded_px": [1754, 1240], "ppi_embedded": 150, "ppi_requested": 150,
                 **extra} for n, extra in enumerate(items or ({},), 1)]
        found = question_report.check_photo_resolution(data, kept, document)
        return found[0]["result"], found[0]["detail"], kept

    def test_each_page_has_to_draw_the_picture_that_was_embedded_in_it(self):
        state, detail, kept = self.check(pdf((A, *FULL), (B, *FULL)), report(A, B), {}, {})
        self.assertEqual(state, "PASS", detail)
        self.assertEqual([(i["in_pdf"], i["ppi_drawn"]) for i in kept], [(True, 150), (True, 150)])
        # mismas dimensiones, otra imagen: falta una, o están cambiadas de página
        for wrong in (pdf((A, *FULL), None), pdf((A, *FULL), (A, *FULL)), pdf((B, *FULL), (A, *FULL))):
            state, detail, kept = self.check(wrong, report(A, B), {}, {})
            self.assertEqual(state, "WARN", detail)
            self.assertFalse(kept[1]["in_pdf"])
            self.assertIn("p.2 f2", detail)

    def test_reusing_one_picture_on_two_pages_is_legitimate(self):
        state, detail, _kept = self.check(pdf((A, *FULL), (A, *FULL)), report(A, A), {}, {})
        self.assertEqual(state, "PASS", detail)

    def test_fewer_pixels_or_a_larger_drawing_are_reported(self):
        small = (b"\xff\xd8otra\xff\xd9", 877, 620, 841.89, 595.28)
        self.assertEqual(self.check(pdf(small), report(A))[0], "WARN")
        state, detail, kept = self.check(pdf((A, 1754, 1240, 1683.78, 1190.56)), report(A))
        self.assertEqual((state, kept[0]["ppi_drawn"]), ("WARN", 75), detail)

    def test_what_cannot_be_identified_is_never_a_pass(self):
        recompressed = self.check(pdf((b"pixeles", *FULL, "flate")), report(A))
        self.assertEqual((recompressed[0], recompressed[2][0]["in_pdf"]), ("NOT_TESTED", None), recompressed[1])
        fragment = b"%PDF-1.4\n1 0 obj\n<< /Type /XObject /Subtype /Image /Width 1754 /Height 1240 >>\nendobj\n"
        self.assertEqual(self.check(fragment, report(A))[0], "NOT_TESTED")

    def test_no_photographs_no_control(self):
        self.assertEqual(question_report.check_photo_resolution(pdf(None), [], ""), [])

    @unittest.skipUnless(BROWSER, "NOT TESTED: requiere Pillow y el navegador local")
    def test_two_real_pictures_of_equal_size_are_told_apart_in_a_printed_pdf(self):
        pictures = []
        for color in ((180, 40, 40), (40, 60, 160)):
            buffer = io.BytesIO()
            photo_library.PILImage.new("RGB", (600, 400), color).save(buffer, "JPEG", quality=80)
            pictures.append(buffer.getvalue())

        def printed(*data):
            style = ('<style>@page{size:100mm 66mm;margin:0}body{margin:0}.page{width:100mm;height:66mm;break-after:page;'
                     'overflow:hidden}figure{margin:0}img{display:block;width:99mm;height:66mm}</style>')
            doc = f"<!DOCTYPE html><html><head>{style}</head><body>{report(*data)}</body></html>"
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                source, target = os.path.join(tmp, "f.html"), os.path.join(tmp, "f.pdf")
                with open(source, "w", encoding="utf-8") as fh:
                    fh.write(doc)
                pdf_build.print_to_pdf(pdf_build.find_edge(), source, target)
                with open(target, "rb") as fh:
                    return fh.read()

        size = {"embedded_px": [600, 400]}
        state, detail, _kept = self.check(printed(*pictures), report(*pictures), size, size)
        self.assertEqual(state, "PASS", detail)
        state, detail, _kept = self.check(printed(pictures[0], pictures[0]), report(*pictures), size, size)
        self.assertEqual(state, "WARN", detail)


class Coverage(unittest.TestCase):
    SECTIONS = [("cover", None, '<figure data-photo="f1"></figure>'), ("index", None, ""), ("question", "1", ""),
                ("back", None, "")]
    PHOTOS = [{"id": "f1", "license": "propia", "distribution": True}, {"id": "f2", "license": "unknown", "distribution": False}]

    def test_unmet_preference_names_each_page_and_reason(self):
        selection = {"assigned": {"cover": {"photo": "f1", "placed": True, "others": []}},
                     "needs": [{"where": "back", "rejected": [{"photo": "f2", "reason": "recorte no admitido"}]}]}
        found = art_direction.coverage("premium", self.SECTIONS, self.PHOTOS, selection,
                                       placements=[{"page": 1, "photo": "f1"}])
        self.assertIs(found["met"], False)
        reasons = {p["page"]: p["reason"] for p in found["pages_without_photo"]}
        self.assertIn("el plan no pide", reasons[2])
        self.assertIn("recorte no admitido", reasons[4])
        self.assertEqual([p["state"] for p in found["photos"]], ["colocada", "evaluada y descartada"])
        self.assertEqual(art_direction.coverage_check(found)["result"], "WARN")

    def test_without_art_direction_discards_are_not_invented(self):
        found = art_direction.coverage("visual", self.SECTIONS, self.PHOTOS, placements=[{"page": 1, "photo": "f1"}])
        self.assertEqual(found["photos"][1]["state"], "sin registro de evaluación")

    def test_no_quantity_asked_no_control(self):
        for preference in (None, "institucional"):
            self.assertIsNone(art_direction.coverage_check(art_direction.coverage(preference, self.SECTIONS, self.PHOTOS)))


class ContrastAbstains(unittest.TestCase):
    def test_without_a_layout_model_the_control_abstains_with_its_reason(self):
        lost = {"model": None, "via": None, "reason": "salida vacía"}
        with mock.patch.object(photo_library, "PILImage", object()), \
                mock.patch.object(pdf_build, "find_edge", lambda: "navegador-ficticio"), \
                mock.patch.object(layout_probe, "measure_detail", lambda *_a, **_k: lost):
            found = photo_contrast.measure(page(PICTURE + "<p>Texto</p>"))
        self.assertEqual((found["status"], found["measured"]), ("NOT_TESTED", 0))
        self.assertIn("salida vacía", found["detail"])


@unittest.skipUnless(BROWSER, "NOT TESTED: requiere Pillow y el navegador local")
class Contrast(unittest.TestCase):
    def test_nothing_to_measure_is_not_a_pass(self):
        found = photo_contrast.measure(page("<p>Texto sobre fondo liso</p>"))
        self.assertEqual((found["status"], found["measured"], found["expected"]), ("N_A", 0, 0))

    def test_text_left_unmeasured_is_not_a_pass(self):
        element = {"bg": None, "fg": [0, 0, 0], "r": [], "pt": 10, "text": "sin caja"}
        found = photo_contrast.measure(page("<p>x</p>"), [{"size": [100, 60], "els": [element]}])
        self.assertEqual((found["status"], found["measured"], found["expected"]), ("NOT_TESTED", 0, 1))

    def test_translucent_panel_over_a_picture_is_measured_not_assumed_flat(self):
        panel = ('<div style="position:absolute;left:5mm;top:5mm;width:80mm;height:30mm;background:rgba(0,0,0,.93)">'
                 '<p style="color:#fff;margin:2mm">Sobre panel translúcido</p></div>')
        solid = panel.replace("rgba(0,0,0,.93)", "rgb(0,0,0)")
        for html, over_picture in ((panel, True), (solid, False)):
            found = layout_probe.measure(page(PICTURE + html))
            self.assertIsNotNone(found, "el navegador no devolvió el modelo por ninguna vía")
            element = next(e for e in found[0]["els"] if e["text"].startswith("Sobre panel"))
            self.assertEqual(element["bg"] is None, over_picture, element["bg"])
        measured = photo_contrast.measure(page(PICTURE + panel))
        self.assertEqual((measured["status"], measured["measured"]), ("PASS", 1))

    def test_low_contrast_over_a_picture_fails(self):
        found = photo_contrast.measure(page(PICTURE + '<p style="position:absolute;left:5mm;top:5mm;color:#ddd">Pálido</p>'))
        self.assertEqual(found["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
