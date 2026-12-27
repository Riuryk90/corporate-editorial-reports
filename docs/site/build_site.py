#!/usr/bin/env python3
"""Builds the documentation site served from docs/ (GitHub Pages): index.html (English) and es.html (Spanish).

Usage:
  python -I -B -X utf8 docs/site/build_site.py              write the two pages
  python -I -B -X utf8 docs/site/build_site.py --check      fail if the written pages differ from this source
  python -I -B -X utf8 docs/site/build_site.py --examples   rebuild docs/downloads and docs/site/shots (needs Microsoft Edge)
Standard library only. No network access.
"""

import argparse
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from html import escape
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1]
ROOT = DOCS.parent
REPO = "https://github.com/Riuryk90/corporate-editorial-reports"
BLOB = REPO + "/blob/main/"
EXAMPLES = {"benchmark": ("cuadro-2025.txt", "cuadro-2026.txt"),
            "estado-financiero": ("inspeccion-2025.txt", "inspeccion-2026.txt"),
            "serie-trimestral": ("datos.txt",)}

SKILL_DIR = "C:\\trabajo\\mis-informes\\.claude\\skills\\corporate-editorial-reports"
INSTALL_COMMANDS = f"""Get-FileHash -Algorithm SHA256 corporate-editorial-reports.zip
Expand-Archive corporate-editorial-reports.zip cer
python -I -B -X utf8 cer\\corporate-editorial-reports\\install.py "{SKILL_DIR}"
python -I -B -X utf8 "{SKILL_DIR}\\scripts\\cer.py" diagnose"""


