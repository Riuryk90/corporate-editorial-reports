#!/usr/bin/env python3
"""Sistema editorial horizontal (A4 y carta) del informe por preguntas: arquetipos y estilo (**[EXPERIMENTAL]**, CER-MACRO-05).

Recibe el plan de páginas ya decidido (`pageplan`) y solo lo dibuja: cada cifra llega formateada desde `Figures`, que la
registra para la revisión. La composición depende de la forma de los datos y del hueco disponible; la fotografía se usa
solo si comparte concepto con la pregunta, nunca ocupa la mitad de una página interior y no es evidencia.
"""

from __future__ import annotations

import html
import re
import statistics

import charts
import geometry
import identity as identity_mod
import pageplan
import photo_library

PHOTO_LIMIT_PCT = 50.0
SERIF = "'Linux Libertine G','Linux Libertine O','Noto Serif','DejaVu Serif',serif"
SANS = "'Noto Sans','DejaVu Sans',sans-serif"
esc = lambda v: html.escape(str(v), quote=True)
# composición → hueco fotográfico preferido (None: la página vive de sus datos)
SLOT_BY_LAYOUT = {"hero": "wide", "ranking": "side", "dumbbell": "band", "duo": "band", "multiples": "band",
                  "diverging": "side", "conclusions": "side", "matrix": None, "bridge": None, "table": None, "method": None}


def palette(identity) -> dict:
    tokens = dict(identity_mod.DEFAULT_TOKENS, **(identity.tokens if identity is not None else {}))
    custom = identity is not None and tokens["accent"] != identity_mod.DEFAULT_TOKENS["accent"]
    accent = tokens["accent"] if custom else "#a8842c"
    primary = tokens["primary"]
    paper = "#ffffff"
    accent_ink = accent if identity_mod.contrast_ratio(accent, paper) >= 4.5 else identity_mod.mix(accent, "#000000", 0.32)
    focus = accent if identity_mod.contrast_ratio(accent, paper) >= 2.6 else primary
    # Reglas de color, en un solo lugar: `focus` es la entidad propia y `other` las demás; el período anterior se dibuja
    # hueco y el final relleno; las partes de un total usan la gama `parts`, que nunca toma el color de la entidad propia.
    parts = [primary] + [identity_mod.mix(primary, paper, share) for share in (0.45, 0.66, 0.8)] + [tokens["muted"]]
    return {"parts": parts, "paper": paper, "ink": tokens["heading"], "primary": primary, "text": tokens["text"], "muted": tokens["muted"],
            "rule": tokens["rule"], "soft": tokens["rule_soft"], "accent": accent, "accent_ink": accent_ink, "focus": focus,
            "other": identity_mod.mix(primary, paper, 0.55), "wash": identity_mod.mix(accent, paper, 0.88),
            "panel": identity_mod.mix(primary, "#000000", 0.45), "neg": "#9b3d2f", "backdrop": tokens["backdrop"],
            "style": "classic"}           # lenguaje gráfico: classic | editorial | premium (ver charts_pro.py)


