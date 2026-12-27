# -*- coding: utf-8 -*-
"""Validador determinista del contrato `report-input` v0.1 (FUNC-02, preliminar).

Qué hace
    Inspecciona UN documento JSON recibido (archivo explícito o entrada estándar) y devuelve
    hallazgos con ``code``, ``severity``, ``path``, ``message`` y ``action_required``.
    Solo lee el JSON recibido: no abre localizadores de fuentes, no usa la red, no ejecuta
    nada del documento, no escribe archivos y no recalcula cifras (eso es FUNC-03).

Qué NO hace
    No decide si una afirmación es verdadera, si una fuente es fiable ni si el informe está
    aprobado. «Estructura válida» no equivale a «informe aprobado».

Uso
    python tools/validate_input.py ARCHIVO.json            # informe en texto
    python tools/validate_input.py --format json ARCHIVO.json
    python tools/validate_input.py -                        # lee de la entrada estándar
    python tools/validate_input.py --strict ARCHIVO.json    # exit 1 si hay advertencias o acciones pendientes
    python tools/validate_input.py --print-schema           # imprime el esquema JSON (stdout)

Códigos de salida (política B)
    0  entrada estructuralmente válida, aunque haya WARNING o acciones pendientes
       (NO significa que el informe esté aprobado)
    1  solo con --strict: la entrada es válida pero hay WARNING o hallazgos con acción requerida
    2  entrada inválida (errores de estructura, referencias o límites)
    3  error de lectura o de uso (archivo ilegible, argumentos incorrectos)
    4  error interno del validador (defecto; no se muestran trazas ni datos de entrada)

Solo biblioteca estándar de Python. Probado con Python 3.12.3; otras versiones: NOT TESTED.
"""
from __future__ import annotations

import argparse
import json
import math
import copy
import os
import re
import sys
from datetime import date

VALIDATOR_NAME = "report-input-validator"
VALIDATOR_VERSION = "0.1.0"
CONTRACT_NAME = "report-input"
CONTRACT_VERSION = "0.1"
CONTRACT_VERSION_V02 = "0.2"  # CONTRACT-02: extensión compatible; v0.1 sigue siendo válido y no se migra
SUPPORTED_VERSIONS = (CONTRACT_VERSION, CONTRACT_VERSION_V02)

# --- Límites (defensa contra entradas hostiles o desmesuradas) -------------------------------
MAX_BYTES = 1024 * 1024
MAX_DEPTH = 32
MAX_ARRAY_ITEMS = 1000
MAX_STRING_CHARS = 20000
MAX_NODES = 100000
ECHO_LIMIT = 40

# --- Valores admitidos ---------------------------------------------------------------------
ENUM_CONFIDENTIALITY = ("public", "internal", "confidential")
ENUM_SENSITIVITY = ("public", "internal", "confidential", "restricted", "synthetic", "unknown")
ENUM_SOURCE_KIND = ("document", "dataset", "spreadsheet", "presentation", "web", "interview", "note", "other")
ENUM_PERMISSION = ("granted", "denied", "unknown")
ENUM_DATA_KIND = ("measured", "estimated", "forecast", "derived", "unknown")
ENUM_DATA_ROLE = ("indicator", "date", "version", "identifier", "ordinal", "reference", "other")
ENUM_CLAIM_TYPE = ("fact", "inference", "interpretation", "recommendation", "unknown")
ENUM_REVIEW_STATUS = ("pending", "confirmed", "rejected")
ENUM_DATE_KIND = ("publication", "coverage_end", "projection", "other")  # solo v0.2
ENUM_DERIVATION_OP = ("delta", "delta_pp", "pct_change", "sum", "ratio", "mean", "other")
ENUM_SECTION_ROLE = (
    "cover", "executive_summary", "context", "findings", "analysis", "implications",
    "recommendations", "methodology", "sources_annexes", "annex", "other",
)
ENUM_FORMAT = ("html", "pdf")
ENUM_DENSITY = ("airy", "balanced", "compact")
ENUM_DECISION_STATUS = ("pending", "resolved")

ID_PATTERN = r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}"
LANG_PATTERN = r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}"
HEX_PATTERN = r"#[0-9A-Fa-f]{6}"
DECISION_PATH_PATTERN = r"[A-Za-z0-9_-]+(\[[0-9]+\])*(\.[A-Za-z0-9_-]+(\[[0-9]+\])*)*"

DEFAULT_LANGUAGE = "es"
DEFAULT_FORMATS = ("html",)

# Capacidades (se informan siempre; no se evalúa ningún motor).
CAPABILITY_STATUS = {"html": "not_implemented", "pdf": "no_engine_selected"}

POLICY_LEVELS = {
    "user": "La aporta la persona; el agente no la inventa.",
    "infer": "El agente puede inferirla o completarla sin confirmación.",
    "propose": "El agente puede proponerla; requiere confirmación de la persona.",
    "confirm": "Nunca se asume; requiere confirmación explícita aunque el agente la sugiera.",
}

