#!/usr/bin/env python3
"""Generación de HTML multipágina (FUNC-05.1 · FUNC-05.6, [PROPUESTO], preliminar).

`render_html(semantic, plan)` devuelve **un único documento HTML**: CSS
embebido, SVG en línea, sin scripts, sin recursos externos, sin fotografías.
Una `<section class="page">` por página del plan. Es determinista: misma
entrada, misma salida byte a byte (sin fechas ni aleatoriedad).

Reglas que respeta (todas ya vigentes en FUNC-03/04; esta capa solo presenta):
- el texto de afirmaciones, hallazgos y recomendaciones se copia **verbatim**;
- «trazable» no es «verificado»: cada bloque con estado de evidencia lleva un
  rótulo textual (no solo color) y la palabra «verificado» solo aparece negada;
- una cifra declarada que no coincide con su recálculo nunca se muestra como
  confirmada; sin polaridad declarada la lectura es neutra;
- las cifras se formatean con `number_format` (es-CL, negativos entre
  paréntesis, unidad siempre explícita); la maquetación **nunca calcula**
  cifras nuevas (ni sumas ni porcentajes); un total solo se destaca si el
  modelo lo trae (`chart_spec.total`);
- el informe nunca se presenta como aprobado por esta capa.

Tipografía provisional: Noto Sans / Noto Serif con respaldo DejaVu, por nombre
de familia (no se incrustan ni redistribuyen archivos de fuentes). Tamaño de
página provisional: 595,92 × 841,92 pt (ver `layout_plan.PAGE_SIZE`).
"""

from __future__ import annotations

import html as _html
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP

import identity as idn
import number_format as nf
import number_policy as npol
from layout_plan import LayoutError, figure_key_items as figure_key_items_for, figure_svg_height

LAYOUT_VERSION = "0.2"

# Textos fijos de la maquetación (catálogo revisable). Sin cifras.
LABELS = {
    "cover_audience": "Dirigido a",
    "cover_period": "Período",
    "cover_confidentiality": "Confidencialidad",
    "cover_purpose": "Propósito",
    "badge_synthetic": "ESCENARIO SINTÉTICO FICTICIO",
    "badge_not_approved": "NO APROBADO",
    "badge_not_approved_long": "No aprobado: evidencia trazable, no verificada",
    "badge_approval_recorded": "Aprobación humana registrada en el modelo",
    "index_title": "Contenido",
    "legend_title": "Cómo leer este informe",
    "status_title": "Estado de la evidencia",
    "status_trace": "Trazabilidad",
    "status_calc": "Cálculos",
    "status_approval": "Aprobación",
    "status_approval_text": "No aprobado. La aprobación es siempre humana y está pendiente.",
    "status_no_verification": "No se verificó ninguna fuente, dato ni afirmación.",
    "foot_not_approved": "No aprobado",
    "folio_of": "de",
    "page": "Página",
    "figure": "Figura",
    "table": "Tabla",
    "continued": "continuación",
    "source": "Fuente",
    "sources_unlinked": "el modelo no vincula esta figura a una fuente concreta; véase la sección «Fuentes»",
    "note": "Nota",
    "refs": "Ref.",
    "base": "Base",
    "current": "Actual",
    "declared": "Declarada",
    "recalc": "Recálculo",
    "total": "Total",
    "total_declared_unconfirmed": "Total declarado (no coincide con el recálculo)",
    "total_rounded_note": "coincide solo tras redondear",
    "axis_not_zero": "El eje vertical no parte de cero.",
    "period_one": "Período",
    "period_many": "Períodos",
    "total_declared": "Total declarado",
    "calc_state": "Estado de cálculo",
    "calc_not_applicable": "no aplicable",
    "calc_not_reported": "no informado por el modelo",
    "calc_unrecognized": "no reconocido",
    "total_not_confirmed": "el total no está confirmado",
    "disputed": "Cifra en disputa",
    "unconfirmed": "Cifra no confirmada",
    "reading_neutral": "Neutralidad declarada: no se califica como favorable ni desfavorable",
    "reading_not_declared": "Polaridad no declarada: no se califica como favorable ni desfavorable",
    "reading_no_change": "Sin variación: no hay lectura favorable ni desfavorable",
    "reading_withheld": "Lectura retenida: cifra no confirmada",
    "reading_favorable": "Lectura favorable (polaridad declarada)",
    "reading_unfavorable": "Lectura desfavorable (polaridad declarada)",
    "recommendation": "Recomendación",
    "assumptions": "Supuestos no confirmados",
    "limitations_title": "Limitaciones",
    "method_conventions": "Convenciones de cálculo",
    "method_operands": "Orden de operandos",
    "method_rounding": "Redondeo de comparación",
    "method_diff": "La diferencia entre cifras se lee como declarada menos recalculada.",
    "method_decimals": "con los decimales declarados",
    "colophon": ("Documento generado de forma determinista a partir del modelo semántico "
                 "report-semantic (FUNC-04). Maquetación FUNC-05.6, preliminar y no aprobada. "
                 "Sin fotografías."),
    "colophon_reader": ("Documento preliminar, no aprobado. Las cifras proceden de los datos y las fuentes declarados "
                        "en el informe. No se verificó ninguna fuente, dato ni afirmación."),
    "source_declared": "declarada, no verificada",
    "source_none": "sin fuente declarada para los datos de esta figura",
    "data_without_source": "Datos sin fuente declarada",
    "discrepancy": "Discrepa",
    "discrepancy_state": "Estado de cálculo: no coincide con el recálculo",
    "diff_rule": "diferencia (declarado − recálculo)",
    "declared_lc": "Declarado",
    "recalc_lc": "recálculo",
    "method_operands_reader": "el contrato de entrada no lo define y no se infiere de etiquetas, períodos ni ejemplos: se usa el orden en que se declaran los datos.",
    "method_ordered_ops": "Operaciones sensibles al orden",
    "excluded_total": "total declarado; no se grafica",
    "figures_not_proposed": "Figuras no incluidas",
    "rounded_note": "Cifras redondeadas para su presentación; el modelo del informe conserva los valores completos.",
    "cover_issue_date": "Fecha de emisión",
    "cover_version": "Versión",
    "running_tag": "Informe sintético ficticio",
    "publisher": "Publicador",
    "origin": "Origen",
    "date": "Fecha",
    "sensitivity": "Sensibilidad",
    "permissions": "Permisos",
    "perm_internal": "análisis interno",
    "perm_excerpt": "extractos",
    "perm_redistribution": "redistribución",
    "col_period": "Período",
}

STATE_LABELS = {
    "TRACEABLE": "Trazable, no verificado",
    "INSUFFICIENT": "Respaldo insuficiente",
    "CONFLICTING": "Evidencia contradictoria",
    "PENDING": "Pendiente de revisión humana",
    "DECLARED": "Declarada, sin contrastar",
}
LEGEND = (
    ("TRACEABLE", "Cada cifra apunta a un dato y a una fuente declarados; ninguna fuente fue contrastada."),
    ("INSUFFICIENT", "El respaldo no basta: se presenta como hipótesis, no como hecho comprobado."),
    ("CONFLICTING", "Hay evidencia que se contradice: se presenta como controvertido."),
    ("PENDING", "Falta la revisión de una persona antes de darlo por válido."),
)
STATE_WORDS = {  # estados agregados de readiness
    "conflicting": "con evidencia contradictoria",
    "traceable": "trazable, no verificada",
    "insufficient": "con respaldo insuficiente",
    "pending": "pendiente de revisión",
    "inconsistent": "con discrepancias",
    "consistent": "sin discrepancias de cálculo",
    "traceable_not_verified": "trazable, no verificada", "pending_review": "pendiente de revisión humana",
    "consistent_with_rounding": "coincide solo tras redondear", "incomplete": "incompleto", "none": "sin cálculos",
}
CALC_LABELS = {
    "EXACT_MATCH": "Coincide con el recálculo",
    "ROUNDED_MATCH": "Coincide con el recálculo solo tras redondear",
    "MISMATCH": "No coincide con el recálculo",
}
DIRECTION_LABELS = {"increase": "Aumento", "decrease": "Disminución", "no_change": "Sin cambio", "unchanged": "Sin cambio",
                    "unknown": "Dirección no determinada"}
CLAIM_TYPES = {"fact": "Hecho declarado", "inference": "Inferencia", "interpretation": "Interpretación",
               "recommendation": "Recomendación", "unknown": "Tipo no determinado"}
CALLOUT_KINDS = {"conflict": "Evidencia contradictoria", "hypothesis": "Hipótesis: respaldo insuficiente"}
GOALS = {"trend": "Tendencia", "comparison": "Comparación", "composition": "Composición"}
NATURES = {"measured": "Medido", "declared": "Declarado", "derived": "Derivado", "estimated": "Estimado"}
OP_NAMES = {"delta": "variación absoluta", "delta_pp": "variación en puntos porcentuales", "pct_change": "variación porcentual",
            "ratio": "razón", "sum": "suma", "mean": "promedio"}
PURPOSES = {"exact_values": "Valores"}  # D-03: «exactos» sugeriría precisión que la presentación puede haber redondeado
CONFIDENTIALITY = {"public": "Pública", "internal": "Interna", "confidential": "Confidencial",
                   "restricted": "Restringida"}
PERM_STATES = {"granted": "concedido", "denied": "denegado", "unknown": "desconocido"}
SOURCE_KINDS = {"spreadsheet": "Hoja de cálculo", "document": "Documento", "dataset": "Conjunto de datos",
                "presentation": "Presentación", "web": "Página web", "interview": "Entrevista", "note": "Nota", "other": "Otro"}
SENSITIVITIES = {"public": "pública", "internal": "interna", "confidential": "confidencial", "restricted": "restringida",
                 "synthetic": "sintética", "unknown": "desconocida"}

ROLE_BREAK = ("methodology",)

