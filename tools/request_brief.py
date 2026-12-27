#!/usr/bin/env python3
"""Resumen de requisitos a partir de una solicitud en español (**[EXPERIMENTAL]**, CER-MACRO-04).

Reconoce de forma **determinista** solo parámetros explícitos (formato, número de páginas, partes del informe, política de
imágenes, dirección de estilo). No es comprensión de lenguaje natural: la interpretación de fondo corresponde al agente que
ejecute la Skill, que puede entregar el mismo resumen ya armado. Toda frase no reconocida se informa, para que nada se pierda
sin que alguien lo vea.

El título, la organización emisora y la entidad foco escritos entre «…» son **datos opacos**: nunca cambian el pedido.
"""

from __future__ import annotations

import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geometry  # noqa: E402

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
# Etiquetas de texto libre cuyo valor «…» se aparta antes de reconocer órdenes.
_FIELD = re.compile(r"(?:(?P<title>titulo|\bt[ií]tulo)|(?P<organization>\borganizaci[oó]n\s+emisora)"
                    r"|(?P<focus_entity>\b(?:entidad|banco)\s+(?:foco|propi[oa])))\s*:\s*(?=«)", re.I)
_MARK = re.compile("\x00([0-9]+)\x00")
# Orientación y tamaño solo cuentan cuando hablan de la página: «barras horizontales», «análisis vertical», «carta
# fianza» o «carta a los accionistas» no son formatos. _WAY_PAGE nombra la página; _WAY_LOOSE son formas sueltas.
_WAY = r"(vertical|horizontal|apaisad[oa])(?:es|s)?\b"
_WAY_PAGE = re.compile(r"\b(?:a[34]|carta|letter|hojas?|paginas?|informes?|reportes?|documentos?|pdf|papel)"
                       r"(?:\s+(?:comparativo|ejecutivo|corporativo|financiero|anual|mensual|trimestral|semestral))?"
                       r"[\s,]+(?:en\s+)?" + _WAY)
_WAY_LOOSE = re.compile(r"\b(?:en|orientacion|formato|posicion|sentido|hazlo|hagalo|ser|sea|salga|quede|imprimir|quiero|"
                        r"queremos|prefiero)\s*:?\s+(?:en\s+)?" + _WAY + r"|^(?:en\s+)?(vertical|horizontal)\W*$|\b(apaisad[oa])s?\b"
                        r"|\b(vertical|horizontal)(?=\s*,?\s*(?:en\s+)?(?:a[34]\b|tamano carta))")
_NOT_THE_PAGE = re.compile(r"\b(?:barras?|columnas?|grafic[oa]s?|lineas?|ejes?|etiquetas?|rotulos?|textos?|leyendas?|"
                           r"tablas?|fotos?|fotografias?|imagen(?:es)?)\b")
_SIZE = re.compile(r"\b(a[34])\b"
                   r"|\b(?:tamano|formato|hojas?|papel|paginas?)(?:\s*:)?\s+(?:tamano\s+)?(?:us\s+)?(carta|letter)\b"
                   r"(?!\s+(?:fianza|al\b|a\s+(?:los|las|la)\b))"
                   r"|\b(carta|letter)(?=\s+(?:size\b|vertical|horizontal|apaisad|o\s+a[34]\b))"
                   r"|(?:\ben|(?<=\ba4 )o|\bus)\s+(carta|letter)(?=\s*(?:$|[.,;:!?)]|y\b))|^(carta|letter)\W*$")


class BriefError(ValueError):
    pass


# Procedencia de los datos (CER-11-11): «no son ficticios» no los declara sintéticos. La negación alcanza a la palabra solo a
# través de verbos, determinantes y sustantivos de datos; «no son reales sino ficticios» sigue siendo una declaración.
_NOT_SYNTHETIC = re.compile(
    r"\b(?:no|ni|nunca|jamas|tampoco|nada|sin|ningun[oa]?)\s+"
    r"(?:(?:es|son|sea|sean|estan?|fueron|fue|se|tratan?|hay|contienen?|incluy[aen]+|incluir|use[sn]?|usar|utiliz[aor]\w*|"
    r"quiero|queremos|de|del|en|absoluto|modo|caso|un|una|unos|unas|el|la|los|las|este|estos|estas|esos|datos?|cifras?|"
    r"valores|numeros|informacion|informes?|ejemplos?|cuadros?|archivos?|rotulos?|etiquetas?|completamente|totalmente|"
    r"realmente|necesariamente)\s+)*(?:sintetic|fictici)")


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _named(pattern, s: str, loose: bool = False) -> list:
    """Palabras de formato que la frase pide para la página: ni negadas ni, en las formas sueltas, de un gráfico o una foto."""
    found = []
    for m in pattern.finditer(s):
        before = s[:m.start()]
        if re.search(r"\b(?:no|ni|sin)\s+$", before) or loose and _NOT_THE_PAGE.search(re.split(r"[,;.()]", before)[-1]):
            continue
        found.append(next(group for group in m.groups() if group))
    return found


def _set_aside(text: str) -> tuple:
    """(texto con cada «…» de campo cambiado por una marca, [(campo, «valor»)]). Admite comillas anidadas en pares; si no
    cierran, el texto queda como estaba y se lee como escrito sin comillas."""
    text = unicodedata.normalize("NFC", text).replace("\x00", "")
    kept, out, done = [], [], 0
    for m in _FIELD.finditer(text):
        if m.start() < done:                                  # una etiqueta dentro de un valor anterior también es dato
            continue
        depth = 0
        for quote in re.finditer("[«»]", text[m.end():]):
            depth += 1 if quote[0] == "«" else -1
            if not depth:
                end = m.end() + quote.end()
                out += [text[done:m.end()], f"\x00{len(kept)}\x00"]
                kept.append((m.lastgroup, text[m.end():end]))
                done = end
                break
    return "".join(out) + text[done:], kept