# --- Catálogo de hallazgos: código -> (severidad, acción requerida, mensaje) -----------------
CATALOG = {
    # Estructura
    "STR-ENCODING": ("ERROR", True, "La entrada no es texto UTF-8 válido."),
    "STR-JSON": ("ERROR", True, "La entrada no es JSON válido (línea {line}, columna {col})."),
    "STR-JSON-VALUE": ("ERROR", True, "El JSON contiene un valor fuera de los límites admitidos (por ejemplo, un entero con demasiados dígitos)."),
    "STR-JSON-CONSTANT": ("ERROR", True, "El JSON usa constantes no estándar (NaN, Infinity) que no se admiten."),
    "STR-DUP-KEY": ("ERROR", True, "Un objeto repite una clave (primera detectada: «{key}»); el contenido sería ambiguo."),
    "STR-ROOT-TYPE": ("ERROR", True, "La raíz del contrato debe ser un objeto JSON."),
    "STR-MISSING": ("ERROR", True, "Falta el campo obligatorio «{field}»."),
    "STR-TYPE": ("ERROR", True, "El valor debe ser de tipo {expected} (se recibió {actual})."),
    "STR-ENUM": ("ERROR", True, "El valor no está entre los admitidos: {allowed}."),
    "STR-FORMAT": ("ERROR", True, "El valor no tiene el formato esperado ({hint})."),
    "STR-VALUE": ("ERROR", True, "El valor no es admisible: {detail}."),
    "STR-NUMBER": ("ERROR", True, "El número no es finito (NaN o infinito)."),
    "STR-VERSION": ("ERROR", True, "Versión de contrato no admitida; se esperaba «{expected}»."),
    "CTR-FIELD-FROM-V02": ("WARNING", False, "El campo «{field}» pertenece a report-input v0.2 y este documento declara v0.1: se ignora (no se reinterpreta el documento)."),
    "STR-UNKNOWN-FIELD": ("WARNING", False, "Campo no reconocido por el contrato v{version}: «{field}» (se ignora)."),
    # Límites
    "LIM-SIZE": ("ERROR", True, "La entrada supera el tamaño máximo admitido ({max} bytes)."),
    "LIM-DEPTH": ("ERROR", True, "La entrada supera la profundidad máxima de anidamiento ({max})."),
    "LIM-ARRAY": ("ERROR", True, "Un arreglo supera el máximo de {max} elementos."),
    "LIM-STRING": ("ERROR", True, "Una cadena supera el máximo de {max} caracteres."),
    "LIM-NODES": ("ERROR", True, "La entrada supera el máximo de {max} nodos."),
    # Referencias
    "ID-DUPLICATE": ("ERROR", True, "Identificador «{id}» duplicado (ya definido en {first})."),
    "REF-BROKEN": ("ERROR", True, "La referencia «{id}» no existe en el contrato."),
    "REF-KIND": ("ERROR", True, "La referencia «{id}» apunta a {actual}, y se esperaba {expected}."),
    # Coherencia básica
    "COH-PERIOD-ORDER": ("ERROR", True, "El inicio del período es posterior a su fin."),
    "COH-CONFIDENTIALITY": ("WARNING", True, "La fuente «{id}» es más sensible ({src}) que la confidencialidad declarada del informe ({rep})."),
    "COH-DERIVATION-ARITY": ("WARNING", True, "La derivación «{id}» ({op}) declara {n} entrada(s); se esperaban {expected}."),
    "COH-UNIT-MISMATCH": ("WARNING", True, "La derivación «{id}» combina datos con unidades distintas."),
    "LNK-RESULT-SELF": ("ERROR", True, "La derivación «{id}» declara como resultado «{data}», que es una de sus propias entradas."),
    "LNK-RESULT-DUPLICATE": ("ERROR", True, "El dato «{data}» ya es el resultado de la derivación «{first}»; no puede serlo también de «{id}»."),
    "LNK-RESULT-ROLE": ("ERROR", True, "El dato «{data}», resultado de la derivación «{id}», no es un indicador (rol «{role}»)."),
    "LNK-RESULT-NOT-NUMERIC": ("ERROR", True, "El dato «{data}», resultado de la derivación «{id}», no tiene un valor numérico."),
    "LNK-RESULT-UNIT": ("ERROR", True, "La unidad del resultado «{data}» ({unit}) no coincide con la de las entradas de la derivación «{id}» ({inputs})."),
    "LNK-RESULT-VALUE": ("ERROR", True, "La derivación «{id}» declara dos resultados distintos: declared_result ({declared}) y el valor del dato «{data}» ({value})."),
    "LNK-RESULT-CYCLE": ("ERROR", True, "La derivación «{id}» forma un ciclo: su resultado alimenta, directa o indirectamente, sus propias entradas."),
    "LNK-RESULT-PERIOD": ("WARNING", False, "El período del resultado «{data}» ({period}) difiere del de alguna entrada de la derivación «{id}»; no se infiere que sean comparables."),
    "COH-DENIED-SOURCE": ("WARNING", True, "El elemento «{id}» procede de una fuente con el análisis interno denegado."),
    # Advertencias y decisiones pendientes
    "CTR-CONFIDENTIALITY-MISSING": ("WARNING", True, "No se declaró la confidencialidad del informe; debe confirmarla una persona."),
    "SRC-EMPTY": ("WARNING", True, "No hay fuentes registradas; el informe carecería de base documental."),
    "SRC-PROVENANCE": ("WARNING", True, "La fuente «{id}» no tiene procedencia suficiente (publicador, autor u origen)."),
    "SRC-DATE": ("WARNING", False, "La fuente «{id}» no indica fecha."),
    "SRC-PERM-ANALYSIS": ("WARNING", True, "No consta permiso de análisis interno para la fuente «{id}»."),
    "SRC-PERM-DENIED": ("WARNING", True, "La fuente «{id}» tiene el análisis interno denegado; no debe usarse."),
    "SRC-BASIS": ("WARNING", True, "La fuente «{id}» declara permisos concedidos sin base de uso documentada."),
    "DAT-UNIT": ("WARNING", False, "El indicador «{id}» no declara unidad."),
    "DAT-SOURCE": ("WARNING", False, "El dato «{id}» no declara su fuente."),
    "DAT-NOT-NUMERIC": ("WARNING", False, "El indicador «{id}» tiene un valor no numérico."),
    "CLM-NO-EVIDENCE": ("WARNING", True, "La afirmación «{id}» ({type}) no cita datos, referencias, derivaciones ni afirmaciones de apoyo."),
    "CLM-REVIEW-PENDING": ("WARNING", True, "La afirmación «{id}» ({type}) requiere confirmación humana."),
    "DEC-PENDING": ("WARNING", True, "Decisión pendiente «{id}» sobre «{target}»."),
    "DEC-PATH-UNRESOLVED": ("WARNING", False, "La decisión «{id}» apunta a una ruta que no existe en el contrato."),
    "OUT-DUPLICATE-FORMAT": ("WARNING", False, "El formato «{format}» está repetido."),
    # Informativos: valores por defecto y capacidades no evaluadas
    "CTR-DEFAULT-LANGUAGE": ("INFO", False, "No se declaró idioma; se aplicó el valor por defecto «es»."),
    "CTR-DEFAULT-FORMATS": ("INFO", False, "No se declararon formatos; se asume «html» como intención por defecto."),
    "CTR-DEFAULT-ITEMS": ("INFO", False, "Se aplicaron valores por defecto en {n} elemento(s) de {collection}: {fields}."),
    "CTR-OPTIONAL-OMITTED": ("INFO", False, "Campos opcionales omitidos (el agente puede proponerlos y la persona confirmarlos): {fields}."),
    "SRC-LOCATORS-NOT-RESOLVED": ("INFO", False, "Los localizadores de fuentes no se abren ni se resuelven en FUNC-02."),
    "SRC-PERM-EXCERPT": ("INFO", False, "No consta permiso para incorporar fragmentos de la fuente «{id}» al informe."),
    "SRC-PERM-REDIST": ("INFO", False, "No consta permiso de redistribución o publicación de la fuente «{id}»; no se asume."),
    "DER-NOT-RECALCULATED": ("INFO", False, "Las derivaciones no se recalculan en FUNC-02 (reservado a FUNC-03)."),
    "OUT-PDF-NO-ENGINE": ("INFO", False, "Se solicitó PDF, pero no hay motor PDF seleccionado: capacidad pendiente."),
    "OUT-HTML-NOT-IMPLEMENTED": ("INFO", False, "Se solicitó HTML, pero el renderizador aún no está implementado."),
}

SEVERITY_ORDER = {"ERROR": 0, "WARNING": 1, "INFO": 2}

READINESS_NOTE = (
    "El validador solo comprueba la forma y la coherencia básica del contrato: no verifica la "
    "veracidad de las afirmaciones, la fiabilidad de las fuentes ni aprueba el informe. "
    "La aprobación final es siempre humana."
)


def layer_of(code: str) -> str:
    """Capa de validación a la que pertenece un código (por prefijo)."""
    prefix = code.split("-", 1)[0]
    if prefix in ("STR", "LIM"):
        return "estructura"
    if prefix in ("ID", "REF"):
        return "referencias"
    if prefix == "COH":
        return "coherencia"
    return "advertencias"


# --- Especificación declarativa del contrato (fuente única; el esquema JSON se genera de aquí) ---
def _str(policy, description, **kw):
    d = {"type": "string", "policy": policy, "description": description}
    d.update(kw)
    return d


def _obj(props, policy, description, required=(), additional=None):
    d = {"type": "object", "properties": props, "required": list(required),
         "policy": policy, "description": description}
    if additional is not None:
        d["additional"] = additional
    return d


def _arr(items, policy, description, **kw):
    d = {"type": "array", "items": items, "policy": policy, "description": description}
    d.update(kw)
    return d


def _id(description="Identificador estable dentro del contrato."):
    return _str("infer", description, pattern=ID_PATTERN,
                hint="letras, dígitos, «.», «_» o «-»; de 1 a 64 caracteres")


def _ref(description):
    return _str("propose", description, pattern=ID_PATTERN,
                hint="identificador: letras, dígitos, «.», «_» o «-»; de 1 a 64 caracteres")


def _perm(description):
    return _str("confirm", description, enum=ENUM_PERMISSION, default="unknown")


_DATE_HINT = "fecha ISO AAAA-MM-DD"

