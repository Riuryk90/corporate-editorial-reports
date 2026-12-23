#!/usr/bin/env python3
"""Control semántico y revisión editorial (**[EXPERIMENTAL]**, CER-MACRO-08).

Todo texto que escribe el redactor entra en un inventario y pertenece a un canal:

- **factual**: formado solo por afirmaciones calculadas; lo redacta el motor y es lo único que figura como verificado;
- **interpretive**: lecturas, hipótesis y recomendaciones libres, ligadas a las afirmaciones que sustentan sus premisas;
- **label**: título, rótulos, temas y preguntas libres.

El canal depende de cómo está construido el texto, no de sus palabras ni de la clase que el redactor le ponga. Lo que no es
factual queda sin verificar hasta que una persona lo decide en la hoja de revisión. La decisión se liga a la huella del texto y
de su evidencia: si cambian, deja de valer. El archivo de decisiones es un registro, **no una firma**: el motor no puede saber
quién lo escribió.
"""

from __future__ import annotations

import hashlib
import json
import re

import claims
import narrative
from txt_intake import plain

REVIEW_VERSION = "1"
DECISIONS = ("accept", "correct", "exclude")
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


def data_digest(intake: dict) -> str:
    rows = sorted([o["entity"], o["indicator"], o["unit"], str(o["period"][2]), str(o["value"])] for o in intake["observations"])
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode("utf-8")).hexdigest()


def inventory(plan: dict, facts: dict, evaluated: list, intake: dict, authored_title=None) -> list:
    """Cada texto del redactor con su canal, evidencia, operaciones, avisos y huella."""
    verified = narrative.verified_claims(facts)
    by_claim = {c["id"]: c for c in evaluated}
    sources = {s["id"]: s["title"] or s["file"] for s in intake["sources"]}
    others = [e for e in intake["entities"] if e != intake.get("focus")]
    everything = data_digest(intake)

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
        operations = [{k: by_claim[r][k] for k in ("id", "op", "operation", "status", "text", "result", "indicator", "entity",
                                                   "period", "unit", "comparators", "polarity", "scope")}
                      for r in used if r in by_claim]
        references = [{"ref": r, "label": facts[r]["label"], "value": facts[r]["text"]} for r in used if r not in by_claim]
        ids = [d for r in used for d in facts[r]["data"]]
        data = [x for x in (row(i) for i in dict.fromkeys(ids)) if x]
        shown = narrative.resolve(text, facts)
        sealed = [key, channel, kind, shown, [[o["text"], str(o["result"])] for o in operations], data,
                  [[r["label"], r["value"]] for r in references], everything if channel != "factual" else None]
        items.append({"key": key, "content_page": number, "where": where, "channel": channel, "kind": kind, "text": shown,
                      "verdict": "verificada por cálculo" if channel == "factual" else "sin verificar",
                      "operations": operations, "references": references, "data": data,
                      "sources": sorted({d["source"] for d in data}),
                      "signals": [] if channel == "factual" else signals(shown, others), "excludable": excludable,
                      "digest": hashlib.sha256(json.dumps(sealed, ensure_ascii=False, default=str).encode("utf-8")).hexdigest(),
                      "state": PENDING, "comment": ""})
    return items


# ------------------------------------------------------------------------------------------------ decisiones
def apply(items: list, document) -> list:
    """Aplica un archivo de decisiones al inventario. Devuelve hallazgos; nunca acepta nada por omisión."""
    if document is None:
        return []
    decisions = document.get("decisions") if isinstance(document, dict) else None
    if not isinstance(document, dict) or document.get("review_version") != REVIEW_VERSION or not isinstance(decisions, dict) \
            or any(not isinstance(d, dict) or d.get("decision") not in DECISIONS for d in decisions.values()):
        return [{"code": "REVIEW-FILE", "severity": "ERROR", "message": "el archivo de decisiones no es el que exporta la hoja "
                 "de revisión (versión 1, con `decision` accept, correct o exclude)"}]
    findings, keys = [], {i["key"] for i in items}
    for item in items:
        decision = decisions.get(item["key"])
        if decision is None:
            continue
        item["comment"] = str(decision.get("comment") or "")[:600]
        if decision.get("digest") != item["digest"]:
            item["state"] = STALE
        elif decision["decision"] == "accept":
            item["state"] = ACCEPTED
        elif decision["decision"] == "exclude" and item["excludable"]:
            item["state"] = EXCLUDED
        else:
            item["state"] = CORRECT
    stale = [i["key"] for i in items if i["state"] == STALE] + sorted(set(decisions) - keys)
    if stale:
        findings.append({"code": "REVIEW-STALE", "severity": "WARNING", "message": "decisiones que ya no valen porque cambió el "
                         f"texto, la evidencia o la ubicación: {', '.join(stale[:12])}"})
    return findings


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


