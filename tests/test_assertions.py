"""Lo que la prosa libre afirma se comprueba contra los datos: falsedades rechazadas, texto legítimo conservado."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import assertions  # noqa: E402
import request_brief  # noqa: E402

OWN, BOLDO, CANELO, DEU = "Cooperativa Arrayán", "Cooperativa Boldo", "Cooperativa Canelo", "Cooperativa Deú"


def _row(own, boldo, canelo, deu):
    return {OWN: own, BOLDO: boldo, CANELO: canelo, DEU: deu}


CONTEXT = {
    "focus": OWN, "others": [BOLDO, CANELO, DEU], "periods": ["2025", "2026"], "totals": {},
    "polarity": {"Comisiones": "higher", "Morosidad de 90 días o más": "lower", "Provisiones del período": "lower",
                 "Cartera de créditos": "higher"},
    "table": {"Comisiones": _row((18.4, 17.1), (22, 26.3), (12.5, 14), (7.7, 7.9)),
              "Morosidad de 90 días o más": _row((2.4, 3.1), (2.9, 2.8), (3.1, 3.0), (4.0, 4.4)),
              "Provisiones del período": _row((9.8, 14.2), (12, 13.5), (6.1, 6.0), (4.3, 5.0)),
              "Cartera de créditos": _row((980, 1040.5), (1200, 1290), (610, 640), (300, 310))},
}
COMMISSIONS, ARREARS, PROVISIONS, LOANS = CONTEXT["table"]
ALL = {(entity, name) for name, rows in CONTEXT["table"].items() for entity in rows}


def codes(sentence, factual=True, support=None):
    return {code for code, _message in assertions.check(sentence, CONTEXT, ALL if support is None else support, factual)}


class Falsehoods(unittest.TestCase):
    CASES = (
        "Nuestra cartera es la más sana del grupo.",
        "Ninguna de las otras cooperativas tiene menos mora que la nuestra.",
        "Las comisiones crecen en 2026.",
        "Los ingresos por comisiones avanzaron con fuerza.",
        "Cerramos el año cobrando más en comisiones que en 2025.",
        "Somos la cooperativa con más créditos colocados del grupo.",
        "Lideramos en morosidad en 2026.",
        "Somos líderes en comisiones.",
        "La morosidad baja en 2026.",
        "El gasto por riesgo se contuvo durante el año.",
        "Boldo redujo sus comisiones.",
        "La cartera se redujo.",
        "La morosidad mejora.",
        "Todo mejora en la cooperativa.",
        "Nuestras comisiones ganaron terreno durante el año.",
        "Las comisiones se mantuvieron estables.",
        "El año pasado provisionamos un monto mayor que este.",
        "Superamos a Boldo en cartera de créditos.",
        "Todas las cooperativas aumentaron sus provisiones.",
        "No es cierto que la morosidad haya empeorado.",
        "Deú fue la cooperativa donde más se dispararon las provisiones.",
        "Avanzamos en la mayor parte de los indicadores.",
    )

    def test_rejected_in_every_kind(self):
        for sentence in self.CASES:
            for factual in (True, False):
                with self.subTest(sentence=sentence, factual=factual):
                    self.assertTrue(codes(sentence, factual) & {"CONTRADICTS"}, codes(sentence, factual))

    def test_recommendation_cannot_presuppose_a_falsehood(self):
        self.assertIn("CONTRADICTS", codes("Aprovechar que la mora cedió para colocar más crédito.", factual=False))


class Legitimate(unittest.TestCase):
    CASES = (
        "Las comisiones retroceden y la morosidad empeora.",
        "Las provisiones suben.",
        "La cartera crece, pero no lideramos en morosidad.",
        "Boldo tiene la mayor cartera.",
        "Cerramos el año cobrando menos en comisiones que en 2025.",
        "Somos segundos en cartera.",
        "Las comisiones no suben.",
        "Boldo y Canelo reducen su morosidad.",
        "Boldo nos supera en cartera de créditos.",
        "Hace un año la mora era menor que ahora.",
        "Priorizar el crecimiento de la cartera.",
    )

    def test_true_statements_pass(self):
        for sentence in self.CASES:
            with self.subTest(sentence=sentence):
                self.assertEqual(codes(sentence), set())

    def test_possibility_and_purpose_are_not_assertions(self):
        for sentence in ("La morosidad podría bajar.", "Pedir un plan para que las comisiones suban.",
                         "Conviene reducir la morosidad.", "Si las comisiones crecen, mejorará el margen."):
            with self.subTest(sentence=sentence):
                self.assertEqual(codes(sentence, factual=False), set())


class Support(unittest.TestCase):
    def test_unrelated_evidence_does_not_support(self):
        self.assertIn("BASIS-IRRELEVANT", codes("Las provisiones suben.", support={(OWN, LOANS)}))

    def test_relevant_evidence_supports(self):
        self.assertEqual(codes("Las provisiones suben.", support={(OWN, PROVISIONS)}), set())

    def test_non_factual_kinds_need_no_support(self):
        self.assertEqual(codes("Las provisiones suben.", factual=False, support=set()), set())


class FoundByIndependentReview(unittest.TestCase):
    """Huecos confirmados por una revisión independiente."""

    def test_accented_preterit_and_framing_do_not_hide_a_claim(self):
        for sentence in ("La morosidad bajó.", "Como se puede ver, tenemos la menor morosidad del grupo.",
                         "Conviene destacar que Boldo aumentó su morosidad.", "Seguimos en el primer lugar en morosidad.",
                         "La cartera creció más despacio que las provisiones y Canelo nos supera en comisiones."):
            with self.subTest(sentence=sentence):
                self.assertIn("CONTRADICTS", codes(sentence))

    def test_pace_between_two_indicators(self):
        self.assertIn("CONTRADICTS", codes("La cartera creció más rápido que las provisiones."))
        self.assertEqual(codes("Las provisiones crecieron más rápido que la cartera."), set())

    def test_losing_a_position_is_not_claiming_it(self):
        for sentence in ("Perdimos el primer lugar en morosidad.", "Ya no ocupamos la primera posición en morosidad.",
                         "Dejamos de ser la cooperativa con la morosidad más baja."):
            with self.subTest(sentence=sentence):
                self.assertEqual(codes(sentence), set())

    def test_without_own_entity_named_claims_are_still_checked(self):
        context = dict(CONTEXT, focus=None, others=[OWN, BOLDO, CANELO, DEU])
        found = assertions.check("Las comisiones de Boldo disminuyeron.", context, ALL, True)
        self.assertIn("CONTRADICTS", {code for code, _message in found})
        self.assertEqual(assertions.check("Las comisiones disminuyeron.", context, ALL, False), [])


class CompoundQuestions(unittest.TestCase):
    def test_split_without_rewriting(self):
        self.assertEqual(request_brief.sub_questions("Dígannos dónde lideramos, por qué subieron las provisiones y qué "
                                                     "deberíamos hacer."),
                         ["Dónde lideramos", "Por qué subieron las provisiones", "Qué deberíamos hacer"])
        self.assertEqual(request_brief.sub_questions("¿Cómo nos fue?"), ["¿Cómo nos fue?"])

    def test_first_person_names_the_organization(self):
        brief = request_brief.interpret("Somos Cooperativa Ficticia Arrayán. Necesito seis páginas.")["brief"]
        self.assertEqual(brief["organization"], "Cooperativa Ficticia Arrayán")
        self.assertIsNone(request_brief.interpret("Somos un banco mediano.")["brief"]["organization"])


if __name__ == "__main__":
    unittest.main()