SOURCE_SPEC = _obj({
    "id": _id(),
    "kind": _str("infer", "Tipo de fuente.", enum=ENUM_SOURCE_KIND, default="other"),
    "title": _str("infer", "Título o nombre de la fuente."),
    "locator": _str("user", "Localizador (ruta, URI o descripción). No se abre ni se resuelve.", non_empty=True),
    "provenance": _obj({
        "publisher": _str("propose", "Publicador o emisor."),
        "author": _str("propose", "Autoría."),
        "origin": _str("propose", "Origen o canal por el que llegó la fuente."),
    }, "propose", "Procedencia de la fuente."),
    "date": _str("propose", "Fecha de la fuente (AAAA-MM-DD).", format="date", hint=_DATE_HINT),
    "retrieved_at": _str("infer", "Fecha de obtención (AAAA-MM-DD).", format="date", hint=_DATE_HINT),
    "permissions": _obj({
        "internal_analysis": _perm("Lectura o análisis interno autorizado."),
        "excerpt_inclusion": _perm("Incorporación de fragmentos al informe."),
        "redistribution": _perm("Redistribución o publicación."),
    }, "confirm", "Permisos de uso, separados por finalidad."),
    "usage_basis": _str("confirm", "Base de uso (contrato, consentimiento, licencia, titularidad…)."),
    "sensitivity": _str("confirm", "Sensibilidad de la fuente.", enum=ENUM_SENSITIVITY, default="unknown"),
}, "user", "Fuente disponible.", required=("id", "locator"))
SOURCE_SPEC["future"] = ("date_kind",)

DATA_SPEC = _obj({
    "id": _id(),
    "source_id": _ref("Fuente de la que procede el dato."),
    "label": _str("propose", "Nombre del dato."),
    "value": {"type": ("number", "string"), "policy": "propose",
              "description": "Valor del dato (número finito o texto)."},
    "unit": _str("propose", "Unidad."),
    "period": _str("propose", "Período al que se refiere."),
    "role": _str("infer", "Rol del dato; solo «indicator» es una cifra analítica.", enum=ENUM_DATA_ROLE, default="indicator"),
    "kind": _str("propose", "Naturaleza del dato.", enum=ENUM_DATA_KIND, default="unknown"),
}, "propose", "Dato estructurado.", required=("id", "value"))

REFERENCE_SPEC = _obj({
    "id": _id(),
    "source_id": _ref("Fuente a la que remite la referencia."),
    "locator": _str("propose", "Ubicación dentro de la fuente (página, hoja, celda…)."),
    "note": _str("propose", "Nota breve."),
}, "propose", "Referencia a un punto de una fuente.", required=("id", "source_id"))

DERIVATION_SPEC = _obj({
    "id": _id(),
    "op": _str("propose", "Operación declarada (no se recalcula en FUNC-02).", enum=ENUM_DERIVATION_OP),
    "inputs": _arr(_ref("Identificador de un dato."), "propose", "Datos de entrada.", min_items=1),
    "declared_result": {"type": "number", "policy": "propose", "description": "Resultado declarado (no se verifica)."},
}, "propose", "Derivación o cálculo declarado.", required=("id", "op", "inputs"))
DERIVATION_SPEC["future"] = ("result_data_id",)

CLAIM_SPEC = _obj({
    "id": _id(),
    "text": _str("propose", "Texto de la afirmación.", non_empty=True),
    "type": _str("propose", "Tipo de afirmación.", enum=ENUM_CLAIM_TYPE, default="unknown"),
    "data_refs": _arr(_ref("Identificador de un dato."), "propose", "Datos que la respaldan."),
    "reference_ids": _arr(_ref("Identificador de una referencia."), "propose", "Referencias que la respaldan."),
    "derivation_ids": _arr(_ref("Identificador de una derivación."), "propose", "Derivaciones que la respaldan."),
    "supports": _arr(_ref("Identificador de una afirmación."), "propose", "Afirmaciones de apoyo."),
    "review_status": _str("confirm", "Estado de revisión humana.", enum=ENUM_REVIEW_STATUS, default="pending"),
}, "propose", "Afirmación del informe.", required=("id", "text"))

SECTION_SPEC = _obj({
    "id": _id(),
    "role": _str("propose", "Función editorial de la sección.", enum=ENUM_SECTION_ROLE),
    "title": _str("propose", "Título sugerido."),
    "claim_ids": _arr(_ref("Identificador de una afirmación."), "propose", "Afirmaciones sugeridas."),
    "data_ids": _arr(_ref("Identificador de un dato."), "propose", "Datos sugeridos."),
}, "propose", "Sección sugerida.", required=("id", "role"))

DECISION_SPEC = _obj({
    "id": _id(),
    "path": _str("infer", "Ruta del campo afectado (por ejemplo, report.title).",
                 pattern=DECISION_PATH_PATTERN, hint="ruta tipo report.title o claims[0].text"),
    "question": _str("infer", "Pregunta para la persona."),
    "status": _str("confirm", "Estado de la decisión.", enum=ENUM_DECISION_STATUS, default="pending"),
    "resolution": _str("user", "Resolución indicada por la persona."),
}, "infer", "Decisión pendiente o resuelta.", required=("id", "path"))

ROOT_SPEC = _obj({
    "schema_version": _str("infer", "Versión del contrato.", const=CONTRACT_VERSION, const_code="STR-VERSION"),
    "report": _obj({
        "id": _id("Identificador estable del informe."),
        "title": _str("propose", "Título del informe.", non_empty=True),
        "organization": _str("propose", "Organización."),
        "audience": _str("propose", "Audiencia."),
        "purpose": _str("propose", "Objetivo del informe."),
        "period": _obj({
            "start": _str("propose", "Inicio (AAAA-MM-DD).", format="date", hint=_DATE_HINT),
            "end": _str("propose", "Fin (AAAA-MM-DD).", format="date", hint=_DATE_HINT),
            "label": _str("propose", "Etiqueta del período."),
        }, "propose", "Período cubierto."),
        "confidentiality": _str("confirm", "Confidencialidad del informe.", enum=ENUM_CONFIDENTIALITY),
        "synthetic": {"type": "boolean", "policy": "propose",
                      "description": "Indica que los datos son sintéticos (ficticios)."},
    }, "infer", "Identificación del informe.", required=("id",)),
    "request": _obj({
        "instructions": _str("user", "Instrucción natural original de la persona.", non_empty=True),
    }, "user", "Solicitud original.", required=("instructions",)),
    "locale": _obj({
        "language": _str("infer", "Idioma (BCP 47). Por defecto «es».", pattern=LANG_PATTERN,
                         hint="etiqueta de idioma BCP 47, por ejemplo es o es-AR", default=DEFAULT_LANGUAGE,
                         required_with_default=True),
    }, "infer", "Localización."),
    "sources": _arr(SOURCE_SPEC, "user", "Fuentes disponibles."),
    "data": _arr(DATA_SPEC, "propose", "Datos estructurados."),
    "references": _arr(REFERENCE_SPEC, "propose", "Referencias a puntos de las fuentes."),
    "derivations": _arr(DERIVATION_SPEC, "propose", "Derivaciones declaradas."),
    "claims": _arr(CLAIM_SPEC, "propose", "Afirmaciones."),
    "suggested_sections": _arr(SECTION_SPEC, "propose", "Secciones sugeridas."),
    "visual_preferences": _obj({
        "style_profile": _str("propose", "Perfil de estilo (nombre libre)."),
        "density": _str("propose", "Densidad deseada.", enum=ENUM_DENSITY),
        "palette": _obj({}, "propose", "Colores por nombre (#RRGGBB).",
                        additional=_str("propose", "Color #RRGGBB.", pattern=HEX_PATTERN, hint="color #RRGGBB")),
        "notes": _str("propose", "Notas de estilo."),
    }, "propose", "Preferencias visuales."),
    "outputs": _obj({
        "formats": _arr(_str("user", "Formato solicitado.", enum=ENUM_FORMAT), "user",
                        "Formatos solicitados (intención; no se renderiza).", default=list(DEFAULT_FORMATS)),
    }, "user", "Salidas solicitadas."),
    "constraints": _obj({
        "page_limit": {"type": "integer", "policy": "user", "min": 1, "description": "Máximo de páginas."},
        "word_limit": {"type": "integer", "policy": "user", "min": 1, "description": "Máximo de palabras."},
        "must_include": _arr(_str("user", "Elemento requerido."), "user", "Debe incluirse."),
        "must_avoid": _arr(_str("user", "Elemento a evitar."), "user", "Debe evitarse."),
        "known_gaps": _arr(_str("propose", "Vacío conocido."), "propose", "Vacíos de información conocidos."),
        "assumptions": _arr(_str("confirm", "Supuesto."), "confirm", "Supuestos que deben confirmarse."),
    }, "user", "Restricciones y advertencias."),
    "decisions": _arr(DECISION_SPEC, "infer", "Decisiones pendientes o resueltas."),
}, "user", "Contrato de entrada report-input v0.1.", required=("schema_version", "report", "request", "sources"))


