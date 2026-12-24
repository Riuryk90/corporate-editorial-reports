"""Curaduría, encuadre y calidad fotográfica: reglas que rechazan, avisan o se abstienen."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))

import art_direction as art  # noqa: E402
import photo_contrast  # noqa: E402
import photo_library  # noqa: E402


def photo(ident, **extra):
    base = {"id": ident, "pixels": (6000, 4000), "focal": (0.5, 0.5), "concepts": ["vision"], "tags": set(), "cliches": [],
            "subjects": ["banca"], "functions": ["estrategica"], "authenticity": "documental", "subject_box": None,
            "metrics": {"sharpness": 120.0, "warmth": 0.0, "saturation": 0.3, "dhash": f"{abs(hash(ident)) % 16 ** 16:016x}"},
            "keep": [], "metaphor": {}, "place_shown": "", "license": "declarada", "distribution": False, "crop": None}
    return dict(base, **extra)


def need(where="page:1", function=None, slot="side", concepts=("vision",), subjects=("banca",)):
    return {"where": where, "slot": slot, "function": function, "subjects": list(subjects), "concepts": list(concepts),
            "pinned": None, "order": 1}


class Metaphor(unittest.TestCase):
    def test_a_justified_metaphor_outranks_an_unexplained_one(self):
        wanted = need(subjects=("morosidad",))
        bare = photo("A", subjects=["carretera"])
        explained = photo("B", subjects=["carretera"], metaphor={"property": "bifurcación: hay que elegir",
                                                                "alternative_reading": "viaje"})
        self.assertGreater(art.rank(explained, wanted, [], []), art.rank(bare, wanted, [], []))
        self.assertEqual(art._lost_on(art.rank(explained, wanted, [], []), art.rank(bare, wanted, [], [])),
                         "metáfora justificada")


class Place(unittest.TestCase):
    def test_another_recognisable_place_cannot_pose_as_the_reports_own(self):
        foreign = photo("A", place_shown="Lisboa, Portugal")
        why = art.reject(foreign, need(function="operacion"), [], [], None, False, "Chile")
        self.assertIn("no puede presentarse como propia de Chile", why)
        self.assertEqual(art.reject(foreign, need(function="estrategica"), [], [], None, False, "Chile"), "")
        self.assertTrue(art.elsewhere(foreign, "Chile"))
        self.assertLess(art.rank(foreign, need(), [], [], "Chile"), art.rank(photo("B"), need(), [], [], "Chile"))

    def test_nothing_is_assumed_without_both_places(self):
        self.assertFalse(art.elsewhere(photo("A"), "Chile"))
        self.assertFalse(art.elsewhere(photo("A", place_shown="Lisboa"), ""))
        self.assertFalse(art.elsewhere(photo("A", place_shown="Valparaíso, Chile"), "Chile"))

    def test_the_territory_is_a_declared_text(self):
        self.assertEqual(art.check_spec({"territory": "Chile"}), "")
        self.assertIn("territory", art.check_spec({"territory": ["Chile"]}))


class Crop(unittest.TestCase):
    FACES = [[0.02, 0.35, 0.12, 0.55], [0.80, 0.35, 0.90, 0.55]]

    def test_protected_regions_move_the_crop_or_reject_the_photo(self):
        near = photo("A", keep=[[0.05, 0.3, 0.2, 0.6]], subject_box=[0.3, 0.2, 0.6, 0.9])
        focal = art.best_focal(near, "side")
        self.assertGreaterEqual(art.kept_regions(near, "side", focal), art.MIN_KEEP)
        apart = photo("B", keep=self.FACES)
        self.assertIn("corta una región", art.framing(apart, "side")[0])
        other = art.usable_slot(apart, need(slot="side"))[0]                  # en una página se prueba otra composición
        self.assertNotIn(other, (None, "side"))
        self.assertGreaterEqual(art.kept_regions(apart, other, art.framing(apart, other)[1]), art.MIN_KEEP)
        self.assertIn("corta una región", art.reject(dict(apart, keep=self.FACES + [[0.4, 0.0, 0.5, 0.05],
                      [0.4, 0.95, 0.5, 1.0]]), need(slot="side"), [], [], None, False))   # sin salida: no se usa

    def test_without_protected_regions_the_crop_is_the_same_as_before(self):
        plain = photo("A", subject_box=[0.6, 0.2, 0.9, 0.8], focal=(0.4, 0.5))
        self.assertIn(art.best_focal(plain, "side"), [(0.4, 0.5), (0.75, 0.5)])

    def test_catalog_ignores_malformed_regions(self):
        clean = photo_library._annotations({"keep": [[0.1, 0.1, 0.4, 0.4], [0.5, 0.5, 0.4, 0.9], "x", [0, 0, 2, 1]],
                                            "metaphor": "no es un objeto", "place_shown": None})
        self.assertEqual(clean["keep"], [[0.1, 0.1, 0.4, 0.4]])
        self.assertEqual((clean["metaphor"], clean["place_shown"]), ({}, ""))


@unittest.skipIf(photo_library.PILImage is None, "Pillow es opcional")
class Reframing(unittest.TestCase):
    def test_a_photo_that_does_not_fit_the_planned_slot_moves_with_its_own_crop(self):
        high = photo("A", keep=[[0.02, 0.35, 0.12, 0.55], [0.80, 0.35, 0.90, 0.55]])
        plan = {"cover": {"style": "type"}, "back": {"style": "light"}, "summary": None,
                "pages": [{"photo": {"id": None, "placement": "side-right", "why": "x", "optional": True,
                                     "concepts": ["vision"], "subjects": ["banca"]}}]}
        log = art.select(plan, {"subjects": ["banca"]}, [high], "premium", skip={"index"})
        art.apply(plan, log, [high])
        chosen = plan["pages"][0]["photo"]
        self.assertEqual(chosen["id"], "A")
        self.assertNotIn(chosen["placement"], ("side-right", "side-left"))
        self.assertNotIn("side-right", chosen["fits"])                        # no se vuelve a un hueco que la corta
        for place in chosen["fits"]:
            slot = {"band": "band", "wide": "wide"}[place]
            self.assertGreaterEqual(art.kept_regions(high, slot, high["focal_by_slot"][slot]), art.MIN_KEEP)
        self.assertIn("se usa la composición", " ".join(log["assigned"]["page:1"]["notes"]))

    def test_an_edge_aligned_crop_recovers_a_narrow_window(self):
        wide = photo("B", keep=[[0.02, 0.4, 0.2, 0.6], [0.3, 0.4, 0.33, 0.6]])  # caben las dos solo pegando el borde
        focal = art.best_focal(wide, "side")
        self.assertGreaterEqual(art.kept_regions(wide, "side", focal), art.MIN_KEEP)


class Quality(unittest.TestCase):
    def measured(self, painter, box=None):
        image = photo_library.PILImage.new("RGB", (400, 300), (128, 128, 128))
        painter(image)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.png")
            image.save(path)
            return art.metrics(path, box)

    @unittest.skipUnless(photo_library.PILImage is not None, "NOT TESTED: requiere Pillow (opcional)")
    def test_clipped_exposure_and_a_soft_subject_are_measured(self):
        burnt = self.measured(lambda im: im.paste((255, 255, 255), (0, 0, 400, 90)))
        self.assertGreater(burnt["highlights_clipped"], art.CLIPPED)

        def textured_right(im):
            for x in range(200, 400, 2):
                im.paste((255, 255, 255), (x, 0, x + 1, 300))
        split = self.measured(textured_right, [0.0, 0.0, 0.45, 1.0])
        self.assertLess(split["subject_sharpness"], split["sharpness"] / 2)


class Compression(unittest.TestCase):
    @unittest.skipIf(art.photo_library.PILImage is None, "sin Pillow")
    def test_heavy_jpeg_compression_is_measured(self):
        image = art.photo_library.PILImage.linear_gradient("L").convert("RGB")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            found = {}
            for quality in (85, 8):
                path = os.path.join(tmp, f"{quality}.jpg")
                image.save(path, quality=quality)
                found[quality] = art.metrics(path)["compression"]
        self.assertLess(found[85], art.HEAVY_COMPRESSION)
        self.assertGreater(found[8], art.HEAVY_COMPRESSION)


class LocalContrast(unittest.TestCase):
    def test_white_text_needs_a_dark_background_in_its_worst_patch(self):
        white = (255, 255, 255)
        self.assertGreater(photo_contrast.worst_ratio(white, [(10, 20, 30)] * 100), 4.5)
        mixed = [(10, 20, 30)] * 80 + [(235, 235, 235)] * 20
        self.assertLess(photo_contrast.worst_ratio(white, mixed), 1.6)
        self.assertEqual(photo_contrast.worst_ratio((128, 128, 128), [(0, 0, 0), (255, 255, 255)] * 10), 1.0)


if __name__ == "__main__":
    unittest.main()
