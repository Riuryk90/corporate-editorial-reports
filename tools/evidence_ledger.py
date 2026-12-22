# -*- coding: utf-8 -*-
"""Libro de evidencia de `report-input` v0.1 (FUNC-03). [PROPUESTO] — preliminar.

Conecta fuentes, datos, referencias, derivaciones y afirmaciones de un documento ya validado por
FUNC-02, recalcula las derivaciones con `Decimal` y devuelve un resultado JSON determinista.

Garantías de diseño:
  * Solo biblioteca estándar; sin red; no abre localizadores; no escribe archivos; no modifica la entrada.
  * Una entrada inválida (según FUNC-02) produce un resultado controlado SIN cálculos.
  * Dos ejes separados: `traceability_status` (cadena de evidencia) y `calculation_status` (operación
    matemática de una derivación). Recalcular una derivación NO verifica la evidencia: no existe ningún
    mecanismo implementado para comprobar fuentes, datos ni afirmaciones, así que `VERIFIED` (estado de
    trazabilidad reservado) no se asigna nunca.
  * Una coincidencia por redondeo (`ROUNDED_MATCH`) no es una igualdad matemática (`EXACT_MATCH`).
  * Una contradicción solo se declara cuando se demuestra con los datos del propio documento
    (misma magnitud y contexto, o una derivación cuyo resultado declarado no coincide al recalcular).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from decimal import ROUND_HALF_UP, Context, Decimal, DivisionByZero, Inexact, InvalidOperation

sys.dont_write_bytecode = True

# --- Acceso al validador FUNC-02 (se importa tal cual; no se duplica ni se modifica) ---------------
try:
    import validate_input as vi
except ImportError:  # p. ej. `python -I tools/evidence_ledger.py`: -I no añade la carpeta del script
    _spec = importlib.util.spec_from_file_location(
        "validate_input", os.path.join(os.path.dirname(os.path.abspath(__file__)), "validate_input.py"))
    vi = importlib.util.module_from_spec(_spec)
    sys.modules["validate_input"] = vi
    _spec.loader.exec_module(vi)

ENGINE_NAME = "evidence-ledger"
ENGINE_VERSION = "0.1.0"
EXIT_OK, EXIT_STRICT, EXIT_INVALID, EXIT_IO, EXIT_INTERNAL = vi.EXIT_OK, vi.EXIT_STRICT, vi.EXIT_INVALID, vi.EXIT_IO, vi.EXIT_INTERNAL

# --- Estados de trazabilidad -------------------------------------------------------------------
DECLARED, TRACEABLE, VERIFIED = "DECLARED", "TRACEABLE", "VERIFIED"
INSUFFICIENT, CONFLICTING, PENDING = "INSUFFICIENT", "CONFLICTING", "PENDING"
STATES = (DECLARED, TRACEABLE, VERIFIED, INSUFFICIENT, CONFLICTING, PENDING)  # VERIFIED: reservado, nunca se asigna
# Estados de cálculo (solo las derivaciones los tienen; el resto de elementos es NOT_APPLICABLE)
CALC_STATES = ("EXACT_MATCH", "ROUNDED_MATCH", "MISMATCH", "NOT_CALCULABLE", "NOT_COMPARED", "NOT_APPLICABLE")
ISSUE_PRECEDENCE = (CONFLICTING, INSUFFICIENT, PENDING)  # un estado de problema domina al resto

KINDS = ("source", "reference", "data", "derivation", "claim")
COLLECTION_OF = {"source": "sources", "reference": "references", "data": "data",
                 "derivation": "derivations", "claim": "claims"}

# --- Aritmética (Decimal; nunca float) -----------------------------------------------------------
CALC_PREC = 80            # dígitos significativos del contexto de cálculo
MAX_ADJUSTED = 24         # una entrada con |valor| >= 10**25 no se calcula (evita pérdida de precisión)
OUT_PLACES = 12           # decimales con que se informa `computed` (redondeo ROUND_HALF_UP)
MAX_PLACES = 40           # decimales máximos que se consideran de un resultado declarado
CTX = Context(prec=CALC_PREC, rounding=ROUND_HALF_UP, Emax=999999, Emin=-999999,
              traps=[InvalidOperation, DivisionByZero])
PERCENT_UNIT = "%"
ECHO = 40

# Convención de orden de `inputs` (FUNC-03). El contrato v0.1 NO la define y NO se infiere de etiquetas, períodos
# ni del ejemplo: se aplica la posición en `inputs`, tal cual.
#   sum, mean: operandos sin orden significativo.
#   delta, delta_pp, pct_change: [referencia, actual]  → actual − referencia  (pct_change: / referencia × 100)
#   ratio: [numerador, denominador].
OPERAND_ROLES = {"sum": None, "mean": None, "delta": ("reference", "current"), "delta_pp": ("reference", "current"),
                 "pct_change": ("reference", "current"), "ratio": ("numerator", "denominator")}
ARITY = {"delta": ("exactly", 2), "delta_pp": ("exactly", 2), "pct_change": ("exactly", 2),
         "ratio": ("exactly", 2), "sum": ("atleast", 1), "mean": ("atleast", 1)}

# --- Catálogo de hallazgos: código → (severidad, requiere acción, mensaje, acción) -------------------
CATALOG = {
    "EVL-INPUT-INVALID": ("ERROR", True, "La entrada no es válida según FUNC-02: no se construyó el libro ni se calculó nada.",
                          "Corregir los errores del validador y repetir."),
    "EVL-REF-UNRESOLVED": ("WARNING", True, "El elemento «{id}» referencia «{ref}», que no existe o no es del tipo esperado.",
                           "Corregir la referencia."),
    "EVL-CYCLE": ("WARNING", True, "La afirmación «{id}» forma parte de un ciclo de apoyo entre afirmaciones.",
                  "Romper el ciclo de `supports`."),
    "EVL-CLAIM-NO-SUPPORT": ("WARNING", True, "La afirmación «{id}» no declara datos, referencias, derivaciones ni apoyos.",
                             "Aportar respaldo o retirar la afirmación."),
    "EVL-CLAIM-REJECTED": ("WARNING", True, "La afirmación «{id}» consta como rechazada en la revisión humana.",
                           "No incluirla en el informe o resolver la revisión."),
    "EVL-REVIEW-PENDING": ("WARNING", True, "La afirmación «{id}» ({type}) espera revisión humana.",
                           "Revisar y confirmar o rechazar la afirmación."),
    "EVL-SOURCE-DENIED": ("WARNING", True, "La fuente «{id}» no permite el análisis interno: su evidencia no es utilizable.",
                          "Obtener permiso o retirar la fuente."),
    "EVL-DATA-NO-SOURCE": ("WARNING", True, "El dato «{id}» no declara la fuente de la que procede.",
                           "Indicar `source_id`."),
    "EVL-DATA-CONFLICT": ("WARNING", True, "Los datos {ids} representan la misma magnitud y contexto pero tienen valores distintos.",
                          "Determinar el valor correcto o distinguir sus contextos."),
    "EVL-CALC-MISMATCH": ("WARNING", True, "La derivación «{id}» declara {declared} pero el cálculo da {computed} al redondearlo a {places} decimales.",
                          "Corregir el resultado declarado o las entradas."),
    "EVL-CALC-DIV-ZERO": ("WARNING", True, "La derivación «{id}» divide por cero: no es calculable.",
                          "Revisar las entradas."),
    "EVL-CALC-UNITS": ("WARNING", True, "La derivación «{id}» combina unidades incompatibles o ausentes: no se calcula.",
                       "Unificar las unidades de los datos."),
    "EVL-CALC-ARITY": ("WARNING", True, "La derivación «{id}» no tiene el número de entradas que exige la operación «{op}».",
                       "Corregir `inputs`."),
    "EVL-CALC-INPUT": ("WARNING", True, "La derivación «{id}» tiene una entrada no utilizable ({why}): no se calcula.",
                       "Corregir los datos de entrada."),
    "EVL-CALC-BASE": ("WARNING", True, "La derivación «{id}» tiene una base negativa: la variación porcentual sería engañosa.",
                      "Usar `delta` o revisar la base."),
    "EVL-CALC-ERROR": ("WARNING", True, "La derivación «{id}» no pudo calcularse con la precisión disponible.",
                       "Revisar las magnitudes de las entradas."),
    "EVL-CALC-ROUNDED-MATCH": ("INFO", False, "La derivación «{id}» coincide con lo declarado solo tras redondear el cálculo a {places} decimales: no es una igualdad exacta.", ""),
    "EVL-CALC-NOT-RECALCULABLE": ("INFO", False, "La derivación «{id}» usa la operación «{op}», que no puede recalcularse.", ""),
    "EVL-CALC-NO-DECLARED": ("INFO", False, "La derivación «{id}» no declara resultado: se informa el calculado sin compararlo.", ""),
    "EVL-NO-SOURCE-VERIFICATION": ("INFO", False, "Ninguna fuente se abrió ni se comprobó: no hay verificación de evidencia; el recálculo de derivaciones no la sustituye.", ""),
    "EVL-CLAIM-TEXT-NOT-CHECKED": ("INFO", False, "El texto de las afirmaciones no se compara con las cifras: solo se resuelve su cadena de respaldo.", ""),
    "EVL-ORDER-CONVENTION": ("INFO", False, "El orden de los operandos sigue la convención de FUNC-03 (ver `conventions`): el contrato no la define y no se infiere de etiquetas ni períodos.", ""),
}
SEVERITY_ORDER = {"ERROR": 0, "WARNING": 1, "INFO": 2}


def _safe(value, limit=ECHO):
    """Representación acotada y sin caracteres de control de un valor cualquiera (nunca lanza)."""
    text = value if isinstance(value, str) else ("" if value is None else type(value).__name__)
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]", "?", text)
    return text if len(text) <= limit else text[:limit] + "…"


def _finding(code, path, element_id=None, **fmt):
    sev, action, msg, _ = CATALOG[code]
    safe = {k: (v if k in ("ids", "declared", "computed") else _safe(v)) if not isinstance(v, (int, float)) else v
            for k, v in fmt.items()}
    return {"code": code, "severity": sev, "path": path, "element_id": element_id,
            "message": msg.format(**safe), "action_required": action}


def _sort_key(f):
    return (SEVERITY_ORDER[f["severity"]], f["path"], f["code"], f["message"])


def _path(kind, index):
    return "$.%s[%d]" % (COLLECTION_OF[kind], index)


def _list(value):
    return value if isinstance(value, list) else []


def _is_num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _to_decimal(value):
    """Decimal exacto de un número JSON; None si no es un número finito utilizable."""
    if not _is_num(value):
        return None
    try:
        d = Decimal(value) if isinstance(value, int) else Decimal(repr(value))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def _shown(unit):
    """Unidad acotada y sin caracteres de control para informar (la comparación usa la completa)."""
    return None if unit is None else _safe(unit)


def _fmt(d, places=OUT_PLACES):
    """Texto determinista de un Decimal: sin exponente, ≤ `places` decimales, sin ceros finales ni «-0»."""
    try:
        q = d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP, context=CTX)
    except InvalidOperation:  # magnitud inabarcable con la precisión de cálculo: notación científica, sin redondear
        return format(d, "e")
    if q.is_zero() and not d.is_zero():  # un valor no nulo nunca se muestra como «0»
        return format(d, ".6e")
    text = format(q, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _places(d):
    return max(0, min(MAX_PLACES, -d.as_tuple().exponent))


def _norm_label(value):
    return " ".join(value.split()).casefold() if isinstance(value, str) else ""


def _emit(stream, text):
    """Escribe texto sin que un carácter no codificable (p. ej. un sustituto aislado) lance excepciones."""
    stream.write(text.encode("utf-8", "backslashreplace").decode("utf-8"))


def _nonempty(value):
    return isinstance(value, str) and value.strip() != ""


def _unit(value):
    return " ".join(value.split()) if _nonempty(value) else None


# ====================================================================================================
# Índices y grafo
# ====================================================================================================
def _index(doc):
    """Elementos por id (el primero gana ante duplicados) y orden de documento."""
    elements, order = {}, []
    for kind in KINDS:
        for i, item in enumerate(_list(doc.get(COLLECTION_OF[kind]))):
            if not isinstance(item, dict):
                continue
            eid = item.get("id")
            if not isinstance(eid, str) or eid in elements:
                continue
            elements[eid] = {"id": eid, "kind": kind, "raw": item, "path": _path(kind, i), "index": i,
                             "depends_on": [], "reasons": [], "findings": []}
            order.append(eid)
    return elements, order


def _edges(elements, order, findings):
    """Aristas dependiente → dependencia. Registra referencias no resueltas (defensa en profundidad)."""
    edges = []
    specs = {"data": (("source_id", False, "source", "data.source"),),
             "reference": (("source_id", False, "source", "reference.source"),),
             "derivation": (("inputs", True, "data", "derivation.input"),),
             "claim": (("data_refs", True, "data", "claim.data"), ("reference_ids", True, "reference", "claim.reference"),
                       ("derivation_ids", True, "derivation", "claim.derivation"), ("supports", True, "claim", "claim.supports"))}
    for eid in order:
        el = elements[eid]
        for field, is_list, expected, rel in specs.get(el["kind"], ()):
            raw = el["raw"].get(field)
            refs = raw if is_list and isinstance(raw, list) else ([raw] if not is_list and raw is not None else [])
            for pos, ref in enumerate(refs):
                target = elements.get(ref) if isinstance(ref, str) else None
                if target is None or target["kind"] != expected:
                    el["unresolved"] = el.get("unresolved", 0) + 1
                    findings.append(_finding("EVL-REF-UNRESOLVED", el["path"] + "." + field, eid, id=eid, ref=ref))
                    continue
                edges.append({"from": eid, "to": ref, "type": rel, "position": pos})
                el["depends_on"].append(ref)
    return edges


def _claim_order(elements, order, findings):
    """Orden topológico de las afirmaciones por `supports` (Kahn, determinista) y miembros de ciclos (Tarjan iterativo)."""
    claims = [e for e in order if elements[e]["kind"] == "claim"]
    succ = {c: [d for d in elements[c]["depends_on"] if elements[d]["kind"] == "claim"] for c in claims}
    # Tarjan iterativo
    index, low, on, stack, comps, counter = {}, {}, set(), [], [], [0]
    for root in claims:
        if root in index:
            continue
        work = [(root, 0)]
        while work:
            node, pos = work.pop()
            if pos == 0:
                index[node] = low[node] = counter[0]
                counter[0] += 1
                stack.append(node)
                on.add(node)
            advanced = False
            for k in range(pos, len(succ[node])):
                nxt = succ[node][k]
                if nxt not in index:
                    work.append((node, k + 1))
                    work.append((nxt, 0))
                    advanced = True
                    break
                if nxt in on:
                    low[node] = min(low[node], index[nxt])
            if advanced:
                continue
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                comps.append(comp)
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
    cyclic = set()
    for comp in comps:
        if len(comp) > 1 or comp[0] in succ[comp[0]]:
            cyclic.update(comp)
    for c in sorted(cyclic, key=lambda x: elements[x]["index"]):
        findings.append(_finding("EVL-CYCLE", elements[c]["path"] + ".supports", c, id=c))
    # Kahn sobre el resto (las dependientes de un ciclo quedan sin orden y se tratan aparte)
    pending = {c: sum(1 for d in succ[c] if d not in cyclic) for c in claims if c not in cyclic}
    users = {}
    for c in pending:
        for d in succ[c]:
            if d not in cyclic:
                users.setdefault(d, []).append(c)
    ready = sorted((c for c, n in pending.items() if n == 0), key=lambda x: elements[x]["index"])
    ordered = []
    while ready:
        c = ready.pop(0)
        ordered.append(c)
        for u in users.get(c, []):
            pending[u] -= 1
            if pending[u] == 0:
                ready.append(u)
        ready.sort(key=lambda x: elements[x]["index"])
    return ordered, cyclic


# ====================================================================================================
# Derivaciones
# ====================================================================================================
def _linked_result(der, elements, v2):
    """Dato que `result_data_id` (report-input v0.2) declara como resultado de la derivación; None si no hay vínculo válido.
    En documentos v0.1 el campo se ignora siempre. El vínculo es explícito: nunca se infiere."""
    if not v2:
        return None
    rid = der["raw"].get("result_data_id")
    target = elements.get(rid) if isinstance(rid, str) else None
    return target if target is not None and target["kind"] == "data" else None


def _evaluate(der, elements, v2=False):
    """Evalúa una derivación. Devuelve el bloque `evaluation` y el hallazgo (o None)."""
    ev, finding = _evaluate_raw(der, elements, v2)
    for entry in ev["inputs"]:
        entry["unit"] = _shown(entry["unit"])
    return ev, finding


def _evaluate_raw(der, elements, v2=False):
    did, op, path = der["id"], der["raw"].get("op"), der["path"]
    inputs_raw = _list(der["raw"].get("inputs"))
    declared_raw = der["raw"].get("declared_result")
    link = _linked_result(der, elements, v2)
    declared_from = "declared_result" if declared_raw is not None else None
    if link is not None:
        if declared_raw is None:  # sin duplicar: el resultado declarado es el valor del dato vinculado
            declared_raw, declared_from = link["raw"].get("value"), "linked_data"
        else:
            declared_from = "both"
    declared_d = _to_decimal(declared_raw)
    ev = {"op": op if isinstance(op, str) else None, "inputs": [], "formula": None, "unit": None,
          "calculation_status": "NOT_CALCULABLE", "reason": None,
          "computed": None, "declared": _fmt(declared_d, MAX_PLACES) if declared_d is not None else None,
          "computed_rounded_for_comparison": None, "exact_match": None, "rounded_match": None,
          "difference": None, "difference_after_rounding": None,
          "precision": {"computed_exact": None, "computed_decimals_shown": OUT_PLACES, "computed_rounding": None,
                        "internal_significant_digits": CALC_PREC,
                        "declared_decimals": _places(declared_d) if declared_d is not None else None,
                        "comparison_rounding": "ROUND_HALF_UP"}}
    if link is not None:  # solo v0.2: claves ausentes en v0.1 (la salida de v0.1 no cambia)
        ev["result_data_id"], ev["declared_from"] = link["id"], declared_from
    roles = OPERAND_ROLES.get(op) if isinstance(op, str) else None
    values, units, failure = [], [], None
    for pos, ref in enumerate(inputs_raw):
        el = elements.get(ref) if isinstance(ref, str) else None
        role = "operand" if op in ("sum", "mean") else (roles[pos] if roles and pos < len(roles) else None)
        # el identificador de un dato existente es una clave (la composición la usa para hallar su etiqueta): va íntegro.
        # Solo se acota el eco de una referencia que no existe.
        entry = {"id": ref if el is not None else _safe(ref), "role": role, "value": None, "unit": None}
        if el is None or el["kind"] != "data":
            failure = failure or ("EVL-CALC-INPUT", "dato inexistente")
        else:
            raw = el["raw"]
            d = _to_decimal(raw.get("value"))
            entry["unit"] = _unit(raw.get("unit"))  # completa; solo se acota al informar (ver `_shown`)
            drole = raw.get("role", "indicator")
            if "value" not in raw or raw.get("value") is None:
                failure = failure or ("EVL-CALC-INPUT", "valor ausente")
            elif d is None:
                failure = failure or ("EVL-CALC-INPUT", "valor no numérico")
            elif drole != "indicator":
                failure = failure or ("EVL-CALC-INPUT", "el dato no es un indicador")
            elif d.adjusted() > MAX_ADJUSTED:
                failure = failure or ("EVL-CALC-INPUT", "magnitud fuera de rango")
            else:
                entry["value"] = _fmt(d, MAX_PLACES)
            values.append(d)
            units.append(entry["unit"])
        ev["inputs"].append(entry)

    def fail(code, why=None):
        ev["calculation_status"], ev["reason"] = "NOT_CALCULABLE", code
        return ev, _finding(code, path, did, id=did, op=op, why=why or "")

    if op == "other" or not isinstance(op, str) or op not in ARITY:
        ev["calculation_status"], ev["reason"] = "NOT_CALCULABLE", "EVL-CALC-NOT-RECALCULABLE"
        return ev, _finding("EVL-CALC-NOT-RECALCULABLE", path, did, id=did, op=op)
    mode, n = ARITY[op]
    if (len(inputs_raw) != n) if mode == "exactly" else (len(inputs_raw) < n):
        return fail("EVL-CALC-ARITY")
    if failure:
        return fail(failure[0], failure[1])
    distinct = set(units)
    if op != "ratio" and (len(distinct) != 1 or None in distinct) and distinct != {None}:
        return fail("EVL-CALC-UNITS")  # (todas sin unidad: se calcula y el resultado queda sin unidad)
    if op == "delta_pp" and (units[0] != PERCENT_UNIT or units[1] != PERCENT_UNIT):
        return fail("EVL-CALC-UNITS")
    ctx = CTX.copy()  # contexto propio por derivación: sus señales indican si el cálculo fue exacto
    ctx.clear_flags()
    try:
        if op == "sum":
            result, formula, unit = _sum(values, ctx), "Σ operandos", units[0]
        elif op == "mean":
            result, formula, unit = ctx.divide(_sum(values, ctx), Decimal(len(values))), "Σ operandos / n", units[0]
        elif op == "delta":
            result, formula, unit = ctx.subtract(values[1], values[0]), "actual − referencia", units[0]
        elif op == "delta_pp":
            result, formula, unit = ctx.subtract(values[1], values[0]), "actual − referencia (puntos porcentuales)", "pp"
        elif op == "pct_change":
            base = values[0]
            if base.is_zero():
                return fail("EVL-CALC-DIV-ZERO")
            if base < 0:
                return fail("EVL-CALC-BASE")
            result = ctx.multiply(ctx.divide(ctx.subtract(values[1], base), base), Decimal(100))
            formula, unit = "(actual − referencia) / referencia × 100", PERCENT_UNIT
        else:  # ratio
            if values[1].is_zero():
                return fail("EVL-CALC-DIV-ZERO")
            result, formula = ctx.divide(values[0], values[1]), "numerador / denominador"
            unit = "adimensional" if units[0] == units[1] else (
                None if None in units else "%s/%s" % (units[0], units[1]))
        inexact = bool(ctx.flags[Inexact])  # el cálculo mismo tuvo que redondearse a CALC_PREC dígitos
        shown = _fmt(result)
        computed_exact = (not inexact) and Decimal(shown) == result
        compared = None
        if declared_d is not None:
            places = _places(declared_d)
            rounded = result.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP, context=ctx)
            compared = (places, rounded, (not inexact) and result == declared_d, rounded == declared_d,
                        _fmt(ctx.subtract(result, declared_d)), _fmt(ctx.subtract(rounded, declared_d), MAX_PLACES))
    except (InvalidOperation, ArithmeticError):
        return fail("EVL-CALC-ERROR")
    ev["computed"], ev["formula"], ev["unit"] = shown, formula, _shown(unit)
    ev["precision"]["computed_exact"] = computed_exact
    ev["precision"]["computed_rounding"] = None if computed_exact else "ROUND_HALF_UP"
    if compared is None:
        ev["calculation_status"] = "NOT_COMPARED"
        return ev, _finding("EVL-CALC-NO-DECLARED", path, did, id=did)
    places, rounded, exact, rounded_eq, diff, diff_rounded = compared
    ev.update(computed_rounded_for_comparison=_fmt(rounded, MAX_PLACES), exact_match=exact, rounded_match=rounded_eq,
              difference=diff, difference_after_rounding=diff_rounded)
    if exact:
        ev["calculation_status"] = "EXACT_MATCH"
        return ev, None
    if rounded_eq:
        ev["calculation_status"] = "ROUNDED_MATCH"
        return ev, _finding("EVL-CALC-ROUNDED-MATCH", path, did, id=did, places=places)
    ev["calculation_status"], ev["reason"] = "MISMATCH", "EVL-CALC-MISMATCH"
    return ev, _finding("EVL-CALC-MISMATCH", path, did, id=did, declared=_fmt(declared_d, MAX_PLACES),
                        computed=_fmt(rounded, MAX_PLACES), places=places)


def _sum(values, ctx):
    total = Decimal(0)
    for v in values:
        total = ctx.add(total, v)
    return total


# ====================================================================================================
# Datos: contradicciones demostrables
# ====================================================================================================
def _data_conflicts(elements, order, findings):
    """Datos de la misma magnitud y contexto con valores distintos. Devuelve los ids en conflicto."""
    groups = {}
    for eid in order:
        el = elements[eid]
        if el["kind"] != "data":
            continue
        raw = el["raw"]
        label, period, unit = _norm_label(raw.get("label")), _norm_label(raw.get("period")), _unit(raw.get("unit"))
        kind, role = raw.get("kind", "unknown"), raw.get("role", "indicator")
        kind, role = (kind if isinstance(kind, str) else None), (role if isinstance(role, str) else None)
        if not label or not period or kind in (None, "unknown") or role is None or "value" not in raw:
            continue  # sin contexto suficiente no se puede afirmar que sea la misma magnitud
        groups.setdefault((label, period, unit, kind, role), []).append(eid)
    conflicted = set()
    for key in sorted(groups, key=lambda k: elements[groups[k][0]]["index"]):
        ids = groups[key]
        if len(ids) < 2:
            continue
        seen = {}
        for eid in ids:
            v = elements[eid]["raw"].get("value")
            d = _to_decimal(v)
            token = ("n", d) if d is not None else ("s", v.strip() if isinstance(v, str) else repr(type(v)))
            seen.setdefault(token, []).append(eid)
        if len(seen) > 1:
            conflicted.update(ids)
            findings.append(_finding("EVL-DATA-CONFLICT", elements[ids[0]]["path"], ids[0],
                                     ids=", ".join("«%s»" % _safe(i) for i in ids[:6]) + (" …" if len(ids) > 6 else "")))
    return conflicted


# ====================================================================================================
# Motor principal
# ====================================================================================================
def _worst(statuses):
    for s in ISSUE_PRECEDENCE:
        if s in statuses:
            return s
    return None


def analyze(doc):
    """Construye el libro de evidencia de un documento. NO valida: úsese `build_ledger` para el flujo completo.

    Es defensivo ante tipos inesperados (no lanza por el contenido). No modifica `doc`."""
    doc = doc if isinstance(doc, dict) else {}
    v2 = doc.get("schema_version") == "0.2"
    findings = []
    elements, order = _index(doc)
    edges = _edges(elements, order, findings)
    conflicted = _data_conflicts(elements, order, findings)
    claim_topo, cyclic = _claim_order(elements, order, findings)
    status, reasons, evaluations = {}, {}, {}

    def add_reason(eid, code):
        if code not in reasons[eid]:
            reasons[eid].append(code)

    for eid in order:
        reasons[eid] = []
    # 1. fuentes
    for eid in order:
        el = elements[eid]
        if el["kind"] != "source":
            continue
        perms = el["raw"].get("permissions")
        if isinstance(perms, dict) and perms.get("internal_analysis") == "denied":
            status[eid] = INSUFFICIENT
            add_reason(eid, "EVL-SOURCE-DENIED")
            findings.append(_finding("EVL-SOURCE-DENIED", el["path"] + ".permissions.internal_analysis", eid, id=eid))
        else:
            status[eid] = DECLARED
    # 2. referencias y datos (dependen de su fuente)
    for eid in order:
        el = elements[eid]
        if el["kind"] not in ("reference", "data"):
            continue
        if el["kind"] == "data" and not el["depends_on"] and el["raw"].get("source_id") is None:
            status[eid] = INSUFFICIENT
            add_reason(eid, "EVL-DATA-NO-SOURCE")
            findings.append(_finding("EVL-DATA-NO-SOURCE", el["path"], eid, id=eid))
        elif el.get("unresolved") or not el["depends_on"]:
            status[eid] = INSUFFICIENT
            add_reason(eid, "EVL-REF-UNRESOLVED")
        elif status.get(el["depends_on"][0]) == INSUFFICIENT:
            status[eid] = INSUFFICIENT
            add_reason(eid, "EVL-DEP-INSUFFICIENT")
        else:
            status[eid] = TRACEABLE
        if eid in conflicted:
            status[eid] = CONFLICTING
            add_reason(eid, "EVL-DATA-CONFLICT")
    # 3. derivaciones
    for eid in order:
        el = elements[eid]
        if el["kind"] != "derivation":
            continue
        ev, finding = _evaluate(el, elements, v2)
        evaluations[eid] = ev
        if finding:
            findings.append(finding)
            add_reason(eid, finding["code"])
        # el estado de cálculo NO eleva la trazabilidad: una derivación coincidente es TRACEABLE como cualquier otra
        cs = ev["calculation_status"]
        if cs == "MISMATCH":
            base = CONFLICTING
        elif cs == "NOT_CALCULABLE" and ev["reason"] != "EVL-CALC-NOT-RECALCULABLE":
            base = INSUFFICIENT
        else:
            base = TRACEABLE
        if el.get("unresolved") or not el["depends_on"]:
            base = INSUFFICIENT
            add_reason(eid, "EVL-REF-UNRESOLVED")
        dep_states = {status[d] for d in el["depends_on"] if d in status}
        for st in ISSUE_PRECEDENCE:
            if st in dep_states:
                add_reason(eid, "EVL-DEP-" + st)
        status[eid] = _worst({base} | dep_states) or base
    # 4. afirmaciones: primero las que dependen de un ciclo (estado INSUFFICIENT), después el orden topológico
    def claim_status(eid):
        el = elements[eid]
        raw = el["raw"]
        ctype = raw.get("type", "unknown")
        review = raw.get("review_status", "pending")
        own = []
        if not el["depends_on"] and not el.get("unresolved"):
            own.append(INSUFFICIENT)
            add_reason(eid, "EVL-CLAIM-NO-SUPPORT")
            findings.append(_finding("EVL-CLAIM-NO-SUPPORT", el["path"], eid, id=eid))
        if el.get("unresolved"):
            own.append(INSUFFICIENT)
            add_reason(eid, "EVL-REF-UNRESOLVED")
        if review == "rejected":
            own.append(INSUFFICIENT)
            add_reason(eid, "EVL-CLAIM-REJECTED")
            findings.append(_finding("EVL-CLAIM-REJECTED", el["path"] + ".review_status", eid, id=eid))
        elif review == "confirmed":
            add_reason(eid, "EVL-REVIEW-CONFIRMED-NOT-VERIFIED")
        elif ctype in ("interpretation", "recommendation"):
            own.append(PENDING)
            add_reason(eid, "EVL-REVIEW-PENDING")
            findings.append(_finding("EVL-REVIEW-PENDING", el["path"], eid, id=eid, type=ctype))
        dep_states = {status[d] for d in el["depends_on"] if d in status}
        for s in ISSUE_PRECEDENCE:
            if s in dep_states:
                add_reason(eid, "EVL-DEP-" + s)
        worst = _worst(set(own) | dep_states)
        return worst or TRACEABLE

    for eid in order:
        if eid in cyclic:
            status[eid] = INSUFFICIENT
            add_reason(eid, "EVL-CYCLE")
    done = set(cyclic)
    for eid in claim_topo:
        status[eid] = claim_status(eid)
        done.add(eid)
    # 5. hallazgos globales informativos
    if any(e["kind"] in ("data", "claim", "source") for e in elements.values()):
        findings.append(_finding("EVL-NO-SOURCE-VERIFICATION", "$"))
    if any(e["kind"] == "claim" for e in elements.values()):
        findings.append(_finding("EVL-CLAIM-TEXT-NOT-CHECKED", "$.claims"))
    if evaluations:
        findings.append(_finding("EVL-ORDER-CONVENTION", "$.derivations"))
    findings.sort(key=_sort_key)
    links = _result_links(elements, order, status, evaluations, v2)
    return _assemble(elements, order, edges, status, reasons, evaluations, findings, claim_topo, links)


def _upstream_counts(elements, order, claim_topo):
    """Elementos distintos aguas arriba (transitivo) de cada elemento, con máscaras de bits (O(aristas)).
    En ciclos de afirmaciones solo se acumulan las dependencias ya calculadas (esos casos ya son INSUFFICIENT)."""
    bit = {eid: 1 << n for n, eid in enumerate(order)}
    claims_in_topo = set(claim_topo)
    sequence = [e for e in order if elements[e]["kind"] != "claim"] + list(claim_topo) + \
        [e for e in order if elements[e]["kind"] == "claim" and e not in claims_in_topo]
    up = {}
    for eid in sequence:
        mask = 0
        for d in elements[eid]["depends_on"]:
            mask |= bit[d] | up.get(d, 0)
        up[eid] = mask & ~bit[eid]
    return {eid: up[eid].bit_count() for eid in order}


def _result_links(elements, order, status, evaluations, v2):
    """Vínculos explícitos derivación → dato-resultado (solo v0.2). No intervienen en la propagación de la trazabilidad:
    la trazabilidad y la verificación siguen separadas; el vínculo solo declara qué dato es el resultado de qué cálculo."""
    if not v2:
        return None
    out = []
    for eid in order:
        ev = evaluations.get(eid)
        if not ev or "result_data_id" not in ev:
            continue
        data = elements[ev["result_data_id"]]["raw"]
        out.append({"derivation_id": eid, "data_id": ev["result_data_id"], "relation": "declared_result_of",
                    "op": ev["op"], "inputs": [entry["id"] for entry in ev["inputs"]],
                    "unit": _shown(_unit(data.get("unit"))), "period": data.get("period") if isinstance(data.get("period"), str) else None,
                    "declared": ev["declared"], "declared_from": ev["declared_from"], "computed": ev["computed"],
                    "calculation_status": ev["calculation_status"],
                    "derivation_traceability_status": status[eid], "data_traceability_status": status[ev["result_data_id"]]})
    return out


def _assemble(elements, order, edges, status, reasons, evaluations, findings, claim_topo, links=None):
    used = {}
    for e in edges:
        used.setdefault(e["to"], []).append(e["from"])
    upstream = _upstream_counts(elements, order, claim_topo)
    out_elements = []
    for eid in order:
        el = elements[eid]
        raw = el["raw"]
        ev = evaluations.get(eid)
        subtype = {"source": raw.get("kind"), "reference": None, "data": raw.get("role", "indicator"),
                   "derivation": raw.get("op"), "claim": raw.get("type", "unknown")}[el["kind"]]
        item = {"id": eid, "kind": el["kind"], "subtype": subtype if isinstance(subtype, str) else None,
                "path": el["path"], "depends_on": list(el["depends_on"]),
                "used_by": sorted(set(used.get(eid, [])), key=lambda x: (KINDS.index(elements[x]["kind"]), elements[x]["index"])),
                "traceability_status": status[eid], "status_reasons": sorted(reasons[eid]),
                "calculation_status": ev["calculation_status"] if ev else "NOT_APPLICABLE",
                "upstream_count": upstream[eid]}
        if el["kind"] == "claim":
            item["review_status"] = raw.get("review_status", "pending") if isinstance(raw.get("review_status", "pending"), str) else None
        out_elements.append(item)
    by_status = {s: sorted([i["id"] for i in out_elements if i["traceability_status"] == s]) for s in STATES}
    counts_kind = {k: {s: sum(1 for i in out_elements if i["kind"] == k and i["traceability_status"] == s) for s in STATES}
                   for k in KINDS}
    calc_counts = {c: sum(1 for i in out_elements if i["calculation_status"] == c) for c in CALC_STATES}
    actions = [{"code": f["code"], "element_id": f["element_id"], "path": f["path"], "action": CATALOG[f["code"]][3]}
               for f in findings if f["action_required"]]
    return {
        "elements": out_elements,
        "relations": [{"from": e["from"], "to": e["to"], "type": e["type"], "position": e["position"]} for e in edges],
        "derivations": [dict(id=eid, **evaluations[eid]) for eid in order if eid in evaluations],
        "findings": findings,
        "traceability": {"by_status": by_status, "counts_by_kind": counts_kind},
        "pending_actions": actions,
        "_calc_counts": calc_counts,
        **({"result_links": links} if links is not None else {}),
    }


# ====================================================================================================
# API pública
# ====================================================================================================
def _conventions():
    """Convenciones aplicadas por el motor (se informan en cada resultado)."""
    ops = {}
    for op in sorted(OPERAND_ROLES):
        roles = OPERAND_ROLES[op]
        ops[op] = {"ordered": roles is not None, "roles": list(roles) if roles else []}
    return {"operand_order": {"source": "FUNC-03; no definido por el contrato report-input v0.1; no se infiere de etiquetas, "
                                        "períodos ni ejemplos: se usa la posición en `inputs`",
                              "operations": ops},
            "rounding": {"mode": "ROUND_HALF_UP", "internal_significant_digits": CALC_PREC,
                         "computed_decimals_shown": OUT_PLACES, "max_declared_decimals": MAX_PLACES,
                         "note": "`computed` es el cálculo redondeado a `computed_decimals_shown` decimales solo si "
                                 "`precision.computed_exact` es false; el redondeo de comparación usa los decimales declarados"}}


def _wrap(validation, core):
    """Resultado final: resumen + secciones del libro + eco de la validación (sin alterar su significado)."""
    readiness = validation["delivery_readiness"]
    structure = validation["structure"]
    base = {
        "engine": {"name": ENGINE_NAME, "version": ENGINE_VERSION},
        "contract": dict(validation["contract"]),
        "status": "ok" if structure["valid"] else "input_invalid",
        "conventions": _conventions(),
        "input_validation": {
            "validator": dict(validation["validator"]),
            "structure": dict(structure),
            "delivery_readiness": {"state": readiness["state"], "approved": False,
                                   "blocking_codes": list(readiness["blocking_codes"])},
            "note": "El libro no aprueba informes ni altera la preparación para entrega calculada por el validador.",
        },
    }
    if not structure["valid"]:
        errors = [f for f in validation["findings"] if f["severity"] == "ERROR"]
        base["input_validation"]["errors_shown"] = errors[:100]
        base["input_validation"]["errors_truncated"] = len(errors) > 100
        f = _finding("EVL-INPUT-INVALID", "$")
        base.update({"summary": None, "elements": [], "relations": [], "derivations": [], "findings": [f],
                     "traceability": None, "pending_actions": [
                         {"code": f["code"], "element_id": None, "path": "$", "action": CATALOG[f["code"]][3]}]})
        return base
    findings = core["findings"]
    elems = core["elements"]
    summary = {
        "elements": {k: sum(1 for e in elems if e["kind"] == k) for k in KINDS},
        "by_traceability_status": {st: len(core["traceability"]["by_status"][st]) for st in STATES},
        "by_calculation_status": dict(core["_calc_counts"]),
        "evidence_verification": {
            "performed": False, "verified_elements": 0,
            "note": "No existe ningún mecanismo implementado para verificar fuentes, datos ni afirmaciones; "
                    "el recálculo de una derivación solo comprueba su aritmética."},
        "findings": {sv: sum(1 for f in findings if f["severity"] == sv) for sv in ("ERROR", "WARNING", "INFO")},
        "pending_actions": len(core["pending_actions"]),
        "all_claims_traceable": all(e["traceability_status"] == TRACEABLE for e in elems if e["kind"] == "claim"),
    }
    base.update({"summary": summary, "elements": elems, "relations": core["relations"], "derivations": core["derivations"],
                 "findings": findings, "traceability": core["traceability"], "pending_actions": core["pending_actions"]})
    if "result_links" in core:
        base["result_links"] = core["result_links"]
    return base


def build_ledger(doc):
    """Valida con FUNC-02 y, si la entrada es válida, construye el libro. Nunca lanza por el contenido de `doc`."""
    validation = vi.validate_document(doc)
    core = analyze(doc) if validation["structure"]["valid"] else None
    return _wrap(validation, core)


def build_ledger_bytes(raw):
    """Igual que `build_ledger` partiendo de bytes JSON UTF-8 (usa el cargador estricto de FUNC-02)."""
    validation = vi.validate_bytes(raw)
    core = None
    if validation["structure"]["valid"]:
        core = analyze(json.loads(raw.decode("utf-8-sig")))
    return _wrap(validation, core)


# ====================================================================================================
# Presentación y CLI
# ====================================================================================================
def render_text(result):
    lines = ["Libro de evidencia (%s %s) sobre %s v%s" % (result["engine"]["name"], result["engine"]["version"],
                                                          result["contract"]["name"], result["contract"]["version"])]
    iv = result["input_validation"]
    lines.append("Entrada: %s — preparación para entrega según FUNC-02: %s (aprobado: no)" % (
        "VÁLIDA" if iv["structure"]["valid"] else "INVÁLIDA", iv["delivery_readiness"]["state"]))
    if result["status"] != "ok":
        for f in iv["errors_shown"]:
            lines.append("  [%s] %s  %s" % (f["severity"], f["code"], f["path"]))
        lines.append("No se construyó el libro ni se calculó nada.")
        return "\n".join(lines) + "\n"
    s = result["summary"]
    lines.append("Elementos: " + ", ".join("%s=%d" % (k, v) for k, v in s["elements"].items()))
    lines.append("Trazabilidad: " + ", ".join("%s=%d" % (k, v) for k, v in s["by_traceability_status"].items() if v))
    lines.append("Cálculo: " + (", ".join("%s=%d" % (k, v) for k, v in s["by_calculation_status"].items()
                                          if v and k != "NOT_APPLICABLE") or "sin derivaciones"))
    lines.append("Verificación de evidencia: no realizada (el recálculo no la sustituye).")
    lines.append("")
    lines.append("Elementos (trazabilidad / cálculo):")
    for e in result["elements"]:
        lines.append("  %-12s %-10s %-12s %-15s %s" % (e["id"], e["kind"], e["traceability_status"],
                                                      e["calculation_status"], ",".join(e["status_reasons"])))
    lines.append("")
    lines.append("Hallazgos:")
    for f in result["findings"]:
        lines.append("  [%s] %s  %s%s" % (f["severity"], f["code"], f["path"], "  [requiere acción]" if f["action_required"] else ""))
        lines.append("      " + f["message"])
    return "\n".join(lines) + "\n"


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _UsageError(message)


def _build_parser():
    p = _Parser(prog="evidence_ledger.py", description="Libro de evidencia de report-input v0.1 (solo lectura).")
    p.add_argument("file", nargs="?", help="Archivo JSON de entrada, o «-» para la entrada estándar.")
    p.add_argument("--format", choices=("json", "text"), default="json", help="Formato de salida (por defecto json).")
    p.add_argument("--strict", action="store_true",
                   help="Devuelve 1 si la entrada es válida pero hay advertencias o acciones pendientes.")
    return p


def _run(argv, stdin, stdout, stderr):
    try:
        args = _build_parser().parse_args(argv)
    except _UsageError as exc:
        _emit(stderr, "Error de uso: %s\n" % _safe(str(exc), 200))
        return EXIT_IO
    except SystemExit as exc:
        return int(exc.code or 0)
    if args.file is None:
        _emit(stderr, "Error de uso: indique un archivo JSON o «-».\n")
        return EXIT_IO
    try:
        if args.file == "-":
            raw = stdin.buffer.read(vi.MAX_BYTES + 1)
        else:
            if not os.path.isfile(args.file):
                _emit(stderr, "No se puede leer: la ruta no es un archivo.\n")
                return EXIT_IO
            with open(args.file, "rb") as fh:
                raw = fh.read(vi.MAX_BYTES + 1)
    except OSError:
        _emit(stderr, "No se puede leer el archivo indicado.\n")
        return EXIT_IO
    result = build_ledger_bytes(raw)
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n" if args.format == "json" else render_text(result)
    _emit(stdout, text)
    if result["status"] != "ok":
        return EXIT_INVALID
    if args.strict and (result["summary"]["findings"]["WARNING"] or result["pending_actions"]
                        or result["input_validation"]["structure"]["warnings"]
                        or result["input_validation"]["delivery_readiness"]["blocking_codes"]):
        return EXIT_STRICT
    return EXIT_OK


def main(argv=None, stdin=None, stdout=None, stderr=None):
    """CLI. Una excepción inesperada es un defecto: código 4, sin traza ni datos de entrada."""
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    stderr = stderr if stderr is not None else sys.stderr
    try:
        return _run(argv, stdin, stdout, stderr)
    except Exception:  # noqa: BLE001 - frontera deliberada de la CLI
        try:
            _emit(stderr, "Error interno del libro de evidencia (código 4). No se muestran trazas ni datos de entrada.\n")
        except Exception:  # noqa: BLE001
            pass
        return EXIT_INTERNAL


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        sys.stderr.reconfigure(encoding="utf-8", newline="\n")
    except (AttributeError, ValueError):
        pass
    sys.exit(main())