def lang_es() -> dict:
    return {
        "lang": "es", "file": "es.html", "other": ("index.html", "English", "en"),
        "title": "Corporate Editorial Reports · Informes editoriales con sus datos",
        "description": "Skill para agentes de IA que convierte sus datos en un informe editorial en español, con cifras recalculadas. La aprobación es suya.",
        "skip": "Saltar al contenido", "nav_label": "Secciones",
        "nav": [("informes", "Informes"), ("ejemplos", "Ejemplos"), ("instalar", "Instalar"), ("usar", "Usar"),
                ("preguntas", "Preguntas"), ("limites", "Límites")],
        "wizard": "Asistente de prompts",
        "h1": "Informes corporativos editoriales, hechos con sus propios datos",
        "lead": "Una Skill para agentes de IA: usted entrega las cifras y dice qué quiere saber; recibe un informe horizontal en HTML y PDF, con portada, resumen, gráficos y una hoja para revisar cada frase. El programa nunca aprueba: decide usted.",
        "download_pdf": "Ver un ejemplo (PDF)", "get": "Obtener la Skill",
        "status": "Community 1.0.0 · Licencia MIT · Informes en español · Sin revisión de un tercero independiente",
        "hero_alt": "Página de resumen ejecutivo de un informe de ejemplo con datos sintéticos",
        "how": "Cómo funciona",
        "steps": [("Entregue los datos", "TXT, CSV, XLSX, DOCX o JSON. De un PDF, el agente transcribe y usted confirma la tabla."),
                  ("El motor calcula", "Cada cifra sale de un motor local en Python. Las cifras escritas a mano se rechazan."),
                  ("El agente redacta", "Titulares, lecturas y recomendaciones. Lo que no está calculado queda marcado con ◇."),
                  ("Usted revisa", "En review.html acepta, corrige o excluye cada texto y aprueba páginas y versión.")],
        "reports": "Tipos de informe admitidos",
        "reports_lead": "Solo lo que existe en la versión 1.0.0.",
        "reports_caption": "Matriz de tipos de informe",
        "reports_head": ["Tipo de informe", "Qué necesita", "Estado", "Ejemplo"],
        "reports_rows": [
            ["Benchmark competitivo", "Varias entidades (hasta 10), dos períodos", "Implementado", "benchmark"],
            ["Comparación entre períodos", "Una entidad, dos períodos", "Implementado", ""],
            ["Revisión de estados financieros", "Estados con códigos de cuenta; usted confirma la jerarquía sugerida", "Implementado", "estado-financiero"],
            ["Evolución y series", "Tres o más períodos (hasta 120); tendencias, atípicos, estacionalidad y proyecciones piden más", "Implementado, con requisitos", "serie-trimestral"],
            ["Informe desde PDF o escaneo", "El agente transcribe con archivo y línea; usted confirma", "Depende del agente", ""],
            ["Borrador de planificación", "Datos y solicitud, sin redacción", "Implementado; no se puede aprobar", ""]],
        "not_supported": "No admite: informes sin datos, dictámenes o certificaciones, formato vertical o A3, otros idiomas de informe ni más de 16 páginas de contenido.",
        "shots": "Capturas",
        "shots_lead": "Todo generado con datos sintéticos; las imágenes son ilustraciones abstractas dibujadas por un guion.",
        "captions": ["Portada", "Índice con las conclusiones", "Posición competitiva", "Series trimestrales", "Composición de un balance", "Página de decisiones", "Hoja de revisión (review.html)", "Asistente de prompts"],
        "examples": "Ejemplos descargables",
        "examples_lead": "Entidades y cifras ficticias. Son borradores sin aprobar, tal como los genera la Skill. El HTML se ve mejor en un equipo de escritorio.",
        "cards": [("benchmark", "Benchmark bancario", "Seis entidades, dos años, diez páginas de contenido."),
                  ("estado-financiero", "Estado financiero", "Dos estados de situación de un banco, seis páginas de contenido."),
                  ("serie-trimestral", "Serie trimestral", "Evolución por trimestres, ocho páginas de contenido.")],
        "data": "Datos y plan (ZIP)", "review": "Hoja de revisión",
        "install": "Instalación",
        "install_lead": "Requiere Python 3.12 o posterior y, para el PDF y la medición, Microsoft Edge. Sin más dependencias, cuentas ni servicios de pago.",
        "claude_code": "Claude Code (probado en Windows 11)",
        "claude_code_text": "Descargue el ZIP de la versión, compare su huella SHA-256 con la publicada e instale en una carpeta vacía:",
        "claude_ai": "claude.ai (probado una vez)",
        "claude_ai_steps": ["Active la ejecución de código en los ajustes.", "Suba el ZIP sin descomprimir en Personalizar &gt; Skills.",
                            "O instálela como plugin: Plugins &gt; Add &gt; Add marketplace, con la URL del repositorio en GitHub."],
        "use": "Uso",
        "use_lead": "Trabaje en una carpeta aparte, nunca dentro de la Skill. Abra su agente en ella y pida con sus palabras.",
        "prompts": ["Con la Skill corporate-editorial-reports y el archivo datos.csv, prepare un informe para la gerencia, de seis páginas de contenido, con portada e índice, en A4 horizontal. Pregúnteme solo lo que no pueda decidir por su cuenta.",
                    "Compare 2026 con 2025 usando datos.csv. Informe de cinco páginas de contenido. Diga con claridad qué mejoró, qué empeoró y qué no se puede juzgar porque no se declaró qué sentido es mejor.",
                    "Revise datos.csv y, sin construir todavía nada, dígame qué preguntas pueden contestar estas cifras, cuáles no y qué información falta."],
        "library": "Biblioteca completa de prompts",
        "tips": "Recomendaciones",
        "tips_list": ["Dé la unidad de cada cifra y marque «mayor» o «menor» solo si un sentido es de verdad mejor.",
                      "No rellene huecos con ceros.", "Diga quién emite, para quién y qué decisión apoya.",
                      "Antes de aprobar, coteje con sus datos cada frase marcada con ◇.",
                      "Su proveedor de IA lee lo que el agente lee: no entregue datos que no pueda compartir con él."],
        "faq": "Preguntas frecuentes y problemas",
        "faq_items": [("¿El informe puede salir en inglés?", "No. Puede escribir al agente en inglés, pero el informe sale en español."),
                      ("¿Aprueba informes?", "Nunca. «Listo para revisión» no es aprobado ni cierto."),
                      ("¿Puedo editar el HTML?", "No lo haga: cambie el plan y reconstruya; si no, la verificación falla y las aprobaciones caducan."),
                      ("La Skill no se activa sola", "Pídala por su nombre. La activación automática no está verificada."),
                      ("Aparece BLOCKED en Edge", "No hay navegador local: el HTML se genera igual, sin PDF ni medición. Revise cada página."),
                      ("Sale con código 1 y plan_errors", "Un texto afirma algo que no se puede comprobar: se corrige el plan, nunca el HTML."),
                      ("FIT-MEASURED", "Algo no cabe: acorte el texto o quite una exhibición o una imagen."),
                      ("FAIL en el manifiesto", "Hay archivos alterados o añadidos: reinstale en una carpeta vacía.")],
        "more_help": "Más soluciones de problemas",
        "limits": "Limitaciones reales",
        "limits_list": ["Los controles sobre el texto son léxicos: <b>una frase falsa puede llegar a «listo para revisión»</b>. En una prueba ciega no se rechazaron 25 de 60 frases falsas nuevas. Solo las afirmaciones calculadas están verificadas.",
                        "No se comprueba que su fuente diga la verdad, ni las causas ni la relevancia.",
                        "Solo español; A4 o carta horizontal; hasta 16 páginas de contenido y 10 entidades.",
                        "Probado en un equipo (Windows 11, Edge). En claude.ai, una sola ejecución; macOS y otros sistemas sin probar.",
                        "La accesibilidad del HTML y del PDF generados no está evaluada."],
        "all_limits": "Lista completa de limitaciones",
        "editions": "Community y Professional",
        "editions_head": ["", "Community", "Professional"],
        "editions_rows": [["Situación", "1.0.0, disponible en este repositorio", "No implementada; no existe"],
                          ["Precio y licencia", "Gratuita, MIT", "Comercial, por definir"],
                          ["Alcance", "Capacidades completas descritas aquí, sin dependencias remotas obligatorias", "Sin definir"]],
        "editions_note": "Ninguna limitación de Community se ha introducido para vender otra edición.",
        "author": "Diseñado y desarrollado por",
        "foot": "Corporate Editorial Reports Community 1.0.0 · © 2026 Wincenth Matthews Muñoz (Riuryk90) · Sin garantía. No es asesoramiento financiero ni legal.",
        "foot_links": [("Código en GitHub", REPO), ("Licencia MIT", BLOB + "LICENSE"), ("Seguridad", BLOB + "SECURITY.md"),
                       ("Contribuir", BLOB + "CONTRIBUTING.md")],
    }


