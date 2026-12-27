"""Intérprete de solicitudes: los valores de texto libre no son órdenes (RA-06, BL-18, RA-07). Datos ficticios."""
import sys
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import request_brief  # noqa: E402

BASE = ("Necesito un informe para el equipo técnico, en A4 horizontal, con 6 páginas de contenido. Con portada. Con índice. "
        "Con contraportada. Gráficos premium. Fotografías en la mayoría de las páginas.")
FIELDS = (("Titulo", "title"), ("Título", "title"), ("Organización emisora", "organization"), ("Entidad foco", "focus_entity"))
HOSTILE = (
    "Sin portada", "Prueba de coherencia. Sin portada", "Sin contraportada ni índice", "3 páginas", "Plan a doce páginas",
    "Informe en vertical", "Orientación vertical", "Formato carta o A3", "Sin fotografías", "Fotos en todas las páginas",
    "Fotografía institucional sin personas", "Gráficos clásicos", "Comparativo de bancos: 2 periodos", "Datos ficticios",
    "¿Qué pasó? Quiero saber la causa", "Entidad foco: Otra", "Título: Otro", "Editorial visual 60% / 40%",
    "Alfa. Sin portada.\nTres páginas", "- Sin portada\n\n- 3 páginas", "Plan «Sin portada» del año", "Ventas vs. plan; etapa 1",
)


def read(text):
    return request_brief.interpret(text)


class SyntheticData(unittest.TestCase):
    """CER-11-11: el rótulo «datos sintéticos» sigue a una afirmación, nunca a una negación."""

    def test_affirmed(self):
        for text in ("Datos ficticios.", "Con datos sintéticos.", "Los datos de los dos cuadros son sintéticos (ficticios).",
                     "Es un escenario ficticio.", "Los datos no son reales, son ficticios.", "No son reales sino ficticios.",
                     "Datos ficticios, no reales.", "No olvide que los datos son ficticios.", "Fuente: cuadro comparativo ficticio."):
            with self.subTest(text=text):
                self.assertIs(read(text)["brief"]["synthetic"], True)

    def test_denied(self):
        for text in ("Los datos no son ficticios.", "Datos reales, no sintéticos.", "Estos datos no son sintéticos ni ficticios.",
                     "No se trata de datos ficticios.", "Las cifras no son en absoluto ficticias.", "No use datos ficticios.",
                     "Sin datos sintéticos.", "En ningún caso son datos ficticios.", "Los datos NO son Ficticios."):
            with self.subTest(text=text):
                self.assertIs(read(text)["brief"]["synthetic"], False)

    def test_denial_wins_over_an_incidental_mention(self):
        for text in ("Los datos no son ficticios. El logotipo es ficticio.", "El logotipo es ficticio. Los datos no son ficticios."):
            with self.subTest(text=text):
                self.assertIs(read(text)["brief"]["synthetic"], False)

    def test_silence_declares_nothing(self):
        self.assertIs(read("Informe de gestión con datos reales.")["brief"]["synthetic"], False)


class Delimited(unittest.TestCase):
    def test_hostile_values_never_change_the_request(self):
        reference = read(BASE)["brief"]
        for label, key in FIELDS:
            for value in HOSTILE:
                with self.subTest(label=label, value=value):
                    out = read(f"{BASE} {label}: «{value}».")
                    self.assertEqual(out["brief"], {**reference, key: " ".join(value.split())})
                    self.assertEqual((out["problems"], out["unrecognized"]), ([], []))

    def test_three_fields_together(self):
        out = read(f"{BASE} Titulo: «Sin portada». Organización emisora: «3 páginas en vertical». Entidad foco: «Sin fotografías».")
        self.assertEqual(out["brief"], {**read(BASE)["brief"], "title": "Sin portada", "organization": "3 páginas en vertical",
                                        "focus_entity": "Sin fotografías"})
        self.assertEqual((out["problems"], out["unrecognized"]), ([], []))

    def test_orders_outside_the_quotes_still_apply(self):
        out = read("Informe con título: «Con portada», sin portada. Sin índice. Entidad foco: «Banco Uno»; con 4 páginas.")
        brief = out["brief"]
        self.assertEqual((brief["title"], brief["cover"], brief["executive_index"], brief["content_pages"], brief["focus_entity"]),
                         ("Con portada", False, False, 4, "Banco Uno"))

    def test_organization_answers_the_missing_question(self):
        self.assertTrue(any("organización" in q for q in read(BASE)["questions_for_user"]))
        self.assertFalse(any("organización" in q for q in read(f"{BASE} Organización emisora: «Consultora Demo».")["questions_for_user"]))

    def test_a_question_keeps_its_quoted_names(self):
        asked = "¿Cómo va la entidad foco: «Sin portada»?"
        brief = read(asked)["brief"]
        self.assertEqual((brief["user_questions"], brief["cover"]), ([asked], True))

    def test_accents_case_and_composition(self):
        for label in ("Título", "TÍTULO", "título", unicodedata.normalize("NFD", "Título")):
            with self.subTest(label=label.encode("unicode_escape")):
                self.assertEqual(read(f"{label}: «Cierre. Sin portada».")["brief"]["title"], "Cierre. Sin portada")
                self.assertEqual(read(f"{label}: Informes internos.")["brief"]["title"], "Informes internos")