def _collect_policy(spec, prefix, out):
    for name, child in spec.get("properties", {}).items():
        key = prefix + name
        out[key] = child["policy"]
        if child["type"] == "object":
            _collect_policy(child, key + ".", out)
        elif child["type"] == "array" and isinstance(child["items"], dict) and child["items"]["type"] == "object":
            _collect_policy(child["items"], key + "[].", out)


def _build_field_policy():
    out = {}
    _collect_policy(ROOT_SPEC, "", out)
    return out


FIELD_POLICY = _build_field_policy()


def _build_root_spec_v02():
    """Especificación de report-input v0.2: la de v0.1 más dos campos opcionales (extensión aditiva y compatible)."""
    spec = copy.deepcopy(ROOT_SPEC)
    spec["description"] = "Contrato de entrada report-input v0.2 (extensión compatible de v0.1)."
    spec["properties"]["schema_version"] = _str("infer", "Versión del contrato.", const=CONTRACT_VERSION_V02, const_code="STR-VERSION")
    der = spec["properties"]["derivations"]["items"]
    der.pop("future", None)
    der["properties"]["result_data_id"] = _ref(
        "Dato (data[].id) que es el resultado declarado de esta derivación. Vínculo explícito y verificable; "
        "nunca se infiere por valor, nombre ni período.")
    src = spec["properties"]["sources"]["items"]
    src.pop("future", None)
    src["properties"]["date_kind"] = _str(
        "propose", "Qué significa «date»: publicación, fin del período cubierto, proyección u otro.", enum=ENUM_DATE_KIND)
    return spec


ROOT_SPEC_V02 = _build_root_spec_v02()


def _spec_for(version):
    return ROOT_SPEC_V02 if version == CONTRACT_VERSION_V02 else ROOT_SPEC


FIELD_POLICY_V02 = {}
_collect_policy(ROOT_SPEC_V02, "", FIELD_POLICY_V02)


def _to_schema(spec):
    t = spec["type"]
    d = {"type": list(t) if isinstance(t, (list, tuple)) else t}
    if spec.get("description"):
        d["description"] = spec["description"]
    if "const" in spec:
        d["const"] = spec["const"]
    if "enum" in spec:
        d["enum"] = list(spec["enum"])
    if "pattern" in spec:
        d["pattern"] = "^" + spec["pattern"] + "$"
    elif spec.get("format") == "date":
        d["pattern"] = "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
    elif spec.get("non_empty"):
        d["pattern"] = "\\S"
    if spec.get("format") == "date":
        d["format"] = "date"
    if t == "string":
        d["maxLength"] = MAX_STRING_CHARS
    if "min" in spec:
        d["minimum"] = spec["min"]
    if "default" in spec:
        d["default"] = spec["default"]
    if spec.get("required_with_default"):
        d["x-required-with-default"] = True
    d["x-agent-policy"] = spec["policy"]
    if spec["type"] == "object":
        d["properties"] = {k: _to_schema(v) for k, v in spec["properties"].items()}
        if spec["required"]:
            d["required"] = list(spec["required"])
        d["additionalProperties"] = _to_schema(spec["additional"]) if "additional" in spec else True
    if spec["type"] == "array":
        d["items"] = _to_schema(spec["items"])
        d["maxItems"] = MAX_ARRAY_ITEMS
        if "min_items" in spec:
            d["minItems"] = spec["min_items"]
    return d


def build_json_schema(version=CONTRACT_VERSION):
    """Esquema JSON (borrador 2020-12) generado desde la especificación única de este módulo."""
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:corporate-editorial-reports:schema:report-input:" + version,
        "title": "report-input v%s (preliminar)" % version,
        "description": (
            "Contrato de entrada ligero e independiente del motor de renderizado. "
            "Representación interna que el agente construye progresivamente a partir de documentos "
            "y de una instrucción natural. El identificador de «$schema» no se descarga ni se consulta."
        ),
        "x-contract-version": version,
        "x-agent-policy-levels": dict(POLICY_LEVELS),
        "x-checked-by-schema": [
            "tipos, campos obligatorios, enumeraciones, patrones y formatos de fecha",
            "mínimos numéricos y máximos de longitud o de elementos",
        ],
        "x-checked-only-by-validator": [
            "campos desconocidos (advertencia, no error)",
            "unicidad de identificadores entre colecciones y referencias existentes del tipo correcto",
            "coherencia básica: orden del período, sensibilidad frente a confidencialidad, aridad y unidades de derivaciones",
            "advertencias: procedencia, fechas, permisos, base de uso, evidencia de afirmaciones, decisiones pendientes",
            "idioma por defecto y formatos por defecto (INFO)",
            "números finitos, claves repetidas, UTF-8, tamaño, profundidad y número de nodos",
            "capacidades de salida y estado de preparación para entrega",
        ],
    }
    schema.update(_to_schema(_spec_for(version)))
    return schema


def schema_text(version=CONTRACT_VERSION):
    return json.dumps(build_json_schema(version), indent=2, ensure_ascii=False) + "\n"


# --- Utilidades ------------------------------------------------------------------------------
# Incluye los sustitutos aislados U+D800–U+DFFF: no son codificables en UTF-8 y romperían la salida.
_BAD_CHARS = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\ud800-\udfff]")
_PLAIN_KEY = re.compile("[A-Za-z_][A-Za-z0-9_]*")
TYPE_ES = {"string": "cadena", "integer": "entero", "number": "número", "boolean": "booleano",
           "object": "objeto", "array": "arreglo", "null": "nulo", "desconocido": "desconocido"}
KIND_ES = {"source": "una fuente", "data": "un dato", "reference": "una referencia",
           "derivation": "una derivación", "claim": "una afirmación",
           "section": "una sección", "decision": "una decisión"}
STATE_ES = {"not_evaluable": "no evaluable (hay errores)",
            "pending_actions": "con acciones pendientes",
            "pending_human_approval": "pendiente de aprobación humana"}


def _safe(value, limit=ECHO_LIMIT):
    """Cadena segura para mostrar: sin caracteres de control, acotada y sin ecos de contenido largo."""
    s = value if isinstance(value, str) else "?"
    s = _BAD_CHARS.sub("?", s)
    if len(s) > limit:
        s = s[: limit - 1] + "…"
    return s


def _path(segs):
    out = "$"
    for s in segs:
        if isinstance(s, int):
            out += "[%d]" % s
        elif _PLAIN_KEY.fullmatch(s):
            out += "." + s
        else:
            out += '["' + _safe(s, 40).replace('"', "'") + '"]'
    return out


def _finding(code, segs=(), **fmt):
    severity, action, template = CATALOG[code]
    message = template.format(**fmt) if fmt else template
    return {"code": code, "severity": severity, "path": _path(tuple(segs)),
            "message": message, "action_required": action}


def _sort_key(f):
    return (SEVERITY_ORDER[f["severity"]], f["path"], f["code"], f["message"])