def editorial_state(items: list, technical_ok: bool) -> dict:
    count = {s: sum(i["state"] == s for i in items) for s in (PENDING, ACCEPTED, CORRECT, EXCLUDED, STALE)}
    if count[CORRECT]:
        editorial = EDITORIAL[1]
    elif count[PENDING] or count[STALE] or not technical_ok or not items:
        editorial = EDITORIAL[0]
    else:
        editorial = EDITORIAL[2]
    return {"draft": "borrador generado",
            "technical": "validación técnica superada" if technical_ok else "validación técnica no superada",
            "editorial": editorial, "approved": editorial == EDITORIAL[2], "counts": count, "items": len(items),
            "channels": {c: sum(i["channel"] == c for i in items) for c in CHANNELS}}


def marks(items: list) -> set:
    """Claves cuyo texto interpretativo aún no ha aceptado una persona: se señalan en el documento."""
    return {i["key"] for i in items if i["channel"] == "interpretive" and i["state"] != ACCEPTED}


def _asserts(text: str) -> bool:
    """¿El rótulo afirma algo? Solo sirve para señalarlo; las palabras nunca conceden ni quitan verificación."""
    return bool(signals(re.sub(r"\(?\b(menor|mayor) es mejor\b\)?", "", text), []))     # describe la regla, no afirma


