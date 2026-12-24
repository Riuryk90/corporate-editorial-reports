"""Fotografía y contraste: el informe no declara más de lo que midió (CER-RELEASE-CLOSURE-01: H-2, H-3, H-4).

Datos e imágenes ficticios. Las pruebas que necesitan navegador o Pillow se omiten de forma visible si faltan."""

import os
import sys
import unittest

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


def fake_pdf(width, height):
    return f"%PDF-1.4\n1 0 obj\n<< /Type /XObject /Subtype /Image /Width {width} /Height {height} >>\nendobj\n".encode()


class Resolution(unittest.TestCase):
    ITEM = {"page": 1, "photo": "f1", "embedded_px": [1754, 1240], "ppi_embedded": 150, "ppi_requested": 150}

    def test_the_pdf_has_to_keep_the_pixels_that_were_embedded(self):
        kept = [dict(self.ITEM)]
        self.assertEqual(question_report.check_photo_resolution(fake_pdf(1754, 1240), kept)[0]["result"], "PASS")
        self.assertTrue(kept[0]["in_pdf"])
        lost = [dict(self.ITEM)]
        self.assertEqual(question_report.check_photo_resolution(fake_pdf(877, 620), lost)[0]["result"], "WARN")
        self.assertFalse(lost[0]["in_pdf"])

    def test_no_photographs_no_control(self):
        self.assertEqual(question_report.check_photo_resolution(fake_pdf(1, 1), []), [])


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
            element = next(e for e in found[0]["els"] if e["text"].startswith("Sobre panel"))
            self.assertEqual(element["bg"] is None, over_picture, element["bg"])
        measured = photo_contrast.measure(page(PICTURE + panel))
        self.assertEqual((measured["status"], measured["measured"]), ("PASS", 1))

    def test_low_contrast_over_a_picture_fails(self):
        found = photo_contrast.measure(page(PICTURE + '<p style="position:absolute;left:5mm;top:5mm;color:#ddd">Pálido</p>'))
        self.assertEqual(found["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