def lang_en() -> dict:
    return {
        "lang": "en", "file": "index.html", "other": ("es.html", "Español", "es"),
        "title": "Corporate Editorial Reports · Editorial reports from your own data",
        "description": "An AI agent Skill that turns your data into a Spanish editorial report, with recalculated figures. You approve.",
        "skip": "Skip to content", "nav_label": "Sections",
        "nav": [("informes", "Reports"), ("ejemplos", "Examples"), ("instalar", "Install"), ("usar", "Use"),
                ("preguntas", "FAQ"), ("limites", "Limits")],
        "wizard": "Prompt Builder",
        "h1": "Corporate editorial reports, built from your own data",
        "lead": "A Skill for AI agents: you hand over the figures and say what you want to know; you get a landscape HTML and PDF report with a cover, a summary, charts and a sheet to review every sentence. The program never approves: you decide.",
        "download_pdf": "See an example (PDF)", "get": "Get the Skill",
        "status": "Community 1.0.0 · MIT licence · Reports are written in Spanish · No independent review",
        "hero_alt": "Executive summary page of an example report with synthetic data",
        "how": "How it works",
        "steps": [("Provide the data", "TXT, CSV, XLSX, DOCX or JSON. From a PDF, the agent transcribes and you confirm the table."),
                  ("The engine calculates", "Every figure comes from a local Python engine. Figures typed by hand are rejected."),
                  ("The agent writes", "Headlines, readings and recommendations. Whatever is not calculated is marked ◇."),
                  ("You review", "In review.html you accept, correct or exclude each text and approve pages and version.")],
        "reports": "Supported report types",
        "reports_lead": "Only what exists in version 1.0.0.",
        "reports_caption": "Report type matrix",
        "reports_head": ["Report type", "What it needs", "Status", "Example"],
        "reports_rows": [
            ["Competitive benchmark", "Several entities (up to 10), two periods", "Implemented", "benchmark"],
            ["Period-over-period", "One organisation, two periods", "Implemented", ""],
            ["Financial statement review", "Statements with account codes; you confirm the suggested hierarchy", "Implemented", "estado-financiero"],
            ["Evolution and time series", "Three or more periods (up to 120); trends, unusual changes, seasonality and projections need more", "Implemented, with requirements", "serie-trimestral"],
            ["Report from a PDF or scan", "The agent transcribes with file and line; you confirm", "Depends on the agent", ""],
            ["Planning draft", "Data and request, no written narrative", "Implemented; cannot be approved", ""]],
        "not_supported": "Not supported: reports without data, audit opinions or certifications, portrait or A3, other report languages, or more than 16 content pages.",
        "shots": "Screenshots",
        "shots_lead": "All generated from synthetic data; the images are abstract illustrations drawn by a script.",
        "captions": ["Cover", "Contents carrying the conclusions", "Competitive position", "Quarterly series", "Balance sheet composition", "Decisions page", "Review sheet (review.html)", "Prompt Builder"],
        "examples": "Downloadable examples",
        "examples_lead": "Fictitious organisations and figures. These are unapproved drafts, exactly as the Skill writes them, in Spanish. The HTML reads best on a desktop screen.",
        "cards": [("benchmark", "Banking benchmark", "Six entities, two years, ten content pages."),
                  ("estado-financiero", "Financial statement", "Two balance sheets of one bank, six content pages."),
                  ("serie-trimestral", "Quarterly series", "Evolution by quarter, eight content pages.")],
        "data": "Data and plan (ZIP)", "review": "Review sheet",
        "install": "Installation",
        "install_lead": "Needs Python 3.12 or later and, for PDF and layout measurement, Microsoft Edge. No other dependencies, accounts or paid services.",
        "claude_code": "Claude Code (tested on Windows 11)",
        "claude_code_text": "Download the release ZIP, compare its SHA-256 with the published one and install into an empty folder:",
        "claude_ai": "claude.ai (tested once)",
        "claude_ai_steps": ["Turn on code execution in settings.", "Upload the ZIP, without unzipping it, under Customize &gt; Skills.",
                            "Or install it as a plugin: Plugins &gt; Add &gt; Add marketplace, with the GitHub repository URL."],
        "use": "Use",
        "use_lead": "Work in a separate folder, never inside the Skill. Open your agent there and ask in your own words. Prompts in Spanish work best, since the report is in Spanish.",
        "prompts": ["With the corporate-editorial-reports Skill and the file datos.csv, prepare a report for management, six content pages, with cover and contents, in A4 landscape. Ask me only what you cannot decide yourself.",
                    "Compare 2026 with 2025 using datos.csv. Five content pages. Say clearly what improved, what got worse and what cannot be judged because no better direction was declared.",
                    "Read datos.csv and, without building anything yet, tell me which questions these figures can answer, which they cannot and what is missing."],
        "library": "Full prompt library",
        "tips": "Recommendations",
        "tips_list": ["Give the unit of every figure and mark “mayor” or “menor” only when one direction is truly better.",
                      "Do not fill gaps with zeros.", "Say who issues the report, for whom and what decision it supports.",
                      "Before approving, check every sentence marked ◇ against your data.",
                      "Your AI provider reads what the agent reads: do not hand over data you cannot share with it."],
        "faq": "FAQ and troubleshooting",
        "faq_items": [("Can the report be in English?", "No. You may write to the agent in English, but the report comes out in Spanish."),
                      ("Does it approve reports?", "Never. “Ready for review” is neither approved nor true."),
                      ("Can I edit the HTML?", "Do not: change the plan and rebuild, or verification fails and approvals expire."),
                      ("The Skill does not start on its own", "Ask for it by name. Automatic activation is not verified."),
                      ("BLOCKED for Edge", "There is no local browser: the HTML is still written, without PDF or measurement. Read every page."),
                      ("Exit code 1 with plan_errors", "A text claims something that cannot be checked: fix the plan, never the HTML."),
                      ("FIT-MEASURED", "Something does not fit: shorten the text or remove an exhibit or an image."),
                      ("FAIL on the manifest", "Files were altered or added: reinstall into an empty folder.")],
        "more_help": "More troubleshooting (Spanish)",
        "limits": "Real limitations",
        "limits_list": ["The checks on wording are lexical: <b>a false sentence can reach “ready for review”</b>. In a blind test, 25 of 60 new false sentences were not rejected. Only calculated claims are verified.",
                        "It does not check that your source tells the truth, nor causes or relevance.",
                        "Spanish only; A4 or US Letter landscape; up to 16 content pages and 10 entities.",
                        "Tested on one machine (Windows 11, Edge). One run on claude.ai; macOS and other systems not tested.",
                        "Accessibility of the generated HTML and PDF has not been assessed."],
        "all_limits": "Full list of limitations (Spanish)",
        "editions": "Community and Professional",
        "editions_head": ["", "Community", "Professional"],
        "editions_rows": [["State", "1.0.0, in this repository", "Not implemented; it does not exist"],
                          ["Price and licence", "Free, MIT", "Commercial, to be defined"],
                          ["Scope", "The full capabilities described here, with no mandatory remote dependency", "Not defined"]],
        "editions_note": "No Community limitation was introduced to sell another edition.",
        "author": "Designed and developed by",
        "foot": "Corporate Editorial Reports Community 1.0.0 · © 2026 Wincenth Matthews Muñoz (Riuryk90) · No warranty. Not financial or legal advice.",
        "foot_links": [("Source on GitHub", REPO), ("MIT licence", BLOB + "LICENSE"), ("Security", BLOB + "SECURITY.md"),
                       ("Contributing", BLOB + "CONTRIBUTING.md")],
    }


