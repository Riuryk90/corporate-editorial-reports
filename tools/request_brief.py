#!/usr/bin/env python3
"""Resumen de requisitos a partir de una solicitud en español (**[EXPERIMENTAL]**, CER-MACRO-04).

Reconoce de forma **determinista** solo parámetros explícitos (formato, número de páginas, partes del informe, política de
imágenes, dirección de estilo). No es comprensión de lenguaje natural: la interpretación de fondo corresponde al agente que
ejecute la Skill, que puede entregar el mismo resumen ya armado. Toda frase no reconocida se informa, para que nada se pierda
sin que alguien lo vea.
"""

from __future__ import annotations

import re
import unicodedata

BRIEF_VERSION = "0.1"
MAX_CONTENT_PAGES = 16
DEFAULTS = {"report_type": "benchmark", "sector": None, "orientation": "landscape", "page_size": "A4", "content_pages": None,
            "cover": True, "back_cover": True, "executive_index": True, "periods": 2, "compare": None, "imagery": "conceptual",
            "avoid_imagery": [], "imagery_hints": [], "title": None, "organization": None, "focus_entity": None, "audience": None,
            "style_direction": None, "questions": [], "synthetic": False, "confidentiality": "confidential",
            "user_questions": [],          # lo que la persona quiere saber, tal como lo pidió
            "photography": None,           # preferencia fotográfica: institucional · premium · visual
            "chart_style": None}           # lenguaje de los gráficos: classic · editorial · premium
PHOTOGRAPHY = ("institucional", "premium", "visual")
CHART_STYLES = {"clasico": "classic", "sobrio": "editorial", "editorial": "editorial", "premium": "premium"}
_NUMBERS = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
            "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16}
_DECLINE = r"\b(?:sin|ni|no (?:incluir|incluyas|lleva|quiero|queremos|necesito|necesitamos))\s+(?:el |la |un |una )?"


class BriefError(ValueError):
    pass


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def interpret(text: str) -> dict:
    """Resumen de requisitos + qué frases se reconocieron, cuáles no y qué falta preguntar."""
    brief = dict(DEFAULTS, avoid_imagery=[], imagery_hints=[], questions=[], user_questions=[])
    stated, unrecognized = {}, []
    sentences = [s.strip(" -•\t") for s in re.split(r"(?<=[.!?])\s+|\n{2,}|\n(?=[-•])", text) if s.strip(" -•\t\n")]

    def set_(key, value):
        brief[key] = value
        stated[key] = value

    for raw in sentences:
        s = _plain(" ".join(raw.split()))
        before = dict(stated)
        hint = re.match(r"^([^:]{4,40}):\s*(.{4,80}?)\.?$", " ".join(raw.split()))
        if hint and stated.get("imagery") and not re.search(r"entidad|banco|titulo|organizacion|periodo", _plain(hint[1])):
            brief["imagery_hints"].append({"concept": hint[1].strip(), "image": hint[2].strip()})  # ejemplo «concepto: imagen»
            stated["imagery_hints"] = brief["imagery_hints"]
            continue
        if "benchmark" in s or "comparativo" in s:
            set_("report_type", "benchmark")
        if re.search(r"\bbanc(o|os|a|ario|arios)\b", s):
            set_("sector", "banca")
        if "horizontal" in s or "apaisad" in s:
            set_("orientation", "landscape")
        elif "orientacion" in s and "vertical" in s:
            set_("orientation", "portrait")
        if m := re.search(r"\b(a4|a3|carta|letter)\b", s):
            set_("page_size", "A4" if m[1] == "a4" else m[1].upper())
        if m := re.search(r"\b(\d{1,2}|" + "|".join(_NUMBERS) + r")\s+paginas(\s+de\s+contenido)?", s):
            set_("content_pages", int(m[1]) if m[1].isdigit() else _NUMBERS[m[1]])
        if m := re.search(r"graficos?(?: de)?(?: estilo)? (clasico|sobrio|editorial|premium)(?:es|s)?\b", s):
            set_("chart_style", CHART_STYLES[m[1]])
        if "portada" in s.replace("contraportada", ""):
            set_("cover", not re.search(_DECLINE + r"portada", s))
        if "contraportada" in s:
            set_("back_cover", not re.search(_DECLINE + r"contraportada", s))
        if re.search(r"\bindice(?!\s+de\s+(?!contenidos?\b))", s):      # «índice de eficiencia» es un indicador
            set_("executive_index", not re.search(_DECLINE + r"indice", s))
        if "dos periodos" in s or "2 periodos" in s:
            set_("periods", 2)
        for value in PHOTOGRAPHY:                                          # «editorial visual» ya dice la preferencia
            if re.search(r"\beditorial\s+" + value + r"\b", s):
                set_("photography", value)
        if re.search(r"imagen|fotograf|\bfotos?\b", s):
            stated["imagery"] = brief["imagery"]
            for value, pattern in (("institucional", r"institucional"),
                                   ("premium", r"mayoria de las paginas"),
                                   ("visual", r"en todas las paginas")):
                if re.search(pattern, s):
                    set_("photography", value)
            if re.search(_DECLINE + r"(?:fotografias?|fotos?|imagen(?:es)?)(?=\s*(?:$|[.,;:!)]|ni\b|por favor))", s):
                set_("imagery", "none")
            if re.search(r"evitar|sin |no usar|no incluir", s):
                avoid = [w for w, pat in (("oficina", r"oficina"), ("traje", r"traje"), ("personas", r"persona"),
                                          ("corporativa genérica", r"corporativ")) if re.search(pat, s)]
                brief["avoid_imagery"] = sorted(set(brief["avoid_imagery"]) | set(avoid))
                stated["avoid_imagery"] = brief["avoid_imagery"]
        if "pregunta" in s:
            stated["one_question_per_page"] = True
        if "¿" in raw or re.match(r"(digan(nos|me)?|dime|diga(nos|me)?|expliquen(nos|me)?|respondan)\b", s) or re.search(
                r"\b(quiero|queremos|quiere|quieren|necesito|necesitamos|necesita|me interesa|nos interesa)\s+"
                r"(saber|entender|ver|confirmar|conocer)\b", s):
            brief["user_questions"].append(" ".join(raw.split()))
            stated["user_questions"] = brief["user_questions"]
        if re.search(r"\d{1,3}\s*%.*\d{1,3}\s*%", s) and re.search(r"direccion|estilo|editorial", s):
            set_("style_direction", " ".join(raw.split()))
        if m := re.search(r"titulo\s*:\s*[«\"]?([^»\".]+)", raw, re.I):
            set_("title", m[1].strip())
        if m := re.search(r"(?:entidad|banco) (?:foco|propi[oa])\s*:\s*([^.;]+)", raw, re.I):
            set_("focus_entity", m[1].strip())
        if "sintetic" in s or "fictici" in s:
            set_("synthetic", True)
        topic = re.search(r"reporte|informe|grafico|tabla|limpio|claro|periodo|organizar|logotipo|titulo|resumen|proporcion|"
                          r"^por ejemplo", s)
        if stated == before and not topic:
            unrecognized.append(" ".join(raw.split()))
    return _finish(brief, stated, unrecognized)