CSS_TEMPLATE = """
@page{size:595.92pt 841.92pt;margin:0}
*{box-sizing:border-box}
html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0;background:{{backdrop}};color:{{text}};font:9.5pt/1.45 {{font_body}};
  font-variant-numeric:tabular-nums lining-nums;font-kerning:normal}
.page{position:relative;width:595.92pt;height:841.92pt;margin:12px auto;background:{{paper}};overflow:hidden;
  break-after:page;page-break-after:always}
.page:last-child{break-after:auto;page-break-after:auto}
@media print{body{background:{{paper}}}.page{margin:0}}
.run{position:absolute;left:20mm;right:20mm;top:9mm;display:flex;justify-content:space-between;
  font-size:8pt;color:{{muted}};border-bottom:.5pt solid {{rule}};padding-bottom:1.5mm}
.foot{position:absolute;left:20mm;right:20mm;bottom:8mm;display:flex;justify-content:space-between;
  font-size:8pt;color:{{muted}};border-top:.5pt solid {{rule}};padding-top:1.5mm}
.body{position:absolute;left:20mm;right:20mm;top:24mm;bottom:22mm;overflow:hidden}
.d-balanced .body{font-size:9pt}.d-balanced .sec{margin-bottom:3.4mm}
.d-high .body{font-size:8.5pt}.d-high .sec{margin-bottom:3mm}.d-high p{margin-bottom:1.4mm}
h1,h2,h3{font-family:{{font_heading}};color:{{heading}};margin:0}
h2{font-size:15pt;line-height:1.25;margin:0 0 2.5mm;padding-bottom:1.2mm;border-bottom:1.2pt solid {{primary}}}
h3{font-size:11pt;margin:3mm 0 1.5mm}
.sec{margin:0 0 4mm}
p{margin:0 0 1.8mm}
.cover{padding:30mm 20mm 20mm}
.cover h1{font-size:27pt;line-height:1.18;margin:38mm 0 8mm;color:{{heading}}}
.cover .org{font-size:13pt;color:{{ink_2}};margin-bottom:12mm}
.cover dl{margin:0 0 12mm;display:grid;grid-template-columns:34mm minmax(0,1fr);gap:2mm 4mm;font-size:10pt}
.cover dt{color:{{muted}}}.cover dd{margin:0}
.cover .rule{height:2pt;background:{{primary}};width:46mm;margin:0 0 8mm}
.tag{display:inline-block;border:1pt solid {{ink_2}};padding:1.2mm 3mm;margin:0 3mm 3mm 0;font-weight:700;
  font-size:9pt;letter-spacing:.04em}
.tag.na{border-color:{{sem_conflict}};color:{{sem_conflict}}}
.toc{list-style:none;margin:0 0 8mm;padding:0}
.toc li{display:flex;align-items:baseline;gap:2mm;margin:0 0 2mm;font-size:10.5pt}
.toc a{color:inherit;text-decoration:none}
.toc .dots{flex:1;border-bottom:1pt dotted {{rule}};transform:translateY(-1pt)}
.panel{border:.75pt solid {{rule}};padding:3mm 4mm;margin:0 0 5mm;background:{{surface}}}
.panel h3{margin-top:0}
.panel ul{margin:0;padding-left:4.5mm}
.panel li{margin:0 0 1mm}
.badge{display:inline-block;font-size:8pt;font-weight:700;padding:.2mm 1.6mm;border:.75pt solid {{muted}};
  color:{{ink_2}};background:{{paper}};margin-right:2mm;white-space:nowrap}
.st-traceable{border-style:solid}
.st-insufficient{border-style:dashed;color:{{sem_insufficient}};border-color:{{sem_insufficient}}}
.st-conflicting{border-style:double;border-width:2pt;color:{{sem_conflict}};border-color:{{sem_conflict}}}
.st-pending{border-style:dotted;border-width:1.5pt;color:{{sem_pending}};border-color:{{sem_pending}}}
.meta{font-size:8pt;color:{{muted}};margin:0 0 1.8mm}
.ctype{color:{{muted}};font-size:8pt;margin-right:2mm}
.lims{margin:0 0 2mm;padding-left:4.5mm;font-size:8pt;color:{{ink_3}}}
.finding{margin:0 0 2.5mm}
.callout{border-left:3pt solid {{muted}};background:{{surface}};padding:2mm 3.5mm;margin:0 0 3mm}
.callout.conflict{border-left-color:{{sem_conflict}}}
.callout.hypothesis{border-left-color:{{sem_insufficient}}}
.callout .kind{font-weight:700;font-size:8.5pt;margin:0 0 1mm}
.reco{border:1pt solid {{primary}};padding:2.5mm 4mm;margin:0 0 3mm}
.reco .kind{font-weight:700;font-size:8.5pt;color:{{primary_text}};margin:0 0 1mm}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(38mm,1fr));gap:2.5mm;margin:0 0 3mm}
.card{border-top:2pt solid {{primary}};background:{{surface}};padding:2mm 2.5mm}
.card.dis{border-top-color:{{sem_conflict}}}
.card .lbl{font-size:8pt;color:{{ink_2}};font-weight:700;min-height:8.5mm}
.card .val{font-size:15pt;font-weight:700;color:{{heading}};line-height:1.2}
.card .val.na{font-size:10pt;color:{{sem_conflict}}}
.card .sub{font-size:8pt;color:{{muted}};line-height:1.3;margin-top:.8mm}
table{border-collapse:collapse;width:100%;font-size:8.5pt;margin:0 0 3mm}
caption{caption-side:top;text-align:left;font-weight:700;font-size:8.5pt;padding:0 0 1mm;color:{{ink_2}}}
th{background:{{table_head}};color:{{on_table_head}};text-align:left;padding:1mm 2mm;font-weight:700}
td{padding:.9mm 2mm;border-bottom:.5pt solid {{rule_soft}}}
td.num,th.num{text-align:right}
tr.total td{font-weight:700;border-top:1.5pt solid {{heading}};border-bottom:1.5pt solid {{heading}};background:{{surface_2}}}
tr.total-unc td{font-style:italic;border-top:1pt dashed {{sem_conflict}}}
.fig{margin:0 0 4mm}
.fig figcaption{font-weight:700;font-size:9.5pt;color:{{heading}};margin:0 0 1.5mm}
.fig svg{display:block;width:100%;height:auto}
.fig .fnote{font-size:8pt;color:{{muted}};margin:1mm 0 0}
.fig .fkey{font-size:8.6pt;color:{{heading}};margin:1.2mm 0 0}
.fig .fkey span{display:block;margin:0 0 .6mm}
.fig .fkey .k-axis{font-weight:700;color:{{sem_axis}};border-left:2pt solid {{sem_axis}};padding-left:1.8mm}
.fig .fkey .k-calc-bad{font-weight:700;color:{{sem_axis}}}
svg text{font-family:{{font_body}};font-size:11px;fill:{{ink_2}}}
svg .tick{font-size:10.7px;fill:{{muted}}}
svg .unit{font-size:10.7px;fill:{{muted}}}
svg .val{font-weight:700;fill:{{heading}}}
svg .grid{stroke:{{grid}};stroke-width:1}
svg .axis{stroke:{{muted}};stroke-width:1}
svg .line{fill:none;stroke:{{primary}};stroke-width:2.2}
svg .dot{fill:{{primary}}}
svg .bar{fill:{{secondary}}}
svg .seg0{fill:{{primary}}}svg .seg1{fill:{{secondary}}}svg .seg2{fill:{{seg2}}}svg .seg3{fill:{{seg3}}}
svg .seg4{fill:{{seg4}}}svg .seg5{fill:{{seg5}}}
svg .swatch{stroke:{{heading}};stroke-width:.8}
.src{border-bottom:.5pt solid {{rule_soft}};padding:1.5mm 0;font-size:8.5pt}
.src b{color:{{heading}}}
.colophon{position:absolute;left:0;right:0;bottom:0;font-size:8pt;color:{{muted}};border-top:.5pt solid {{rule}};
  padding-top:1.5mm;margin:0}
.dnote{font-size:8pt;color:{{ink_3}};margin:0 0 1mm}
ol.steps{margin:0 0 2mm;padding-left:5.5mm}
ol.steps li{margin:0 0 .8mm}
"""

_TOKEN_NUM = re.compile(r"[0-9]")

# ---------------------------------------------------------------------------------------------- identidad (ID-01)
_ID = None  # `identity.Resolved` vigente durante `render_html`; None = comportamiento predeterminado del motor
_PH = None  # PH-01 [EXPERIMENTAL]: conjunto fotográfico vigente (`photo.PhotoSet`); None = sin fotografías
_ED = None  # ID-02 [EXPERIMENTAL]: estilo editorial vigente (`editorial.STYLES[...]`); None = motor anterior, byte a byte
_TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")

TREATMENT_CSS = {
    "restrained": "",
    "expressive": (".cover::before{content:\"\";position:absolute;left:0;right:0;top:0;height:22mm;background:{{primary}}}\n"
                   ".cover .rule{background:{{accent}};height:3pt}\n"
                   ".card{border-top-color:{{accent}}}\n"
                   ".run{border-bottom-color:{{primary}}}\n"),
    "structural": ("h2{border-bottom-width:2.4pt}\n"
                   ".cover .rule{height:5pt;width:70mm}\n"
                   ".card{border-top-width:3.5pt}\n"
                   "tr.total td{border-top-width:2pt;border-bottom-width:2pt}\n"
                   ".reco{border-width:1.8pt}\n"
                   ".run{border-bottom:1pt solid {{primary}}}\n"
                   ".foot{border-top:1pt solid {{primary}}}\n"),
}


# ID-01-D02: acento explícito en `restrained`; solo separadores de marca (regla de portada y filete de cabecera).
# No toca tarjetas, estados, advertencias ni la retícula (mismas anchuras de borde).
RESTRAINED_ACCENT_CSS = (".cover .rule{background:{{accent}}}\n"
                         ".run{border-bottom-color:{{accent}}}\n")


def _tok(name: str) -> str:
    """Valor vigente de un token de color (centralizado; el predeterminado es la paleta provisional del motor)."""
    return (_ID.tokens if _ID is not None else idn.DEFAULT_TOKENS)[name]


def _logo_css(identity) -> str:
    lg = identity.logo
    band = identity.treatment == "expressive"
    dark = band and identity.logo_dark is not None
    use = identity.logo_dark if dark else lg
    w, h = use["display_mm"]
    plate = band and not dark
    top = (22.0 - h - (2.4 if plate else 0.0)) / 2 if band else 12.0
    css = (f".cover .logo{{position:absolute;left:20mm;top:{top:.2f}mm;width:{w:.2f}mm;height:{h:.2f}mm;display:block;"
           "object-fit:contain}\n")
    if plate:
        css += ".cover .logo{box-sizing:content-box;padding:1.2mm;background:{{paper}}}\n"
    return css


def _css() -> str:
    """CSS del informe: la plantilla con los tokens resueltos (+ tratamiento de marca y logotipo si hay identidad)."""
    tokens = dict(_ID.tokens if _ID is not None else idn.DEFAULT_TOKENS)
    if _ID is not None:
        tokens["font_body"], tokens["font_heading"] = _ID.font_stack("body"), _ID.font_stack("heading")
        extra = "" if _ED is not None else (TREATMENT_CSS[_ID.treatment] + (RESTRAINED_ACCENT_CSS if _ID.accent_in_use() else "")
                                            + (_logo_css(_ID) if _ID.logo else ""))
    else:
        tokens["font_body"] = ",".join(['"Noto Sans"', '"DejaVu Sans"', "sans-serif"])
        tokens["font_heading"] = ",".join(['"Noto Serif"', '"DejaVu Serif"', "serif"])
        extra = ""
    return _TOKEN_RE.sub(lambda m: tokens[m.group(1)], CSS_TEMPLATE + extra)


def _logo_img(identity) -> str:
    if identity is None or identity.logo is None:
        return ""
    # los estilos editoriales ponen el logotipo sobre zona clara (no hay banda de marca): la variante «para fondo oscuro»
    # quedaba casi invisible allí (CER-MACRO-02); solo el motor clásico, que sí pinta la banda, la usa
    dark = _ED is None and identity.treatment == "expressive" and identity.logo_dark is not None
    lg = identity.logo_dark if dark else identity.logo
    return f'<img class="logo" alt="{esc(identity.logo["alt"])}" src="{lg["data_uri"]}">'


def _identity_meta(identity) -> str:
    if identity is None or identity.empty:
        return ""
    meta = f'<meta name="identity-treatment" content="{esc(identity.treatment)}">'
    fonts = [f"{r}={i['effective']}" for r, i in sorted(identity.fonts.items()) if i.get("status") == "available"]
    if fonts:
        meta += f'<meta name="identity-fonts" content="{esc(";".join(fonts))}">'
    return meta


def esc(text) -> str:
    return _html.escape("" if text is None else str(text), quote=True)


_PRES = npol.default_presentation()  # FUNC-05.6: política de presentación vigente durante `render_html`


def _audit() -> bool:
    return _PRES.mode == "audit"


def _q(value, unit, *, dec=None, var=False) -> str:
    """Cifra con unidad según la política numérica (decimales por familia/métrica, signo de variación, unidad íntegra)."""
    try:
        if dec is None:
            dec = _PRES.decimals_for([(value, unit, None)])
        return npol.present_quantity(value, unit, dec, variation=var)
    except nf.NumberFormatError as exc:
        raise LayoutError("LAY-NUMBER", f"cifra no formateable ({value!r} {unit!r}): {exc}") from exc


def _nd(value, dec) -> str:
    try:
        return npol.present_number(value, dec)
    except nf.NumberFormatError as exc:
        raise LayoutError("LAY-NUMBER", f"cifra no formateable ({value!r}): {exc}") from exc


def _dec_map(items) -> dict:
    """Decimales comunes por unidad (NUM-04: la misma precisión dentro de una serie, tabla o grupo comparable)."""
    by_unit = {}
    for value, unit in items:
        if value is not None:
            by_unit.setdefault(unit, []).append((value, unit, None))
    return {u: _PRES.decimals_for(v) for u, v in by_unit.items()}


def _n(value) -> str:
    try:
        return nf.format_number(value)
    except nf.NumberFormatError as exc:
        raise LayoutError("LAY-NUMBER", f"cifra no formateable ({value!r}): {exc}") from exc


