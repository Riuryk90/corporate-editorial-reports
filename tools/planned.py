#!/usr/bin/env python3
"""Ruta del informe redactado por el agente: hechos → plan editorial → comprobación → composición → revisión (**[EXPERIMENTAL]**).

Sobre los mismos datos, etapas oficiales y libro de evidencia que la ruta automática. El agente decide qué contar y cómo
componerlo; aquí cada frase interpretativa queda registrada como afirmación pendiente de revisión, con sus datos.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import re
import unicodedata
from decimal import Decimal

import art_direction
import claims
import claims_stats
import evidence_map
import findings as findings_mod
import geometry
import compose
import facts as facts_mod
import identity as identity_mod
import integrity
import narrative
import pageplan
import pdf_inspect
import photo as photo_mod
import photo_library
import premium
import quality
import request_brief
import review as review_mod
import series as series_mod
import style
import txt_intake
import variants

ROLE_OF = {"overview": "findings", "analysis": "analysis", "contrast": "analysis", "detail": "findings",
           "conclusions": "recommendations", "method": "methodology"}
UNDERFILL_MM = 38.0
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_RESULT = re.compile(r"resultado (del (ejercicio|periodo)|neto|antes de impuesto)|utilidad")
_EFFICIENCY_RATIO = re.compile(r"eficiencia|costo.?ingreso|cost.?to.?income|sobre (los )?ingresos|por cada|/")
_INCOME = re.compile(r"ingreso|venta|facturacion|margen")
_SPENT = re.compile(r"gasto|costo|coste|provision")


def _same_question(asked: str, listed: str) -> bool:
    """`listed` recoge `asked`: comparte la mayoría de sus palabras con contenido."""
    wanted, got = ({w[:6] for w in re.findall(r"\w{4,}", txt_intake.plain(t))} for t in (asked, listed))
    return not wanted or len(wanted & got) >= (len(wanted) + 1) // 2


def relation_questions(intake: dict, table: dict) -> list:
    """Lo que habría que preguntar antes de relacionar cuentas. El informe no calcula lo que los datos no declaran."""
    names = {n: txt_intake.plain(n) for n in table}
    income = [n for n, p in names.items() if _INCOME.search(p) and not _SPENT.search(p)]
    spent = [n for n, p in names.items() if _SPENT.search(p) and not _INCOME.search(p) and not _EFFICIENCY_RATIO.search(p)]
    if not income or not spent or any(_RESULT.search(p) for p in names.values()) or any(
            -1 in (t.get("signs") or []) for t in intake.get("totals") or []):
        return []
    return [f"Los datos traen {' y '.join(pageplan.lower_first(n) for n in [income[0], *spent[:2]])}, pero ningún resultado "
            "ni cómo se relacionan. ¿Cuál es la cifra de resultado y de qué partidas sale? Declárelo en los datos; el informe "
            "no la calcula por su cuenta."]


_PROVISION_CHARGE = re.compile(r"provision\w* (del|de la) (periodo|ejercicio)|(gasto|cargo) (en|por|de) provision")


def _derivations(intake: dict, table: dict) -> tuple:
    """(derivaciones, {(indicador, entidad): id}): la diferencia de cada entidad con la propia, verificable en el libro."""
    focus = intake["focus"]
    wanted, ids = [], {}
    if not focus or intake["benchmark"] != "competitive":
        return wanted, ids
    for name, rows in table.items():
        if focus not in rows:
            continue
        for entity, row in rows.items():
            if entity == focus:
                continue
            ident = f"G-{len(wanted) + 1:03d}"
            wanted.append({"id": ident, "op": "delta_pp" if row["new"]["unit"] == "%" else "delta",
                           "inputs": [rows[focus]["ids"]["new"], row["ids"]["new"]]})
            ids[(name, entity)] = ident
    return wanted, ids


def _computed(model: dict, ident: str):
    item = model.get(ident) or {}
    value = item.get("computed") if item.get("computed") is not None else item.get("value")
    return None if value is None else Decimal(value)


def prepare(ctx: dict) -> dict | None:
    """Hechos y brechas calculadas por las etapas oficiales; None (con pregunta) si no se pudieron registrar."""
    intake, table, fig = ctx["intake"], ctx["table"], ctx["fig"]
    for rows in table.values():              # pp y puntos básicos se comparan por diferencia, como «%»: sin variación relativa
        for row in rows.values():
            if series_mod.is_percent_like(row["new"]["unit"]):
                row["pct"] = None
    derivations, ids = _derivations(intake, table)
    pair_gaps = {}
    if derivations:
        report_input = txt_intake.to_report_input(intake, ctx["meta"], {"derivations": derivations})[0]
        validation, ledger, semantic = ctx["official"](report_input)
        if not validation["structure"]["valid"] or ledger["status"] != "ok" or semantic["status"] != "ok":
            return None
        model = {m["id"]: m for m in semantic["indicators"]}
        for (name, entity), ident in ids.items():
            value = _computed(model, ident)
            if value is not None:        # entidad − propia (para «brechas»); la de la propia frente a la líder es la opuesta
                pair_gaps[(name, entity)] = value
    gaps = {}
    for request in facts_mod.gap_requests(intake, table):
        key = (request["indicator"], request["other"])
        if key in pair_gaps:
            gaps[request["indicator"]] = {"value": -pair_gaps[key], "other": request["other"], "derivation": ids[key]}
    facts = facts_mod.build(intake, table, fig, gaps, ctx["meta"]["organization"])
    return {"facts": facts, "gaps": gaps, "pair_gaps": pair_gaps, "derivations": derivations, "gap_ids": ids}


# ------------------------------------------------------------------------------------------------ hoja y borrador
def draft(ctx: dict, ready: dict) -> dict:
    """Esqueleto de plan a partir del planificador automático: estructura y sugerencias; la redacción la pone el agente."""
    intake, table, brief = ctx["intake"], ctx["table"], dict(ctx["brief"])
    brief["content_pages"] = brief.get("content_pages") or 9
    pages, _unused, _missing = pageplan.plan_questions(brief, intake, table)
    for total in reversed(pageplan.verified_totals(intake, table, signed=True)):
        if -1 in total["signs"]:          # qué forma el resultado: la primera página del borrador
            page = pageplan._page(f"composition:{total['total']}", f"¿Qué forma {pageplan.lower_first(total['total'])}?",
                                  [total["total"]] + total["parts"], (), 0, "Resultado", "composition")
            page["layout_fixed"] = "bridge"
            pages = [page] + [p for p in pages if p["indicators"] != [total["total"]]]
    pages = list(pages)
    results = [n for n in table if _RESULT.search(txt_intake.plain(n))]
    covered = {n for p in pages[:brief["content_pages"]] for n in p["indicators"]}
    if results and not covered & set(results):          # el resultado no puede quedar fuera del borrador
        name = results[-1]
        pages.insert(0, pageplan._page(f"result:{name}", f"¿Qué pasó con {pageplan.lower_first(name)}?", [name], (), 0,
                                       "Resultado", "panels"))
    for page in pages:                                   # un cargo del período no es un saldo de cobertura
        if any(_PROVISION_CHARGE.search(txt_intake.plain(n)) for n in page["indicators"]) and page["topic"] == "Cobertura":
            page.update(topic="Provisiones", question="¿Cuánto pesaron las provisiones en el período?")
    for page in pages:                                   # un gasto en importe no es eficiencia: no hay razón que la mida
        if page["topic"] == "Eficiencia" and not any(_EFFICIENCY_RATIO.search(txt_intake.plain(n)) or "%" in {
                row["new"]["unit"] for row in table[n].values()} for n in page["indicators"]):
            page.update(topic="Gastos", question="¿Cuánto se gastó y cómo cambió?")
    pages = pages[:brief["content_pages"]]
    codes = {name: code for code, name in facts_mod.indicator_ids(intake, table).items()}
    fig = pageplan.Figures(txt_intake.all_observations(intake))
    out = []
    for page in pages:
        layout = page.get("layout_fixed") or pageplan.choose_layout(page, intake, table)[0]
        page["layout"] = layout
        names = [codes[n] for n in page["indicators"]]
        if intake["benchmark"] == "competitive":
            chart = {"ranking": "ranking", "dumbbell": "dumbbell", "duo": "ranking", "matrix": "table",
                     "diverging": "changes", "bridge": "bridge", "hero": "ranking", "multiples": "table", "table": "table",
                     "conclusions": "positions", "method": "table"}[layout]
        else:
            chart = {"bridge": "bridge", "diverging": "changes", "hero": "columns"}.get(layout, "table")
        if chart in ("table", "positions", "changes"):
            exhibits = [{"chart": chart, "indicators": names}]
        else:
            exhibits = [{"chart": chart, "indicators": [n]} for n in names[:2 if layout == "duo" else 1]]
        suggestion = "" if page.get("layout_fixed") else pageplan.narrate(page, intake, table, fig, pages).get("headline", "")
        out.append({"role": "conclusions" if layout == "conclusions" else "analysis", "topic": page["topic"],
                    "question": page["question"], "headline": "", "basis": [], "composition": "stack" if layout == "duo" else "split",
                    "figures": [{"fact": f"{names[0]}.new"}] if len(names) == 1 else [], "exhibits": exhibits,
                    "statements": [], "_sugerencia": f"dato de partida (no usar como titular tal cual): {suggestion}"})
    return {"version": narrative.PLAN_VERSION, "title": None, "claims": [],
            "summary": {"headline": "", "basis": [], "statements": []},
            "pages": out,
            "cover": {}, "back": {}, "_preguntas_del_usuario": list(ctx["brief"].get("user_questions") or []),
            **({"_preguntas_para_la_persona": asked} if (asked := relation_questions(intake, table)) else {}),
            **({"coverage": [{"question": q, "status": "", "pages": [], "why": ""}
                             for asked_as in ctx["brief"]["user_questions"] for q in request_brief.sub_questions(asked_as)]}
               if ctx["brief"].get("user_questions") else {}),
            "_notas": "Titulares factuales: solo afirmaciones ({A1}). Lecturas, hipótesis y recomendaciones: texto libre con "
                  "`basis` (las afirmaciones en que se apoyan). Responda las preguntas de `_preguntas_del_usuario` o diga qué "
                  "falta para responderlas."}


def photo_list(photos: list) -> list:
    return [{"id": p["id"], "conceptos": p["concepts"], "tema": p["theme"], "personas": p["people"], "tono": p["tone"],
             "se_ve": p["subjects"], "funciones": p["functions"], "autenticidad": p["authenticity"], "cliches": p["cliches"],
             "etiquetas": sorted(p["tags"]),
             "sirve_como": [name for name, slot in compose.SLOT_OF.items() if not photo_library.unfit(p, slot)]
             + [k for k in ("cover", "back") if not photo_library.unfit(p, k)]} for p in photos]


ART_HELP = {
    "uso": "opcional. Con `art_direction` en el plan, el motor elige las fotos; `photo.id` deja de ser obligatorio. Sin "
           "candidata que pase las reglas, la página va sin fotografía.",
    "plan": "\"art_direction\": {sector, audience, objective, subjects: [lo que se puede ver en el mundo del informe], output: "
            "pantalla|impresion, cover: {function, subjects?, concepts}, back: {function, concepts}}",
    "pagina": "\"photo\": {placement, why, function: identidad|humana|operacion|estrategica, subjects: [lo que debería verse], "
              "concepts: [idea que puede evocar], optional}",
    "criterio": "`subjects` = relación directa; `art_direction.subjects` = sectorial; `concepts` = metáfora. No invente "
                "relaciones para que entre una foto.",
}


def photo_resolution(renderer, photos: list) -> list:
    """Por fotografía colocada: píxeles del original, resolución que daría tras recortar al hueco y la que realmente va
    incrustada (medida en el derivado que está en el documento, no calculada a partir de la petición)."""
    source = {p["id"]: p["pixels"] for p in photos}
    out = []
    for place in renderer.placements:
        uri = renderer.cache.get((place["photo"], place["slot"], renderer.ppi))
        if not uri:
            continue
        _mime, pixels, _clean, _stripped = photo_mod.read_image(base64.b64decode(uri.split(",", 1)[1]))
        width, height = photo_library.slot_size(place["slot"])
        out.append({"page": place["page"], "photo": place["photo"], "slot": place["slot"],
                    "source_px": list(source[place["photo"]]),
                    "ppi_after_crop": round(photo_library.effective_ppi(source[place["photo"]], place["slot"])),
                    "embedded_px": list(pixels), "ppi_embedded": round(25.4 * min(pixels[0] / width, pixels[1] / height)),
                    "ppi_requested": renderer.ppi})
    return out


def _selection(log: dict, placements: list, photos: list) -> dict:
    """Marca qué asignaciones llegaron al documento (la medición puede retirar una foto que no cabe)."""
    used = {p["photo"] for p in placements}
    for item in log["assigned"].values():
        item["placed"] = item["photo"] in used
        if not item["placed"]:
            item["not_placed"] = "la composición medida prescindió de ella"
    return log


# ------------------------------------------------------------------------------------------------ afirmaciones calculadas
CLAIM_HELP = {
    "uso": "en el plan, \"claims\": [{\"id\": \"A1\", \"op\": …}]; cite {A1} en una frase `fact` (o dentro de otra frase). El motor "
           "calcula y redacta la frase; no escriba usted la comparación.",
    "value": "indicator, entity?, period?", "change": "indicator, entity?, expect? (up|down|same)",
    "judgement": "indicator, entity?, expect? (better|worse|same) — exige «mejor» declarado",
    "compare_change": "subject, reference (I.. o E..), entity?, metric? (pct|abs), expect? (greater|less|equal)",
    "compare_level": "indicator, reference (I.. o E..), entity?, period?, expect?",
    "gap": "indicator, reference (E..), entity?, period? — distancia cuantificada (use esto, no «casi» ni «cerca»)",
    "rank": "indicator, entity?, period?, expect? (número)",
    "extreme": "indicator, end (highest|lowest|best|worst), of? (level|change), period?, expect? (códigos E..) — best/worst "
               "exigen «mejor»",
    "largest_change": "scope (all | I-total | [I..]), metric? (pct|abs), direction? (up|down|any), expect? (códigos I..)",
    "share": "total, part (I.. o lista), of? (change|level), expect? (most|nearly_all|all)",
    "count": "what (up|down|same|improved|worsened|lead|rank_up|rank_down), period? (solo lead), expect? (número)",
    "ratio": "indicator, per (I..), per_label? (nombre de `per` en singular), entity?, expect? (up|down|same) — indicador "
             "derivado: clientes por equipo, costo por mil "
             "clientes, proporción sobre un total. Ver `cocientes_posibles`; use solo los que respondan una pregunta",
    "cause": "siempre insuficiente: las causas van como `hypothesis`",
    "basis": "obligatorio en todo titular, entradilla, nota o frase que no sean solo afirmaciones: liste las afirmaciones "
             "verificadas de las que parte (en frases también vale `evidence`)",
    "canales": "solo lo formado por afirmaciones figura como verificado; lo demás se marca «por revisar» hasta que la persona "
               "lo acepte en review.html. El archivo de decisiones lo exporta la persona: no lo escriba usted.",
    "resultado": "`expect` distinto de lo calculado → refutada y el informe no se construye; datos que no alcanzan → "
                 "insuficiente. La prosa libre queda «pendiente de revisión»: el motor no la verifica.",
}


def evaluate_claims(plan_doc, ctx: dict, facts: dict) -> tuple:
    """Añade a `facts` cada afirmación pedida y devuelve (evaluaciones, hallazgos). Refutada: error. Sin sustento: error
    si el plan la usa, aviso si no."""
    specs = plan_doc.get("claims") if isinstance(plan_doc, dict) else None
    intake = ctx["intake"]
    try:
        declared = review_mod.declarations(ctx.get("approvals"))
        evaluated = claims.evaluate(specs, intake, ctx["table"], ctx["fig"], facts_mod.indicator_ids(intake, ctx["table"]),
                                    facts_mod.entity_ids(intake), declared, ctx.get("texts") or (),
                                    ctx["meta"]["organization"])
    except claims.SpecError as exc:
        return [], [{"code": "CLAIM-SPEC", "severity": "ERROR", "where": "claims", "message": f"claims: {exc}"}]
    body = json.dumps({k: v for k, v in plan_doc.items() if k != "claims"}, ensure_ascii=False) if specs else ""
    findings = []
    for item in evaluated:
        ident, status = item["id"], item["status"]
        facts[ident] = {"text": item["text"] or "(sin sustento)", "kind": item["kind"], "label": "afirmación calculada",
                        "indicator": item["indicator"], "entity": item["entity"], "sign": None, "data": item["data"],
                        "derivations": sorted(set(item["derivations"])), "claim": True, "status": status,
                        "ratio": item["operation"] == "cociente" and status == "verified",
                        "operation": item["operation"], **({"stat": item["stat"]} if item.get("stat") else {})}
        used = f"{{{ident}}}" in body or f'"{ident}"' in body
        if status == "verified":
            if not used and item["operation"] == "correlación":
                findings.append({"code": "CLAIM-UNUSED", "severity": "WARNING", "where": ident, "message":
                                 f"afirmación {ident} calculada y no usada: el informe no muestra ese coeficiente ni sus "
                                 "advertencias"})
            continue
        code, severity = (("CLAIM-REFUTED", "ERROR") if status == "refuted" else
                          ("CLAIM-INSUFFICIENT", "ERROR" if used else "WARNING"))
        label = "refutada por los datos" if status == "refuted" else "sin información suficiente"
        findings.append({"code": code, "severity": severity, "where": ident,
                         "message": f"afirmación {ident} ({item['op']}) {label}: {item['reason']}"})
    for item in evaluated:
        given = declared.get(item["id"])
        wanted = item.get("assumption")
        if not given or (wanted and wanted["declared"] is not None):
            continue
        why = (f"la declaración de {item['id']} se selló con un formato anterior, que no identificaba los conceptos, el "
               "universo ni la fuente: no se aplica; vuelva a declararla en la hoja de revisión"
               if not given["digest"].startswith(claims_stats.SEAL + "-") else
               f"la declaración de {item['id']} ya no vale: cambiaron los conceptos, el universo, las cifras, la fuente o el "
               "cálculo, o la afirmación ya no la admite")
        if wanted:
            wanted["stale"] = why                       # la hoja también lo dice: no se arrastra en silencio
        findings.append({"code": "REVIEW-DECLARATION", "severity": "WARNING", "where": item["id"], "message": why})
    return evaluated, findings


def unseen_calculations(document: str, plan: dict, facts: dict) -> list:
    """IA-03: afirmaciones estadísticas que el plan usa (escritas o como premisa) y que el documento no muestra."""
    def flat(text):
        text = re.sub(r"</?(?:span|strong|em|b|i|sup|sub)\b[^>]*>", "", text)
        return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split()).casefold()

    used, stack = [], [plan.get("pages"), plan.get("summary")]
    while stack:
        node = stack.pop()
        if isinstance(node, str):
            used += narrative._REF.findall(node) + [node]
        elif isinstance(node, dict):
            stack += list(node.values())
        elif isinstance(node, list):
            stack += node
    shown = flat(document)
    out = []
    for ident in dict.fromkeys(used):
        stat = (facts.get(ident) or {}).get("stat")
        if not stat:
            continue
        wanted = [stat["note"]] if stat.get("note") else [facts[ident]["text"]]
        if not all(flat(w.rstrip(".")) in shown for w in wanted):
            out.append(ident)
    return sorted(out)


CLASSES = {"declared": "hecho declarado", "computed": "hecho calculado", "comparison": "comparación verificada"}
_PENDING_CLASS = {"hypothesis": "hipótesis", "recommendation": "recomendación", "research": "información insuficiente"}


def assertions(plan: dict, facts: dict) -> list:
    """Cada titular y frase con su clase. Solo lo formado íntegramente por afirmaciones calculadas figura como verificado."""
    verified = narrative.verified_claims(facts)
    out = []

    def add(where, text, kind):
        if not text:
            return
        used = [r for r in _refs(text) if facts.get(r, {}).get("claim")]
        if claims.only_claims(text, verified):
            kinds = [facts[r]["kind"] for r in used]
            label = CLASSES[max(kinds, key=list(CLASSES).index)]
            status = "verified"
        else:
            label = _PENDING_CLASS.get(kind, "interpretación")
            status = "pending_review"
        out.append({"where": where, "class": label, "status": status, "claims": used,
                    "text": narrative.resolve(text, facts)})

    if plan["summary"]:
        add("resumen, titular", plan["summary"]["headline"], "headline")
        for n, s in enumerate(plan["summary"]["statements"], 1):
            add(f"resumen, frase {n}", s["text"], s["kind"])
    for number, page in enumerate(plan["pages"], 1):
        add(f"página de contenido {number}, titular", page["headline"], "headline")
        add(f"página de contenido {number}, entradilla", page["lead"], "lead")
        for n, s in enumerate(page["statements"], 1):
            add(f"página de contenido {number}, frase {n}", s["text"], s["kind"])
    return out


# ------------------------------------------------------------------------------------------------ afirmaciones
def _refs(*texts) -> list:
    return [r for t in texts for r in narrative._REF.findall(t or "")]


def _claims(plan: dict, facts: dict, table: dict) -> dict:
    extra = {"claims": [], "suggested_sections": []}

    def add(text, kind, support):
        data, derivations = [], []
        for ident in support:
            data += facts[ident]["data"]
            derivations += facts[ident]["derivations"]
            name = facts[ident]["indicator"]
            if not facts[ident]["data"] and name in table:
                data += [r["ids"]["new"] for r in table[name].values()]
        if not data and not derivations:
            return None
        ident = f"C-{len(extra['claims']) + 1:03d}"
        claim = {"id": ident, "type": kind, "text": narrative.resolve(text, facts)[:600]}
        if data:
            claim["data_refs"] = sorted(set(data))[:1000]      # límite del contrato; la hoja de revisión sella todo
        if derivations:
            claim["derivation_ids"] = sorted(set(derivations))[:1000]
        extra["claims"].append(claim)
        return ident

    def section(role, title, ids):
        ids = [i for i in ids if i]
        if ids:
            extra["suggested_sections"].append({"id": f"SEC-{len(extra['suggested_sections']) + 1:03d}", "role": role,
                                                "title": title[:200], "claim_ids": ids})

    verified = narrative.verified_claims(facts)

    def typed(text, kind):
        """Lo calculado entra como hecho (o inferencia, si hubo que calcular); la prosa conserva su tipo."""
        if not claims.only_claims(text, verified):
            return kind
        return "fact" if all(facts[r]["kind"] == "declared" for r in _refs(text)) else "inference"

    summary = plan["summary"]
    if summary:
        every = [r for s in summary["statements"] for r in s["support"]] + summary["cited"]
        ids = [add(summary["headline"], typed(summary["headline"], "interpretation"), list(dict.fromkeys(every)))]
        ids += [add(s["text"], typed(s["text"], narrative.KINDS[s["kind"]][1]), s["support"]) for s in summary["statements"]]
        section("executive_summary", "Resumen ejecutivo", ids)
    for page in plan["pages"]:
        every = list(dict.fromkeys(_refs(page["headline"], page["lead"]) + [f["fact"] for f in page["figures"]]
                                   + [r for s in page["statements"] for r in s["support"]]))
        every += [f"{code}.name" for name in {n for e in page["exhibits"] for n in e["indicators"]}
                  for code, f in ((k.split(".")[0], v) for k, v in facts.items() if k.endswith(".name") and v["indicator"] == name)]
        ids = [add(page["headline"], typed(page["headline"], "interpretation"), every)]
        if page["lead"]:
            ids.append(add(page["lead"], typed(page["lead"], "interpretation"), every))
        ids += [add(s["text"], typed(s["text"], narrative.KINDS[s["kind"]][1]), s["support"]) for s in page["statements"]]
        section(ROLE_OF.get(page["role"], "analysis"), narrative.resolve(page["question"], facts), ids)
    return extra


def _support(element: dict) -> str:
    """TRACEABLE también para lo que solo espera revisión humana (así queda toda interpretación en el libro)."""
    status = element.get("traceability_status")
    if status == "PENDING" and set(element.get("status_reasons") or []) <= {"EVL-REVIEW-PENDING"}:
        return "TRACEABLE"
    return status


# ------------------------------------------------------------------------------------------------ revisión
def _visible(fragment: str) -> str:
    import html
    fragment = re.sub(r"<style.*?</style>|<title>.*?</title>", " ", fragment, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment))


def _sections(doc: str) -> list:
    return [(m.group(1), m.group(2), m.group(0)) for m in
            re.finditer(r'<section class="page[^"]*" data-kind="(\w+)"(?: data-question="(\d+)")?.*?</section>', doc, re.S)]


def _verified(intake: dict, table: dict) -> dict:
    """{total: {parte: signo}} de las composiciones declaradas que cuadran."""
    return {t["total"]: dict(zip(t["parts"], t["signs"])) for t in pageplan.verified_totals(intake, table, signed=True)}


def shown_names(exhibit: dict, verified: dict) -> list:
    """Indicadores que la exhibición pone a la vista (un puente o una composición muestran las partes del total)."""
    names = list(exhibit["indicators"])
    if exhibit["chart"] in ("bridge", "share"):
        names += [p for n in exhibit["indicators"] for p in verified.get(n, [])]
    return names


def expected_values(page: dict, facts: dict, table: dict, fig, focus, verified: dict | None = None) -> list:
    """(qué, texto) que la página está obligada a mostrar: cifras citadas y series de sus exhibiciones."""
    wanted = [(r, facts[r]["text"]) for r in _refs(page["question"], page["headline"], page["lead"], page["note"],
                                                   *[s["text"] for s in page["statements"]])]
    wanted += [(f["fact"], facts[f["fact"]]["text"]) for f in page["figures"]]
    wanted += [(c, facts[c]["text"]) for f in page["figures"] for c in f["context"]]
    for exhibit in page["exhibits"]:
        chart = exhibit["chart"]
        if chart in ("bridge", "share"):
            for part, sign in [p for n in exhibit["indicators"] for p in (verified or {}).get(n, {}).items()]:
                row = table[part][focus]
                wanted.append((part, fig.delta(sign * row["delta"], part, row["new"]["unit"])
                               if chart == "bridge" and row["delta"] else fig.value(row["new"])))
        if chart in ("series", "forecast", "scenario", "sparks"):
            continue                                    # sus cifras se comprueban en la geometría y en `series_values`
        for name in exhibit["indicators"]:
            rows = table[name]
            who = focus if focus in rows else next(iter(rows))
            if chart == "scatter":
                shared = [e for e in rows if all(e in table[n] for n in exhibit["indicators"])]
                wanted += [(f"{name} · {e}", fig.value(rows[e]["new"])) for e in shared]
            elif chart in ("ranking", "dumbbell", "slope"):
                wanted += [(f"{name} · {e}", fig.value(r["new"])) for e, r in
                           pageplan.ranking(rows, pageplan.polarity_of(rows))[:pageplan.MAX_ENTITIES]]
            elif chart == "table" and len(rows) > 1:
                wanted += [(f"{name} · {e}", fig.value(r["new"])) for e, r in rows.items()]
            elif chart in ("table", "columns"):
                wanted += [(f"{name} · {who}", fig.value(rows[who][side])) for side in ("old", "new")]
            elif chart == "positions" and len(rows) > 1:
                wanted.append((f"{name} · {who}", fig.value(rows[who]["new"])))
    return wanted


def review(doc: str, ctx: dict, plan: dict, facts: dict, placements: list, total: int, statuses: dict,
           measured: dict | None, findings: list, items: list, decided_pages: list = (), approval: str = "") -> list:
    intake, table, fig, brief = ctx["intake"], ctx["table"], ctx["fig"], ctx["brief"]
    checks = []

    def add(ident, ok, detail, level="FAIL"):
        checks.append({"id": ident, "result": "PASS" if ok else level, "detail": detail})

    sections = _sections(doc)
    content = [s for s in sections if s[0] == "question"]
    wanted_pages = brief.get("content_pages") or len(plan["pages"])
    add("PAGES-CONTENT", len(content) == wanted_pages, f"{len(content)} páginas de contenido; pedidas {wanted_pages}")
    add("PAGES-TOTAL", len(sections) == total, f"{len(sections)} páginas en total")
    page_format = geometry.from_brief(brief)
    add("ORIENTATION", f"size:{page_format.css_size}" in doc, f"todas las páginas en {page_format.label}")
    warnings = [f["message"] for f in findings if f["severity"] == "WARNING" and not f["code"].startswith("REVIEW")]
    add("NARRATIVE-RULES", not warnings, "sin infracciones detectables por reglas léxicas y de cifras; no demuestra que las "
        "frases sean ciertas" if not warnings else f"sin errores; {len(warnings)} aviso(s): {'; '.join(warnings[:6])}", "WARN")
    weak = sorted(k for k, v in statuses.items() if v != "TRACEABLE")
    add("CLAIMS-TRACEABLE", not weak, f"{len(statuses)} titulares y frases registrados en el libro de evidencia"
        + ("" if not weak else f"; sin respaldo trazable: {weak}"))
    verified = _verified(intake, table)
    absent = []
    for number, page in enumerate(plan["pages"], 1):
        section = next((s for k, q, s in content if q == str(number)), "")
        text = _visible(section).casefold()      # una afirmación que abre frase lleva mayúscula inicial
        for what, value in expected_values(page, facts, table, fig, pageplan.focus_of(intake), verified):
            if not all(part in text for part in value.casefold().split()):
                absent.append(f"p.{number} {what}")
    if plan["summary"]:
        front = _visible(" ".join(s for k, _q, s in sections if k in ("index", "summary")))
        absent += [f"resumen {f['fact']}" for f in plan["summary"]["figures"]
                   if not all(part in front for part in facts[f["fact"]]["text"].split())]
    add("VALUES-CONSERVED", not absent, "cada cifra citada o mostrada está escrita en su página" if not absent
        else f"cifras ausentes: {'; '.join(absent[:6])}")
    left = sorted({m for _k, _q, s in sections for m in re.findall(r"\{[A-Za-z0-9_.]+\}", _visible(s))})
    add("NO-UNRESOLVED", not left, "ninguna referencia sin sustituir" if not left else f"sin sustituir: {left[:5]}")
    allowed = set()
    for text in fig.emitted + [o["indicator"] + " " + o["entity"] + " " + o["unit"] + " " + o["period"][2]
                               for o in intake["observations"]] + [s["title"] or s["file"] for s in intake["sources"]] + \
            [ctx["meta"]["title"], ctx["meta"]["organization"]]:
        allowed.update(_NUMBER.findall(text))
    allowed.update(str(n) for n in range(0, max(total, len(intake["entities"]), 12) + 1))
    allowed.update(_NUMBER.findall(" ".join((intake.get("account_codes") or {}).values())))
    unknown = sorted({n for k, _q, s in sections if k in ("question", "index", "summary") for n in _NUMBER.findall(_visible(s))}
                     - allowed)
    add("NUMBERS-SOURCED", not unknown, "ninguna cifra sin origen" if not unknown else f"cifras sin origen: {unknown[:8]}")
    interior = [p for p in placements if not p.get("exception")]
    add("PHOTO-SURFACE", all(p["surface_pct"] < premium.PHOTO_LIMIT_PCT for p in interior),
        f"{len(interior)} fotos interiores, máximo {max((p['surface_pct'] for p in interior), default=0)} % de la página")
    ids = [p["photo"] for p in placements]
    add("PHOTO-UNIQUE", len(ids) == len(set(ids)), "ninguna fotografía repetida")
    if placements:
        add("PHOTO-RIGHTS", all(p["distribution"] for p in placements),
            "todas declaran autorización de distribución" if all(p["distribution"] for p in placements)
            else "hay fotografías sin autorización de distribución: el informe es solo para uso privado", "WARN")
    else:
        add("PHOTO-RIGHTS", False, "el informe no lleva fotografías", "N/A")
    shapes = [(p["composition"], tuple(e["chart"] for e in p["exhibits"])) for p in plan["pages"]]
    repeats = [i + 1 for i in range(2, len(shapes)) if shapes[i] == shapes[i - 1] == shapes[i - 2]]
    charts_used = [c for _comp, cs in shapes for c in cs]
    dominant = max(set(charts_used), key=charts_used.count) if charts_used else None
    heavy = len(charts_used) >= 6 and charts_used.count(dominant) > len(charts_used) / 2
    add("PLAN-VARIETY", not repeats and not heavy, "composiciones y exhibiciones variadas" if not repeats and not heavy
        else (f"tres páginas iguales seguidas hasta {repeats}; " if repeats else "")
        + (f"«{dominant}» es más de la mitad de las exhibiciones" if heavy else ""), "WARN")
    used = {name for p in plan["pages"] for e in p["exhibits"] for name in shown_names(e, verified)}
    used |= {facts[r]["indicator"] for p in plan["pages"] for r, _v in
             expected_values(dict(p, exhibits=[]), facts, table, fig, pageplan.focus_of(intake))}
    missing = sorted(n for n in table if n not in used)
    add("DATA-SHOWN", not missing, "todo indicador aparece en alguna página" if not missing
        else f"{len(missing)} indicador(es) sin página: {'; '.join(missing[:6])}", "WARN")
    listed = assertions(plan, facts)
    computed = sum(a["status"] == "verified" for a in listed)
    add("CLAIMS-COMPUTED", computed > 0, f"{computed} de {len(listed)} titulares y frases están formados solo por "
        "afirmaciones calculadas; el resto es prosa del redactor, que el motor no puede verificar", "WARN")
    by = {c: sum(i["channel"] == c for i in items) for c in review_mod.CHANNELS}
    add("SEMANTIC-GATE", True, f"{len(items)} textos del redactor: {by['factual']} calculados; {by['interpretive']} "
        f"interpretaciones con premisas y {by['label']} rótulos, sin verificar")
    undecided = sum(i["state"] not in (review_mod.ACCEPTED, review_mod.EXCLUDED) for i in items)
    unseen = sum(p["state"] != review_mod.ACCEPTED for p in decided_pages)
    complete = not undecided and not unseen and approval == review_mod.APPROVAL[0]
    add("HUMAN-REVIEW", complete, "textos, páginas y versión completa aceptados (según el archivo de decisiones)" if complete
        else f"{undecided} textos y {unseen} páginas pendientes de decisión; aprobación de la versión: {approval or 'no registrada'}"
             " (review.html)", "PENDING")
    if measured is None:
        add("FIT-MEASURED", False, "no hay navegador local para medir la maquetación: revise cada página", "NOT_TESTED")
    else:
        tight = measured["tight"]
        content_of = {p["number"]: n for n, p in enumerate(plan["pages"], 1)}
        label = lambda n: f"{n} impresa" + (f" (página de contenido {content_of[n]})" if n in content_of else "")
        add("FIT-MEASURED", not tight, "medido en el navegador: el contenido cabe en todas las páginas" if not tight
            else f"el contenido no cabe en la página {', '.join(label(n) for n in tight)}: acorte textos o cifras, quite la "
                 "foto o cambie la composición")
        numbers = {p["number"] for p in plan["pages"]}
        empty = {n: v for n, v in measured["gaps"].items() if n in numbers and v > UNDERFILL_MM}
        add("PAGE-UNDERFILLED", not empty, "ninguna página deja una franja grande sin uso" if not empty
            else "espacio sin uso sobre el pie (mm): " + ", ".join(f"p.{n}: {v:.0f}" for n, v in sorted(empty.items())), "WARN")
    return checks


# ------------------------------------------------------------------------------------------------ verificación de lo escrito
def expectations(ctx: dict, plan: dict, facts: dict, approved: bool = False) -> dict:
    """Lo que cada página física debe mostrar, derivado de los datos y del plan (no del HTML generado)."""
    table, fig, focus = ctx["table"], ctx["fig"], pageplan.focus_of(ctx["intake"])
    verified = _verified(ctx["intake"], table)
    pages = {}
    for page in plan["pages"]:
        texts = [narrative.resolve(page[k], facts) for k in ("question", "headline", "lead", "note") if page[k]]
        texts += [narrative.resolve(s["text"], facts) for s in page["statements"]]
        if page["statements"]:
            texts.append("Interpretación revisada" if approved else "Interpretación pendiente de revisión")
        if page["composition"] == "register":
            texts += [narrative.resolve("{%s}." % c, facts) for s in page["statements"] for c in s["basis"]]
        values = [v for _what, v in expected_values(page, facts, table, fig, focus, verified)]
        rows = []
        for exhibit in page["exhibits"]:
            if exhibit["chart"] != "table" or ctx["intake"]["benchmark"] == "competitive":
                continue
            for name in exhibit["indicators"]:
                row = table[name][focus]
                rows.append({"label": name, "values": [fig.value(row["old"]), fig.value(row["new"])]})
        pages[str(page["number"])] = {"texts": texts, "values": values, "rows": rows}
    return pages


def _page_nodes(html_text: str) -> list:
    root = integrity.parse(html_text)
    return [n for n in root.walk() if n.tag == "section" and n.has_class("page")]


def _text(node) -> str:
    out = []

    def walk(n):
        for kid in n.kids:
            if isinstance(kid, str):
                out.append(kid)
            elif kid.tag not in ("style", "script", "title", "desc"):
                walk(kid)
                out.append(" ")
    walk(node)
    return "".join(out)


def _flat(text: str) -> str:
    """Sin espacios ni guiones de corte: compara texto aunque la maquetación lo parta."""
    text = unicodedata.normalize("NFKC", text).replace("\u2212", "-").replace("\u00ad", "")
    return re.sub(r"\s+", "", text)


def verify_outputs(out_dir: str, expected: dict) -> list:
    """Comprobaciones sobre los archivos ya escritos en disco (HTML y, si existe, PDF)."""
    checks = []

    def add(ident, ok, detail, level="FAIL"):
        checks.append({"id": ident, "result": "PASS" if ok else level, "detail": detail})

    with open(os.path.join(out_dir, "report.html"), "rb") as fh:
        html_bytes = fh.read()
    nodes = _page_nodes(html_bytes.decode("utf-8"))
    lost, misplaced = [], []
    for number, want in expected.items():
        if int(number) > len(nodes):
            lost.append(f"p.{number} no existe")
            continue
        node = nodes[int(number) - 1]
        flat = _flat(_text(node))
        folded = flat.casefold()
        lost += [f"p.{number} «{t[:60]}»" for t in want["texts"] if _flat(t) not in flat]
        lost += [f"p.{number} {v}" for v in want["values"]
                 if not all(_flat(p).casefold() in folded for p in v.split("\u0020"))]
        table_rows = [_flat(_text(tr)) for tr in node.walk() if tr.tag == "tr"]
        for row in want["rows"]:
            if not any(_flat(row["label"]) in r and all(_flat(v) in r for v in row["values"]) for r in table_rows):
                misplaced.append(f"p.{number} {row['label']}")
    add("DISK-CONSERVATION", not lost, "textos, cifras con signo y unidad, y estado de revisión presentes en su página"
        if not lost else f"falta: {'; '.join(lost[:6])}")
    add("DISK-TABLE-ROWS", not misplaced, "cada fila de tabla conserva su etiqueta y sus cifras de ambos períodos"
        if not misplaced else f"filas alteradas: {'; '.join(misplaced[:6])}")
    pdf_path = os.path.join(out_dir, "report.pdf")
    if not os.path.isfile(pdf_path):
        checks.append({"id": "PDF-CONSERVATION", "result": "NOT_TESTED", "detail": "no hay PDF en el directorio"})
    else:
        with open(pdf_path, "rb") as fh:
            info = pdf_inspect.inspect_pdf(fh.read())
        texts = [_flat("".join(r["text"] for r in p["runs"])) for p in info["pages"]]
        absent = []
        for number, want in expected.items():
            text = texts[int(number) - 1] if int(number) <= len(texts) else ""
            for value in want["values"]:
                digits = _NUMBER.findall(value)
                if any(d not in text for d in digits):
                    absent.append(f"p.{number} {value}")
        add("PDF-CONSERVATION", len(texts) == len(nodes) and not absent,
            "mismas páginas y cada cifra esperada aparece en su página del PDF (solo dígitos; no posición ni rótulo)"
            if len(texts) == len(nodes) and not absent else
            f"páginas PDF {len(texts)} frente a {len(nodes)}; cifras no encontradas: {'; '.join(absent[:6])}")
    record = os.path.join(out_dir, "build.json")
    if os.path.isfile(record):
        with open(record, "rb") as fh:
            stored = json.loads(fh.read())
        changed = [name for name, digest in stored.get("outputs", {}).items()
                   if not os.path.isfile(os.path.join(out_dir, name)) or _sha(os.path.join(out_dir, name)) != digest]
        add("RECORDED-HASHES", not changed, "los archivos coinciden con las huellas registradas al construir (no prueban "
            "autenticidad: quien altere archivo y registro pasaría)" if not changed else f"cambiaron: {', '.join(changed)}")
    return checks


def _sha(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def write_record(out_dir: str, inputs: list, extra: tuple = ()) -> None:
    """build.json: huellas de entradas y salidas de esta construcción."""
    record = {"inputs": {os.path.basename(p): _sha(p) for p in inputs if p},
              "outputs": {n: _sha(os.path.join(out_dir, n)) for n in ("report.html", "report.pdf", "report-input.json", *extra)
                          if os.path.isfile(os.path.join(out_dir, n))}}
    with open(os.path.join(out_dir, "build.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, indent=1) + "\n")


# ------------------------------------------------------------------------------------------------ construcción
def visual_of(document: str, see) -> dict:
    """Qué se ve de los gráficos en el documento dibujado; sin `see`, o sin respuesta suya, queda NOT_TESTED."""
    pages = quality.pages_of(document)
    model = see(document) if see else None
    found = quality.visual_check(model if model is not None and len(model) == len(pages) else None, pages)
    return {key: found[key] for key in ("id", "result", "detail")}


def unsound(checks: list) -> bool:
    """Un FAIL, o gráficos que nadie ha visto dibujados: no hay validación técnica completa ni versión aprobable."""
    return any(c["result"] == "FAIL" or (c["id"] == "QE-CHART-VISIBLE" and c["result"] == "NOT_TESTED") for c in checks)


def build(ctx: dict, plan_doc: dict, identity_path, photos_path, measure, see=None) -> None:
    result, intake, table, fig, brief = ctx["result"], ctx["intake"], ctx["table"], ctx["fig"], ctx["brief"]
    ask = result["questions_for_user"]
    ready = prepare(ctx)
    if ready is None:
        ask.append("Las brechas no se pudieron registrar en el libro de evidencia.")
        result["status"] = "invalid"
        return
    facts = ready["facts"]
    indicators = facts_mod.indicator_ids(intake, table)
    literals = [ctx["meta"]["title"], ctx["meta"]["organization"], *[s["title"] or s["file"] for s in intake["sources"]]]
    evaluated, claim_findings = evaluate_claims(plan_doc, ctx, facts)
    result["claims"] = evaluated
    plan, findings = narrative.check(plan_doc, facts, indicators, intake["entities"], literals,
                                     facts_mod.magnitudes(intake, table))
    if any(f["code"] == "CLAIM-SPEC" for f in claim_findings):
        findings = []               # sin afirmaciones evaluadas, el resto de avisos sería ruido en cascada
    findings = claim_findings + findings
    if any(f["severity"] == "ERROR" for f in claim_findings):
        plan = None
    items = []
    if plan is not None:
        items = review_mod.inventory(plan, facts, evaluated, intake, plan["title"] or brief.get("title"))
        decisions = review_mod.apply(items, ctx.get("approvals"))
        findings += decisions
        if any(f["severity"] == "ERROR" for f in decisions):
            plan = None
    if plan is not None and brief.get("user_questions") and not plan["coverage"]:
        findings.append({"code": "PLAN-COVERAGE", "severity": "WARNING", "where": "cobertura", "message": "la solicitud trae "
                         "preguntas y el plan no declara en `coverage` cuáles contesta y hasta dónde"})
    if plan is not None and plan["coverage"]:
        asked_all = [q for asked in brief.get("user_questions") or [] for q in request_brief.sub_questions(asked)]
        left = [q for q in asked_all if not any(_same_question(q, c["question"]) for c in plan["coverage"])]
        if left and len(plan["coverage"]) < len(asked_all):     # reformular una pregunta no es dejarla fuera
            findings.append({"code": "PLAN-COVERAGE", "severity": "WARNING", "where": "cobertura",
                             "message": "`coverage` no dice hasta dónde se contesta: " + "; ".join(f"«{q}»" for q in left[:4])})
    result["findings"] += findings
    if plan is None:                # una afirmación refutada o una regla incumplida no llega a documento ni a aprobación
        result["status"] = "needs_information"
        result["plan_errors"] = [f["message"] for f in findings if f["severity"] == "ERROR"]
        result["review"] = {"draft": "no generado", "technical": "validación técnica no superada",
                            "editorial": review_mod.EDITORIAL[1], "approved": False}
        return
    review_mod.exclude(plan, facts, items)
    # Lo que el informe presentaría como confirmado no puede apoyarse en datos comprobadamente incompatibles. Una hipótesis
    # o una recomendación se imprimen identificadas como tales; un texto que declara el límite también se permite.
    seen = len(fig.emitted)
    early = evidence_map.build(plan, facts, intake, table, fig, plan_doc.get("claims"),
                               facts_mod.indicator_ids(intake, table), ctx.get("texts") or ())
    del fig.emitted[seen:]
    blocked = [r for r in early["propositions"] if r["state"] == "incompatible"
               and r["class"] in (*evidence_map.FACTUAL, "interpretación") and not evidence_map.states_limit(r["text"])]
    if blocked:
        errors = [{"code": "EVIDENCE-INCOMPATIBLE", "severity": "ERROR", "where": r["key"],
                   "message": f"{r['key']}: no puede presentarse como hecho confirmado ({'; '.join(r['why'])}). Concilie la "
                              "base, quite la comparación o declare en el texto por qué no es comparable"} for r in blocked]
        result["findings"] += errors
        result.update(evidence_map=early, status="needs_information", plan_errors=[e["message"] for e in errors],
                      review={"draft": "no generado", "technical": "validación técnica no superada",
                              "editorial": review_mod.EDITORIAL[1], "approved": False})
        return
    if plan["title"]:
        ctx["meta"]["title"] = narrative.resolve(plan["title"], facts)
    extra = _claims(plan, facts, table)
    extra["derivations"] = ready["derivations"]
    report_input = txt_intake.to_report_input(intake, ctx["meta"], extra)[0]
    validation, ledger, semantic = ctx["official"](report_input)
    result.update(report_input=report_input, ledger=ledger, semantic=semantic,
                  validation={"structure": validation["structure"],
                              "delivery_readiness": validation["delivery_readiness"]["state"]})
    if not validation["structure"]["valid"] or ledger["status"] != "ok" or semantic["status"] != "ok":
        ask.append("La narrativa no se pudo registrar en el libro de evidencia.")
        result["status"] = "invalid"
        return
    elements = {e["id"]: e for e in ledger.get("elements") or []}
    statuses = {c["id"]: _support(elements.get(c["id"]) or {}) for c in extra["claims"]}
    identity = identity_mod.load_identity(identity_path) if identity_path else None
    photos, photo_findings = photo_library.load(photos_path)
    result["findings"] += photo_findings
    brief = dict(brief, chart_style=brief.get("chart_style") or plan["chart_style"] or ctx.get("default_chart_style")
                 or "classic")
    seen = len(fig.emitted)                 # las cifras de los registros auxiliares no forman parte del informe
    evidence = evidence_map.build(plan, facts, intake, table, fig, plan_doc.get("claims"), indicators, ctx.get("texts") or ())
    discovery = findings_mod.discover(intake, table, brief, fig, indicators, facts_mod.entity_ids(intake))
    style_notes = style.lint(plan, facts)
    del fig.emitted[seen:]
    result.update(evidence_map=evidence, discovery=discovery, style_notes=style_notes, chart_style=brief["chart_style"])
    split = bool(plan["summary"] and (plan["summary"]["layout"] == "own_page" or not brief["executive_index"]))
    directed, selection, ppi = plan["art_direction"], None, photo_library.TARGET_PPI
    if directed is not None:
        absent = {where for where, key in (("cover", "cover"), ("back", "back_cover"), ("index", "executive_index"))
                  if not brief[key]}
        if not split or brief.get("photography") == "institucional":
            absent.add("summary")
        selection = art_direction.select(plan, directed, photos, brief.get("photography"), bool(brief["avoid_imagery"]),
                                         absent)
        art_direction.apply(plan, selection, photos)
        result["findings"] += selection["warnings"]
        ppi = art_direction.OUTPUT_PPI[directed.get("output", "pantalla")]
    base = (brief, intake, ctx["meta"], [], identity, photos, fig, table, ready["gaps"], {})
    notices = []
    if plan["transcription_confirmed"]:
        notices.append("La transcripción desde los archivos originales fue confirmada por el usuario.")
    boxes, fitted = {}, {}
    # El documento se compone primero en estado **neutro** (todo lo interpretativo sin aceptar): así el diseño y las huellas no
    # dependen de las decisiones, y aplicar una aprobación no cambia lo que se aprobó.
    neutral = [dict(i, state=review_mod.PENDING) for i in items if i["state"] != review_mod.EXCLUDED]
    tagged = set(review_mod.tag(plan, neutral))
    marks = review_mod.marks(neutral)
    approved = False

    index_level = 0

    def composer(measured_figures):
        renderer = compose.Composer(base, plan, facts, ready["pair_gaps"], boxes, split)
        renderer.fitted, renderer.measured_figures, renderer.ppi = fitted, measured_figures, ppi
        renderer.marks, renderer.approved, renderer.index_level = marks, approved, index_level
        renderer.draft_label = "" if approved else "Borrador"
        return renderer

    def render(fallback=None):
        renderer = composer(measure is not None and fallback is None)
        renderer.default_box = fallback
        doc, placements, total = renderer.compose(notices)
        return renderer, doc, placements, total

    def render_trials(items, trial_boxes, trial_fitted):
        renderer = composer(True)
        renderer.boxes, renderer.fitted = trial_boxes, trial_fitted
        return renderer.trials(items)

    emitted = len(fig.emitted)
    result["composition_choices"] = variants.choose(plan, photos, render_trials, measure, brief.get("photography"))
    if plan["summary"] and brief.get("photography") == "institucional":
        plan["summary"]["photo"] = None
    del fig.emitted[emitted:]
    renderer, doc, placements, total = render()
    measured = measure(doc) if measure else None
    if measured is None:            # sin navegador los gráficos se dibujan a un tamaño fijo para que no falte nada
        del fig.emitted[emitted:]
        renderer, doc, placements, total = render((150.0, 80.0))
    else:
        def again():
            nonlocal boxes, fitted, renderer, doc, placements, total, measured
            boxes, fitted = measured["boxes"], {**fitted, **measured["fitted"]}
            del fig.emitted[emitted:]
            renderer, doc, placements, total = render()
            measured = measure(doc) or measured

        again()
        if plan["summary"] and not split and brief["executive_index"] and 1 + int(bool(brief["cover"])) in measured["tight"]:
            split, fitted = True, {}    # el resumen no cabe junto al índice: va en su propia página, sin reducir la letra
            del fig.emitted[emitted:]
            renderer, doc, placements, total = render()
            measured = measure(doc) or measured
            again()
        summary_page = 1 + int(bool(brief["cover"]))
        if split and plan["summary"].get("photo") and summary_page in measured["tight"]:
            plan["summary"]["photo"] = None          # la fotografía no desplaza al resumen
            del fig.emitted[emitted:]
            renderer, doc, placements, total = render()
            measured = measure(doc) or measured
            again()
        narrow = {p["where"] for p in renderer.problems if p["code"] == "PLAN-NARROW"}
        crowded = [(n, page) for n, page in enumerate(plan["pages"], 1)
                   if page["photo"] and page["photo"].get("optional")
                   and (renderer.offset + n - 1 in measured["tight"] or f"página de contenido {n}" in narrow)]
        if crowded:     # con composición fijada, una foto opcional tampoco aprieta ni estrecha lo que prueba la página
            for n, page in crowded:
                result["composition_choices"].append({"page": n, "dropped_photo": page["photo"].get("id"),
                                                      "why": "con ella la exhibición no cabía"})
                page["photo"] = None
            del fig.emitted[emitted:]
            renderer, doc, placements, total = render()
            measured = measure(doc) or measured
            again()
        front = 1 + int(bool(brief["cover"])) + int(split)          # página del índice
        while brief["executive_index"] and (split or not plan["summary"]) and front in measured["tight"] and index_level < 2:
            index_level += 1        # el índice no cabe: primero sin fotografía y después compacto
            del fig.emitted[emitted:]
            renderer, doc, placements, total = render()
            measured = measure(doc) or measured
            again()
    errors = renderer.problems
    result["findings"] += errors

    def assess(document, layout, decided_pages, decided_approval):
        """Comprobaciones del documento y de la selección de fotos."""
        found = review(document, ctx, plan, facts, placements, total, statuses, layout, findings, items, decided_pages,
                       decided_approval)
        if errors:
            found.append({"id": "PLAN-RENDER", "result": "FAIL", "detail": "; ".join(e["message"] for e in errors)})
        if selection is not None:
            placed = sum(i["placed"] for i in selection["assigned"].values())
            found.append({"id": "ART-SELECTION", "result": "WARN" if selection["warnings"] else "PASS",
                          "detail": f"{placed} fotografías colocadas, {len(selection['needs'])} hueco(s) sin candidata adecuada"
                                    + (f", {len(selection['warnings'])} foto(s) fijada(s) que no pasarían la selección"
                                       if selection["warnings"] else "")
                                    + "; la pertinencia es la declarada en el catálogo y la juzga una persona"})
        if selection is not None:
            _selection(selection, placements, photos)
        wanted = art_direction.coverage(brief.get("photography"), _sections(document), photos, selection, renderer.needed,
                                        placements)
        result["photo_coverage"] = wanted
        if art_direction.coverage_check(wanted):
            found.append(art_direction.coverage_check(wanted))
        found.append(visual_of(document, see))
        lost = unseen_calculations(document, plan, facts)
        found.append({"id": "METHOD-NOTE", "result": "FAIL" if lost else "PASS",
                      "detail": (f"cálculos usados cuyo resultado y cautelas no aparecen en el documento: {', '.join(lost)}"
                                 if lost else "cada cálculo estadístico usado aparece en una frase o en su nota de cálculo")})
        alerts = [i for i in evidence["compatibility"] if i["level"] == "alta"]
        objections = evidence["summary"]["with_objections"]
        found.append({"id": "EVIDENCE-MAP", "result": "WARN" if alerts or objections else "PASS",
                      "detail": f"{objections} texto(s) con objeciones en los propios datos y {len(alerts)} aviso(s) alto(s) de "
                                "compatibilidad; ver evidence-map.md (auxiliar: no certifica nada)"})
        found.append({"id": "EDITORIAL-STYLE", "result": "WARN" if style_notes else "PASS",
                      "detail": "; ".join(f"{n['where']}: {n['message']}" for n in style_notes[:4]) or
                                "sin avisos de redacción de estas reglas léxicas"})
        return found

    if selection is not None:
        result["photo_selection"] = _selection(selection, placements, photos)
    # nivel 2 y 3: huellas sobre el documento neutro, antes de aplicar el estado de revisión
    pages_review = review_mod.page_reviews(doc)
    neutral_checks = assess(doc, measured, pages_review, review_mod.APPROVAL[2])
    warnings = [f"{f['code']}: {f['message']}" for f in result["findings"]
                if f["severity"] == "WARNING" and not f["code"].startswith("REVIEW")] \
        + [f"{c['id']}: {c['detail']}" for c in neutral_checks if c["result"] == "WARN"]
    version = review_mod.version_digest(intake, doc, pages_review, items, warnings)
    result["findings"] += review_mod.apply_pages(pages_review, ctx.get("approvals"))
    approval = review_mod.approval_state(ctx.get("approvals"), version)
    attribution = ctx.get("attribution")                # emisor que no es ninguna entidad analizada (RA-07)
    confirmed = review_mod.attribution_confirmed(ctx.get("approvals"), attribution)
    unconfirmed = bool(attribution) and not confirmed
    if attribution:
        result["attribution"] = {**attribution, "confirmed": confirmed}

    fits = measured is not None and not measured["tight"] and not errors
    sound = fits and not unsound(neutral_checks)
    accepted = {i["key"] for i in items if i["state"] == review_mod.ACCEPTED}
    approved = review_mod.editorial_state(items, sound, pages_review, approval, unconfirmed)["approved"]
    marks = review_mod.marks(items)
    review_mod.untag(plan, tagged & accepted)

    def final():
        """La versión que se entrega: mismo diseño que el neutro, con las marcas y el estado reales."""
        renderer = composer(measure is not None and measured is not None)
        renderer.default_box = None if measured is not None else (150.0, 80.0)
        document = renderer.compose(notices)[0]
        return renderer, document, (measure(document) if measure else None) or (None if measured is None else dict(measured))

    layout = measured
    if approved or marks != review_mod.marks(neutral) or tagged & accepted:
        del fig.emitted[emitted:]
        renderer, doc, layout = final()
    checks = assess(doc, layout, pages_review, approval)
    if approved and unsound(checks):                                # sin validación técnica no hay versión aprobada
        approved = False
        del fig.emitted[emitted:]
        renderer, doc, layout = final()
        checks = assess(doc, layout, pages_review, approval)
    if errors:
        result["plan_errors"] = [e["message"] for e in errors]
    failed = [c for c in checks if c["result"] == "FAIL"]
    result["expected"] = expectations(ctx, plan, facts, approved)
    result["assertions"] = assertions(plan, facts)
    result.update(html=doc, total_pages=total, checks=checks,
                  photos={"placed": placements, "needed": renderer.needed, "adjusted_for_fit": {}},
                  photo_resolution=photo_resolution(renderer, photos),
                  logo="profile" if identity is not None and identity.logo is not None else "wordmark",
                  summary_page="propia" if split else ("en el índice" if plan["summary"] else None),
                  pages=[{k: p.get(k) for k in ("number", "composition", "role", "indicators", "traces", "sources")}
                         | {k: narrative.resolve(p[k], facts) for k in ("question", "headline")}
                         | {"exhibits": [e["chart"] for e in p["exhibits"]], "photo": p.get("photo_id")} for p in plan["pages"]],
                  pending_review=[{"id": c["id"], "type": c["type"], "text": c["text"]} for c in extra["claims"]
                                  if c["type"] in ("interpretation", "recommendation")])
    result["status"] = ("ready_for_review" if not failed and layout is not None and not layout["tight"]
                        else "needs_information")
    state = review_mod.editorial_state(items, result["status"] == "ready_for_review" and not unsound(checks),
                                       pages_review, approval, unconfirmed)
    seen = next(c for c in checks if c["id"] == "QE-CHART-VISIBLE")
    result["visual_measurement"] = {"result": seen["result"], "detail": seen["detail"]}
    if seen["result"] == "NOT_TESTED":
        state["technical"] = "validación técnica incompleta: falta comprobar en el navegador qué se ve de los gráficos"
    result["review"] = state
    result["approval_version"] = version
    physical = {n: p["number"] for n, p in enumerate(plan["pages"], 1)}
    if brief["cover"]:
        physical.update(cover=1, title=1)
    if plan["summary"]:
        physical["summary"] = 1 + int(bool(brief["cover"]))
    result["coverage"] = plan["coverage"]
    result["review_sheet"] = review_mod.sheet(ctx["meta"], items, evaluated, state, intake, physical,
                                              list(brief.get("user_questions") or []), ctx.get("approvals"),
                                              ctx.get("review_notes"), evidence_map.notes_by_key(evidence),
                                              pages_review, version, warnings,
                                              [e["assumption"] for e in evaluated if e.get("assumption")],
                                              result.get("attribution"))


def sheet(ctx: dict, photos_path) -> None:
    result = ctx["result"]
    ready = prepare(ctx)
    if ready is None:
        result["questions_for_user"].append("Las brechas no se pudieron registrar en el libro de evidencia.")
        return
    catalogue = facts_mod.sheet(ctx["intake"], ctx["table"], ready["facts"])
    catalogue["como_afirmar"] = CLAIM_HELP
    seen = len(ctx["fig"].emitted)
    indicators = facts_mod.indicator_ids(ctx["intake"], ctx["table"])
    catalogue["hallazgos"] = findings_mod.discover(ctx["intake"], ctx["table"], ctx["brief"], ctx["fig"], indicators,
                                                   facts_mod.entity_ids(ctx["intake"]))
    catalogue["compatibilidad"] = evidence_map.compatibility(ctx["intake"], ctx["table"], ctx.get("texts") or ())
    catalogue["analisis_estadistico"] = claims_stats.catalogue(ctx["intake"], ctx["table"], ctx["fig"], indicators,
                                                              facts_mod.entity_ids(ctx["intake"]))
    del ctx["fig"].emitted[seen:]
    catalogue["cocientes_posibles"] = claims.ratio_candidates(ctx["table"], facts_mod.indicator_ids(ctx["intake"], ctx["table"]))
    if photos_path:
        photos, findings = photo_library.load(photos_path)
        result["findings"] += findings
        catalogue["fotos"] = photo_list(photos)
        catalogue["direccion_artistica"] = ART_HELP
    result["facts_sheet"] = json.loads(json.dumps(catalogue, ensure_ascii=False, default=str))
    result["plan_draft"] = draft(ctx, ready)
    result["questions_for_the_person"] = catalogue_questions = relation_questions(ctx["intake"], ctx["table"])
    if catalogue_questions:
        result["facts_sheet"]["preguntas_para_la_persona"] = catalogue_questions
    result["status"] = "facts_ready"
