#!/usr/bin/env python3
"""Compone las páginas que describe un plan editorial validado (**[EXPERIMENTAL]**, CER-MACRO-06).

El plan elige propósito, composición, cifras protagonistas, exhibiciones, frases y fotografía; este módulo solo dibuja. No
admite HTML, CSS ni JavaScript del redactor: todo texto se escapa y todo número sale de los hechos o de la tabla de datos.
La maquetación es en dos pasadas: la primera deja huecos flexibles, el navegador mide su tamaño real y la segunda dibuja
cada gráfico exactamente a ese tamaño.
"""

from __future__ import annotations

import os
import re
import statistics
import tempfile

import charts
import narrative
import pageplan
import pdf_build
import pdf_inspect
import photo_library
import premium
import txt_intake
from premium import esc

PX_PER_MM = 96 / 25.4
# con dirección artística la portada puede ser clara: el velo llega hasta los años para que el texto blanco se lea
SCRIM = (' style="background:linear-gradient(to top,rgba(7,17,31,.96) 0%,rgba(7,17,31,.9) 60%,rgba(7,17,31,.7) 82%,'
         'rgba(7,17,31,0) 100%)"')
SLOT_OF = {"band": "band", "side-right": "side", "side-left": "side", "wide": "wide"}
MIN_WIDTH = {"ranking": 85, "dumbbell": 100, "slope": 105, "changes": 80, "bridge": 90, "share": 80, "gaps": 80, "scatter": 120,
             "series": 120, "forecast": 120, "scenario": 120, "sparks": 120}
TIME_CHARTS = ("series", "forecast", "scenario", "sparks")
_CONTEXT = {"delta": "cambio", "pct": "variación", "old": "en {old}", "new": "en {new}", "rank": "posición en {new}",
            "rank_old": "posición en {old}", "gap": "frente a {other}", "share_new": "del total en {new}",
            "share_old": "del total en {old}", "lead": "en {new}", "lead_old": "en {old}"}


_PLURAL = {"fact": "Datos calculados", "reading": "Lecturas", "strength": "Fortalezas", "weakness": "Debilidades",
           "hypothesis": "Hipótesis", "recommendation": "Recomendaciones", "research": "Por investigar",
           "conclusion": "Conclusiones", "implication": "Implicaciones"}


def _axis_label(period) -> str:
    """Rótulo corto para el eje: «ene 24» en meses; el del archivo en lo demás."""
    kind, (year, part), label = period
    return f"{txt_intake._MONTHS[part - 1][:3]} {year % 100:02d}" if kind == "month" else label


def _exhibit_css(p: dict) -> str:
    """Títulos de exhibición de los lenguajes gráficos nuevos; la variante clásica no cambia."""
    if p.get("style", "classic") == "classic":
        return ""
    return (f"\n.extitle{{font-family:{premium.SERIF};font-size:11pt;font-weight:400;line-height:1.1;color:{p['ink']};"
            f"border-top:2pt solid {p['primary']};padding:1.2mm 0 .8mm}}\n.big .extitle{{font-size:13pt}}"
            f"\n.exnote{{font-size:8.4pt;color:{p['muted']};padding-bottom:1.2mm}}"
            # una tabla corta junto al texto reparte su altura en vez de dejar media página en blanco
            "\n.comp-split .exbody .fin:not(.dense) th,.comp-split .exbody .fin:not(.dense) td{padding-top:4mm;"
            "padding-bottom:4mm}"
            # hasta cuatro tarjetas sin foto en banda: cuerpo mayor, en vez de tres franjas vacías entre ellas
            "\n.plan:not(.has-band) .cards:not(:has(.card:nth-child(5))) .card p{font-size:17pt;line-height:1.42}"
            "\n.plan:not(.has-band) .cards:not(:has(.card:nth-child(5))) .card .n{font-size:50pt}"
            "\n.plan:not(.has-band) .cards:not(:has(.card:nth-child(5))){row-gap:1mm}"
            "\n.plan:not(.has-band) .cards:not(:has(.card:nth-child(5))) .card{padding-top:6mm;padding-bottom:3mm}"
            "\n.comp-stack .exbody .fin:not(.dense):not(.airy):has(tbody tr:nth-child(8)) td,.comp-stack .exbody .fin:not(.dense):not(.airy):has(tbody tr:nth-child(8)) "
            "tbody th{padding-top:3.1mm;padding-bottom:3.1mm}"
            "\n.comp-stack .exbody .fin.airy:not(.dense) td,.comp-stack .exbody .fin.airy:not(.dense) tbody th"
            "{padding-top:5.6mm;padding-bottom:5.6mm}"
            # en página grande, una tabla mediana reparte la altura que le sobra
            "\n.comp-stack.big .exbody .fin:not(.dense):not(.airy):has(tbody tr:nth-child(6)):not(:has(tbody tr:nth-child(9))) td,"
            ".comp-stack.big .exbody .fin:not(.dense):not(.airy):has(tbody tr:nth-child(6)):not(:has(tbody tr:nth-child(9))) "
            "tbody th{padding-top:4mm;padding-bottom:4mm}")