class _Ctx:
    def __init__(self, sem: dict, plan: dict):
        self.sem, self.plan = sem, plan
        self.sections = {s["id"]: s for s in sem["sections"]}
        self.blocks = {b["id"]: b for s in sem["sections"] for b in s["blocks"]}
        self.absorbed = {a["block_id"]: a for a in plan.get("absorbed", [])}
        self.title_of = plan.get("title_of", {})
        self.fig_no = {f["block_id"]: f["number"] for f in plan.get("figures", [])}
        self.total_pages = len(plan["pages"])
        self.slices, self.table_part_no = {}, {}   # partes de tablas largas de la página en curso (candidato C)
        self.page_of_section = {sid: p["n"] for p in plan["pages"] for sid in p["section_ids"]}
        self.sources = {s["id"]: s for s in sem.get("sources", []) if isinstance(s, dict) and "id" in s}
        self.indicators = {i["id"]: i for i in sem.get("indicators", []) if isinstance(i, dict) and "id" in i}
        for blk in self.blocks.values():  # los miembros de bloques traen `declared` y `computed`
            if blk["type"] == "metric_group":
                for m in (blk.get("content") or {}).get("members") or []:
                    if isinstance(m, dict) and "id" in m:
                        self.indicators[m["id"]] = m
            elif blk["type"] == "metric" and isinstance(blk.get("content"), dict) and "id" in blk["content"]:
                self.indicators[blk["content"]["id"]] = blk["content"]
        self.ref_source = {}
        for blk in self.blocks.values():
            if blk["type"] == "source_reference":
                sid = (blk.get("content") or {}).get("id")
                for ev in blk.get("evidence") or []:
                    if ev != sid:
                        self.ref_source.setdefault(ev, []).append(sid)
        self.table_no = 0


# ---------------------------------------------------------------- utilidades

def _badge(state) -> str:
    if not state:
        return ""
    label = STATE_LABELS.get(state, str(state))
    return f'<span class="badge st-{esc(str(state).lower())}" data-state="{esc(state)}">{esc(label)}</span>'


def _refs(ids) -> str:
    ids = [i for i in (ids or []) if isinstance(i, str)]
    if not ids or not _audit():  # modo lector: los códigos internos quedan para el modo auditoría (SEM-09 / DEC-01)
        return ""
    # AUDIT-01: la etiqueta se mantiene unida al primer identificador (sin «Ref.:» huérfano al final de línea).
    items = [f'<span style="white-space:nowrap">{esc(i)}</span>' for i in ids]
    items[0] = f'<span style="white-space:nowrap">{esc(LABELS["refs"])}: {esc(ids[0])}</span>'
    return f'<span class="refs">{", ".join(items)}</span>'


def _lead(label: str, text: str, words: int = 3) -> str:
    """«Etiqueta: primeras palabras» sin corte de línea entre ellas (evita etiquetas huérfanas); el resto fluye."""
    parts = str(text).split(" ")
    head, rest = " ".join(parts[:words]), " ".join(parts[words:])
    return f'<span style="white-space:nowrap">{esc(label)}: {esc(head)}</span>' + (f" {esc(rest)}" if rest else "")


def _perm_text(msg: str) -> str:
    return re.sub(r"\((denied|unknown|granted)\)", lambda m: f"({PERM_STATES[m.group(1)]})", msg)


def _limitation_text(lim: dict, ctx: _Ctx) -> str:
    code, msg = lim.get("code"), str(lim.get("message", ""))
    ids = re.findall(r"«([^»]+)»", msg)
    ind = ctx.indicators.get(ids[0]) if ids else None
    if code in ("LMT-CALC-ROUNDED", "LMT-CALC-MISMATCH") and ind and ind.get("computed") is not None \
            and ind.get("declared") is not None:
        unit = ind.get("unit")
        nd = npol.note_decimals(ind["declared"], ind["computed"], _PRES.decimals_for([(ind["declared"], unit, None)]))
        # en prosa, una variación negativa lleva signo «−» y no paréntesis (evitaba «((0,6) pp)»); las positivas no cambian
        decl, comp = (_q(v, unit, dec=nd, var=ind.get("kind") == "change" and str(v).lstrip().startswith("-"))
                      for v in (ind["declared"], ind["computed"]))
        who = ids[0] if _audit() else (_card_label(ind) or ids[0])  # modo lector: nombre de la cifra, no su código interno
        if code == "LMT-CALC-ROUNDED" and (_ED or {}).get("adaptive"):
            return (f"La cifra de «{who}» coincide con su recálculo solo tras redondear "
                    + _rounded_detail(ind, unit, ind.get("kind") == "change" and str(ind["declared"]).lstrip().startswith("-"))
                    + ".")
        if code == "LMT-CALC-ROUNDED":
            return (f"La cifra de «{who}» coincide con su recálculo solo tras redondear "
                    f"({LABELS['declared'].lower()}: {decl}; {LABELS['recalc'].lower()}: {comp}).")
        return (f"La cifra declarada de «{who}» ({decl}) no coincide con su recálculo ({comp}): "
                "no está confirmada.")
    if code in ("LMT-SOURCE-EXCERPT", "LMT-SOURCE-REDISTRIBUTION"):
        return _perm_text(msg)
    return msg


def _limitations(block: dict, ctx: _Ctx, *, skip_calc: bool = False, extra=()) -> str:
    items, seen = [], set()
    for lim in list(block.get("limitations") or []) + list(extra):
        code = lim.get("code")
        if code == "LMT-NOT-VERIFIED":
            continue
        if skip_calc and code in ("LMT-CALC-ROUNDED", "LMT-CALC-MISMATCH"):
            continue
        key = (code, lim.get("message"))
        if key in seen:
            continue
        seen.add(key)
        items.append(f'<li data-code="{esc(code)}">{esc(_limitation_text(lim, ctx))}</li>')
    return f'<ul class="lims">{"".join(items)}</ul>' if items else ""


def _attrs(block: dict) -> str:
    ev = " ".join(str(e) for e in block.get("evidence") or [])
    codes = " ".join(str(l.get("code")) for l in block.get("limitations") or [])
    return (f'data-block-id="{esc(block["id"])}" data-type="{esc(block["type"])}" '
            f'data-evidence-state="{esc(block.get("evidence_state") or "")}" '
            f'data-evidence="{esc(ev)}" data-limitations="{esc(codes)}"')


# ------------------------------------------------------------------ bloques

def _r_heading(b, ctx):
    c = b.get("content") or {}
    level = c.get("level", 1)
    tag = "h2" if level == 1 else "h3"
    return f'<{tag} {_attrs(b)}>{esc(c.get("text"))}</{tag}>'


def _r_text_block(b, ctx, css="finding"):
    c = b.get("content") or {}
    ctype = CLAIM_TYPES.get(c.get("claim_type"), "")
    head = (f'<span class="ctype">{esc(ctype)}</span>' if ctype else "") + _badge(b.get("evidence_state"))
    return (f'<div class="{css}" {_attrs(b)}><p>{esc(c.get("text"))}</p>'
            f'<p class="meta">{head}{_refs(b.get("evidence"))}</p>{_limitations(b, ctx)}</div>')


def _r_paragraph(b, ctx):
    return f'<p {_attrs(b)}>{esc((b.get("content") or {}).get("text"))}</p>'


def _r_callout(b, ctx):
    c = b.get("content") or {}
    kind = c.get("kind")
    label = CALLOUT_KINDS.get(kind, STATE_LABELS.get(b.get("evidence_state"), "Advertencia de evidencia"))
    return (f'<div class="callout {esc(kind or "")}" {_attrs(b)}><p class="kind">{esc(label)}</p>'
            f'<p>{esc(c.get("text"))}</p><p class="meta">{_badge(b.get("evidence_state"))}'
            f'{_refs(b.get("evidence"))}</p>{_limitations(b, ctx)}</div>')


def _r_recommendation(b, ctx):
    c = b.get("content") or {}
    return (f'<div class="reco" {_attrs(b)}><p class="kind">{esc(LABELS["recommendation"])}</p>'
            f'<p>{esc(c.get("text"))}</p><p class="meta">{_badge(b.get("evidence_state"))}'
            f'{_refs(b.get("evidence"))}</p>{_limitations(b, ctx)}</div>')


def _card_label(m: dict):
    if m.get("kind") == "change":
        return (((m.get("compares") or {}).get("current") or {}).get("label")) or m.get("id")
    if m.get("label"):
        return m["label"]
    if m.get("kind") == "aggregate" and not _audit():  # D-02: nunca el identificador interno ante el lector
        n = len(m.get("inputs") or [])
        return f'{OP_NAMES.get(m.get("op"), "Resultado").capitalize()} de {n} datos' if n else OP_NAMES.get(m.get("op"), "Resultado").capitalize()
    return m.get("label") or m.get("id")


def _member_items(m: dict):
    """Todas las cifras que muestra una tarjeta, para fijar decimales comunes por unidad."""
    unit = m.get("unit")
    out = [(m.get("value"), unit), (m.get("declared"), unit), (m.get("computed"), unit)]
    cmp = m.get("compares") or {}
    for side in ("reference", "current"):
        d = cmp.get(side) or {}
        out.append((d.get("value"), d.get("unit")))
    return out


def _calc_lines(m: dict, notes=None, decs=None) -> str:
    status = m.get("calculation_status")
    unit = m.get("unit")
    if status not in CALC_LABELS:
        return ""
    var = m.get("kind") == "change"
    if status == "MISMATCH" and notes is not None and m.get("computed") is not None and m.get("declared") is not None:
        notes.append(m)  # D2 (VIS-QA-01): marcador neutro «Discrepa [n]»; el detalle va en la nota bajo el bloque
        return (f'<div class="sub" data-calc="MISMATCH">{esc(LABELS["discrepancy"])} '
                f'<span data-gen="dnote-ref">[{len(notes)}]</span></div>')
    text = CALC_LABELS[status]
    if status == "ROUNDED_MATCH" and (_ED or {}).get("adaptive") and m.get("computed") is not None and m.get("declared") is not None:
        text += " " + _rounded_detail(m, unit, var, (decs or {}).get(unit))
    elif status in ("ROUNDED_MATCH", "MISMATCH") and m.get("computed") is not None and m.get("declared") is not None:
        nd = npol.note_decimals(m["declared"], m["computed"], (decs or {}).get(unit, _PRES.decimals_for([(m["declared"], unit, None)])))
        text += (f" ({LABELS['declared'].lower()}: {_q(m['declared'], unit, dec=nd, var=var)}; "
                 f"{LABELS['recalc'].lower()}: {_q(m['computed'], unit, dec=nd, var=var)})")
    return f'<div class="sub" data-calc="{esc(status)}">{esc(text)}</div>'


def _rounded_detail(ind: dict, unit, var: bool, shown=None) -> str:
    """CER-MACRO-04: precisión usada en la comparación, cifra declarada sin decimales inventados y diferencia
    declarado − recalculado (en puntos porcentuales cuando la unidad es un porcentaje)."""
    declared, computed = ind["declared"], ind["computed"]
    dd = (ind.get("precision") or {}).get("declared_decimals")
    dd = dd if isinstance(dd, int) else nf.decimals_of(str(declared))
    nd = npol.note_decimals(declared, computed, shown if shown is not None else _PRES.decimals_for([(declared, unit, None)]))
    diff_unit = "pp" if npol.family_of(unit, _PRES.unit_families) == "percent" else unit
    plural = "decimal" if dd == 1 else "decimales"
    return (f"(comparado con {dd} {plural}; {LABELS['declared'].lower()}: {_q(declared, unit, dec=dd, var=var)}; "
            f"{LABELS['recalc'].lower()}: {_q(computed, unit, dec=nd, var=var)}; {LABELS['diff_rule'].rstrip(':')}: "
            f"{_q(format(npol.difference(declared, computed), 'f'), diff_unit, dec=nd, var=True)})")


def _discrepancy_notes(notes, decs=None) -> str:
    """Notas «[n] …» bajo el bloque: declarado, recálculo, diferencia = declarado − recálculo y estado (D2/D3, NUM-09/10)."""
    if not notes:
        return ""
    out = []
    for i, m in enumerate(notes, 1):
        unit = m.get("unit")
        var = m.get("kind") == "change"
        nd = npol.note_decimals(m["declared"], m["computed"], (decs or {}).get(unit, _PRES.decimals_for([(m["declared"], unit, None)])))
        diff = npol.difference(m["declared"], m["computed"])
        ident = f' ({esc(m.get("id"))})' if _audit() and m.get("id") else ""
        out.append(
            f'<p class="dnote" data-note-for="{esc(m.get("id"))}"><b data-gen="dnote-ref">[{i}]</b> {esc(_card_label(m))}{ident}. '
            f'{esc(LABELS["discrepancy_state"])}. {esc(LABELS["declared_lc"])} {esc(_q(m["declared"], unit, dec=nd, var=var))}; '
            f'{esc(LABELS["recalc_lc"])} {esc(_q(m["computed"], unit, dec=nd, var=var))}; '
            f'{esc(LABELS["diff_rule"])} {esc(_q(format(diff, "f"), unit, dec=nd, var=True))}.</p>')
    return "".join(out)


