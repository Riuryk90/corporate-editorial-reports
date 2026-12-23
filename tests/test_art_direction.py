"""Dirección artística (CER-MACRO-09): pertinencia, puertas de calidad, clichés, ausencia de candidata e invariancia del texto.

Todas las imágenes son sintéticas, generadas aquí.
"""

import contextlib
import copy
import io
import json
import os
import random
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import art_direction as ad  # noqa: E402
import photo_library  # noqa: E402
import question_report  # noqa: E402
import test_planned as base  # noqa: E402

PIL = photo_library.PILImage is not None
DIRECTION = {"sector": "banca", "subjects": ["ciudad", "arquitectura"],
             "cover": {"function": "identidad", "concepts": ["vision"]},
             "back": {"function": "estrategica", "concepts": ["horizonte"]}}


def picture(path, seed, size=(2400, 1600), blocks=90):
    from PIL import Image, ImageDraw
    rnd = random.Random(seed)
    image = Image.new("RGB", size, (rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)))
    draw = ImageDraw.Draw(image)
    for _ in range(blocks):
        x, y = rnd.randrange(size[0]), rnd.randrange(size[1])
        draw.rectangle((x, y, x + rnd.randrange(60, 700), y + rnd.randrange(60, 500)),
                       fill=(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)))
    image.save(path, "JPEG", quality=88)


def photo(ident, **extra):
    """Entrada de catálogo ya cargada, sin archivo: basta para las reglas que no leen píxeles."""
    return {"id": ident, "path": None, "pixels": (6000, 4000), "concepts": [], "tags": set(), "category": "conceptual",
            "theme": None, "people": None, "tone": None, "crop": None, "focal": (0.5, 0.5), "distribution": False,
            "license": "unknown", "subjects": [], "functions": [], "cliches": [], "authenticity": "editorial",
            "subject_box": None, "sha256": ident, "annotated_by": "prueba", "title": None,
            "metrics": {"sharpness": 500.0, "warmth": 0.0, "saturation": 0.3, "dhash": f"{abs(hash(ident)) % 2 ** 64:016x}"},
            **extra}


def need(where="page:1", slot="side", subjects=(), concepts=(), function=None):
    return {"where": where, "slot": slot, "function": function, "subjects": list(subjects), "concepts": list(concepts),
            "pinned": None, "order": 1}


def one_page(spec):
    """Plan normalizado mínimo: una página con foto."""
    return {"cover": {"style": "type"}, "back": {"style": "light"}, "summary": None,
            "pages": [{"photo": {"id": None, "placement": "side-right", "why": "x", "concepts": [], "optional": True, **spec}}]}


def choose(spec, photos, preference="premium", direction=None, **kw):
    log = ad.select(one_page(spec), direction or DIRECTION, photos, preference, skip={"index"}, **kw)
    return (log["assigned"].get("page:1") or {}).get("photo"), log