def _actual_type(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return "desconocido"


def _type_ok(v, t):
    if t == "string":
        return isinstance(v, str)
    if t == "boolean":
        return isinstance(v, bool)
    if t == "integer":
        return (isinstance(v, int) and not isinstance(v, bool)) or (isinstance(v, float) and v.is_integer())
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "object":
        return isinstance(v, dict)
    if t == "array":
        return isinstance(v, list)
    return False


def _is_iso_date(s):
    if not isinstance(s, str) or not re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", s):
        return None
    try:
        return date(int(s[0:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return None


def _keystr(k):
    return k if isinstance(k, str) else "?"


def _g(d, key):
    return d.get(key) if isinstance(d, dict) else None


def _list(v):
    return v if isinstance(v, list) else []


def _nonempty(v):
    return isinstance(v, str) and v.strip() != ""


# --- Capa 1: límites y estructura ------------------------------------------------------------
def _check_limits(doc):
    """Recorrido iterativo (sin recursión) para acotar profundidad, tamaño y nodos."""
    out = []
    nodes = 0
    seen = set()
    stack = [(doc, ())]
    while stack:
        value, segs = stack.pop()
        nodes += 1
        if nodes > MAX_NODES:
            out.append(_finding("LIM-NODES", (), max=MAX_NODES))
            return out
        if isinstance(value, (dict, list)) and len(segs) + 1 > MAX_DEPTH:
            out.append(_finding("LIM-DEPTH", (), max=MAX_DEPTH))
            return out
        if isinstance(value, dict):
            for k, v in value.items():
                stack.append((v, segs + (_keystr(k),)))
        elif isinstance(value, list):
            if len(value) > MAX_ARRAY_ITEMS and "LIM-ARRAY" not in seen:
                seen.add("LIM-ARRAY")
                out.append(_finding("LIM-ARRAY", segs, max=MAX_ARRAY_ITEMS))
            for i, v in enumerate(value):
                stack.append((v, segs + (i,)))
        elif isinstance(value, str) and len(value) > MAX_STRING_CHARS and "LIM-STRING" not in seen:
            seen.add("LIM-STRING")
            out.append(_finding("LIM-STRING", segs, max=MAX_STRING_CHARS))
    return out


def _check_node(value, spec, segs, out, version=CONTRACT_VERSION):
    types = [spec["type"]] if isinstance(spec["type"], str) else list(spec["type"])
    if not any(_type_ok(value, t) for t in types):
        expected = " o ".join(TYPE_ES[t] for t in types)
        out.append(_finding("STR-TYPE", segs, expected=expected, actual=TYPE_ES[_actual_type(value)]))
        return
    if isinstance(value, float) and not math.isfinite(value):
        out.append(_finding("STR-NUMBER", segs))
        return
    if isinstance(value, str):
        if spec.get("non_empty") and value.strip() == "":
            out.append(_finding("STR-VALUE", segs, detail="no puede estar vacío"))
            return
        if "const" in spec and value != spec["const"]:
            out.append(_finding(spec.get("const_code", "STR-ENUM"), segs, expected=spec["const"],
                                allowed=spec["const"]))
            return
        if "enum" in spec and value not in spec["enum"]:
            out.append(_finding("STR-ENUM", segs, allowed=", ".join(spec["enum"])))
            return
        if "pattern" in spec and not re.fullmatch(spec["pattern"], value):
            out.append(_finding("STR-FORMAT", segs, hint=spec.get("hint", "patrón del contrato")))
            return
        if spec.get("format") == "date" and _is_iso_date(value) is None:
            out.append(_finding("STR-FORMAT", segs, hint=spec.get("hint", _DATE_HINT)))
            return
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if "min" in spec and value < spec["min"]:
            out.append(_finding("STR-VALUE", segs, detail="debe ser mayor o igual que %s" % spec["min"]))
            return
    elif isinstance(value, dict):
        props = spec.get("properties", {})
        add = spec.get("additional")
        for name in spec.get("required", ()):
            if name not in value:
                out.append(_finding("STR-MISSING", segs + (name,), field=_safe(name)))
        for key in sorted(value, key=_keystr):
            child = segs + (_keystr(key),)
            if key in props:
                _check_node(value[key], props[key], child, out, version)
            elif add is not None:
                _check_node(value[key], add, child, out, version)
            else:
                if key in spec.get("future", ()):
                    out.append(_finding("CTR-FIELD-FROM-V02", child, field=_safe(key)))
                else:
                    out.append(_finding("STR-UNKNOWN-FIELD", child, field=_safe(key), version=version))
    elif isinstance(value, list):
        if "min_items" in spec and len(value) < spec["min_items"]:
            out.append(_finding("STR-VALUE", segs, detail="debe tener al menos %d elemento(s)" % spec["min_items"]))
        for i, item in enumerate(value):
            _check_node(item, spec["items"], segs + (i,), out, version)


# --- Capa 2: referencias ---------------------------------------------------------------------
COLLECTIONS = (("sources", "source"), ("data", "data"), ("references", "reference"),
               ("derivations", "derivation"), ("claims", "claim"),
               ("suggested_sections", "section"), ("decisions", "decision"))

REF_FIELDS = (
    ("data", "source_id", False, "source"),
    ("references", "source_id", False, "source"),
    ("claims", "data_refs", True, "data"),
    ("claims", "reference_ids", True, "reference"),
    ("claims", "derivation_ids", True, "derivation"),
    ("claims", "supports", True, "claim"),
    ("derivations", "inputs", True, "data"),
    ("suggested_sections", "claim_ids", True, "claim"),
    ("suggested_sections", "data_ids", True, "data"),
)


def _collect_ids(doc, out):
    ids = {}
    for coll, kind in COLLECTIONS:
        for i, item in enumerate(_list(doc.get(coll))):
            iid = _g(item, "id")
            if not isinstance(iid, str) or iid == "":
                continue
            segs = (coll, i, "id")
            if iid in ids:
                out.append(_finding("ID-DUPLICATE", segs, id=_safe(iid), first=_path(ids[iid][1])))
            else:
                ids[iid] = (kind, segs)
    return ids


REF_FIELDS_V02 = REF_FIELDS + (("derivations", "result_data_id", False, "data"),)


def _check_references(doc, ids, out, fields=REF_FIELDS):
    for coll, field, is_list, expected in fields:
        for i, item in enumerate(_list(doc.get(coll))):
            if not isinstance(item, dict) or field not in item:
                continue
            raw = item[field]
            targets = list(enumerate(raw)) if (is_list and isinstance(raw, list)) else ([(None, raw)] if not is_list else [])
            for idx, ref in targets:
                if not isinstance(ref, str):
                    continue
                segs = (coll, i, field) + (() if idx is None else (idx,))
                if ref not in ids:
                    out.append(_finding("REF-BROKEN", segs, id=_safe(ref)))
                elif ids[ref][0] != expected:
                    out.append(_finding("REF-KIND", segs, id=_safe(ref), actual=KIND_ES[ids[ref][0]],
                                        expected=KIND_ES[expected]))


# --- Capa 3: coherencia básica ---------------------------------------------------------------
SENSITIVITY_RANK = {"public": 0, "synthetic": 0, "internal": 1, "confidential": 2, "restricted": 3}
REPORT_RANK = {"public": 0, "internal": 1, "confidential": 2}
ARITY = {"delta": ("exactly", 2), "delta_pp": ("exactly", 2), "pct_change": ("exactly", 2),
         "ratio": ("exactly", 2), "sum": ("atleast", 1), "mean": ("atleast", 1)}


def _source_index(doc):
    idx = {}
    for i, s in enumerate(_list(doc.get("sources"))):
        sid = _g(s, "id")
        if isinstance(sid, str) and isinstance(s, dict) and sid not in idx:
            idx[sid] = s
    return idx


def _check_coherence(doc, ids, out):
    report = _g(doc, "report")
    period = _g(report, "period")
    start, end = _is_iso_date(_g(period, "start")), _is_iso_date(_g(period, "end"))
    if start and end and start > end:
        out.append(_finding("COH-PERIOD-ORDER", ("report", "period")))
    sources = _source_index(doc)
    rep_conf = _g(report, "confidentiality")
    if isinstance(rep_conf, str) and rep_conf in REPORT_RANK:  # tipo antes de usar como clave de dict
        for i, s in enumerate(_list(doc.get("sources"))):
            sens = _g(s, "sensitivity")
            if isinstance(sens, str) and sens in SENSITIVITY_RANK and SENSITIVITY_RANK[sens] > REPORT_RANK[rep_conf]:
                out.append(_finding("COH-CONFIDENTIALITY", ("sources", i, "sensitivity"),
                                    id=_safe(_g(s, "id")), src=sens, rep=rep_conf))
    data_idx = {}
    for d in _list(doc.get("data")):
        did = _g(d, "id")
        if isinstance(did, str) and isinstance(d, dict) and did not in data_idx:
            data_idx[did] = d
    for i, der in enumerate(_list(doc.get("derivations"))):
        if not isinstance(der, dict):
            continue
        op, inputs = der.get("op"), der.get("inputs")
        if isinstance(op, str) and op in ARITY and isinstance(inputs, list):
            mode, n = ARITY[op]
            bad = (len(inputs) != n) if mode == "exactly" else (len(inputs) < n)
            if bad:
                expected = ("exactamente %d" if mode == "exactly" else "al menos %d") % n
                out.append(_finding("COH-DERIVATION-ARITY", ("derivations", i, "inputs"),
                                    id=_safe(der.get("id")), op=op, n=len(inputs), expected=expected))
        if op not in ("ratio", "other") and isinstance(inputs, list):
            units = {data_idx[r]["unit"] for r in inputs
                     if isinstance(r, str) and r in data_idx and _nonempty(data_idx[r].get("unit"))}
            if len(units) > 1:
                out.append(_finding("COH-UNIT-MISMATCH", ("derivations", i, "inputs"), id=_safe(der.get("id"))))
    for coll in ("data", "references"):
        for i, item in enumerate(_list(doc.get(coll))):
            sid = _g(item, "source_id")
            src = sources.get(sid) if isinstance(sid, str) else None
            if src is not None and _g(_g(src, "permissions"), "internal_analysis") == "denied":
                out.append(_finding("COH-DENIED-SOURCE", (coll, i, "source_id"), id=_safe(_g(item, "id"))))


# --- Capa 3b (solo v0.2): vínculo explícito entre una derivación y el dato que declara su resultado --------
LINK_SAME_UNIT_OPS = ("sum", "mean", "delta")  # el resultado conserva la unidad de las entradas


def _num(v):
    return v is not None and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _check_result_links(doc, ids, out):
    """Comprobación estructural y semántica de `derivations[].result_data_id`. Nunca infiere vínculos."""
    data_idx = {}
    for d in _list(doc.get("data")):
        did = _g(d, "id")
        if isinstance(did, str) and isinstance(d, dict) and did not in data_idx:
            data_idx[did] = d
    owner = {}      # dato resultado -> primera derivación que lo declara
    produces = {}   # derivación -> dato resultado (solo vínculos que resuelven a un dato)
    inputs_of = {}
    for i, der in enumerate(_list(doc.get("derivations"))):
        if not isinstance(der, dict) or not isinstance(der.get("id"), str):
            continue
        did, rid = der["id"], der.get("result_data_id")
        ins = [r for r in _list(der.get("inputs")) if isinstance(r, str)]
        inputs_of.setdefault(did, ins)
        if not isinstance(rid, str) or rid not in data_idx:
            continue  # ausente (sin vínculo) o ya reportado como REF-BROKEN / REF-KIND
        segs = ("derivations", i, "result_data_id")
        data = data_idx[rid]
        if rid in ins:
            out.append(_finding("LNK-RESULT-SELF", segs, id=_safe(did), data=_safe(rid)))
            continue
        if rid in owner:
            out.append(_finding("LNK-RESULT-DUPLICATE", segs, id=_safe(did), data=_safe(rid), first=_safe(owner[rid])))
            continue
        owner[rid] = did
        produces.setdefault(did, rid)
        role = data.get("role", "indicator")
        if role != "indicator":
            out.append(_finding("LNK-RESULT-ROLE", segs, id=_safe(did), data=_safe(rid), role=_safe(role)))
            continue
        if not _num(data.get("value")):
            out.append(_finding("LNK-RESULT-NOT-NUMERIC", segs, id=_safe(did), data=_safe(rid)))
            continue
        decl = der.get("declared_result")
        if _num(decl) and decl != data.get("value"):
            out.append(_finding("LNK-RESULT-VALUE", segs, id=_safe(did), data=_safe(rid), declared=_safe(decl), value=_safe(data.get("value"))))
        in_units = {data_idx[r]["unit"] for r in ins if r in data_idx and _nonempty(data_idx[r].get("unit"))}
        r_unit = data.get("unit")
        if der.get("op") in LINK_SAME_UNIT_OPS and _nonempty(r_unit) and in_units and in_units != {r_unit}:
            out.append(_finding("LNK-RESULT-UNIT", segs, id=_safe(did), data=_safe(rid), unit=_safe(r_unit),
                                inputs=_safe(", ".join(sorted(in_units)))))
        r_period = data.get("period")
        if der.get("op") in ("sum", "mean") and _nonempty(r_period):
            periods = {data_idx[r]["period"] for r in ins if r in data_idx and _nonempty(data_idx[r].get("period"))}
            if periods and periods != {r_period}:
                out.append(_finding("LNK-RESULT-PERIOD", segs, id=_safe(did), data=_safe(rid), period=_safe(r_period)))
    # ciclos: D -> D' si el resultado de D es entrada de D'
    consumers = {}
    for dprime, ins in inputs_of.items():
        for r in ins:
            for d, res in produces.items():
                if res == r:
                    consumers.setdefault(d, set()).add(dprime)
    reported = set()
    for start in sorted(produces):
        seen, stack = set(), list(consumers.get(start, ()))
        while stack:
            cur = stack.pop()
            if cur == start:
                if start not in reported:
                    reported.add(start)
                    idx = next((i for i, d in enumerate(_list(doc.get("derivations"))) if _g(d, "id") == start), 0)
                    out.append(_finding("LNK-RESULT-CYCLE", ("derivations", idx, "result_data_id"), id=_safe(start)))
                break
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(consumers.get(cur, ()))


# --- Capa 4: advertencias, decisiones pendientes, valores por defecto y capacidades ------------
OPTIONAL_TOP = (("report", "title"), ("report", "organization"), ("report", "audience"),
                ("report", "purpose"), ("report", "period"), ("visual_preferences",),
                ("suggested_sections",), ("data",), ("references",), ("derivations",),
                ("claims",), ("constraints",))


def _resolve_path(doc, text):
    cur = doc
    for part in text.split("."):
        m = re.fullmatch(r"([A-Za-z0-9_-]+)((?:\[[0-9]+\])*)", part)
        if not m:
            return False
        if not isinstance(cur, dict) or m.group(1) not in cur:
            return False
        cur = cur[m.group(1)]
        for idx in re.findall(r"\[([0-9]+)\]", m.group(2)):
            i = int(idx)
            if not isinstance(cur, list) or i >= len(cur):
                return False
            cur = cur[i]
    return True


def _item_defaults(doc, coll, rules, out, defaults):
    counts = {}
    n_items = 0
    for item in _list(doc.get(coll)):
        if not isinstance(item, dict):
            continue
        applied = False
        for field, value, cond in rules:
            if field not in item and cond(item):
                counts[field] = counts.get(field, 0) + 1
                applied = True
        n_items += 1 if applied else 0
    for field, value, _ in rules:
        if field in counts:
            defaults.append({"scope": "$." + coll + "[]", "field": field, "value": value, "count": counts[field]})
    if counts:
        out.append(_finding("CTR-DEFAULT-ITEMS", (coll,), n=n_items, collection=coll,
                            fields=", ".join(sorted(counts))))


def _check_advisories(doc, out):
    defaults = []
    report = _g(doc, "report")
    # idioma por defecto
    locale = doc.get("locale")
    if "locale" not in doc or (isinstance(locale, dict) and "language" not in locale):
        out.append(_finding("CTR-DEFAULT-LANGUAGE", ("locale", "language")))
        defaults.append({"scope": "$.locale", "field": "language", "value": DEFAULT_LANGUAGE, "count": 1})
    # confidencialidad
    if isinstance(report, dict) and "confidentiality" not in report:
        out.append(_finding("CTR-CONFIDENTIALITY-MISSING", ("report", "confidentiality")))
    # opcionales omitidos
    omitted = []
    for path in OPTIONAL_TOP:
        cur, present = doc, True
        for p in path:
            if isinstance(cur, dict) and p in cur:
                cur = cur[p]
            else:
                present = False
                break
        if not present:
            omitted.append(".".join(path))
    if omitted:
        out.append(_finding("CTR-OPTIONAL-OMITTED", (), fields=", ".join(omitted)))
    # fuentes
    sources = doc.get("sources")
    if isinstance(sources, list):
        if len(sources) == 0:
            out.append(_finding("SRC-EMPTY", ("sources",)))
        else:
            out.append(_finding("SRC-LOCATORS-NOT-RESOLVED", ("sources",)))
        for i, s in enumerate(sources):
            if not isinstance(s, dict):
                continue
            sid, base = _safe(s.get("id")), ("sources", i)
            prov = s.get("provenance")
            if not (isinstance(prov, dict) and any(_nonempty(prov.get(k)) for k in ("publisher", "author", "origin"))):
                out.append(_finding("SRC-PROVENANCE", base + ("provenance",), id=sid))
            if _is_iso_date(s.get("date")) is None and "date" not in s:
                out.append(_finding("SRC-DATE", base + ("date",), id=sid))
            perm = s.get("permissions") if isinstance(s.get("permissions"), dict) else {}
            analysis = perm.get("internal_analysis")
            if analysis == "denied":
                out.append(_finding("SRC-PERM-DENIED", base + ("permissions", "internal_analysis"), id=sid))
            elif analysis != "granted":
                out.append(_finding("SRC-PERM-ANALYSIS", base + ("permissions",), id=sid))
            if perm.get("excerpt_inclusion") != "granted":
                out.append(_finding("SRC-PERM-EXCERPT", base + ("permissions",), id=sid))
            if perm.get("redistribution") != "granted":
                out.append(_finding("SRC-PERM-REDIST", base + ("permissions",), id=sid))
            if any(perm.get(k) == "granted" for k in ("internal_analysis", "excerpt_inclusion", "redistribution")) \
                    and not _nonempty(s.get("usage_basis")):
                out.append(_finding("SRC-BASIS", base + ("usage_basis",), id=sid))
    _item_defaults(doc, "sources", [
        ("kind", "other", lambda it: True),
        ("sensitivity", "unknown", lambda it: True),
    ], out, defaults)
    # datos
    for i, d in enumerate(_list(doc.get("data"))):
        if not isinstance(d, dict):
            continue
        did, base = _safe(d.get("id")), ("data", i)
        role = d.get("role", "indicator")
        if "source_id" not in d:
            out.append(_finding("DAT-SOURCE", base + ("source_id",), id=did))
        if role == "indicator":
            if "unit" not in d or not _nonempty(d.get("unit")):
                out.append(_finding("DAT-UNIT", base + ("unit",), id=did))
            v = d.get("value")
            if isinstance(v, str):
                out.append(_finding("DAT-NOT-NUMERIC", base + ("value",), id=did))
    _item_defaults(doc, "data", [
        ("role", "indicator", lambda it: True),
        ("kind", "unknown", lambda it: True),
    ], out, defaults)
    # afirmaciones
    for i, c in enumerate(_list(doc.get("claims"))):
        if not isinstance(c, dict):
            continue
        cid, ctype, base = _safe(c.get("id")), c.get("type", "unknown"), ("claims", i)
        shown = ctype if ctype in ENUM_CLAIM_TYPE else "unknown"
        evidence = any(isinstance(c.get(k), list) and len(c.get(k)) > 0
                       for k in ("data_refs", "reference_ids", "derivation_ids", "supports"))
        if not evidence:
            out.append(_finding("CLM-NO-EVIDENCE", base, id=cid, type=shown))
        if ctype in ("interpretation", "recommendation") and c.get("review_status", "pending") == "pending":
            out.append(_finding("CLM-REVIEW-PENDING", base + ("review_status",), id=cid, type=shown))
    _item_defaults(doc, "claims", [
        ("type", "unknown", lambda it: True),
        ("review_status", "pending", lambda it: it.get("type") in ("interpretation", "recommendation")),
    ], out, defaults)
    # derivaciones
    if isinstance(doc.get("derivations"), list) and doc["derivations"]:
        out.append(_finding("DER-NOT-RECALCULATED", ("derivations",)))
    # decisiones
    for i, dec in enumerate(_list(doc.get("decisions"))):
        if not isinstance(dec, dict):
            continue
        did, base = _safe(dec.get("id")), ("decisions", i)
        dpath = dec.get("path")
        if isinstance(dpath, str) and re.fullmatch(DECISION_PATH_PATTERN, dpath) and not _resolve_path(doc, dpath):
            out.append(_finding("DEC-PATH-UNRESOLVED", base + ("path",), id=did))
        if dec.get("status", "pending") == "pending":
            target = _safe(dpath, 60) if isinstance(dpath, str) else "?"
            out.append(_finding("DEC-PENDING", base, id=did, target=target))
    # formatos y capacidades
    outputs = doc.get("outputs")
    raw = outputs.get("formats") if isinstance(outputs, dict) else None
    explicit, seen = [], set()
    if isinstance(raw, list):
        for i, f in enumerate(raw):
            if f in ENUM_FORMAT:
                if f in seen:
                    out.append(_finding("OUT-DUPLICATE-FORMAT", ("outputs", "formats", i), format=f))
                else:
                    seen.add(f)
                    explicit.append(f)
    if raw is None or (isinstance(raw, list) and len(raw) == 0):
        if "outputs" not in doc or isinstance(outputs, dict):
            out.append(_finding("CTR-DEFAULT-FORMATS", ("outputs", "formats")))
            defaults.append({"scope": "$.outputs", "field": "formats", "value": list(DEFAULT_FORMATS), "count": 1})
    if "pdf" in explicit:
        out.append(_finding("OUT-PDF-NO-ENGINE", ("outputs", "formats")))
    if "html" in explicit:
        out.append(_finding("OUT-HTML-NOT-IMPLEMENTED", ("outputs", "formats")))
    return defaults, explicit


# --- Resultado --------------------------------------------------------------------------------
def _effective(doc, explicit):
    locale = doc.get("locale")
    if "locale" not in doc or (isinstance(locale, dict) and "language" not in locale):
        lang = DEFAULT_LANGUAGE
    else:
        lang = _g(locale, "language")
        lang = lang if isinstance(lang, str) and re.fullmatch(LANG_PATTERN, lang) else None
    outputs = doc.get("outputs")
    raw = outputs.get("formats") if isinstance(outputs, dict) else None
    formats = explicit if explicit else (list(DEFAULT_FORMATS) if raw is None or raw == [] else [])
    return {"language": lang, "formats": formats}


def _make_result(findings, effective=None, defaults=None, explicit=None, version=CONTRACT_VERSION):
    findings = sorted(findings, key=_sort_key)
    errors = sum(1 for f in findings if f["severity"] == "ERROR")
    warnings = sum(1 for f in findings if f["severity"] == "WARNING")
    infos = sum(1 for f in findings if f["severity"] == "INFO")
    layers = {"estructura": 0, "referencias": 0, "coherencia": 0, "advertencias": 0}
    for f in findings:
        layers[layer_of(f["code"])] += 1
    blocking = sorted({f["code"] for f in findings if f["action_required"]})
    if errors:
        state = "not_evaluable"
    elif blocking:
        state = "pending_actions"
    else:
        state = "pending_human_approval"
    requested = set(explicit or [])
    return {
        "validator": {"name": VALIDATOR_NAME, "version": VALIDATOR_VERSION},
        "contract": {"name": CONTRACT_NAME, "version": version},
        "structure": {"valid": errors == 0, "errors": errors, "warnings": warnings, "infos": infos},
        "by_layer": layers,
        "delivery_readiness": {"state": state, "approved": False, "blocking_codes": blocking,
                               "note": READINESS_NOTE},
        "effective": effective if effective is not None else {"language": None, "formats": []},
        "capabilities": {k: {"status": v, "requested": k in requested} for k, v in sorted(CAPABILITY_STATUS.items())},
        "defaults_applied": defaults or [],
        "findings": findings,
    }


def validate_document(doc):
    """Valida un documento ya cargado (no lo modifica). Devuelve el resultado completo."""
    if not isinstance(doc, dict):
        return _make_result([_finding("STR-ROOT-TYPE")] + _check_limits(doc))
    limits = _check_limits(doc)
    if limits:
        return _make_result(limits)
    findings = []
    declared = doc.get("schema_version")
    version = declared if declared in SUPPORTED_VERSIONS else CONTRACT_VERSION
    _check_node(doc, _spec_for(version), (), findings, version)
    if declared not in SUPPORTED_VERSIONS and isinstance(declared, str):
        findings[:] = [f for f in findings if f["code"] != "STR-VERSION"]
        findings.append(_finding("STR-VERSION", ("schema_version",), expected=" o ".join(SUPPORTED_VERSIONS)))
    ids = _collect_ids(doc, findings)
    _check_references(doc, ids, findings, REF_FIELDS_V02 if version == CONTRACT_VERSION_V02 else REF_FIELDS)
    _check_coherence(doc, ids, findings)
    if version == CONTRACT_VERSION_V02:
        _check_result_links(doc, ids, findings)
    defaults, explicit = _check_advisories(doc, findings)
    return _make_result(findings, _effective(doc, explicit), defaults, explicit, version)


class _BadConstant(ValueError):
    pass


def _scan_depth(text):
    """Profundidad máxima de anidamiento, sin recursión y respetando cadenas JSON."""
    depth = best = 0
    in_str = esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "[{":
            depth += 1
            if depth > best:
                best = depth
                if best > MAX_DEPTH:
                    return best
        elif ch in "]}":
            depth = depth - 1 if depth > 0 else 0
    return best


def validate_bytes(raw):
    """Valida bytes JSON UTF-8. Nunca lanza excepciones por contenido de la entrada."""
    if len(raw) > MAX_BYTES:
        return _make_result([_finding("LIM-SIZE", (), max=MAX_BYTES)])
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return _make_result([_finding("STR-ENCODING")])
    if _scan_depth(text) > MAX_DEPTH:
        return _make_result([_finding("LIM-DEPTH", (), max=MAX_DEPTH)])
    dups = []

    def hook(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                dups.append(k)
            d[k] = v
        return d

    def bad_constant(name):
        raise _BadConstant(name)

    try:
        doc = json.loads(text, object_pairs_hook=hook, parse_constant=bad_constant)
    except _BadConstant:
        return _make_result([_finding("STR-JSON-CONSTANT")])
    except json.JSONDecodeError as exc:
        return _make_result([_finding("STR-JSON", (), line=exc.lineno, col=exc.colno)])
    except RecursionError:
        return _make_result([_finding("LIM-DEPTH", (), max=MAX_DEPTH)])
    except ValueError:
        return _make_result([_finding("STR-JSON-VALUE")])
    result = validate_document(doc)
    if dups:
        extra = _finding("STR-DUP-KEY", (), key=_safe(dups[0]))
        findings = sorted(result["findings"] + [extra], key=_sort_key)
        return _rebuild(result, findings)
    return result


def _rebuild(result, findings):
    return _make_result(findings, result["effective"], result["defaults_applied"],
                        [k for k, v in result["capabilities"].items() if v["requested"]])


def validate_text(text):
    return validate_bytes(text.encode("utf-8"))


# --- Presentación y CLI -------------------------------------------------------------------------
def render_text(result):
    s, r = result["structure"], result["delivery_readiness"]
    lines = [
        "Validación de %s v%s (%s %s)" % (result["contract"]["name"], result["contract"]["version"],
                                          result["validator"]["name"], result["validator"]["version"]),
        "Estructura: %s — %d error(es), %d advertencia(s), %d informativo(s)" % (
            "VÁLIDA" if s["valid"] else "INVÁLIDA", s["errors"], s["warnings"], s["infos"]),
        "Preparación para entrega final: %s (aprobado: no)" % STATE_ES[r["state"]],
        r["note"],
        "",
        "Hallazgos:",
    ]
    if not result["findings"]:
        lines.append("  (ninguno)")
    for f in result["findings"]:
        lines.append("  [%s] %s  %s" % (f["severity"], f["code"], f["path"]))
        lines.append("      %s%s" % (f["message"], "  [requiere acción]" if f["action_required"] else ""))
    lines.append("")
    eff = result["effective"]
    lines.append("Valores efectivos: idioma=%s; formatos=%s" % (eff["language"], ",".join(eff["formats"]) or "-"))
    for name, cap in result["capabilities"].items():
        lines.append("Capacidad %s: %s%s" % (name, cap["status"], " (solicitada)" if cap["requested"] else ""))
    return "\n".join(lines) + "\n"


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _UsageError(message)


def _build_parser():
    p = _Parser(prog="validate_input.py", description="Valida un contrato report-input v0.1 (solo lectura).")
    p.add_argument("file", nargs="?", help="Archivo JSON a validar, o «-» para la entrada estándar.")
    p.add_argument("--format", choices=("text", "json"), default="text", help="Formato de salida.")
    p.add_argument("--strict", action="store_true",
                   help="Devuelve 1 si la entrada es válida pero hay advertencias o acciones pendientes.")
    p.add_argument("--print-schema", action="store_true", help="Imprime el esquema JSON por la salida estándar.")
    return p


EXIT_OK, EXIT_STRICT, EXIT_INVALID, EXIT_IO, EXIT_INTERNAL = 0, 1, 2, 3, 4


def _emit(stream, text):
    """Escribe texto sin que un carácter no codificable (p. ej. un sustituto aislado) lance excepciones."""
    stream.write(text.encode("utf-8", "backslashreplace").decode("utf-8"))


def _run(argv, stdin, stdout, stderr):
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except _UsageError as exc:
        _emit(stderr, "Error de uso: %s\n" % _safe(str(exc), 200))
        return EXIT_IO
    except SystemExit as exc:
        return int(exc.code or 0)
    if args.print_schema:
        _emit(stdout, schema_text())
        return EXIT_OK
    if args.file is None:
        _emit(stderr, "Error de uso: indique un archivo JSON o «-».\n")
        return EXIT_IO
    try:
        if args.file == "-":
            raw = stdin.buffer.read(MAX_BYTES + 1)
        else:
            if not os.path.isfile(args.file):
                _emit(stderr, "No se puede leer: la ruta no es un archivo.\n")
                return EXIT_IO
            with open(args.file, "rb") as fh:
                raw = fh.read(MAX_BYTES + 1)
    except OSError:
        _emit(stderr, "No se puede leer el archivo indicado.\n")
        return EXIT_IO
    result = validate_bytes(raw)
    if args.format == "json":
        _emit(stdout, json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    else:
        _emit(stdout, render_text(result))
    if not result["structure"]["valid"]:
        return EXIT_INVALID
    if args.strict and (result["structure"]["warnings"] or result["delivery_readiness"]["blocking_codes"]):
        return EXIT_STRICT
    return EXIT_OK


def main(argv=None, stdin=None, stdout=None, stderr=None):
    """Punto de entrada de la CLI. Una excepción inesperada es un defecto del validador: se informa
    con el código 4, sin traza ni datos de entrada (las pruebas llaman a las funciones de validación
    directamente, por lo que los defectos siguen siendo detectables)."""
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    stderr = stderr if stderr is not None else sys.stderr
    try:
        return _run(argv, stdin, stdout, stderr)
    except Exception:  # noqa: BLE001 - frontera deliberada de la CLI
        try:
            _emit(stderr, "Error interno del validador (código 4). No se muestran trazas ni datos de entrada.\n")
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
