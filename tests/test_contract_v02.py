# -*- coding: utf-8 -*-
"""Pruebas de CONTRACT-02: report-input v0.2 (vínculo explícito dato↔derivación), FUNC-03 y la resolución de AUD-006 en FUNC-04.
Solo biblioteca estándar; documentos sintéticos y ficticios construidos en memoria.

Ejecución: python -I -B -X utf8 -m unittest discover -s tests -p "test_contract_v02.py"
"""
from __future__ import annotations

import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools")
sys.dont_write_bytecode = True
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import editorial_composer as ec  # noqa: E402
import evidence_ledger as el  # noqa: E402
import validate_input as vi  # noqa: E402

EXT_V01 = os.path.join(ROOT, "examples", "synthetic-editorial-extended-input.json")
EXT_V02 = os.path.join(ROOT, "examples", "synthetic-editorial-extended-input-v02.json")
SCHEMA_V01 = os.path.join(ROOT, "schemas", "report-input.schema.json")
SCHEMA_V02 = os.path.join(ROOT, "schemas", "report-input-v0.2.schema.json")


def _load(path):
    with open(path, "rb") as fh:
        return json.loads(fh.read().decode("utf-8"))


def _read(path):
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8")


def doc2(parts=(40.0, 30.0, 22.0), total=92.0, link=True, cite_sum=False, version="0.2", section=None, **kw):
    """Tres partes y un dato «Total» vinculado (o no) a una derivación `sum`. Parte del escenario integral para heredar fuentes."""
    d = copy.deepcopy(_load(EXT_V01))
    d["schema_version"] = version
    d["data"] = [dict(id=f"P{i}", label=f"Parte {i}", value=v, unit="MUSD", period="2026", kind="measured", source_id="S-01")
                 for i, v in enumerate(parts)]
    d["data"].append(dict(id="TOT", label="Total", value=total, unit="MUSD", period="2026", kind="measured", source_id="S-01"))
    der = dict(id="DS", op="sum", inputs=[f"P{i}" for i in range(len(parts))])
    if link:
        der["result_data_id"] = "TOT"
    else:
        der["declared_result"] = total
    d["derivations"] = [der]
    d["claims"] = ([dict(id="C1", text="El total es la suma de las partes (ficticio).", type="fact",
                         data_refs=[f"P{i}" for i in range(len(parts))], derivation_ids=["DS"])] if cite_sum else [])
    d["references"] = []
    ids = section if section is not None else [f"P{i}" for i in range(len(parts))] + ["TOT"]
    d["suggested_sections"] = [dict(id="SEC-A", role="findings", title="A", claim_ids=["C1"] if cite_sum else [], data_ids=ids)]
    for key, value in kw.items():
        d[key] = value
    return d


def codes(res):
    return sorted({f["code"] for f in res["findings"]})


def compose(doc):
    out = ec.compose(doc)
    return out if isinstance(out, dict) else json.loads(out)


def charts(result, section=None):
    return [b for s in result["sections"] if section in (None, s["id"]) for b in s["blocks"] if b["type"] == "chart_spec"]


def bar(result, section=None):
    found = [b for b in charts(result, section) if b["id"].split(".")[-1].startswith("bar-")]
    return found[0]["content"] if found else None


def warn_codes(content):
    return [w["code"] for w in content["warnings"]]