def from_object(obj: dict) -> dict:
    """Resumen armado por el agente (mismas claves que DEFAULTS). Claves desconocidas: error."""
    if not isinstance(obj, dict):
        raise BriefError("el resumen de requisitos debe ser un objeto JSON")
    unknown = sorted(set(obj) - set(DEFAULTS) - {"brief_version", "purpose"})
    if unknown:
        raise BriefError("claves desconocidas: " + ", ".join(unknown[:5]))
    brief = dict(DEFAULTS, **{k: v for k, v in obj.items() if k != "brief_version"})
    return _finish(brief, {k: v for k, v in obj.items() if k != "brief_version"}, [])


def _finish(brief, stated, unrecognized) -> dict:
    problems, missing = [], []
    pages = brief["content_pages"]
    if pages is None:
        missing.append("¿Cuántas páginas de contenido necesita?")
    elif not isinstance(pages, int) or not 1 <= pages <= MAX_CONTENT_PAGES:
        problems.append(f"El número de páginas de contenido debe estar entre 1 y {MAX_CONTENT_PAGES}.")
    if brief["orientation"] != "landscape":
        problems.append("Este formato de informe solo está preparado en orientación horizontal.")
    if brief["page_size"] != "A4":
        problems.append("Este formato de informe solo está preparado en A4.")
    if brief["photography"] not in (None, *PHOTOGRAPHY):
        problems.append("La preferencia fotográfica es «institucional», «premium» o «visual».")
    if brief.get("chart_style") not in (None, "classic", "editorial", "premium"):
        problems.append("El estilo de los gráficos es «classic», «editorial» o «premium».")
    if not isinstance(brief["periods"], int) or brief["periods"] < 2:
        problems.append("Un informe comparativo necesita al menos dos períodos.")
    if brief.get("compare") is not None and (not isinstance(brief["compare"], list) or len(brief["compare"]) != 2
                                             or not all(isinstance(x, str) for x in brief["compare"])):
        problems.append("`compare` son los dos períodos a comparar, por ejemplo [\"2024\", \"2025\"].")
        brief["compare"] = None
    if not brief["organization"] and not brief["focus_entity"]:
        missing.append("¿Cuál es la organización que emite el informe (o la entidad foco)?")
    brief.setdefault("purpose", None)
    return {"version": BRIEF_VERSION, "brief": brief, "stated": sorted(stated), "assumed": sorted(set(DEFAULTS) - set(stated)),
            "unrecognized": unrecognized, "problems": problems, "questions_for_user": missing}