SHOTS = ["gallery/img/cover-image.jpg", "gallery/img/contents.png", "gallery/img/positions.png", "gallery/img/series-overview.png",
         "gallery/img/statement-mix.png", "gallery/img/decisions.png", "site/shots/review.png", "site/shots/wizard.png"]


def size(path: Path) -> tuple:
    """Width and height of a PNG or JPEG, so the page does not jump while images load."""
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    at = 2
    while at < len(data):
        marker, length = data[at + 1], struct.unpack(">H", data[at + 2:at + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[at + 5:at + 9])
            return width, height
        at += 2 + length
    raise ValueError(f"unknown image: {path.name}")


def img(source: str, alt: str, lazy: bool = True) -> str:
    width, height = size(DOCS / source)
    extra = ' loading="lazy"' if lazy else ""
    return f'<img src="{source}" alt="{escape(alt)}" width="{width}" height="{height}"{extra}>'


def table(head: list, rows: list, caption: str) -> str:
    cells = "".join(f'<th scope="col">{h}</th>' if h else "<td></td>" for h in head)
    body = "".join(f'<tr><th scope="row">{r[0]}</th>'
                   + "".join(f'<td data-label="{escape(h)}">{c}</td>' for h, c in zip(head[1:], r[1:])) + "</tr>" for r in rows)
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(caption)}"><table><caption>{escape(caption)}</caption>'
            f"<thead><tr>{cells}</tr></thead><tbody>{body}</tbody></table></div>")


