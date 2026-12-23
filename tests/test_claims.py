"""Afirmaciones calculadas (CER-MACRO-07): casos adversariales. Datos ficticios."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)

import claims  # noqa: E402
import pageplan  # noqa: E402
import premium  # noqa: E402
from test_planned import build, checks, codes, plan  # noqa: E402

FILE = """Período: {year}
Fuente: Cuadro ficticio {year}
Entidad foco: Banco Uno
Composición: Ingresos = Margen + Comisiones
Indicador | Unidad | Banco Uno | Banco Dos | Banco Tres | Mejor
Margen | MUSD | {m} | mayor
Comisiones | MUSD | {c} | mayor
Ingresos | MUSD | {i} | mayor
Índice de eficiencia | % | {e} | menor
Sucursales | oficinas | {s} |
Cajeros | equipos | {k} |
"""
#        Banco Uno: margen 100→130 (+30 %), comisiones 20→26 (+30 %), eficiencia 50→44, sucursales 40→36, cajeros 90→90
DATA = [("a.txt", FILE.format(year=2025, m="100 | 200 | 50", c="20 | 40 | 10", i="120 | 240 | 60", e="50,0 | 45,0 | 60,0",
                              s="40 | 50 | 20", k="90 | 90 | 30").encode()),
        ("b.txt", FILE.format(year=2026, m="130 | 210 | 40", c="26 | 38 | 12", i="156 | 248 | 52", e="44,0 | 44,0 | 61,0",
                              s="36 | 55 | 18", k="90 | 90 | 35").encode())]
# I01 margen, I02 comisiones, I03 ingresos, I04 eficiencia, I05 sucursales, I06 cajeros · E0 Uno, E1 Dos, E2 Tres


def run(*specs, texts=(), headline=None):
    doc = plan()
    doc["claims"] = list(specs) + doc["claims"]
    doc["summary"] = {"headline": headline or "Lectura de dos períodos", "basis": ["A901"],
                      "statements": [{"kind": k, "text": t, "evidence": ["I01.delta"], "basis": ["A901"]} for k, t in texts]
                      or [{"kind": "conclusion", "text": "Los ingresos pasan a {I03.new}.", "evidence": ["I03.delta"],
                           "basis": ["A902"]}]}
    doc["pages"][1] = {"question": "¿Y la eficiencia?", "headline": "El índice de eficiencia queda en {I04.new}",
                       "composition": "stack", "exhibits": [{"chart": "dumbbell", "indicators": ["I04"]}], "statements": [],
                       "basis": ["A903"]}
    return build(doc, files=DATA)


def one(spec):
    result = run(spec)
    return result["claims"][0]


class Verdicts(unittest.TestCase):
    def test_true_comparison_is_written_by_the_engine(self):
        item = one({"id": "A1", "op": "compare_change", "subject": "I01", "reference": "I02", "metric": "abs",
                    "expect": "greater"})
        self.assertEqual(item["status"], "verified")
        self.assertIn("mayor en magnitud", item["text"])
        self.assertTrue(item["data"] and item["derivations"])

    def test_false_comparison_is_refuted_and_blocks_the_report(self):
        result = run({"id": "A1", "op": "compare_change", "subject": "I02", "reference": "I01", "metric": "abs",
                      "expect": "greater"})
        self.assertEqual(result["claims"][0]["status"], "refuted")
        self.assertIn("CLAIM-REFUTED", codes(result))
        self.assertIsNone(result["html"])

    def test_tie_is_not_reported_as_greater(self):
        item = one({"id": "A1", "op": "compare_change", "subject": "I01", "reference": "I02", "expect": "greater"})
        self.assertEqual((item["status"], item["result"]), ("refuted", "equal"))

    def test_largest_change_names_every_tied_indicator(self):
        item = one({"id": "A1", "op": "largest_change", "scope": "I03", "expect": ["I01"]})
        self.assertEqual(item["result"], ["I01", "I02"])
        self.assertIn("empatan", item["text"])
        self.assertEqual(item["status"], "refuted")          # esperar solo a uno de los empatados es falso
        item = one({"id": "A1", "op": "largest_change", "scope": "I03", "expect": ["I02", "I01"]})
        self.assertEqual(item["status"], "verified")

    def test_expected_winner(self):
        self.assertEqual(one({"id": "A1", "op": "extreme", "indicator": "I01", "end": "highest",
                              "expect": "E1"})["status"], "verified")
        self.assertEqual(one({"id": "A1", "op": "extreme", "indicator": "I01", "end": "highest",
                              "expect": ["E0"]})["status"], "refuted")

    def test_extreme_with_tie(self):
        item = one({"id": "A1", "op": "extreme", "indicator": "I04", "end": "best"})
        self.assertIn("comparten", item["text"])
        self.assertEqual(item["result"], ["E0", "E1"])

    def test_rank_with_tie(self):
        item = one({"id": "A1", "op": "rank", "indicator": "I04"})
        self.assertIn("comparte con Banco Dos el 1.º puesto", item["text"])

    def test_best_needs_declared_polarity(self):
        item = one({"id": "A1", "op": "extreme", "indicator": "I05", "end": "best"})
        self.assertEqual(item["status"], "insufficient")
        self.assertIn("qué es mejor", item["reason"])

    def test_highest_is_stated_as_highest_only(self):
        item = one({"id": "A1", "op": "extreme", "indicator": "I05", "end": "highest"})
        self.assertIn("la cifra más alta", item["text"])
        self.assertNotIn("mejor", item["text"])

    def test_judgement_needs_declared_polarity(self):
        self.assertEqual(one({"id": "A1", "op": "judgement", "indicator": "I05"})["status"], "insufficient")

    def test_judgement_against_the_rule_is_refuted(self):
        item = one({"id": "A1", "op": "judgement", "indicator": "I04", "expect": "worse"})
        self.assertEqual((item["status"], item["result"]), ("refuted", "better"))

    def test_incompatible_units(self):
        self.assertEqual(one({"id": "A1", "op": "compare_level", "indicator": "I01", "reference": "I04"})["status"],
                         "insufficient")
        self.assertEqual(one({"id": "A1", "op": "compare_change", "subject": "I01", "reference": "I05",
                              "metric": "abs"})["status"], "insufficient")

    def test_unknown_period(self):
        item = one({"id": "A1", "op": "value", "indicator": "I01", "period": "2024"})
        self.assertEqual(item["status"], "insufficient")
        self.assertIn("2024", item["reason"])

    def test_values_of_different_periods_are_labelled(self):
        item = one({"id": "A1", "op": "value", "indicator": "I01", "period": "2025"})
        self.assertIn("en 2025", item["text"])
        self.assertIn("100", item["text"])

    def test_cause_is_never_verified(self):
        result = run({"id": "A1", "op": "cause", "indicator": "I01"}, texts=[("reading", "{A1}.")])
        self.assertEqual(result["claims"][0]["status"], "insufficient")
        self.assertIn("CLAIM-INSUFFICIENT", codes(result))

    def test_unused_insufficient_claim_is_only_a_warning(self):
        result = run({"id": "A1", "op": "cause"})
        self.assertNotIn("CLAIM-INSUFFICIENT", codes(result))
        self.assertIsNotNone(result["html"])

    def test_share_over_opposite_moves_or_wrong_threshold(self):
        item = one({"id": "A1", "op": "share", "total": "I03", "part": "I02", "expect": "most"})
        self.assertEqual(item["status"], "refuted")
        item = one({"id": "A1", "op": "share", "total": "I03", "part": "I01", "expect": "most"})
        self.assertEqual(item["status"], "verified")
        self.assertEqual(one({"id": "A1", "op": "share", "total": "I05", "part": "I01"})["status"], "insufficient")

    def test_net_share_says_when_other_parts_move_the_other_way(self):
        files = [DATA[0], ("b.txt", DATA[1][1].replace("26 | 38 | 12".encode(), "15 | 38 | 12".encode())
                           .replace("156 | 248 | 52".encode(), "145 | 248 | 52".encode()))]
        doc = plan()
        doc["claims"] = [{"id": "A1", "op": "share", "total": "I03", "part": "I01", "expect": "most"}]
        item = build(doc, files=files)["claims"][0]
        self.assertEqual(item["status"], "insufficient")          # 30 de 25: más del 100 %, no se da un porcentaje
        doc["claims"] = [{"id": "A1", "op": "share", "total": "I03", "part": "I01"}]
        files = [DATA[0], ("b.txt", DATA[1][1].replace("26 | 38 | 12".encode(), "20 | 38 | 12".encode())
                           .replace("156 | 248 | 52".encode(), "150 | 248 | 52".encode()))]
        self.assertNotIn("sentido contrario", build(doc, files=files)["claims"][0]["text"])

    def test_counts_ignore_undeclared_indicators_for_judgements(self):
        item = one({"id": "A1", "op": "count", "what": "improved"})
        self.assertIn("4 indicadores evaluables", item["text"])
        self.assertEqual(one({"id": "A1", "op": "count", "what": "down", "expect": 2})["status"], "verified")
        self.assertEqual(one({"id": "A1", "op": "count", "what": "improved", "expect": 5})["status"], "refuted")

    def test_extreme_change_across_entities(self):
        item = one({"id": "A1", "op": "extreme", "indicator": "I01", "of": "change", "end": "highest", "expect": ["E0"]})
        self.assertEqual(item["status"], "verified")
        self.assertIn("la mayor alza", item["text"])
        item = one({"id": "A1", "op": "extreme", "indicator": "I05", "of": "change", "end": "best"})
        self.assertEqual(item["status"], "insufficient")

    def test_places_gained_need_declared_polarity(self):
        item = one({"id": "A1", "op": "count", "what": "rank_down"})
        self.assertIn("ninguno de los 4 indicadores comparados", item["text"])

    def test_malformed_claims_are_errors(self):
        for spec in ({"id": "X", "op": "value"}, {"id": "A1", "op": "guess"}, {"id": "A1", "op": "value", "extra": 1},
                     {"id": "A1", "op": "value", "indicator": "I99"},
                     {"id": "A1", "op": "change", "indicator": "I01", "expect": "mucho"}):
            self.assertIn("CLAIM-SPEC", codes(run(spec)), spec)


class FactStatements(unittest.TestCase):
    CLAIM = {"id": "A1", "op": "largest_change", "scope": "I03", "direction": "up", "metric": "abs"}

    def test_only_claims(self):
        self.assertTrue(claims.only_claims("{A1}; mientras que {A2}.", {"A1", "A2"}))
        for text in ("{A1} y es el mejor", "No es cierto que {A1}", "{A1} porque {A2}", "Sin {A1}", "{I01.new}", ""):
            self.assertFalse(claims.only_claims(text, {"A1", "A2"}), text)

    def test_fact_statement_is_verified_and_prose_is_not(self):
        result = run(self.CLAIM, texts=[("fact", "{A1}."), ("reading", "{A1}, una señal del negocio principal.")])
        listed = {a["where"]: a for a in result["assertions"]}
        self.assertEqual(listed["resumen, frase 1"]["status"], "verified")
        self.assertEqual(listed["resumen, frase 1"]["class"], "comparación verificada")
        self.assertEqual(listed["resumen, frase 2"]["status"], "pending_review")
        self.assertEqual(listed["resumen, titular"]["status"], "pending_review")
        self.assertTrue(listed["resumen, frase 1"]["text"].startswith("El mayor aumento"))
        self.assertEqual(checks(result)["HUMAN-REVIEW"], "PENDING")
        self.assertIn("Dato calculado", result["html"])

    def test_words_around_a_claim_cannot_be_a_fact(self):
        for text in ("No es cierto que {A1}.", "{A1} gracias a la estrategia.", "{A1} y lidera el mercado."):
            self.assertIn("PLAN-FACT", codes(run(self.CLAIM, texts=[("fact", text)])), text)

    def test_paraphrased_comparison_in_prose_stays_unverified(self):
        """La prosa que las reglas léxicas no reconocen se acepta, pero nunca como verificada."""
        result = run(texts=[("reading", "Las comisiones dejaron atrás con holgura al negocio de margen.")])
        item = next(a for a in result["assertions"] if a["where"] == "resumen, frase 1")
        self.assertEqual((item["class"], item["status"]), ("interpretación", "pending_review"))

    def test_leadership_without_polarity_is_rejected(self):
        result = run(texts=[("reading", "Banco Uno lidera en sucursales: {I05.rank}.")])
        self.assertIn("LEADER-UNJUDGED", codes(result))


class Polarity(unittest.TestCase):
    ROWS = {name: {"new": {"value": v, "polarity": None}, "old": {"value": v, "polarity": None}}
            for name, v in (("A", 1), ("B", 2))}

    def test_no_leader_without_polarity(self):
        self.assertIsNone(pageplan.leader_of(self.ROWS, None))
        self.assertEqual(pageplan.leader_of(self.ROWS, "higher"), "B")
        self.assertEqual(pageplan.leader_of(self.ROWS, "lower"), "A")

    def test_legend_never_equates_highest_with_best(self):
        legend = premium.lead_legend({"x": self.ROWS}, ["x"])
        self.assertIn("no se marca ninguna", legend)
        self.assertNotIn("el más alto", legend)

    def test_facts_offer_highest_but_no_leader(self):
        sheet = build(files=DATA, facts_only=True)["facts_sheet"]["hechos"]
        self.assertIn("I05.highest", sheet)
        self.assertNotIn("I05.leader", sheet)
        self.assertIn("I01.leader", sheet)

    def test_automatic_route_does_not_crown_undeclared_values(self):
        files = [(name, data.replace(b"| mayor", b"|").replace(b"| menor", b"|")) for name, data in DATA]
        result = build(files=files, brief={"content_pages": 4, "organization": "Banco Uno", "synthetic": True})
        html = result["html"] or ""
        self.assertTrue(html)
        for forbidden in ("encabeza el indicador", "Primer lugar", "mejor valor declarado; si no"):
            self.assertNotIn(forbidden, html)


class NamedIndicator(unittest.TestCase):
    """Frases sin cifra citada: las formas directas se rechazan; lo dudoso no se rechaza (queda pendiente de revisión)."""

    def found(self, text):
        return set(codes(run(texts=[("reading", text)])))

    def test_direction_against_the_named_indicator(self):
        for text in ("Las comisiones bajan.", "Las sucursales suben.", "Las comisiones se redujeron en el período."):
            self.assertIn("DIRECTION", self.found(text), text)

    def test_legitimate_sentences_are_not_rejected(self):
        for text in ("Las comisiones no bajan.", "Banco Dos ve cómo las comisiones bajan.", "Las comisiones suben.",
                     "La mora es más baja en comisiones.", "La brecha con el líder sigue en margen.",
                     "Lideramos en índice de eficiencia.",                      # empate en el primer puesto
                     "Perdimos el primer lugar en comisiones.", "Las demás reducen las comisiones.",
                     "Banco Dos queda delante y ambos reducen sus comisiones.", "En {old} lideramos en comisiones.",
                     "Hay que recuperar el primer puesto en margen.", "Las comisiones mejoran mientras los gastos bajan."):
            self.assertFalse(self.found(text) & {"DIRECTION", "LEADER"}, text)

    def test_leadership_of_a_named_indicator(self):
        for text in ("Lideramos en comisiones.", "Somos líderes en margen.", "Encabezamos el grupo en comisiones."):
            self.assertIn("LEADER", self.found(text), text)

    def test_causal_contractions(self):
        for text in ("El alza se debe al margen.", "El alza llega gracias al margen.", "El alza es a causa del margen.",
                     "El alza es consecuencia del margen.", "El alza es debido al margen."):
            self.assertIn("CAUSAL", self.found(text), text)

    def test_claim_periods_accept_old_and_new(self):
        item = one({"id": "A1", "op": "value", "indicator": "I01", "period": "old"})
        self.assertEqual((item["status"], item["period"]), ("verified", "2025"))


class PreviousWording(unittest.TestCase):
    def test_only_the_listed_sentence_is_accepted_as_an_older_wording(self):
        current, before = premium.REWORDED[0]
        html = "<p>cifra 10</p><p>" + current
        self.assertEqual(premium.previous_wording(html), "<p>cifra 10</p><p>" + before)
        self.assertNotIn("el más alto", current)
        self.assertEqual(premium.previous_wording("<p>cifra 11</p>"), "<p>cifra 11</p>")


if __name__ == "__main__":
    unittest.main()