def _css(p: dict, fonts: tuple, g: geometry.Geometry) -> str:
    body, serif = fonts
    PAGE_W, PAGE_H, MARGIN = g.page_w, g.page_h, g.margin                     # ver geometry.py
    SIDE_W, WIDE_W, BAND_H, STRIP_W = g.side_w, g.wide_w, g.band_h, g.strip_w
    return f"""
@page{{size:{PAGE_W}mm {PAGE_H}mm;margin:0}}
*{{box-sizing:border-box;margin:0;padding:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
body{{background:{p['backdrop']};font-family:{body};color:{p['text']};font-size:10.5pt;line-height:1.4}}
.page{{width:{PAGE_W}mm;height:{PAGE_H}mm;position:relative;overflow:hidden;background:{p['paper']};margin:0 auto 6mm;break-after:page}}
.page:last-child{{break-after:auto}}
@media print{{body{{background:none}}.page{{margin:0}}}}
h1,h2,h3{{font-family:{serif};color:{p['ink']};font-weight:400;line-height:1.08}}
.serif{{font-family:{serif}}}
svg{{display:block;font-family:{body};overflow:visible}}
svg text.serif{{font-family:{serif}}}
.ph{{position:absolute;overflow:hidden}}
.ph img{{width:100%;height:100%;object-fit:cover;display:block}}
.side-right{{right:0;top:0;width:{SIDE_W}mm;height:{PAGE_H}mm}}
.side-left{{left:0;top:0;width:{SIDE_W}mm;height:{PAGE_H}mm}}
.wide-right{{right:0;top:0;width:{WIDE_W}mm;height:{PAGE_H}mm}}
.band{{left:0;top:0;width:{PAGE_W}mm;height:{BAND_H}mm}}
.strip{{left:0;top:0;width:{STRIP_W}mm;height:{PAGE_H}mm}}
.content{{position:absolute;display:flex;flex-direction:column;left:{MARGIN}mm;right:{MARGIN}mm;top:9mm;bottom:6mm}}
.has-side-right .content{{right:{SIDE_W + 11}mm}}
.has-side-left .content{{left:{SIDE_W + 11}mm}}
.has-wide-right .content{{right:{WIDE_W + 11}mm}}
.has-band .content{{top:{BAND_H + 5}mm}}
.run{{display:flex;justify-content:space-between;gap:6mm;font-size:8.2pt;color:{p['muted']};border-bottom:.5pt solid {p['soft']};padding-bottom:1.8mm}}
.run b{{color:{p['accent_ink']};letter-spacing:.1em;text-transform:uppercase;white-space:nowrap}}
.run .side{{white-space:nowrap}}
.run .draft{{font-style:normal;letter-spacing:.06em;text-transform:uppercase;color:{p['muted']};border-right:.5pt solid {p['rule']};padding-right:3mm;margin-right:3mm}}
.foot{{margin-top:auto;display:flex;justify-content:space-between;gap:6mm;font-size:8.2pt;color:{p['muted']};padding-top:1.6mm;border-top:.5pt solid {p['soft']}}}
.foot span:last-child{{white-space:nowrap}}
.titles{{padding-top:5mm}}
.has-band .titles{{padding-top:2.5mm}}
.kicker{{font-size:8.5pt;letter-spacing:.12em;text-transform:uppercase;color:{p['accent_ink']};font-weight:700}}
.question{{font-family:{serif};font-style:italic;font-size:13.5pt;color:{p['muted']};padding-top:1.6mm;line-height:1.25}}
.headline{{font-size:27pt;padding-top:2mm;letter-spacing:-.005em}}
.answer{{font-size:10.5pt;color:{p['text']};padding-top:2.6mm;max-width:200mm}}
.detail{{font-size:9pt;color:{p['muted']};padding-top:1.4mm}}
.has-band .headline{{font-size:22pt}}
.has-band .question{{font-size:11.5pt;padding-top:.8mm}}
.has-band .answer{{padding-top:1.4mm;font-size:9.5pt}}
.body{{flex:1;min-height:0;display:flex;gap:11mm;padding:5mm 0 3mm}}
.body.stack{{flex-direction:column;gap:4mm}}
.has-band .body{{padding:3mm 0 2mm;gap:8mm}}
.aside{{width:84mm;flex:none;display:flex;flex-direction:column;gap:4mm}}
.exhibit{{flex:1;min-width:0;min-height:0;display:flex;flex-direction:column;justify-content:center;gap:4mm}}
.stats{{display:flex;flex-direction:column;gap:4mm}}
.stack>.stats{{flex-direction:row;gap:7mm;align-items:flex-end;border-bottom:.5pt solid {p['soft']};padding-bottom:3mm}}
.stat .v{{display:block;font-family:{serif};font-size:20pt;line-height:1.05;color:{p['ink']};white-space:nowrap}}
.stat .l{{display:block;font-size:8.5pt;color:{p['muted']};padding-top:.8mm}}
.stat.big .v{{font-size:50pt;color:{p['ink']};letter-spacing:-.015em}}
.stack>.stats .stat .v{{font-size:17pt}}
.stack>.stats .stat.big .v{{font-size:32pt}}
.has-band .stat.big .v{{font-size:38pt}}
.has-band .stat .v{{font-size:17pt}}
.has-band .stats{{gap:2.6mm}}
.aside .stat+.stat{{border-top:.5pt solid {p['soft']};padding-top:3mm}}
.has-band .aside .stat+.stat{{padding-top:2mm}}
.giant{{font-family:{serif};font-size:96pt;line-height:.95;color:{p['ink']};letter-spacing:-.025em;white-space:nowrap}}
.giant small{{font-size:34pt;color:{p['accent_ink']};padding-left:2mm;letter-spacing:0}}
.giantlabel{{font-size:11pt;color:{p['muted']};padding-top:2mm;border-top:1.2pt solid {p['accent']};margin-top:3mm;display:inline-block}}
.chips{{display:flex;gap:8mm;padding-top:3mm}}
.duo{{flex:1;min-height:0;display:flex;gap:9mm}}
.duo>div{{flex:1;min-width:0;display:flex;flex-direction:column;gap:2.5mm}}
.duo h3,.cell h3{{font-size:13pt}}
.duohead{{display:flex;align-items:baseline;gap:4mm;border-bottom:1.2pt solid {p['primary']};padding-bottom:1.6mm}}
.duohead .v{{margin-left:auto;font-family:{serif};font-size:24pt;line-height:1;color:{p['ink']};white-space:nowrap}}
.duohead .d{{font-size:9pt;color:{p['muted']};white-space:nowrap}}
.grid{{flex:1;min-height:0;display:grid;gap:5mm 9mm;grid-auto-rows:1fr}}
.cell{{display:flex;flex-direction:column;min-height:0;border-top:1.2pt solid {p['primary']};padding-top:2mm;gap:1mm}}
.cell .v{{font-family:{serif};font-size:28pt;line-height:1.05;color:{p['ink']};white-space:nowrap}}
.cell .d{{font-size:9pt;color:{p['muted']}}}
table{{border-collapse:collapse;width:100%}}
th,td{{text-align:left;vertical-align:middle}}
.fin th,.fin td{{padding:2.5mm 2.5mm;border-bottom:.5pt solid {p['soft']}}}
.fin thead th{{font-size:8.5pt;font-weight:700;color:{p['muted']};border-bottom:1pt solid {p['ink']};vertical-align:bottom;padding-bottom:1.8mm}}
.fin tbody th{{font-weight:400;font-size:10.5pt}}
.fin td{{font-size:11.5pt;text-align:right;white-space:nowrap}}
.fin thead th.num{{text-align:right}}
.fin tr.focus{{background:{p['wash']}}}
.fin tr.focus th,.fin tr.total th,.fin tr.total td{{font-weight:700}}
.fin tr.part th{{padding-left:8mm}}
.fin td.lead{{font-weight:700;color:{p['ink']}}}
.fin td.lead::before{{content:"●";font-size:8.2pt;padding-right:1.6mm;vertical-align:1pt}}
.fin td.gap{{color:{p['muted']};font-size:8.2pt}}
.fin{{table-layout:fixed}}
.fin thead th:first-child{{width:24%}}
.stack>.exhibit{{justify-content:flex-start}}
.fin.roomy th,.fin.roomy td{{padding:4.8mm 2.5mm}}
.fin.roomy td{{font-size:14pt}}
.fin.roomy tbody th{{font-size:12pt}}
.fin.roomy.cols td{{font-size:12pt}}
.roomy+.legend+div .places .stat .v{{font-size:30pt}}
.toc.roomy td{{padding:3mm 3mm 3mm 0}}
.toc.roomy .n{{font-size:25pt;width:14mm}}
.toc.roomy .q{{font-size:9pt}}
.toc.roomy .h{{font-size:15pt;padding-top:1mm}}
.toc.roomy .a{{font-size:10pt}}
.motif{{position:absolute;left:0;top:0;width:{PAGE_W}mm;height:{PAGE_H}mm}}
.dense .fin th,.dense .fin td{{padding:1.1mm 1.6mm}}
.dense .fin td{{font-size:9.5pt}}
.dense .fin tbody th{{font-size:9pt}}
.dense .headline{{font-size:21pt}}
.places{{display:flex;flex-wrap:wrap;gap:3mm 9mm;padding-top:4mm}}
.places .stat .v{{font-size:22pt}}
.legend{{font-size:8.5pt;color:{p['muted']}}}
.group{{font-size:8.5pt;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:{p['muted']};padding-bottom:1mm}}
.concl{{list-style:none;display:flex;flex-direction:column;gap:5mm;padding-top:7mm}}
.concl li{{display:flex;gap:6mm;border-top:.5pt solid {p['rule']};padding-top:3.5mm}}
.concl .n{{font-family:{serif};font-size:30pt;line-height:1;color:{p['accent_ink']};width:10mm;flex:none}}
.concl h3{{font-size:16pt}}
.concl p{{font-size:9.5pt;color:{p['muted']};padding-top:1mm}}
.counts{{display:flex;gap:14mm;padding:7mm 0 6mm}}
.counts .stat .v{{font-size:34pt}}
.cols2{{display:flex;gap:12mm}}
.cols2>div{{flex:1}}
.cols2 ul{{list-style:none;font-size:9.5pt}}
.cols2 li{{border-top:.5pt solid {p['soft']};padding:1.8mm 0}}
.cover .panel-text{{position:absolute;left:0;right:0;bottom:0;padding:34mm {MARGIN + 4}mm 11mm;color:#fff;background:linear-gradient(to top,rgba(7,17,31,.96) 0%,rgba(7,17,31,.9) 58%,rgba(7,17,31,0) 100%)}}
.cover .years{{font-family:{serif};font-size:52pt;line-height:1;color:{identity_mod.mix(p['accent'], '#ffffff', 0.45)}}}
.cover h1{{color:#fff;font-size:38pt;padding-top:2mm;max-width:215mm}}
.cover .meta{{display:flex;gap:14mm;padding-top:6mm;margin-top:6mm;border-top:.5pt solid rgba(255,255,255,.45);font-size:10pt}}
.cover .meta span{{display:block;font-size:8.2pt;letter-spacing:.1em;text-transform:uppercase;color:#b9c6d6}}
.brand{{position:absolute;left:{MARGIN + 4}mm;top:0;background:#fff;padding:7mm 5mm 4mm}}
.brand img{{display:block}}
.wordmark{{font-family:{serif};font-size:17pt;color:{p['ink']}}}
.tag{{position:absolute;right:{MARGIN}mm;top:{MARGIN - 4}mm;font-size:8.2pt;letter-spacing:.14em;text-transform:uppercase;color:#fff;background:rgba(7,17,31,.78);padding:1.6mm 3mm}}
.plainbg{{position:absolute;inset:0;background:{p['panel']}}}
.full{{inset:0}}
.index .content{{left:{STRIP_W + 11}mm}}
.index.nophoto .content{{left:{MARGIN}mm}}
.index h2{{font-size:28pt;padding:4mm 0 2mm}}
.toc td{{border-top:.5pt solid {p['soft']};padding:1.2mm 3mm 1.2mm 0;vertical-align:top}}
.toc .n{{font-family:{serif};font-size:18pt;line-height:1;color:{p['accent_ink']};width:11mm;padding-top:1.8mm}}
.toc .q{{display:block;font-size:8.2pt;color:{p['muted']};line-height:1.25}}
.toc .h{{display:block;font-family:{serif};font-size:11.5pt;line-height:1.12;color:{p['ink']};padding-top:.5mm}}
.toc .a{{font-size:8.2pt;line-height:1.3;width:44%;padding-top:1.6mm}}
.toc .pg{{font-size:9pt;color:{p['muted']};text-align:right;padding-right:0;width:10mm;padding-top:2.2mm}}
.back .panel-text{{position:absolute;left:0;top:0;bottom:0;width:138mm;background:#07111f;color:#fff;padding:16mm 14mm;display:flex;flex-direction:column;gap:6mm}}
.back h2{{color:#fff;font-size:24pt}}
.back ul{{list-style:none;font-size:10.5pt;line-height:1.4}}
.back li{{border-top:.5pt solid rgba(255,255,255,.28);padding:2.2mm 0}}
.back .logo{{align-self:flex-start;background:#fff;padding:3mm 4mm}}
.back .logo img{{display:block}}
.back .wordmark{{color:#fff}}
"""