class Validator(unittest.TestCase):
    def test_a_v02_document_with_a_valid_link_is_valid_and_reports_its_version(self):
        res = vi.validate_document(doc2())
        self.assertTrue(res["structure"]["valid"], res["findings"])
        self.assertEqual(res["contract"]["version"], "0.2")

    def test_v01_documents_keep_their_contract_version_and_findings(self):
        res = vi.validate_document(_load(EXT_V01))
        self.assertEqual(res["contract"]["version"], "0.1")
        self.assertTrue(res["structure"]["valid"])
        self.assertFalse([c for c in codes(res) if c.startswith("LNK-") or c == "CTR-FIELD-FROM-V02"])

    def test_the_v02_fields_in_a_v01_document_are_ignored_with_an_explicit_warning(self):
        d = doc2(version="0.1")
        d["sources"][0]["date_kind"] = "publication"
        res = vi.validate_document(d)
        self.assertTrue(res["structure"]["valid"])
        fields = sorted(f["path"] for f in res["findings"] if f["code"] == "CTR-FIELD-FROM-V02")
        self.assertEqual(fields, ["$.derivations[0].result_data_id", "$.sources[0].date_kind"])
        self.assertNotIn("STR-UNKNOWN-FIELD", codes(res))
        self.assertFalse([c for c in codes(res) if c.startswith("LNK-")])  # en v0.1 el vínculo no se comprueba ni se interpreta

    def test_an_unsupported_version_lists_the_supported_ones(self):
        res = vi.validate_document(doc2(version="0.3"))
        f = [x for x in res["findings"] if x["code"] == "STR-VERSION"]
        self.assertEqual(len(f), 1)
        self.assertIn("0.1 o 0.2", f[0]["message"])
        self.assertFalse(res["structure"]["valid"])

    def test_unknown_fields_in_v02_name_the_right_version(self):
        d = doc2()
        d["derivations"][0]["campo_inventado"] = 1
        res = vi.validate_document(d)
        msg = [f["message"] for f in res["findings"] if f["code"] == "STR-UNKNOWN-FIELD"]
        self.assertEqual(len(msg), 1)
        self.assertIn("v0.2", msg[0])

    def test_a_link_to_a_missing_datum_or_to_another_kind_is_rejected(self):
        d = doc2()
        d["derivations"][0]["result_data_id"] = "NO-EXISTE"
        self.assertIn("REF-BROKEN", codes(vi.validate_document(d)))
        d["derivations"][0]["result_data_id"] = "S-01"
        res = vi.validate_document(d)
        self.assertIn("REF-KIND", codes(res))
        self.assertFalse(res["structure"]["valid"])

    def test_the_result_cannot_be_one_of_the_inputs(self):
        d = doc2()
        d["derivations"][0]["result_data_id"] = "P1"
        self.assertIn("LNK-RESULT-SELF", codes(vi.validate_document(d)))

    def test_a_datum_cannot_be_the_result_of_two_derivations(self):
        d = doc2()
        d["derivations"].append(dict(id="DS2", op="sum", inputs=["P0", "P1"], result_data_id="TOT"))
        res = vi.validate_document(d)
        self.assertIn("LNK-RESULT-DUPLICATE", codes(res))
        self.assertFalse(res["structure"]["valid"])

    def test_the_result_must_be_a_numeric_indicator(self):
        d = doc2()
        d["data"][-1]["role"] = "identifier"
        self.assertIn("LNK-RESULT-ROLE", codes(vi.validate_document(d)))
        d = doc2()
        d["data"][-1]["value"] = "noventa y dos"
        self.assertIn("LNK-RESULT-NOT-NUMERIC", codes(vi.validate_document(d)))

    def test_incompatible_units_are_rejected_for_sums(self):
        d = doc2()
        d["data"][-1]["unit"] = "USD"
        res = vi.validate_document(d)
        self.assertIn("LNK-RESULT-UNIT", codes(res))
        self.assertFalse(res["structure"]["valid"])

    def test_two_different_declared_results_are_a_contradiction(self):
        d = doc2()
        d["derivations"][0]["declared_result"] = 91.0
        res = vi.validate_document(d)
        self.assertIn("LNK-RESULT-VALUE", codes(res))
        d["derivations"][0]["declared_result"] = 92.0  # igual: sin duplicar información útil, pero no contradictorio
        self.assertNotIn("LNK-RESULT-VALUE", codes(vi.validate_document(d)))

    def test_chained_links_are_valid_but_a_cycle_is_rejected(self):
        d = doc2()
        d["data"] += [dict(id="X", label="X", value=1.0, unit="MUSD", period="2026", source_id="S-01"),
                      dict(id="Y", label="Y", value=1.0, unit="MUSD", period="2026", source_id="S-01")]
        d["derivations"] = [dict(id="D1", op="sum", inputs=["P0", "P1"], result_data_id="X"),
                            dict(id="D2", op="sum", inputs=["X", "P2"], result_data_id="TOT")]
        self.assertTrue(vi.validate_document(d)["structure"]["valid"])
        d["derivations"] = [dict(id="D1", op="sum", inputs=["P0", "Y"], result_data_id="X"),
                            dict(id="D2", op="sum", inputs=["X", "P2"], result_data_id="Y")]
        res = vi.validate_document(d)
        self.assertIn("LNK-RESULT-CYCLE", codes(res))
        self.assertFalse(res["structure"]["valid"])

    def test_a_result_of_another_period_is_reported_but_not_rejected(self):
        d = doc2()
        d["data"][-1]["period"] = "2025"
        res = vi.validate_document(d)
        self.assertTrue(res["structure"]["valid"])
        self.assertIn("LNK-RESULT-PERIOD", codes(res))

    def test_no_link_is_inferred_from_name_value_or_period(self):
        res = vi.validate_document(doc2(link=False))  # «Total» = 92 = suma de partes, mismo período y unidad
        self.assertTrue(res["structure"]["valid"])
        self.assertFalse([c for c in codes(res) if c.startswith("LNK-")])
        self.assertEqual(el.build_ledger(doc2(link=False)).get("result_links"), [])

    def test_date_kind_is_an_enumeration_in_v02(self):
        d = doc2()
        d["sources"][0]["date_kind"] = "otro-valor"
        self.assertIn("STR-ENUM", codes(vi.validate_document(d)))

    def test_the_schema_files_match_the_specification(self):
        self.assertEqual(_read(SCHEMA_V01), vi.schema_text())
        self.assertEqual(_read(SCHEMA_V02), vi.schema_text("0.2"))
        s2 = json.loads(vi.schema_text("0.2"))
        self.assertEqual(s2["x-contract-version"], "0.2")
        self.assertIn("result_data_id", s2["properties"]["derivations"]["items"]["properties"])
        self.assertNotIn("result_data_id", json.loads(vi.schema_text())["properties"]["derivations"]["items"]["properties"])
        self.assertEqual(s2["properties"]["schema_version"]["const"], "0.2")

    def test_field_policies_cover_the_new_fields_only_in_v02(self):
        self.assertIn("derivations[].result_data_id", vi.FIELD_POLICY_V02)
        self.assertNotIn("derivations[].result_data_id", vi.FIELD_POLICY)
        self.assertEqual(vi.FIELD_POLICY_V02["sources[].date_kind"], "propose")

    def test_the_stored_v02_composer_output_is_reproducible_byte_for_byte(self):
        stored = os.path.join(ROOT, "examples", "synthetic-editorial-extended-output-v02.json")
        with open(os.path.join(ROOT, "examples", "synthetic-editorial-extended-directives.json"), "rb") as fh:
            directives = fh.read()
        with open(EXT_V02, "rb") as fh:
            out = ec.compose_bytes(fh.read(), directives)
        text = out if isinstance(out, str) else json.dumps(out, indent=2, ensure_ascii=False) + "\n"
        with open(stored, "rb") as fh:
            self.assertEqual(text.encode("utf-8"), fh.read())

    def test_the_v02_example_is_valid_and_the_v01_original_is_untouched(self):
        self.assertTrue(vi.validate_document(_load(EXT_V02))["structure"]["valid"])
        self.assertEqual(_load(EXT_V01)["schema_version"], "0.1")
        self.assertNotIn("result_data_id", json.dumps(_load(EXT_V01)))