def section(ident: str, title: str, lead: str, body: str) -> str:
    intro = f'<p class="lead">{lead}</p>' if lead else ""
    return f'<section id="{ident}" aria-labelledby="{ident}-t"><div class="wrap"><h2 id="{ident}-t">{title}</h2>{intro}{body}</div></section>\n'


def page(t: dict) -> str:
    nav = "".join(f'<li><a href="#{i}">{label}</a></li>' for i, label in t["nav"])
    other, other_name, other_lang = t["other"]
    steps = "".join(f'<li class="card"><h3>{h}</h3><p>{p}</p></li>' for h, p in t["steps"])
    rows = [r[:3] + [f'<a href="downloads/{r[3]}.pdf">PDF</a>' if r[3] else "—"] for r in t["reports_rows"]]
    shots = "".join(f"<figure>{img(src, caption)}<figcaption>{caption}</figcaption></figure>"
                    for src, caption in zip(SHOTS, t["captions"]))
    cards = []
    for name, title, text in t["cards"]:
        extra = f'<a href="downloads/benchmark-revision.html">{t["review"]}</a>' if name == "benchmark" else ""
        cards.append(f'<li class="card"><h3>{title}</h3><p>{text}</p><p class="links"><a href="downloads/{name}.pdf">PDF</a>'
                     f'<a href="downloads/{name}.html">HTML</a><a href="downloads/{name}-datos.zip" download>{t["data"]}</a>{extra}</p></li>')
    install = (f'<ul class="grid"><li class="card"><h3>{t["claude_code"]}</h3><p>{t["claude_code_text"]}</p>'
               f"<pre>{escape(INSTALL_COMMANDS)}</pre></li>"
               f'<li class="card"><h3>{t["claude_ai"]}</h3><ul>' + "".join(f"<li>{s}</li>" for s in t["claude_ai_steps"]) + "</ul></li></ul>")
    use = ("".join(f"<pre>{escape(p)}</pre>" for p in t["prompts"])
           + f'<p class="links"><a href="wizard/index.html">{t["wizard"]}</a>'
           + f'<a href="{BLOB}docs/PROMPT-LIBRARY{".es" if t["lang"] == "es" else ""}.md">{t["library"]}</a></p>'
           + f'<h3>{t["tips"]}</h3><ul>' + "".join(f"<li>{s}</li>" for s in t["tips_list"]) + "</ul>")
    faq = ("".join(f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in t["faq_items"])
           + f'<p class="links"><a href="{BLOB}skill/references/TROUBLESHOOTING.md">{t["more_help"]}</a></p>')
    limits = ("<ul>" + "".join(f"<li>{s}</li>" for s in t["limits_list"]) + "</ul>"
              + f'<p class="links"><a href="{BLOB}skill/references/LIMITATIONS.md">{t["all_limits"]}</a></p>')
    foot = "".join(f'<a href="{url}">{label}</a>' for label, url in t["foot_links"])
    body = "".join([
        section("como", t["how"], "", f'<ol class="grid steps">{steps}</ol>'),
        section("informes", t["reports"], t["reports_lead"],
                table(t["reports_head"], rows, t["reports_caption"]) + f"<p>{t['not_supported']}</p>"),
        section("capturas", t["shots"], t["shots_lead"], f'<div class="grid">{shots}</div>'),
        section("ejemplos", t["examples"], t["examples_lead"], f'<ul class="grid">{"".join(cards)}</ul>'),
        section("instalar", t["install"], t["install_lead"], install),
        section("usar", t["use"], t["use_lead"], use),
        section("preguntas", t["faq"], "", faq),
        section("limites", t["limits"], "", limits),
        section("ediciones", t["editions"], "",
                table(t["editions_head"], t["editions_rows"], t["editions"]) + f"<p>{t['editions_note']}</p>")])
    return f"""<!doctype html>
<html lang="{t["lang"]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{escape(t["title"])}</title>
<meta name="description" content="{escape(t["description"])}">
<meta property="og:title" content="{escape(t["title"])}">
<meta property="og:description" content="{escape(t["description"])}">
<meta property="og:image" content="https://riuryk90.github.io/corporate-editorial-reports/brand/social-preview.png">
<link rel="icon" href="brand/icon.svg" type="image/svg+xml">
<link rel="icon" href="brand/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="brand/apple-touch-icon.png">
<link rel="stylesheet" href="site/site.css">
</head>
<body>
<a class="skip" href="#contenido">{t["skip"]}</a>
<header class="top"><div class="wrap">
<a class="logo" href="{t["file"]}"><img src="brand/icon.svg" alt="" width="32" height="32">Corporate Editorial Reports</a>
<nav aria-label="{t["nav_label"]}"><ul>{nav}<li><a href="wizard/index.html">{t["wizard"]}</a></li><li><a href="{other}" hreflang="{other_lang}" lang="{other_lang}">{other_name}</a></li></ul></nav>
</div></header>
<main id="contenido">
<div class="hero"><div class="wrap">
<div><h1>{t["h1"]}</h1><p class="author">{t["author"]} <strong>Wincenth Matthews Muñoz</strong></p><p>{t["lead"]}</p>
<div class="buttons"><a class="button primary" href="wizard/index.html">{t["wizard"]}</a><a class="button" href="downloads/benchmark.pdf">{t["download_pdf"]}</a><a class="button" href="{REPO}/releases/latest">{t["get"]}</a></div>
<p class="status">{t["status"]}</p></div>
{img("gallery/img/summary.png", t["hero_alt"], lazy=False)}
</div></div>
{body}</main>
<footer><div class="wrap"><p>{t["foot"]}</p><p class="links">{foot}</p></div></footer>
</body>
</html>
"""