def _css(p: dict, g) -> str:
    MARGIN, WIDE_W = g.margin, g.wide_w
    return f"""
.plan .headline{{font-size:25pt;padding-top:1.4mm;max-width:235mm}}
.plan.has-band .headline{{font-size:21pt}}
.plan .question{{padding-top:0;font-size:11.5pt}}
.plan .titles{{padding-top:4mm}}
.plan.has-band .titles{{padding-top:2mm}}
.plan .lead{{font-size:11pt;padding-top:2.2mm;max-width:215mm}}
.cbody{{flex:1;min-height:0;display:flex;gap:10mm;padding:4.5mm 0 3mm}}
.plan.has-band .cbody{{padding:3mm 0 2mm;gap:8mm}}
.col{{display:flex;flex-direction:column;min-width:0;min-height:0;gap:4mm}}
.col-text{{flex:none;width:34%}}
.comp-editorial .col-text{{width:47%}}
.comp-hero .col-text{{width:38%}}
.has-wide-right .col-text,.has-side-right .col-text,.has-side-left .col-text{{width:42%}}
.col-ex{{flex:1}}
.comp-stack .cbody,.comp-cards .cbody{{flex-direction:column;gap:3.5mm}}
.row-ex{{flex:1 1 0;min-height:0;display:flex;gap:9mm}}
.ex{{display:flex;flex-direction:column;min-width:0;min-height:0;flex:1 1 0}}
.extitle{{font-size:9.5pt;font-weight:700;color:{p['ink']};border-top:1.2pt solid {p['primary']};padding:1.4mm 0 1.2mm}}
.exnote{{font-size:8.2pt;color:{p['muted']};padding-bottom:1mm}}
.exbody{{flex:1 1 0;min-height:0;position:relative}}{_exhibit_css(p)}
.exbody>svg{{position:absolute;left:0;top:0}}
.figs{{display:flex;flex-direction:column;gap:4mm}}
.row-figs{{flex-direction:row;gap:13mm;align-items:flex-end}}
.fg .v{{display:block;font-family:{premium.SERIF};font-size:25pt;line-height:1.02;color:{p['ink']};white-space:nowrap}}
.fg .l{{display:block;font-size:9.5pt;color:{p['text']};padding-top:1mm}}
.fg .c{{display:block;font-size:8.5pt;color:{p['muted']};padding-top:.6mm}}
.fg.first .v{{font-size:52pt;letter-spacing:-.02em;color:{p['accent_ink']}}}
.fg.first .v.long{{font-size:38pt}}
.comp-hero .fg.first .v{{font-size:92pt;line-height:.95}}
.comp-hero .fg.first .v.long{{font-size:58pt}}
.has-band .fg.first .v{{font-size:40pt}}
.fg.first .v.xlong,.has-band .fg.first .v.xlong{{font-size:31pt}}
.comp-hero .fg.first .v.xlong{{font-size:44pt}}
.sts{{display:flex;flex-direction:column;gap:3.4mm}}
.row-sts{{flex-direction:row;gap:9mm}}
.row-sts>.st{{flex:1 1 0}}
.st{{border-top:.5pt solid {p['rule']};padding-top:2mm}}
.st .k{{display:block;font-family:{premium.SERIF};font-style:italic;font-size:10.5pt;color:{p['accent_ink']};padding-bottom:.6mm}}
.st p{{font-size:10.5pt;line-height:1.38}}
.st-recommendation{{border-top:1.4pt solid {p['accent']}}}
.has-band .st p{{font-size:9.5pt}}
.biglead{{font-family:{premium.SERIF};font-size:17pt;line-height:1.3;color:{p['ink']}}}
.cards{{flex:1;min-height:0;display:grid;grid-template-columns:1fr 1fr;gap:7mm 11mm;align-content:space-evenly}}
.card{{border-top:1.4pt solid {p['primary']};padding-top:3mm;display:flex;gap:5mm}}
.card .n{{font-family:{premium.SERIF};font-size:42pt;line-height:1;color:{p['accent_ink']};width:13mm;flex:none}}
.card .k{{display:block;font-family:{premium.SERIF};font-style:italic;font-size:11pt;color:{p['accent_ink']}}}
.card p{{font-size:14.5pt;line-height:1.38}}
.cards.uniform .card .k{{display:none}}
.plan:not(.has-band) .cards:not(:has(.card:nth-child(5))){{grid-template-columns:1fr;row-gap:1mm}}
.plan:not(.has-band) .cards:not(:has(.card:nth-child(5))) .card p{{font-size:17pt;line-height:1.42}}
.cardsk{{font-family:{premium.SERIF};font-style:italic;font-size:12pt;color:{p['accent_ink']};padding-top:2mm}}
.has-band .card p{{font-size:14pt}}
.has-band .cards{{gap:8mm 11mm;padding-top:3mm}}
.has-band .card .n{{font-size:32pt}}
.note{{font-size:8.5pt;color:{p['muted']}}}
.code{{font-size:8.2pt;color:{p['muted']};font-weight:400;padding-right:1.5mm}}
.exbody .fin th,.exbody .fin td{{padding:1.9mm 2mm}}
.exbody .fin td{{font-size:10.5pt}}
.comp-stack .exbody .fin.airy th,.comp-stack .exbody .fin.airy td{{padding-top:4.2mm;padding-bottom:4.2mm}}
.comp-stack .exbody .fin.airy thead th{{padding-top:2mm;padding-bottom:2mm}}
.comp-stack .exbody .fin.airy td{{font-size:11.5pt}}
.exbody .fin tbody th{{font-size:10pt}}
.exbody .fin.dense th,.exbody .fin.dense td{{padding:1.45mm 1.3mm}}
.exbody .fin.dense td{{font-size:9.5pt}}
.exbody .fin.dense tbody th{{font-size:9pt}}
.exbody .fin.dense thead th:first-child{{width:33%}}
.micro{{display:inline-block;height:2.2mm;background:{p['other']};vertical-align:middle;margin-right:1.5mm}}
.fin tr.focus .micro{{background:{p['focus']}}}
.dots{{white-space:nowrap}}
.dots i{{display:inline-block;width:2.5mm;height:2.5mm;border-radius:50%;margin-right:1mm;border:.5pt solid {p['rule']};vertical-align:middle}}
.dots i.now{{background:{p['focus']};border-color:{p['focus']}}}
.dots i.was{{border:1.2pt solid {p['ink']}}}
.exnote.dots{{white-space:normal;padding-top:1.5mm}}
.plan-index .cbody,.plan-summary .cbody{{gap:12mm;padding-top:5mm}}
.col-sum{{width:52%;flex:none}}
.sumh{{font-size:26pt;line-height:1.12}}
.col-sum .st p{{font-size:13pt}}
.col-sum .sts{{gap:5mm;padding-top:2mm}}
.col-toc{{flex:1}}
.plan-index .toc2.few li{{padding:6mm 0}}
.plan-index .toc2.few .h{{font-size:14pt}}
.plan-index .col-sum{{gap:6mm}}
.plan-index .col-sum .sumh{{font-size:27pt}}
.toc2{{list-style:none}}
.plan.index.dense-toc .toc2 li{{padding:2.2mm 0}}
.plan.index.dense-toc .toc2 .h{{font-size:11.5pt}}
.plan.index .toc2 li{{padding:4.3mm 0}}
.plan.index .toc2 .h{{font-size:14pt}}
.toc2 li{{display:flex;gap:3mm;border-top:.5pt solid {p['soft']};padding:3.2mm 0;align-items:baseline}}
.toc2 .n{{font-family:{premium.SERIF};font-size:14pt;color:{p['accent_ink']};width:7mm;flex:none}}
.toc2 .h{{font-family:{premium.SERIF};font-size:12pt;line-height:1.18;color:{p['ink']};flex:1}}
.toc2 .pg{{font-size:8.5pt;color:{p['muted']}}}
.st p+p{{padding-top:1.6mm}}
.st p,.register .do,.card p,.lead,.biglead{{text-wrap:pretty}}
.plan-summary .cbody{{justify-content:space-evenly}}
.plan-summary .sumh{{font-size:34pt;line-height:1.1;max-width:245mm}}
.plan-summary .sts{{display:flex;flex-direction:row;gap:11mm}}
.plan-summary .st{{flex:1 1 0}}
.plan-summary .st p{{font-size:13.5pt}}
.sumfigs .figs{{flex-direction:row;gap:9mm;align-items:flex-start;padding:5mm 0 4mm}}
.sumfigs .fg{{flex:1 1 0;min-width:0;border-top:1.4pt solid {p['primary']};padding-top:2.5mm}}
.sumfigs .fg .v,.sumfigs .fg.first .v{{font-size:30pt;letter-spacing:-.01em;color:{p['accent_ink']}}}
.plan-summary .sumfigs .fg .v,.plan-summary .sumfigs .fg.first .v{{font-size:54pt}}
.plan-summary .sumfigs .figs{{padding:0;gap:11mm}}
.plan-summary .sumfigs .fg .l{{font-size:11pt}}
.plan-summary.has-band .sumh{{font-size:25pt}}
.plan-summary.has-band .sumfigs .fg .v,.plan-summary.has-band .sumfigs .fg.first .v{{font-size:36pt}}
.plan-summary.has-band .st p{{font-size:11pt}}
.plan-summary.has-band .cbody{{padding:2.5mm 0 2mm;gap:3mm}}
.big .st p{{font-size:12.5pt}}
.big .st .k{{font-size:12pt}}
.big .card p{{font-size:17pt}}
.big .card .k{{font-size:13pt}}
.big .biglead{{font-size:20pt}}
.big .lead{{font-size:12.5pt}}
.big .exbody .fin th,.big .exbody .fin td{{padding:3mm 2.4mm}}
.big .exbody .fin td,.big .exbody .fin.airy td{{font-size:13pt}}
.big .exbody .fin tbody th{{font-size:12pt}}
.big .exbody .fin.dense th,.big .exbody .fin.dense td{{padding:2.1mm 1.6mm}}
.big .exbody .fin.dense td{{font-size:11pt}}
.big .exbody .fin.dense tbody th{{font-size:10.5pt}}
.exbody .fin tr.part th,.big .exbody .fin tr.part th{{padding-left:7mm}}
.big .extitle{{font-size:11pt}}
.big .fg .l{{font-size:11pt}}
.cover.cv-split .ph.full{{left:auto;right:0;width:{WIDE_W}mm}}
.cover.cv-split .panel-text{{top:0;right:{WIDE_W}mm;background:#07111f;padding:54mm 14mm 12mm {MARGIN + 4}mm;display:flex;flex-direction:column}}
.cover.cv-split .meta{{flex-wrap:wrap;gap:5mm 12mm;margin-top:auto}}
.cover.cv-split .tag{{left:{MARGIN + 4}mm;right:auto;top:38mm;z-index:2;background:none;padding:0;color:#b9c6d6}}
.cover.cv-type{{background:{p['paper']}}}
.cover.cv-type .panel-text{{top:0;background:none;color:{p['text']};padding:52mm {MARGIN + 4}mm 12mm;display:flex;flex-direction:column}}
.cover.cv-type .years{{font-size:60pt;color:{p['accent_ink']}}}
.cover.cv-type h1{{color:{p['ink']};font-size:48pt;line-height:1.08;padding-top:4mm}}
.cover.cv-type .brand{{padding-left:0;background:none}}
.cover.cv-type .meta{{border-top:1.4pt solid {p['primary']};margin-top:auto}}
.cover.cv-type .meta span{{color:{p['muted']}}}
.cover.cv-type .tag{{background:{p['primary']}}}
.back.bk-light{{background:{p['paper']}}}
.back.bk-light .panel-text{{right:0;width:auto;background:none;color:{p['text']};padding:18mm {MARGIN + 4}mm;border-top:5mm solid {p['primary']}}}
.back.bk-light h2{{color:{p['ink']};font-size:30pt}}
.back.bk-light ul{{columns:2;column-gap:14mm;font-size:12.5pt;padding-top:4mm}}
.back.bk-light li{{border-top:.5pt solid {p['rule']};break-inside:avoid;padding:3.6mm 0}}
.back.bk-light .wordmark{{color:{p['ink']}}}
.back.bk-light .logo{{margin-top:auto;padding:0}}
.back.bk-light>.panel-text>.wordmark{{margin-top:auto}}
.cover h1,.plan .headline,.sumh,.card p,.register .do{{text-wrap:balance}}
.chip{{font:400 9pt/1 {premium.SANS};color:{p['accent_ink']};margin-left:1.5mm;vertical-align:super}}
.toc2 .mk{{color:{p['accent_ink']};font-size:8pt;padding-right:1mm}}
.fin.coded tbody th,.exbody .fin.coded tbody th,.big .exbody .fin.coded tbody th{{padding-left:17mm;text-indent:-15mm}}
.fin.coded tbody th .code{{display:inline-block;width:15mm;text-indent:0;padding:0}}
.exbody .fin.coded tr.part th,.big .exbody .fin.coded tr.part th{{padding-left:22mm}}
.fin.coded thead th:first-child{{width:36%}}
.register{{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:space-evenly}}
.register .row{{display:flex;gap:7mm;border-top:1.4pt solid {p['primary']};padding:3mm 0 1mm}}
.register .n{{font-family:{premium.SERIF};font-size:30pt;line-height:1;color:{p['accent_ink']};width:11mm;flex:none}}
.register .main{{flex:1 1 62%;min-width:0}}
.register .k{{display:block;font-family:{premium.SERIF};font-style:italic;font-size:10.5pt;color:{p['accent_ink']}}}
.register .do{{font-size:14pt;line-height:1.34}}
.register .why{{flex:1 1 38%;min-width:0;border-left:.5pt solid {p['rule']};padding-left:5mm}}
.register .why b{{display:block;font-size:8.2pt;letter-spacing:.05em;text-transform:uppercase;color:{p['muted']}}}
.register .why p{{font-size:9.5pt;line-height:1.35;color:{p['text']};padding-top:.8mm}}
.has-band .register .do{{font-size:12.5pt}}
.has-band .register .why p{{font-size:8.6pt}}
.has-band .register .row{{padding:1.8mm 0 .4mm}}
.has-band .register .n{{font-size:22pt}}
.big .register .do{{font-size:16pt}}
.big .register .why p{{font-size:10.5pt}}
"""


