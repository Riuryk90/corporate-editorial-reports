#!/usr/bin/env python3
"""Control semántico y revisión editorial (**[EXPERIMENTAL]**, CER-MACRO-08; aprobación de tres niveles, CER-RELEASE-CLOSURE-01).

Todo texto que escribe el redactor entra en un inventario y pertenece a un canal:

- **factual**: formado solo por afirmaciones calculadas; lo redacta el motor y es lo único que figura como verificado;
- **interpretive**: lecturas, hipótesis y recomendaciones libres, ligadas a las afirmaciones que sustentan sus premisas;
- **label**: título, rótulos, temas y preguntas libres.

El canal depende de cómo está construido el texto, no de sus palabras ni de la clase que el redactor le ponga. Lo que no es
factual queda sin verificar hasta que una persona lo decide en la hoja de revisión.

La aprobación tiene tres niveles y los tres hacen falta:

1. **texto**: cada decisión se liga a la huella del texto, su evidencia completa y el método, los supuestos y los límites del
   cálculo que lo sostiene;
2. **página**: cada página se liga a la huella de lo que se ve en ella (gráficos, tablas, fotografías, textos y composición),
   calculada sobre un dibujo neutro que no depende de lo ya aceptado;
3. **versión**: la aprobación integral se liga a la huella del documento completo (datos, fuentes, páginas en su orden, estilo,
   textos y avisos).

Si algo cambia, caduca la aprobación integral y solo vuelve a pedirse lo afectado. El archivo de decisiones es un registro,
**no una firma**: las huellas detectan cambios dentro de este modelo; no prueban quién decidió ni impiden una manipulación
deliberada de archivos y código.
"""

from __future__ import annotations

import hashlib
import html
import json
import re

import claims
import geometry
import narrative
import txt_intake
from txt_intake import plain

REVIEW_VERSION = "2"
LEGACY_VERSION = "1"            # decisiones de texto sin sellar método ni toda la evidencia; sin páginas ni aprobación integral
DECISIONS = ("accept", "correct", "exclude")
PAGE_DECISIONS = ("accept", "correct")
APPROVAL = ("vigente", "caducada", "no registrada")
PENDING, ACCEPTED, CORRECT, EXCLUDED, STALE = "pendiente", "aceptada", "corregir", "excluida", "invalidada"
EDITORIAL = ("pendiente de revisión editorial", "correcciones requeridas", "aprobado por el propietario")
CHANNELS = {"factual": "Factual · calculada por el motor", "interpretive": "Interpretación · sin verificar",
            "label": "Rótulo libre · sin verificar"}

# Avisos para quien revisa: palabras que suelen esconder una afirmación factual. No rechazan nada.
_SIGNALS = (
    ("comparación o superlativo", r"\b(mas|menos)\b[^.;:]{0,30}\bque\b|\b(mayor|menor|mejor|peor|maxim\w+|minim\w+|primer[oa]?|"
     r"ultim[oa]|unic[oa]|lider\w*|encabeza\w*|supera\w*|ningun\w*|tod[oa]s?|sana|fuerte|solid\w+)\b"),
    ("dirección de un cambio", None),
    ("proximidad sin criterio declarado", r"\b(casi|cerca|apenas|practicamente|a punto de|alcanza\w*|ligeramente|levemente|"
     r"notablemente|fuertemente|con fuerza)\b"),
    ("causa o consecuencia", r"\b(porque|por eso|obliga\w*|oblig[oó]|permite|permitio|genera\w*|provoca\w*|explica\w*|gracias|debido|"
     r"a causa|consecuencia|por lo que|de ahi)\b"),
    ("certeza", r"\b(sin duda|claramente|evidente\w*|demuestra\w*|confirma\w*|seguro|siempre|nunca)\b"),
)


def signals(text: str, others: list) -> list:
    bare = plain(text)
    out = []
    for name, pattern in _SIGNALS:
        if pattern is None:
            found = narrative._UP.search(bare) or narrative._DOWN.search(bare)
        else:
            found = re.search(pattern, bare)
        if found:
            out.append(name)
    if any(plain(entity) in bare for entity in others):
        out.append("habla de otra entidad")
    return out


# ------------------------------------------------------------------------------------------------ inventario
def _entries(plan: dict, facts: dict, authored_title):
    """(clave, página de contenido o None, dónde, campo, tipo de frase, texto, premisas, excluible)."""
    def custom(figure):
        return figure["label"] if figure["label"] != facts[figure["fact"]]["label"] else ""

    if authored_title:
        yield "title", None, "Portada · título", "title", None, authored_title, [], False
    if (plan.get("cover") or {}).get("kicker"):
        yield "cover.kicker", None, "Portada · rótulo", "label", None, plan["cover"]["kicker"], [], True
    summary = plan["summary"]
    if summary:
        yield ("summary.headline", None, "Resumen · titular", "headline", None, summary["headline"], summary["basis"], False)
        for n, f in enumerate(summary["figures"], 1):
            yield f"summary.figure{n}.label", None, f"Resumen · rótulo de la cifra {n}", "label", None, custom(f), [], True
        for n, s in enumerate(summary["statements"], 1):
            yield f"summary.s{n}", None, f"Resumen · frase {n}", "statement", s["kind"], s["text"], s["support"], True
    for number, page in enumerate(plan["pages"], 1):
        key, where = f"p{number}", f"Página de contenido {number}"
        yield f"{key}.topic", number, f"{where} · tema", "label", None, page["topic"], [], True
        yield f"{key}.question", number, f"{where} · pregunta", "label", None, page["question"], [], False
        yield f"{key}.headline", number, f"{where} · titular", "headline", None, page["headline"], page["basis"], False
        yield f"{key}.lead", number, f"{where} · entradilla", "statement", "reading", page["lead"], page["basis"], True
        for n, f in enumerate(page["figures"], 1):
            yield f"{key}.figure{n}.label", number, f"{where} · rótulo de la cifra {n}", "label", None, custom(f), [], True
        for n, e in enumerate(page["exhibits"], 1):
            yield f"{key}.exhibit{n}.title", number, f"{where} · título de la exhibición {n}", "label", None, e["title"], [], True
        for n, s in enumerate(page["statements"], 1):
            yield f"{key}.s{n}", number, f"{where} · frase {n}", "statement", s["kind"], s["text"], s["support"], True
        yield f"{key}.note", number, f"{where} · nota", "statement", "reading", page["note"], page["basis"], True
    for n, c in enumerate(plan.get("coverage") or [], 1):
        answer = narrative.COVERAGE[c["status"]] + (f" · páginas de contenido {', '.join(map(str, c['pages']))}"
                                                    if c["pages"] else "")
        yield (f"coverage.{n}", None, f"Cobertura de preguntas · {n}", "label", None,
               f"«{c['question']}» — {answer}" + (f": {c['why']}" if c["why"] else ""), [], False)