class PageFormat(unittest.TestCase):
    """Orientación y tamaño: lo pedido y no admitido se declara; un gráfico o una carta no son un formato."""

    def read_format(self, text):
        out = read(text)
        stated = [key for key in ("orientation", "page_size") if key in out["stated"]]
        return out["brief"]["orientation"], out["brief"]["page_size"], stated, len(out["problems"])

    def test_portrait_is_declared(self):
        for text in ("Informe A4 vertical.", "Informe en vertical.", "Informe comparativo vertical.", "Hazlo vertical, por favor.",
                     "Orientación: vertical.", "Formato vertical.", "Vertical.", "Páginas verticales.", "3 páginas, en vertical.",
                     "Gráficos premium, en vertical.", "PDF en A4, vertical.", "En A4 vertical. Antes, en A4 horizontal.",
                     "Prepare informes verticales.", "El informe debe ser vertical.", "Que salga vertical.", "Para imprimir vertical."):
            with self.subTest(text=text):
                orientation, _size, _stated, problems = self.read_format(text)
                self.assertEqual((orientation, problems), ("portrait", 1))

    def test_landscape_is_read(self):
        for text in ("En A4 apaisado.", "En horizontal.", "Datos sintéticos, horizontal A4.", "Informe comparativo horizontal A4.",
                     "Páginas apaisadas.", "En A4 horizontal, no en vertical."):
            with self.subTest(text=text):
                orientation, _size, stated, problems = self.read_format(text)
                self.assertEqual((orientation, "orientation" in stated, problems), ("landscape", True, 0))

    def test_charts_and_business_words_say_nothing_about_the_page(self):
        for text in ("Use barras horizontales.", "Columnas verticales.", "Gráficos en vertical.", "Las barras deben ir en vertical.",
                     "Análisis horizontal y vertical.", "Integración vertical del grupo.", "Fotos en vertical.",
                     "Incluya la carta fianza.", "Incluya una carta a los accionistas.", "Resuma lo dicho en carta fianza.",
                     "Use el formato de carta a los accionistas.", "Actualice el avance en carta Gantt.", "El gráfico debe ser vertical.",
                     "Análisis vertical del balance y horizontal entre años.", "Negocio en la vertical de retail."):
            with self.subTest(text=text):
                self.assertEqual(self.read_format(text), ("landscape", "A4", [], 0))
        self.assertEqual(self.read_format("Gráfico de barras horizontales en un informe A4."), ("landscape", "A4", ["page_size"], 0))

    def test_letter_has_one_value_and_is_admitted_in_landscape(self):
        for text in ("En hoja tamaño carta.", "En tamaño carta.", "Formato letter.", "Formato: carta.", "Tamaño de página: Letter.",
                     "En carta.", "Papel carta.", "US Letter.", "En letter size.", "Informe en hoja carta a color."):
            with self.subTest(text=text):
                _orientation, size, _stated, problems = self.read_format(text)
                self.assertEqual((size, problems), ("Letter", 0))
        for text in ("A4 o carta.", "Carta o A4.", "En hoja tamaño carta. En A4."):      # dos tamaños: no se elige solo
            with self.subTest(text=text):
                self.assertEqual(self.read_format(text)[1::2], ("Letter", 1))
        self.assertEqual(self.read_format("Carta vertical.")[:2], ("portrait", "Letter"))
        self.assertEqual(self.read_format("Carta vertical.")[3], 1)
        self.assertEqual(self.read_format("En A4, no en carta.")[1::2], ("A4", 0))
        for word in ("carta", "CARTA", "letter"):
            self.assertEqual(request_brief.from_object({"page_size": word})["brief"]["page_size"], "Letter")


class HandWritten(unittest.TestCase):
    """Sin comillas, el texto se lee como antes."""

    def test_unquoted_title_and_focus(self):
        brief = read("Informe sin portada ni índice. Titulo: Cierre anual. Entidad foco: Banco Uno.")["brief"]
        self.assertEqual((brief["title"], brief["focus_entity"], brief["cover"], brief["executive_index"]),
                         ("Cierre anual", "Banco Uno", False, False))
        self.assertEqual(read("Entidad propia: Entidad Demo; 3 páginas.")["brief"]["focus_entity"], "Entidad Demo")

    def test_unquoted_text_still_carries_orders(self):
        self.assertFalse(read("Titulo: Cierre sin portada.")["brief"]["cover"])

    def test_straight_quotes_and_unclosed_quote(self):
        self.assertEqual(read('Titulo: " Cierre anual ".')["brief"]["title"], "Cierre anual")
        self.assertEqual(read("Título: «Cierre anual. Sin índice.")["brief"]["title"], "Cierre anual")
        self.assertFalse(read("Título: «Cierre anual. Sin índice.")["brief"]["executive_index"])

    def test_empty_or_nul_values_set_nothing_odd(self):
        brief = read("Titulo: «». Entidad foco: «  ». Informe de 2 páginas.")["brief"]
        self.assertEqual((brief["title"], brief["focus_entity"]), (None, None))
        self.assertEqual(read("Titulo: «A\x000\x00B».")["brief"]["title"], "A0B")


if __name__ == "__main__":
    unittest.main()