class Rules(unittest.TestCase):
    def test_relevance_beats_attractiveness(self):
        pretty = photo("P-BONITA", concepts=["precision"], authenticity="documental",
                       metrics={"sharpness": 3000.0, "warmth": 0.0, "saturation": 0.3, "dhash": "f" * 16})
        plain_one = photo("P-CAJERO", subjects=["cajeros"], authenticity="escenificada", pixels=(3000, 2000))
        winner, log = choose({"subjects": ["cajeros"], "concepts": ["precision"]}, [pretty, plain_one])
        self.assertEqual(winner, "P-CAJERO")
        self.assertEqual(log["assigned"]["page:1"]["relation"], "directa")
        self.assertIn("relación con la página", log["assigned"]["page:1"]["others"][0]["reason"])

    def test_irrelevant_is_rejected_and_absence_is_a_result(self):
        winner, log = choose({"subjects": ["cajeros"]}, [photo("P-PAISAJE", subjects=["glaciar"])])
        self.assertIsNone(winner)
        self.assertEqual(log["needs"][0]["where"], "page:1")
        self.assertIn("IMG-01", log["needs"][0]["rejected"][0]["reason"])

    def test_low_resolution_is_rejected_not_enlarged(self):
        small = photo("P-CHICA", subjects=["cajeros"], pixels=(1000, 1100))
        self.assertIn("ppp", ad.reject(small, need(subjects=["cajeros"]), [], [], None, False))

    def test_crop_must_keep_the_subject(self):
        edge = photo("P-BORDE", subjects=["cajeros"], subject_box=[0.0, 0.1, 1.0, 0.9])
        self.assertIn("sujeto", ad.reject(edge, need(slot="side", subjects=["cajeros"]), [], [], None, False))
        side = photo("P-LADO", subjects=["cajeros"], subject_box=[0.75, 0.1, 0.95, 0.9])
        self.assertEqual(ad.reject(side, need(slot="side", subjects=["cajeros"]), [], [], None, False), "")
        self.assertGreater(ad.best_focal(side, "side")[0], 0.8)

    def test_people_are_not_beheaded_by_the_band(self):
        box = [0.3, 0.15, 0.7, 0.85]
        wanted = need(slot="band", subjects=["cajeros"])
        person = photo("P-PERSONA", subjects=["cajeros"], subject_box=box, people="principal")
        place = photo("P-LUGAR", subjects=["cajeros"], subject_box=box, people="ninguna")
        self.assertIn("sujeto", ad.framing(person, "band")[0])
        self.assertNotEqual(ad.usable_slot(person, wanted)[0], "band")          # otra composición, nunca media figura
        self.assertEqual(ad.reject(place, wanted, [], [], None, False), "")

    def test_duplicates_and_reuse(self):
        first = photo("P-1", subjects=["cajeros"])
        twin = photo("P-2", subjects=["cajeros"], metrics=dict(first["metrics"]))
        copy_ = photo("P-3", subjects=["cajeros"], sha256=first["sha256"])
        wanted = need(subjects=["cajeros"])
        self.assertIn("ya se usa", ad.reject(first, wanted, [], [first], None, False))
        self.assertIn("casi duplicada", ad.reject(twin, wanted, [], [first], None, False))
        self.assertIn("copia exacta", ad.reject(copy_, wanted, [], [first], None, False))

    def test_minors_and_user_exclusions(self):
        wanted = need(subjects=["aula"])
        self.assertIn("menores", ad.reject(photo("P-M", subjects=["aula"], tags={"menores"}), wanted, [], [], None, False))
        suit = photo("P-T", subjects=["aula"], tags={"traje"})
        self.assertIn("excluye", ad.reject(suit, wanted, [], [], None, True))
        self.assertEqual(ad.reject(suit, wanted, [], [], None, False), "")

    def test_cliche_depends_on_context(self):
        hands = photo("P-APRETON", subjects=["adultos"], concepts=["acuerdo"], cliches=["apreton_manos"])
        self.assertIn("IMG-11", ad.reject(hands, need(concepts=["acuerdo"]), [], [], "premium", False))
        self.assertEqual(ad.reject(hands, need(subjects=["adultos"]), [], [], "premium", False), "")      # relación directa
        natural = photo("P-ASESORIA", subjects=["adultos"], authenticity="documental")
        self.assertEqual(choose({"subjects": ["adultos"]}, [hands, natural])[0], "P-ASESORIA")
        winner, log = choose({"subjects": ["adultos"]}, [hands])
        self.assertEqual(winner, "P-APRETON")
        self.assertIn("cliché admitido", log["assigned"]["page:1"]["notes"][0])

    def test_people_suits_and_offices_are_not_cliches(self):
        adviser = photo("P-ASESOR", subjects=["adultos"], tags={"traje", "oficina"}, authenticity="documental")
        self.assertEqual(choose({"subjects": ["adultos"]}, [adviser])[0], "P-ASESOR")

    def test_authenticity_breaks_ties(self):
        staged = photo("P-A", subjects=["cajeros"], authenticity="escenificada")
        real = photo("P-B", subjects=["cajeros"], authenticity="documental")
        winner, log = choose({"subjects": ["cajeros"]}, [staged, real])
        self.assertEqual(winner, "P-B")
        self.assertIn("autenticidad", log["assigned"]["page:1"]["others"][0]["reason"])

    def test_sector_view_alone_does_not_fill_an_inner_page(self):
        city = photo("P-CIUDAD", subjects=["ciudad"], concepts=["expansion"])
        self.assertIsNone(choose({"subjects": ["cajeros"]}, [city])[0])
        winner, log = choose({"subjects": ["cajeros"], "concepts": ["expansion"]}, [city])
        self.assertEqual((winner, log["assigned"]["page:1"]["relation"]), ("P-CIUDAD", "sectorial"))
        cover = ad.select({**one_page({}), "cover": {"style": "full"}}, DIRECTION, [city], "premium", skip={"index", "page:1"})
        self.assertEqual(cover["assigned"]["cover"]["photo"], "P-CIUDAD")

    def test_institutional_rejects_metaphors_inside(self):
        metaphor = photo("P-FARO", subjects=["faro"], concepts=["vigilancia"])
        spec = {"concepts": ["vigilancia"]}
        self.assertEqual(choose(spec, [metaphor], "premium")[0], "P-FARO")
        self.assertIsNone(choose(spec, [copy.deepcopy(metaphor)], "institucional")[0])
        city = photo("P-CIUDAD", subjects=["ciudad"], concepts=["vigilancia"])
        self.assertEqual(choose(spec, [city], "institucional")[0], "P-CIUDAD")

    def test_scarce_bank_serves_the_most_constrained_slot_first(self):
        plan = one_page({"subjects": ["cajeros"]})
        plan["pages"].insert(0, {"photo": dict(plan["pages"][0]["photo"], subjects=["cajeros", "ciudad"])})
        both = photo("P-AMBAS", subjects=["cajeros"])
        city = photo("P-CIUDAD", subjects=["ciudad"])
        log = ad.select(plan, {}, [both, city], "premium", skip={"index"})
        self.assertEqual({k: v["photo"] for k, v in log["assigned"].items()}, {"page:1": "P-CIUDAD", "page:2": "P-AMBAS"})

    def test_index_photo_can_be_pinned_or_dropped(self):
        photos = [photo("IMG-01", subjects=["ciudad"]), photo("IMG-02", subjects=["ciudad"])]
        plan = one_page({"subjects": ["ciudad"]})
        self.assertIn("index", [n["where"] for n in ad.needs(plan, DIRECTION)])
        for wanted in ("IMG-02", "IMG-01"):
            plan["index"] = {"photo": wanted}
            log = ad.select(plan, DIRECTION, photos, "premium")
            self.assertEqual(log["assigned"]["index"]["photo"], wanted)
        plan["index"] = {"photo": False}
        self.assertNotIn("index", [n["where"] for n in ad.needs(plan, DIRECTION)])

    def test_spec_is_validated(self):
        self.assertEqual(ad.check_spec(DIRECTION), "")
        self.assertIn("output", ad.check_spec({"output": "web"}))
        self.assertIn("admite", ad.check_spec({"otra": 1}))
        self.assertIn("function", ad.check_spec({"cover": {"function": "bonita"}}))