def _sha(value) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _data_digest_v1(intake: dict) -> str:
    rows = sorted([o["entity"], o["indicator"], o["unit"], str(o["period"][2]), str(o["value"])] for o in intake["observations"])
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode("utf-8")).hexdigest()


def data_digest(intake: dict) -> str:
    """Huella de todos los datos: cifras, unidad, período, «mejor», fuente declarada y composiciones."""
    sources = {s["id"]: s["title"] or s["file"] for s in intake["sources"]}
    rows = sorted([o["entity"], o["indicator"], o["unit"], str(o["period"][2]), str(o["value"]), str(o.get("polarity") or ""),
                   str(sources.get(o["source"], ""))] for o in intake["observations"])
    return _sha([rows, intake.get("compositions") or []])


PROJECTIONS = ("proyección", "escenario")          # nunca se presentan como hechos


def inventory(plan: dict, facts: dict, evaluated: list, intake: dict, authored_title=None) -> list:
    """Cada texto del redactor con su canal, evidencia, operaciones, avisos y huella."""
    verified = narrative.verified_claims(facts)
    by_claim = {c["id"]: c for c in evaluated}
    sources = {s["id"]: s["title"] or s["file"] for s in intake["sources"]}
    others = [e for e in intake["entities"] if e != intake.get("focus")]
    everything, everything_v1 = data_digest(intake), _data_digest_v1(intake)

    def row(ident):
        o = intake["by_id"].get(ident)
        return None if o is None else {"indicator": o["indicator"], "entity": o["entity"], "period": str(o["period"][2]),
                                       "value": str(o["value"]), "unit": o["unit"], "source": sources.get(o["source"], "")}

    items = []
    for key, number, where, field, kind, text, premises, excludable in _entries(plan, facts, authored_title):
        if not text:
            continue
        cited = [r for r in narrative._REF.findall(text) if r in facts]
        used = list(dict.fromkeys(cited + list(premises or [])))
        channel = ("factual" if claims.only_claims(text, verified) else
                   "label" if field in ("title", "label") else "interpretive")
        operations = [{**{k: by_claim[r][k] for k in ("id", "op", "operation", "status", "text", "result", "indicator",
                                                      "entity", "period", "unit", "comparators", "polarity", "scope")},
                       **{k: by_claim[r][k] for k in ("stat", "caveats") if by_claim[r].get(k)}}
                      for r in used if r in by_claim]
        references = [{"ref": r, "label": facts[r]["label"], "value": facts[r]["text"]} for r in used if r not in by_claim]
        ids = [d for r in used for d in facts[r]["data"]]
        data = [x for x in (row(i) for i in dict.fromkeys(ids)) if x]
        shown = narrative.resolve(text, facts)
        cited_values = [[r["label"], r["value"]] for r in references]
        # la huella sella todo lo que sostiene el texto: cada operación con su método, supuestos, límites y observaciones
        sealed = ["v2", key, channel, kind, shown, [{k: v for k, v in o.items() if k != "id"} for o in operations], data,
                  cited_values, everything if channel != "factual" else None]
        legacy = [key, channel, kind, shown, [[o["text"], str(o["result"])] for o in operations], data, cited_values,
                  everything_v1 if channel != "factual" else None]
        # ¿el formato 1 sellaba todo lo que importa aquí? No si hay supuestos, límites o nota de cálculo, ni si recortaba datos.
        covered = (all(not (o.get("stat") or {}).get(k) for o in operations for k in ("assumptions", "limits", "note"))
                   and all(len(facts[r]["data"]) <= (80 if r in by_claim else 40) for r in used))
        notes = [] if channel == "factual" else signals(shown, others)
        projection = any(o["operation"] in PROJECTIONS for o in operations)
        if projection:
            notes = notes + ["proyección condicionada, no un hecho: compruebe que el supuesto es razonable"]
        items.append({"key": key, "content_page": number, "where": where, "channel": channel, "kind": kind, "text": shown,
                      **({"projection": True} if projection else {}),
                      "verdict": "verificada por cálculo" if channel == "factual" else "sin verificar",
                      "operations": operations, "references": references, "data": data,
                      "sources": sorted({d["source"] for d in data}),
                      "signals": notes, "excludable": excludable,
                      "digest": _sha(sealed),
                      "digest_v1": hashlib.sha256(json.dumps(legacy, ensure_ascii=False, default=str).encode("utf-8")).hexdigest(),
                      "covered_v1": covered, "state": PENDING, "comment": ""})
    return items


# ------------------------------------------------------------------------------------------------ páginas
_SECTION = re.compile(r'<section class="page[^"]*" data-kind="([\w-]+)"(?: data-question="(\d+)")?[^>]*>.*?</section>', re.S)
_FOLIO = re.compile(r"(<span>)\d+ / \d+(</span></div>)")          # el folio depende del total: no es contenido de la página
_PARTS = {"gráficos": re.compile(r"<svg\b[^>]*class=\"chart.*?</svg>", re.S),
          "tablas": re.compile(r"<table\b.*?</table>", re.S),
          "fotografías": re.compile(r"<figure class=\"ph\b.*?</figure>", re.S)}
_LABELS = {"cover": "Portada", "index": "Índice", "summary": "Resumen ejecutivo", "back": "Contraportada"}