def _logo_img(identity) -> str:
    logo = identity.logo
    return (f'<img src="{logo["data_uri"]}" alt="{esc(logo.get("alt") or "Logotipo")}" '
            f'style="width:{logo["display_mm"][0]}mm;height:{logo["display_mm"][1]}mm">')


# (redacción vigente, redacción anterior): para comprobar informes generados antes sin volver a escribir la anterior en los nuevos
REWORDED = (("● encabeza el indicador (mejor valor declarado)</p>",
             "● encabeza el indicador (mejor valor declarado; si no se declara, el más alto)</p>"),)


def previous_wording(html: str) -> str:
    for current, before in REWORDED:
        html = html.replace(current, before)
    return html


def cover_kicker(title: str, competitive: bool, sector: str | None) -> str:
    """Rótulo de portada: dice lo que el título no dice. Una palabra que ya está en él no se repite."""
    said = set(re.findall(r"\w+", title.casefold()))
    kind = ("Benchmark comercial" if sector == "banca" or "benchmark" in said else "Informe comparativo") \
        if competitive else "Revisión comparativa"
    kind = "" if set(kind.casefold().split()) <= said else " ".join(w for w in kind.split() if w.casefold() not in said)
    return " · ".join(x for x in (kind, "Sector bancario" if sector == "banca" else "") if x)


def lead_legend(table: dict, names: list) -> str:
    """Qué significa la marca «●»: nunca «el más alto» como si fuera «el mejor»."""
    declared = [bool(pageplan.polarity_of(table[n])) for n in names if len(table[n]) > 1]
    if all(declared):
        return "● encabeza el indicador (mejor valor declarado)"
    return ("● mejor valor declarado; donde los datos no declaran qué es mejor no se marca ninguno" if any(declared)
            else "Los datos no declaran qué es mejor: no se marca ninguna cifra.")


def _stat(value: str, label: str, big: bool = False, row: bool = False) -> str:
    size = ""
    if big and (row or len(value) > 7):   # la cifra protagonista se ajusta a su columna o fila; nunca se parte ni se recorta
        points = 44 if len(value) <= 9 else 37 if len(value) <= 11 else 31 if len(value) <= 14 else 25
        size = f' style="font-size:{round(points * 0.72) if row else points}pt"'
    return (f'<div class="stat{" big" if big else ""}"><span class="v"{size}>{esc(value)}</span>'
            f'<span class="l">{esc(label)}</span></div>')


def _lines(text: str, width: float, pt: float) -> int:
    return len(charts.wrap(text, width, pt, 9)) if text else 0