class Composer(premium.Renderer):
    def __init__(self, base: tuple, plan: dict, facts: dict, pair_gaps: dict, boxes: dict, split_summary: bool):
        super().__init__(*base)
        self.plan, self.facts, self.pair_gaps = plan, facts, pair_gaps
        self.default_box = None                 # sin navegador: tamaño fijo (la cabida queda sin probar)
        self.boxes, self.split_summary = boxes, split_summary
        self.problems = []
        self.fitted = {}                        # cuerpo de cada cifra protagonista, según lo medido
        self.measured_figures = False           # con navegador, la medida sustituye a las reglas por longitud
        self.marks, self.approved = set(), False    # textos interpretativos sin aceptar; aprobación registrada del conjunto
        self.draft_label = "Borrador"
        self.page_exhibits = []
        self.index_level = 0                    # 0 con fotografía · 1 sin ella · 2 sin ella y compacto
        self.indicator_code = {f["indicator"]: k.split(".")[0] for k, f in facts.items() if k.endswith(".name") and f["indicator"]}

    def text(self, value: str) -> str:
        return esc(narrative.resolve(value, self.facts))

    def chip(self, key) -> str:
        """Marca discreta; qué texto es y en qué se apoya está en la hoja de revisión."""
        return '<span class="chip" title="Interpretación por revisar">◇</span>' if key in self.marks else ""

    def reviewed(self) -> str:
        return "Interpretación revisada." if self.approved else "Interpretación pendiente de revisión."

    # ---- fotografía elegida por el plan ----------------------------------------------------------------
    def chosen(self, ident, slot, where, exception=None):
        photo = next((x for x in self.photos if x["id"] == ident), None)
        reason = ("no está en el catálogo" if photo is None else
                  "ya se usa en otra página" if ident in self.used else
                  "incluye menores: no se usa sin consentimiento comprobado" if "menores" in photo["tags"] else
                  "la solicitud excluye ese tipo de imagen" if self.avoid and photo["tags"] & photo_library.AVOID_TAGS else
                  photo_library.unfit(photo, slot))
        if reason:
            self.problems.append({"code": "PLAN-PHOTO", "severity": "ERROR", "where": f"página {where} impresa",
                                  "message": f"página {where} impresa: la foto «{ident}» no sirve: {reason}"})
            return None
        self.used.add(ident)
        width, height = photo_library.slot_size(slot)
        self.placements.append({"page": where, "photo": ident, "slot": slot,
                                "surface_pct": 100.0 if exception else round(100 * width * height / (self.g.page_w * self.g.page_h), 1),
                                "distribution": photo["distribution"], "license": photo["license"],
                                "category": photo["category"], **({"exception": exception} if exception else {})})
        return photo

    def full_page(self, key, slot, where, concepts, exception, motif):
        wanted = (self.plan.get(key) or {}).get("photo")
        photo = self.chosen(wanted, slot, where, exception) if wanted else \
            None if wanted is False else self.place(concepts, where, slot, exception)
        return self.figure(photo, "full", slot) if photo else self.motif(*motif)

    # ---- exhibiciones --------------------------------------------------------------------------------
    def _box(self, ident):
        return self.boxes.get(ident) or self.default_box

    def _rows(self, name):
        return self.chart_rows(name)

    def table_html(self, names):
        competitive = self.intake["benchmark"] == "competitive"
        if competitive:
            entities = [e for e in self.intake["entities"] if any(e in self.table[n] for n in names)]
            head = "".join(f'<th class="num">{esc(n)}</th>' for n in names)
            rows = []
            for entity in entities:
                cells = []
                for n in names:
                    row = self.table[n].get(entity)
                    if row is None:
                        cells.append('<td class="gap">sin dato</td>')
                        continue
                    lead = len(self.table[n]) > 1 and pageplan.leader_of(self.table[n], pageplan.polarity_of(self.table[n])) == entity
                    mark = ' class="lead"' if lead else ""        # fuera del f-string: 3.11 no admite «\» dentro
                    cells.append(f'<td{mark}>{esc(self.fig.value(row["new"]))}</td>')
                cls = ' class="focus"' if entity == self.intake["focus"] else ""
                rows.append(f'<tr{cls}><th scope="row">{esc(entity)}</th>{"".join(cells)}</tr>')
            airy = " airy" if len(rows) <= 4 and len(names) <= 4 else ""
            return (f'<table class="fin{" cols" if len(names) > 4 else airy}"><thead><tr><th>Entidad · {esc(self.new)}</th>{head}'
                    f'</tr></thead><tbody>{"".join(rows)}</tbody></table><p class="exnote">{premium.lead_legend(self.table, names).rstrip(".")}. '
                    f'Solo {esc(self.new)}: la tabla no muestra {esc(self.old)}.</p>')
        rows, coded = [], False
        relative = [abs(self.table[n][self.who(n)]["pct"]) for n in names if self.table[n][self.who(n)]["pct"] is not None]
        peak = max(relative, default=0)
        total, parts = None, []
        for found in pageplan.verified_totals(self.intake, self.table):
            if {found["total"], *found["parts"]} <= set(names):
                total, parts = found["total"], found["parts"]
                names = [total, *parts] + [n for n in names if n != total and n not in parts]
                break
        for n in names:
            row = self.table[n][self.who(n)]
            bar = ""
            if row["pct"] is not None and peak:
                bar = f'<span class="micro" style="width:{float(abs(row["pct"]) / peak) * 9:.1f}mm"></span>'
            cls = "total" if n == total else "part" if n in parts else ""
            code = (self.intake.get("account_codes") or {}).get(n)
            label = f'<span class="code">{esc(code)}</span> {esc(n)}' if code else esc(n)
            coded = coded or bool(code)
            rows.append(f'<tr class="{cls}"><th scope="row">{label}</th><td>{esc(self.fig.value(row["old"]))}</td>'
                        f'<td>{esc(self.fig.value(row["new"]))}</td><td>{esc(self.change_text(n, row, False))}</td>'
                        f'<td>{bar}{esc(self.fig.pct(row["pct"])) if row["pct"] is not None else "—"}</td></tr>')
        size = " dense" if len(rows) > 9 else " airy" if len(rows) <= 5 else ""      # pocas filas: que respiren
        note = '<p class="exnote">—: variación no calculable.</p>' if any(">—</td>" in r for r in rows) else ""
        return (f'<table class="fin{size}{" coded" if coded else ""}"><thead><tr><th>Cuenta o indicador</th><th class="num">{esc(self.old)}</th>'
                f'<th class="num">{esc(self.new)}</th><th class="num">Cambio</th><th class="num">Variación</th></tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table>{note}')

    def positions_html(self, names):
        focus = self.focus
        rows = []
        for n in names:
            data = self.table[n]
            if focus not in data or len(data) < 2:
                continue
            code = self.indicator_code[n]
            now, was = self.facts[f"{code}.rank"], self.facts[f"{code}.rank_old"]
            dots = "".join(f'<i class="{"now" if k == now["value"] else "was" if k == was["value"] else ""}"></i>'
                           for k in range(1, len(data) + 1))
            rows.append(f'<tr><th scope="row">{esc(n)}</th><td>{esc(self.fig.value(data[focus]["new"]))}</td>'
                        f'<td>{esc(was["text"])}</td><td>{esc(now["text"])}</td><td class="dots">{dots}</td></tr>')
        dense = " dense" if len(rows) > 9 else ""
        unranked = [n for n in names if len(self.table[n]) > 1 and not pageplan.polarity_of(self.table[n])]
        order = "De primero a último" if not unranked else "Orden"
        note = f" Sin «mejor» declarado (orden de mayor a menor): {', '.join(unranked)}." if unranked else ""
        return (f'<table class="fin{dense}"><thead><tr><th>Indicador</th><th class="num">{esc(focus)}, {esc(self.new)}</th>'
                f'<th class="num">Posición {esc(self.old)}</th><th class="num">Posición {esc(self.new)}</th>'
                f'<th>{order}</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
                f'<p class="exnote dots"><i class="now"></i>puesto en {esc(self.new)}&emsp;<i class="was"></i>puesto en '
                f'{esc(self.old)}&emsp;Sin anillo: el puesto no cambió. El primer círculo es el 1.º.{esc(note)}</p>')

    def total_of(self, name, where):
        for found in pageplan.verified_totals(self.intake, self.table, signed=True):
            if found["total"] == name:
                return found
        self.problems.append({"code": "PLAN-COMPOSITION-UNVERIFIED", "severity": "ERROR", "where": where,
                              "message": f"{where}: «{name}» no tiene una composición declarada que cuadre en ambos períodos"})
        return None

    def time_exhibit(self, chart, spec, title, box, where):
        """Exhibiciones de serie: líneas, proyección, escenarios y mini series. Exigen tres períodos o más."""
        def refuse(message):
            self.problems.append({"code": "PLAN-CHART", "severity": "ERROR", "where": where, "message": f"{where}: {message}"})
            return "", "", ""

        if not self.intake.get("series_periods"):
            return refuse(f"«{chart}» necesita una serie de tres períodos o más")
        import charts_series
        import series as series_mod
        import stats_core
        points = txt_intake.series_points(self.intake)
        kind = self.intake["series_periods"][0][0]
        known = {series_mod.position(p): _axis_label(p) for p in self.intake["series_periods"]}
        if kind == "month":                                  # un mes ausente se rotula como los demás
            years = {series_mod.position(p) // 12 for p in self.intake["series_periods"]}
            for year in years:
                for part in range(12):
                    known.setdefault(year * 12 + part, _axis_label((kind, (year, part + 1), "")))

        total = spec.get("total")

        def serie_of(name, entity):
            serie = points.get((entity, name)) or []
            if not total or not serie:
                return serie
            try:
                return series_mod.proportion(serie, points.get((entity, total)) or [])
            except stats_core.NotApplicable:
                return []

        def marks(name, entity):
            serie = serie_of(name, entity)
            return [{"x": series_mod.position(q["period"]), "value": q["value"], "unit": q["unit"], "period": q["period"],
                     "text": self.fig.value({"value": q["value"], "unit": q["unit"], "indicator": name})} for q in serie]

        names = spec["indicators"]
        first = names[0]
        if chart == "sparks":
            focus = self.focus
            rows = []
            if len(names) > 8:
                return refuse("«sparks» admite hasta ocho indicadores: repártalos en dos exhibiciones; no se omite ninguno")
            for name in names:
                serie = marks(name, self.who(name) if focus is None else focus)
                if len(serie) < 3:
                    return refuse(f"«{name}» no tiene una serie de tres períodos")
                start, end = serie[0]["value"], serie[-1]["value"]
                unit = serie[-1]["unit"]
                change = (self.fig.delta(end - start, name, unit) if unit == "%" or start <= 0
                          else self.fig.pct((end - start) / start * 100))
                polarity = pageplan.polarity_of(self.table[name])
                good = None if not polarity or end == start else (end > start) == (polarity == "higher")
                rows.append({"label": name, "points": serie, "change_text": change, "good": good})
            a, b = self.intake["series_periods"][0][2], self.intake["series_periods"][-1][2]
            note = f"Cada fila con su propia escala: compare la forma, no la altura. Variación de {a} a {b}."
            body = charts_series.sparks(rows, box[0], box[1], self.p, (a, b)) if box else ""
            return title or f"Recorrido {a}–{b}", note, body
        codes = spec.get("entities") or []
        entities = [self.facts.get(f"{code}.name", {}).get("entity") for code in codes] if codes else [self.who(first)]
        if chart != "series" and len(entities) > 1:
            return refuse(f"«{chart}» dibuja una sola entidad: indique una en `entities`")
        if None in entities or len(entities) > 4:
            return refuse("`entities` admite hasta cuatro identificadores de entidad (E0, E1…)")
        drawn = [{"label": e, "focus": e == self.focus, "points": marks(first, e)} for e in entities]
        if any(len(s["points"]) < 3 for s in drawn):
            return refuse(f"«{first}» no tiene una serie de tres períodos para todas las entidades pedidas")
        xs = [q["x"] for s in drawn for q in s["points"]]
        axis = list(range(min(xs), max(xs) + 1))
        projections, note = [], "Observado en trazo continuo, sin suavizar."
        serie = serie_of(first, entities[0])
        unit = serie[-1]["unit"]
        try:
            if chart == "forecast":
                model = series_mod.forecast(serie, spec.get("horizon") or 1)
                projected = [{"x": xs[-1] + h, "value": q["value"],
                              "text": self.fig.value({"value": q["value"], "unit": unit, "indicator": first})}
                             for h, q in enumerate(model["projection"], 1)]
                projections = [{"label": "proyección", "points": projected}]
                axis += [q["x"] for q in projected]
                note += f" Proyección ({model['method_name']}): no es un hecho ni un intervalo."
            elif chart == "scenario":
                model = series_mod.scenarios(serie, spec.get("horizon") or 1)
                for case, name in zip(model["cases"], ("mayor variación", "variación media", "menor variación")):
                    projections.append({"label": name, "points": [
                        {"x": xs[-1] + h, "value": q["value"],
                         "text": self.fig.value({"value": q["value"], "unit": unit, "indicator": first})}
                        for h, q in enumerate(case["values"], 1)]})
                axis += [xs[-1] + h for h in range(1, (spec.get("horizon") or 1) + 1)]
                note += " Escenarios que repiten variaciones ya vistas: no son pronósticos."
        except stats_core.NotApplicable as exc:
            return refuse(str(exc))
        periods = [(x, known.get(x) or series_mod.label_at(kind, x)) for x in axis]
        self.fig.emitted.extend(name for _x, name in periods)               # rótulos del eje: cifras con origen
        body = ""
        if box:
            figure = lambda v: self.fig.value({"value": v, "unit": unit, "indicator": first})
            ticks = []
            for v in charts_series.tick_values([q["value"] for s in drawn + projections for q in s["points"]]):
                label = figure(v)
                ticks.append((v, self.fig._keep(charts_series._strip(label)) if unit != "%" else label))
            highlight = None
            if spec.get("highlight"):
                main = next((s for s in drawn if s["focus"]), drawn[0])
                found = [next((q for q in main["points"] if q["period"][2] == name), None) for name in spec["highlight"]]
                if None in found or found[0]["x"] >= found[1]["x"]:
                    return refuse("`highlight` pide dos períodos de la serie, en orden: " + " y ".join(spec["highlight"]))
                highlight = (found[0]["x"], found[1]["x"], self.fig.delta(found[1]["value"] - found[0]["value"], first, unit))
            body = charts_series.lines(drawn, box[0], min(box[1], 130.0), self.p, periods, first, unit, projections,
                                       row=chart == "series", ticks=ticks, highlight=highlight)
            if 'data-tick="' in body and unit != "%":
                note += f" Eje en {unit}."
            if highlight:
                note += f" Destacado: {spec['highlight'][0]} a {spec['highlight'][1]}."
            note += (" Eje vertical desde cero." if 'data-zero="1"' in body
                     else " Escala acotada (no parte de cero).")
            if 'data-row="' in body:                                    # solo si las cifras caben sin tocarse
                note += f" Bajo el eje: {entities[0]}, {unit}."
        default = {"series": f"{first} sobre {pageplan.lower_first(total)} · evolución" if total else f"{first} · evolución",
                   "forecast": f"{first} · observado y proyección",
                   "scenario": f"{first} · escenarios condicionados"}[chart]
        return title or default, note, body

    def exhibit(self, ident, spec, where):
        """(título, nota, cuerpo HTML)."""
        chart, names = spec["chart"], spec["indicators"]
        box = self._box(ident)
        first = names[0] if names else None
        focus = self.focus
        note, body = "", ""
        competitive = self.intake["benchmark"] == "competitive"
        if chart in ("ranking", "dumbbell", "slope", "gaps", "scatter") and not competitive:
            self.problems.append({"code": "PLAN-CHART", "severity": "ERROR", "where": where,
                                  "message": f"{where}: «{chart}» necesita varias entidades; con una use changes, columns, "
                                             "table, bridge o share"})
            return "", "", ""
        if chart == "scatter" and len(names) != 2:
            self.problems.append({"code": "PLAN-CHART", "severity": "ERROR", "where": where,
                                  "message": f"{where}: «scatter» necesita exactamente dos indicadores (eje x, eje y)"})
            return "", "", ""
        if chart not in ("table", "positions", "changes", "scatter", "sparks") and len(names) != 1:
            self.problems.append({"code": "PLAN-CHART", "severity": "ERROR", "where": where,
                                  "message": f"{where}: «{chart}» admite exactamente un indicador"})
            return "", "", ""
        if not names:
            self.problems.append({"code": "PLAN-CHART", "severity": "ERROR", "where": where,
                                  "message": f"{where}: la exhibición no indica indicadores"})
            return "", "", ""
        if box and box[0] < MIN_WIDTH.get(chart, 0):
            self.problems.append({"code": "PLAN-NARROW", "severity": "ERROR", "where": where,
                                  "message": f"{where}: «{chart}» necesita al menos {MIN_WIDTH[chart]} mm de ancho y hay "
                                             f"{box[0]:.0f}; use «stack», quite la foto lateral o cambie de gráfico"})
        unit = self.table[first][self.who(first)]["new"]["unit"]
        title = spec["title"] and narrative.resolve(spec["title"], self.facts)
        if chart in TIME_CHARTS:
            return self.time_exhibit(chart, spec, title, box, where)
        if chart == "table":
            return title or "", "", self.table_html(names)
        if chart == "positions":
            return title or f"Posición de {focus}", "", self.positions_html(names)
        if chart == "ranking":
            title = title or f"{first} · {self.new}"
            polarity = pageplan.polarity_of(self.table[first])
            note = "Barras desde cero." + ({"lower": " Menos es mejor.", "higher": " Más es mejor."}.get(polarity, ""))
            twins = [e["indicators"][0] for e in self.page_exhibits if e["chart"] == "ranking" and e["indicators"]
                     and self.table[e["indicators"][0]][self.who(e["indicators"][0])]["new"]["unit"] == unit]
            peers = ()
            if len(twins) > 1:          # misma unidad y lado a lado: el largo se compara, así que la escala debe ser una
                if charts.common_scale([self._rows(n) for n in twins]):
                    peers = [self._rows(n) for n in twins]
                    note += " Misma escala en los gráficos de esta página."
                else:
                    note += " Cada gráfico con su escala: no compare longitudes entre gráficos."
            if box:
                reference = self.median_ref(first)
                body = charts.ranked(self._rows(first), box[0], box[1], self.p, (self.old, self.new, "Cambio"), first,
                                     max_step=24.0, peers=peers, ref=reference)
        elif chart == "dumbbell":
            title = title or first
            note = "Posiciones en escala acotada: la distancia entre puntos no es proporcional al valor desde cero."
            if box:
                stacked = any(charts.stacks(self._rows(e["indicators"][0]), box[0]) for e in self.page_exhibits
                              if e["chart"] == "dumbbell" and e["indicators"])     # gráficos vecinos, misma lectura
                body = charts.dumbbell(self._rows(first), box[0], box[1], self.p, (self.old, self.new, "Cambio"), first,
                                       max_step=24.0, stacked=stacked)
        elif chart == "scatter":
            x_name, y_name = names
            shared = [e for e in self.intake["entities"] if e in self.table[x_name] and e in self.table[y_name]]
            if len(shared) < 4:
                self.problems.append({"code": "PLAN-CHART", "severity": "ERROR", "where": where,
                                      "message": f"{where}: «scatter» necesita al menos cuatro entidades con los dos datos"})
                return "", "", ""
            x_unit, y_unit = (self.table[n][shared[0]]["new"]["unit"] for n in names)
            title = title or f"{y_name} y {pageplan.lower_first(x_name)} · {self.new}"
            note = "Cada punto es una entidad; líneas discontinuas, medianas. La posición no indica causa ni tendencia."
            if box:
                rows, refs = [], {}
                for e in shared:
                    rows.append({"label": e, "focus": e == focus,
                                 "x": float(self.table[x_name][e]["new"]["value"]),
                                 "y": float(self.table[y_name][e]["new"]["value"]),
                                 "x_text": self.fig.value(self.table[x_name][e]["new"]),
                                 "y_text": self.fig.value(self.table[y_name][e]["new"])})
                for key, name, unit_ in (("x", x_name, x_unit), ("y", y_name, y_unit)):
                    middle = statistics.median(self.table[name][e]["new"]["value"] for e in shared)
                    refs[key] = {"value": float(middle), "text": self.fig.amount(middle, name, unit_)}
                import charts_pro
                body = charts_pro.scatter(rows, box[0], min(box[1], 140.0), self.p,
                                          (f"{x_name} ({x_unit})", f"{y_name} ({y_unit})"), title, refs)
        elif chart == "slope":
            title = title or first
            note = "Posiciones en escala acotada: compare inclinación y orden, no alturas desde cero."
            if box:
                body = charts.slope(self._rows(first), box[0], min(box[1], 150.0), self.p, (self.old, self.new), first)
        elif chart == "gaps":
            title = title or f"{first}: diferencia frente a {focus}, {self.new}"
            note = "Cada barra parte de cero: es la cifra de la entidad menos la de " + focus + "."
            items = sorted(((e, v) for (n, e), v in self.pair_gaps.items() if n == first), key=lambda kv: -kv[1])
            rows = [{"label": e, "value": float(v), "text": self.fig.delta(v, first, unit), "focus": False} for e, v in items]
            if box and rows:
                body = charts.diverging(rows, box[0], box[1], self.p, first, max_step=18.0 if len(rows) > 4 else 28.0,
                                        highlight=-1)
        elif chart == "changes":
            if len(names) == 1 and competitive:
                title = title or f"{first}: cambio de cada entidad"
                items = sorted(self.table[first].items(), key=lambda kv: -kv[1]["delta"])
                rows = [{"label": e, "value": float(r["delta"]), "text": self.fig.delta(r["delta"], first, unit),
                         "focus": e == focus, "good": self.good_of(first, r)} for e, r in items]
                if box:
                    body = charts.diverging(rows, box[0], box[1], self.p, first, max_step=18.0 if len(rows) > 4 else 28.0)
            else:
                mine = [(n, self.table[n][self.who(n)]) for n in names]
                groups = [(label, [(n, r) for n, r in mine if keep(r)], key) for label, keep, key in (
                    ("Variación relativa", lambda r: r["pct"] is not None, "pct"),
                    ("Cambio en puntos porcentuales", lambda r: r["new"]["unit"] == "%", "delta"))]
                groups = [(t, sorted(i, key=lambda kv: -abs(kv[1][k])), k) for t, i, k in groups if i]
                title = title or "Cambios entre períodos"
                if len(groups) == 1:
                    note = groups[0][0] + "."
                if box:
                    count = sum(len(i) for _t, i, _k in groups)
                    head = 5.0 if len(groups) > 1 else 0.0
                    step = min(16.0 if count > 4 else 28.0, (box[1] - head * len(groups) - 2) / max(1, count))
                    for label, items, key in groups:
                        rows = [{"label": n, "value": float(r[key]), "good": self.good_of(n, r),
                                 "text": self.fig.pct(r["pct"]) if key == "pct"
                                 else self.fig.delta(r["delta"], n, "%")} for n, r in items]
                        if head:
                            body += f'<p class="exnote" style="height:{head}mm">{esc(label)}</p>'
                        body += charts.diverging(rows, box[0], step * len(rows), self.p, label, max_step=step,
                                                 highlight=-1)    # son indicadores: el color propio no los distingue
                    if head:   # dos gráficos apilados: en flujo normal dentro del hueco medido
                        body = f'<div style="position:absolute;inset:0">{body}</div>'
        elif chart == "columns":
            row = self.table[first][self.who(first)]
            title = title or f"{first} · {self.who(first)}"
            twins = [e["indicators"][0] for e in self.page_exhibits if e["chart"] == "columns" and len(e["indicators"]) == 1]
            units = {self.table[n][self.who(n)]["new"]["unit"] for n in twins}
            peak = None
            note = "Columnas desde cero."
            if len(twins) > 1 and len(units) == 1:          # misma unidad: una sola escala para poder comparar alturas
                peak = [float(self.table[n][self.who(n)][s]["value"]) for n in twins for s in ("old", "new")]
                note = "Columnas desde cero, con la misma escala en esta página."
            elif len(twins) > 1:
                note = "Columnas desde cero, cada gráfico con su escala: no compare alturas entre gráficos."
            if box:
                points = [{"period": p, "value": float(row[s]["value"]), "text": self.fig.value(row[s])}
                          for s, p in (("old", self.old), ("new", self.new))]
                body = charts.columns(points, min(box[0], 150.0), min(box[1], 120.0), self.p, first, 18, extent=peak,
                                      change=self.change_pill(first, row))
        elif chart in ("bridge", "share"):
            found = self.total_of(first, where)
            if not found:
                return "", "", ""
            if focus not in self.table[first]:
                return "", "", ""
            total = self.table[first][focus]
            parts = found["parts"]
            if chart == "bridge":
                title = title or f"De {self.old} a {self.new}: aporte de cada parte a {pageplan.lower_first(first)}"
                if box:
                    start = {"label": f"{self.old}", "value": float(total["old"]["value"]), "text": self.fig.value(total["old"])}
                    end = {"label": f"{self.new}", "value": float(total["new"]["value"]), "text": self.fig.value(total["new"])}
                    moves = [(n, s, s * self.table[n][focus]["delta"]) for n, s in zip(parts, found["signs"])]
                    steps = [{"label": n if s > 0 else f"{n} (resta)", "value": float(v),
                              "good": self.good_of(n, self.table[n][focus]),
                              "text": self.fig.delta(v, n, unit)} for n, s, v in moves]
                    if -1 in found["signs"]:
                        note = "Cada paso es su efecto sobre el total: en las cuentas que restan, un alza lo reduce."
                    peak = max(abs(s["value"]) for s in steps)
                    if peak >= 0.08 * max(abs(start["value"]), abs(end["value"])):
                        body = charts.bridge(start, steps, end, box[0], min(box[1], 130.0), self.p, first)
                    else:   # cambios diminutos frente al total: a escala propia desde cero, sin cortar ningún eje
                        note = f"Cambios pequeños frente al total: se muestran solo los aportes, desde cero. {note}".strip()
                        room = 30.0 if self.p["style"] == "classic" else 44.0      # pocas filas: que ocupen su caja
                        body = charts.diverging(sorted(steps, key=lambda s: -s["value"]), box[0],
                                                min(box[1] - 3, room * len(steps)), self.p, first, max_step=room, highlight=-1)
            elif -1 in found["signs"]:
                self.problems.append({"code": "PLAN-CHART", "severity": "ERROR", "where": where,
                                      "message": f"{where}: «share» no aplica a un total con restas; use bridge"})
                return "", "", ""
            else:
                title = title or f"Composición de {pageplan.lower_first(first)}"
                if box:
                    periods = []
                    for side, period in (("old", self.old), ("new", self.new)):
                        entries = []
                        for n in parts:
                            share = self.facts.get(f"{self.indicator_code[n]}.share_{side}")
                            entries.append({"label": n, "value": float(self.table[n][focus][side]["value"]),
                                            "text": self.fig.value(self.table[n][focus][side]),
                                            "share_text": share["text"] if share else ""})
                        if any(e["value"] < 0 for e in entries):
                            self.problems.append({"code": "PLAN-CHART", "severity": "ERROR", "where": where,
                                                  "message": f"{where}: «share» no admite partes negativas; use bridge o table"})
                            return "", "", ""
                        periods.append({"period": period, "parts": entries})
                    body = charts.share(periods, box[0], box[1], self.p, first)
        return title, note, body

    def exhibit_html(self, page_key, k, spec, where):
        ident = f"{page_key}-{k}"
        title, note, body = self.exhibit(ident, spec, where)
        head = f'<p class="extitle">{esc(title)}</p>' if title else ""
        sub = f'<p class="exnote">{esc(note)}</p>' if note else ""
        flex = f' style="flex:{spec["weight"]} 1 0"' if spec["weight"] != 1 else ""
        return f'<div class="ex"{flex}>{head}{sub}<div class="exbody" data-box="{ident}">{body}</div></div>'

    # ---- cifras y frases -----------------------------------------------------------------------------
    def context_text(self, ident):
        key = ident.rsplit(".", 1)[-1]
        fact = self.facts[ident]
        label = _CONTEXT.get(key)
        if label is None:
            return fact["text"]
        return f'{label.format(old=self.old, new=self.new, other=fact.get("other", ""))}: {fact["text"]}'

    def figures_html(self, page, row, key="sum"):
        items = []
        # cifras protagonistas en fila: un mismo cuerpo, el que cabe en la más ancha
        fitted = [self.fitted[f"{key}-{i}"] for i in range(len(page["figures"])) if f"{key}-{i}" in self.fitted]
        level = min(fitted) if row and fitted else None
        for i, item in enumerate(page["figures"]):
            text = self.facts[item["fact"]]["text"]
            context = " · ".join(self.context_text(c) for c in item["context"])
            long = "" if self.measured_figures else " long xlong" if len(text) > 10 else " long" if len(text) > 8 else ""
            ident = f"{key}-{i}"
            fit = level or self.fitted.get(ident)
            size = f' style="font-size:{fit}pt"' if fit else ""
            items.append(f'<div class="fg{" first" if i == 0 else ""}" data-fact="{item["fact"]}">'
                         f'<span class="v{long}" data-fig="{ident}"{size}>{esc(text)}</span>'
                         f'<span class="l">{self.text(item["label"])}</span>'
                         + (f'<span class="c">{esc(context)}</span>' if context else "") + "</div>")
        return f'<div class="figs{" row-figs" if row else ""}">{"".join(items)}</div>' if items else ""

    def statements_html(self, statements, row=False):
        groups = []                     # los datos calculados seguidos comparten rótulo
        for s in statements:
            if groups and s["kind"] == "fact" and groups[-1][0] == "fact":
                groups[-1][1].append(s["text"])
            else:
                groups.append((s["kind"], [s["text"]]))
        items = "".join(f'<div class="st st-{kind}" data-statement="{kind}"><span class="k">'
                        f'{narrative.KINDS[kind][0] if len(texts) == 1 else "Datos calculados"}</span>'
                        + "".join(f"<p>{self.text(t)}</p>" for t in texts) + "</div>" for kind, texts in groups)
        return f'<div class="sts{" row-sts" if row else ""}">{items}</div>' if items else ""

    def method_notes(self, refs) -> str:
        """Notas de cálculo de las afirmaciones que sustentan lo escrito. Las imprime el motor: redactar de otra forma, o
        abreviar, no puede hacer desaparecer un coeficiente, su advertencia ni la observación de la que depende."""
        written, notes = self.written_refs(), []
        for r in dict.fromkeys(refs):
            stat = (self.facts.get(r) or {}).get("stat")
            if stat and stat.get("note"):
                notes.append(stat["note"])
            elif stat and r not in written:          # usada solo como premisa: su resultado y sus cautelas también se ven
                notes.append(f"cálculo usado como premisa: {self.facts[r]['text']}.")
        notes = [n[:1].upper() + n[1:] for n in notes]
        return f'<p class="note method">{esc(" ".join(notes))}</p>' if notes else ""

    def written_refs(self) -> set:
        """Afirmaciones cuya frase aparece escrita en alguna parte del informe."""
        found = set()

        def walk(node):
            if isinstance(node, str):
                found.update(narrative._REF.findall(node))
            elif isinstance(node, dict):
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)

        walk(self.plan["pages"])
        walk(self.plan["summary"])
        found.update(c for page in self.plan["pages"] if page.get("composition") == "register"
                     for s in page["statements"] for c in s.get("basis") or [])
        return found

    def page_refs(self, page) -> list:
        """Afirmaciones cuya nota va en esta página: cada nota se imprime una vez, donde se escribe la afirmación o, si nadie
        la escribe, donde primero se usa como premisa."""
        written = lambda p: [r for t in (p["lead"], p["note"], *[s["text"] for s in p["statements"]]) if t
                             for r in narrative._REF.findall(t)]
        used = lambda p: list(p["cited"]) + [r for s in p["statements"] for r in s["support"]]
        homes = {}
        for find in (written, used):
            for p in self.plan["pages"]:
                for r in find(p):
                    homes.setdefault(r, id(p))
        return [r for r in written(page) + used(page) if homes.get(r, id(page)) == id(page)]

    # ---- páginas -------------------------------------------------------------------------------------
    def used_indicators(self, page):
        names = [n for e in page["exhibits"] for n in e["indicators"]]
        refs = [f["fact"] for f in page["figures"]] + [c for f in page["figures"] for c in f["context"]] + page["cited"] \
            + [r for s in page["statements"] for r in s["support"]]
        names += [self.facts[r]["indicator"] for r in refs if self.facts[r]["indicator"]]
        return [n for n in dict.fromkeys(names) if n in self.table]

    def plan_page(self, page, index, total, tag=None):
        where = str(index)
        spec = page["photo"]
        photo = self.chosen(spec["id"], SLOT_OF[spec["placement"]], index + self.offset - 1) if spec else None
        figure, classes, width = "", f" comp-{page['composition']}", self.g.page_w - 2 * self.g.margin
        if photo:
            placement = spec["placement"]
            figure = self.figure(photo, {"band": "band", "side-right": "side-right", "side-left": "side-left",
                                         "wide": "wide-right"}[placement], SLOT_OF[placement])
            classes += " has-" + {"band": "band", "side-right": "side-right", "side-left": "side-left",
                                  "wide": "wide-right"}[placement]
        comp = page["composition"]
        key = tag or f"p{index}"
        if page.get("scale") == "grande":
            classes += " big"
        self.page_exhibits = page["exhibits"]
        exhibits = [self.exhibit_html(key, k, e, f"página de contenido {where}") for k, e in enumerate(page["exhibits"])]
        note = f'<p class="note">{self.text(page["note"])}</p>' if page["note"] else ""
        note += self.method_notes(self.page_refs(page))
        lead = f'<p class="answer lead">{self.text(page["lead"])}</p>' if page["lead"] else ""
        if comp == "editorial":
            big = f'<p class="biglead">{self.text(page["lead"])}</p>' if page["lead"] else ""
            body = (f'<div class="col col-text">{big}{self.figures_html(page, True, key)}{self.statements_html(page["statements"])}'
                    f'{note}</div><div class="col col-ex">{"".join(exhibits)}</div>')
            lead = ""
        elif comp == "stack":
            row = f'<div class="row-ex">{"".join(exhibits)}</div>' if exhibits else ""
            body = (f'{self.figures_html(page, True, key)}{row}{self.statements_html(page["statements"], True)}{note}')
        elif comp == "register":
            rows = "".join(self.register_row(i, s) for i, s in enumerate(page["statements"], 1))
            row = f'<div class="row-ex">{"".join(exhibits)}</div>' if exhibits else ""
            body = f'{self.figures_html(page, True, key)}<div class="register">{rows}</div>{row}{note}'
        elif comp == "cards":
            cards = "".join(f'<div class="card st-{s["kind"]}" data-statement="{s["kind"]}"><span class="n">{i}</span><div>'
                            f'<span class="k">{narrative.KINDS[s["kind"]][0]}</span><p>{self.text(s["text"])}</p></div></div>'
                            for i, s in enumerate(page["statements"], 1))
            row = f'<div class="row-ex">{"".join(exhibits)}</div>' if exhibits else ""
            kinds = {s["kind"] for s in page["statements"]}
            common = len(kinds) == 1 and len(page["statements"]) > 1          # el rótulo, una vez y no en cada tarjeta
            heading = f'<p class="cardsk">{_PLURAL[kinds.copy().pop()]}</p>' if common else ""
            body = (f'{self.figures_html(page, True, key)}{heading}<div class="cards{" uniform" if common else ""}">'
                    f'{cards}</div>{row}{note}')
        else:
            text = (f'<div class="col col-text">{self.figures_html(page, False, key)}{self.statements_html(page["statements"])}'
                    f'{note}</div>')
            other = f'<div class="col col-ex">{"".join(exhibits)}</div>'
            body = other + text if comp == "split-right" else text + other
        names = self.used_indicators(page)
        sources = sorted({self.table[n][e][s]["source"] for n in names for e in self.table[n] for s in ("old", "new")}) or \
            [s["id"] for s in self.intake["sources"]]
        titles = [next(s["title"] or s["file"] for s in self.intake["sources"] if s["id"] == sid) for sid in sources]
        kind = "cambios y posiciones calculados" if self.intake["benchmark"] == "competitive" else "cambios calculados"
        source = f'Fuente: {"; ".join(titles)}. Cifras no verificadas; {kind}.'
        if page["statements"]:
            source += " " + self.reviewed()
        traces = sorted({t for n in names for r in self.table[n].values() for t in r["trace"]})
        page.update(traces=traces, sources=sources, number=index + self.offset - 1, indicators=names,
                    photo_id=photo["id"] if photo else None)
        head = (f'<div class="titles"><p class="question">{self.text(page["question"])}</p>'
                f'<h2 class="headline">{self.text(page["headline"])}{self.chip(f"p{index}.headline")}</h2>{lead}</div>')
        topic = page["topic"] and narrative.resolve(page["topic"], self.facts) or "Análisis"
        if "\u25c7" in head + body:          # cada signo se explica en la página donde aparece
            source += " \u25c7: por revisar."
        return (f'<section class="page plan{classes}" data-kind="question" data-question="{index}" data-layout="{comp}" '
                f'data-traces="{esc(" ".join(traces))}">{figure}<div class="content">{self.run(topic)}{head}'
                f'<div class="cbody c-{comp}">{body}</div>{self.foot(page["number"], total, source)}</div></section>')

    def front_pages(self) -> int:
        """Páginas entre la portada y el contenido. Sin índice, el resumen no desaparece: va en su propia página."""
        index = int(bool(self.brief["executive_index"]))
        return index + 1 if self.plan["summary"] and (self.split_summary or not index) else index

    def summary_block(self):
        summary = self.plan["summary"]
        figures = self.figures_html({"figures": summary["figures"]}, True)
        figures = f'<div class="sumfigs">{figures}</div>' if figures else ""
        return (f'<h2 class="sumh">{self.text(summary["headline"])}{self.chip("summary.headline")}</h2>{figures}'
                f'{self.statements_html(summary["statements"])}{self.method_notes(self.only_in_summary())}')

    def only_in_summary(self) -> list:
        """Premisas del resumen que ninguna página de contenido vuelve a citar."""
        refs = lambda block: [r for s in block["statements"] for r in s["support"]]
        elsewhere = {r for page in self.plan["pages"] for r in list(page["cited"]) + refs(page)}
        summary = self.plan["summary"]
        used = list(summary.get("cited") or []) + list(summary.get("basis") or []) + refs(summary)
        return [r for r in dict.fromkeys(used) if r not in elsewhere]          # también las premisas del titular

    def register_row(self, number, statement):
        """Recomendación junto a las afirmaciones calculadas que declara como premisa."""
        why = "".join(f'<p>{self.text("{%s}." % c)}</p>' for c in statement.get("basis") or [])
        why = f'<div class="why"><b>Se apoya en</b>{why}</div>' if why else ""
        return (f'<div class="row st-{statement["kind"]}" data-statement="{statement["kind"]}"><span class="n">{number}</span>'
                f'<div class="main"><span class="k">{narrative.KINDS[statement["kind"]][0]}</span>'
                f'<p class="do">{self.text(statement["text"])}</p></div>{why}</div>')

    def toc(self):
        mark = lambda i: '<span class="mk">◇</span>' if f"p{i}.headline" in self.marks else ""
        rows = "".join(f'<li><span class="n">{i}</span><span class="h">{mark(i)}{self.text(p["headline"])}</span>'
                       f'<span class="pg">{i + self.offset - 1}</span></li>' for i, p in enumerate(self.plan["pages"], 1))
        return f'<ol class="toc2{" few" if len(self.plan["pages"]) <= 7 else ""}">{rows}</ol>'

    def index_pages(self, number, total):
        summary = self.plan["summary"]
        legend = " ◇: titular interpretativo por revisar." if any(k.startswith("p") and k.endswith(".headline")
                                                                  for k in self.marks) else ""
        foot = f"Resumen: {self.reviewed().lower()} Cifras de {self.old} y {self.new} declaradas; cambios calculados.{legend}"
        run = lambda topic: self.run(topic)
        out = []
        indexed = bool(self.brief["executive_index"])
        if summary and indexed and not self.split_summary:
            out.append(f'<section class="page plan plan-index" data-kind="index">'
                       f'<div class="content">{run("Resumen ejecutivo e índice")}<div class="cbody">'
                       f'<div class="col col-sum">{self.summary_block()}</div><div class="col col-toc">{self.toc()}</div>'
                       f'</div>{self.foot(number, total, foot)}</div></section>')
            return out
        if summary:
            band = summary.get("photo") and self.chosen(summary["photo"]["id"], "band", number)
            band_figure, band_class = (self.figure(band, "band", "band"), " has-band") if band else ("", "")
            out.append(f'<section class="page plan plan-summary{band_class}" data-kind="summary">{band_figure}<div class="content">{run("Resumen ejecutivo")}'
                       f'<div class="cbody" style="flex-direction:column">{self.summary_block()}</div>'
                       f'{self.foot(number, total, foot)}</div></section>')
            number += 1
        if not indexed:
            return out
        reserved = {(self.plan.get(side) or {}).get("photo") for side in ("cover", "back")} \
            | {(p["photo"] or {}).get("id") for p in self.plan["pages"]} \
            | {((self.plan["summary"] or {}).get("photo") or {}).get("id")}
        pinned = (self.plan.get("index") or {}).get("photo")
        added = {i for i in reserved if i} - self.used           # el índice no toma una foto que el plan pide después
        self.used |= added
        if "index_photo" in self.plan:               # con dirección artística solo entra la foto que ella asignó
            wanted = self.plan["index_photo"]
            photo = self.chosen(wanted, "strip", number) if wanted and not self.index_level else None
        elif pinned is not None:
            photo = self.chosen(pinned, "strip", number) if pinned and not self.index_level else None
        else:
            photo = None if self.index_level else self.place(("panorama", "cumbre", "montana", "horizonte", "vision"), number, "strip")
        self.used -= added
        figure = self.figure(photo, "strip", "strip") if photo else ""
        dense = " dense-toc" if self.index_level > 1 else ""
        out.append(f'<section class="page plan index{"" if photo else " nophoto"}{dense}" data-kind="index">{figure}<div class="content">'
                   f'{run("Índice")}<h2>Contenido</h2>{self.toc()}'
                   f'{self.foot(number, total, "Cada entrada es la conclusión de su página." + legend)}</div></section>')
        return out

    def plan_cover(self):
        style = self.plan["cover"].get("style", "full")
        if style == "type":
            back = ""
        elif style == "split":
            back = self.full_page("cover", "wide", 1, ("portada", "panorama", "horizonte", "vision"),
                                  "portada con fotografía en media página junto al panel de título", self.g.cover_motif)
        else:
            back = self.full_page("cover", "cover", 1, ("portada", "panorama", "horizonte", "vision"),
                                  "portada a sangre con texto sobre degradado opaco", self.g.cover_motif)
        brand = premium._logo_img(self.identity) if self.identity is not None and self.identity.logo is not None else \
            f'<div class="wordmark">{esc(self.meta["organization"])}</div>'
        scope = (f"{len(self.intake['entities'])} entidades comparadas" if self.intake["benchmark"] == "competitive"
                 else "Una entidad, sin comparadores externos")
        synthetic = " · datos sintéticos" if self.brief["synthetic"] else ""
        title = self.meta["title"].replace(f" {self.old}–{self.new}", "").replace(f" {self.span[0]}–{self.span[1]}", "")
        title = title.rstrip(" ,;:·–—-")
        title = re.sub(r" (?=(?:19|20)\d{2}\b[).]?$)", "\u00a0", title)      # un año no queda solo en su línea
        size = ' style="font-size:34pt"' if len("".join(self.span)) > 14 else ""
        if size and style == "split":           # en media página los períodos largos van más pequeños para no partirse
            size = ' style="font-size:25pt"'
        kicker = narrative.resolve(self.plan["cover"]["kicker"], self.facts) if self.plan["cover"].get("kicker") else \
            premium.cover_kicker(title, self.intake["benchmark"] == "competitive", self.brief["sector"])
        tag = f'<p class="tag">{esc(kicker)}</p>' if kicker else ""
        scrim = SCRIM if style == "full" and self.plan.get("art_direction") else ""
        return (f'<section class="page cover cv-{style}" data-kind="cover">{back}<div class="brand">{brand}</div>'
                f'{tag}<div class="panel-text"{scrim}><p class="years"{size}>{esc(self.span[0])}–{esc(self.span[1])}</p>'
                f'<h1>{esc(title)}</h1><div class="meta"><p><span>Organización</span>{esc(self.meta["organization"])}</p>'
                f'<p><span>Alcance</span>{esc(scope)}</p>'
                f'<p><span>Estado</span>{"Aprobado por el propietario" if self.approved else "Borrador para revisión"}{synthetic}</p>'
                f'</div></div></section>')

    def plan_back(self, total, notices):
        style = self.plan["back"].get("style", "panel")
        figure = "" if style == "light" else self.full_page(
            "back", "back", total, ("cierre", "orientacion", "horizonte", "logro", "camino"),
            "contraportada a sangre con panel opaco para el texto", self.g.back_motif)
        kind = ("comparación entre entidades declaradas y entre períodos" if self.intake["benchmark"] == "competitive"
                else "evolución de una misma entidad a lo largo de la serie; no hay comparadores externos"
                if self.intake.get("series_periods") else
                "comparación entre dos períodos de una misma entidad; no hay comparadores externos")
        logo = f'<div class="logo">{premium._logo_img(self.identity)}</div>' \
            if self.identity is not None and self.identity.logo is not None \
            else f'<div class="wordmark">{esc(self.meta["organization"])}</div>'
        items = [f"Alcance: {kind}.", self.period_line(),
                 "Fuentes: " + "; ".join(s["title"] or s["file"] for s in self.intake["sources"]) + ".",
                 "Cambio = período final − período inicial. Variación relativa = cambio dividido por el valor inicial.",
                 "Las cifras son las declaradas en los archivos: se comprobó la aritmética, no su veracidad.",
                 "Lecturas, hipótesis y recomendaciones son interpretación del redactor"
                 + (", no datos." if self.approved else " y requieren revisión de una persona."),
                 "Solo las frases construidas con afirmaciones calculadas están verificadas; el resto, no."
                 + ("" if self.approved else " El signo ◇ señala texto del redactor que falta revisar."),
                 "Indicador evaluable: los datos declaran si es mejor que suba o que baje."]
        items += notices
        ratios = any(f.get("ratio") for f in self.facts.values())
        statement = self.intake.get("statement")
        if statement:
            codes = [f"{i['name']} (código {i['code'] or 'no declarado'})" for i in statement["institutions"]]
            declared = sorted({f["unit_declared"] or "no declarada" for f in statement["files"]})
            items.append(f"Institución: {', '.join(codes)}. Unidad declarada: {', '.join(declared)}.")
            items.append(statement["not_computed"] if not ratios else
                         "No se calculan indicadores normativos (ROE, ROA, eficiencia, cuotas de mercado).")
        if ratios:           # la hoja de método no puede negar lo que el informe muestra
            items.append("Los cocientes mostrados dividen dos cifras declaradas; no tienen definición normativa y los datos "
                         "no declaran su alcance.")
        if any("exception" not in p for p in self.placements):
            items.append("Las fotografías acompañan la lectura; son conceptuales y no son evidencia.")
        items.append("Textos aceptados en la hoja de revisión: versión aprobada por el propietario." if self.approved
                     else "Borrador pendiente de revisión y aprobación.")
        listed = f'<h2>Alcance y método</h2><ul>{"".join(f"<li>{esc(x)}</li>" for x in items)}</ul>'
        inner = listed + logo if style == "light" else logo + listed
        return f'<section class="page back bk-{style}" data-kind="back">{figure}<div class="panel-text">{inner}</div></section>'

    def compose(self, notices: list) -> tuple:
        cover, index, back = (bool(self.brief[k]) for k in ("cover", "executive_index", "back_cover"))
        front = self.front_pages()
        self.offset = 1 + int(cover) + front
        total = self.offset - 1 + len(self.plan["pages"]) + int(back)
        out = [self.plan_cover()] if cover else []
        content = [self.plan_page(page, i, total) for i, page in enumerate(self.plan["pages"], 1)]
        if front:
            out += self.index_pages(1 + int(cover), total)
        out += content
        if back:
            out.append(self.plan_back(total, notices))
        return self.document_of(out), self.placements, total

    def document_of(self, sections):
        css = premium._css(self.p, self.fonts, self.g) + _css(self.p, self.g)
        return (f'<!DOCTYPE html>\n<html lang="es"><head><meta charset="utf-8"><title>{esc(self.meta["title"])}</title>\n'
                f'<style>{css}</style></head>\n<body>\n' + "\n".join(sections) + "\n</body></html>\n")

    def trials(self, items):
        """Documento con cada candidata en su propia página: (html, [códigos de problema de cada una])."""
        sections, problems = [], []
        self.offset = 1 + int(bool(self.brief["cover"])) + self.front_pages()
        total = self.offset - 1 + len(self.plan["pages"]) + int(bool(self.brief["back_cover"]))
        for index, page, tag in items:
            self.used, self.placements, self.problems = set(), [], []
            sections.append(self.plan_page(page, index, total, tag))
            problems.append([p["code"] for p in self.problems])
        self.used, self.placements, self.problems = set(), [], []
        return self.document_of(sections), problems