def _plain_text(fragment: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", fragment).split())


def page_reviews(doc: str) -> list:
    """Una entrada por página del documento **neutro** (sin estado de aprobación): huella, partes y qué contiene."""
    pages = []
    page_format = geometry.from_document(doc)
    for number, match in enumerate(_SECTION.finditer(doc), 1):
        kind, question, section = match[1], match[2], _FOLIO.sub(r"\1\2", match[0])
        key = f"page.c{question}" if kind == "question" else f"page.{kind}"
        rest, parts = section, {}
        for name, pattern in _PARTS.items():
            parts[name] = _sha(pattern.findall(section))
            rest = pattern.sub(" ", rest)
        parts["textos"] = _sha(_plain_text(rest))
        headline = re.search(r"<h[12][^>]*>(.*?)</h[12]>", section, re.S)
        charts = re.findall(r'data-chart="([\w-]+)"', section)
        photos = re.findall(r'data-photo="([^"]+)"', section)
        contents = ([f"{len(charts)} gráfico(s): {', '.join(charts)}"] if charts else []) \
            + ([f"{section.count('<table')} tabla(s)"] if "<table" in section else []) \
            + ([f"fotografía: {', '.join(photos)}"] if photos else [])
        pages.append({"key": key, "number": number,
                      "label": f"Página de contenido {question}" if kind == "question" else _LABELS.get(kind, kind),
                      "headline": html.unescape(_plain_text(headline[1])) if headline else "", "contains": contents,
                      # fuera del predeterminado la huella liga el formato: una página aceptada en A4 no vale en otro
                      "digest": _sha(section) if page_format is None or page_format.default
                      else _sha([page_format.css_size, section]),
                      "parts": parts, "state": PENDING, "comment": "", "changed": []})
    return pages


def version_digest(intake: dict, doc: str, pages: list, items: list, warnings: list) -> str:
    """Huella de la versión completa que se aprueba: no incluye fechas, rutas, decisiones ni marcas de aprobación."""
    style = re.search(r"<title>.*?</title>\s*<style>.*?</style>", doc, re.S)
    return _sha(["cer-approval", REVIEW_VERSION, data_digest(intake), style[0] if style else "",
                 [[p["key"], p["digest"]] for p in pages], len(pages),
                 [[i["key"], i["digest"]] for i in items if i["state"] != EXCLUDED], sorted(warnings)])


# ------------------------------------------------------------------------------------------------ decisiones
_BAD_FILE = {"code": "REVIEW-FILE", "severity": "ERROR", "message": "el archivo de decisiones no es el que exporta la hoja "
             "de revisión (versión 2, o 1 de versiones anteriores, con `decision` accept, correct o exclude)"}


def _well_formed(document) -> bool:
    if not isinstance(document, dict) or document.get("review_version") not in (REVIEW_VERSION, LEGACY_VERSION):
        return False
    decisions, pages, approval = document.get("decisions"), document.get("pages"), document.get("approval")
    if not isinstance(decisions, dict) or any(not isinstance(d, dict) or d.get("decision") not in DECISIONS
                                              for d in decisions.values()):
        return False
    if pages is not None and (not isinstance(pages, dict) or any(
            not isinstance(d, dict) or d.get("decision") not in PAGE_DECISIONS for d in pages.values())):
        return False
    declared = document.get("declarations")
    if declared is not None and (not isinstance(declared, dict) or any(not isinstance(d, dict) for d in declared.values())):
        return False
    if document.get("attribution") is not None and not isinstance(document["attribution"], dict):
        return False
    return approval is None or (isinstance(approval, dict) and approval.get("decision") == "approve"
                                and isinstance(approval.get("version_digest"), str))


def declarations(document) -> dict:
    """{afirmación: supuesto declarado y confirmado por una persona}. Solo del formato 2; una declaración incompleta o sin
    confirmar no cuenta. Declarar un supuesto no lo demuestra: solo deja constancia de quién responde por él."""
    if document is None or not _well_formed(document) or document["review_version"] != REVIEW_VERSION:
        return {}
    out = {}
    for claim, d in (document.get("declarations") or {}).items():
        fields = {k: str(d.get(k) or "").strip()[:300] for k in ("population", "trial", "source")}
        if d.get("confirmed") is True and all(fields.values()):
            out[claim] = {**fields, "digest": str(d.get("digest") or "")}
    return out


def attribution(organization, focus_entity, entities: list) -> dict | None:
    """RA-07: el emisor declarado no es ninguna de las entidades analizadas. Puede ser un encargo de un tercero, pero solo
    una persona puede decirlo. {digest, organization, entities, message}, o None si no hay nada que confirmar.

    `focus_entity` (la del encargo) cuenta si los datos la nombran o si no nombran a ninguna entidad."""
    def key(value):
        return " ".join(plain(value).split())

    named = sorted(e for e in entities if e != txt_intake.OWN)
    known = {key(e) for e in named}
    if focus_entity and (not named or key(focus_entity) in known):
        known.add(key(focus_entity))
    if not organization or not known or key(organization) in known:
        return None
    analysed = named or [focus_entity]
    shown = ", ".join(f"«{e}»" for e in analysed[:6]) + (f" y {len(analysed) - 6} más" if len(analysed) > 6 else "")
    return {"digest": _sha(["attribution", organization, named, focus_entity or ""])[:16], "organization": organization,
            "entities": analysed,
            "message": f"el informe se atribuye a «{organization}», que no es ninguna de las entidades analizadas ({shown}): "
                       "la aprobación integral exige que una persona lo confirme en la hoja de revisión"}


def attribution_confirmed(document, wanted: dict | None) -> bool:
    """True solo si una persona marcó la confirmación para este emisor y estas entidades. Nada se confirma solo."""
    if not wanted or document is None or not _well_formed(document) or document["review_version"] != REVIEW_VERSION:
        return False
    given = document.get("attribution") or {}
    return given.get("confirmed") is True and given.get("digest") == wanted["digest"]


def apply(items: list, document) -> list:
    """Aplica las decisiones de texto. Devuelve hallazgos; nunca acepta nada por omisión."""
    if document is None:
        return []
    if not _well_formed(document):
        return [_BAD_FILE]
    decisions, legacy = document["decisions"], document["review_version"] == LEGACY_VERSION
    findings, keys, unsure = [], {i["key"] for i in items}, []
    for item in items:
        decision = decisions.get(item["key"])
        if decision is None:
            continue
        item["comment"] = str(decision.get("comment") or "")[:600]
        if decision.get("digest") != item["digest_v1" if legacy else "digest"]:
            item["state"] = STALE
        elif decision["decision"] == "accept":
            if legacy and not item["covered_v1"]:          # el formato 1 no sellaba método, supuestos ni toda la evidencia
                item["prior"] = "accept"
                unsure.append(item["key"])
            else:
                item["state"] = ACCEPTED
        elif decision["decision"] == "exclude" and item["excludable"]:
            item["state"] = EXCLUDED
        else:
            item["state"] = CORRECT
    stale = [i["key"] for i in items if i["state"] == STALE] + sorted(set(decisions) - keys)
    if stale:
        findings.append({"code": "REVIEW-STALE", "severity": "WARNING", "message": "decisiones que ya no valen porque cambió el "
                         f"texto, la evidencia, el método o la ubicación: {', '.join(stale[:12])}"
                         + (f" y {len(stale) - 12} más" if len(stale) > 12 else "")})
    if legacy:
        kept = sum(i["state"] in (ACCEPTED, EXCLUDED, CORRECT) for i in items)
        findings.append({"code": "REVIEW-LEGACY", "severity": "WARNING", "message": f"archivo en formato 1: {kept} decisiones de "
                         f"texto siguen valiendo; {len(unsure)} aceptaciones requieren confirmación porque aquel formato no "
                         "sellaba método, supuestos ni toda la evidencia; no registraba revisión de páginas ni aprobación "
                         "integral"})
    return findings


def apply_pages(pages: list, document) -> list:
    """Aplica las decisiones de página (solo formato 2) y señala qué parte cambió en las que ya no valen."""
    if document is None or not _well_formed(document):
        return []
    decisions = document.get("pages") or {}
    for page in pages:
        decision = decisions.get(page["key"])
        if decision is None:
            continue
        page["comment"] = str(decision.get("comment") or "")[:600]
        if decision.get("digest") == page["digest"]:
            page["state"] = ACCEPTED if decision["decision"] == "accept" else CORRECT
        else:
            before = decision.get("parts") if isinstance(decision.get("parts"), dict) else {}
            page["state"] = STALE
            page["changed"] = [name for name, digest in page["parts"].items() if before.get(name) != digest] or ["composición"]
    stale = [p for p in pages if p["state"] == STALE]
    return [{"code": "REVIEW-PAGES", "severity": "WARNING", "message": "páginas que deben volver a revisarse porque cambiaron: "
             + "; ".join(f"{p['label']} ({', '.join(p['changed'])})" for p in stale[:12])}] if stale else []


def approval_state(document, version: str) -> str:
    """«vigente» solo si la persona aprobó exactamente esta versión; un formato anterior nunca la registró."""
    if document is None or not _well_formed(document) or document["review_version"] != REVIEW_VERSION:
        return APPROVAL[2]
    approval = document.get("approval")
    if approval is None:
        return APPROVAL[2]
    return APPROVAL[0] if approval["version_digest"] == version else APPROVAL[1]


def exclude(plan: dict, facts: dict, items: list) -> None:
    """Retira del plan lo que la persona excluyó (las claves son las del plan original)."""
    gone = {i["key"] for i in items if i["state"] == EXCLUDED}
    if "cover.kicker" in gone:
        plan["cover"].pop("kicker", None)
    blocks = [("summary", plan["summary"])] if plan["summary"] else []
    blocks += [(f"p{n}", page) for n, page in enumerate(plan["pages"], 1)]
    for key, block in blocks:
        block["statements"] = [s for n, s in enumerate(block["statements"], 1) if f"{key}.s{n}" not in gone]
        for n, figure in enumerate(block["figures"], 1):
            if f"{key}.figure{n}.label" in gone:
                figure["label"] = facts[figure["fact"]]["label"]
        for n, exhibit in enumerate(block.get("exhibits", []), 1):
            if f"{key}.exhibit{n}.title" in gone:
                exhibit["title"] = ""
        for field in ("lead", "note", "topic"):
            if key != "summary" and f"{key}.{field}" in gone:
                block[field] = ""


def editorial_state(items: list, technical_ok: bool, pages: list | None = None, approval: str = APPROVAL[2],
                    blocked: bool = False) -> dict:
    """Aprobado solo si los tres niveles están completos sobre esta versión y la validación técnica se superó. `blocked`:
    queda una confirmación que solo una persona puede dar (el emisor del informe)."""
    states = (PENDING, ACCEPTED, CORRECT, EXCLUDED, STALE)
    count = {s: sum(i["state"] == s for i in items) for s in states}
    seen = {s: sum(p["state"] == s for p in pages or []) for s in states}
    if count[CORRECT] or seen[CORRECT]:
        editorial = EDITORIAL[1]
    elif (count[PENDING] or count[STALE] or not pages or seen[PENDING] or seen[STALE] or approval != APPROVAL[0]
          or not technical_ok or not items or blocked):
        editorial = EDITORIAL[0]
    else:
        editorial = EDITORIAL[2]
    return {"draft": "borrador generado",
            "technical": "validación técnica superada" if technical_ok else "validación técnica no superada",
            "editorial": editorial, "approved": editorial == EDITORIAL[2], "counts": count, "items": len(items),
            "pages": {"total": len(pages or []), **seen}, "approval": approval,
            "channels": {c: sum(i["channel"] == c for i in items) for c in CHANNELS}}


def marks(items: list) -> set:
    """Claves de texto libre del redactor: se señalan en el documento **también después de aprobar**. Aceptar un texto es
    decisión de una persona; no lo convierte en un dato calculado, y quien lee tiene que poder distinguirlos."""
    return {i["key"] for i in items if i["channel"] == "interpretive" and i["state"] != EXCLUDED}


def flag(plan: dict, items: list) -> None:
    """Señala las frases libres antes de `exclude`, que renumera las que quedan."""
    free = {i["key"] for i in items if i["channel"] == "interpretive"}
    blocks = [("summary", plan["summary"])] if plan["summary"] else []
    for key, block in blocks + [(f"p{n}", page) for n, page in enumerate(plan["pages"], 1)]:
        for n, statement in enumerate(block["statements"], 1):
            statement["free"] = f"{key}.s{n}" in free


def _asserts(text: str) -> bool:
    """¿El rótulo afirma algo? Solo sirve para señalarlo; las palabras nunca conceden ni quitan verificación."""
    return bool(signals(re.sub(r"\(?\b(menor|mayor) es mejor\b\)?", "", text), []))     # describe la regla, no afirma


def tag(plan: dict, items: list) -> list:
    """Añade ◇ al texto libre que no tiene otra marca en la página: frases, entradillas, notas y rótulos que afirman algo.
    Los titulares lo llevan por `marks`. No depende de las decisiones, salvo que lo excluido ya no está."""
    pending = {i["key"] for i in items if i["state"] != EXCLUDED
               and (i["channel"] == "label" and _asserts(i["text"])
                    or i["channel"] == "interpretive" and i["key"].endswith((".lead", ".note")))}
    out = []

    def mark(holder, field, key):
        if key in pending and holder.get(field):
            holder[field] += "\u00a0◇"
            out.append(key)

    for holder, field, key in _markable(plan):
        mark(holder, field, key)
    for block in ([plan["summary"]] if plan["summary"] else []) + plan["pages"]:
        for statement in block["statements"]:
            if statement.get("free") and statement.get("text"):
                statement["text"] += "\u00a0◇"
    return out


def _markable(plan: dict):
    """(contenedor, campo, clave) de cada texto del plan que puede llevar el signo ◇."""
    yield plan.get("cover") or {}, "kicker", "cover.kicker"
    blocks = [("summary", plan["summary"])] if plan["summary"] else []
    blocks += [(f"p{n}", page) for n, page in enumerate(plan["pages"], 1)]
    for key, block in blocks:
        if key != "summary":
            for field in ("topic", "lead", "note"):
                yield block, field, f"{key}.{field}"
        for n, figure in enumerate(block["figures"], 1):
            yield figure, "label", f"{key}.figure{n}.label"
        for n, exhibit in enumerate(block.get("exhibits", []), 1):
            yield exhibit, "title", f"{key}.exhibit{n}.title"


# ------------------------------------------------------------------------------------------------ hoja de revisión
_STYLE = """
body{font:15px/1.45 system-ui,'Segoe UI',sans-serif;margin:0;color:#15202b;background:#f4f3f0}
header{position:sticky;top:0;background:#0e2338;color:#fff;padding:12px 24px;z-index:2}
@media (max-width:700px),(max-height:520px){header{position:static}}
header h1{font-size:18px;margin:0 0 4px}header p{margin:2px 0;font-size:13px}
header .bar{display:flex;flex-wrap:wrap;gap:8px;padding-top:8px;align-items:center}
button,select,.file{font:inherit;font-size:13px;padding:5px 10px;border:1px solid #9fb1c4;border-radius:4px;background:#fff;color:#0e2338;cursor:pointer}
main{max-width:980px;margin:0 auto;padding:16px 24px 60px}
h2{font-size:15px;margin:26px 0 8px;border-bottom:2px solid #0e2338;padding-bottom:4px}
article{background:#fff;border:1px solid #d9d5cc;border-left:5px solid #9aa5b1;border-radius:4px;padding:12px 16px;margin:10px 0}
article.factual{border-left-color:#2f6f4f}article.interpretive{border-left-color:#b4762a}article.label{border-left-color:#7a6fa8}
article.page{border-left-color:#0e2338}
.meta{font-size:12px;color:#5a6673;display:flex;flex-wrap:wrap;gap:4px 14px}
.text{font-size:17px;margin:8px 0;font-family:Georgia,serif}
.warn{color:#8a4b00;font-size:13px;margin:4px 0}
details{font-size:13px;margin:6px 0}table{border-collapse:collapse;width:100%;margin:6px 0;font-size:12.5px}
td,th{border-bottom:1px solid #e6e2d9;padding:3px 6px;text-align:left;vertical-align:top}
fieldset{border:0;padding:0;margin:8px 0 0;display:flex;flex-wrap:wrap;gap:14px;align-items:center}
textarea{width:100%;box-sizing:border-box;font:inherit;font-size:13px;margin-top:6px}
.state{font-weight:700}
.diff{color:#0e2338;font-weight:700;font-size:13px;margin:4px 0}.was{color:#5a6673;font-size:13px;margin:3px 0}
article input[type=text]{display:block;width:100%;box-sizing:border-box;margin:.3rem 0;padding:.35rem;font:inherit}
"""

def differences(items: list, previous, notes) -> list:
    """Marca cada texto frente a una revisión anterior (`change`, texto de entonces y nota del redactor) y devuelve las
    decisiones de entonces cuyo texto ya no está. No decide nada: el estado sigue saliendo de `apply`."""
    before = previous.get("decisions", {}) if isinstance(previous, dict) else {}
    notes = notes if isinstance(notes, dict) else {}
    for item in items:
        old, note = before.get(item["key"]), notes.get(item["key"]) or {}
        item["change"] = ("" if previous is None else "nueva" if old is None else
                          "cambió" if item["state"] == STALE else "corrección pendiente" if item["state"] == CORRECT
                          else "sin cambios")
        item["was"] = {"text": str(note.get("before") or ""), "note": str(note.get("note") or ""),
                       "decision": str((old or {}).get("decision") or ""), "comment": str((old or {}).get("comment") or "")}
    keys = {i["key"] for i in items}
    return [{"key": k, "decision": str(d.get("decision") or ""), "comment": str(d.get("comment") or ""),
             "text": str((notes.get(k) or {}).get("before") or ""), "note": str((notes.get(k) or {}).get("note") or "")}
            for k, d in before.items() if k not in keys]


_SCRIPT = """
'use strict';
const data = JSON.parse(document.getElementById('data').textContent);
const chosen = {}, pages = {};
let approved = data.approval === 'vigente';
const verbs = {accept: 'aceptada', correct: 'pidió corrección', exclude: 'excluida', '': 'sin decisión'};
data.items.forEach(i => { const d = {aceptada: 'accept', corregir: 'correct', excluida: 'exclude'}[i.state];
  // un comentario sobre un texto que ya cambió no se vuelve a exportar como si fuera del nuevo: se muestra aparte
  chosen[i.key] = {decision: d || null, comment: i.state === 'invalidada' ? '' : i.comment || ''}; });
data.page_reviews.forEach(g => { pages[g.key] = {decision: {aceptada: 'accept', corregir: 'correct'}[g.state] || null,
  comment: g.state === 'invalidada' ? '' : g.comment || ''}; });
const el = (tag, attrs, ...kids) => { const n = document.createElement(tag);
  Object.entries(attrs || {}).forEach(([k, v]) => { if (k === 'class') n.className = v; else n.setAttribute(k, v); });
  kids.forEach(k => n.append(k instanceof Node ? k : document.createTextNode(k))); return n; };
const table = (heads, rows) => el('table', {}, el('tr', {}, ...heads.map(h => el('th', {}, h))),
  ...rows.map(r => el('tr', {}, ...r.map(c => el('td', {}, c === null || c === undefined ? '—' : String(c))))));

function card(i) {
  const head = el('div', {class: 'meta'}, el('span', {}, i.where), el('span', {}, data.pages[i.key] || ''),
    el('span', {}, data.channels[i.channel]), el('span', {}, i.kind ? 'Tipo: ' + data.kinds[i.kind] : ''),
    el('span', {}, 'Veredicto del motor: ' + i.verdict), el('span', {class: 'state'}, 'Revisión: ' + i.state));
  const box = el('article', {class: i.channel, 'data-key': i.key}, head, el('p', {class: 'text'}, i.text));
  if (i.change && i.change !== 'sin cambios') box.append(el('p', {class: 'diff'}, 'Respecto de su revisión: ' + i.change));
  const was = i.was || {};
  if (was.text && was.text !== i.text) box.append(el('p', {class: 'was'}, 'Antes: ' + was.text));
  if (was.comment) box.append(el('p', {class: 'was'}, 'Su comentario anterior (' + verbs[was.decision] + '): ' + was.comment));
  if (was.note) box.append(el('p', {class: 'was'}, 'Qué se hizo (nota del redactor): ' + was.note));
  if (i.evidence) box.append(el('p', {class: 'was'}, 'Para revisar con la evidencia: ' + i.evidence));
  if (i.signals.length) box.append(el('p', {class: 'warn'}, 'Conviene comprobar: ' + i.signals.join(' · ')));
  if (i.state === 'invalidada') box.append(el('p', {class: 'warn'}, 'La decisión anterior dejó de valer: cambió el texto, su evidencia o el método.'));
  if (i.prior) box.append(el('p', {class: 'warn'}, 'Usted la aceptó en un formato anterior, que no sellaba método, supuestos ni toda la evidencia: confírmela.'));
  i.operations.filter(o => o.stat).forEach(o => {                  // cómo se calculó, sin jerga innecesaria
    const s = o.stat, how = el('details', {class: 'stat'}, el('summary', {}, 'Cómo se calculó ' + o.id + ' (método y límites)'));
    how.append(el('p', {}, 'Método: ' + s.method + '. Observaciones usadas: ' + [].concat(s.n).join(' y ') + '.'));
    if (s.note) how.append(el('p', {}, 'Nota de cálculo que se imprime: ' + s.note));
    if ((s.periods || []).length && (s.observations || []).length === s.periods.length)
      how.append(table(['Período o entidad', 'Valor'], s.periods.map((p, k) => [p, String(s.observations[k]).replace('.', ',')])));
    else if ((s.observations || []).length) how.append(el('p', {}, 'Valores: ' + s.observations.map(v => String(v).replaceAll('.', ',')).join(' · ')));
    if ((s.assumptions || []).length) how.append(el('p', {}, 'Se supone: ' + s.assumptions.join('; ') + '.'));
    if ((s.limits || []).length) how.append(el('p', {class: 'warn'}, 'Límites: ' + s.limits.join('; ') + '.'));
    box.append(how); });
  const more = el('details', {}, el('summary', {}, 'Evidencia, operaciones y fuente'));
  if (i.operations.length) more.append(table(['Afirmación', 'Operación', 'Resultado', 'Estado', 'Período', 'Unidad', 'Polaridad', 'Comparadores'],
    i.operations.map(o => [o.id + ': ' + (o.text || '(sin sustento)'), o.operation, JSON.stringify(o.result), o.status, o.period, o.unit,
      o.polarity || 'no declarada', (o.comparators || []).join(', ')])));
  if (i.references.length) more.append(table(['Hecho citado', 'Qué es', 'Valor'], i.references.map(r => [r.ref, r.label, r.value])));
  if (i.data.length) more.append(table(['Indicador', 'Entidad', 'Período', 'Valor', 'Unidad', 'Fuente'],
    i.data.map(d => [d.indicator, d.entity, d.period, d.value, d.unit, d.source])));
  if (!i.operations.length && !i.references.length && !i.data.length) more.append(el('p', {}, 'Sin evidencia citada.'));
  box.append(more);
  const set = el('fieldset', {});
  [['accept', 'Aceptar'], ['correct', 'Pedir corrección'], ['exclude', 'Excluir']].forEach(([v, label]) => {
    if (v === 'exclude' && !i.excludable) return;
    const input = el('input', {type: 'radio', name: i.key, value: v});
    input.checked = chosen[i.key].decision === v;
    input.addEventListener('change', () => { chosen[i.key].decision = v; summary(); });
    set.append(el('label', {}, input, ' ' + label)); });
  box.append(set);
  const note = el('textarea', {rows: '2', placeholder: 'Comentario (qué corregir)', 'aria-label': 'Comentario'});
  note.value = chosen[i.key].comment;
  note.addEventListener('input', () => { chosen[i.key].comment = note.value; });
  box.append(note);
  return box;
}

// ---- emisor que no es ninguna entidad analizada: solo una persona puede confirmarlo --------------------------------
let attributed = !!data.attribution && data.attribution.confirmed;
const attributionOk = () => !data.attribution || attributed;

function attribution() {
  const main = document.getElementById('attribution');
  main.textContent = '';
  if (!data.attribution) return;
  const ok = el('input', {type: 'checkbox', id: 'attributed'});
  ok.checked = attributed;
  ok.addEventListener('change', () => { attributed = ok.checked; approved = false; closing(); summary(); });
  main.append(el('h2', {}, 'Emisor del informe'), el('article', {class: 'page', 'data-attribution': ''},
    el('p', {class: 'text'}, 'El informe se presenta como de «' + data.attribution.organization + '».'),
    el('p', {}, 'Entidades analizadas: ' + data.attribution.entities.join(', ') + '.'),
    el('p', {class: 'warn'}, 'No coinciden. Puede ser un encargo legítimo; confírmelo solo si lo sabe.'),
    el('label', {}, ok, ' Confirmo que este emisor corresponde a un informe sobre estas entidades')));
}

// ---- supuestos que el motor no puede comprobar: sin declaración no hay intervalos ni valores p --------------------
const declared = {};
data.assumptions.forEach(a => { declared[a.claim] = a.declared ? Object.assign({confirmed: true}, a.declared)
  : {population: '', trial: '', source: '', confirmed: false}; });
const FIELDS = [['population', 'Población o proceso al que se refiere'], ['trial', 'Qué es una observación o un caso'],
  ['source', 'De dónde sale que son independientes']];
const complete = d => d.confirmed && FIELDS.every(([k]) => d[k].trim());

function assumptions() {
  const main = document.getElementById('assumptions');
  main.textContent = '';
  if (!data.assumptions.length) return;
  main.append(el('h2', {}, 'Supuestos que solo una persona puede declarar'), el('p', {}, 'El motor no puede comprobar que '
    + 'las observaciones sean independientes: sin su declaración no informa intervalos ni valores p. Declare solo lo que '
    + 'sepa; declararlo no lo demuestra. Si declara algo aquí, exporte, reconstruya el informe y revise el texto nuevo.'));
  data.assumptions.forEach(a => {
    const d = declared[a.claim], box = el('article', {class: 'page', 'data-assumption': a.claim},
      el('p', {class: 'text'}, a.claim + ': ' + a.about));
    if (a.stale) box.append(el('p', {class: 'warn'}, a.stale + '.'));
    if ((a.scope || []).length) box.append(el('p', {}, 'Lo que usted declara se refiere exactamente a esto; si algo cambia, '
      + 'la declaración deja de valer:'), table(['Qué', 'Detalle'], a.scope));
    FIELDS.forEach(([k, label]) => {
      const field = el('input', {type: 'text', maxlength: '300', 'aria-label': label, placeholder: label});
      field.value = d[k];
      field.addEventListener('input', () => { d[k] = field.value; });
      box.append(field); });
    const ok = el('input', {type: 'checkbox'});
    ok.checked = d.confirmed;
    ok.addEventListener('change', () => { d.confirmed = ok.checked; });
    box.append(el('label', {}, ok, ' Lo declaro como supuesto de este informe'));
    main.append(box); });
}

// Pide atención: decisión caducada, o texto sin verificar con un aviso o una objeción de la evidencia. Solo ordena la
// revisión: no decide nada ni cambia qué significa cada decisión.
const urgent = i => i.state === 'invalidada' || !!i.projection
  || (i.channel !== 'factual' && (i.signals.length > 0 || !!i.evidence));
const section = i => i.where.split(' · ')[0];
const open_ = list => list.filter(i => !chosen[i.key].decision).length;

// ---- nivel 2: cada página tal como se ve; nivel 3: la versión completa ----------------------------------------------
const pagesLeft = () => data.page_reviews.filter(g => !pages[g.key].decision).length;
const everythingDecided = () => !open_(data.items) && !pagesLeft() && attributionOk()
  && data.items.every(i => chosen[i.key].decision !== 'correct' && chosen[i.key].decision !== 'exclude' || i.state === 'excluida')
  && data.page_reviews.every(g => pages[g.key].decision === 'accept');

function pageCard(g) {
  const head = el('div', {class: 'meta'}, el('span', {}, 'Página impresa ' + g.number), el('span', {}, g.label),
    el('span', {class: 'state'}, 'Revisión: ' + g.state));
  const box = el('article', {class: 'page', 'data-page': g.key}, head, el('p', {class: 'text'}, g.headline || g.label));
  if (g.contains.length) box.append(el('p', {class: 'was'}, 'Contiene: ' + g.contains.join(' · ')));
  if (g.state === 'invalidada') box.append(el('p', {class: 'warn'}, 'Cambió desde que la revisó: ' + g.changed.join(', ') + '.'));
  box.append(el('p', {}, el('a', {href: 'report.pdf#page=' + g.number, target: '_blank', rel: 'noopener'}, 'Ver en report.pdf'),
    ' · ', el('a', {href: 'report.html', target: '_blank', rel: 'noopener'}, 'Ver en report.html')));
  const set = el('fieldset', {});
  [['accept', 'Acepto la página tal como se ve'], ['correct', 'Pedir corrección']].forEach(([v, label]) => {
    const input = el('input', {type: 'radio', name: g.key, value: v});
    input.checked = pages[g.key].decision === v;
    input.addEventListener('change', () => { pages[g.key].decision = v; approved = false; summary(); });
    set.append(el('label', {}, input, ' ' + label)); });
  box.append(set);
  const note = el('textarea', {rows: '2', placeholder: 'Comentario sobre la página', 'aria-label': 'Comentario de página'});
  note.value = pages[g.key].comment;
  note.addEventListener('input', () => { pages[g.key].comment = note.value; });
  box.append(note);
  return box;
}

function closing() {
  const main = document.getElementById('closing');
  main.textContent = '';
  main.append(el('h2', {}, 'Páginas y componentes visuales'));
  main.append(el('p', {}, 'Revise cada página en el PDF: gráficos, tablas, fotografías, notas y composición. La aceptación '
    + 'de un texto no acepta el dibujo que lo acompaña.'));
  data.page_reviews.forEach(g => main.append(pageCard(g)));
  main.append(el('h2', {}, 'Aprobación de esta versión'));
  if (data.approval === 'caducada') main.append(el('p', {class: 'warn'}, 'Su aprobación anterior caducó: el documento cambió. '
    + 'Revise solo lo que aparece como invalidado o sin decidir y apruebe de nuevo.'));
  if (data.warnings.length) main.append(el('p', {class: 'warn'}, 'Avisos que acepta con esta versión:'),
    el('ul', {}, ...data.warnings.map(w => el('li', {}, w))));
  main.append(el('p', {}, 'Huella de la versión: ' + data.version_digest.slice(0, 16) + '…'));
  const input = el('input', {type: 'checkbox', id: 'approve'});
  input.checked = approved;
  input.addEventListener('change', () => { approved = input.checked; });
  main.append(el('fieldset', {}, el('label', {}, input, ' Apruebo esta versión completa tal como se ve')),
    el('p', {id: 'why', class: 'was'}, ''));
}

function summary() {
  const n = {accept: 0, correct: 0, exclude: 0, none: 0};
  data.items.forEach(i => { n[chosen[i.key].decision || 'none']++; });
  document.getElementById('count').textContent = 'Textos sin decidir: ' + n.none + ' (piden atención: '
    + open_(data.items.filter(urgent)) + ') · aceptados: ' + n.accept + ' · a corregir: ' + n.correct
    + ' · excluidos: ' + n.exclude + ' · páginas sin revisar: ' + pagesLeft();
  const box = document.getElementById('approve');
  if (box) {
    const ready = everythingDecided();
    box.disabled = !ready;
    if (!ready) { box.checked = false; approved = false; }
    document.getElementById('why').textContent = ready ? '' : 'Podrá aprobar cuando todos los textos y páginas estén '
      + 'aceptados' + (attributionOk() ? '' : ' y confirme el emisor del informe') + '. Si pide corregir o excluye algo, '
      + 'primero hay que reconstruir el informe.';
  }
  document.querySelectorAll('h2[data-group]').forEach(h => {
    const name = h.getAttribute('data-group'), left = open_(data.items.filter(i => section(i) === name));
    h.textContent = name + (left ? ' · ' + left + ' sin decidir' : ' · decidido'); });
}

function draw() {
  const filter = document.getElementById('filter').value, main = document.getElementById('list');
  main.textContent = '';
  let group = null;
  data.items.filter(i => filter === 'all' || (filter === 'priority' ? urgent(i) && !chosen[i.key].decision
    : filter === 'open' ? !chosen[i.key].decision
    : filter === 'changed' ? i.change !== 'sin cambios' : i.channel === filter)).forEach(i => {
    const name = section(i);
    if (name !== group) { group = name; main.append(el('h2', {'data-group': name}, name)); }
    main.append(card(i)); });
  closing();
  summary();
}

function bulk(channel) {
  data.items.filter(i => i.channel === channel && !i.signals.length && !i.evidence && !chosen[i.key].decision)
    .forEach(i => { chosen[i.key].decision = 'accept'; });
  draw();
}

document.getElementById('filter').addEventListener('change', draw);
document.getElementById('bulk-factual').addEventListener('click', () => bulk('factual'));
document.getElementById('bulk-label').addEventListener('click', () => bulk('label'));
document.getElementById('export').addEventListener('click', () => {
  const decisions = {}, reviewed = {};
  data.items.forEach(i => { const c = chosen[i.key];
    if (c.decision) decisions[i.key] = {decision: c.decision, digest: i.digest, comment: c.comment}; });
  data.page_reviews.forEach(g => { const c = pages[g.key];
    if (c.decision) reviewed[g.key] = {decision: c.decision, digest: g.digest, parts: g.parts, comment: c.comment}; });
  const stated = {};
  data.assumptions.forEach(a => { const d = declared[a.claim];
    if (complete(d)) stated[a.claim] = {digest: a.digest, population: d.population, trial: d.trial, source: d.source,
      confirmed: true}; });
  const out = JSON.stringify({review_version: data.version, data_digest: data.data_digest, decisions: decisions,
    declarations: stated, attribution: data.attribution && attributed ? {digest: data.attribution.digest, confirmed: true} : null,
    pages: reviewed, approval: approved && everythingDecided() ? {decision: 'approve', version_digest: data.version_digest}
    : null}, null, 1);
  const link = el('a', {download: 'decisiones.json'});
  link.href = URL.createObjectURL(new Blob([out], {type: 'application/json'}));
  document.body.append(link); link.click(); link.remove();
});
document.getElementById('load').addEventListener('change', event => {
  const file = event.target.files[0]; if (!file) return;
  file.text().then(text => { const doc = JSON.parse(text); let stale = 0, confirm = 0;
    const old = doc.review_version === '1';
    data.items.forEach(i => { const d = (doc.decisions || {})[i.key];
      if (!d) return;
      if (d.digest !== (old ? i.digest_v1 : i.digest)) { stale++; return; }
      if (old && d.decision === 'accept' && !i.covered_v1) { confirm++; return; }
      chosen[i.key] = {decision: d.decision, comment: d.comment || ''}; });
    data.page_reviews.forEach(g => { const d = (doc.pages || {})[g.key];
      if (!d) return;
      if (d.digest !== g.digest) { stale++; return; }
      pages[g.key] = {decision: d.decision, comment: d.comment || ''}; });
    let lost = 0;
    data.assumptions.forEach(a => { const d = (doc.declarations || {})[a.claim];
      if (d && d.digest === a.digest) declared[a.claim] = {population: d.population || '', trial: d.trial || '',
        source: d.source || '', confirmed: d.confirmed === true};
      else if (d) lost++; });
    assumptions();
    if (data.attribution && doc.attribution) {
      if (doc.attribution.digest === data.attribution.digest) attributed = doc.attribution.confirmed === true;
      else stale++;
    }
    attribution();
    approved = !!doc.approval && doc.approval.version_digest === data.version_digest;
    draw();
    if (lost) alert(lost + ' declaraciones de independencia no se cargaron: cambió lo declarado (conceptos, universo, cifras '
      + 'o fuente) o se sellaron con un formato anterior. Vuelva a declararlas.');
    if (stale) alert(stale + ' decisiones no se cargaron: cambió el texto, la evidencia o la página.');
    if (confirm) alert(confirm + ' aceptaciones del formato anterior deben confirmarse.'); })
    .catch(() => alert('No es un archivo de decisiones válido.'));
});
if (data.differential) document.getElementById('filter').value = 'changed';
attribution();
assumptions();
draw();
"""


def sheet(meta: dict, items: list, evaluated: list, state: dict, intake: dict, physical: dict, questions: list,
          previous=None, notes=None, evidence=None, pages=None, version="", warnings=(), assumptions=(),
          attributed=None) -> str:
    """HTML autónomo, sin red ni dependencias. Todo el contenido llega como datos y se escribe con textContent."""
    used = {o["id"] for i in items for o in i["operations"]}
    for item in items:                  # objeciones del mapa de evidencias junto al texto que se decide
        if (evidence or {}).get(item["key"]):
            item["evidence"] = evidence[item["key"]]
    gone = differences(items, previous, notes)
    payload = {"differential": previous is not None, "version": REVIEW_VERSION, "data_digest": data_digest(intake), "items": items, "channels": CHANNELS,
               "page_reviews": pages or [], "version_digest": version, "approval": state.get("approval", APPROVAL[2]),
               "warnings": list(warnings), "assumptions": list(assumptions), "attribution": attributed,
               "kinds": {k: v[0] for k, v in narrative.KINDS.items()},
               "pages": {i["key"]: f"página impresa {physical[where]}" for i in items
                         for where in [i["content_page"] or i["key"].split(".")[0]] if where in physical}}
    blob = json.dumps(payload, ensure_ascii=False, default=str).replace("<", "\\u003c")
    esc = lambda v: (str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))
    asked = ("<h2>Preguntas de la solicitud: compruebe que el informe las responde</h2><ul>"
             + "".join(f"<li>{esc(q)}</li>" for q in questions) + "</ul>") if questions else ""
    kept = sum(i.get("change") == "sin cambios" for i in items)
    fresh = sum(i.get("change") in ("nueva", "cambió") for i in items)
    open_ = sum(i.get("change") == "corrección pendiente" for i in items)
    intro = (f'<p>Revisión diferencial: {kept} textos sin cambios conservan su decisión; {fresh} son nuevos o cambiaron; '
             f'{open_} siguen con la corrección que usted pidió, porque el texto no cambió. El filtro «Solo lo que cambió o '
             f'falta» está puesto; «Todo» muestra el informe completo.</p>') if previous is not None else ""
    if gone:
        intro += "<h2>Textos de su revisión que ya no están</h2><ul>" + "".join(
            f'<li><code>{esc(g["key"])}</code>' + (f' «{esc(g["text"])}»' if g["text"] else "")
            + (f' · su comentario: {esc(g["comment"])}' if g["comment"] else "")
            + (f' · {esc(g["note"])}' if g["note"] else "") + "</li>" for g in gone) + "</ul>"
    changed = '<option value="changed">Solo lo que cambió o falta</option>' if previous is not None else ""
    spare = [c for c in evaluated if c["id"] not in used]
    rest = ("<h2>Afirmaciones que el informe no usa</h2><table><tr><th>Id</th><th>Operación</th><th>Estado</th><th>Texto o motivo"
            "</th></tr>" + "".join(f"<tr><td>{esc(c['id'])}</td><td>{esc(c['op'])}</td><td>{esc(c['status'])}</td><td>"
                                   f"{esc(c['text'] or c['reason'])}</td></tr>" for c in spare) + "</table>") if spare else ""
    return (f'<!DOCTYPE html>\n<html lang="es"><head><meta charset="utf-8">'
            f'<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; '
            f'script-src \'unsafe-inline\'"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>Revisión · {esc(meta["title"])}</title><style>{_STYLE}</style></head>\n<body><header>'
            f'<h1>Hoja de revisión · {esc(meta["title"])}</h1><p>{esc(meta["organization"])} · {esc(state["draft"])} · '
            f'{esc(state["technical"])} · <strong>{esc(state["editorial"])}</strong></p><p id="count"></p>'
            f'<p>Solo lo «factual» está calculado. Las interpretaciones <strong>no se han comprobado</strong>: el programa solo '
            f'reconoce algunas contradicciones, así que contraste cada una con sus cifras. Seguirán marcadas con ◇ después de aprobar. '
            f'Se aprueba en tres pasos: textos, páginas y versión completa. El archivo exportado no es una firma '
            f'ni identifica a quien lo exportó.</p>'
            f'<div class="bar"><select id="filter" aria-label="Filtrar"><option value="all">Todo</option>{changed}<option value="priority">'
            f'Sin decidir que piden atención</option><option value="open">Sin decidir</option><option value="interpretive">Interpretaciones</option><option value="factual">Factual</option>'
            f'<option value="label">Rótulos</option></select><button id="bulk-factual">Aceptar lo factual sin avisos</button>'
            f'<button id="bulk-label">Aceptar rótulos sin avisos</button><button id="export">Exportar decisiones</button>'
            f'<label class="file">Cargar decisiones <input type="file" id="load" accept=".json"></label></div></header>\n'
            f'<main>{intro}{asked}<div id="attribution"></div><div id="assumptions"></div><div id="list"></div><div id="closing"></div>{rest}</main>\n<script type="application/json" id="data">{blob}</script>\n'
            f'<script>{_SCRIPT}</script>\n</body></html>\n')
