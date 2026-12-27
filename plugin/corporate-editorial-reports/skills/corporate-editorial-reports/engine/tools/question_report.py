#!/usr/bin/env python3
"""Informe comparativo A4 horizontal, una pregunta por página (**[EXPERIMENTAL]**, CER-MACRO-04/05).

No es un segundo motor: la entrada se convierte en un `report-input` v0.2 (las preguntas son sus secciones y las respuestas
sus afirmaciones), que pasa por las mismas etapas que el resto de informes: validación (FUNC-02), libro de evidencia
(FUNC-03) y composición semántica (FUNC-04). Sobre ese modelo, `pageplan` decide las páginas y `premium` las dibuja;
aquí se orquesta, se mide la cabida en el navegador y se revisa que cada cifra y cada afirmación se conserven.

    solicitud/resumen → datos (TXT, CSV, XLSX, DOCX, JSON) → report-input → validación + libro + modelo semántico
                      → plan de páginas → HTML → cabida medida → revisión → PDF

Límites deliberados: no inventa datos, comparadores, causas ni juicios; «mejor» solo si los datos declaran la polaridad; si
no hay información para el número de páginas pedido, lo dice en vez de rellenar; una fotografía conceptual no es evidencia.
Salida 0 = borrador listo para revisión humana (**nunca** aprobado); 1 = falta información; 2 = entrada inválida.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import art_direction  # noqa: E402
import compose  # noqa: E402
import evidence_map  # noqa: E402
import geometry  # noqa: E402
import identity as identity_mod  # noqa: E402
import inputs  # noqa: E402
import pageplan  # noqa: E402
import pdf_build  # noqa: E402
import pdf_inspect  # noqa: E402
import photo_contrast  # noqa: E402
import photo_library  # noqa: E402
import planned  # noqa: E402
import premium  # noqa: E402
import layout_probe  # noqa: E402
import quality  # noqa: E402
import request_brief  # noqa: E402
import review as review_mod  # noqa: E402
import statements  # noqa: E402
import txt_intake  # noqa: E402
from pageplan import Figures, QuestionError, comparable, shown_in  # noqa: E402

VERSION = "0.2"
HERE = os.path.dirname(os.path.abspath(__file__))
PHOTO_LIMIT_PCT = premium.PHOTO_LIMIT_PCT
MAX_ENTITIES = pageplan.MAX_ENTITIES
esc = lambda v: html.escape(str(v), quote=True)
pick_photo = photo_library.pick
_CAUSAL = re.compile(r"\b(porque|debido a|gracias a|a causa de|explica(do)? por|impulsad[oa] por|provocad[oa] por|como resultado de)\b",
                     re.I)


# ------------------------------------------------------------------------------------------------ cabida
# Niveles de ajuste de una página de pregunta: 0 con fotografía · 1 sin fotografía · 2 sin fotografía y compacta.
MAX_LEVEL = 2
_PROBE = """<script>(function(){var bad=[];document.querySelectorAll('section.page').forEach(function(p,i){
var out=false;p.querySelectorAll('.content,.panel-text').forEach(function(c){var B=c.getBoundingClientRect();
c.querySelectorAll('h1,h2,h3,p,table,svg,li,.foot,.stat,.cell').forEach(function(e){var r=e.getBoundingClientRect();
if(r.width&&r.height&&(r.bottom>B.bottom+1||r.right>B.right+1||r.top<B.top-1))out=true})});
p.querySelectorAll('.body,.exhibit,.aside,.duo>div,.cell').forEach(function(x){var X=x.getBoundingClientRect();
x.querySelectorAll('table,svg,.stat,.cell,.places,.legend,h3,p').forEach(function(e){var r=e.getBoundingClientRect();
if(r.width&&r.height&&(r.bottom>X.bottom+1||r.right>X.right+1))out=true})});
p.querySelectorAll('svg.chart').forEach(function(g){var W=g.viewBox.baseVal.width,H=g.viewBox.baseVal.height;
g.querySelectorAll('text').forEach(function(t){var b=t.getBBox();if(b.x<-.8||b.x+b.width>W+.8||b.y+b.height>H+1.5)out=true})});
p.querySelectorAll('.stat .v,.cell .v,.giant,.duohead .v').forEach(function(v){var q=v.parentElement.getBoundingClientRect();
if(v.getBoundingClientRect().right>q.right+1||v.scrollWidth>v.clientWidth+2&&v.clientWidth>0)out=true});
p.querySelectorAll('.fin td,.fin th').forEach(function(c){if(c.scrollWidth>c.clientWidth+1)out=true});if(out)bad.push(i+1)});
document.title='FIT['+bad.join(' ')+']'})()</script>"""


def measure_with_browser(doc: str):
    """Números de página cuyo contenido se sale de su caja, medidos en el navegador local; None si no se pudo medir.
    La sonda se inyecta solo en una copia temporal (el HTML entregado no lleva scripts): deja el resultado en el título del
    documento, se imprime a un PDF temporal y el título se lee de ese PDF."""
    edge = pdf_build.find_edge()
    if edge is None:
        return None
    with tempfile.TemporaryDirectory(prefix="qreport-", ignore_cleanup_errors=True) as tmp:
        probe, out = os.path.join(tmp, "probe.html"), os.path.join(tmp, "probe.pdf")
        with open(probe, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(doc.replace("</body>", _PROBE + "</body>"))
        try:
            pdf_build.print_to_pdf(edge, probe, out)
            with open(out, "rb") as fh:
                title = pdf_inspect.inspect_pdf(fh.read())["title"] or ""
        except Exception:  # sin medición no hay «cabe»: se informa como no probado
            return None
    found = re.fullmatch(r"FIT\[([\d ]*)\]", title)
    return None if found is None else [int(x) for x in found[1].split()]


# ------------------------------------------------------------------------------------------------ revisión propia
def _visible(fragment: str) -> str:
    fragment = re.sub(r"<style.*?</style>|<title>.*?</title>", " ", fragment, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment))


_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_SECTION = re.compile(r'<section class="page[^"]*" data-kind="(\w+)"(?: data-question="(\d+)")?.*?</section>', re.S)


def review(doc: str, brief: dict, intake: dict, pages: list, fig: Figures, table: dict, placements: list, total: int,
           statuses: dict | None = None) -> list:
    """Comprobaciones técnicas y editoriales sobre el HTML generado. Cada una: id, resultado y detalle."""
    checks = []

    def add(ident, ok, detail, level="FAIL"):
        checks.append({"id": ident, "result": "PASS" if ok else level, "detail": detail})

    sections = [(m.group(1), m.group(2), m.group(0)) for m in _SECTION.finditer(doc)]
    content = sum(k == "question" for k, _q, _s in sections)
    add("PAGES-CONTENT", content == brief["content_pages"], f"{content} páginas de contenido; pedidas {brief['content_pages']}")
    add("PAGES-TOTAL", len(sections) == total, f"{len(sections)} páginas en total (portada, índice, contenido, contraportada)")
    page_format = geometry.from_brief(brief)
    add("ORIENTATION", f"size:{page_format.css_size}" in doc, f"todas las páginas declaradas en {page_format.label}")
    index = dict(re.findall(r'<td class="a" data-answer="(\d+)">(.*?)</td>', doc))
    body = dict(re.findall(r'<p class="answer" data-answer="(\d+)">(.*?)</p>', doc))
    add("ANSWERS-MATCH", not brief["executive_index"] or index == body, "el índice repite literalmente las respuestas")
    add("ANSWERS-TRACED", all(p.get("traces") for p in pages), "cada página cita sus cálculos y su fuente")
    if statuses is not None:
        weak = sorted(k for k, v in statuses.items() if v != "TRACEABLE")
        add("CLAIMS-TRACEABLE", not weak, f"{len(statuses)} respuestas registradas en el libro de evidencia como afirmaciones"
            + ("" if not weak else f"; sin respaldo trazable: {weak}"))

    # conservación: cada serie que una página dice mostrar tiene su cifra escrita en ella
    absent = []
    texts = {q: _visible(s) for k, q, s in sections if k == "question"}
    for number, page in enumerate(pages, 1):
        text = texts.get(str(number), "")
        for name, entity in sorted(shown_in(page, intake, table)):
            row = table[name][entity]
            if page.get("layout") == "diverging":
                wanted = [fig.pct(row["pct"])] if row["pct"] is not None else []
                wanted += [fig.delta(row["delta"], name, "%")] if row["new"]["unit"] == "%" else []
                if wanted and not any(w in text for w in wanted):
                    absent.append(f"p.{number} {name}")
                continue
            if page.get("layout") == "bridge" and name != page["indicators"][0]:
                wanted = fig.delta(row["delta"], name, row["new"]["unit"])
            else:
                wanted = fig.value(row["new"])
            if not all(part in text for part in wanted.split()):
                absent.append(f"p.{number} {name} ({entity})")
    add("VALUES-CONSERVED", not absent, "cada serie asignada a una página tiene su cifra escrita en ella" if not absent
        else f"cifras ausentes: {'; '.join(absent[:6])}")

    allowed = set()
    for text in fig.emitted:
        allowed.update(_NUMBER.findall(text))
    for o in intake["observations"]:
        allowed.update(_NUMBER.findall(f"{o['indicator']} {o['entity']} {o['unit']} {o['period'][2]}"))
    for extra in [s["title"] or s["file"] for s in intake["sources"]] + [p["question"] for p in pages] + \
            [p.get("topic") or "" for p in pages] + [brief.get("title") or "", brief.get("organization") or ""]:
        allowed.update(_NUMBER.findall(extra))
    for o in intake["observations"]:
        allowed.add(o["period"][2])
    allowed.update(_NUMBER.findall(f"{intake['periods'][0][2]} {intake['periods'][1][2]}"))
    allowed.update(str(n) for n in range(0, max(total, len(intake["entities"]), 12) + 1))
    unknown = sorted({n for k, _q, s in sections if k in ("question", "index") for n in _NUMBER.findall(_visible(s))} - allowed)
    add("NUMBERS-SOURCED", not unknown, "ninguna cifra sin origen" if not unknown else f"cifras sin origen: {unknown[:8]}")
    causal = [p["number"] for p in pages if _CAUSAL.search(f"{p.get('headline', '')} {p.get('answer', '')}")]
    add("NO-CAUSAL-CLAIMS", not causal, "ningún titular ni respuesta atribuye causas" if not causal
        else f"lenguaje causal sin evidencia en las páginas {causal}")
    interior = [p for p in placements if not p.get("exception")]
    add("PHOTO-SURFACE", all(p["surface_pct"] < PHOTO_LIMIT_PCT for p in interior),
        f"{len(interior)} fotos interiores, máximo {max((p['surface_pct'] for p in interior), default=0)} % de la página "
        f"(límite < {PHOTO_LIMIT_PCT:.0f} %); portada y contraportada son excepciones declaradas")
    ids = [p["photo"] for p in placements]
    add("PHOTO-UNIQUE", len(ids) == len(set(ids)), "ninguna fotografía repetida")
    add("PHOTO-RIGHTS", all(p["distribution"] for p in placements),
        "todas declaran autorización de distribución" if all(p["distribution"] for p in placements)
        else "hay fotografías sin autorización de distribución: el informe es solo para uso privado", "WARN")
    repeats = [pages[i]["number"] for i in range(2, len(pages))
               if len({(p.get("layout"), p.get("slot")) for p in pages[i - 2:i + 1]}) == 1]
    add("LAYOUT-VARIETY", not repeats, "no hay tres páginas seguidas con la misma composición" if not repeats
        else f"tres composiciones iguales seguidas hasta las páginas {repeats}", "WARN")
    shown = set()
    for page in pages:
        shown |= shown_in(page, intake, table)
    missing = sorted(f"{n} ({e})" for n, rows in table.items() for e in rows if (n, e) not in shown)
    add("DATA-SHOWN", not missing, "todo dato comparable aparece en alguna página" if not missing
        else f"{len(missing)} serie(s) sin página: {'; '.join(missing[:6])}", "WARN")
    return checks


def check_pdf(data: bytes, total: int, page_format: geometry.Geometry = geometry.A4_LANDSCAPE) -> list:
    info = pdf_inspect.inspect_pdf(data)
    width, height = page_format.size_pt      # el tamaño exacto incluye la orientación
    sized = all(abs(p["width_pt"] - width) < 1.5 and abs(p["height_pt"] - height) < 1.5 for p in info["pages"])
    fonts = all(f.get("embedded") for f in info["fonts"])
    smallest = min((r["size"] for p in info["pages"] for r in p["runs"] if r["text"].strip()), default=0)
    return [{"id": "PDF-PAGES", "result": "PASS" if info["page_count"] == total else "FAIL",
             "detail": f"{info['page_count']} páginas en el PDF; esperadas {total}"},
            {"id": page_format.pdf_check, "result": "PASS" if sized else "FAIL", "detail": "tamaño de cada página del PDF"},
            {"id": "PDF-FONTS", "result": "PASS" if fonts else "FAIL", "detail": "tipografías incrustadas"},
            {"id": "PDF-MIN-TYPE", "result": "PASS" if smallest >= 7.95 else "WARN",
             "detail": f"cuerpo más pequeño del PDF: {round(smallest, 2)} pt (piso experimental de 8 pt)"}]


def check_photo_resolution(data: bytes, photos: list, document: str) -> list:
    """¿Dibuja cada página del PDF la fotografía que el documento le incrustó? Se compara por página, por contenido (los
    bytes incrustados, cuando el navegador los conserva) y se mide la escala a la que se dibuja. Anota en cada fotografía
    `in_pdf` (True, False o None si la identidad no se pudo comprobar) y `ppi_drawn`."""
    if not photos:
        return []

    def result(state, detail):
        return [{"id": "PDF-PHOTO-RESOLUTION", "result": state, "detail": detail}]

    try:
        pages = pdf_inspect.page_images(data)
    except pdf_inspect.PdfInspectError as exc:
        return result("NOT_TESTED", f"no se pudieron leer las imágenes de cada página del PDF: {exc}")
    sections = re.findall(r'<section class="page.*?</section>', document, re.S)
    lost, unproven, enlarged, scales = [], [], [], []
    for item in photos:
        number, where = item["page"], f"p.{item['page']} {item['photo']}"
        inside = lambda seq: seq[number - 1] if 0 < number <= len(seq) else []
        figure = re.search(r'data-photo="' + re.escape(html.escape(item["photo"])) + r'"(?:(?!</figure>).)*?'
                           r"data:image/[\w+.-]+;base64,([A-Za-z0-9+/=]+)", "".join(inside(sections)), re.S)
        digest = hashlib.sha256(base64.b64decode(figure[1])).hexdigest() if figure else None
        same = [d for d in inside(pages) if d["sha256"] == digest]
        item["in_pdf"] = bool(same) or None
        if not same:      # recodificada (PNG o recorte del navegador): un JPEG con otros bytes es otra imagen
            same = [d for d in inside(pages)
                    if (d["width"], d["height"]) == tuple(item["embedded_px"]) and not (figure and d["jpeg"])]
            (unproven if same else lost).append(where)
            item["in_pdf"] = None if same else False
        if same:
            ppi = min(min(d["width"] / (d["draw_w_pt"] / 72), d["height"] / (d["draw_h_pt"] / 72))
                      for d in same if d["draw_w_pt"] and d["draw_h_pt"])
            item["ppi_drawn"] = round(ppi)
            scales.append(item["ppi_drawn"])
            if ppi < 0.9 * item["ppi_embedded"]:
                enlarged.append(f"{where} ({item['ppi_drawn']} ppp)")
    if lost:
        return result("WARN", f"el PDF no dibuja en su página la imagen incrustada en: {', '.join(lost)}")
    if enlarged:
        return result("WARN", f"dibujadas más grandes que su hueco, con menos resolución de la declarada: {', '.join(enlarged)}")
    if unproven:
        return result("NOT_TESTED", f"identidad por contenido no comprobable en: {', '.join(unproven)} (el PDF lleva la imagen "
                                    "recodificada); en su página hay una de las dimensiones incrustadas")
    return result("PASS", f"{len(photos)} fotografía(s): cada página dibuja la imagen que se le incrustó (mismos bytes); a la "
                          f"escala dibujada, la de menor resolución queda en {min(scales)} ppp (pedida {photos[0]['ppi_requested']})")


# ------------------------------------------------------------------------------------------------ etapas oficiales
def _stage(script: str, data: bytes) -> dict:
    proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", os.path.join(HERE, script)]
                          + (["--format", "json"] if script == "validate_input.py" else []) + ["-"],
                          input=data, capture_output=True, timeout=120, check=False)
    if proc.returncode not in (0, 1):
        raise QuestionError(f"{script} rechazó los datos (código {proc.returncode})")
    return json.loads(proc.stdout.decode("utf-8"))


def _official(report_input: bytes) -> tuple:
    validation = _stage("validate_input.py", report_input)
    ledger = _stage("evidence_ledger.py", report_input)
    semantic = _stage("editorial_composer.py", report_input)
    return validation, ledger, semantic


def _page_records(page: dict, table: dict) -> tuple:
    """(datos, derivaciones) que respaldan la respuesta de una página."""
    names = page["indicators"] or list(table)
    data, derivations = [], []
    for name in names:
        for row in (table.get(name) or {}).values():
            data += [row["ids"]["old"], row["ids"]["new"]]
            derivations += row["trace"]
    return data, derivations


def _claims(pages: list, table: dict, gaps: list) -> dict:
    """Las preguntas como secciones y las respuestas como afirmaciones; las brechas como cálculos verificables."""
    extra = {"derivations": [], "claims": [], "suggested_sections": []}
    gap_ids = {}
    for i, gap in enumerate(gaps, 1):
        gap_ids[gap["indicator"]] = f"G-{i:03d}"
        extra["derivations"].append({"id": f"G-{i:03d}", "op": gap["op"], "inputs": gap["inputs"]})
    for i, page in enumerate(pages, 1):
        data, derivations = _page_records(page, table)
        derivations += [gap_ids[n] for n in page["indicators"] if n in gap_ids]
        extra["claims"].append({"id": f"C-{i:03d}", "type": "fact", "text": page["answer"], "data_refs": data,
                                **({"derivation_ids": sorted(set(derivations))} if derivations else {})})
        extra["suggested_sections"].append({"id": f"SEC-{i:03d}", "role": "findings", "title": page["question"][:200],
                                            "claim_ids": [f"C-{i:03d}"], "data_ids": data[:40]})
    return extra, gap_ids


# ------------------------------------------------------------------------------------------------ construcción
def build(brief_result: dict, files: list, identity_path: str | None = None, photos_path: str | None = None,
          draft: bool = False, measure=measure_with_browser, originals: list | None = None, plan: dict | None = None,
          facts_only: bool = False, approvals: dict | None = None, review_notes: dict | None = None,
          default_chart_style: str | None = None, see=None) -> dict:
    """Construye en memoria (la medición usa una copia temporal). `status`: ready_for_review | needs_information | invalid."""
    wanted = brief_result["brief"]
    page_format = geometry.get(wanted.get("page_size") or "A4", wanted.get("orientation") or "landscape")
    with photo_library.page_slots(page_format.slots if page_format else None):      # los huecos de foto de ese formato
        return _build(brief_result, files, identity_path, photos_path, draft, measure, originals, plan, facts_only,
                      approvals, review_notes, default_chart_style, see)


def _build(brief_result, files, identity_path, photos_path, draft, measure, originals, plan, facts_only, approvals,
           review_notes, default_chart_style, see) -> dict:
    brief = dict(brief_result["brief"])
    result = {"version": VERSION, "status": "invalid", "brief": brief_result, "findings": [], "questions_for_user": [],
              "html": None, "benchmark": None}
    if brief.get("imagery") == "none" and photos_path:
        result["findings"].append({"code": "IMG-DECLINED", "severity": "WARNING", "where": "fotografías",
                                   "message": "la solicitud pide un informe sin fotografías: el catálogo no se usa"})
        photos_path = None
    ask = result["questions_for_user"]
    try:
        files = [inputs.as_text(name, raw) for name, raw in files]
    except inputs.InputError as exc:
        result["findings"].append({"code": "INPUT-FORMAT", "severity": "ERROR", "message": str(exc)})
        ask.append(str(exc))
        return result
    statement = statements.convert(files) if originals is None else None     # estados financieros en TXT
    if statement:
        files = statement["files"]
    intake = txt_intake.parse(files, brief.get("compare"))
    result.update(findings=list(intake["findings"]), benchmark=intake["benchmark"])
    if statement:
        anchored = [f for f in txt_intake.verify_anchors(intake, statement["originals"]) if f["code"] != "ANCHOR-UNUSED"]
        result["findings"] += statement["findings"] + anchored
        result["statement"] = statement["summary"]
        intake["account_codes"], intake["statement"] = statement["codes"], statement["summary"]
        errors = [f for f in statement["findings"] + anchored if f["severity"] == "ERROR"]
        if errors:
            intake["ok"] = False
            intake["findings"] = intake["findings"] + errors
    if originals is not None:
        anchored = txt_intake.verify_anchors(intake, originals)
        result["findings"] += anchored
        if any(f["severity"] == "ERROR" for f in anchored):
            intake["ok"] = False
            intake["findings"] = intake["findings"] + anchored
    if not brief.get("focus_entity") and intake["focus"]:
        brief["focus_entity"] = intake["focus"]
    if brief.get("focus_entity"):
        match = [n for n in intake["entities"] if txt_intake.plain(n) == txt_intake.plain(brief["focus_entity"])]
        intake["focus"] = match[0] if match else intake["focus"]
    emitter = identity_mod.load_identity(identity_path).org_name if identity_path and not brief.get("organization") else None
    organization = brief.get("organization") or emitter \
        or (intake["focus"] if intake["focus"] != txt_intake.OWN else None) \
        or (intake["entities"][0] if len(intake["entities"]) == 1 and intake["entities"][0] != txt_intake.OWN else None)
    authored = plan is not None or facts_only      # con plan del agente, las páginas las decide el plan
    pending = [q for q in brief_result["questions_for_user"]
               if not (organization and "organización" in q) and not (authored and "páginas" in q)]
    ask += pending
    result["brief"] = {**brief_result, "questions_for_user": pending}     # lo que ya se sabe no se vuelve a preguntar
    ask += brief_result["problems"]
    if not intake["ok"]:
        ask += [f["message"] for f in intake["findings"] if f["severity"] == "ERROR"]
        result["status"] = "needs_information" if intake["observations"] else "invalid"
        return result
    if ask or (brief["content_pages"] is None and not authored):
        result["status"] = "needs_information"
        return result
    if intake["benchmark"] == "competitive" and not intake["focus"]:
        ask.append("¿Cuál de las entidades es la propia? Sin indicarlo, las respuestas comparan a todas por igual.")
    if len(intake["entities"]) > MAX_ENTITIES:
        ask.append(f"Hay {len(intake['entities'])} entidades; una página admite {MAX_ENTITIES}. ¿Cuáles deben compararse?")
        result["status"] = "needs_information"
        return result
    organization = organization or "Organización"
    # RA-07: el emisor pedido no es ninguna entidad analizada. Se compara con lo que se pidió, no con el foco deducido de los
    # datos; el aviso es el mismo confirmado o no (la confirmación la da una persona en la hoja y no cambia lo aprobado).
    requested = brief_result["brief"]
    attribution = review_mod.attribution(requested.get("organization"), requested.get("focus_entity"), intake["entities"])
    if attribution:
        result["findings"].append({"code": "ORG-MISMATCH", "severity": "WARNING", "where": "emisor",
                                   "message": attribution["message"]})
    old, new = (p[2] for p in intake["periods"])
    kind = "Benchmark comercial" if intake["benchmark"] == "competitive" else "Revisión comparativa"
    meta = {"title": brief.get("title") or f"{kind} {old}–{new}", "organization": organization,
            "audience": brief.get("audience") or "No declarada",
            "purpose": brief.get("purpose") or f"Comparar {old} y {new} respondiendo una pregunta por página.",
            "synthetic": brief["synthetic"], "confidentiality": brief["confidentiality"]}
    report_input, index, links = txt_intake.to_report_input(intake, meta)
    intake["by_id"] = index
    intake["ids"] = {(o["entity"], o["indicator"], o["period"][2]): did for did, o in index.items()}
    validation, ledger, semantic = _official(report_input)
    result.update(report_input=report_input, ledger=ledger, semantic=semantic,
                  validation={"structure": validation["structure"], "delivery_readiness": validation["delivery_readiness"]["state"]})
    if not validation["structure"]["valid"] or ledger["status"] != "ok" or semantic["status"] != "ok":
        ask.append("Los datos no cumplen el contrato de entrada; ver el libro de evidencia.")
        return result
    for total in intake.get("totals") or []:
        if total["difference"] != 0:
            message = (f"«{total['total']}» {total['period']} no coincide con la suma de sus partes declaradas "
                       f"({total['entity'] if total['entity'] != txt_intake.OWN else organization}): no se usa la composición.")
            result["findings"].append({"code": "DATA-TOTAL-MISMATCH", "severity": "WARNING", "message": message})
    table = comparable(intake, links, semantic)
    fig = Figures(txt_intake.all_observations(intake))
    if not authored and any(isinstance(q, dict) and (q.get("headline") or q.get("answer")) for q in brief.get("questions") or []):
        ask.append("Los titulares y respuestas propios solo se admiten en la ruta redactada (--plan), donde se controlan; en el "
                   "resumen de requisitos se usan únicamente preguntas e indicadores.")
        return result
    if authored:
        ctx = {"result": result, "brief": brief, "intake": intake, "meta": meta, "table": table, "fig": fig,
               "official": _official, "approvals": approvals, "review_notes": review_notes, "texts": files,
               "default_chart_style": default_chart_style, "attribution": attribution}
        if facts_only:
            planned.sheet(ctx, photos_path)
        else:
            if see is None and measure is measure_with_browser:      # una medición ajena trae también su propia vista
                see = layout_probe.measure
            planned.build(ctx, plan, identity_path, photos_path, compose.measure if measure else None,
                          see if measure else None)
        return result
    result["review"] = {"draft": "borrador de planificación", "technical": "sin control semántico",
                        "editorial": "no aprobable: sin plan editorial ni hoja de revisión", "approved": False}
    if approvals is not None:
        ask.append("Las decisiones de revisión solo se aplican a un informe redactado (--plan).")
        return result
    pages, unused, missing = pageplan.plan_questions(brief, intake, table)
    result.update(unused_questions=[p["question"] for p in unused], missing_for_pages=missing)
    if len(pages) < brief["content_pages"]:
        short = brief["content_pages"] - len(pages)
        ask.append(f"Los datos permiten responder {len(pages)} preguntas, no {brief['content_pages']}: faltan {short}. Puede "
                   "aportar más indicadores (con ambos períodos) o reducir el número de páginas. No se rellena.")
    if not pages or (len(pages) < brief["content_pages"] and not draft):
        result["status"] = "needs_information"
        return result
    for page in pages:
        page["layout"], page["layout_reason"] = pageplan.choose_layout(page, intake, table)
        page["photo_id"] = page.pop("photo", None)
    for page in sorted(pages, key=lambda p: p["kind"] in ("conclusions", "method")):
        page.update(pageplan.narrate(page, intake, table, fig, pages))
    gaps = pageplan.gap_requests(pages, intake, table)
    extra, gap_ids = _claims(pages, table, gaps)
    report_input = txt_intake.to_report_input(intake, meta, extra)[0]
    validation, ledger, semantic = _official(report_input)
    result.update(report_input=report_input, ledger=ledger, semantic=semantic,
                  validation={"structure": validation["structure"], "delivery_readiness": validation["delivery_readiness"]["state"],
                              "warnings": sorted({f["message"] for f in validation.get("findings") or []
                                                  if f.get("severity") != "INFO"})})
    if not validation["structure"]["valid"] or ledger["status"] != "ok" or semantic["status"] != "ok":
        ask.append("Las respuestas no se pudieron registrar en el libro de evidencia.")
        return result
    model = {m["id"]: m for m in semantic["indicators"]}
    gap_values = {}
    for gap in gaps:
        item = model.get(gap_ids[gap["indicator"]]) or {}
        value = item.get("computed") if item.get("computed") is not None else item.get("value")
        if value is not None:
            gap_values[gap["indicator"]] = {"value": Decimal(value), "other": gap["other"], "derivation": gap_ids[gap["indicator"]]}
    elements = {e["id"]: e for e in ledger.get("elements") or []}
    statuses = {c["id"]: (elements.get(c["id"]) or {}).get("traceability_status") for c in extra["claims"]}
    identity = identity_mod.load_identity(identity_path) if identity_path else None
    photos, photo_findings = photo_library.load(photos_path)
    result["findings"] += photo_findings
    levels = {}
    for _attempt in range(MAX_LEVEL + 1):
        emitted = len(fig.emitted)
        brief = dict(brief, chart_style=brief.get("chart_style") or default_chart_style)
        renderer = premium.Renderer(brief, intake, meta, pages, identity, photos, fig, table, gap_values, levels)
        doc, placements, needed, total = renderer.document()
        tight = measure(doc) if measure else None
        grow = [n for n in tight or [] if levels.get(n, 0) < MAX_LEVEL and n in {p["number"] for p in pages}]
        if not grow:
            break
        del fig.emitted[emitted:]
        levels.update({n: levels.get(n, 0) + 1 for n in grow})
    adjusted = sorted(levels)
    checks = review(doc, brief, intake, pages, fig, table, placements, total, statuses)
    if tight is None:
        checks.append({"id": "FIT-MEASURED", "result": "NOT_TESTED",
                       "detail": "no hay navegador local para medir si el contenido cabe: revise cada página"})
        ask.append("No se pudo medir la maquetación en un navegador: revise cada página antes de usar el informe.")
    else:
        checks.append({"id": "FIT-MEASURED", "result": "FAIL" if tight else "PASS",
                       "detail": (f"el contenido no cabe en las páginas {tight}" if tight else
                                  "medido en el navegador: el contenido cabe en todas las páginas"
                                  + (f"; ajustadas (sin fotografía o compactas) las páginas {adjusted}" if adjusted else ""))})
        if tight:
            ask.append(f"No cabe todo en las páginas {tight}. ¿Puede abreviar los nombres o elegir menos entidades?")
    result["photo_coverage"] = art_direction.coverage(brief.get("photography"), planned._sections(doc), photos, None, needed,
                                                      placements)
    if art_direction.coverage_check(result["photo_coverage"]):
        checks.append(art_direction.coverage_check(result["photo_coverage"]))
    failed = [c for c in checks if c["result"] == "FAIL"]
    result.update(html=doc, total_pages=total, checks=checks,
                  photos={"placed": placements, "needed": needed, "adjusted_for_fit": {str(n): levels[n] for n in adjusted}},
                  logo="profile" if identity is not None and identity.logo is not None else "wordmark",
                  pages=[{k: p.get(k) for k in ("number", "question", "headline", "answer", "kind", "layout", "layout_reason",
                                                "slot", "indicators", "traces", "sources", "photo")} for p in pages])
    result["status"] = ("ready_for_review" if not failed and tight == [] and len(pages) == brief["content_pages"]
                        else "needs_information")
    return result


def _write(out: str, name: str, data: bytes) -> None:
    with open(os.path.join(out, name), "wb") as fh:
        fh.write(data)


def _read_files(paths) -> list:
    files = []
    for path in paths:
        with open(path, "rb") as fh:
            files.append((os.path.basename(path), fh.read(txt_intake.MAX_BYTES + 1)))
    return files


def _inspect(out: str) -> dict:
    """Resumen de quality.py: hallazgos abiertos del ciclo. No cambia el estado del informe ni lo aprueba."""
    try:
        found = quality.inspect(out)
    except (OSError, ValueError, pdf_inspect.PdfInspectError) as exc:
        return {"status": "no se pudo inspeccionar", "detail": type(exc).__name__}
    controls = found["controls"]
    return {"status": found["status"], "cycle": found["cycle"], "cycle_limit_reached": found["cycle_limit_reached"],
            "technical_score": found["technical"]["score"], "coverage_pct": found["technical"]["coverage_pct"],
            "controls_executed": controls["executed"], "confirmed_defects": controls["confirmed_defects"],
            "visual_measurement": found["visual_measurement"],
            "not_tested": controls["not_tested"], "without_automatic_control": len(controls["not_implemented"]),
            "human_review": controls["human_review"],
            "open": [{"id": c["id"], "result": c["result"], "detail": c["detail"][:300]} for c in found["checks"]
                     if c["result"] in ("FAIL", "WARN")]}


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):      # en Windows, la salida canalizada saldría en cp1252
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Informe comparativo horizontal, una pregunta por página (experimental).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--request", metavar="TXT", help="Solicitud en texto libre (español).")
    group.add_argument("--brief", metavar="JSON", help="Resumen de requisitos ya armado por el agente.")
    parser.add_argument("--data", metavar="ARCHIVO", nargs="+", required=True, help="Datos: TXT, CSV, XLSX, DOCX o JSON.")
    parser.add_argument("--originals", metavar="TXT", nargs="+",
                        help="Documentos originales: exige que cada cifra de --data esté anclada a su línea.")
    parser.add_argument("--identity", metavar="JSON", help="Perfil de identidad corporativa (colores y logotipo).")
    parser.add_argument("--photos", metavar="JSON", help="Catálogo de fotografías locales (ver photo_library.py).")
    parser.add_argument("--organization", help="Organización que emite el informe.")
    parser.add_argument("--chart-style", choices=("classic", "editorial", "premium"),
                        help="Lenguaje de los gráficos (prevalece sobre la solicitud y el plan).")
    parser.add_argument("--default-chart-style", choices=("classic", "editorial", "premium"),
                        help="Lenguaje cuando ni la solicitud ni el plan eligen uno (el motor, sin esto, usa classic).")
    parser.add_argument("--photography", choices=request_brief.PHOTOGRAPHY,
                        help="Preferencia fotográfica (prevalece sobre la solicitud).")
    parser.add_argument("--pages", type=int, help="Número de páginas de contenido (prevalece sobre la solicitud).")
    parser.add_argument("--page-size", help="Tamaño de página, siempre horizontal: A4 (predeterminado) o carta/Letter "
                        "(prevalece sobre la solicitud; repítalo en --verify).")
    parser.add_argument("--out", required=True, metavar="DIR")
    parser.add_argument("--facts", action="store_true",
                        help="Solo escribe la hoja de hechos citables (facts.json) y un borrador de plan.")
    parser.add_argument("--plan", metavar="JSON", help="Plan editorial redactado por el agente (narrativa y composición).")
    parser.add_argument("--approvals", metavar="JSON",
                        help="Decisiones exportadas por la persona desde review.html (con --plan).")
    parser.add_argument("--review-notes", metavar="JSON",
                        help="Texto anterior y nota de cada corrección, para la hoja diferencial (con --approvals).")
    parser.add_argument("--pdf", action="store_true", help="Imprime también el PDF con el navegador local.")
    parser.add_argument("--draft", action="store_true", help="Escribe un borrador parcial aunque falten páginas.")
    parser.add_argument("--verify", action="store_true", help="Reconstruye y compara con el HTML ya escrito; no escribe nada.")
    args = parser.parse_args(argv)
    try:
        with open(args.request or args.brief, "rb") as fh:
            raw = fh.read(txt_intake.MAX_BYTES).decode("utf-8-sig")
        brief_result = request_brief.interpret(raw) if args.request else request_brief.from_object(json.loads(raw))
        overrides = {k: v for k, v in (("organization", args.organization), ("content_pages", args.pages),
                                       ("photography", args.photography), ("chart_style", args.chart_style),
                                       ("page_size", args.page_size))
                     if v is not None}
        if overrides:
            merged = {**brief_result["brief"], **overrides}
            again = request_brief.from_object({k: v for k, v in merged.items() if k in request_brief.DEFAULTS or k == "purpose"})
            brief_result = {**again, "stated": brief_result["stated"], "assumed": brief_result["assumed"],
                            "unrecognized": brief_result["unrecognized"]}
        originals = _read_files(args.originals) if args.originals else None
        plan = None
        if args.plan:
            with open(args.plan, "rb") as fh:
                plan = json.loads(fh.read(txt_intake.MAX_BYTES).decode("utf-8-sig"))
        approvals = None
        if args.approvals:
            with open(args.approvals, "rb") as fh:
                approvals = json.loads(fh.read(txt_intake.MAX_BYTES).decode("utf-8-sig"))
        review_notes = None
        if args.review_notes:
            with open(args.review_notes, "rb") as fh:
                review_notes = json.loads(fh.read(txt_intake.MAX_BYTES).decode("utf-8-sig"))
        result = build(brief_result, _read_files(args.data), args.identity, args.photos, args.draft, originals=originals,
                       plan=plan, facts_only=args.facts, approvals=approvals, review_notes=review_notes,
                       default_chart_style=args.default_chart_style)
        expected = result.pop("expected", None)
        if args.verify:
            with open(os.path.join(args.out, "report.html"), "rb") as fh:
                disk = fh.read()
            html = result["html"]
            same = html is not None and disk == html.encode("utf-8")
            older = html is not None and not same and disk == premium.previous_wording(html).encode("utf-8")
            same = same or older
            print("PASS: el HTML coincide con una reconstrucción desde las entradas, salvo la nota de la marca «●», cuya "
                  "redacción cambió después de generar este informe (la anterior mencionaba «el más alto»)." if older
                  else "PASS: el HTML coincide con una reconstrucción desde las entradas." if same
                  else "FAIL: el HTML no coincide con una reconstrucción desde las entradas.")
            checks = planned.verify_outputs(args.out, expected) if expected else []
            for check in checks:
                print(f"{check['result']}: {check['id']} · {check['detail']}")
            return 0 if same and not any(c["result"] == "FAIL" for c in checks) else 1
        os.makedirs(args.out, exist_ok=True)
        if result.get("report_input"):
            _write(args.out, "report-input.json", result["report_input"])
            _write(args.out, "evidence-ledger.json", json.dumps(result["ledger"], ensure_ascii=False, indent=1).encode("utf-8"))
            _write(args.out, "semantic.json", json.dumps(result["semantic"], ensure_ascii=False, indent=1).encode("utf-8"))
        if result.get("evidence_map") and result["html"]:
            evidence = result.pop("evidence_map")
            _write(args.out, "evidence-map.json", (json.dumps(evidence, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
            _write(args.out, "evidence-map.md", evidence_map.markdown(evidence).encode("utf-8"))
            _write(args.out, "findings.json", (json.dumps(result.pop("discovery"), ensure_ascii=False, indent=1,
                                                          default=str) + "\n").encode("utf-8"))
        result.pop("evidence_map", None)
        result.pop("discovery", None)
        if result.get("facts_sheet"):
            for name, key in (("facts.json", "facts_sheet"), ("plan-draft.json", "plan_draft")):
                _write(args.out, name, (json.dumps(result.pop(key), ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        if result["html"]:
            _write(args.out, "report.html", result["html"].encode("utf-8"))
            if args.pdf:
                edge = pdf_build.find_edge()
                if edge is None:
                    result["checks"].append({"id": "PDF-PAGES", "result": "BLOCKED", "detail": "no hay navegador local"})
                else:
                    target = os.path.abspath(os.path.join(args.out, "report.pdf"))
                    pdf_build.print_to_pdf(edge, os.path.abspath(os.path.join(args.out, "report.html")), target)
                    with open(target, "rb") as fh:
                        printed = fh.read()
                    result["checks"] += check_pdf(printed, result["total_pages"],
                                                  geometry.from_brief(brief_result["brief"]))
                    result["checks"] += check_photo_resolution(printed, result.get("photo_resolution") or [], result["html"])
                    if any(c["result"] == "FAIL" for c in result["checks"]):
                        result["status"] = "needs_information"
        if args.plan and result["html"]:
            _write(args.out, "review.html", result["review_sheet"].encode("utf-8"))
            selection = result.pop("photo_selection", None)
            if selection is not None:           # el registro completo va aparte; el informe de aceptación lo resume
                _write(args.out, "photo-selection.json",
                       (json.dumps(selection, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
                result["photo_selection"] = {"assigned": {k: v["photo"] for k, v in selection["assigned"].items() if v["placed"]},
                                             "without_candidate": [n["where"] for n in selection["needs"]]}
            planned.write_record(args.out, [*args.data, args.plan, args.brief or args.request, args.identity, args.approvals,
                                            args.photos if selection is not None else None],
                                 ("photo-selection.json",) if selection is not None else ())
        public = {k: v for k, v in result.items() if k not in ("html", "report_input", "ledger", "semantic", "review_sheet")}
        public["approval"] = ("aprobado por el propietario según el archivo de decisiones (no es una firma verificable)"
                              if (result.get("review") or {}).get("approved") else
                              "no aprobado: la aprobación es siempre humana")
        text = json.dumps(public, ensure_ascii=False, indent=2, default=str) + "\n"
        _write(args.out, "acceptance-report.json", text.encode("utf-8"))
        if args.plan and result["html"]:                # inspección editorial del archivo escrito (quality-report.json)
            public["editorial_quality"] = _inspect(args.out)
            if args.photos:                             # contraste medido sobre las propias fotografías (o NOT_TESTED)
                public["photo_contrast"] = photo_contrast.measure(result["html"])
            text = json.dumps(public, ensure_ascii=False, indent=2, default=str) + "\n"
            _write(args.out, "acceptance-report.json", text.encode("utf-8"))
        sys.stdout.write(text)
        return {"ready_for_review": 0, "facts_ready": 0, "needs_information": 1}.get(result["status"], 2)
    except (request_brief.BriefError, QuestionError, identity_mod.IdentityError, photo_library.PhotoLibraryError,
            json.JSONDecodeError, UnicodeDecodeError) as exc:
        sys.stderr.write(f"Entrada inválida: {exc}\n")
        return 2
    except OSError as exc:      # solo el nombre del archivo, sin rutas ni contenido
        which = os.path.basename(str(exc.filename or "")) or "archivo no identificado"
        hint = " Si está abierto en otro programa, ciérrelo y repita." if isinstance(exc, PermissionError) else ""
        sys.stderr.write(f"Error de lectura o escritura ({type(exc).__name__}: {which}).{hint}\n")
        return 3
    except Exception:  # defecto interno: sin trazas ni datos de entrada
        sys.stderr.write("Error interno de question_report: es un defecto.\n")
        return 4


if __name__ == "__main__":
    sys.exit(main())
