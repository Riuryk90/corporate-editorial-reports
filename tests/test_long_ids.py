"""Regresión B16: identificadores largos (hasta 64) no deben perder las etiquetas ni escribir «None» (CER-MACRO-05)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
sys.path.insert(0, TOOLS)

import evidence_ledger  # noqa: E402

LONG_OLD = "D-" + "a" * 57 + "-2024"   # 64 caracteres: el máximo del contrato
LONG_NEW = "D-" + "a" * 57 + "-2025"


def document(label=True):
    data = [{"id": LONG_OLD, "source_id": "S-1", "value": 8.1, "unit": "%", "period": "2024"},
            {"id": LONG_NEW, "source_id": "S-1", "value": 8.7, "unit": "%", "period": "2025"}]
    if label:
        data[0]["label"], data[1]["label"] = "Margen ficticio 2024", "Margen ficticio 2025"
    return {"schema_version": "0.2",
            "report": {"id": "r-1", "title": "Informe ficticio", "organization": "Organización ficticia",
                       "audience": "Comité", "purpose": "Comparar el margen", "synthetic": True,
                       "period": {"start": "2024-01-01", "end": "2025-12-31", "label": "2024 y 2025"},
                       "confidentiality": "internal"},
            "request": {"instructions": "Comparar el margen"}, "locale": {"language": "es"},
            "sources": [{"id": "S-1", "kind": "document", "title": "Cuadro ficticio", "locator": "txt:a",
                         "provenance": {"origin": "sintético"},
                         "permissions": {"internal_analysis": "granted", "excerpt_inclusion": "granted",
                                         "redistribution": "granted"},
                         "usage_basis": "Datos sintéticos.", "sensitivity": "synthetic"}],
            "data": data,
            "derivations": [{"id": "V-" + "b" * 62, "op": "delta_pp", "inputs": [LONG_OLD, LONG_NEW]}],
            "claims": [{"id": "C-1", "type": "fact", "text": "El margen cambió.", "data_refs": [LONG_OLD, LONG_NEW],
                        "derivation_ids": ["V-" + "b" * 62]}],
            "suggested_sections": [{"id": "SEC-1", "role": "findings", "title": "Margen", "claim_ids": ["C-1"],
                                    "data_ids": [LONG_OLD, LONG_NEW]}]}


class LedgerKeepsIds(unittest.TestCase):
    def test_known_input_ids_are_not_truncated(self):
        ledger = evidence_ledger.build_ledger_bytes(json.dumps(document()).encode("utf-8"))
        ids = [i["id"] for d in ledger["derivations"] for i in d["inputs"]]
        self.assertEqual(ids, [LONG_OLD, LONG_NEW])


class EveryStyleShowsLabels(unittest.TestCase):
    def build(self, doc, style):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = os.path.join(tmp, "in.json"), os.path.join(tmp, "out")
            with open(src, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)
            proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", os.path.join(TOOLS, "report_build.py"), src,
                                   "--out", out, "--editorial", style], capture_output=True, timeout=120, check=False)
            self.assertIn(proc.returncode, (0, 1), proc.stderr.decode("utf-8", "replace"))
            with open(os.path.join(out, "report.html"), encoding="utf-8") as fh:
                return fh.read()

    def test_no_none_and_labels_present(self):
        for style in ("classic", "candidate-a", "candidate-b", "candidate-c", "candidate-c-adaptive"):
            with self.subTest(style=style):
                html = self.build(document(), style)
                self.assertNotIn("None (", html)
                self.assertIn("Margen ficticio 2024 (8,1", html)

    def test_data_without_label_never_prints_none(self):
        for style in ("classic", "candidate-c"):
            with self.subTest(style=style):
                self.assertNotIn("None (", self.build(document(label=False), style))


if __name__ == "__main__":
    unittest.main()