def _sub(cls: str) -> str:
    """Clase de una línea de detalle: el motor anterior emite siempre `sub`; el modo editorial añade el rol de la línea."""
    return cls if _ED is not None else "sub"


def _member_card(m: dict, notes=None, decs=None) -> str:
    kind = m.get("kind")
    unit = m.get("unit")
    decs = dict(decs or {})
    var = kind == "change"
    disputed = m.get("value") is None
    if kind == "change":
        cmp = m.get("compares") or {}
        cur, ref = cmp.get("current") or {}, cmp.get("reference") or {}
        ru = ref.get("unit")
        if ref.get("value") is not None and cur.get("value") is not None and ru == cur.get("unit") and ru in decs:
            decs[ru] = npol.distinguishing_decimals(ref["value"], cur["value"], decs[ru])  # el redondeo no iguala cifras distintas
    dec = decs.get(unit)
    label = _card_label(m)
    if disputed:
        status = m.get("value_status")
        head = LABELS["disputed"] if status == "contested" else LABELS["unconfirmed"]
        decl = (f'<div class="sub">{esc(LABELS["declared"])}: {esc(_q(m["declared"], unit, dec=dec, var=var))}</div>'
                if m.get("declared") is not None else "")
        value_html = f'<div class="val na">{esc(head)}</div>{decl}'
    else:
        shown = _q(m["value"], unit, dec=dec, var=var)
        # ID-02: la cifra se ajusta al ancho de su tarjeta según su palabra más larga (las cifras nunca se parten ni se recortan)
        fit = f' style="--n:{max(5, max(len(w) for w in shown.split(" ")))}"' if _ED is not None else ""
        body = esc(shown)
        if _ED is not None and _ED.get("kpi_split"):  # candidato C: cifra protagonista y unidad subordinada (mismo texto, dos tramos)
            mt = re.match(r"^([+\u2212\-]?\(?[\d.,]+\)?(?:\s?(?:%|pp|p\.\s?p\.))?)\s+(\S.{3,})$", shown)
            if mt:
                body = f'<span class="vn">{esc(mt.group(1))}</span> <span class="vu">{esc(mt.group(2))}</span>'
                fit = f' style="--n:{max(5, len(mt.group(1)))}"'
        value_html = f'<div class="val"{fit}>{body}</div>'
    extra = ""
    if kind == "change":
        def _wrapped(label, entry):
            shown = _q(entry["value"], entry.get("unit"), dec=decs.get(entry.get("unit")))
            if not label:
                return shown   # sin etiqueta no se escribe «None»: se muestra la cifra
            # un nivel negativo ya va entre paréntesis (política numérica): no se anida un segundo par
            return f'{label} {shown}' if shown.startswith("(") else f'{label} ({shown})'
        base = (f'{LABELS["base"]}: {_wrapped(ref.get("label"), ref)} · {LABELS["current"]}: {_wrapped(cur.get("label"), cur)}'
                if ref.get("value") is not None and cur.get("value") is not None else "")
        extra += f'<div class="{_sub("sub base")}">{esc(base)}</div>' if base else ""
        if not disputed:
            direction = DIRECTION_LABELS.get(m.get("math_direction"), "")
            if direction:
                extra += f'<div class="{_sub("sub dir")}">{esc(direction)}</div>'
        meaning = m.get("contextual_meaning")
        basis = m.get("meaning_basis")
        mstatus = m.get("meaning_status")
        if mstatus is None:  # modelos anteriores a D-04: la ausencia de polaridad ya no se lee como neutralidad
            mstatus = ("polarity_not_declared" if basis == "none" else "not_determined" if basis == "withheld" else
                       meaning if meaning in ("favorable", "unfavorable") else "neutral_declared")
        if disputed or mstatus == "not_determined":
            reading = LABELS["reading_withheld"]
        elif mstatus == "favorable":
            reading = LABELS["reading_favorable"]
        elif mstatus == "unfavorable":
            reading = LABELS["reading_unfavorable"]
        elif mstatus == "polarity_not_declared":
            reading = LABELS["reading_not_declared"]
        elif mstatus == "no_change":
            reading = LABELS["reading_no_change"]
        else:
            reading = LABELS["reading_neutral"]
        extra += f'<div class="{_sub("sub rd")}" data-reading="{esc(meaning or "")}" data-meaning-status="{esc(mstatus)}">{esc(reading)}</div>'
    else:
        if m.get("period"):
            extra += f'<div class="sub">{esc(LABELS["col_period"])}: {esc(m["period"])}</div>'
    extra += _calc_lines(m, notes, decs)
    badge = _badge(m.get("traceability_status"))
    cls = "card dis" if disputed else "card"
    detail = f'{extra}<div class="sub">{badge}</div>'
    if _ED is not None:  # ID-02: el detalle (base, actual, lectura, cálculo, estado) se agrupa; no se elimina nada
        detail = f'<div class="det">{detail}</div>'
    return (f'<div class="{cls}" data-member-id="{esc(m.get("id"))}" '
            f'data-calc-status="{esc(m.get("calculation_status") or "")}">'
            f'<div class="lbl">{esc(label)}</div>{value_html}{detail}</div>')


def _r_metric_group(b, ctx):
    members = (b.get("content") or {}).get("members") or []
    decs = _dec_map(it for m in members for it in _member_items(m))
    notes = []
    cards = "".join(_member_card(m, notes, decs) for m in members)
    kpis = f"cards kpis k{min(len(members), 4)}" if _ED is not None else "cards"
    return (f'<div class="{kpis}" {_attrs(b)}>{cards}</div>{_discrepancy_notes(notes, decs)}'
            f'{_limitations(b, ctx, skip_calc=True)}')


def _r_metric(b, ctx):
    m = b.get("content") or {}
    decs, notes = _dec_map(_member_items(m)), []
    card = _member_card(m, notes, decs)
    kpis = "cards kpis k1" if _ED is not None else "cards"
    return (f'<div class="{kpis}" {_attrs(b)}>{card}</div>{_discrepancy_notes(notes, decs)}'
            f'{_limitations(b, ctx, skip_calc=True)}')


def _cell_number(row: dict, has_unit_col: bool, decs=None) -> str:
    dec = (decs or {}).get(row.get("unit"))
    if has_unit_col:
        return esc(_nd(row["value"], dec) if dec is not None else _n(row["value"]))
    return esc(_q(row["value"], row.get("unit"), dec=dec))


def _any_rounded(items, decs) -> bool:
    """True si la presentación redondea alguna cifra (el modelo conserva siempre el valor íntegro)."""
    for value, unit in items:
        dec = (decs or {}).get(unit)
        if value is None or dec is None:
            continue
        try:
            d = Decimal(str(value))
        except InvalidOperation:
            continue
        if d.is_finite() and d != npol.quantized(d, Decimal(1).scaleb(-dec)):
            return True
    return False


def _table_html(columns, rows, ctx, *, caption, block_attrs, total=None, decs=None, part=None) -> str:
    """`part` (solo candidato C, tablas largas): `{"first": bool, "last": bool, "number": int | None, "all_rows": [...]}`.
    Una parte repite el encabezado, conserva el número de tabla, usa los decimales de la tabla completa y lleva la nota de
    redondeo y el total solo en la última parte."""
    keys = [c["key"] for c in columns]
    has_unit = "unit" in keys
    if decs is None:
        decs = _dec_map((r.get("value"), r.get("unit")) for r in (part["all_rows"] if part else rows))
    if part is None or part["first"]:
        ctx.table_no += 1
        number = ctx.table_no
        if part is not None:
            ctx.table_part_no[part["key"]] = number
    else:
        number = ctx.table_part_no[part["key"]]
    cont = f' <span class="meta" data-gen="continued">({esc(LABELS["continued"])})</span>' if part is not None and not part["first"] else ""
    out = [f'<table {block_attrs} data-table-no="{number}"' + (' data-table-part="cont"' if cont else (' data-table-part="first"' if part is not None else "")) + '>',
           f'<caption><span data-gen="label">{esc(LABELS["table"])} {number}.</span> {caption}{cont}</caption>',
           "<thead><tr>"]
    for col in columns:
        cls = ' class="num"' if col["key"] == "value" else ""
        out.append(f'<th scope="col"{cls}>{esc(col["title"])}</th>')
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append(f'<tr data-data-id="{esc(row.get("data_id"))}" '
                   f'data-evidence-state="{esc(row.get("evidence_state") or "")}">')
        for key in keys:
            if key == "value":
                if has_unit and not row.get("unit"):
                    raise LayoutError("LAY-UNIT-MISSING", f"fila sin unidad: {row.get('data_id')}")
                out.append(f'<td class="num">{_cell_number(row, has_unit, decs)}</td>')
            elif key == "nature":
                out.append(f'<td>{esc(NATURES.get(row.get(key), row.get(key)))}</td>')
            elif key == "label":
                st = row.get("evidence_state")
                extra = "" if st in (None, "TRACEABLE") else f' {_badge(st)}'
                if row.get("chart_role") == "excluded_total":
                    extra += f' <span class="meta">({esc(LABELS["excluded_total"])})</span>'
                out.append(f'<td>{esc(row.get(key))}{extra}</td>')
            elif key == "unit" and row.get(key):
                out.append(f'<td>{esc(npol.whole_unit(row.get(key)))}</td>')
            else:
                out.append(f'<td>{esc(row.get(key))}</td>')
        out.append("</tr>")
    if total is not None and (part is None or part["last"]):
        out.append(total)
    out.append("</tbody></table>")
    if (part is None or part["last"]) and _any_rounded([(r.get("value"), r.get("unit")) for r in (part["all_rows"] if part else rows)], decs):
        out.append(f'<p class="fnote" data-gen="round-note">{esc(LABELS["rounded_note"])}</p>')
    return "".join(out)


def _r_table(b, ctx):
    c = b.get("content") or {}
    caption = esc(PURPOSES.get(b.get("purpose"), "Valores"))
    rows = c.get("rows") or []
    sl = ctx.slices.get(b["id"])
    if sl:  # candidato C: parte de una tabla larga que continúa en otra página
        part = {"first": sl["rows"][0] == 0, "last": sl["rows"][1] >= len(rows), "key": b["id"], "all_rows": rows}
        html = _table_html(c.get("columns") or [], rows[sl["rows"][0]:sl["rows"][1]], ctx, caption=caption, block_attrs=_attrs(b), part=part)
        return html + (_limitations(b, ctx) if part["last"] else "")
    html = _table_html(c.get("columns") or [], rows, ctx, caption=caption, block_attrs=_attrs(b))
    return html + _limitations(b, ctx)


def _total_row(chart: dict, columns, decs=None) -> str:
    total = (chart.get("content") or {}).get("total")
    if not total:
        return ""
    keys = [c["key"] for c in columns]
    status = total.get("calculation_status")
    confirmed = status in ("EXACT_MATCH", "ROUNDED_MATCH")
    unit = total.get("unit")
    if total.get("value") is None or not unit:
        return ""
    cls = "total" if confirmed else "total-unc"
    label = LABELS["total"] if confirmed else LABELS["total_declared_unconfirmed"]
    if status == "ROUNDED_MATCH":
        label += f" ({LABELS['total_rounded_note']})"
    cells = []
    for key in keys:
        if key == "label":
            cells.append(f"<td>{esc(label)}</td>")
        elif key == "value":
            dec = (decs or {}).get(unit)
            cells.append(f'<td class="num">{esc(_nd(total["value"], dec) if dec is not None else _n(total["value"]))}</td>')
        elif key == "unit":
            cells.append(f"<td>{esc(unit)}</td>")
        else:
            cells.append("<td></td>")
    return (f'<tr class="{cls}" data-total-status="{esc(status)}" '
            f'data-derivation-id="{esc(total.get("derivation_id"))}">{"".join(cells)}</tr>')


# ------------------------------------------------------------------- figuras

def _chart_dec(chart: dict) -> int:
    """Decimales comunes de todos los puntos de una figura (misma serie, mismo criterio)."""
    c = chart.get("content") or {}
    unit = c.get("unit")
    return _PRES.decimals_for([(p["value"], unit, None) for p in c.get("points") or [] if p.get("value") is not None])


def figure_alt(chart: dict) -> str:
    """Texto alternativo: serialización determinista de los puntos (no inventa nada)."""
    c = chart.get("content") or {}
    unit = c.get("unit")
    kind = {"line": "Gráfico de línea", "bar": "Gráfico de barras", "proportional": "Gráfico de composición"}.get(
        c.get("suggested_type"), "Gráfico")
    dec = _chart_dec(chart)
    parts = [f'{p.get("label")} {p.get("period")}: {_q(p["value"], unit, dec=dec)}' for p in c.get("points") or []]
    return f"{kind}. " + "; ".join(parts) + "."