_ASKED = r"(?:donde|por que|que|cuant[oa]s?|como|quien(?:es)?|cual(?:es)?|cuando)"
_NAMED_SELF = re.compile(r"^(?:Somos|Soy de|Represento a)\s+(?:la |el )?(?P<name>[A-ZÁÉÍÓÚÑ][^.,;:!?«»]{2,70}?)\s*(?=[.,;:!?]|$)")


def sub_questions(question: str) -> list:
    """«Dígannos dónde lideramos, por qué subió X y qué hacer» son tres preguntas. La frase original no se cambia."""
    plain = _plain(question)
    if len(plain) != len(question):
        return [question]
    cuts = [m.end() for m in re.finditer(rf"(?:,\s*(?:y\s+)?|\s+y\s+|;\s*)(?={_ASKED}\b)", plain)]
    if not cuts:
        return [question]
    first = re.search(rf"\b{_ASKED}\b", plain)
    starts = [first.start() if first and first.start() < cuts[0] else 0, *cuts]
    ends = [*cuts, len(question)]
    parts = [re.sub(r"(?:,?\s+y|[,;])?\s*$", "", question[a:b]).strip(" .¿?") for a, b in zip(starts, ends)]
    return [p[:1].upper() + p[1:] for p in parts if p]


def interpret(text: str) -> dict:
    """Resumen de requisitos + qué frases se reconocieron, cuáles no y qué falta preguntar."""
    brief = dict(DEFAULTS, avoid_imagery=[], imagery_hints=[], questions=[], user_questions=[])
    stated, unrecognized, sizes, denied = {}, [], set(), False
    text, kept = _set_aside(text)
    sentences = [s.strip(" -•\t") for s in re.split(r"(?<=[.!?])\s+|\n{2,}|\n(?=[-•])", text) if s.strip(" -•\t\n")]

    def set_(key, value):
        brief[key] = value
        stated[key] = value

    def shown(part):                                                     # la frase tal como se escribió
        return " ".join(_MARK.sub(lambda m: kept[int(m[1])][1], part).split())

    for raw in sentences:
        s = _plain(" ".join(raw.split()))
        before = dict(stated)
        fields = [(key, " ".join(value[1:-1].split())) for key, value in (kept[int(i)] for i in _MARK.findall(raw))]
        if (who := _NAMED_SELF.match(" ".join(raw.split()))) and not brief["organization"]:
            set_("organization", who["name"].strip())
        hint = re.match(r"^([^:]{4,40}):\s*(.{4,80}?)\.?$", " ".join(raw.split()))
        if hint and stated.get("imagery") and not re.search(r"entidad|banco|titulo|organizacion|periodo", _plain(hint[1])):
            brief["imagery_hints"].append({"concept": shown(hint[1]), "image": shown(hint[2])})  # ejemplo «concepto: imagen»
            stated["imagery_hints"] = brief["imagery_hints"]
            continue
        if "benchmark" in s or "comparativo" in s:
            set_("report_type", "benchmark")
        if re.search(r"\bbanc(o|os|a|ario|arios)\b", s):
            set_("sector", "banca")
        for word in _named(_WAY_PAGE, s) + _named(_WAY_LOOSE, s, loose=True):
            if word == "vertical" or brief["orientation"] == "landscape":      # lo no admitido no se pisa: se declara
                set_("orientation", "portrait" if word == "vertical" else "landscape")
        for word in _named(_SIZE, s):
            size = "Letter" if word in ("carta", "letter") else word.upper()
            sizes.add(size)
            if size != "A4" or brief["page_size"] == "A4":
                set_("page_size", size)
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
            brief["user_questions"].append(shown(raw))
            stated["user_questions"] = brief["user_questions"]
        if re.search(r"\d{1,3}\s*%.*\d{1,3}\s*%", s) and re.search(r"direccion|estilo|editorial", s):
            set_("style_direction", shown(raw))
        if m := re.search(r"(?:titulo|\bt[ií]tulo)\s*:\s*[«\"]?\s*([^»\".\x00\s][^»\".\x00]*)", raw, re.I):
            set_("title", m[1].strip())
        if m := re.search(r"(?:entidad|banco) (?:foco|propi[oa])\s*:\s*([^.;\x00\s][^.;\x00]*)", raw, re.I):
            set_("focus_entity", m[1].strip())
        for key, value in fields:                                  # el valor delimitado manda sobre la lectura libre
            if value:
                set_(key, value)
        if "sintetic" in s or "fictici" in s:
            denied = denied or bool(_NOT_SYNTHETIC.search(s))          # quien lo niega una vez, manda
            set_("synthetic", not denied)
        topic = re.search(r"reporte|informe|grafico|tabla|limpio|claro|periodo|organizar|logotipo|titulo|resumen|proporcion|"
                          r"^por ejemplo", s)
        if stated == before and not topic and not any(value for _key, value in fields):
            unrecognized.append(shown(raw))
    out = _finish(brief, stated, unrecognized)
    if len(sizes) > 1 and geometry.get(out["brief"]["page_size"], out["brief"]["orientation"]):     # no se elige en silencio
        out["problems"].append("La solicitud nombra más de un tamaño de página: indique solo uno.")
    return out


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
    size = str(brief["page_size"]).lower()
    brief["page_size"] = {"carta": "Letter", "letter": "Letter", "a4": "A4", "a3": "A3"}.get(size, brief["page_size"])
    if geometry.get(brief["page_size"], brief["orientation"]) is None:
        problems.append("Ese formato de página no está disponible: los informes por preguntas están preparados y probados "
                        f"solo en {geometry.labels()}.")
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
