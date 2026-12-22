# -*- coding: utf-8 -*-
"""Controles de regresión añadidos por la auditoría M6 de CER-MACRO-01 (mutación selectiva). Cada prueba cierra un hueco detectado:
una mutación que sobrevivía a la suite. Solo biblioteca estándar; documentos sintéticos y ficticios construidos en memoria.

Ejecución: python -I -B -X utf8 -m unittest discover -s tests -p "test_m6_controls.py"
"""
from __future__ import annotations

import copy
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools")
sys.dont_write_bytecode = True
for p in (TOOLS, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import editorial as ed  # noqa: E402
import evidence_ledger as el  # noqa: E402
import layout_html as lh  # noqa: E402
import layout_plan as lp  # noqa: E402
from test_contract_v02 import doc2  # noqa: E402


def load(name):
    with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as fh:
        return json.load(fh)


class VinculoDeResultado(unittest.TestCase):
    """M04 (mutante equivalente, documentado): `result_data_id` hacia un elemento que no es un dato lo rechaza el validador
    (REF-KIND) y FUNC-03 se niega a construir el libro (`input_invalid`); la comprobación de tipo dentro de `_linked_result`
    es una defensa redundante inalcanzable por la API pública. La prueba fija el comportamiento observable."""

    def test_el_vinculo_a_un_elemento_que_no_es_un_dato_no_construye_libro(self):
        for target in ("C-XX", "DS"):
            d = doc2()
            d["claims"].append({"id": "C-XX", "text": "Afirmación de prueba (ficticia).", "type": "fact", "data_refs": ["P0"]})
            d["derivations"][0]["result_data_id"] = target
            led = el.build_ledger(d)
            self.assertEqual(led["status"], "input_invalid", target)
            self.assertIsNone(led.get("result_links"), target)

    def test_el_vinculo_a_un_dato_valido_se_mantiene(self):
        led = el.build_ledger(doc2())
        self.assertEqual(led["result_links"][0]["data_id"], "TOT")


class EtiquetasDeGrafico(unittest.TestCase):
    """M20: ninguna etiqueta de valor sale del SVG. La prueba usa una estimación de ancho INDEPENDIENTE de la implementación
    (6 px por carácter, cota inferior del texto en negrita de 11 px) para que una estimación rota no pase inadvertida."""

    def test_barras_horizontales_con_cifras_extremas(self):
        sem = load("synthetic-editorial-extended-output.json")
        hz = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec" and b["content"].get("orientation") == "horizontal")
        for pt in hz["content"]["points"]:
            pt["value"] = str(float(pt["value"]) * 1e9)
        html = lh.render_html(sem, ed.build_plan(sem, "candidate-c"), None, None, ed.get_style("candidate-c"))
        labels = [(float(x), t) for m in re.findall(r"<svg.*?</svg>", html, flags=re.S) for x, t in re.findall(r'<text class="val" x="([\d.]+)" y="[\d.]+">([^<]+)</text>', m)]
        self.assertTrue(labels)
        for x, text in labels:
            self.assertLessEqual(x + 6.0 * len(text), 640.0, text)

    def test_barras_verticales_con_etiquetas_anchas_no_salen_por_los_bordes(self):
        sem = load("synthetic-editorial-extended-output.json")
        vt = next(b for s in sem["sections"] for b in s["blocks"] if b["type"] == "chart_spec" and b["content"].get("suggested_type") == "bar"
                  and b["content"].get("orientation") != "horizontal")
        for pt in vt["content"]["points"]:
            pt["value"] = str(float(pt["value"]) * 1e12)
        html = lh.render_html(sem, lp.build_plan(sem))
        for m in re.findall(r"<svg.*?</svg>", html, flags=re.S):
            for x, t in re.findall(r'<text class="val" x="([\d.]+)" y="[\d.]+" text-anchor="middle">([^<]+)</text>', m):
                half = 6.0 * len(t) / 2
                self.assertGreaterEqual(float(x) - half, -1.0, t)
                self.assertLessEqual(float(x) + half, 641.0, t)


if __name__ == "__main__":
    unittest.main()