# ------------------------------------------------------------------------------------------------ medición en el navegador
PROBE = """<script>(function(){var MM=96/25.4,bad=[],box=[],gap=[],fig=[],fill=[],wrap=[];
document.querySelectorAll('section.page').forEach(function(p,i){var out=false;
p.querySelectorAll('.content,.panel-text').forEach(function(c){var B=c.getBoundingClientRect();
c.querySelectorAll('h1,h2,h3,p,table,li,.foot,.fg,.st,.card,.ex').forEach(function(e){var r=e.getBoundingClientRect();
if(r.width&&r.height&&(r.bottom>B.bottom+1||r.right>B.right+1||r.top<B.top-1))out=true})});
p.querySelectorAll('.cbody,.col,.row-ex,.ex,.exbody,.cards,.row-sts,.figs').forEach(function(x){var X=x.getBoundingClientRect();
x.querySelectorAll(':scope>*,table,.st p,.fg .v').forEach(function(e){if(e.tagName.toLowerCase()==='svg')return;
var r=e.getBoundingClientRect();if(r.width&&r.height&&(r.bottom>X.bottom+1.5||r.right>X.right+1.5))out=true})});
if(p.querySelector('svg[data-cramped]'))out=true;
p.querySelectorAll('svg.chart').forEach(function(g){var W=g.viewBox.baseVal.width,H=g.viewBox.baseVal.height;
g.querySelectorAll('text').forEach(function(t){var b=t.getBBox();if(b.x<-.8||b.x+b.width>W+.8||b.y+b.height>H+1.5)out=true})});
p.querySelectorAll('.fin td,.fin th,.fg .v').forEach(function(c){if(c.scrollWidth>c.clientWidth+1&&c.clientWidth>0)out=true});
p.querySelectorAll('.figs').forEach(function(f){var v=f.querySelectorAll('[data-fig]'),W=f.getBoundingClientRect().width;
var row=getComputedStyle(f).flexDirection==='row',own=f.closest('.sumfigs'),gp=parseFloat(getComputedStyle(f).columnGap)||0;
var w=[].map.call(v,function(e){var g=document.createRange();g.selectNodeContents(e);return g.getBoundingClientRect().width});
var sum=w.reduce(function(a,b){return a+b},0),room=W-gp*(v.length-1);
[].forEach.call(v,function(e,k){var avail=own?e.parentNode.getBoundingClientRect().width:(row&&v.length>1?(sum>room?w[k]*room/sum:w[k]):W);
fig.push(e.getAttribute('data-fig')+':'+(parseFloat(getComputedStyle(e).fontSize)*.75).toFixed(1)+':'+w[k].toFixed(1)+':'+avail.toFixed(1))})});
var cb=p.querySelector('.cbody');if(cb){var C=cb.getBoundingClientRect(),S=8,nx=Math.ceil(C.width/S),ny=Math.ceil(C.height/S),g=new Uint8Array(nx*ny);
var mark=function(l,t,rr,b){for(var y=Math.max(0,Math.floor((t-C.top)/S));y<Math.min(ny,Math.ceil((b-C.top)/S));y++)
for(var x=Math.max(0,Math.floor((l-C.left)/S));x<Math.min(nx,Math.ceil((rr-C.left)/S));x++)g[y*nx+x]=1};
cb.querySelectorAll('p,li,table,.fg .v,.card .n').forEach(function(e){var r=e.getBoundingClientRect();if(r.width&&r.height)mark(r.left,r.top,r.right,r.bottom)});
cb.querySelectorAll('svg.chart').forEach(function(s){var bb=s.getBBox(),r=s.getBoundingClientRect(),k=r.width/s.viewBox.baseVal.width;
mark(r.left+bb.x*k,r.top+bb.y*k,r.left+(bb.x+bb.width)*k,r.top+(bb.y+bb.height)*k)});
var on=0;for(var q=0;q<g.length;q++)on+=g[q];fill.push((i+1)+':'+(on/(nx*ny||1)).toFixed(3))}
var tall=0;p.querySelectorAll('.cbody .fin th,.cbody .fin td').forEach(function(c){var g=document.createRange();g.selectNodeContents(c);
var st=getComputedStyle(c),lh=parseFloat(st.lineHeight)||parseFloat(st.fontSize)*1.3;if(g.getBoundingClientRect().height>lh*2.5)tall++});
wrap.push((i+1)+':'+tall);
p.querySelectorAll('[data-box]').forEach(function(x){var r=x.getBoundingClientRect();
box.push(x.getAttribute('data-box')+':'+(r.width/MM).toFixed(1)+':'+(r.height/MM).toFixed(1))});
var foot=p.querySelector('.foot');if(foot){var top=foot.getBoundingClientRect().top,low=0;
p.querySelectorAll('.content p,.content li,.content table,.content h2,.content .fg,.content .st,.content .card').forEach(function(e){
if(e.closest('.foot'))return;var r=e.getBoundingClientRect();if(r.height&&r.bottom>low)low=r.bottom});
p.querySelectorAll('.content svg.chart').forEach(function(g){var b=g.getBBox(),r=g.getBoundingClientRect();
var v=r.top+(b.y+b.height)*(r.height/g.viewBox.baseVal.height);if(v>low)low=v});
gap.push((i+1)+':'+((top-low)/MM).toFixed(1))}
if(out)bad.push(i+1)});
document.title='FIT['+bad.join(' ')+']BOX['+box.join(' ')+']GAP['+gap.join(' ')+']FIG['+fig.join(' ')+']FILL['+fill.join(' ')+']WRAP['+wrap.join(' ')+']'})()</script>"""


