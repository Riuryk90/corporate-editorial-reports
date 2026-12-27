# -*- coding: utf-8 -*-
"""Motor de composición editorial (FUNC-04). [PROPUESTO] — preliminar.

Transforma un documento `report-input` v0.1 ya validado (FUNC-02) y su libro de evidencia (FUNC-03) en una
representación semántica determinista de un informe: secciones, bloques, indicadores, propuestas de
visualización, limitaciones y estado de preparación. No contiene HTML, CSS, LaTeX ni instrucciones de ningún
renderizador.

Reparto de responsabilidades:
  * El agente (capa A, no implementada aquí) interpreta el propósito, redacta afirmaciones, propone la
    narrativa y decide qué significa una variación. Se lo comunica al motor mediante el propio documento
    (`claims`, `suggested_sections`) y un archivo opcional de directivas (nivel de síntesis, densidad,
    polaridad de los indicadores).
  * El motor (capa B, este módulo) organiza, valida referencias, aplica reglas comprobables y construye el
    resultado. No redacta interpretaciones ni recomendaciones, no verifica evidencia y no aprueba informes.

Garantías de diseño: solo biblioteca estándar; sin red; no abre localizadores; no escribe archivos ni modifica
la entrada; salida determinista (sin fechas ni aleatoriedad); cifras como cadenas decimales (nunca `float`).
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation

sys.dont_write_bytecode = True
_HERE = os.path.dirname(os.path.abspath(__file__))


def _sibling(name):
    """Importa un componente hermano (FUNC-02 / FUNC-03) aunque `-I` no añada la carpeta del script."""
    try:
        return importlib.import_module(name)
    except ImportError:
        spec = importlib.util.spec_from_file_location(name, os.path.join(_HERE, name + ".py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod


vi = _sibling("validate_input")   # contrato y validador (FUNC-02): se importan tal cual
el = _sibling("evidence_ledger")  # libro de evidencia (FUNC-03): se importa tal cual

ENGINE_NAME = "editorial-composer"
ENGINE_VERSION = "0.1.0"
MODEL = {"name": "report-semantic", "version": "0.1"}
EXIT_OK, EXIT_STRICT, EXIT_INVALID, EXIT_IO, EXIT_INTERNAL = vi.EXIT_OK, vi.EXIT_STRICT, vi.EXIT_INVALID, vi.EXIT_IO, vi.EXIT_INTERNAL

TRACEABLE, INSUFFICIENT, CONFLICTING, PENDING = "TRACEABLE", "INSUFFICIENT", "CONFLICTING", "PENDING"
SEVERITY_ORDER = el.SEVERITY_ORDER

# --- Vocabularios del modelo semántico -------------------------------------------------------------
LEVELS = ("executive", "balanced", "detailed")                   # nivel de síntesis
LEVEL_RANK = {name: i for i, name in enumerate(LEVELS)}
DENSITIES = ("low", "balanced", "high")                           # intención de densidad (no es un tamaño)
DENSITY_OF_CONTRACT = {"airy": "low", "balanced": "balanced", "compact": "high"}
POLARITIES = ("higher_is_better", "lower_is_better", "neutral")   # aportada por el agente; nunca deducida
DIRECTIONS = ("increase", "decrease", "unchanged", "unknown")     # dirección matemática
MEANINGS = ("favorable", "unfavorable", "neutral", "unknown")     # significado contextual
BLOCK_TYPES = ("heading", "paragraph", "bullet_list", "metric", "metric_group", "table", "chart_spec", "finding",
               "recommendation", "callout", "note", "methodology", "source_reference")
PRIORITIES = ("essential", "important", "supporting")
LEVEL_OF_PRIORITY = {"essential": "executive", "important": "balanced", "supporting": "detailed"}
CHANGE_OPS = ("delta", "delta_pp", "pct_change")
EXEC_ROLES = ("executive_summary", "recommendations")             # secciones cuyo contenido es esencial
DIRECTIVE_KEYS = ("directives_version", "synthesis_level", "density", "indicator_polarity")
MAX_POLARITY_ENTRIES = 1000

# Criterios EXPLÍCITOS del contrato para proponer el nivel de síntesis (heurística preliminar [PROPUESTO])
PAGE_EXECUTIVE_MAX, PAGE_BALANCED_MAX = 4, 15
WORD_EXECUTIVE_MAX, WORD_BALANCED_MAX = 1200, 6000
# Reglas de visualización
CHART_MAX_VERTICAL_CATEGORIES = 5     # más categorías → barras horizontales
CHART_LONG_LABEL = 24                 # etiquetas más largas → barras horizontales
TABLE_BRIEF_MAX_ROWS = 8              # hasta este número de filas una tabla es «breve»
PERCENT_UNIT = "%"                    # unidad que se trata como composición porcentual del total
AXES_POLICIES = ("bar_zero_baseline", "stacked_zero_baseline", "line_zero_or_adjusted", "proportional_no_axes")
COMPOSITION_BASES = ("absolute", "percentage_of_total")
# Reglas de selección de tablas (la regla aplicada consta en `content.selection.rule`)
TABLE_RULES = {
    "TBL-BRIEF-ESSENTIAL": "Tabla breve en una sección de resumen o de recomendaciones: esencial (aparece desde «executive»).",
    "TBL-BRIEF": "Tabla breve de valores: importante (aparece desde «balanced»).",
    "TBL-LARGE": "Tabla extensa: de apoyo (aparece desde «detailed»); no se recortan filas.",
}
BENIGN_FIGURE_NOTES = ("CHT-NO-RELATION", "CHT-FEW-POINTS")  # la alternativa (cifras o tabla) ya está en la sección
PERIOD_RE = re.compile(r"^\d{4}(?:-(?:Q[1-4]|\d{2}))?$")

# Condición para recuperar lo omitido (por código de omisión)
RECOVERY = {
    "SYN-LEVEL": "Componer con un nivel de síntesis «{level}» o superior.",
    "SYN-REPEAT": "Componer con un nivel de síntesis «{level}» o superior.",
    "SYN-EMPTY-SECTION": "Componer con un nivel de síntesis «{level}» o superior.",
    "CLAIM-REJECTED": "Cambiar la revisión humana de la afirmación (review_status distinto de «rejected»).",
    "CLAIM-NO-TEXT": "Aportar el texto de la afirmación.",
    "NOT-PLACED": "Incluir la afirmación en una sección sugerida (suggested_sections).",
    "NOT-AN-INDICATOR": "Declarar el dato con role «indicator» si debe presentarse como cifra.",
    "NOT-NUMERIC": "Aportar un valor numérico si el dato debe presentarse como cifra.",
}

ROLE_TITLES = {"cover": "Portada", "executive_summary": "Resumen ejecutivo", "context": "Contexto", "findings": "Resultados",
               "analysis": "Análisis", "implications": "Implicaciones", "recommendations": "Recomendaciones",
               "methodology": "Metodología y limitaciones", "sources_annexes": "Fuentes y anexos", "annex": "Anexo",
               "other": "Sección"}
AUTO_TITLES = {"findings": "Hallazgos", "analysis": "Análisis", "recommendations": "Recomendaciones",
               "methodology": "Metodología y limitaciones", "sources_annexes": "Fuentes"}

# --- Catálogo de hallazgos de composición: código → (severidad, requiere acción, mensaje, acción) -----------------
CATALOG = {
    "CMP-INPUT-INVALID": ("ERROR", True, "La entrada no es válida según FUNC-02: no se compuso ningún informe.",
                          "Corregir los errores del validador y repetir."),
    "CMP-DIRECTIVES-INVALID": ("ERROR", True, "Las directivas no son válidas ({why}): no se compuso ningún informe.",
                               "Corregir el archivo de directivas."),
    "CMP-DIRECTIVE-UNKNOWN-KEY": ("WARNING", False, "La directiva «{key}» no se reconoce y se ignoró.", ""),
    "CMP-DIRECTIVE-UNRESOLVED": ("WARNING", True, "La polaridad se declaró para «{id}», que no es un dato ni una derivación del informe: se ignoró.",
                                 "Corregir el identificador de la directiva."),
    "CMP-SYNTHESIS-DIRECTIVE": ("INFO", False, "Nivel de síntesis «{level}» solicitado por directiva; no consta aprobación del propietario.", ""),
    "CMP-SYNTHESIS-PROPOSED": ("INFO", False, "Nivel de síntesis «{level}» propuesto a partir de criterios explícitos del contrato; pendiente de confirmación.", ""),
    "CMP-SYNTHESIS-DEFAULT": ("INFO", False, "Sin criterios explícitos: se usa el nivel «balanced» de forma provisional; pendiente de confirmación.", ""),
    "CMP-DENSITY-DEFAULT": ("INFO", False, "Sin preferencia de densidad: se usa «balanced» por defecto.", ""),
    "CMP-PRESENTED-AS-HYPOTHESIS": ("WARNING", False, "La afirmación «{id}» tiene respaldo insuficiente: se presenta como hipótesis, no como hecho comprobado.", ""),
    "CMP-PRESENTED-AS-CONFLICT": ("WARNING", False, "La afirmación «{id}» tiene evidencia contradictoria: se presenta como controvertida.", ""),
    "CMP-FIGURE-UNCONFIRMED": ("WARNING", False, "La cifra de «{id}» no está confirmada ({status}): no se presenta como valor.", ""),
    "CMP-CLAIM-REJECTED": ("INFO", False, "La afirmación «{id}» consta como rechazada: se omitió del informe y se conserva en las omisiones.", ""),
    "CMP-CLAIM-NO-TEXT": ("WARNING", True, "La afirmación «{id}» no tiene texto presentable: se omitió.", "Aportar el texto o retirar la afirmación."),
    "CMP-CLAIM-NOT-PLACED": ("WARNING", True, "La afirmación «{id}» no consta en ninguna sección sugerida: no se incluyó.", "Asignarla a una sección."),
    "CMP-NO-CONTENT": ("WARNING", True, "El documento no contiene afirmaciones ni indicadores que componer.", "Aportar afirmaciones o datos."),
    "CMP-NO-EXECUTIVE-SUMMARY": ("INFO", False, "No hay sección de resumen ejecutivo: el motor no la redacta; debe proponerla el agente.", ""),
    "CMP-DIRECTION-BELOW-PRECISION": ("INFO", False, "La variación de «{id}» es distinta de cero pero menor que la precisión declarada ({places} decimales).", ""),
    "CMP-LANGUAGE-TEMPLATES": ("INFO", False, "Los textos fijos del motor están solo en español; el idioma del informe es «{language}».", ""),
    "CMP-OMISSIONS": ("INFO", False, "Con el nivel de síntesis «{level}» quedaron fuera de la presentación {n} elemento(s) (ver `omissions`); pueden recuperarse con otro nivel.", ""),
    "CMP-NOT-VERIFIED": ("INFO", False, "El motor organiza la evidencia recibida; no verifica fuentes, datos ni afirmaciones.", ""),
}

# --- Limitaciones por bloque (prefijo LMT-): código → mensaje --------------------------------------------------
REPORT_LIMIT_CODES = ("LMT-ENGINE-ORGANIZES", "LMT-KNOWN-GAP")  # limitaciones del informe (no de un bloque)
LIMITS = {
    "LMT-NOT-VERIFIED": "Respaldo trazable, no verificado: ninguna fuente fue contrastada.",
    "LMT-REVIEW-PENDING": "Pendiente de revisión humana.",
    "LMT-INSUFFICIENT": "Respaldo insuficiente: no es un hecho comprobado.",
    "LMT-CONFLICT": "Evidencia contradictoria: la afirmación está en disputa.",
    "LMT-UNCLASSIFIED": "Tipo de afirmación sin clasificar: no se presenta como hecho.",
    "LMT-CALC-ROUNDED": "La cifra de «{id}» coincide solo tras redondear; el cálculo es {computed}.",
    "LMT-CALC-MISMATCH": "La cifra declarada de «{id}» ({declared}) no coincide con el cálculo ({computed}): no está confirmada.",
    "LMT-CALC-NOT-CALCULABLE": "La cifra de «{id}» no pudo recalcularse: no está confirmada.",
    "LMT-CALC-NOT-RECALCULABLE": "La operación de «{id}» no es recalculable: se muestra la cifra declarada.",
    "LMT-CALC-NOT-COMPARED": "«{id}» no declara resultado: solo se muestra el cálculo.",
    "LMT-FIGURE-INSUFFICIENT": "Cifra con respaldo insuficiente.",
    "LMT-FIGURE-CONFLICT": "Cifra con evidencia contradictoria: no se presenta como valor.",
    "LMT-NATURE": "El valor es de naturaleza «{nature}», no un dato medido.",
    "LMT-SOURCE-REDISTRIBUTION": "La redistribución de esta fuente no está concedida ({permission}).",
    "LMT-SOURCE-EXCERPT": "La incorporación de fragmentos de esta fuente no está concedida ({permission}).",
}

# --- Advertencias de gráficos (prefijo CHT-) y motivos por los que no se propone un gráfico -------------------------
CHART_WARNINGS = {
    "CHT-MIXED-NATURE": "La serie mezcla valores de distinta naturaleza (medidos, estimados o previstos).",
    "CHT-EVIDENCE-INSUFFICIENT": "Algún punto tiene respaldo insuficiente.",
    "CHT-ORDER-UNKNOWN": "Los períodos no tienen un formato ordenable: se conserva el orden declarado.",
    "CHT-TOTAL-DECLARED": "El total es el resultado declarado de una derivación: consúltese su estado de cálculo.",
    "CHT-TOTAL-EXCLUDED": "Un dato declarado como la suma de otras categorías de la figura no se grafica con ellas.",
    "CHT-TOTAL-LINK-NOT-APPLIED": "Un dato declarado como suma no pudo separarse de la figura: no todos sus componentes están en ella.",
}
CHART_NOT_PROPOSED = {
    "CHT-NO-UNIT": "Datos sin unidad: no se puede comparar magnitudes en un gráfico.",
    "CHT-FEW-POINTS": "Serie de solo dos períodos: se recomienda una métrica comparativa o una tabla.",
    "CHT-DUPLICATE-PERIOD": "La serie repite un período: no es una serie ordenable.",
    "CHT-DUPLICATE-LABEL": "Hay etiquetas ausentes o repetidas en un mismo período: la comparación es ambigua.",
    "CHT-CONFLICTING-DATA": "Hay datos con evidencia contradictoria: un gráfico sería engañoso.",
    "CHT-TOTAL-INCONSISTENT": "El total declarado no coincide con la suma de sus partes: no se grafica la composición.",
    "CHT-NO-RELATION": "Los datos no comparten unidad y período, ni forman una serie ni una composición declarada: se muestran como cifras o tabla.",
    "CHT-PARTS-INCOMPATIBLE": "Las partes no son comparables (unidades distintas o valores negativos): no se representan como composición del total.",
    "CHT-PERCENT-NOT-WHOLE": "Las partes son porcentajes pero el total declarado no es 100: no son una composición del todo.",
    "CHT-TOTAL-ONLY": "Tras excluir el total declarado de sus componentes quedan menos de dos categorías: no se propone gráfico (los datos siguen en la tabla).",
}
# Advertencias de gráfico con mensaje propio de cada caso (CONTRACT-02 / AUD-006): llevan `data_ids` y se redactan sin códigos
CALC_WORDS = {"MISMATCH": "no coincide con el recálculo de sus componentes",
              "NOT_CALCULABLE": "no pudo recalcularse a partir de sus componentes",
              "NOT_COMPARED": "no declara un resultado con el que compararlo"}

CONTENT_TYPES = ("paragraph", "metric", "metric_group", "table", "chart_spec", "finding", "recommendation", "callout")
PURPOSES = {"heading": "structure", "paragraph": "state_unclassified", "bullet_list": "list_limitations", "metric": "quantify",
            "metric_group": "compare_indicators", "table": "exact_values", "chart_spec": "visualize", "finding": "state_finding",
            "recommendation": "propose_action", "callout": "warn_evidence", "note": "disclose_assumption",
            "methodology": "explain_method", "source_reference": "cite_source"}


def _text(value):
    return value if isinstance(value, str) and value.strip() else None


def _dedupe(items):
    seen, out = set(), []
    for x in items:
        if isinstance(x, str) and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _val(d):
    """Cifra decimal como cadena (hasta 40 decimales, sin ceros finales ni exponente cuando es posible)."""
    return el._fmt(d, el.MAX_PLACES)


def _shown(v):
    """Valor de un mensaje: enteros tal cual; el resto, acotado y sin caracteres de control."""
    return str(v) if isinstance(v, int) and not isinstance(v, bool) else el._safe(v, 80)


def _limit(code, **fmt):
    return {"code": code, "message": LIMITS[code].format(**{k: _shown(v) for k, v in fmt.items()})}


def _state_of(states):
    """Estado de trazabilidad conjunto: el peor problema, o TRACEABLE si no hay ninguno; None si no hay evidencia."""
    states = [s for s in states if s]
    if not states:
        return None
    return el._worst(set(states)) or TRACEABLE


def _later(level_a, level_b):
    return level_a if LEVEL_RANK[level_a] >= LEVEL_RANK[level_b] else level_b


# ====================================================================================================
# Directivas del agente (interfaz agente → motor)
# ====================================================================================================
def load_directives(raw):
    """bytes → (objeto, problemas). Cargador estricto: UTF-8, sin claves repetidas ni NaN/Infinity."""
    if len(raw) > vi.MAX_BYTES:
        return None, ["tamaño excedido"]
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, ["no es UTF-8"]
    dups = []

    def hook(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                dups.append(k)
            d[k] = v
        return d

    def bad_constant(name):
        raise ValueError(name)

    try:
        obj = json.loads(text, object_pairs_hook=hook, parse_constant=bad_constant)
    except (ValueError, RecursionError):
        return None, ["JSON mal formado"]
    return (None, ["clave repetida"]) if dups else (obj, [])


def normalize_directives(obj):
    """Objeto cualquiera → (directivas normalizadas | None, problemas, claves desconocidas). Nunca lanza."""
    if obj is None:
        return {}, [], []
    if not isinstance(obj, dict):
        return None, ["no es un objeto"], []
    problems, out = [], {}
    unknown = [k for k in obj if k not in DIRECTIVE_KEYS]
    if obj.get("directives_version", "0.1") != "0.1":
        problems.append("directives_version no soportada")
    if "synthesis_level" in obj:
        if isinstance(obj["synthesis_level"], str) and obj["synthesis_level"] in LEVELS:
            out["synthesis_level"] = obj["synthesis_level"]
        else:
            problems.append("synthesis_level inválido")
    if "density" in obj:
        if isinstance(obj["density"], str) and obj["density"] in DENSITIES:
            out["density"] = obj["density"]
        else:
            problems.append("density inválida")
    if "indicator_polarity" in obj:
        pol = obj["indicator_polarity"]
        if not isinstance(pol, dict):
            problems.append("indicator_polarity no es un objeto")
        elif len(pol) > MAX_POLARITY_ENTRIES:
            problems.append("indicator_polarity excede el límite")
        elif any(not isinstance(v, str) or v not in POLARITIES for v in pol.values()):
            problems.append("indicator_polarity con valores inválidos")
        else:
            out["indicator_polarity"] = dict(pol)
    return (None if problems else out), problems, unknown


def _meaning(direction, polarity, trace):
    """(significado contextual, base). Solo con polaridad aportada, dirección conocida y evidencia trazable."""
    if polarity is None:
        return "unknown", "none"
    if direction == "unknown" or trace != TRACEABLE:
        return "unknown", "withheld"
    if polarity == "neutral" or direction == "unchanged":
        return "neutral", "directive"
    good = (direction == "increase") == (polarity == "higher_is_better")
    return ("favorable" if good else "unfavorable"), "directive"


def _meaning_status(direction, polarity, trace):
    """D-04: cinco situaciones distintas, sin convertir la ausencia de polaridad en neutralidad.
    favorable | unfavorable | neutral_declared (neutralidad expresamente declarada) | polarity_not_declared |
    not_determined (polaridad declarada, pero dirección desconocida o cifra no trazable) | no_change (la variación es nula)."""
    if polarity is None:
        return "polarity_not_declared"
    if direction == "unknown" or trace != TRACEABLE:
        return "not_determined"
    if polarity == "neutral":
        return "neutral_declared"
    if direction == "unchanged":
        return "no_change"
    return "favorable" if (direction == "increase") == (polarity == "higher_is_better") else "unfavorable"


# ====================================================================================================
# Composición
# ====================================================================================================
class _Composition:
    def __init__(self, doc, ledger, directives, unknown_keys):
        self.doc, self.ledger, self.dir, self.unknown_keys = doc, ledger, directives, unknown_keys
        self.elements = {e["id"]: e for e in ledger["elements"]}
        self.evals = {d["id"]: d for d in ledger["derivations"]}

        def by_id(name):
            return {i["id"]: i for i in el._list(doc.get(name)) if isinstance(i, dict) and isinstance(i.get("id"), str)}

        self.claim_by_id, self.data_by_id, self.der_by_id = by_id("claims"), by_id("data"), by_id("derivations")
        self.src_by_id, self.ref_by_id = by_id("sources"), by_id("references")
        self.claim_order = [c["id"] for c in el._list(doc.get("claims")) if isinstance(c, dict) and c.get("id") in self.claim_by_id]
        self.cons = doc.get("constraints") if isinstance(doc.get("constraints"), dict) else {}
        self.report = doc.get("report") if isinstance(doc.get("report"), dict) else {}
        self.findings, self.omissions = [], []
        self.block_ids, self.repeat_blocks = set(), set()
        self.placed_claims, self.placed_metrics, self.consumed_data = {}, set(), set()
        self.claim_levels, self.claim_blocks = {}, {}
        self.not_proposed, self.chart_blocks = [], []
        self.rejected_logged = set()
        self.polarity = dict(directives.get("indicator_polarity", {}))
        # vínculos explícitos derivación → dato-resultado (report-input v0.2); vacío en documentos v0.1. Nunca se infieren.
        self.result_links = {l["data_id"]: l for l in ledger.get("result_links", [])}

    # ---- utilidades ------------------------------------------------------------------------------
    def add(self, code, element_id=None, **fmt):
        sev, action, msg, _ = CATALOG[code]
        e = self.elements.get(element_id)
        self.findings.append({"code": code, "severity": sev, "path": e["path"] if e else "$", "element_id": element_id,
                              "message": msg.format(**{k: _shown(v) for k, v in fmt.items()}),
                              "action_required": action, "origin": ENGINE_NAME})

    def omit(self, code, reason, element_ids, section_id=None, block_id=None, block_type=None, available_from=None, limitations=()):
        condition = RECOVERY.get(code, "")
        if available_from:
            condition = condition.format(level=available_from)
        self.omissions.append({"section_id": section_id, "block_id": block_id, "block_type": block_type, "reason_code": code,
                               "reason": reason, "element_ids": list(element_ids), "available_from": available_from,
                               "limitation_codes": _dedupe(m["code"] for m in limitations),
                               "recovery": {"condition": condition, "synthesis_level": available_from}})

    def trace(self, eid):
        e = self.elements.get(eid)
        return e["traceability_status"] if e else None

    def figure_sources(self, data_ids, total=None):
        """R2-3 (FUNC-04-R2): fuentes de una figura derivadas de sus datos (`data[].source_id`) y, si hay total,
        de las entradas de su derivación. Orden = el de `sources` del documento; sin duplicados; los datos sin fuente
        se listan aparte, nunca se omiten. Una fuente declarada no es una fuente verificada (`verification: not_performed`)."""
        ids = list(data_ids)
        ev = self.evals.get(total["derivation_id"]) if total else None
        if ev:
            ids += [i["id"] for i in ev["inputs"]]
        by_source, without = {}, []
        for did in _dedupe(ids):
            sid = self.data_by_id.get(did, {}).get("source_id")
            if isinstance(sid, str) and sid in self.src_by_id:
                by_source.setdefault(sid, []).append(did)
            else:
                without.append(did)
        return {"sources": [{"id": sid, "data_ids": by_source[sid], "traceability_status": self.trace(sid)}
                            for sid in self.src_by_id if sid in by_source],
                "data_without_source": without, "source_basis": "declared_not_verified"}

    def linked_totals(self, group):
        """AUD-006 (CONTRACT-02): separa, entre las categorías comparadas, los datos declarados (vínculo explícito
        `result_data_id`) como resultado de una suma. Devuelve (excluidos, no aplicados).
        Se excluye solo si TODOS los componentes de la suma están en la misma figura (misma unidad y período por construcción);
        la igualdad aritmética, el nombre («Total») o la proximidad no crean ni sustituyen el vínculo."""
        present = {r["id"] for r in group}
        excluded, unapplied = [], []
        for r in group:
            link = self.result_links.get(r["id"])
            if not link or link["op"] != "sum":
                continue
            parts = link["inputs"]
            if parts and r["id"] not in parts and all(p in present for p in parts):
                excluded.append((r, link))
            else:
                unapplied.append((r, link))
        return excluded, unapplied

    def total_warnings(self, group, excluded, unapplied):
        warns = []
        remaining = {r["id"] for r in group}
        for r, link in excluded:
            cs = CALC_WORDS.get(link["calculation_status"])
            whole = set(link["inputs"]) == remaining
            what = ("está declarado como su suma, y mostrarlo como una categoría más duplicaría el total" if whole else
                    "está declarado como la suma de %d de las categorías de esta figura (un total parcial o subtotal), "
                    "y mostrarlo junto a ellas contaría esos componentes dos veces" % len(link["inputs"]))
            msg = "«%s» no se grafica junto a sus componentes: %s. Se conserva en la tabla de datos." % (r["label"] or r["id"], what)
            if cs:
                msg += " El total declarado %s." % cs
            warns.append({"code": "CHT-TOTAL-EXCLUDED", "message": msg, "data_ids": [r["id"]] + list(link["inputs"])})
        for r, link in unapplied:
            warns.append({"code": "CHT-TOTAL-LINK-NOT-APPLIED",
                          "message": "«%s» está declarado como una suma, pero no todos sus componentes están en esta figura "
                                     "(pueden ser de otro período, unidad o sección): se mantiene en el gráfico y no se pudo "
                                     "comprobar que sea comparable con las demás categorías." % (r["label"] or r["id"]),
                          "data_ids": [r["id"]] + list(link["inputs"])})
        return warns

    # ---- perfil: síntesis y densidad ---------------------------------------------------------------
    def synthesis(self):
        if "synthesis_level" in self.dir:
            level = self.dir["synthesis_level"]
            self.add("CMP-SYNTHESIS-DIRECTIVE", level=level)
            return {"level": level, "source": "directive", "criteria": [], "confirmation": "requested_by_directive", "approved": False}
        criteria = []
        page, word = self.cons.get("page_limit"), self.cons.get("word_limit")
        if isinstance(page, int) and not isinstance(page, bool) and page > 0:
            criteria.append({"criterion": "page_limit", "value": page, "result": "executive" if page <= PAGE_EXECUTIVE_MAX
                             else "balanced" if page <= PAGE_BALANCED_MAX else "detailed"})
        if isinstance(word, int) and not isinstance(word, bool) and word > 0:
            criteria.append({"criterion": "word_limit", "value": word, "result": "executive" if word <= WORD_EXECUTIVE_MAX
                             else "balanced" if word <= WORD_BALANCED_MAX else "detailed"})
        if criteria:
            level = min((c["result"] for c in criteria), key=LEVEL_RANK.get)  # prevalece el criterio más restrictivo
            self.add("CMP-SYNTHESIS-PROPOSED", level=level)
            return {"level": level, "source": "contract_constraint", "criteria": criteria, "confirmation": "pending", "approved": False}
        self.add("CMP-SYNTHESIS-DEFAULT")
        return {"level": "balanced", "source": "default", "criteria": [], "confirmation": "pending", "approved": False}

    def density(self):
        contract = (self.doc.get("visual_preferences") or {}).get("density") if isinstance(self.doc.get("visual_preferences"), dict) else None
        if "density" in self.dir:
            return {"level": self.dir["density"], "source": "directive", "contract_value": contract if isinstance(contract, str) else None,
                    "intent_only": True, "approved": False}
        if isinstance(contract, str) and contract in DENSITY_OF_CONTRACT:
            return {"level": DENSITY_OF_CONTRACT[contract], "source": "contract", "contract_value": contract, "intent_only": True, "approved": False}
        self.add("CMP-DENSITY-DEFAULT")
        return {"level": "balanced", "source": "default", "contract_value": None, "intent_only": True, "approved": False}

    # ---- indicadores ---------------------------------------------------------------------------------
    def polarity_of(self, ids):
        values = {self.polarity.get(i) for i in ids}
        return next(iter(values)) if len(values) == 1 and None not in values else None

    def build_indicators(self):
        inds = {}
        for did, raw in self.data_by_id.items():
            d = el._to_decimal(raw.get("value"))
            e = self.elements.get(did)
            if raw.get("role", "indicator") != "indicator" or d is None or e is None:
                continue
            contested = e["traceability_status"] == CONFLICTING
            kind = raw.get("kind")
            inds[did] = {"id": did, "kind": "value", "label": _text(raw.get("label")), "period": _text(raw.get("period")),
                         "unit": el._unit(raw.get("unit")), "nature": kind if isinstance(kind, str) else None,
                         "value": None if contested else _val(d), "declared": _val(d),
                         "value_status": "contested" if contested else "declared", "calculation_status": "NOT_APPLICABLE",
                         "traceability_status": e["traceability_status"], "block_ids": [], "_dec": d}
            if did in self.result_links:
                inds[did]["result_of"] = self.result_links[did]["derivation_id"]
        for did in self.der_by_id:
            if did in self.evals and did in self.elements:
                inds[did] = self.derivation_indicator(did)
        return inds

    def derivation_indicator(self, did):
        ev, e = self.evals[did], self.elements[did]
        op, cs, trace = ev["op"], ev["calculation_status"], e["traceability_status"]
        declared, computed = ev["declared"], ev["computed"]
        if cs == "EXACT_MATCH":
            value, vs = declared, "arithmetic_exact"
        elif cs == "ROUNDED_MATCH":
            value, vs = declared, "arithmetic_rounded"
        elif cs == "NOT_COMPARED":
            value, vs = computed, "computed_only"
        elif cs == "MISMATCH":
            value, vs = None, "unconfirmed"
        elif ev["reason"] == "EVL-CALC-NOT-RECALCULABLE":
            value, vs = declared, "declared_not_recalculable"
        else:
            value, vs = None, "not_calculable"
        if trace == CONFLICTING and vs != "unconfirmed":
            value, vs = None, "contested"
        prec = ev["precision"]
        linked = self.data_by_id.get(ev.get("result_data_id"), {}) if ev.get("result_data_id") else {}
        rec = {"id": did, "kind": "change" if op in CHANGE_OPS else "aggregate", "op": op, "unit": ev["unit"],
               "value": value, "value_status": vs, "declared": declared, "computed": computed, "calculation_status": cs,
               "reason": ev["reason"],
               "precision": {"declared_decimals": prec["declared_decimals"], "computed_exact": prec["computed_exact"],
                             "computed_rounded_for_comparison": ev["computed_rounded_for_comparison"]},
               "traceability_status": trace, "block_ids": []}
        ins = ev["inputs"]
        if rec["kind"] == "change":
            rec["compares"] = {}
            for entry in ins:
                raw = self.data_by_id.get(entry["id"], {})
                rec["compares"][entry["role"] or "operand"] = {"id": entry["id"], "label": _text(raw.get("label")),
                                                               "period": _text(raw.get("period")), "value": entry["value"],
                                                               "unit": entry["unit"]}
            direction, note = "unknown", None
            if cs in ("EXACT_MATCH", "ROUNDED_MATCH", "NOT_COMPARED") and trace != CONFLICTING and computed is not None:
                try:
                    c = Decimal(computed)
                except InvalidOperation:
                    c = None
                if c is not None:
                    direction = "unchanged" if c.is_zero() else ("increase" if c > 0 else "decrease")
                    rounded = ev["computed_rounded_for_comparison"]
                    if cs == "ROUNDED_MATCH" and not c.is_zero() and rounded is not None and Decimal(rounded).is_zero():
                        note = "below_declared_precision"
                        self.add("CMP-DIRECTION-BELOW-PRECISION", did, id=did, places=prec["declared_decimals"])
            ids = [entry["id"] for entry in ins]
            pol = self.polarity.get(did) or self.polarity_of(ids)
            meaning, basis = _meaning(direction, pol, trace)
            rec.update({"math_direction": direction, "direction_note": note, "contextual_meaning": meaning,
                        "meaning_basis": basis, "polarity": pol, "polarity_status": pol or "not_declared",
                        "meaning_status": _meaning_status(direction, pol, trace)})
        else:
            rec["inputs"] = [entry["id"] for entry in ins]
        if ev.get("result_data_id"):
            rec["result_data_id"] = ev["result_data_id"]
            if _text(linked.get("label")):
                rec["label"] = _text(linked.get("label"))  # el resultado lleva el nombre del dato que lo declara
        if vs in ("unconfirmed", "contested", "not_calculable"):
            self.add("CMP-FIGURE-UNCONFIRMED", did, id=did, status=vs)
        return rec

    def indicator_limits(self, rec):
        lims, cs, trace = [], rec["calculation_status"], rec["traceability_status"]
        did = rec["id"]
        if cs == "ROUNDED_MATCH":
            lims.append(_limit("LMT-CALC-ROUNDED", id=did, computed=rec["computed"]))
        elif cs == "MISMATCH":
            lims.append(_limit("LMT-CALC-MISMATCH", id=did, declared=rec["declared"], computed=rec["computed"]))
        elif cs == "NOT_CALCULABLE":
            lims.append(_limit("LMT-CALC-NOT-RECALCULABLE" if rec.get("reason") == "EVL-CALC-NOT-RECALCULABLE"
                               else "LMT-CALC-NOT-CALCULABLE", id=did))
        elif cs == "NOT_COMPARED":
            lims.append(_limit("LMT-CALC-NOT-COMPARED", id=did))
        if trace == INSUFFICIENT:
            lims.append(_limit("LMT-FIGURE-INSUFFICIENT"))
        elif trace == CONFLICTING and cs != "MISMATCH":
            lims.append(_limit("LMT-FIGURE-CONFLICT"))
        if rec.get("nature") in ("estimated", "forecast", "derived"):
            lims.append(_limit("LMT-NATURE", nature=rec["nature"]))
        lims.append(_limit("LMT-NOT-VERIFIED"))
        return lims

    @staticmethod
    def public(rec):
        return {k: v for k, v in rec.items() if not k.startswith("_") and k != "block_ids"}

    # ---- bloques -------------------------------------------------------------------------------------
    def block(self, sec, btype, key, content, priority, evidence=(), limitations=(), appears_from=None, repeat=False):
        bid, n = "%s.%s.%s" % (sec["id"], btype, key), 1
        while bid in self.block_ids:
            n += 1
            bid = "%s.%s.%s~%d" % (sec["id"], btype, key, n)
        self.block_ids.add(bid)
        if repeat:
            self.repeat_blocks.add(bid)
        evidence = _dedupe(evidence)
        frm = _later(appears_from or LEVEL_OF_PRIORITY[priority], "balanced") if repeat else (appears_from or LEVEL_OF_PRIORITY[priority])
        return {"id": bid, "type": btype, "purpose": PURPOSES[btype], "priority": priority, "appears_from": frm,
                "content": content, "evidence": evidence, "evidence_state": _state_of(self.trace(i) for i in evidence),
                "limitations": list(limitations)}

    def assertion(self, ctype, review, trace):
        if review == "rejected":
            return "rejected"
        if trace == CONFLICTING:
            return "contested"
        if trace == INSUFFICIENT:
            return "hypothesis"
        if trace == PENDING:
            return "pending_review"
        return "unclassified" if ctype == "unknown" else "supported"

    def claim_block(self, sec, cid):
        raw, e = self.claim_by_id[cid], self.elements[cid]
        ctype = raw.get("type", "unknown") if isinstance(raw.get("type", "unknown"), str) else "unknown"
        review = raw.get("review_status", "pending")
        level = self.assertion(ctype, review, e["traceability_status"])
        self.claim_levels.setdefault(cid, level)
        text = _text(raw.get("text"))
        if level == "rejected":
            if cid not in self.rejected_logged:
                self.rejected_logged.add(cid)
                self.add("CMP-CLAIM-REJECTED", cid, id=cid)
            self.omit("CLAIM-REJECTED", "Afirmación rechazada en la revisión humana.", [cid], section_id=sec["id"])
            return None
        if text is None:
            self.add("CMP-CLAIM-NO-TEXT", cid, id=cid)
            self.omit("CLAIM-NO-TEXT", "Afirmación sin texto presentable.", [cid], section_id=sec["id"])
            return None
        lims = {"supported": ["LMT-NOT-VERIFIED"], "pending_review": ["LMT-REVIEW-PENDING", "LMT-NOT-VERIFIED"],
                "hypothesis": ["LMT-INSUFFICIENT"], "contested": ["LMT-CONFLICT"],
                "unclassified": ["LMT-UNCLASSIFIED", "LMT-NOT-VERIFIED"]}[level]
        limitations = [_limit(code) for code in lims]
        for did in _dedupe(raw.get("derivation_ids") if isinstance(raw.get("derivation_ids"), list) else []):
            rec = self.indicators.get(did)
            if rec and rec["calculation_status"] not in ("EXACT_MATCH", "NOT_APPLICABLE"):
                limitations.append(self.indicator_limits(rec)[0])
        base = {"claim_id": cid, "text": text, "claim_type": ctype, "assertion_level": level, "review_status": review}
        repeat = cid in self.placed_claims
        if level in ("hypothesis", "contested"):
            self.add("CMP-PRESENTED-AS-HYPOTHESIS" if level == "hypothesis" else "CMP-PRESENTED-AS-CONFLICT", cid, id=cid)
            btype, content = "callout", dict(base, kind="hypothesis" if level == "hypothesis" else "conflict",
                                            reasons=list(e["status_reasons"]))
        else:
            btype = {"fact": "finding", "inference": "finding", "interpretation": "finding", "recommendation": "recommendation"}.get(ctype, "paragraph")
            content = base
        blk = self.block(sec, btype, cid, content, "essential", evidence=[cid] + list(e["depends_on"]), limitations=limitations, repeat=repeat)
        self.placed_claims.setdefault(cid, blk["id"])
        self.claim_blocks.setdefault(cid, []).append(blk["id"])
        return blk

    def metric_blocks(self, sec, ids, essential):
        recs = [self.indicators[i] for i in ids]
        if not recs:
            return []
        prio = "essential" if essential else "important"
        evidence = [i for r in recs for i in ([r["id"]] + list(r.get("inputs") or [c["id"] for c in (r.get("compares") or {}).values()]))]
        lims, seen = [], set()
        for r in recs:
            for m in self.indicator_limits(r):
                if (m["code"], m["message"]) not in seen:
                    seen.add((m["code"], m["message"]))
                    lims.append(m)
        if len(recs) == 1:
            return [self.block(sec, "metric", recs[0]["id"], self.public(recs[0]), prio, evidence, lims)]
        return [self.block(sec, "metric_group", "g%d" % (1 + sum(1 for b in self.block_ids if b.startswith(sec["id"] + ".metric_group."))),
                           {"members": [self.public(r) for r in recs]}, prio, evidence, lims)]

    # ---- visualizaciones -------------------------------------------------------------------------------
    def table_content(self, recs):
        cols = [("label", "Indicador"), ("period", "Período"), ("value", "Valor"), ("unit", "Unidad"), ("nature", "Naturaleza")]
        rows = [{"data_id": r["id"], "label": r["label"], "period": r["period"], "value": r["value"], "unit": r["unit"],
                 "nature": r["nature"], "evidence_state": r["traceability_status"]} for r in recs]
        return {"columns": [{"key": k, "title": t} for k, t in cols], "rows": rows}

    def table_limitations(self, recs):
        lims, seen = [], set()
        for r in recs:
            for m in self.indicator_limits(r):
                if (m["code"], m["message"]) not in seen:
                    seen.add((m["code"], m["message"]))
                    lims.append(m)
        return lims

    def table_block(self, sec, eligible):
        """Tabla de valores (los íntegros del modelo; la presentación puede redondearlos) si los datos varían en más de una dimensión. La prioridad (y con ella el nivel de síntesis
        desde el que aparece) depende de la brevedad y de la relevancia de la sección; no hay ningún tipo de bloque prohibido."""
        if len(eligible) < 2:
            return None
        varying = [key for key in ("label", "period", "unit") if len({el._norm_label(r[key]) if r[key] else None for r in eligible}) > 1]
        if len(varying) < 2:
            return None
        if sum(1 for r in eligible if r["value"] is not None) < 2:
            self.not_proposed.append({"section_id": sec["id"], "code": "CHT-CONFLICTING-DATA", "message": CHART_NOT_PROPOSED["CHT-CONFLICTING-DATA"],
                                      "data_ids": [r["id"] for r in eligible]})
            return None
        brief = len(eligible) <= TABLE_BRIEF_MAX_ROWS
        exec_section = sec["role"] in EXEC_ROLES
        rule = "TBL-BRIEF-ESSENTIAL" if brief and exec_section else "TBL-BRIEF" if brief else "TBL-LARGE"
        priority = {"TBL-BRIEF-ESSENTIAL": "essential", "TBL-BRIEF": "important", "TBL-LARGE": "supporting"}[rule]
        content = self.table_content(eligible)
        content["selection"] = {"rule": rule, "rows": len(eligible), "columns": len(content["columns"]), "varying_dimensions": varying,
                                "comparable_units": len({r["unit"] for r in eligible}) == 1, "brief": brief, "section_role": sec["role"],
                                "rows_with_evidence_limits": [r["id"] for r in eligible if r["traceability_status"] in (INSUFFICIENT, CONFLICTING)]}
        return self.block(sec, "table", "values", content, priority, [r["id"] for r in eligible], self.table_limitations(eligible))

    def visuals(self, sec, eligible, cited_der):
        blocks = []

        def note(code, ids):
            entry = {"section_id": sec["id"], "code": code, "message": CHART_NOT_PROPOSED[code], "data_ids": list(ids)}
            if entry not in self.not_proposed:
                self.not_proposed.append(entry)

        def axes_of(ctype, recs):
            """Política semántica de ejes por tipo de gráfico. El compositor fija la política; el renderizador fija los límites visuales."""
            nums = [r["_dec"] for r in recs]
            if ctype == "bar":
                return "bar_zero_baseline", {"value_axis": {"scale": "linear", "baseline": "zero", "truncation": "not_allowed",
                                                            "includes_negative_values": any(n < 0 for n in nums)}}
            if ctype == "stacked_bar":
                return "stacked_zero_baseline", {"value_axis": {"scale": "linear", "baseline": "zero", "truncation": "not_allowed",
                                                                "includes_negative_values": False}}
            if ctype == "line":
                lo, hi = min(recs, key=lambda r: r["_dec"]), max(recs, key=lambda r: r["_dec"])
                return "line_zero_or_adjusted", {"value_axis": {
                    "scale": "linear", "baseline_policy": "zero_or_adjusted", "adjusted_range_must_be_identified": True,
                    "decided_by": "renderer", "zero_within_data_range": lo["_dec"] <= 0 <= hi["_dec"],
                    "data_range": {"min": lo["value"], "max": hi["value"]}}}
            return "proportional_no_axes", None

        def chart(key, goal, ctype, orient, recs, order_by, direction="unknown", total=None, warns=(), comp_basis=None, excluded=()):
            ids = [r["id"] for r in recs]
            policy, axes = axes_of(ctype, recs)
            pol = self.polarity_of(ids)
            meaning, basis = _meaning(direction, pol, _state_of(r["traceability_status"] for r in recs)) if goal == "trend" else ("unknown", "none")
            warns = list(warns)
            natures = {r["nature"] for r in recs if r["nature"]}
            if len(natures) > 1:
                warns.append("CHT-MIXED-NATURE")
            if any(r["traceability_status"] == INSUFFICIENT for r in recs):
                warns.append("CHT-EVIDENCE-INSUFFICIENT")
            content = {"communicative_goal": goal, "suggested_type": ctype, "orientation": orient, "data_ids": ids,
                       "unit": recs[0]["unit"], "axes_policy": policy, "axes": axes, "composition_basis": comp_basis,
                       "points": [{"data_id": r["id"], "label": r["label"], "period": r["period"], "value": r["value"],
                                   "nature": r["nature"]} for r in recs],
                       "order": order_by, "total": total, "math_direction": direction if goal == "trend" else None,
                       "contextual_meaning": meaning, "meaning_basis": basis,
                       **({"polarity_status": pol or "not_declared",
                           "meaning_status": _meaning_status(direction, pol, _state_of(r["traceability_status"] for r in recs))}
                          if goal == "trend" else {}),
                       "warnings": [dict(c) if isinstance(c, dict) else {"code": c, "message": CHART_WARNINGS[c]} for c in warns],
                       "tabular_alternative": self.table_content(recs)}
            excluded_ids = [r["id"] for r, _ in excluded]
            if excluded:  # el total sigue en la tabla de datos de la figura y en su trazabilidad; solo se retira del gráfico
                content["excluded_data"] = [{"data_id": r["id"], "derivation_id": link["derivation_id"],
                                             "reason": "declared_sum_of_plotted_categories",
                                             "calculation_status": link["calculation_status"]} for r, link in excluded]
                tab = self.table_content([r for r, _ in excluded])
                for row, (r, link) in zip(tab["rows"], excluded):
                    row["chart_role"] = "excluded_total"
                content["tabular_alternative"]["rows"].extend(tab["rows"])
            total_data = [total["data_id"]] if total and total.get("data_id") else []
            content.update(self.figure_sources(ids + excluded_ids + total_data, total))
            ev = ids + excluded_ids + total_data + ([total["derivation_id"]] if total else []) + [link["derivation_id"] for _, link in excluded]
            blk = self.block(sec, "chart_spec", key, content, "essential" if sec["role"] in EXEC_ROLES else "important", ev, [_limit("LMT-NOT-VERIFIED")])
            self.chart_blocks.append(blk["id"])
            blocks.append(blk)

        def usable(group, code_ids):
            if any(r["traceability_status"] == CONFLICTING for r in group):
                note("CHT-CONFLICTING-DATA", code_ids)
                return False
            return True

        no_unit = [r["id"] for r in eligible if not r["unit"]]
        pts = [r for r in eligible if r["unit"]]
        if no_unit:
            note("CHT-NO-UNIT", no_unit)
        composition_sets = []
        # 1) composición: derivaciones `sum` citadas, con total declarado consistente
        for did in cited_der:
            rec, ev = self.indicators.get(did), self.evals.get(did)
            if not rec or not ev or ev["op"] != "sum" or len(ev["inputs"]) < 2:
                continue
            parts = [self.indicators.get(i["id"]) for i in ev["inputs"]]
            if any(p is None or not p["unit"] for p in parts):
                continue
            ids_parts = [p["id"] for p in parts]
            if len({p["unit"] for p in parts}) != 1 or any(p["_dec"] < 0 for p in parts):
                note("CHT-PARTS-INCOMPATIBLE", ids_parts)
                continue
            if ev["calculation_status"] not in ("EXACT_MATCH", "ROUNDED_MATCH"):
                note("CHT-TOTAL-INCONSISTENT", [p["id"] for p in parts])
                continue
            if not usable(parts, [p["id"] for p in parts]):
                continue
            basis = "percentage_of_total" if parts[0]["unit"] == PERCENT_UNIT else "absolute"
            if basis == "percentage_of_total" and (rec["value"] is None or Decimal(rec["value"]) != 100):
                note("CHT-PERCENT-NOT-WHOLE", ids_parts)
                continue
            parts = sorted(parts, key=lambda p: (-p["_dec"], [i["id"] for i in ev["inputs"]].index(p["id"])))
            composition_sets.append({p["id"] for p in parts})
            chart("sum-" + did, "composition", "proportional" if len(parts) <= 5 else "stacked_bar", "horizontal", parts,
                  {"by": "value", "direction": "descending"},
                  total={"derivation_id": did, "value": rec["value"], "unit": rec["unit"], "calculation_status": rec["calculation_status"],
                         **({"data_id": rec["result_data_id"]} if rec.get("result_data_id") else {})},
                  warns=["CHT-TOTAL-DECLARED"], comp_basis=basis)
        # 2) evolución temporal: misma etiqueta y unidad en ≥3 períodos distintos
        series = {}
        for r in pts:
            if r["label"] and r["period"]:
                series.setdefault((el._norm_label(r["label"]), r["unit"]), []).append(r)
        for group in series.values():
            ids = [r["id"] for r in group]
            periods = [r["period"] for r in group]
            if len(group) < 2:
                continue
            if not usable(group, ids):
                continue
            if len(set(periods)) != len(periods):
                note("CHT-DUPLICATE-PERIOD", ids)
            elif len(group) == 2:
                note("CHT-FEW-POINTS", ids)
            else:
                sortable = all(PERIOD_RE.match(p) for p in periods) and len({len(p) for p in periods}) == 1
                group = sorted(group, key=lambda r: r["period"]) if sortable else group
                direction = "unknown"
                if sortable:
                    delta = group[-1]["_dec"] - group[0]["_dec"]
                    direction = "unchanged" if delta == 0 else ("increase" if delta > 0 else "decrease")
                chart("line-" + group[0]["id"], "trend", "line", "not_applicable", group,
                      {"by": "period", "direction": "ascending"} if sortable else {"by": "declared", "direction": "as_declared"},
                      direction=direction, warns=[] if sortable else ["CHT-ORDER-UNKNOWN"])
        # 3) comparación categórica: misma unidad y período, etiquetas distintas
        cats = {}
        for r in pts:
            if r["period"]:
                cats.setdefault((r["unit"], r["period"]), []).append(r)
        for group in cats.values():
            excluded, unapplied = self.linked_totals(group)
            if excluded:
                gone = {r["id"] for r, _ in excluded}
                group = [r for r in group if r["id"] not in gone]
            ids = [r["id"] for r in group]
            if excluded and len(group) < 2:
                note("CHT-TOTAL-ONLY", ids + [r["id"] for r, _ in excluded])
                continue
            if len(group) < 2 or {r["id"] for r in group} in composition_sets:
                continue
            labels = [el._norm_label(r["label"]) for r in group]
            if not usable(group, ids):
                continue
            if not all(labels) or len(set(labels)) != len(labels):
                note("CHT-DUPLICATE-LABEL", ids)
            else:
                group = sorted(group, key=lambda r: (-r["_dec"], el._norm_label(r["label"]), r["id"]))
                horizontal = len(group) > CHART_MAX_VERTICAL_CATEGORIES or any(len(r["label"]) > CHART_LONG_LABEL for r in group)
                chart("bar-" + group[0]["id"], "comparison", "bar", "horizontal" if horizontal else "vertical", group,
                      {"by": "value", "direction": "descending"}, warns=self.total_warnings(group, excluded, unapplied),
                      excluded=excluded)
        if len(eligible) >= 2 and not blocks and not no_unit and not any(n["section_id"] == sec["id"] for n in self.not_proposed):
            note("CHT-NO-RELATION", [r["id"] for r in eligible])
        # 4) tabla de valores cuando los datos varían en más de una dimensión
        table = self.table_block(sec, eligible)
        if table is not None:
            blocks.append(table)
        return blocks

    # ---- secciones -----------------------------------------------------------------------------------
    def taken_ids(self):
        taken = set()
        for name in ("sources", "data", "references", "derivations", "claims", "suggested_sections", "decisions"):
            taken.update(i["id"] for i in el._list(self.doc.get(name)) if isinstance(i, dict) and isinstance(i.get("id"), str))
        return taken

    def plan(self):
        declared = [s for s in el._list(self.doc.get("suggested_sections")) if isinstance(s, dict) and isinstance(s.get("id"), str)]
        taken, plan = self.taken_ids(), []

        def auto_id(role):
            sid, n = "SEC-AUTO-" + role, 1
            while sid in taken:
                n += 1
                sid = "SEC-AUTO-%s-%d" % (role, n)
            taken.add(sid)
            return sid

        if declared:
            for s in declared:
                role = s.get("role") if isinstance(s.get("role"), str) else "other"
                title = _text(s.get("title"))
                plan.append({"id": s["id"], "role": role, "title": title or ROLE_TITLES.get(role, ROLE_TITLES["other"]),
                             "title_source": "declared" if title else "role_default", "origin": "declared",
                             "claim_ids": _dedupe(s.get("claim_ids") if isinstance(s.get("claim_ids"), list) else []),
                             "data_ids": _dedupe(s.get("data_ids") if isinstance(s.get("data_ids"), list) else [])})
            placed = {c for p in plan for c in p["claim_ids"]}
            for cid in self.claim_order:
                if cid not in placed:
                    self.add("CMP-CLAIM-NOT-PLACED", cid, id=cid)
                    self.omit("NOT-PLACED", "La afirmación no consta en ninguna sección sugerida.", [cid])
        else:
            groups = [("findings", ("fact", "inference", "unknown")), ("analysis", ("interpretation",)), ("recommendations", ("recommendation",))]
            for role, types in groups:
                ids = [c for c in self.claim_order if (self.claim_by_id[c].get("type", "unknown") in types)]
                data = [d for d in self.indicators if self.indicators[d]["kind"] == "value"] if role == "findings" else []
                if ids or data:
                    plan.append({"id": auto_id(role), "role": role, "title": AUTO_TITLES[role], "title_source": "auto",
                                 "origin": "auto", "claim_ids": ids, "data_ids": data})
        for role in ("methodology", "sources_annexes"):
            if (role == "methodology" or self.src_by_id) and not any(p["role"] == role for p in plan):
                plan.append({"id": auto_id(role), "role": role, "title": AUTO_TITLES[role], "title_source": "auto",
                             "origin": "auto", "claim_ids": [], "data_ids": []})
        return plan

    def build_section(self, n, p):
        sec = {"id": p["id"], "role": p["role"], "title": p["title"], "title_source": p["title_source"],
               "origin": p["origin"], "order": n, "blocks": []}
        essential = p["role"] in EXEC_ROLES
        blocks = sec["blocks"]
        blocks.append(self.block(sec, "heading", "title", {"text": p["title"], "level": 1}, "essential"))
        metric_ids, cited_der = [], []
        for cid in p["claim_ids"]:
            blk = self.claim_block(sec, cid)
            if blk is None:
                continue
            blocks.append(blk)
            raw = self.claim_by_id[cid]
            for did in _dedupe(raw.get("derivation_ids") if isinstance(raw.get("derivation_ids"), list) else []):
                cited_der.append(did)
                if did in self.indicators and did not in self.placed_metrics:
                    self.placed_metrics.add(did)
                    metric_ids.append(did)
                    self.consumed_data.update(i["id"] for i in self.evals[did]["inputs"])
                    rid = self.evals[did].get("result_data_id")
                    if rid:  # el dato vinculado ES el resultado de esta derivación: no se repite como una cifra más
                        self.consumed_data.add(rid)
        eligible = []
        for did in p["data_ids"]:
            rec = self.indicators.get(did)
            if rec is None:
                raw = self.data_by_id.get(did, {})
                code = "NOT-AN-INDICATOR" if raw.get("role", "indicator") != "indicator" else "NOT-NUMERIC"
                self.omit(code, "El dato no es un indicador numérico: no se presenta como cifra.", [did], section_id=sec["id"])
                continue
            eligible.append(rec)
            if did not in self.consumed_data and did not in self.placed_metrics:
                self.placed_metrics.add(did)
                metric_ids.append(did)
        visuals = self.visuals(sec, eligible, _dedupe(cited_der))
        table = next((b for b in visuals if b["type"] == "table"), None)
        if table is not None:
            # Los valores de una tabla no se repiten como cifras sueltas si la tabla aparece al menos desde el mismo nivel
            metric_from = LEVEL_OF_PRIORITY["essential" if essential else "important"]
            if LEVEL_RANK[table["appears_from"]] <= LEVEL_RANK[metric_from]:
                covered = {row["data_id"] for row in table["content"]["rows"]}
                metric_ids = [m for m in metric_ids if not (m in covered and self.indicators[m]["kind"] == "value")]
        blocks.extend(self.metric_blocks(sec, metric_ids, essential))
        blocks.extend(visuals)
        note = self.figure_notes_block(sec)
        if note is not None:
            blocks.append(note)
        if p["role"] == "sources_annexes":
            blocks.extend(self.source_blocks(sec))
        return sec

    def figure_notes_block(self, sec):
        """SEM-09 (D-02): los motivos por los que no se propuso una figura son un bloque del modelo, con texto comprensible
        (`items`) y los códigos solo en `entries`, para que el modo auditoría los muestre y el modo lector no."""
        entries = [n for n in self.not_proposed if n["section_id"] == sec["id"]]
        if not entries:
            return None
        items, out = [], []
        for n in entries:
            labels = [self.indicators[i]["label"] or i if i in self.indicators else i for i in n["data_ids"]]
            shown = ", ".join(labels[:6]) + (" y %d más" % (len(labels) - 6) if len(labels) > 6 else "")
            items.append("%s Datos afectados: %s." % (n["message"], shown))
            out.append({"code": n["code"], "message": n["message"], "data_ids": list(n["data_ids"]), "labels": labels})
        priority = "supporting" if all(n["code"] in BENIGN_FIGURE_NOTES for n in entries) else "important"
        # Sin `evidence`: la nota no afirma nada sobre los datos (no hereda su estado); los ids afectados constan en `entries`.
        return self.block(sec, "note", "figures", {"kind": "figures_not_proposed", "items": items, "entries": out}, priority)

    # ---- bloques por rol -----------------------------------------------------------------------------
    def methodology_content(self):
        reader = {1: "El contenido recibido se valida antes de componer el informe y no se modifica.",
                  2: "La evidencia se organiza en un registro de trazabilidad: fuente, dato, derivación, afirmación."}
        steps = [
            "El contenido se valida con el contrato report-input v%s (FUNC-02) y no se modifica." % self.ledger["contract"]["version"],
            "La evidencia se organiza en un libro de trazabilidad (FUNC-03): fuente, dato, derivación, afirmación.",
            "Las derivaciones se recalculan con aritmética decimal y se comparan con el resultado declarado; el recálculo "
            "comprueba la aritmética, no la veracidad de las entradas.",
            "La composición ordena bloques con reglas deterministas; no redacta interpretaciones ni recomendaciones propias.",
            "El nivel de síntesis y la densidad son propuestas editoriales: no constan como aprobadas por el propietario.",
        ]
        return {"steps": [{"id": "M%02d" % (i + 1), "text": t, **({"reader_text": reader[i + 1]} if i + 1 in reader else {})}
                          for i, t in enumerate(steps)],
                "calculation_conventions": self.ledger["conventions"], "evidence_verification_performed": False}

    def methodology_blocks(self, sec):
        out = []
        content = self.methodology_content()
        if self.level == "detailed":
            content["calculations"] = [{"id": d["id"], "op": d["op"], "formula": d["formula"], "inputs": [dict(i) for i in d["inputs"]],
                                        "declared": d["declared"], "computed": d["computed"], "calculation_status": d["calculation_status"],
                                        "precision": dict(d["precision"])} for d in self.ledger["derivations"]]
        out.append(self.block(sec, "methodology", "method", content, "important", [d["id"] for d in self.ledger["derivations"]]))
        if self.limitations:
            out.append(self.block(sec, "bullet_list", "limitations",
                                  {"items": [{"id": l["id"], "text": l["message"], "element_ids": l["element_ids"]} for l in self.limitations]},
                                  "essential"))
        assumptions = [a for a in el._list(self.cons.get("assumptions")) if _text(a)]
        if assumptions:
            out.append(self.block(sec, "note", "assumptions", {"kind": "assumptions_unconfirmed", "items": assumptions}, "important",
                                  limitations=[_limit("LMT-NOT-VERIFIED")]))
        return out

    def source_blocks(self, sec):
        out = []
        refs_of = {}
        for rid, raw in self.ref_by_id.items():
            refs_of.setdefault(raw.get("source_id"), []).append(rid)
        for sid in self.src_by_id:
            rec = self.source_record(sid)
            content = dict(rec)
            if self.level == "detailed":
                content["references"] = [{"id": r, "note": _text(self.ref_by_id[r].get("note"))} for r in refs_of.get(sid, [])]
            lims = [_limit("LMT-SOURCE-REDISTRIBUTION", permission=rec["permissions"]["redistribution"])] if rec["permissions"]["redistribution"] != "granted" else []
            if rec["permissions"]["excerpt_inclusion"] != "granted":
                lims.append(_limit("LMT-SOURCE-EXCERPT", permission=rec["permissions"]["excerpt_inclusion"]))
            out.append(self.block(sec, "source_reference", sid, content, "important", [sid] + refs_of.get(sid, []), lims))
        return out

    def source_record(self, sid):
        raw = self.src_by_id[sid]
        prov = raw.get("provenance") if isinstance(raw.get("provenance"), dict) else {}
        perm = raw.get("permissions") if isinstance(raw.get("permissions"), dict) else {}
        return {"id": sid, "kind": raw.get("kind") if isinstance(raw.get("kind"), str) else None, "title": _text(raw.get("title")),
                "provenance": {k: _text(prov.get(k)) for k in ("publisher", "author", "origin")}, "date": _text(raw.get("date")),
                "permissions": {k: perm.get(k) if perm.get(k) in vi.ENUM_PERMISSION else "unknown"
                                for k in ("internal_analysis", "excerpt_inclusion", "redistribution")},
                "sensitivity": raw.get("sensitivity") if isinstance(raw.get("sensitivity"), str) else None,
                "locator_included": False, "traceability_status": self.trace(sid)}

    # ---- limitaciones del informe ------------------------------------------------------------------------
    def build_limitations(self):
        out = [{"id": "LIM-01", "code": "LMT-NOT-VERIFIED", "scope": "report", "message": LIMITS["LMT-NOT-VERIFIED"], "element_ids": []},
               {"id": "LIM-02", "code": "LMT-ENGINE-ORGANIZES", "scope": "report",
                "message": "El motor organiza el contenido recibido: no elabora interpretaciones ni recomendaciones propias.", "element_ids": []}]

        def add(code, message, ids):
            out.append({"id": "LIM-%02d" % (len(out) + 1), "code": code, "scope": "elements" if ids else "report",
                        "message": message, "element_ids": sorted(ids)})

        groups = {}
        for cid, level in self.claim_levels.items():
            groups.setdefault(level, []).append(cid)
        for level, code, msg in (("hypothesis", "LMT-INSUFFICIENT", "Hay afirmaciones con respaldo insuficiente: se presentan como hipótesis."),
                                 ("contested", "LMT-CONFLICT", "Hay afirmaciones con evidencia contradictoria: se presentan como controvertidas."),
                                 ("pending_review", "LMT-REVIEW-PENDING", "Hay afirmaciones pendientes de revisión humana.")):
            if groups.get(level):
                add(code, msg, groups[level])
        for status, msg in (("MISMATCH", "Hay cifras declaradas que no coinciden con su recálculo: no están confirmadas."),
                            ("ROUNDED_MATCH", "Hay cifras que coinciden con su recálculo solo tras redondear.")):
            ids = [d for d, r in self.indicators.items() if r["kind"] != "value" and r["calculation_status"] == status]
            if ids:
                add("LMT-CALC-MISMATCH" if status == "MISMATCH" else "LMT-CALC-ROUNDED", msg, ids)
        for gap in el._list(self.cons.get("known_gaps")):
            if _text(gap):
                add("LMT-KNOWN-GAP", gap, [])
        return out

    # ---- ejecución ------------------------------------------------------------------------------------------
    def run(self):
        synthesis, density = self.synthesis(), self.density()
        self.level = synthesis["level"]
        self.indicators = self.build_indicators()
        for key in self.polarity:
            if key not in self.data_by_id and key not in self.der_by_id:
                self.add("CMP-DIRECTIVE-UNRESOLVED", None, id=key)
        for key in self.unknown_keys:
            self.add("CMP-DIRECTIVE-UNKNOWN-KEY", None, key=key)
        plan = self.plan()
        sections_full = [self.build_section(n, p) for n, p in enumerate(plan, 1)]
        self.limitations = self.build_limitations()  # necesita los niveles de afirmación calculados al componer
        for sec in sections_full:
            if sec["role"] == "methodology":
                sec["blocks"].extend(self.methodology_blocks(sec))
        sections = self.filter_level(sections_full)
        language = self.doc.get("locale", {}).get("language") if isinstance(self.doc.get("locale"), dict) else None
        if not isinstance(language, str) or not language:
            language, lang_src = "es", "default"
        else:
            lang_src = "declared"
        if language.lower().split("-")[0] != "es":
            self.add("CMP-LANGUAGE-TEMPLATES", None, language=language)
        if not self.claim_by_id and not self.indicators:
            self.add("CMP-NO-CONTENT")
        if not any(s["role"] == "executive_summary" for s in sections_full):
            self.add("CMP-NO-EXECUTIVE-SUMMARY")
        self.add("CMP-NOT-VERIFIED")
        return self.assemble(synthesis, density, sections_full, sections, language, lang_src)

    def filter_level(self, sections_full):
        rank, out = LEVEL_RANK[self.level], []
        for sec in sections_full:
            kept = [b for b in sec["blocks"] if LEVEL_RANK[b["appears_from"]] <= rank]
            dropped = [b for b in sec["blocks"] if LEVEL_RANK[b["appears_from"]] > rank]
            for b in dropped:
                code = "SYN-REPEAT" if b["id"] in self.repeat_blocks else "SYN-LEVEL"
                reason = ("Contenido ya presentado en una sección anterior." if code == "SYN-REPEAT"
                          else "El nivel de síntesis «%s» no incluye bloques de prioridad «%s»." % (self.level, b["priority"]))
                self.omit(code, reason, b["evidence"], section_id=sec["id"], block_id=b["id"], block_type=b["type"], available_from=b["appears_from"],
                          limitations=b["limitations"])
            content_full = [b for b in sec["blocks"] if b["type"] != "heading"]
            if content_full and len(kept) <= 1:
                self.omit("SYN-EMPTY-SECTION", "La sección quedó sin contenido con este nivel de síntesis.", [], section_id=sec["id"],
                          block_id=sec["blocks"][0]["id"], block_type="heading",
                          available_from=min((b["appears_from"] for b in dropped), key=LEVEL_RANK.get))
                continue
            out.append(dict(sec, blocks=kept))
        for n, sec in enumerate(out, 1):
            sec["order"] = n
        return out

    def assemble(self, synthesis, density, sections_full, sections, language, lang_src):
        led = self.ledger
        shown_blocks = {b["id"]: b for s in sections for b in s["blocks"]}
        for b in shown_blocks.values():
            if b["type"] == "metric":
                self.indicators[b["content"]["id"]]["block_ids"].append(b["id"])
            if b["type"] == "metric_group":
                for m in b["content"]["members"]:
                    self.indicators[m["id"]]["block_ids"].append(b["id"])
            if b["type"] == "table":
                for row in b["content"]["rows"]:
                    self.indicators[row["data_id"]]["block_ids"].append(b["id"])
        omitted = len([o for o in self.omissions if o["reason_code"].startswith("SYN-")])
        if omitted:
            self.add("CMP-OMISSIONS", None, level=self.level, n=omitted)
        exec_sec = next((s for s in sections_full if s["role"] == "executive_summary"), None)
        claims_in = lambda types: [c for c in self.claim_order if self.claim_by_id[c].get("type", "unknown") in types]

        def conclusion(cid):
            raw, e = self.claim_by_id[cid], self.elements[cid]
            return {"claim_id": cid, "assertion_level": self.claim_levels.get(cid), "review_status": raw.get("review_status", "pending"),
                    "traceability_status": e["traceability_status"], "supports": list(raw.get("supports") if isinstance(raw.get("supports"), list) else []),
                    "block_ids": [b for b in self.claim_blocks.get(cid, []) if b in shown_blocks], "placed": cid in self.placed_claims}

        findings = self.findings + [dict(f, origin="evidence-ledger") for f in led["findings"]]
        findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["path"], f["code"], f["message"]))
        actions = [dict(a, origin="evidence-ledger") for a in led["pending_actions"]]
        actions += [{"code": f["code"], "element_id": f["element_id"], "path": f["path"], "action": CATALOG[f["code"]][3],
                     "origin": ENGINE_NAME} for f in self.findings if f["action_required"]]
        actions.sort(key=lambda a: (a["path"], a["code"], a["origin"]))
        report = self.report
        period = report.get("period") if isinstance(report.get("period"), dict) else {}
        result = {
            "engine": {"name": ENGINE_NAME, "version": ENGINE_VERSION}, "model": dict(MODEL), "contract": dict(led["contract"]),
            "status": "ok",
            "report": {"id": report.get("id"), "title": _text(report.get("title")), "organization": _text(report.get("organization")),
                       "language": language, "language_source": lang_src, "audience": _text(report.get("audience")),
                       "purpose": _text(report.get("purpose")),
                       "period": {k: _text(period.get(k)) for k in ("start", "end", "label")},
                       "scope": {"must_include": [t for t in el._list(self.cons.get("must_include")) if _text(t)],
                                 "must_avoid": [t for t in el._list(self.cons.get("must_avoid")) if _text(t)],
                                 "page_limit": self.cons.get("page_limit"), "word_limit": self.cons.get("word_limit")},
                       "confidentiality": report.get("confidentiality") if isinstance(report.get("confidentiality"), str) else None,
                       "synthetic": report.get("synthetic") is True},
            "editorial_profile": {"profile_id": "editorial-default",
                                  "style_profile_requested": _text((self.doc.get("visual_preferences") or {}).get("style_profile"))
                                  if isinstance(self.doc.get("visual_preferences"), dict) else None,
                                  "synthesis": synthesis, "density": density, "sector": "agnostic",
                                  "visual_identity": "not_materialized",
                                  "principles": ["own-identity", "balanced-density-by-default", "synthesis-proposed-not-imposed",
                                                 "interpretation-from-evidence", "direction-separate-from-meaning",
                                                 "visualization-by-data-nature", "visual-consistency", "sector-agnostic",
                                                 "transparent-limitations"]},
            "executive_summary": None if exec_sec is None else {"section_id": exec_sec["id"], "origin": "declared",
                                                                "claim_ids": [b["content"]["claim_id"] for b in exec_sec["blocks"] if "claim_id" in b["content"]],
                                                                "present_in_output": any(s["id"] == exec_sec["id"] for s in sections)},
            "sections": sections,
            "indicators": [{"id": r["id"], "kind": r["kind"], "op": r.get("op"), "unit": r["unit"], "value": r["value"],
                            "value_status": r["value_status"], "calculation_status": r["calculation_status"],
                            "traceability_status": r["traceability_status"], "math_direction": r.get("math_direction"),
                            "contextual_meaning": r.get("contextual_meaning"), "block_ids": r["block_ids"],
                            **{k: r[k] for k in ("result_of", "result_data_id") if k in r}}
                           for r in self.indicators.values()],
            "visualizations": {"proposed": [b for b in self.chart_blocks if b in shown_blocks], "not_proposed": self.not_proposed},
            "interpretations": [conclusion(c) for c in claims_in(("interpretation",))],
            "recommendations": [conclusion(c) for c in claims_in(("recommendation",))],
            "limitations": self.limitations,
            "methodology": self.methodology_content(),
            "sources": [self.source_record(s) for s in self.src_by_id],
            "evidence": {"ledger": {"engine": dict(led["engine"]), "status": led["status"],
                                    "by_traceability_status": dict(led["summary"]["by_traceability_status"]),
                                    "by_calculation_status": dict(led["summary"]["by_calculation_status"]),
                                    "evidence_verification": dict(led["summary"]["evidence_verification"])},
                         "elements": [{"id": e["id"], "kind": e["kind"], "traceability_status": e["traceability_status"],
                                       "calculation_status": e["calculation_status"]} for e in led["elements"]],
                         "conventions": led["conventions"]},
            "omissions": self.omissions, "findings": findings, "pending_actions": actions,
        }
        result["readiness"] = self.readiness(result, sections_full)
        result["agent_interface"] = self.agent_interface(result)
        return result

    def readiness(self, result, sections_full):
        led, rep = self.ledger, self.report
        structure = led["input_validation"]["structure"]
        by_t, by_c = led["summary"]["by_traceability_status"], led["summary"]["by_calculation_status"]
        trace = ("conflicting" if by_t[CONFLICTING] else "insufficient" if by_t[INSUFFICIENT]
                 else "pending_review" if by_t[PENDING] else "traceable_not_verified")
        incomplete = by_c["NOT_COMPARED"] + sum(1 for r in self.indicators.values()
                                                if r["calculation_status"] == "NOT_CALCULABLE" and r.get("reason") != "EVL-CALC-NOT-RECALCULABLE")
        derivations = sum(v for k, v in by_c.items() if k != "NOT_APPLICABLE")
        calc = ("none" if not derivations else "inconsistent" if by_c["MISMATCH"] else "incomplete" if incomplete
                else "consistent_with_rounding" if by_c["ROUNDED_MATCH"] else "consistent")
        has_content = any(b["type"] in CONTENT_TYPES for s in sections_full for b in s["blocks"])
        required = {"title": _text(rep.get("title")) is not None, "audience": _text(rep.get("audience")) is not None,
                    "purpose": _text(rep.get("purpose")) is not None,
                    "period": isinstance(rep.get("period"), dict) and bool(rep.get("period")),
                    "content": has_content, "sources": bool(self.src_by_id)}
        titles = {el._norm_label(s["title"]): s["id"] for s in sections_full}
        must = [{"text": t, "status": "MATCHED" if el._norm_label(t) in titles else "NOT_CHECKED",
                 "section_id": titles.get(el._norm_label(t))} for t in result["report"]["scope"]["must_include"]]
        checks = self.selfcheck(result, sections_full)
        pending_conf = ["synthesis_level"] if result["editorial_profile"]["synthesis"]["confirmation"] == "pending" else []
        decisions = [d["id"] for d in el._list(self.doc.get("decisions")) if isinstance(d, dict) and d.get("status", "pending") == "pending"
                     and isinstance(d.get("id"), str)]
        codes = sorted({a["code"] for a in result["pending_actions"]} | set(led["input_validation"]["delivery_readiness"]["blocking_codes"]))
        return {
            "input_validity": {"state": "valid" if structure["valid"] else "invalid", "errors": structure["errors"],
                               "warnings": structure["warnings"], "validator_delivery_state": led["input_validation"]["delivery_readiness"]["state"]},
            "traceability": {"state": trace, "by_status": dict(by_t), "evidence_verification_performed": False},
            "calculations": {"state": calc, "by_status": {k: v for k, v in by_c.items() if k != "NOT_APPLICABLE"}},
            "editorial_completeness": {"state": "complete" if all(required.values()) else "incomplete", "required": required,
                                       "missing": [k for k, v in required.items() if not v],
                                       "recommended": {"executive_summary": any(s["role"] == "executive_summary" for s in sections_full)},
                                       "constraints": {"page_limit": {"value": self.cons.get("page_limit"), "status": "NOT_EVALUABLE_BEFORE_RENDER"},
                                                       "word_limit": {"value": self.cons.get("word_limit"), "status": "NOT_EVALUABLE_BEFORE_RENDER"},
                                                       "must_include": must}},
            "render_readiness": {"state": "semantic_model_ready" if all(checks.values()) else "not_ready", "checks": checks,
                                 "renderers": {"html": "NOT_IMPLEMENTED", "pdf": "NOT_IMPLEMENTED"}},
            "delivery_readiness": {"state": "pending_actions" if codes else "pending_human_approval", "approved": False, "blocking_codes": codes},
            "human_approval": {"approved": False, "status": "pending", "pending_confirmations": pending_conf,
                               "pending_decisions": decisions,
                               "note": "El motor no aprueba informes: la aprobación es siempre humana."},
        }

    def selfcheck(self, result, sections_full):
        all_blocks = [b for s in sections_full for b in s["blocks"]]
        known = set(self.elements)
        claim_texts = {c: _text(self.claim_by_id[c].get("text")) for c in self.claim_by_id}
        return {
            "unique_section_ids": len({s["id"] for s in sections_full}) == len(sections_full),
            "unique_block_ids": len({b["id"] for b in all_blocks}) == len(all_blocks),
            "known_block_types": all(b["type"] in BLOCK_TYPES for b in all_blocks),
            "evidence_refs_resolve": all(i in known for b in all_blocks for i in b["evidence"]),
            "claim_text_is_input_text": all(b["content"]["text"] == claim_texts.get(b["content"]["claim_id"])
                                            for b in all_blocks if "claim_id" in b["content"]),
            "no_renderer_markup": not _has_markup_keys(result),
            "axes_policy_consistent": all(_axes_consistent(b) for b in all_blocks),
        }

    def agent_interface(self, result):
        change_ids = [r["id"] for r in self.indicators.values() if r["kind"] == "change" and r["polarity"] is None]
        pend = [c for c, lv in self.claim_levels.items() if lv == "pending_review"]
        gaps = [c for c, lv in self.claim_levels.items() if lv in ("hypothesis", "contested")]
        needed = []
        if change_ids:
            needed.append({"code": "POLARITY-MISSING", "ids": change_ids})
        if result["editorial_profile"]["synthesis"]["confirmation"] == "pending":
            needed.append({"code": "SYNTHESIS-CONFIRMATION", "ids": []})
        if result["executive_summary"] is None:
            needed.append({"code": "EXECUTIVE-SUMMARY-ABSENT", "ids": []})
        if pend:
            needed.append({"code": "REVIEW-PENDING", "ids": sorted(pend)})
        if gaps:
            needed.append({"code": "EVIDENCE-GAPS", "ids": sorted(gaps)})
        return {"directives": {"supported_version": "0.1", "keys": list(DIRECTIVE_KEYS[1:]),
                               "applied": {"synthesis_level": "synthesis_level" in self.dir, "density": "density" in self.dir,
                                           "indicator_polarity": len(self.polarity)}},
                "agent_inputs_needed": needed}


def _axes_consistent(block):
    """La política de ejes concuerda con el tipo de gráfico; los demás bloques no llevan propiedades de ejes."""
    c = block["content"]
    if block["type"] != "chart_spec":
        return "axes" not in c and "axes_policy" not in c and "baseline" not in c
    kind = c.get("suggested_type")
    if kind == "proportional":
        return c.get("axes_policy") == "proportional_no_axes" and c.get("axes") is None
    axes = c.get("axes")
    axis = axes.get("value_axis") if isinstance(axes, dict) else None
    if not isinstance(axis, dict):
        return False
    if kind in ("bar", "stacked_bar"):
        return (c.get("axes_policy") == ("bar_zero_baseline" if kind == "bar" else "stacked_zero_baseline")
                and axis.get("baseline") == "zero" and axis.get("truncation") == "not_allowed")
    if kind == "line":
        return (c.get("axes_policy") == "line_zero_or_adjusted" and axis.get("baseline_policy") == "zero_or_adjusted"
                and axis.get("adjusted_range_must_be_identified") is True)
    return False


def _has_markup_keys(node):
    """Comprueba que ninguna clave del resultado sea específica de un renderizador (html, css, latex, style…)."""
    banned = {"html", "css", "latex", "style", "font", "font_size", "class", "tag"}
    if isinstance(node, dict):
        return any(k in banned or _has_markup_keys(v) for k, v in node.items())
    if isinstance(node, list):
        return any(_has_markup_keys(v) for v in node)
    return False


# ====================================================================================================
# API pública
# ====================================================================================================
def _not_ok(status, base, findings_codes, why=None, problems=None, errors=None):
    """Resultado controlado cuando no se compone nada."""
    f = []
    for code in findings_codes:
        sev, action, msg, act = CATALOG[code]
        f.append({"code": code, "severity": sev, "path": "$", "element_id": None, "message": msg.format(why=el._safe(why or "", 120)),
                  "action_required": action, "origin": ENGINE_NAME})
    out = {"engine": {"name": ENGINE_NAME, "version": ENGINE_VERSION}, "model": dict(MODEL), "contract": base,
           "status": status, "report": None, "sections": [], "findings": f,
           "pending_actions": [{"code": x["code"], "element_id": None, "path": "$", "action": CATALOG[x["code"]][3], "origin": ENGINE_NAME} for x in f],
           "readiness": {"input_validity": {"state": "invalid" if status == "input_invalid" else "valid"},
                         "delivery_readiness": {"state": "not_evaluable", "approved": False, "blocking_codes": [x["code"] for x in f]},
                         "human_approval": {"approved": False, "status": "pending"}}}
    if errors is not None:
        out["input_validation"] = errors
    if problems is not None:
        out["directives_problems"] = problems
    return out


def _compose_from(ledger, doc, directives):
    norm, problems, unknown = normalize_directives(directives)
    if ledger["status"] != "ok":
        iv = ledger["input_validation"]
        return _not_ok("input_invalid", dict(ledger["contract"]), ["CMP-INPUT-INVALID"],
                       errors={"structure": dict(iv["structure"]), "errors_shown": iv.get("errors_shown", []),
                               "errors_truncated": iv.get("errors_truncated", False)})
    if norm is None:
        return _not_ok("directives_invalid", dict(ledger["contract"]), ["CMP-DIRECTIVES-INVALID"],
                       why="; ".join(problems[:5]), problems=[el._safe(p, 80) for p in problems[:20]])
    return _Composition(doc, ledger, norm, [el._safe(k, 40) for k in unknown[:20]]).run()


def compose(doc, directives=None):
    """Valida con FUNC-02, construye el libro (FUNC-03) y compone. Nunca lanza por el contenido de `doc`."""
    ledger = el.build_ledger(doc)
    return _compose_from(ledger, doc if ledger["status"] == "ok" else None, directives)


def compose_bytes(raw, directives_raw=None):
    """Igual que `compose` partiendo de bytes JSON UTF-8 (documento y, opcionalmente, directivas)."""
    directives, d_problems = (None, [])
    if directives_raw is not None:
        directives, d_problems = load_directives(directives_raw)
    ledger = el.build_ledger_bytes(raw)
    doc = json.loads(raw.decode("utf-8-sig")) if ledger["status"] == "ok" else None
    if d_problems:
        if ledger["status"] != "ok":
            return _compose_from(ledger, doc, None)
        return _not_ok("directives_invalid", dict(ledger["contract"]), ["CMP-DIRECTIVES-INVALID"], why="; ".join(d_problems),
                       problems=list(d_problems))
    return _compose_from(ledger, doc, directives)


# ====================================================================================================
# Presentación y CLI
# ====================================================================================================
def render_text(result):
    s = el._safe
    lines = ["Composición editorial (%s %s) — modelo %s v%s" % (result["engine"]["name"], result["engine"]["version"],
                                                              result["model"]["name"], result["model"]["version"])]
    lines.append("Estado: %s" % result["status"])
    if result["status"] != "ok":
        for f in result["findings"]:
            lines.append("  [%s] %s  %s" % (f["severity"], f["code"], s(f["message"], 200)))
        lines.append("No se compuso ningún informe.")
        return "\n".join(lines) + "\n"
    rep, prof, rd = result["report"], result["editorial_profile"], result["readiness"]
    lines.append("Informe: %s (%s)" % (s(rep["title"] or rep["id"], 80), s(rep["language"])))
    lines.append("Síntesis: %s [%s, confirmación %s]   Densidad: %s [%s]" % (
        prof["synthesis"]["level"], prof["synthesis"]["source"], prof["synthesis"]["confirmation"],
        prof["density"]["level"], prof["density"]["source"]))
    lines.append("Preparación: entrada=%s trazabilidad=%s cálculos=%s completitud=%s renderizado=%s entrega=%s (aprobado: no)" % (
        rd["input_validity"]["state"], rd["traceability"]["state"], rd["calculations"]["state"],
        rd["editorial_completeness"]["state"], rd["render_readiness"]["state"], rd["delivery_readiness"]["state"]))
    lines.append("")
    for sec in result["sections"]:
        lines.append("%d. %s  [%s · %s]" % (sec["order"], s(sec["title"], 80), sec["id"], sec["role"]))
        for b in sec["blocks"][1:]:
            c = b["content"]
            label = c.get("text") or c.get("claim_id") or c.get("id") or b["id"]
            lines.append("   - %-15s %-9s %s" % (b["type"], b["priority"], s(label, 70)))
    lines.append("")
    lines.append("Omisiones: %d   Hallazgos: %d   Acciones pendientes: %d" % (
        len(result["omissions"]), len(result["findings"]), len(result["pending_actions"])))
    for f in result["findings"]:
        if f["severity"] != "INFO":
            lines.append("  [%s] %s  %s" % (f["severity"], f["code"], s(f["message"], 160)))
    return "\n".join(lines) + "\n"


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _UsageError(message)


def _build_parser():
    p = _Parser(prog="editorial_composer.py", description="Composición editorial de report-input v0.1 (solo lectura).")
    p.add_argument("file", nargs="?", help="Archivo JSON de entrada, o «-» para la entrada estándar.")
    p.add_argument("--directives", metavar="ARCHIVO", help="Directivas del agente (JSON): nivel de síntesis, densidad, polaridad.")
    p.add_argument("--format", choices=("json", "text"), default="json", help="Formato de salida (por defecto json).")
    p.add_argument("--strict", action="store_true",
                   help="Devuelve 1 si la composición es posible pero hay advertencias o acciones pendientes.")
    return p


def _read(path, stdin):
    if path == "-":
        return stdin.buffer.read(vi.MAX_BYTES + 1)
    if not os.path.isfile(path):
        raise OSError("no es un archivo")
    with open(path, "rb") as fh:
        return fh.read(vi.MAX_BYTES + 1)


def _run(argv, stdin, stdout, stderr):
    try:
        args = _build_parser().parse_args(argv)
    except _UsageError as exc:
        el._emit(stderr, "Error de uso: %s\n" % el._safe(str(exc), 200))
        return EXIT_IO
    except SystemExit as exc:
        return int(exc.code or 0)
    if args.file is None or (args.file == "-" and args.directives == "-"):
        el._emit(stderr, "Error de uso: indique un archivo JSON o «-» (y no use «-» también para las directivas).\n")
        return EXIT_IO
    try:
        raw = _read(args.file, stdin)
        draw = _read(args.directives, stdin) if args.directives else None
    except OSError:
        el._emit(stderr, "No se puede leer un archivo indicado.\n")
        return EXIT_IO
    result = compose_bytes(raw, draw)
    el._emit(stdout, json.dumps(result, indent=2, ensure_ascii=False) + "\n" if args.format == "json" else render_text(result))
    if result["status"] != "ok":
        return EXIT_INVALID
    if args.strict and (result["pending_actions"] or any(f["severity"] == "WARNING" for f in result["findings"])
                        or result["readiness"]["input_validity"]["warnings"]):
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
            el._emit(stderr, "Error interno del motor de composición (código 4). No se muestran trazas ni datos de entrada.\n")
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