def tag(plan: dict, items: list) -> list:
    """Añade ◇ a lo que nadie ha aceptado y no tiene otra marca en la página: rótulos libres que afirman algo, entradillas y
    notas libres. Devuelve las claves señaladas."""
    pending = {i["key"] for i in items if i["state"] not in (ACCEPTED, EXCLUDED)
               and (i["channel"] == "label" and _asserts(i["text"])
                    or i["channel"] == "interpretive" and i["key"].endswith((".lead", ".note")))}
    out = []

    def mark(holder, field, key):
        if key in pending and holder.get(field):
            holder[field] += "\u00a0◇"
            out.append(key)

    mark(plan.get("cover") or {}, "kicker", "cover.kicker")
    blocks = [("summary", plan["summary"])] if plan["summary"] else []
    blocks += [(f"p{n}", page) for n, page in enumerate(plan["pages"], 1)]
    for key, block in blocks:
        if key != "summary":
            for field in ("topic", "lead", "note"):
                mark(block, field, f"{key}.{field}")
        for n, figure in enumerate(block["figures"], 1):
            mark(figure, "label", f"{key}.figure{n}.label")
        for n, exhibit in enumerate(block.get("exhibits", []), 1):
            mark(exhibit, "title", f"{key}.exhibit{n}.title")
    return out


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
.meta{font-size:12px;color:#5a6673;display:flex;flex-wrap:wrap;gap:4px 14px}
.text{font-size:17px;margin:8px 0;font-family:Georgia,serif}
.warn{color:#8a4b00;font-size:13px;margin:4px 0}
details{font-size:13px;margin:6px 0}table{border-collapse:collapse;width:100%;margin:6px 0;font-size:12.5px}
td,th{border-bottom:1px solid #e6e2d9;padding:3px 6px;text-align:left;vertical-align:top}
fieldset{border:0;padding:0;margin:8px 0 0;display:flex;flex-wrap:wrap;gap:14px;align-items:center}
textarea{width:100%;box-sizing:border-box;font:inherit;font-size:13px;margin-top:6px}
.state{font-weight:700}
.diff{color:#0e2338;font-weight:700;font-size:13px;margin:4px 0}.was{color:#5a6673;font-size:13px;margin:3px 0}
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
const chosen = {};
const verbs = {accept: 'aceptada', correct: 'pidió corrección', exclude: 'excluida', '': 'sin decisión'};
data.items.forEach(i => { const d = {aceptada: 'accept', corregir: 'correct', excluida: 'exclude'}[i.state];
  // un comentario sobre un texto que ya cambió no se vuelve a exportar como si fuera del nuevo: se muestra aparte
  chosen[i.key] = {decision: d || null, comment: i.state === 'invalidada' ? '' : i.comment || ''}; });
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
  if (i.state === 'invalidada') box.append(el('p', {class: 'warn'}, 'La decisión anterior dejó de valer: cambió el texto o su evidencia.'));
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

// Pide atención: decisión caducada, o texto sin verificar con un aviso o una objeción de la evidencia. Solo ordena la
// revisión: no decide nada ni cambia qué significa cada decisión.
const urgent = i => i.state === 'invalidada' || (i.channel !== 'factual' && (i.signals.length > 0 || !!i.evidence));
const section = i => i.where.split(' · ')[0];
const open_ = list => list.filter(i => !chosen[i.key].decision).length;

function summary() {
  const n = {accept: 0, correct: 0, exclude: 0, none: 0};
  data.items.forEach(i => { n[chosen[i.key].decision || 'none']++; });
  document.getElementById('count').textContent = 'Sin decidir: ' + n.none + ' (piden atención: '
    + open_(data.items.filter(urgent)) + ') · aceptadas: ' + n.accept + ' · a corregir: ' + n.correct
    + ' · excluidas: ' + n.exclude;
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
  const decisions = {};
  data.items.forEach(i => { const c = chosen[i.key];
    if (c.decision) decisions[i.key] = {decision: c.decision, digest: i.digest, comment: c.comment}; });
  const out = JSON.stringify({review_version: data.version, data_digest: data.data_digest, decisions: decisions}, null, 1);
  const link = el('a', {download: 'decisiones.json'});
  link.href = URL.createObjectURL(new Blob([out], {type: 'application/json'}));
  document.body.append(link); link.click(); link.remove();
});
document.getElementById('load').addEventListener('change', event => {
  const file = event.target.files[0]; if (!file) return;
  file.text().then(text => { const doc = JSON.parse(text); let stale = 0;
    data.items.forEach(i => { const d = (doc.decisions || {})[i.key];
      if (!d) return;
      if (d.digest !== i.digest) { stale++; return; }
      chosen[i.key] = {decision: d.decision, comment: d.comment || ''}; });
    draw();
    if (stale) alert(stale + ' decisiones no se cargaron: cambió el texto o la evidencia.'); })
    .catch(() => alert('No es un archivo de decisiones válido.'));
});
if (data.differential) document.getElementById('filter').value = 'changed';
draw();
"""


def sheet(meta: dict, items: list, evaluated: list, state: dict, intake: dict, physical: dict, questions: list,
          previous=None, notes=None, evidence=None) -> str:
    """HTML autónomo, sin red ni dependencias. Todo el contenido llega como datos y se escribe con textContent."""
    used = {o["id"] for i in items for o in i["operations"]}
    for item in items:                  # objeciones del mapa de evidencias junto al texto que se decide
        if (evidence or {}).get(item["key"]):
            item["evidence"] = evidence[item["key"]]
    gone = differences(items, previous, notes)
    payload = {"differential": previous is not None, "version": REVIEW_VERSION, "data_digest": data_digest(intake), "items": items, "channels": CHANNELS,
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
            f'<p>Solo lo «factual» está calculado. Aprobar es su decisión; el archivo exportado no es una firma '
            f'ni identifica a quien lo exportó.</p>'
            f'<div class="bar"><select id="filter" aria-label="Filtrar"><option value="all">Todo</option>{changed}<option value="priority">'
            f'Sin decidir que piden atención</option><option value="open">Sin decidir</option><option value="interpretive">Interpretaciones</option><option value="factual">Factual</option>'
            f'<option value="label">Rótulos</option></select><button id="bulk-factual">Aceptar lo factual sin avisos</button>'
            f'<button id="bulk-label">Aceptar rótulos sin avisos</button><button id="export">Exportar decisiones</button>'
            f'<label class="file">Cargar decisiones <input type="file" id="load" accept=".json"></label></div></header>\n'
            f'<main>{intro}{asked}<div id="list"></div>{rest}</main>\n<script type="application/json" id="data">{blob}</script>\n'
            f'<script>{_SCRIPT}</script>\n</body></html>\n')