class Ledger(unittest.TestCase):
    def test_a_link_declares_the_result_and_reports_calculation_and_traceability(self):
        led = el.build_ledger(doc2())
        self.assertEqual(led["contract"]["version"], "0.2")
        (link,) = led["result_links"]
        self.assertEqual((link["derivation_id"], link["data_id"], link["op"], link["relation"]), ("DS", "TOT", "sum", "declared_result_of"))
        self.assertEqual(link["inputs"], ["P0", "P1", "P2"])
        self.assertEqual((link["unit"], link["period"], link["declared"], link["computed"]), ("MUSD", "2026", "92", "92"))
        self.assertEqual((link["declared_from"], link["calculation_status"]), ("linked_data", "EXACT_MATCH"))
        self.assertEqual((link["derivation_traceability_status"], link["data_traceability_status"]), ("TRACEABLE", "TRACEABLE"))

    def test_the_declared_value_is_not_duplicated_and_both_declarations_are_reported(self):
        d = doc2()
        d["derivations"][0]["declared_result"] = 92.0
        self.assertEqual(el.build_ledger(d)["result_links"][0]["declared_from"], "both")

    def test_a_linked_total_that_does_not_add_up_is_a_mismatch_and_keeps_the_declared_value(self):
        led = el.build_ledger(doc2(total=70.0))
        (link,) = led["result_links"]
        self.assertEqual((link["calculation_status"], link["declared"], link["computed"]), ("MISMATCH", "70", "92"))

    def test_the_link_does_not_change_traceability_or_verification(self):
        a, b = el.build_ledger(doc2()), el.build_ledger(doc2(link=False))
        st = lambda led: {e["id"]: e["traceability_status"] for e in led["elements"]}  # noqa: E731
        self.assertEqual(st(a), st(b))
        self.assertFalse(a["summary"]["evidence_verification"]["performed"])
        self.assertEqual(a["summary"]["evidence_verification"]["verified_elements"], 0)
        self.assertEqual(a["relations"], b["relations"])  # el vínculo no es una arista de dependencia

    def test_v01_ledgers_have_no_link_keys_even_if_the_field_is_present(self):
        led = el.build_ledger(doc2(version="0.1"))
        self.assertNotIn("result_links", led)
        self.assertNotIn("result_data_id", json.dumps(led["derivations"]))
        led = el.build_ledger(_load(EXT_V01))
        self.assertNotIn("result_links", led)
        self.assertEqual(led["contract"]["version"], "0.1")

    def test_an_invalid_link_yields_a_controlled_result_without_calculations(self):
        d = doc2()
        d["data"][-1]["unit"] = "USD"
        led = el.build_ledger(d)
        self.assertEqual(led["status"], "input_invalid")
        self.assertNotIn("result_links", led)

    def test_the_ledger_is_deterministic(self):
        raw = json.dumps(doc2()).encode("utf-8")
        self.assertEqual(json.dumps(el.build_ledger_bytes(raw), sort_keys=True), json.dumps(el.build_ledger_bytes(raw), sort_keys=True))