MEASURE_BATCH = 10          # el resultado viaja en el título del PDF, que se corta a 4096 caracteres
_SECTION = re.compile(r'<section class="page.*?</section>\n?', re.S)


def measure(doc: str):
    """{tight: [páginas], boxes: {id: (mm, mm)}, gaps: {página: mm libres sobre el pie}, fill, fitted}; None si no hay
    navegador o no se pudo medir alguna parte (nunca un resultado parcial)."""
    edge = pdf_build.find_edge()
    if edge is None:
        return None
    sections = _SECTION.findall(doc)
    head = doc[:doc.index("<section class=\"page")] if sections else doc
    batches = [head + "".join(sections[i:i + MEASURE_BATCH]) + "\n</body></html>\n"
               for i in range(0, len(sections), MEASURE_BATCH)] or [doc]
    merged = {"tight": [], "boxes": {}, "gaps": {}, "fitted": {}, "fill": {}, "wrapped": {}}
    for number, batch in enumerate(batches):
        part = _measure_one(edge, batch)
        if part is None:
            return None
        offset = number * MEASURE_BATCH
        merged["tight"] += [n + offset for n in part["tight"]]
        merged["boxes"].update(part["boxes"])
        merged["fitted"].update(part["fitted"])
        for key in ("gaps", "fill", "wrapped"):
            merged[key].update({n + offset: v for n, v in part[key].items()})
    return merged