def nice_ticks(vmin: Decimal, vmax: Decimal, *, include_zero: bool, target: int = 5):
    if include_zero:
        vmin, vmax = min(vmin, Decimal(0)), max(vmax, Decimal(0))
    span = vmax - vmin
    if span == 0:
        span = Decimal(1)
    raw = span / Decimal(target)
    mag = Decimal(10) ** raw.adjusted()
    step = mag
    for mult in (1, 2, 5, 10):
        step = mag * mult
        if step >= raw:
            break
    lo = (vmin / step).to_integral_value(rounding=ROUND_FLOOR) * step
    hi = (vmax / step).to_integral_value(rounding=ROUND_CEILING) * step
    if hi == lo:
        hi = lo + step
    ticks, cur = [], lo
    while cur <= hi:
        ticks.append(cur)
        cur += step
    return lo, hi, ticks


def _tick_label(d: Decimal) -> str:
    text = format(d.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return _n(text if text not in ("-0", "") else "0")


def _f(x: float) -> str:
    return f"{x:.2f}"


W, H = 640, 232
FILL_BELOW, FILL_TARGET, FILL_PX_PER_U, FILL_MAX_PX = 0.66, 0.78, 16, 150


def _svg_open(chart: dict, title: str, height: int = H) -> str:
    return (f'<svg viewBox="0 0 {W} {height}" role="img" xmlns="http://www.w3.org/2000/svg" '
            f'aria-label="{esc(title)}"><title>{esc(title)}</title><desc>{esc(figure_alt(chart))}</desc>')


def _points(chart):
    pts = (chart.get("content") or {}).get("points") or []
    if not pts:
        raise LayoutError("LAY-CHART-EMPTY", f"figura sin puntos: {chart.get('id')}")
    return pts


def _wrap(text: str, width: int) -> list:
    """Parte una etiqueta en hasta dos líneas por espacios (sin cortar palabras)."""
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width and len(lines) < 1:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    lines.append(cur)
    return lines


def _tspans(lines: list, x: float, first_y: float, anchor: str, step: float = 12.5) -> str:
    out = [f'<text x="{_f(x)}" y="{_f(first_y)}" text-anchor="{anchor}">']
    for i, line in enumerate(lines):
        out.append(f'<tspan x="{_f(x)}" dy="{0 if i == 0 else step}">{esc(line)}</tspan>')
    out.append("</text>")
    return "".join(out)


def _cat_label(p, periods_vary) -> str:
    return f'{p.get("label")} ({p.get("period")})' if periods_vary else str(p.get("label"))


def _value_text(p, unit, dec=None) -> str:
    short = isinstance(unit, str) and len(unit) <= 4
    if dec is None:
        dec = _PRES.decimals_for([(p["value"], unit, None)])
    return _q(p["value"], unit, dec=dec) if short else _nd(p["value"], dec)


def _label_y(i, xs, ys, text, plot_top, plot_bottom) -> float:
    """Línea base de la etiqueta de valor del punto `i`: encima si no toca la serie; si la toca, debajo (AUD-019).

    Colisión = algún tramo de la serie pasa por el recuadro del texto (ancho aproximado por carácter). Determinista."""
    half = len(text) * 3.4 + 3
    def hits(base):
        lo, hi = base - 11, base + 3
        for k in range(len(xs) - 1):
            x0, y0, x1, y1 = xs[k], ys[k], xs[k + 1], ys[k + 1]
            for t in range(0, 21):
                px = xs[i] - half + (2 * half) * t / 20
                if x0 <= px <= x1:
                    py = y0 + (y1 - y0) * ((px - x0) / (x1 - x0)) if x1 != x0 else y0
                    if lo <= py <= hi:
                        return True
        return False
    above, below = ys[i] - 9, ys[i] + 19
    if not hits(above) or above - 11 < plot_top - 14:
        return above
    if not hits(below) and below + 3 <= plot_bottom + 4:
        return below
    return above


def _figure_boost(block, ctx) -> int:
    """Alto adicional (px) para una figura de líneas o barras verticales en una página poco ocupada (solo estilos que lo
    piden; candidato C, CER-MACRO-02). Usa la estimación del plan y deja margen; no cambia cifras ni ejes."""
    if not (_ED or {}).get("fill_figures"):
        return 0
    for page in ctx.plan.get("pages") or []:
        if block["id"] in (page.get("block_ids") or []):
            capacity, cost = page.get("capacity") or 0, page.get("cost") or 0
            if not capacity or cost >= capacity * FILL_BELOW:
                return 0
            charts = [ctx.blocks.get(i) for i in page["block_ids"]]
            charts = sum(1 for b in charts if b and b.get("type") == "chart_spec") or 1
            return min(FILL_MAX_PX, max(0, int((capacity * FILL_TARGET - cost) * FILL_PX_PER_U)) // charts)
    return 0


COMPACT_H = 196  # CER-MACRO-04: figuras de líneas con pocos puntos (solo estilo adaptativo)


def _svg_line(chart, title, extra=0) -> tuple:
    c = chart["content"]
    pts, unit = _points(chart), c.get("unit")
    vals = [nf.parse_decimal(p["value"]) for p in pts]
    value_axis = ((c.get("axes") or {}).get("value_axis") or {})
    zero_in = bool(value_axis.get("zero_within_data_range"))
    lo, hi, ticks = nice_ticks(min(vals), max(vals), include_zero=zero_in)
    left, right, top, bottom = 58, 18, 30, 34
    height = (COMPACT_H if chart.get("compact") else H) + extra
    pw, ph = W - left - right, height - top - bottom
    def y(v):
        return top + ph - (float(v - lo) / float(hi - lo)) * ph if hi != lo else top + ph / 2
    n = len(pts)
    def x(i):
        return left + (pw * (i + 0.5) / n)
    out = [_svg_open(chart, title, height), f'<text class="unit" x="{left}" y="14">{esc(unit)}</text>']
    for t in ticks:
        out.append(f'<line class="grid" x1="{left}" x2="{W - right}" y1="{_f(y(t))}" y2="{_f(y(t))}"/>')
        out.append(f'<text class="tick" data-gen="tick" x="{left - 6}" y="{_f(y(t) + 3.5)}" text-anchor="end">'
                   f'{esc(_tick_label(t))}</text>')
    out.append(f'<line class="axis" x1="{left}" x2="{left}" y1="{top}" y2="{top + ph}"/>')
    coords = " ".join(f"{_f(x(i))},{_f(y(v))}" for i, v in enumerate(vals))
    out.append(f'<polyline class="line" points="{coords}"/>')
    dec = _chart_dec(chart)
    texts = [_value_text(p, unit, dec) for p in pts]
    xs, ys = [x(i) for i in range(n)], [y(v) for v in vals]
    for i, (p, v) in enumerate(zip(pts, vals)):
        out.append(f'<circle class="dot" cx="{_f(x(i))}" cy="{_f(y(v))}" r="3.6"/>')
        out.append(f'<text class="val" x="{_f(x(i))}" y="{_f(_label_y(i, xs, ys, texts[i], top, top + ph))}" '
                   f'text-anchor="middle">{esc(texts[i])}</text>')
        out.append(f'<text x="{_f(x(i))}" y="{height - 14}" text-anchor="middle">{esc(p.get("period"))}</text>')
    out.append("</svg>")
    return "".join(out), not (lo <= 0 <= hi)


def _label_w(text) -> float:
    """Ancho estimado (px del viewBox) de una etiqueta de valor en negrita de 11 px; ligeramente generoso. Se usa solo para que
    ninguna etiqueta quede recortada por el borde del SVG (M5: cifras extremas)."""
    w = 0.0
    for ch in str(text):
        w += 6.4 if ch.isdigit() else 3.4 if ch in ".,;:\u202f\u00a0 " else 8.0 if ch.isupper() else 6.6
    return w * 1.04


def _svg_bars(chart, title, horizontal: bool, extra=0) -> tuple:
    c = chart["content"]
    pts, unit = _points(chart), c.get("unit")
    vals = [nf.parse_decimal(p["value"]) for p in pts]
    lo, hi, ticks = nice_ticks(min(vals), max(vals), include_zero=True)
    periods_vary = len({p.get("period") for p in pts}) > 1
    n = len(pts)
    dec = _chart_dec(chart)
    height = figure_svg_height(c) + (0 if horizontal else extra)
    out = [_svg_open(chart, title, height), f'<text class="unit" x="6" y="14">{esc(unit)}</text>']
    if not horizontal:
        left, right, top, bottom = 50, 14, 30, 40
        pw, ph = W - left - right, height - top - bottom
        def yy(v):
            return top + ph - (float(v - lo) / float(hi - lo)) * ph
        for t in ticks:
            out.append(f'<line class="grid" x1="{left}" x2="{W - right}" y1="{_f(yy(t))}" y2="{_f(yy(t))}"/>')
            out.append(f'<text class="tick" data-gen="tick" x="{left - 6}" y="{_f(yy(t) + 3.5)}" '
                       f'text-anchor="end">{esc(_tick_label(t))}</text>')
        slot = pw / n
        for i, (p, v) in enumerate(zip(pts, vals)):
            bw = slot * 0.58
            x0 = left + slot * i + (slot - bw) / 2
            y0, y1 = yy(Decimal(0)), yy(v)
            out.append(f'<rect class="bar" x="{_f(x0)}" y="{_f(min(y0, y1))}" width="{_f(bw)}" '
                       f'height="{_f(abs(y0 - y1))}"/>')
            vt = _value_text(p, unit, dec)
            half = _label_w(vt) / 2 + 2
            cx = min(max(x0 + bw / 2, half), W - half)   # nunca fuera del SVG (solo cambia con etiquetas anchas)
            out.append(f'<text class="val" x="{_f(cx)}" y="{_f(min(y0, y1) - 5)}" text-anchor="middle">'
                       f'{esc(vt)}</text>')
            out.append(_tspans(_wrap(_cat_label(p, periods_vary), 18), x0 + bw / 2, height - 20, "middle"))
        out.append(f'<line class="axis" x1="{left}" x2="{W - right}" y1="{_f(yy(Decimal(0)))}" '
                   f'y2="{_f(yy(Decimal(0)))}"/>')
    else:
        left, right, top, bottom = 150, 54, 24, 28
        wide = max(_label_w(_value_text(p, unit, dec)) for p in pts)
        while right < 330 and any(left + (float(max(v, Decimal(0)) - lo) / float(hi - lo)) * (W - left - right) + 5 + wide > W - 3 for v in vals):
            right += 4   # etiquetas anchas (cifras extremas): se reserva margen a la derecha en vez de recortarlas
        pw, ph = W - left - right, height - top - bottom
        def xx(v):
            return left + (float(v - lo) / float(hi - lo)) * pw
        for t in ticks:
            out.append(f'<line class="grid" x1="{_f(xx(t))}" x2="{_f(xx(t))}" y1="{top}" y2="{top + ph}"/>')
            out.append(f'<text class="tick" data-gen="tick" x="{_f(xx(t))}" y="{height - 10}" text-anchor="middle">'
                       f'{esc(_tick_label(t))}</text>')
        slot = ph / n
        for i, (p, v) in enumerate(zip(pts, vals)):
            bh = slot * 0.6
            y0 = top + slot * i + (slot - bh) / 2
            x0, x1 = xx(Decimal(0)), xx(v)
            out.append(f'<rect class="bar" x="{_f(min(x0, x1))}" y="{_f(y0)}" width="{_f(abs(x1 - x0))}" '
                       f'height="{_f(bh)}"/>')
            lines = _wrap(_cat_label(p, periods_vary), 24)
            out.append(_tspans(lines, left - 8, y0 + bh / 2 + 3.5 - (6.25 if len(lines) > 1 else 0), "end"))
            out.append(f'<text class="val" x="{_f(max(x0, x1) + 5)}" y="{_f(y0 + bh / 2 + 3.5)}">'
                       f'{esc(_value_text(p, unit, dec))}</text>')
        out.append(f'<line class="axis" x1="{_f(xx(Decimal(0)))}" x2="{_f(xx(Decimal(0)))}" y1="{top}" y2="{top + ph}"/>')
    out.append("</svg>")
    return "".join(out), False


def _svg_proportional(chart, title) -> tuple:
    c = chart["content"]
    pts, unit = _points(chart), c.get("unit")
    vals = [nf.parse_decimal(p["value"]) for p in pts]
    if any(v < 0 for v in vals):
        raise LayoutError("LAY-CHART-PROPORTIONAL-NEGATIVE", f"valores negativos en composición: {chart.get('id')}")
    total = sum(vals) or Decimal(1)
    dec = _chart_dec(chart)
    left, width, top = 8, W - 16, 22
    height = figure_svg_height(c)
    out = [_svg_open(chart, title, height), f'<text class="unit" x="{left}" y="14">{esc(unit)}</text>']
    cursor = Decimal(0)
    for i, (p, v) in enumerate(zip(pts, vals)):
        x0 = left + float(cursor / total) * width
        w = float(v / total) * width
        out.append(f'<rect class="seg{i % 6}" x="{_f(x0)}" y="{top}" width="{_f(w)}" height="30"/>')
        cursor += v
    out.append(f'<rect x="{left}" y="{top}" width="{width}" height="30" fill="none" stroke="{_tok("heading")}" stroke-width="1"/>')
    row_h = 24
    for i, p in enumerate(pts):
        yy = 76 + i * row_h
        out.append(f'<rect class="seg{i % 6} swatch" x="{left}" y="{yy - 11}" width="14" height="14"/>')
        out.append(f'<text x="{left + 22}" y="{yy}">{esc(p.get("label"))}</text>')
        out.append(f'<text class="val" x="{left + 270}" y="{yy}">{esc(_q(p["value"], unit, dec=dec))}</text>')
    out.append("</svg>")
    return "".join(out), False


def _calc_state_text(total: dict, ctx) -> tuple:
    """(texto, es_problema): estado de cálculo del total **tal como lo entrega el modelo**. No recalcula."""
    value, unit = total.get("value"), total.get("unit")
    head = LABELS["total_declared"]
    if value is not None and unit:
        head += f": {_q(value, unit)}"
    if total.get("derivation_id") and _audit():
        head += f" ({total['derivation_id']})"
    status = total.get("calculation_status")
    state = LABELS["calc_state"]
    if status in CALC_LABELS:
        text = CALC_LABELS[status].lower()
        ind = ctx.indicators.get(total.get("derivation_id")) or {}
        if status in ("ROUNDED_MATCH", "MISMATCH") and ind.get("declared") is not None and ind.get("computed") is not None:
            nd = npol.note_decimals(ind["declared"], ind["computed"], _PRES.decimals_for([(ind["declared"], unit, None)]))
            text += (f" ({LABELS['declared'].lower()}: {_q(ind['declared'], unit, dec=nd)}; "
                     f"{LABELS['recalc'].lower()}: {_q(ind['computed'], unit, dec=nd)})")
        if status == "MISMATCH":
            text += f": {LABELS['total_not_confirmed']}"
        return f"{head}. {state}: {text}.", status == "MISMATCH"
    if status == "NOT_APPLICABLE":
        return f"{head}. {state}: {LABELS['calc_not_applicable']}.", False
    if status in (None, ""):
        return f"{head}. {state}: {LABELS['calc_not_reported']}.", False
    return f"{head}. {state}: {LABELS['calc_unrecognized']} ({status}).", False


def _figure_key(b, ctx, adjusted) -> str:
    """Notas **visibles** bajo la figura: período (si el eje no lo muestra), eje no nulo y estado del total."""
    c = b.get("content") or {}
    items = []
    if "period" in figure_key_items_for(c):
        periods = []
        for p in c.get("points") or []:
            if p.get("period") and p["period"] not in periods:
                periods.append(p["period"])
        label = LABELS["period_many"] if len(periods) > 1 else LABELS["period_one"]
        items.append(f'<span class="k-period" data-key="period"><b>{esc(label)}:</b> {esc(", ".join(periods))}.</span>')
    if adjusted:
        items.append(f'<span class="k-axis" data-key="axis">{esc(LABELS["axis_not_zero"])}</span>')
    if c.get("total"):
        text, bad = _calc_state_text(c["total"], ctx)
        status = c["total"].get("calculation_status")
        cls = "k-calc k-calc-bad" if bad else "k-calc"
        items.append(f'<span class="{cls}" data-key="calc" data-calc-status="{esc(status)}">{esc(text)}</span>')
    return f'<p class="fkey">{"".join(items)}</p>' if items else ""


def _r_chart(b, ctx):
    c = b.get("content") or {}
    number = ctx.fig_no.get(b["id"], 0)
    title_block = ctx.blocks.get(ctx.title_of.get(b["id"])) if ctx.title_of.get(b["id"]) else None
    title = (title_block.get("content") or {}).get("text") if title_block else GOALS.get(c.get("communicative_goal"), "Figura")
    kind = c.get("suggested_type")
    if kind == "line":
        svg, adjusted = _svg_line(b, title, _figure_boost(b, ctx))
        value_axis = ((c.get("axes") or {}).get("value_axis") or {})
        adjusted = adjusted and value_axis.get("adjusted_range_must_be_identified", True)
    elif kind == "bar":
        svg, adjusted = _svg_bars(b, title, horizontal=(c.get("orientation") == "horizontal"), extra=_figure_boost(b, ctx))
    elif kind == "proportional":
        svg, adjusted = _svg_proportional(b, title)
    else:
        raise LayoutError("LAY-CHART-TYPE", f"tipo de figura no soportado: {kind}")
    # Fuente: referencias del bloque y del hallazgo-título que pertenezcan a una fuente.
    ev = list(b.get("evidence") or []) + list((title_block or {}).get("evidence") or [])
    sids = []
    for e in ev:
        for sid in ctx.ref_source.get(e, []):
            if sid not in sids:
                sids.append(sid)
    src_page = next((ctx.page_of_section[s["id"]] for s in ctx.sem["sections"]
                     if s.get("role") == "sources_annexes" and s["id"] in ctx.page_of_section), None)
    if isinstance(c.get("sources"), list) and "data_without_source" in c and (c["sources"] or c["data_without_source"]):
        names = []
        for sref in c["sources"]:
            stitle = ctx.sources.get(sref.get("id"), {}).get("title") or sref.get("id")
            names.append(f'{sref["id"]} · {stitle}' if _audit() else str(stitle))
        src = "; ".join(names) if names else LABELS["source_none"]
        if names:
            src += f' ({LABELS["source_declared"]})'
        if c["data_without_source"]:
            labels = {p.get("data_id"): p.get("label") for p in c.get("points") or []}
            miss = ", ".join(str(labels.get(d) or d) for d in c["data_without_source"])
            src += f'. {LABELS["data_without_source"]}: {miss}'
    elif sids:
        src = "; ".join(f'{sid} {ctx.sources.get(sid, {}).get("title", "")}'.strip() for sid in sids)
    elif src_page is not None:
        src = f'{LABELS["sources_unlinked"]} (p. {src_page})'
    else:
        src = LABELS["sources_unlinked"]
    notes = []
    key = _figure_key(b, ctx, adjusted)
    for w in c.get("warnings") or []:
        notes.append(str(w.get("message", "")))
    absorbed_blocks = [ctx.blocks[a["block_id"]] for a in ctx.plan.get("absorbed", []) if a["into"] == b["id"]]
    extra_lims = [l for ab in absorbed_blocks for l in ab.get("limitations") or []]
    state = b.get("evidence_state")
    fig_attrs = _attrs(b)
    html = [f'<figure class="fig" id="fig-{number}" {fig_attrs} data-figure-no="{number}">',
            f'<figcaption><span data-gen="label">{esc(LABELS["figure"])} {number}.</span> {esc(title)}</figcaption>',
            svg, key,
            f'<p class="fnote">{esc(LABELS["source"])}: {esc(src)}. {_badge(state)}'
            f'{(" " + _lead(LABELS["note"], " ".join(notes))) if notes else ""} {_refs(b.get("evidence"))}</p>',
            _limitations(b, ctx, extra=extra_lims, skip_calc=True), "</figure>"]
    if (c.get("total") or c.get("excluded_data")) and (c.get("tabular_alternative") or {}).get("rows"):
        tab = c["tabular_alternative"]
        tot = c.get("total") or {}
        decs = _dec_map([(r.get("value"), r.get("unit")) for r in tab["rows"]] + ([(tot.get("value"), tot.get("unit"))] if tot else []))
        html.append(_table_html(tab["columns"], tab["rows"], ctx, decs=decs,
                                caption=f'Datos de la figura <span data-gen="label">{number}</span>',
                                block_attrs=f'data-block-id="{esc(b["id"])}.table" data-type="figure_table"',
                                total=_total_row(b, tab["columns"], decs)))
    return "".join(html)


def _r_methodology(b, ctx):
    c = b.get("content") or {}
    steps = "".join(f'<li data-step-id="{esc(s.get("id"))}">{esc(s.get("text") if _audit() else (s.get("reader_text") or s.get("text")))}</li>'
                    for s in c.get("steps") or [])
    conv = c.get("calculation_conventions") or {}
    oper = (conv.get("operand_order") or {})
    ordered = [k for k, v in (oper.get("operations") or {}).items() if v.get("ordered")]
    rounding = conv.get("rounding") or {}
    parts = [f'<h3>{esc(LABELS["method_conventions"])}</h3><ul class="lims">']
    if oper.get("source"):
        if _audit():
            parts.append(f'<li>{esc(LABELS["method_operands"])}: {esc(oper["source"])}. '
                         f'Operaciones con orden: {esc(", ".join(ordered))}.</li>')
        else:  # D-02: sin nombres de herramientas, de campos ni de operaciones internas
            names = ", ".join(OP_NAMES.get(o, o) for o in ordered)
            parts.append(f'<li>{esc(LABELS["method_operands"])}: {esc(LABELS["method_operands_reader"])} '
                         f'{esc(LABELS["method_ordered_ops"])}: {esc(names)}.</li>')
    if rounding.get("mode"):
        parts.append(f'<li>{esc(LABELS["method_rounding"])}: {esc(rounding["mode"])} {esc(LABELS["method_decimals"])}.</li>')
    parts.append(f'<li>{esc(LABELS["method_diff"])}</li>')
    if c.get("evidence_verification_performed") is False:
        parts.append(f'<li>{esc(LABELS["status_no_verification"])}</li>')
    parts.append("</ul>")
    return f'<div {_attrs(b)}><ol class="steps">{steps}</ol>{"".join(parts)}</div>'


def _r_bullet_list(b, ctx):
    items = []
    for it in (b.get("content") or {}).get("items") or []:
        items.append(f'<li data-item-id="{esc(it.get("id"))}">{esc(it.get("text"))} {_refs(it.get("element_ids"))}</li>')
    return f'<div {_attrs(b)}><h3>{esc(LABELS["limitations_title"])}</h3><ul class="lims">{"".join(items)}</ul></div>'


def _r_note(b, ctx):
    c = b.get("content") or {}
    title = LABELS["assumptions"] if c.get("kind") == "assumptions_unconfirmed" else "Nota"
    if c.get("kind") == "figures_not_proposed":  # SEM-09: motivo comprensible para el lector; códigos e ids solo en auditoría
        title = LABELS["figures_not_proposed"]
        if _audit() and c.get("entries"):
            items = "".join(f'<li>{esc(e.get("message"))} Datos afectados: {esc(", ".join(e.get("data_ids") or []))}. '
                            f'<span class="meta">({esc(e.get("code"))})</span></li>' for e in c["entries"])
            return (f'<div class="panel" {_attrs(b)}><h3>{esc(title)}</h3><ul>{items}</ul>{_limitations(b, ctx)}</div>')
    items = "".join(f"<li>{esc(i)}</li>" for i in c.get("items") or [])
    return (f'<div class="panel" {_attrs(b)}><h3>{esc(title)}</h3><ul>{items}</ul>'
            f'{_limitations(b, ctx)}</div>')


def _r_source_reference(b, ctx):
    c = b.get("content") or {}
    prov = c.get("provenance") or {}
    perms = c.get("permissions") or {}
    head = f'<b>{esc(c.get("id"))}</b> · {esc(c.get("title"))}' if _audit() else f'<b>{esc(c.get("title") or c.get("id"))}</b>'
    bits = [f'{head} ({esc(SOURCE_KINDS.get(c.get("kind"), c.get("kind")))})']
    who = prov.get("publisher") or prov.get("author")
    meta = []
    if who:
        meta.append(f'{LABELS["publisher"]}: {who}')
    if prov.get("origin"):
        meta.append(f'{LABELS["origin"]}: {prov["origin"]}')
    if c.get("date"):
        meta.append(f'{LABELS["date"]}: {c["date"]}')
    if c.get("sensitivity"):
        meta.append(f'{LABELS["sensitivity"]}: {c["sensitivity"] if _audit() else SENSITIVITIES.get(c["sensitivity"], c["sensitivity"])}')
    perm = (f'{LABELS["permissions"]}: {LABELS["perm_internal"]} {PERM_STATES.get(perms.get("internal_analysis"), "desconocido")}; '
            f'{LABELS["perm_excerpt"]} {PERM_STATES.get(perms.get("excerpt_inclusion"), "desconocido")}; '
            f'{LABELS["perm_redistribution"]} {PERM_STATES.get(perms.get("redistribution"), "desconocido")}')
    return (f'<div class="src" {_attrs(b)}>{bits[0]}<br><span class="meta">{esc(" · ".join(meta))}<br>'
            f'{esc(perm)} {_badge(c.get("traceability_status"))}</span>{_limitations(b, ctx)}</div>')

# --------------------------------------------------- benchmark (candidato C, M3 [EXPERIMENTAL])
BM_TEXT = {
    "entity": "Entidad del informe", "next_superior": "Comparable inmediato superior", "next_inferior": "Comparable inmediato inferior",
    "leader": "Líder del universo", "leader_nopol": "Mayor valor del universo comparable",
    "rank": "Posición", "of": "de", "comparables": "comparables", "tie": "empate",
    "relative": "relativa", "no_source": "entradas sin fuente enlazada (dato solo declarado)",
    "diff": "Diferencia frente a la entidad", "declared": "Comparador declarado", "proposal": "Propuesta (no declarada)",
    "not_adjacent": "Vecino inmediato calculado", "ambiguous": "Empate entre", "needs_decl": "requiere declaración",
    "na_first": "No aplica: la entidad ocupa el primer lugar", "na_last": "No aplica: la entidad ocupa el último lugar",
    "not_computed": "No calculado: universo comparable insuficiente o entidad no comparable", "error": "No válido: ver advertencias",
    "col_pos": "Pos.", "col_entity": "Entidad", "col_value": "Valor", "col_period": "Período", "col_role": "Rol / estado",
    "role_entity": "Entidad", "excluded": "Excluida", "no_data": "sin dato",
    "r_INCOMPATIBLE_UNIT": "unidad distinta", "r_INCOMPATIBLE_PERIOD": "período distinto", "r_INCOMPATIBLE_METHODOLOGY": "metodología distinta",
    "r_METHODOLOGY_NOT_DECLARED": "metodología no declarada", "r_MISSING_VALUE": "sin dato",
    "criteria": "Criterios de inclusión", "same_unit": "misma unidad", "same_period": "mismo período", "same_method": "misma metodología",
    "order_desc": "Orden: de mayor a menor valor", "order_desc_pol": "Orden: de mayor a menor valor (mayor es mejor, polaridad declarada)",
    "order_asc_pol": "Orden: de menor a mayor valor (menor es mejor, polaridad declarada)",
    "order_nopol": "sin polaridad declarada: el orden es por valor y no es un juicio de calidad",
    "universe": "Universo completo", "selection": "Selección de comparadores: declarada en la configuración del benchmark",
    "unverified": "Valores declarados en la configuración del benchmark; no verificados ni sometidos a la cadena de evidencia",
    "status_needs": "Comparadores pendientes de declaración: lo mostrado es una propuesta, no una elección",
    "status_insufficient": "Universo comparable insuficiente: no se calculan posiciones relativas",
    "indicator": "Indicador", "unit": "Unidad", "period": "Período", "method": "Metodología",
}


def _bm_fmt(value, unit, dec=None, var=False):
    try:
        return _q(value, unit, dec=dec, var=var)
    except LayoutError:
        return BM_TEXT["no_data"]


def _bm_diff(ent_v, other_v, unit, dec):
    try:
        a, b = Decimal(str(ent_v)), Decimal(str(other_v))
    except (InvalidOperation, ValueError):
        return ""
    d = b - a
    family = npol.family_of(unit, _PRES.unit_families)
    # la diferencia absoluta entre porcentajes son puntos porcentuales, no un porcentaje (CER-MACRO-02)
    txt = _bm_fmt(format(d, "f"), "pp" if family == "percent" else unit, dec, var=True)
    if a > 0 and family not in ("pp", "pb"):  # sin base positiva la variación relativa no tiene lectura clara
        pct = (d / a * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        sign = "+" if pct > 0 else ("\u2212" if pct < 0 else "")
        label = f"{BM_TEXT['relative']}: " if family == "percent" else ""
        txt += f" ({label}{sign}{_nd(format(abs(pct), 'f'), 1)}\u00a0%)"
    return txt


def _r_benchmark(b, ctx):
    r = b.get("content") or {}
    m, ents, roles = r["metric"], r["entries"], r["roles"]
    by_id = {e["id"]: e for e in ents}
    comp = [e for e in ents if e["status"] == "comparable"]
    dec = _PRES.decimals_for([(e["value"], m["unit"], None) for e in comp]) if comp else None
    ent = by_id.get(r["entity"])
    pol = m.get("polarity")
    cards = []

    def card(title, name, value, extra, tag, cls=""):
        return (f'<div class="bm-card {cls}"><div class="bm-ct">{esc(title)}</div><div class="bm-cn">{esc(name)}</div>'
                f'<div class="bm-cv">{esc(value)}</div>{extra}<div class="bm-tag">{esc(tag)}</div></div>')
    if ent is not None and ent["status"] == "comparable":
        pos = f'{BM_TEXT["rank"]} {ent["rank"]} {BM_TEXT["of"]} {len(comp)} {BM_TEXT["comparables"]}' + (f' ({BM_TEXT["tie"]})' if ent["tie_with"] else "")
        cards.append(card(BM_TEXT["entity"], ent["name"], _bm_fmt(ent["value"], m["unit"], dec), f'<div class="sub">{esc(pos)}</div>', BM_TEXT["declared"], "bm-ent"))
    placed = {ent["id"]: 0} if cards else {}
    for role in ("next_superior", "next_inferior", "leader"):
        info = roles.get(role) or {}
        title = BM_TEXT[role] if role != "leader" else BM_TEXT["leader" if pol else "leader_nopol"]
        st, rid = info.get("status"), info.get("id")
        if st in ("DECLARED", "DECLARED_NOT_ADJACENT", "COMPUTED") and rid in by_id:
            o = by_id[rid]
            extra = ""
            if ent is not None and rid != ent["id"] and ent["status"] == "comparable":
                extra += f'<div class="sub">{esc(BM_TEXT["diff"])}: {esc(_bm_diff(ent["value"], o["value"], m["unit"], dec))}</div>'
            if st == "DECLARED_NOT_ADJACENT":
                alt = info.get("computed_id") or ", ".join(info.get("computed_candidates") or [])
                extra += f'<div class="sub">{esc(BM_TEXT["not_adjacent"])}: {esc(by_id[alt]["name"] if alt in by_id else alt)}</div>'
            if ent is not None and rid == ent["id"]:
                extra += f'<div class="sub">{esc(BM_TEXT["entity"])}</div>'
            if rid in placed:
                i = placed[rid]
                tag = BM_TEXT["proposal"] if st == "COMPUTED" else BM_TEXT["declared"]
                label = f' · {esc(title)} ({esc(tag)})'
                cards[i] = cards[i].replace("</div>", label + "</div>", 1)
                if st == "DECLARED_NOT_ADJACENT":
                    cards[i] = cards[i][:-6] + extra + "</div>"
                continue
            placed[rid] = len(cards)
            cards.append(card(title, o["name"], _bm_fmt(o["value"], m["unit"], dec), extra, BM_TEXT["proposal"] if st == "COMPUTED" else BM_TEXT["declared"],
                              "bm-prop" if st == "COMPUTED" else ""))
        elif st == "AMBIGUOUS":
            group = tuple(sorted(info["candidates"]))
            if group in placed:
                i = placed[group]
                cards[i] = cards[i].replace("</div>", f" · {esc(title)}</div>", 1)
                continue
            placed[group] = len(cards)
            names = ", ".join(by_id[c]["name"] for c in info["candidates"] if c in by_id)
            cards.append(card(title, f'{BM_TEXT["ambiguous"]} {names}', "—", "", BM_TEXT["needs_decl"], "bm-prop"))
        elif st == "NOT_APPLICABLE":
            cards.append(card(title, BM_TEXT["na_first"] if role == "next_superior" else BM_TEXT["na_last"], "—", "", "", "bm-na"))
        else:
            cards.append(card(title, BM_TEXT["error"] if st == "ERROR" else BM_TEXT["not_computed"], "—", "", "", "bm-na"))
    rows = []
    order = sorted(comp, key=lambda e: (e["rank"], e["id"])) + [e for e in ents if e["status"] != "comparable"]
    for e in order:
        if e["status"] == "comparable":
            pos = f'{e["rank"]}' + ("=" if e["tie_with"] else "")
            val = _bm_fmt(e["value"], m["unit"], dec)
            tags = [BM_TEXT["role_entity"]] if e["id"] == r["entity"] else []
            tags += [BM_TEXT[k] if k != "leader" else BM_TEXT["leader" if pol else "leader_nopol"] for k in e["roles"] if k != "entity"]
            state = " · ".join(tags)
        else:
            pos = "—"
            val = _bm_fmt(e["value"], e["unit"] or m["unit"]) if e["value"] not in (None, "") else BM_TEXT["no_data"]
            state = f'{BM_TEXT["excluded"]}: ' + ", ".join(BM_TEXT.get("r_" + x, x) for x in e["reasons"])
        cls = ' class="bm-ent-row"' if e["id"] == r["entity"] else (' class="bm-ex"' if e["status"] != "comparable" else "")
        rows.append(f'<tr{cls} data-bm-entry="{esc(e["id"])}" data-bm-status="{esc(e["status"])}"><td class="num">{esc(pos)}</td><td>{esc(e["name"])}</td>'
                    f'<td class="num">{esc(val)}</td><td>{esc(e["period"] or m["period"])}</td><td>{esc(state)}</td></tr>')
    asc = r.get("ordering") == "value_ascending"
    order_txt = BM_TEXT["order_asc_pol"] if asc else (BM_TEXT["order_desc_pol"] if pol else BM_TEXT["order_desc"])
    crit = [BM_TEXT["same_unit"] + f' ({m["unit"]})', BM_TEXT["same_period"] + f' ({m["period"]})']
    if m.get("methodology"):
        crit.append(BM_TEXT["same_method"] + f' ({m["methodology"]})')
    notes = [f'{BM_TEXT["criteria"]}: {", ".join(crit)}. {order_txt}' + ("" if pol else f'; {BM_TEXT["order_nopol"]}') + ".",
             BM_TEXT["selection"] + ".", BM_TEXT["unverified"] + "."]
    unsourced = sum(1 for f in r["findings"] if f["code"] == "BMK-NO-SOURCE")
    if unsourced:
        notes.append(f'{_count(unsourced)} {BM_TEXT["of"]} {_count(len(ents))} {BM_TEXT["no_source"]}.')
    if r["status"] == "NEEDS_DECISION":
        notes.append(BM_TEXT["status_needs"] + ".")
    if r["status"] == "INSUFFICIENT":
        notes.append(BM_TEXT["status_insufficient"] + ".")
    warn = "".join(f'<li data-code="{esc(f["code"])}">{esc(f["message"])}</li>' for f in r["findings"] if f["severity"] == "WARNING" and f["code"] != "BMK-NO-SOURCE")
    head = (f'<p class="bm-m"><b>{esc(BM_TEXT["indicator"])}:</b> {esc(m["label"])} · {esc(BM_TEXT["unit"])}: {esc(m["unit"])} · '
            f'{esc(BM_TEXT["period"])}: {esc(m["period"])}</p>')
    return (f'<div class="bm" {_attrs(b)} data-bm-status="{esc(r["status"])}">{head}<div class="bm-cards">{"".join(cards)}</div>'
            f'<table class="bm-t" data-bm-universe="{len(ents)}"><caption>{esc(BM_TEXT["universe"])} ({len(ents)})</caption><thead><tr>'
            f'<th scope="col" class="num">{esc(BM_TEXT["col_pos"])}</th><th scope="col">{esc(BM_TEXT["col_entity"])}</th><th scope="col" class="num">{esc(BM_TEXT["col_value"])}</th>'
            f'<th scope="col">{esc(BM_TEXT["col_period"])}</th><th scope="col">{esc(BM_TEXT["col_role"])}</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
            + (f'<ul class="lims bm-w">{warn}</ul>' if warn else "") + f'<p class="fnote bm-n">{esc(" ".join(notes))}</p></div>')


RENDERERS = {
    "benchmark": _r_benchmark,
    "heading": _r_heading, "paragraph": _r_paragraph, "finding": lambda b, c: _r_text_block(b, c, "finding"),
    "callout": _r_callout, "recommendation": _r_recommendation, "metric_group": _r_metric_group,
    "metric": _r_metric, "table": _r_table, "chart_spec": _r_chart, "methodology": _r_methodology,
    "bullet_list": _r_bullet_list, "note": _r_note, "source_reference": _r_source_reference,
}


# -------------------------------------------------------------------- páginas

def _approved(sem: dict) -> bool:
    return ((sem.get("readiness") or {}).get("human_approval") or {}).get("approved") is True


def _running(sem, n, total) -> tuple:
    rep = sem["report"]
    left = f'{rep.get("organization") or ""} · {(rep.get("period") or {}).get("label") or ""}'.strip(" ·")
    tag = LABELS["running_tag"] if rep.get("synthetic") else ""
    head = f'<div class="run"><span>{esc(left)}</span><span>{esc(tag)}</span></div>'
    foot_left = " · ".join(x for x in (_PRES.footer_text or "", LABELS["badge_synthetic"] if rep.get("synthetic") else "",
                                      LABELS["badge_approval_recorded"] if _approved(sem) else LABELS["foot_not_approved"]) if x)
    foot = (f'<div class="foot"><span>{esc(foot_left)}</span><span data-gen="folio">'
            f'{esc(LABELS["page"])} {n} {esc(LABELS["folio_of"])} {total}</span></div>')
    return head, foot


def _cover(sem, ctx) -> str:
    rep = sem["report"]
    tags = []
    if rep.get("synthetic"):
        tags.append(f'<span class="tag">{esc(LABELS["badge_synthetic"])}</span>')
    if _approved(sem):
        tags.append(f'<span class="tag">{esc(LABELS["badge_approval_recorded"])}</span>')
    else:
        tags.append(f'<span class="tag na">{esc(LABELS["badge_not_approved_long"])}</span>')
    rows = []
    for key, val in ((LABELS["cover_period"], (rep.get("period") or {}).get("label")),
                     (LABELS["cover_audience"], rep.get("audience")),
                     (LABELS["cover_confidentiality"], CONFIDENTIALITY.get(rep.get("confidentiality"), rep.get("confidentiality"))),
                     (LABELS["cover_purpose"], rep.get("purpose")),
                     (LABELS["cover_issue_date"], _PRES.issue_date), (LABELS["cover_version"], _PRES.version)):
        if val:
            rows.append(f"<dt>{esc(key)}</dt><dd>{esc(val)}</dd>")
    return (f'<section class="page cover" id="PG-01" data-page="1" data-kind="cover">'
            f'{_logo_img(_ID)}<div class="rule"></div><div>{"".join(tags)}</div>'
            f'<h1>{esc(rep.get("title"))}</h1><div class="org">{esc(rep.get("organization"))}</div>'
            f'<dl>{"".join(rows)}</dl></section>')


def _count(n) -> str:
    return _n(str(n)) if isinstance(n, int) and not isinstance(n, bool) else esc(n)


def _index(sem, plan, ctx, page=None) -> str:
    """Índice. `page` (solo candidato C, índices largos): página de índice con su tramo `toc_chunk` y si lleva los paneles."""
    n = page["n"] if page else 2
    head, foot = _running(sem, n, ctx.total_pages)
    toc = []
    chunk = page.get("toc_chunk") if page else None
    for item in (plan["toc"][chunk[0]:chunk[1]] if chunk else plan["toc"]):
        toc.append(f'<li><a href="#PG-{item["page"]:02d}">{esc(item["title"])}</a><span class="dots"></span>'
                   f'<span data-gen="toc-page">{item["page"]}</span></li>')
    readiness = sem.get("readiness") or {}
    tr, ca = readiness.get("traceability") or {}, readiness.get("calculations") or {}
    trs = tr.get("by_status") or {}
    cas = ca.get("by_status") or {}
    status_items = []
    if tr:
        parts = ", ".join(f'{STATE_LABELS.get(k, k).lower()}: {_count(trs[k])}' for k in
                          ("TRACEABLE", "INSUFFICIENT", "CONFLICTING", "PENDING") if k in trs and trs[k])
        status_items.append(f'<li>{esc(LABELS["status_trace"])}: {esc(STATE_WORDS.get(tr.get("state"), tr.get("state")))}'
                            f'{(" (" + esc(parts) + ")") if parts else ""}.</li>')
    if ca:
        parts = ", ".join(f'{CALC_LABELS[k].lower()}: {_count(cas[k])}' for k in
                          ("EXACT_MATCH", "ROUNDED_MATCH", "MISMATCH") if k in cas and cas[k])
        status_items.append(f'<li>{esc(LABELS["status_calc"])}: {esc(STATE_WORDS.get(ca.get("state"), ca.get("state")))}'
                            f'{(" (" + esc(parts) + ")") if parts else ""}.</li>')
    status_items.append(f'<li>{esc(LABELS["status_approval"])}: {esc(LABELS["status_approval_text"])}</li>')
    status_items.append(f'<li>{esc(LABELS["status_no_verification"])}</li>')
    legend = "".join(f"<li>{_badge(k)} {esc(v)}</li>" for k, v in LEGEND)
    panels = (f'<div class="panel"><h3>{esc(LABELS["status_title"])}</h3><ul>{"".join(status_items)}</ul></div>'
              f'<div class="panel"><h3>{esc(LABELS["legend_title"])}</h3><ul>{legend}</ul></div>') if (page is None or page.get("toc_panels", True)) else ""
    cont = f' <span class="meta">({esc(LABELS["continued"])})</span>' if page and chunk and chunk[0] > 0 else ""
    return (f'<section class="page" id="PG-{n:02d}" data-page="{n}" data-kind="index">{head}<div class="body">'
            f'<h2>{esc(LABELS["index_title"])}{cont}</h2><ul class="toc">{"".join(toc)}</ul>'
            f'{panels}'
            f'</div>{foot}</section>')


def _content_page(sem, plan, ctx, page) -> str:
    head, foot = _running(sem, page["n"], ctx.total_pages)
    parts = []
    for sid in page["section_ids"]:
        sec = ctx.sections[sid]
        inner = []
        for blk in sec["blocks"]:
            if blk["id"] in ctx.absorbed or blk["id"] not in page["block_ids"]:
                continue
            inner.append(RENDERERS[blk["type"]](blk, ctx))
        parts.append(f'<div class="sec" id="{esc(sid)}" data-section-id="{esc(sid)}" '
                     f'data-role="{esc(sec.get("role") or "")}">{"".join(inner)}</div>')
    colophon = (f'<p class="colophon">{esc(LABELS["colophon"] if _audit() else LABELS["colophon_reader"])}</p>'
                if page.get("colophon") else "")
    patterns = " ".join(page.get("pattern_ids") or [])
    return (f'<section class="page" id="{esc(page["id"])}" data-page="{page["n"]}" data-kind="{esc(page["kind"])}" '
            f'data-patterns="{esc(patterns)}" data-sections="{esc(" ".join(page["section_ids"]))}">'
            f'{head}<div class="body">{"".join(parts)}{colophon}</div>{foot}</section>')


def render_html(sem: dict, plan: dict, presentation=None, identity=None, editorial=None, photos=None) -> str:
    """HTML multipágina determinista a partir del modelo semántico, su plan, la presentación (opcional, FUNC-05.6) y la
    identidad corporativa resuelta (opcional, ID-01). La identidad solo cambia la apariencia, nunca el contenido."""
    global _PRES, _ID, _ED, _PH
    previous, previous_id, previous_ed, previous_ph = _PRES, _ID, _ED, _PH
    _PRES = presentation if presentation is not None else npol.default_presentation()
    _ID = identity if (identity is not None and not identity.empty) else None
    _ED = editorial  # ID-02 [EXPERIMENTAL]: estilo editorial (`editorial.STYLES[...]`); None = motor anterior
    _PH = photos if editorial is not None else None
    try:
        return _render_html(sem, plan)
    finally:
        _PRES, _ID, _ED, _PH = previous, previous_id, previous_ed, previous_ph


def _render_html(sem: dict, plan: dict) -> str:
    if not isinstance(plan, dict) or not plan.get("pages"):
        raise LayoutError("LAY-PLAN", "plan de maquetación inválido")
    ctx = _Ctx(sem, plan)
    if _ED is not None:
        import editorial as _editorial  # ID-02: importación diferida (editorial importa este módulo)
        return _editorial.render_document(sys.modules[__name__], sem, plan, ctx, _ED, _PH)
    out = []
    for page in plan["pages"]:
        if page["kind"] == "cover":
            out.append(_cover(sem, ctx))
        elif page["kind"] == "index":
            out.append(_index(sem, plan, ctx))
        else:
            out.append(_content_page(sem, plan, ctx, page))
    lang = "es-CL"
    title = sem["report"].get("title") or "Informe"
    return ("<!DOCTYPE html>\n"
            f'<html lang="{lang}" data-layout="FUNC-05.6" data-layout-version="{LAYOUT_VERSION}">\n'
            f'<head><meta charset="utf-8"><title>{esc(title)}</title>'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"{_identity_meta(_ID)}"
            f"<style>{_css()}</style></head>\n<body class=\"d-{esc(plan.get('density', {}).get('level', 'balanced'))}\">\n" + "\n".join(out) + "\n</body>\n</html>\n")


_EXT_ATTR = re.compile(r"""\b(?:src|href|action|poster|data|srcset)\s*=\s*["']([^"'#][^"']*)["']""", re.I)
_LOGO_IMG = re.compile(r'<img class="logo" alt="[^"<>]*" src="data:image/(?:png|svg\+xml);base64,[A-Za-z0-9+/=]+">')
_PHOTO_IMG = re.compile(r'<img class="ph [^"]*" alt="[^"<>]*" src="data:image/(?:jpeg|png);base64,[A-Za-z0-9+/=]+" style="object-position:[0-9.]+% [0-9.]+%" '
                        r'data-photo-id="[^"<>]*" data-photo-kind="[a-z]+"(?: aria-hidden="true" role="presentation")?(?: [a-z-]+="[^"<>]*")*>')
_FOOT = re.compile(r'<div class="foot"><span>(.*?)</span>', re.S)


def scan_html(html: str) -> dict:
    """Comprobaciones estáticas del HTML generado (sin navegador).

    `self_contained`: ningún script, enlace de hoja de estilo, imagen, marco ni
    recurso externo (`http:`, `https:`, `file:`, `//`, `url(`, `@import`). El
    espacio de nombres `xmlns` del SVG no es un recurso y se ignora.
    """
    body = re.sub(r'\sxmlns="[^"]*"', "", html)
    # ID-01: el logotipo local va incrustado como imagen `data:` (inerte: sin scripts ni recursos externos). Es la única
    # imagen admitida; cualquier otra `<img>` o `src` sigue marcándose.
    body, logo_images = _LOGO_IMG.subn("", body)
    body, photo_images = _PHOTO_IMG.subn("", body)  # PH-01: fotografías locales incrustadas (`data:`; inertes)
    external = [m for m in _EXT_ATTR.findall(body)]
    external += re.findall(r"(?:https?:|file:)//[^\s\"'<>)]*", body, flags=re.I)
    low = body.lower()
    forbidden = [t for t in ("<script", "<link", "<img", "<iframe", "<object", "<embed", "url(", "@import")
                 if t in low]
    footers = _FOOT.findall(html)
    cover = re.search(r'<section class="page cover[^"]*".*?</section>', html, re.S)
    return {
        "external_refs": sorted(set(external)),
        "forbidden_tags": forbidden,
        "logo_images": logo_images, "photo_images": photo_images,
        "self_contained": not external and not forbidden,
        "pages": html.count('<section class="page'),
        "footers": len(footers),
        "footers_not_approved": sum(1 for f in footers if LABELS["foot_not_approved"] in f),
        "cover_not_approved": bool(cover and LABELS["badge_not_approved_long"] in cover.group(0)),
        "not_approved_badge": bool(cover and LABELS["badge_not_approved_long"] in cover.group(0)
                                   and footers and all(LABELS["foot_not_approved"] in f for f in footers)),
    }