class Aud006(unittest.TestCase):
    """AUD-006: un total vinculado explícitamente a una suma se separa de sus componentes en los gráficos de comparación,
    se conserva en la tabla y en la trazabilidad, y nunca se oculta sin advertencia."""

    def test_a_correctly_linked_total_is_excluded_from_the_component_chart_with_a_warning(self):
        res = compose(doc2())
        c = bar(res)
        self.assertEqual([p["data_id"] for p in c["points"]], ["P0", "P1", "P2"])
        self.assertEqual(c["data_ids"], ["P0", "P1", "P2"])
        self.assertIn("CHT-TOTAL-EXCLUDED", warn_codes(c))
        msg = [w["message"] for w in c["warnings"] if w["code"] == "CHT-TOTAL-EXCLUDED"][0]
        self.assertIn("Total", msg)
        self.assertIn("tabla de datos", msg)
        self.assertEqual(c["excluded_data"], [dict(data_id="TOT", derivation_id="DS", reason="declared_sum_of_plotted_categories",
                                                    calculation_status="EXACT_MATCH")])

    def test_the_excluded_total_stays_in_the_data_table_and_in_the_traceability(self):
        res = compose(doc2())
        block = [b for b in charts(res) if b["content"].get("excluded_data")][0]
        rows = block["content"]["tabular_alternative"]["rows"]
        self.assertEqual([r["data_id"] for r in rows], ["P0", "P1", "P2", "TOT"])
        self.assertEqual(rows[-1]["chart_role"], "excluded_total")
        self.assertEqual(rows[-1]["value"], "92")
        self.assertIn("TOT", block["evidence"])
        self.assertIn("DS", block["evidence"])
        self.assertIn("S-01", [s["id"] for s in block["content"]["sources"]])
        self.assertIn("TOT", [d for s in block["content"]["sources"] for d in s["data_ids"]])

    def test_without_a_link_the_total_is_not_excluded_even_if_name_value_period_and_unit_match(self):
        c = bar(compose(doc2(link=False)))
        self.assertEqual(sorted(p["data_id"] for p in c["points"]), ["P0", "P1", "P2", "TOT"])
        self.assertNotIn("CHT-TOTAL-EXCLUDED", warn_codes(c))
        self.assertNotIn("excluded_data", c)

    def test_a_v01_document_keeps_its_historical_behaviour(self):
        c = bar(compose(doc2(version="0.1")))  # el campo result_data_id se ignora (con advertencia del validador)
        self.assertEqual(sorted(p["data_id"] for p in c["points"]), ["P0", "P1", "P2", "TOT"])

    def test_an_invalid_link_stops_the_composition_with_a_clear_input_error(self):
        d = doc2()
        d["data"][-1]["unit"] = "USD"
        res = compose(d)
        self.assertEqual(res["status"], "input_invalid")
        self.assertFalse(res.get("sections"))

    def test_a_numeric_coincidence_does_not_create_a_link(self):
        d = doc2(link=False)
        d["data"].append(dict(id="OTRO", label="Otros ingresos", value=92.0, unit="MUSD", period="2026", source_id="S-01"))
        d["suggested_sections"][0]["data_ids"].append("OTRO")
        c = bar(compose(d))
        self.assertEqual(sorted(p["data_id"] for p in c["points"]), ["OTRO", "P0", "P1", "P2", "TOT"])

    def test_a_partial_total_is_excluded_and_described_as_partial(self):
        d = doc2()
        d["data"].append(dict(id="SUB", label="Subtotal 0+1", value=70.0, unit="MUSD", period="2026", source_id="S-01"))
        d["derivations"] = [dict(id="DP", op="sum", inputs=["P0", "P1"], result_data_id="SUB")]
        d["suggested_sections"][0]["data_ids"] = ["P0", "P1", "P2", "SUB"]
        c = bar(compose(d))
        self.assertEqual([p["data_id"] for p in c["points"]], ["P0", "P1", "P2"])
        msg = [w["message"] for w in c["warnings"] if w["code"] == "CHT-TOTAL-EXCLUDED"][0]
        self.assertIn("total parcial", msg)

    def test_subtotals_and_chained_derivations_leave_only_the_elementary_categories(self):
        d = doc2()
        d["data"] = [dict(id=i, label=f"Cat {i}", value=v, unit="MUSD", period="2026", source_id="S-01")
                     for i, v in (("A", 10.0), ("B", 20.0), ("C", 30.0), ("D", 40.0), ("S1", 30.0), ("S2", 70.0), ("T", 100.0))]
        d["derivations"] = [dict(id="D1", op="sum", inputs=["A", "B"], result_data_id="S1"),
                            dict(id="D2", op="sum", inputs=["C", "D"], result_data_id="S2"),
                            dict(id="D3", op="sum", inputs=["S1", "S2"], result_data_id="T")]
        d["claims"] = []
        d["suggested_sections"][0].update(claim_ids=[], data_ids=["A", "B", "C", "D", "S1", "S2", "T"])
        res = compose(d)
        c = bar(res)
        self.assertEqual(sorted(p["data_id"] for p in c["points"]), ["A", "B", "C", "D"])
        self.assertEqual(sorted(x["data_id"] for x in c["excluded_data"]), ["S1", "S2", "T"])
        self.assertEqual(warn_codes(c).count("CHT-TOTAL-EXCLUDED"), 3)

    def test_a_total_whose_components_are_of_another_period_is_kept_with_an_explicit_warning(self):
        d = doc2()
        d["data"][-1]["period"] = "2025"
        d["data"].append(dict(id="X25", label="Otra cifra 2025", value=50.0, unit="MUSD", period="2025", source_id="S-01"))
        d["suggested_sections"][0]["data_ids"] = ["P0", "P1", "P2", "TOT", "X25"]
        res = compose(d)
        self.assertIn("LNK-RESULT-PERIOD", [f["code"] for f in el.build_ledger(d)["findings"]] + [f["code"] for f in vi.validate_document(d)["findings"]])
        c = [b["content"] for b in charts(res) if "TOT" in b["content"]["data_ids"]][0]
        self.assertEqual(sorted(c["data_ids"]), ["TOT", "X25"])
        self.assertIn("CHT-TOTAL-LINK-NOT-APPLIED", warn_codes(c))
        self.assertNotIn("excluded_data", c)

    def test_components_in_another_section_prevent_the_exclusion_there(self):
        d = doc2()
        d["suggested_sections"].append(dict(id="SEC-B", role="findings", title="B", claim_ids=[], data_ids=["P0", "TOT"]))
        res = compose(d)
        a, b = bar(res, "SEC-A"), bar(res, "SEC-B")
        self.assertIn("CHT-TOTAL-EXCLUDED", warn_codes(a))
        self.assertEqual(sorted(p["data_id"] for p in b["points"]), ["P0", "TOT"])
        self.assertIn("CHT-TOTAL-LINK-NOT-APPLIED", warn_codes(b))

    def test_a_mismatching_result_is_still_excluded_and_says_so(self):
        res = compose(doc2(total=70.0))
        c = bar(res)
        self.assertEqual([p["data_id"] for p in c["points"]], ["P0", "P1", "P2"])
        msg = [w["message"] for w in c["warnings"] if w["code"] == "CHT-TOTAL-EXCLUDED"][0]
        self.assertIn("no coincide con el recálculo", msg)
        self.assertEqual(c["excluded_data"][0]["calculation_status"], "MISMATCH")
        self.assertEqual([r for r in charts(res)[0]["content"]["tabular_alternative"]["rows"] if r["data_id"] == "TOT"][0]["value"], "70")

    def test_duplicate_categories_after_the_exclusion_are_reported_not_hidden(self):
        d = doc2(parts=(40.0, 40.0, 22.0), total=102.0)
        d["data"][1]["label"] = d["data"][0]["label"]  # misma etiqueta, período, unidad y valor: no es un conflicto, sí es ambiguo
        res = compose(d)
        self.assertEqual(charts(res), [])
        self.assertIn("CHT-DUPLICATE-LABEL", [n["code"] for n in res["visualizations"]["not_proposed"]])

    def test_if_fewer_than_two_categories_remain_the_chart_is_reported_as_not_proposed(self):
        d = doc2(parts=(40.0,), total=40.0)
        d["suggested_sections"][0]["data_ids"] = ["P0", "TOT"]
        res = compose(d)
        self.assertEqual(charts(res), [])
        self.assertIn("CHT-TOTAL-ONLY", [n["code"] for n in res["visualizations"]["not_proposed"]])

    def test_only_sums_are_treated_as_totals(self):
        d = doc2()
        d["derivations"][0]["op"] = "mean"
        d["data"][-1]["value"] = 30.666667
        c = bar(compose(d))
        self.assertEqual(sorted(p["data_id"] for p in c["points"]), ["P0", "P1", "P2", "TOT"])
        self.assertNotIn("CHT-TOTAL-EXCLUDED", warn_codes(c))

    def test_a_cited_composition_shows_the_total_apart_and_names_the_linked_datum(self):
        res = compose(doc2(cite_sum=True))
        comp = [b for b in charts(res) if b["id"].endswith("sum-DS")][0]
        self.assertEqual([p["data_id"] for p in comp["content"]["points"]], ["P0", "P1", "P2"])
        self.assertEqual(comp["content"]["total"]["data_id"], "TOT")
        self.assertIn("TOT", comp["evidence"])
        self.assertEqual([b for b in charts(res) if b["id"].split(".")[-1].startswith("bar-")], [])  # sin figura duplicada

    def test_the_indicators_expose_the_relation(self):
        res = compose(doc2())
        ind = res["indicators"]
        flat = {i["id"]: i for i in (ind if isinstance(ind, list) else ind.get("items", []))}
        self.assertEqual(flat["TOT"]["result_of"], "DS")
        self.assertEqual(flat["DS"]["result_data_id"], "TOT")

    def test_the_composition_is_deterministic_and_the_model_version_is_unchanged(self):
        a, b = compose(doc2()), compose(doc2())
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual((a["model"]["name"], a["model"]["version"]), ("report-semantic", "0.1"))
        self.assertEqual(a["contract"]["version"], "0.2")


if __name__ == "__main__":
    unittest.main()