def _measure_one(edge: str, doc: str):
    with tempfile.TemporaryDirectory(prefix="compose-", ignore_cleanup_errors=True) as tmp:
        probe, out = os.path.join(tmp, "probe.html"), os.path.join(tmp, "probe.pdf")
        with open(probe, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(doc.replace("</body>", PROBE + "</body>"))
        try:
            pdf_build.print_to_pdf(edge, probe, out)
            with open(out, "rb") as fh:
                title = pdf_inspect.inspect_pdf(fh.read())["title"] or ""
        except Exception:
            return None
    found = re.fullmatch(r"FIT\[([\d ]*)\]BOX\[([^\]]*)\]GAP\[([^\]]*)\]FIG\[([^\]]*)\]FILL\[([^\]]*)\]WRAP\[([^\]]*)\]", title)
    if found is None:
        return None
    return {"tight": [int(x) for x in found[1].split()],
            "boxes": {k: (float(w), float(h)) for k, w, h in (item.split(":") for item in found[2].split())},
            "gaps": {int(k): float(v) for k, v in (item.split(":") for item in found[3].split())},
            "fitted": fit_sizes(found[4].split()),
            "fill": {int(k): float(v) for k, v in (item.split(":") for item in found[5].split())},
            "wrapped": {int(k): int(v) for k, v in (item.split(":") for item in found[6].split())}}


def fit_sizes(items: list) -> dict:
    """{cifra: pt} solo para las que no caben a su cuerpo de diseño: se reducen lo justo (nunca se agrandan)."""
    out = {}
    for item in items:
        key, size, width, room = item.split(":")
        size, width, room = float(size), float(width), float(room)
        if width > room * 0.98 and width > 0:
            out[key] = round(size * room * 0.95 / width, 1)
    return out