class Renderer:
    def __init__(self, brief, intake, meta, pages, identity, photos, fig, table, gaps, levels):
        self.brief, self.intake, self.meta, self.pages = brief, intake, meta, pages
        self.draft_label = "Borrador de planificación · no aprobable"     # la ruta redactada lo sustituye
        self.identity, self.photos, self.fig, self.table = identity, photos, fig, table
        self.gaps, self.levels = gaps, levels
        self.p = palette(identity)
        self.p["style"] = brief.get("chart_style") or "classic"
        self.g = geometry.from_brief(brief)
        heading = SERIF
        if identity is not None and identity.fonts.get("heading", {}).get("status") == "available":
            heading = identity.font_stack("heading")
        body = identity.font_stack("body") if identity is not None else SANS
        self.fonts = (body, heading)
        self.old, self.new = (p[2] for p in intake["periods"])
        series = intake.get("series_periods")                          # tres períodos o más: la portada abarca la serie
        self.span = (series[0][2], series[-1][2]) if series else (self.old, self.new)
        self.focus = pageplan.focus_of(intake)
        self.avoid = bool(brief["avoid_imagery"])
        self.used, self.placements, self.needed, self.cache = set(), [], [], {}
        self.ppi = photo_library.TARGET_PPI     # la dirección artística puede pedir más para impresión
        self.column_before = False

    # ---- fotografía ----------------------------------------------------------------------------------
    def place(self, concepts, where, slot, exception=None, wanted=None):
        photo = None
        if wanted:
            photo = next((x for x in self.photos if x["id"] == wanted and x["id"] not in self.used), None)
            if photo:
                self.used.add(photo["id"])
        photo = photo or photo_library.pick(self.photos, concepts, self.used, self.avoid, slot)
        if photo is None:
            self.needed.append({"page": where, "concepts": list(concepts)})
            return None
        width, height = photo_library.slot_size(slot)
        pct = 100.0 if exception else round(100 * width * height / (self.g.page_w * self.g.page_h), 1)
        self.placements.append({"page": where, "photo": photo["id"], "slot": slot, "surface_pct": pct,
                                "distribution": photo["distribution"], "license": photo["license"],
                                "category": photo["category"], **({"exception": exception} if exception else {})})
        return photo

    def figure(self, photo, cls, slot):
        return (f'<figure class="ph {cls}" data-photo="{esc(photo["id"])}">'
                f'<img src="{photo_library.data_uri(photo, slot, self.cache, self.ppi)}" alt=""></figure>')

    # ---- piezas comunes ------------------------------------------------------------------------------
    def run(self, topic):
        draft = f'<i class="draft">{esc(self.draft_label)}</i>' if self.draft_label else ""
        return (f'<div class="run"><span>{esc(self.meta["organization"])} · {esc(self.meta["title"])}</span>'
                f'<span class="side">{draft}<b>{esc(topic)}</b></span></div>')

    def foot(self, page, total, source):
        return f'<div class="foot"><span>{esc(source)}</span><span>{page} / {total}</span></div>'

    def change_text(self, indicator, row, pct=True):
        if row["delta"] == 0:
            return "sin cambio"
        text = self.fig.delta(row["delta"], indicator, row["new"]["unit"])
        if pct and row["pct"] is not None:
            text += f" ({self.fig.pct(row['pct'])})"
        return text

    def good_of(self, indicator, row):
        """True/False según «mejor» declarado; None si los datos no dicen qué es mejor o no hay cambio."""
        word = pageplan.verdict(row, pageplan.polarity_of(self.table[indicator]))
        return True if word == "mejora" else False if word == "retroceso" else None

    def median_ref(self, indicator):
        """Mediana de las entidades mostradas (solo premium, con cuatro o más): referencia declarada, no una meta."""
        rows = list(self.table[indicator].values())[:pageplan.MAX_ENTITIES]
        if self.p["style"] != "premium" or len(rows) < 4:
            return None
        value = statistics.median(r["new"]["value"] for r in rows)
        return {"value": float(value), "label": "Mediana",
                "text": self.fig.amount(value, indicator, rows[0]["new"]["unit"])}

    def change_pill(self, indicator, row):
        """Cambio de la columna final (variantes nuevas); None en la clásica."""
        if self.p["style"] == "classic" or not row["delta"]:
            return None
        return {"text": self.change_text(indicator, row), "good": self.good_of(indicator, row)}

    def tag_largest(self, rows: list) -> list:
        """Premium: marca la mayor variación absoluta entre las entidades mostradas (tres o más y sin empate)."""
        moves = sorted((abs(r["value"] - r["old"]), r["label"]) for r in rows if r.get("old") is not None)
        if self.p["style"] != "premium" or len(moves) < 3 or not moves[-1][0] or moves[-1][0] == moves[-2][0]:
            return rows
        for r in rows:
            if r["label"] == moves[-1][1]:
                r["tag"] = "Mayor alza" if r["value"] > r["old"] else "Mayor baja"
        return rows

    def who(self, indicator):
        rows = self.table[indicator]
        return self.focus if self.focus in rows else next(iter(rows))

    def focus_stats(self, indicator, big=True, in_row=False) -> list:
        """Cifra protagonista, cambio, posición y brecha de la entidad propia (o de quien encabeza)."""
        rows = self.table[indicator]
        polarity = pageplan.polarity_of(rows)
        who = self.focus if self.focus in rows else pageplan.ranking(rows, polarity)[0][0]
        row = rows[who]
        lead = f"{indicator} · {self.new}" if who == self.focus else f"{indicator} · {who}, {self.new}"
        if who != self.focus and not polarity and len(rows) > 1:
            lead += " (la cifra más alta)"
        stats = [_stat(self.fig.value(row["new"]), lead, big, in_row),
                 _stat(self.change_text(indicator, row, False), f"Cambio frente a {self.old}")]
        if len(rows) > 1 and who == self.focus:
            place, among = pageplan.position(rows, who, polarity)
            rule = "de mejor a peor" if polarity else "de mayor a menor"
            stats.append(_stat(f"{pageplan.ORDINAL(place)} de {among}", f"Posición en {self.new}, {rule}"))
        gap = self.gaps.get(indicator)
        if gap:
            stats.append(_stat(self.fig.delta(gap["value"], indicator, row["new"]["unit"]),
                               f"Diferencia con {gap['other']}"))
        return stats

    def chart_rows(self, indicator):
        rows = self.table[indicator]
        out = []
        for name, row in pageplan.ranking(rows, pageplan.polarity_of(rows))[:pageplan.MAX_ENTITIES]:
            out.append({"label": name, "value": float(row["new"]["value"]), "old": float(row["old"]["value"]),
                        "text": self.fig.value(row["new"]), "old_text": self.fig.value(row["old"]),
                        "change": self.change_text(indicator, row, False), "focus": name == self.focus,
                        "good": self.good_of(indicator, row)})
        return self.tag_largest(out)

    def rank_chart(self, indicator, width, height, form):
        rows = self.chart_rows(indicator)
        if form == "dumbbell":
            return charts.dumbbell(rows, width, height, self.p, (self.old, self.new, "Cambio"), indicator)
        return charts.ranked(rows, width, height, self.p, (self.old, self.new, "Cambio"), indicator,
                             ref=self.median_ref(indicator))

    # ---- composiciones -------------------------------------------------------------------------------
    def body_rank(self, page, width, height, stacked, slot):
        name = page["indicators"][0]
        # ritmo: tras una página con cifras en columna, la siguiente sin fotografía las coloca en fila
        stacked = stacked or (slot is None and self.column_before)
        self.column_before = not stacked
        stats = self.focus_stats(name, in_row=stacked)
        chart_w = width if stacked else width - 95
        chart_h = height - (27 if stacked else 2)
        chart = self.rank_chart(name, chart_w, chart_h, page["layout"])
        side = f'<div class="stats">{"".join(stats)}</div>'
        if stacked:
            return f'<div class="body stack">{side}<div class="exhibit">{chart}</div></div>'
        return f'<div class="body"><div class="aside">{side}</div><div class="exhibit">{chart}</div></div>'

    def body_duo(self, page, width, height, stacked, slot):
        cols = []
        column = (width - 9) / 2
        stacked_rows = any(charts.stacks(self.chart_rows(n), column) for n in page["indicators"][:2]
                           if self.table[n][self.who(n)]["new"]["unit"] == "%")
        ranked_names = [n for n in page["indicators"][:2] if self.table[n][self.who(n)]["new"]["unit"] != "%"]
        peers = ()
        if len(ranked_names) > 1 and len({self.table[n][self.who(n)]["new"]["unit"] for n in ranked_names}) == 1 \
                and charts.common_scale([self.chart_rows(n) for n in ranked_names]):
            peers = [self.chart_rows(n) for n in ranked_names]
        for name in page["indicators"][:2]:
            row = self.table[name][self.who(name)]
            head = (f'<div class="duohead"><h3>{esc(name)}</h3><span class="v">{esc(self.fig.value(row["new"]))}</span>'
                    f'<span class="d">{esc(self.change_text(name, row, False))}</span></div>')
            form = "dumbbell" if row["new"]["unit"] == "%" else "ranking"
            rows = self.chart_rows(name)
            if form == "dumbbell":
                chart = charts.dumbbell(rows, column, height - 19, self.p, (self.old, self.new, "Cambio"), name,
                                        stacked=stacked_rows)
            else:
                chart = charts.ranked(rows, column, height - 19, self.p, (self.old, self.new, "Cambio"), name,
                                      peers=peers, ref=self.median_ref(name))
            cols.append(f"<div>{head}{chart}</div>")
        return f'<div class="body"><div class="duo">{"".join(cols)}</div></div>'

    def body_hero(self, page, width, height, stacked, slot):
        name = page["indicators"][0]
        row = self.table[name][self.who(name)]
        text = self.fig.value(row["new"])
        number, unit = (re.split(r"[ \u202f\u00a0]", text, maxsplit=1) + [""])[:2]
        size = 96 if len(number) <= 6 else 72 if len(number) <= 9 else 52
        polarity = pageplan.polarity_of(self.table[name])
        word = pageplan.verdict(row, polarity)
        chips = [_stat(self.fig.value(row["old"]), f"En {self.old}"),
                 _stat(self.change_text(name, row, False), "Cambio" + (f" · {word}" if word else ""))]
        if row["pct"] is not None:
            chips.append(_stat(self.fig.pct(row["pct"]), "Variación relativa"))
        giant = (f'<div><p class="giant" style="font-size:{size}pt">{esc(number)}<small>{esc(unit)}</small></p>'
                 f'<p class="giantlabel">{esc(name)} · {esc(self.new)}</p><div class="chips">{"".join(chips)}</div></div>')
        points = [{"period": self.old, "value": float(row["old"]["value"]), "text": self.fig.value(row["old"])},
                  {"period": self.new, "value": float(row["new"]["value"]), "text": text}]
        narrow = width < 200
        chart = charts.columns(points, width if narrow else width * 0.42,
                               min(74.0, max(34.0, height - 58)) if narrow else height - 4, self.p, name,
                               change=self.change_pill(name, row))
        kind = "body stack" if narrow else "body"
        return f'<div class="{kind}">{giant}<div class="exhibit">{chart}</div></div>'

    def body_multiples(self, page, width, height, stacked, slot):
        names = page["indicators"][:pageplan.MAX_PANELS]
        columns = 2 if len(names) in (2, 4) else 3
        rows = (len(names) + columns - 1) // columns
        cell_w = (width - 9 * (columns - 1)) / columns
        chart_h = max(20.0, (height - 5 * (rows - 1)) / rows - 27)
        cells = []
        for name in names:
            row = self.table[name][self.who(name)]
            points = [{"period": self.old, "value": float(row["old"]["value"]), "text": self.fig.value(row["old"])},
                      {"period": self.new, "value": float(row["new"]["value"]), "text": self.fig.value(row["new"])}]
            word = pageplan.verdict(row, pageplan.polarity_of(self.table[name]))
            cells.append(f'<div class="cell"><h3>{esc(name)}</h3><p class="v">{esc(self.fig.value(row["new"]))}</p>'
                         f'<p class="d">Cambio: {esc(self.change_text(name, row))}{" · " + word if word else ""}</p>'
                         f'{charts.columns(points, cell_w, chart_h, self.p, name, 11)}</div>')
        return (f'<div class="body"><div class="grid" style="grid-template-columns:repeat({columns},1fr)">'
                f'{"".join(cells)}</div></div>')

    def body_matrix(self, page, width, height, stacked, slot):
        names = page["indicators"][:pageplan.MAX_OVERVIEW_COLS]
        entities = [e for e in self.intake["entities"] if any(e in self.table[n] for n in names)][:pageplan.MAX_ENTITIES]
        leaders = {n: pageplan.leader_of(self.table[n], pageplan.polarity_of(self.table[n])) for n in names
                   if len(self.table[n]) > 1}
        head = "".join(f'<th class="num">{esc(n)}</th>' for n in names)
        body = []
        for entity in entities:
            cells = []
            for n in names:
                row = self.table[n].get(entity)
                if row is None:
                    cells.append('<td class="gap">sin dato</td>')
                    continue
                lead = ' class="lead"' if leaders.get(n) == entity else ""
                cells.append(f"<td{lead}>{esc(self.fig.value(row['new']))}</td>")
            cls = ' class="focus"' if entity == self.intake["focus"] else ""
            body.append(f'<tr{cls}><th scope="row">{esc(entity)}</th>{"".join(cells)}</tr>')
        places = []
        if self.intake["focus"]:
            for n in names:
                rows = self.table[n]
                if self.intake["focus"] in rows and len(rows) > 1:
                    place, among = pageplan.position(rows, self.intake["focus"], pageplan.polarity_of(rows))
                    places.append(_stat(f"{pageplan.ORDINAL(place)} de {among}",
                                        n if pageplan.polarity_of(rows) else f"{n} (de mayor a menor)"))
        strip = (f'<div><p class="group">Posición de {esc(self.intake["focus"])} en {esc(self.new)}</p>'
                 f'<div class="places">{"".join(places)}</div></div>') if places and len(entities) <= 8 else ""
        return (f'<div class="body stack"><div class="exhibit" style="justify-content:flex-start">'
                f'<table class="fin{" roomy" if len(entities) <= 4 else ""}{" cols" if len(names) > 4 else ""}"><thead><tr><th>Entidad · {esc(self.new)}</th>{head}</tr></thead>'
                f'<tbody>{"".join(body)}</tbody></table><p class="legend">{lead_legend(self.table, names)}</p>{strip}</div></div>')

    def body_diverging(self, page, width, height, stacked, slot):
        blocks = []
        groups = pageplan.change_groups(page, self.intake, self.table)
        count = sum(len(items) for _t, items, _k in groups)
        step = min(12.0, (height - 9 * len(groups)) / max(1, count))
        for title, items, key in groups:
            rows = [{"label": n, "value": float(r[key]), "good": self.good_of(n, r),
                     "text": self.fig.pct(r["pct"]) if key == "pct" else self.fig.delta(r["delta"], n, "%")}
                    for n, r in items]
            blocks.append(f'<div><p class="group">{esc(title)}</p>'
                          f'{charts.diverging(rows, width, step * len(rows), self.p, title, highlight=-1)}</div>')
        return f'<div class="body stack"><div class="exhibit">{"".join(blocks)}</div></div>'

    def body_bridge(self, page, width, height, stacked, slot):
        total, *parts = page["indicators"]
        rows = self.table[total][self.focus]
        unit = rows["new"]["unit"]
        start = {"label": f"{total} {self.old}", "value": float(rows["old"]["value"]), "text": self.fig.value(rows["old"])}
        end = {"label": f"{total} {self.new}", "value": float(rows["new"]["value"]), "text": self.fig.value(rows["new"])}
        steps = [{"label": n, "value": float(self.table[n][self.focus]["delta"]),
                  "good": self.good_of(n, self.table[n][self.focus]),
                  "text": self.fig.delta(self.table[n][self.focus]["delta"], n, unit)} for n in parts]
        stats = [_stat(self.fig.value(rows["new"]), f"{total} · {self.new}", True),
                 _stat(self.change_text(total, rows), f"Cambio frente a {self.old}")]
        peak = max(abs(s["value"]) for s in steps)
        if peak >= 0.15 * max(abs(start["value"]), abs(end["value"])):
            chart = charts.bridge(start, steps, end, width - 95, min(130.0, height - 2), self.p, total)
        else:   # cambios pequeños frente al total: se muestran a escala propia, desde cero, sin cortar ningún eje
            moves = sorted(steps, key=lambda s: -abs(s["value"]))
            stats.insert(1, _stat(self.fig.value(rows["old"]), f"{total} · {self.old}"))
            chart = (f'<div><p class="group">Aporte de cada parte al cambio del total</p>'
                     f'{charts.diverging(moves, width - 95, min(118.0, height - 8, 36.0 * len(moves)), self.p, total, highlight=-1)}</div>')
        return f'<div class="body"><div class="aside"><div class="stats">{"".join(stats)}</div></div><div class="exhibit">{chart}</div></div>'

    def body_table(self, page, width, height, stacked, slot):
        names = list(page["indicators"])
        total, parts = None, []      # jerarquía solo cuando la composición está declarada y cuadra
        for found in pageplan.verified_totals(self.intake, self.table):
            if {found["total"], *found["parts"]} <= set(names):
                total, parts = found["total"], found["parts"]
                names = [total, *parts] + [n for n in names if n != total and n not in parts]
                break
        rows = []
        for name in names:
            row = self.table[name][self.who(name)]
            cls = "total" if name == total else "part" if name in parts else ""
            rows.append(f'<tr class="{cls}"><th scope="row">{esc(name)}</th><td>{esc(self.fig.value(row["old"]))}</td>'
                        f'<td>{esc(self.fig.value(row["new"]))}</td><td>{esc(self.change_text(name, row, False))}</td>'
                        f'<td>{esc(self.fig.pct(row["pct"])) if row["pct"] is not None else "—"}</td></tr>')
        roomy = " roomy" if len(names) <= 6 and stacked is False and height > 80 else ""
        return (f'<div class="body"><div class="exhibit" style="justify-content:flex-start"><table class="fin{roomy}"><thead><tr>'
                f'<th>Indicador</th><th class="num">{esc(self.old)}</th><th class="num">{esc(self.new)}</th>'
                f'<th class="num">Cambio</th><th class="num">Variación</th></tr></thead><tbody>{"".join(rows)}</tbody>'
                f'</table></div></div>')

    def body_conclusions(self, page, width, height, stacked, slot):
        others = [p for p in self.pages if p["kind"] not in ("conclusions", "method")][:3]
        items = "".join(f'<li><span class="n">{i}</span><div><h3>{esc(p["headline"])}</h3><p>{esc(p["answer"])}</p></div></li>'
                        for i, p in enumerate(others, 1))
        return f'<div class="body stack"><ul class="concl">{items}</ul></div>'

    def body_method(self, page, width, height, stacked, slot):
        rows = [r for by in self.table.values() for r in by.values()]
        conflicts = sum(f["code"] == "DATA-CONFLICT" for f in self.intake["findings"])
        missing = sum(f["code"] in ("DATA-INCOMPLETE", "TXT-VALUE-MISSING") for f in self.intake["findings"])
        counts = "".join(_stat(self.fig._keep(str(value)), label) for value, label in (
            (2 * len(rows), "cifras declaradas comparadas"), (sum(len(r["trace"]) for r in rows), "cambios recalculados"),
            (conflicts, "cifras contradictorias (no usadas)"), (missing, "avisos de datos faltantes")))
        steps = ("Se validan los archivos y ninguna línea se descarta en silencio.",
                 "Cambio = período final − período inicial; variación relativa = cambio dividido por el valor inicial.",
                 "Las posiciones ordenan los valores declarados; «mejor» solo si los datos lo declaran.",
                 "Se comprobó la aritmética, no la veracidad de las cifras.")
        sources = [s["title"] or s["file"] for s in self.intake["sources"]]
        return (f'<div class="body stack"><div class="counts">{counts}</div><div class="cols2"><div><p class="group">Método</p><ul>'
                f'{"".join(f"<li>{esc(s)}</li>" for s in steps)}</ul></div><div><p class="group">Fuentes declaradas</p><ul>'
                f'{"".join(f"<li>{esc(s)}</li>" for s in sources)}</ul></div></div></div>')

    # ---- páginas -------------------------------------------------------------------------------------
    def slot_for(self, page, previous):
        slot = SLOT_BY_LAYOUT.get(page["layout"])
        rows = max((len(self.table[n]) for n in page["indicators"][:2] if n in self.table), default=0)
        if slot and page["layout"] in ("ranking", "dumbbell", "duo") and rows > 7:
            return None
        if page["layout"] == "duo" and rows > 4:   # dos gráficos bajo una fotografía quedan apretados
            return None
        if slot == "band" and previous == "band":
            return "side" if page["layout"] == "dumbbell" else None
        return slot

    def room(self, page, detail, width, band):
        """Alto disponible para el cuerpo (mm), según las líneas previsibles del bloque de título."""
        head, answer = (22, 9.5) if band else (27, 10.5)
        titles = ((2.5 if band else 5) + 4.6 + _lines(page["question"], width, 12) * 6 + 1.6
                  + _lines(page["headline"], width, head) * head * 0.39 + (1.4 if band else 2.6)
                  + _lines(page["answer"], min(width, 200), answer) * answer * 0.5
                  + (1.4 + _lines(detail, width, 9) * 4.6 if detail else 0))
        top = self.g.band_h + 5 if band else 9
        return max(48.0, self.g.page_h - top - 6 - 7 - titles - 8 - (5 if band else 8))

    def question_page(self, page, index, total, previous, side):
        level = self.levels.get(page["number"], 0)
        slot = None if level else self.slot_for(page, previous)
        photo = self.place(page["concepts"], page["number"], slot, wanted=page.get("photo_id")) if slot else None
        slot = slot if photo else None
        figure, layout_class = "", ""
        g = self.g
        width = g.page_w - 2 * g.margin
        if slot == "band":
            figure, layout_class = self.figure(photo, "band", "band"), " has-band"
        elif slot == "wide":
            figure, layout_class, width = self.figure(photo, "wide-right", "wide"), " has-wide-right", g.page_w - g.wide_w - 11 - g.margin
        elif slot == "side":
            where = "right" if side % 2 == 0 else "left"
            figure, layout_class = self.figure(photo, f"side-{where}", "side"), f" has-side-{where}"
            width = g.page_w - g.side_w - 11 - g.margin
        stacked = slot in ("side", "wide")
        layout = page["layout"]
        detail = page["detail"] if layout in ("matrix", "diverging", "bridge", "hero", "conclusions", "duo") else ""
        height = self.room(page, detail, width, band=slot == "band")
        builder = {"ranking": self.body_rank, "dumbbell": self.body_rank, "duo": self.body_duo, "hero": self.body_hero,
                   "multiples": self.body_multiples, "matrix": self.body_matrix, "diverging": self.body_diverging,
                   "bridge": self.body_bridge, "table": self.body_table, "conclusions": self.body_conclusions,
                   "method": self.body_method}[layout]
        body = builder(page, width, height, stacked, slot)
        shown = pageplan.shown_in(page, self.intake, self.table)
        names = sorted({self.table[n][e][s]["source"] for n, e in shown for s in ("old", "new")}) or \
            [s["id"] for s in self.intake["sources"]]
        titles = [next(s["title"] or s["file"] for s in self.intake["sources"] if s["id"] == sid) for sid in names]
        traces = sorted(t for n, e in shown for t in self.table[n][e]["trace"])
        traces += sorted(g["derivation"] for n, g in self.gaps.items() if n in page["indicators"])
        source = f'Fuente: {"; ".join(titles)}. Cifras declaradas, no verificadas.'
        page.update(traces=traces or [t for by in self.table.values() for r in by.values() for t in r["trace"]][:1],
                    sources=names, photo=photo["id"] if photo else None, slot=slot)
        titles_html = (f'<div class="titles"><p class="kicker">Pregunta {index} de {len(self.pages)}</p>'
                       f'<p class="question">{esc(page["question"])}</p><h2 class="headline">{esc(page["headline"])}</h2>'
                       f'<p class="answer" data-answer="{index}">{esc(page["answer"])}</p></div>')
        if detail:
            titles_html = titles_html[:-6] + f'<p class="detail">{esc(detail)}</p></div>'
        return (f'<section class="page{layout_class}{" dense" if level >= 2 else ""}" data-kind="question" '
                f'data-question="{index}" data-layout="{layout}" data-traces="{esc(" ".join(page["traces"]))}">{figure}'
                f'<div class="content">{self.run(page["topic"])}{titles_html}{body}{self.foot(page["number"], total, source)}'
                f'</div></section>'), slot

    def motif(self, x, y):
        """Fondo abstracto con el color de la identidad (horizonte y arcos): no representa datos."""
        arcs = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{self.p["focus"]}" stroke-width="{w}" '
                       f'opacity="{o}"/>' for r, w, o in ((17, 9, 1), (34, .9, .8), (48, .6, .55), (64, .5, .4), (82, .4, .25),
                                                          (102, .4, .16)))
        lines = "".join(f'<line x1="0" y1="{y + d}" x2="{self.g.page_w}" y2="{y + d}" stroke="#ffffff" stroke-width=".3" '
                        f'opacity="{o}"/>' for d, o in ((0, .3), (7, .18), (16, .1)))
        return (f'<div class="plainbg"></div><svg class="motif" viewBox="0 0 {self.g.page_w} {self.g.page_h}" aria-hidden="true">'
                f'{lines}{arcs}</svg>')

    def cover(self):
        photo = self.place(("portada", "panorama", "horizonte", "vision"), 1, "cover",
                           "portada a sangre con texto sobre degradado opaco")
        back = self.figure(photo, "full", "cover") if photo else self.motif(*self.g.cover_motif)
        brand = _logo_img(self.identity) if self.identity is not None and self.identity.logo is not None else \
            f'<div class="wordmark">{esc(self.meta["organization"])}</div>'
        compared = (f"{len(self.intake['entities'])} entidades comparadas" if self.intake["benchmark"] == "competitive"
                    else "Una entidad, sin comparadores externos")
        synthetic = " · datos sintéticos" if self.brief["synthetic"] else ""
        title = self.meta["title"].replace(f" {self.old}–{self.new}", "").replace(f" {self.span[0]}–{self.span[1]}", "")
        title = title.rstrip(" ,;:·–—-")                                                   # los años ya van en grande
        kicker = cover_kicker(title, self.intake["benchmark"] == "competitive", self.brief["sector"])
        tag = f'<p class="tag">{esc(kicker)}</p>' if kicker else ""
        return (f'<section class="page cover" data-kind="cover">{back}<div class="brand">{brand}</div>'
                f'{tag}<div class="panel-text"><p class="years">{esc(self.span[0])}–{esc(self.span[1])}</p>'
                f'<h1>{esc(title)}</h1><div class="meta"><p><span>Organización</span>{esc(self.meta["organization"])}</p>'
                f'<p><span>Alcance</span>{esc(compared)}</p>'
                f'<p><span>Estado</span>{esc(self.draft_label)}{synthetic}</p></div></div></section>')

    def index_page(self, number, total):
        photo = self.place(("panorama", "cumbre", "montana", "horizonte", "vision"), number, "strip")
        figure = self.figure(photo, "strip", "strip") if photo else ""
        rows = "".join(
            f'<tr><td class="n">{i}</td><td><span class="q">{esc(p["question"])}</span><span class="h">{esc(p["headline"])}</span>'
            f'</td><td class="a" data-answer="{i}">{esc(p["answer"])}</td><td class="pg">{p["number"]}</td></tr>'
            for i, p in enumerate(self.pages, 1))
        run = self.run("Índice ejecutivo")
        return (f'<section class="page index{"" if photo else " nophoto"}" data-kind="index">{figure}<div class="content">{run}'
                f'<h2>Preguntas y respuestas</h2><table class="toc{" roomy" if len(self.pages) <= 7 else ""}"><tbody>{rows}</tbody></table>'
                + self.foot(number, total, f"Cambios entre {self.old} y {self.new} recalculados a partir de las cifras declaradas.")
                + "</div></section>")

    def period_line(self) -> str:
        if self.span == (self.old, self.new):
            return f"Períodos: {self.old} y {self.new}."
        return f"Serie: {self.span[0]} a {self.span[1]}. Comparación principal: {self.new} frente a {self.old}."

    def back_page(self, total):
        photo = self.place(("cierre", "orientacion", "horizonte", "logro", "camino"), total, "back",
                           "contraportada a sangre con panel opaco para el texto")
        back = self.figure(photo, "full", "back") if photo else self.motif(*self.g.back_motif)
        kind = ("comparación entre entidades declaradas y entre períodos" if self.intake["benchmark"] == "competitive"
                else "evolución de una misma entidad a lo largo de la serie; no hay comparadores externos"
                if self.intake.get("series_periods") else
                "comparación entre dos períodos de una misma entidad; no hay comparadores externos")
        logo = f'<div class="logo">{_logo_img(self.identity)}</div>' if self.identity is not None and self.identity.logo is not None \
            else f'<div class="wordmark">{esc(self.meta["organization"])}</div>'
        items = [f"Alcance: {kind}.", self.period_line(),
                 "Fuentes: " + "; ".join(s["title"] or s["file"] for s in self.intake["sources"]) + ".",
                 "Cambio = período final − período inicial. Variación relativa = cambio dividido por el valor inicial.",
                 "Las cifras son las declaradas en los archivos entregados: se comprobó la aritmética, no su veracidad.",
                 *(["Las fotografías acompañan la lectura; son conceptuales y no son evidencia."] if self.placements else []),
                 "Borrador de planificación: no tiene control semántico ni hoja de revisión y no puede aprobarse."]
        return (f'<section class="page back" data-kind="back">{back}<div class="panel-text">{logo}<h2>Alcance y método</h2>'
                f'<ul>{"".join(f"<li>{esc(x)}</li>" for x in items)}</ul></div></section>')

    def document(self) -> tuple:
        cover, index, back = (bool(self.brief[k]) for k in ("cover", "executive_index", "back_cover"))
        offset = 1 + int(cover) + int(index)
        for i, page in enumerate(self.pages):
            page["number"] = offset + i
        total = offset - 1 + len(self.pages) + int(back)
        out = []
        if cover:
            out.append(self.cover())
        if index:
            position = len(out)
        previous, side, content = None, 0, []
        for i, page in enumerate(self.pages, 1):
            section, previous = self.question_page(page, i, total, previous, side)
            side += previous == "side"
            content.append(section)
        if index:   # el índice se dibuja después: las páginas tienen prioridad al elegir fotografía
            out.insert(position, self.index_page(offset - 1, total))
        out += content
        if back:
            out.append(self.back_page(total))
        doc = (f'<!DOCTYPE html>\n<html lang="es"><head><meta charset="utf-8"><title>{esc(self.meta["title"])}</title>\n'
               f'<style>{_css(self.p, self.fonts, self.g)}</style></head>\n<body>\n' + "\n".join(out) + "\n</body></html>\n")
        return doc, self.placements, self.needed, total