class Plan(unittest.TestCase):
    def findings(self, doc):
        result = base.build(doc)
        return base.codes(result), result

    def with_photo(self, direction=True, **spec):
        doc = base.plan()
        if direction:
            doc["art_direction"] = copy.deepcopy(DIRECTION)
        doc["pages"][0]["photo"] = {"placement": "side-right", "why": "La ciudad donde opera.", **spec}
        return doc

    def test_id_is_optional_only_with_art_direction(self):
        self.assertIn("PLAN-PHOTO", self.findings(self.with_photo(direction=False))[0])
        self.assertEqual(self.findings(self.with_photo(subjects=["ciudad"]))[0], [])
        self.assertIn("PLAN-PHOTO", self.findings(self.with_photo(function="bonita"))[0])

    def test_bad_block_is_an_error(self):
        doc = base.plan()
        doc["art_direction"] = {"output": "web"}
        self.assertIn("PLAN-ART", self.findings(doc)[0])

    def test_plan_without_block_is_unchanged(self):
        self.assertEqual(self.findings(base.plan())[0], [])
        self.assertNotIn("photo_selection", base.build(base.plan()))


@unittest.skipUnless(PIL, "requiere Pillow")
class Documents(unittest.TestCase):
    """De extremo a extremo con imágenes sintéticas."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = cls.tmp.name
        for name, data in base.DATA:
            with open(os.path.join(root, name), "wb") as fh:
                fh.write(data)
        entries = [("IMG-01", 1, ["ciudad"], ["vision"]), ("IMG-02", 2, ["arquitectura"], ["horizonte"]),
                   ("IMG-03", 3, ["ciudad"], []), ("IMG-04", 4, ["glaciar"], ["precision"])]
        for ident, seed, _seen, _ideas in entries:
            picture(os.path.join(root, ident + ".jpg"), seed)
        picture(os.path.join(root, "IMG-05.jpg"), 3)                  # copia de IMG-03
        picture(os.path.join(root, "IMG-06.jpg"), 6, size=(900, 600))  # demasiado pequeña
        entries += [("IMG-05", 3, ["ciudad"], []), ("IMG-06", 6, ["cajeros"], [])]
        cls.catalog = os.path.join(root, "catalogo.json")
        with open(cls.catalog, "w", encoding="utf-8") as fh:
            json.dump({"version": "0.1", "photos": [
                {"id": i, "file": i + ".jpg", "subjects": s, "concepts": c, "authenticity": "documental"}
                for i, _seed, s, c in entries]}, fh)
        cls.plan = base.plan()
        cls.plan["art_direction"] = copy.deepcopy(DIRECTION)
        cls.plan["pages"][0]["photo"] = {"placement": "side-right", "why": "La ciudad donde opera.", "subjects": ["ciudad"]}
        cls.plan["pages"][1]["photo"] = {"placement": "side-right", "why": "Atención por cajeros.", "subjects": ["cajeros"]}
        cls.directed = base.build(cls.plan, photos_path=cls.catalog)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_selection_and_discards_are_recorded(self):
        log = self.directed["photo_selection"]
        used = [i["photo"] for i in log["assigned"].values()]
        self.assertEqual(len(used), len(set(used)))
        self.assertFalse({"IMG-04", "IMG-06"} & set(used))           # irrelevante y de baja resolución
        self.assertFalse({"IMG-03", "IMG-05"} <= set(used))          # nunca las dos copias
        missing = {n["where"]: n for n in log["needs"]}
        self.assertIn("page:2", missing)                            # nada muestra cajeros: la página va sin foto
        reasons = {r["photo"]: r["reason"] for r in missing["page:2"]["rejected"]}
        self.assertIn("resolución", reasons["IMG-06"])
        self.assertEqual(base.checks(self.directed)["ART-SELECTION"], "PASS")
        self.assertIn("sha256", log["assigned"]["cover"])
        self.assertIn('class="panel-text" style="background:linear-gradient', self.directed["html"])   # texto legible

    def test_document_uses_exactly_the_assigned_photos(self):
        shown = re.findall(r'data-photo="([^"]+)"', self.directed["html"])
        self.assertEqual(sorted(shown), sorted(p["photo"] for p in self.directed["photos"]["placed"]))
        self.assertTrue(set(shown) <= {i["photo"] for i in self.directed["photo_selection"]["assigned"].values()})

    def test_photos_never_change_text_or_review_items(self):
        bare = copy.deepcopy(self.plan)
        for page in bare["pages"]:
            del page["photo"]
        del bare["art_direction"]
        without = base.build(bare)
        self.assertEqual(without["assertions"], self.directed["assertions"])
        data = lambda r: json.loads(re.search(r'id="data">(.*?)</script>', r["review_sheet"], re.S)[1])["items"]
        self.assertEqual(data(without), data(self.directed))

    def test_deterministic(self):
        again = base.build(copy.deepcopy(self.plan), photos_path=self.catalog)
        self.assertEqual(again["html"], self.directed["html"])

    def test_without_bank_there_is_no_filler_motif(self):
        result = base.build(copy.deepcopy(self.plan))
        self.assertNotIn('class="motif"', result["html"])
        self.assertNotIn("data-photo=", result["html"])
        self.assertIn("cv-type", result["html"])
        self.assertIn("bk-light", result["html"])
        self.assertEqual({n["where"] for n in result["photo_selection"]["needs"]},
                         {"cover", "back", "index", "page:1", "page:2"} - ({"index"} if "plan index" not in result["html"]
                                                                          and "page plan index" not in result["html"] else set()))

    def test_command_line_writes_the_selection(self):
        root = self.tmp.name
        out = os.path.join(root, "salida")
        plan = os.path.join(root, "plan.json")
        brief = os.path.join(root, "brief.json")
        with open(plan, "w", encoding="utf-8") as fh:
            json.dump(self.plan, fh)
        with open(brief, "w", encoding="utf-8") as fh:
            json.dump(base.BRIEF, fh)
        args = ["--brief", brief, "--data", os.path.join(root, "a.txt"), os.path.join(root, "b.txt"),
                "--photos", self.catalog, "--plan", plan, "--out", out]
        with contextlib.redirect_stdout(io.StringIO()):
            question_report.main(args)
        with open(os.path.join(out, "photo-selection.json"), encoding="utf-8") as fh:
            self.assertIn("assigned", json.load(fh))
        with open(os.path.join(out, "build.json"), encoding="utf-8") as fh:
            record = json.load(fh)
        self.assertIn("photo-selection.json", record["outputs"])
        self.assertIn("catalogo.json", record["inputs"])
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(question_report.main(args + ["--verify"]), 0, said.getvalue())


if __name__ == "__main__":
    unittest.main()