# ---- ejemplos descargables y capturas (necesitan Microsoft Edge) -----------------------------------------------------

def edge() -> str:
    sys.path.insert(0, str(ROOT / "docs" / "checks"))
    import test_wizard
    return test_wizard.browser()


def shot(browser: str, source: Path, target: Path, width: int, height: int, *extra: str) -> None:
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                        f"--window-size={width},{height}", "--hide-scrollbars", *extra, f"--screenshot={target}",
                        source.as_uri()], check=True, capture_output=True, timeout=240)


def build_examples() -> None:
    downloads, shots, brand = DOCS / "downloads", DOCS / "site" / "shots", DOCS / "brand"
    downloads.mkdir(exist_ok=True)
    shots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        for name, data in EXAMPLES.items():
            source, out = ROOT / "skill" / "examples" / name, Path(temporary) / name
            files = ["solicitud.txt", *data, "plan.json"]
            subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "tools" / "question_report.py"),
                            "--request", "solicitud.txt", "--data", *data, "--plan", "plan.json", "--out", str(out), "--pdf",
                            "--default-chart-style", "premium"],          # como la Skill: cer.py lo añade siempre
                           cwd=source, check=False, capture_output=True)
            for produced in ("report.pdf", "report.html"):
                shutil.copyfile(out / produced, downloads / f"{name}{Path(produced).suffix}")
            if name == "benchmark":
                shutil.copyfile(out / "review.html", downloads / "benchmark-revision.html")
            with zipfile.ZipFile(downloads / f"{name}-datos.zip", "w", zipfile.ZIP_DEFLATED) as archive:
                for file in files:          # fecha fija y LF: el mismo ZIP en cada reconstrucción
                    info = zipfile.ZipInfo(f"{name}/{file}", (2026, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(info, (source / file).read_bytes().replace(b"\r\n", b"\n"))
            print(f"ejemplo {name}: listo")
    browser = edge()
    shot(browser, downloads / "benchmark-revision.html", shots / "review.png", 1200, 800)
    shot(browser, DOCS / "wizard" / "index.html", shots / "wizard.png", 1400, 900)
    for name, side in (("favicon-32.png", 32), ("apple-touch-icon.png", 180)):
        with tempfile.TemporaryDirectory() as temporary:
            wrapper = Path(temporary) / "icon.html"
            wrapper.write_text(f'<html><body style="margin:0"><img src="{(brand / "icon.svg").as_uri()}" width="{side}" '
                               f'height="{side}"></body></html>', "utf-8")
            big = Path(temporary) / "icon.png"
            shot(browser, wrapper, big, max(side, 500), max(side, 500), "--default-background-color=00000000")
            crop_png(big, brand / name, side)
    shot(browser, brand / "social-preview.svg", brand / "social-preview.png", 1280, 640)


def crop_png(source: Path, target: Path, side: int) -> None:
    """Recorta el cuadrado superior izquierdo de un PNG de 8 bits (Edge no admite ventanas diminutas)."""
    import zlib
    data, at, chunks = source.read_bytes(), 8, {}
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        chunks[kind] = chunks.get(kind, b"") + data[at + 8:at + 8 + length]
        at += 12 + length
    width, _height, depth, colour = struct.unpack(">IIBB", chunks[b"IHDR"][:10])
    if depth != 8 or colour not in (2, 6):
        raise ValueError("unexpected PNG format")
    step = 4 if colour == 6 else 3
    raw, stride, previous, rows = zlib.decompress(chunks[b"IDAT"]), width * step, bytearray(width * step), []
    for y in range(side):
        kind, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a, b, c = line[x - step] if x >= step else 0, previous[x], previous[x - step] if x >= step else 0
            p = a + b - c
            paeth = a if abs(p - a) <= abs(p - b) and abs(p - a) <= abs(p - c) else b if abs(p - b) <= abs(p - c) else c
            line[x] = (line[x] + (0, a, b, (a + b) // 2, paeth)[kind]) & 255
        rows.append(b"\0" + bytes(line[:side * step]))
        previous = line
    chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    target.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, colour, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def main() -> int:
    parser = argparse.ArgumentParser(description="Builds docs/index.html and docs/es.html.")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--examples", action="store_true")
    args = parser.parse_args()
    if args.examples:
        build_examples()
    stale = []
    for t in (lang_en(), lang_es()):
        target, text = DOCS / t["file"], page(t)
        if args.check:
            if not target.is_file() or target.read_text("utf-8") != text:
                stale.append(t["file"])
        else:
            target.write_text(text, "utf-8", newline="\n")
    if stale:
        print("FAIL: regenerate " + ", ".join(stale))
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
