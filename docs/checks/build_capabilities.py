#!/usr/bin/env python3
"""Writes docs/CAPABILITIES.md and .es.md from the wizard catalogue (docs/wizard/data/capabilities.js).

Usage: python -I -B -X utf8 docs/checks/build_capabilities.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs" / "wizard" / "data" / "capabilities.js"
STATUS = {"implemented": ("Implemented", "Implementado"), "host": ("Host-dependent", "Depende del anfitrión"),
          "unverified": ("Unverified", "Sin verificar"), "unsupported": ("Not supported", "No admitido")}
GROUPS = {"language": ("Language", "Idioma"), "input": ("Input data", "Datos de entrada"), "layout": ("Layout and design", "Maquetación y diseño"),
          "analysis": ("Analysis", "Análisis"), "trust": ("Integrity and review", "Integridad y revisión"), "imagery": ("Imagery", "Imágenes"),
          "identity": ("Corporate identity", "Identidad corporativa"), "output": ("Output and platforms", "Salidas y plataformas")}
# How the Prompt Builder treats each feature; anything absent is simply not asked.
OFFERS = ("Offered", "Se ofrece")
WARNS = ("Offered with a warning", "Se ofrece con aviso")
SHOWN = ("Shown as not supported", "Se muestra como no admitido")
WIZARD = {"report-es": OFFERS, "report-other-language": SHOWN, "in-txt": OFFERS, "in-csv": OFFERS, "in-xlsx": OFFERS, "in-docx": OFFERS,
          "in-json": OFFERS, "in-statements": OFFERS, "in-pdf": WARNS, "page-a4-landscape": OFFERS, "page-letter-landscape": OFFERS, "page-portrait": SHOWN, "structure": OFFERS,
          "styles": OFFERS, "calc": OFFERS, "series": WARNS, "inference": OFFERS, "approval": OFFERS, "images": OFFERS, "image-search": WARNS,
          "identity": OFFERS, "logo-every-page": WARNS, "pdf": OFFERS}

HEAD = {
    "en": ("Capability matrix: documented against real", "**English** · [Español](CAPABILITIES.es.md) · [Back to the README](../README.md)",
           "What the documentation and the Prompt Builder say, next to what was found in the code on {date}. The evidence column points to the test or reference that supports the status; a test proves behaviour on the synthetic cases it contains, not on your data. Maturity of the whole product: **experimental**, not independently validated.",
           ("Capability", "Real state", "Evidence", "Prompt Builder"), "Statuses",
           ["**Implemented**: present in the engine and exercised by automated tests or generated examples.",
            "**Host-dependent**: needs something outside the engine (the AI agent, Microsoft Edge, fonts).",
            "**Unverified**: may work; nobody has checked it here.",
            "**Not supported**: not available. Listed so that it is not assumed."], "Not asked", "Limits in numbers",
           "{minContentPages}–{maxContentPages} content pages; up to {maxEntities} organisations or units and {maxPeriods} periods; up to {maxFiles} data files of {maxFileKiB} KiB; logo PNG up to {logoPngKiB} KiB or SVG up to {logoSvgKiB} KiB, at most {maxLogoRatio}:1."),
    "es": ("Matriz de capacidades: documentado frente a real", "[English](CAPABILITIES.md) · **Español** · [Volver al README](../README.es.md)",
           "Lo que dicen la documentación y el asistente, junto a lo comprobado en el código el {date}. La columna de evidencia apunta a la prueba o referencia que sostiene el estado; una prueba demuestra el comportamiento en los casos sintéticos que contiene, no en sus datos. Madurez del producto: **experimental**, sin validación independiente.",
           ("Capacidad", "Estado real", "Evidencia", "Asistente"), "Estados",
           ["**Implementado**: presente en el motor y ejercitado por pruebas automáticas o ejemplos generados.",
            "**Depende del anfitrión**: requiere algo fuera del motor (el agente de IA, Microsoft Edge, tipografías).",
            "**Sin verificar**: puede funcionar; aquí no se ha comprobado.",
            "**No admitido**: no está disponible. Se lista para que no se dé por supuesto."], "No se pregunta", "Límites en números",
           "De {minContentPages} a {maxContentPages} páginas de contenido; hasta {maxEntities} organizaciones o unidades y {maxPeriods} períodos; hasta {maxFiles} archivos de datos de {maxFileKiB} KiB; logotipo PNG de hasta {logoPngKiB} KiB o SVG de hasta {logoSvgKiB} KiB, proporción máxima {maxLogoRatio}:1."),
}


def catalogue() -> dict:
    text = SOURCE.read_text("utf-8")
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def render(lang: str, data: dict) -> str:
    i = 0 if lang == "en" else 1
    title, nav, intro, columns, statuses_title, statuses, not_asked, limits_title, limits = HEAD[lang]
    out = [f"# {title}", "", nav, "", intro.format(date=data["audited"]), "", f"## {statuses_title}", ""]
    out += [f"- {line}" for line in statuses]
    out += ["", f"## {limits_title}", "", limits.format(**data["limits"])]
    for group, names in GROUPS.items():
        out += ["", f"## {names[i]}", "", "| " + " | ".join(columns) + " |", "|---|---|---|---|"]
        for feature in (f for f in data["features"] if f["group"] == group):
            path = feature["evidence"]
            link = path[5:] if path.startswith("docs/") else "../" + path
            out.append(f"| {feature[lang]} | {STATUS[feature['status']][i]} | [`{path}`]({link}) | "
                       f"{WIZARD[feature['id']][i] if feature['id'] in WIZARD else not_asked} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    data = catalogue()
    missing = sorted({f["evidence"] for f in data["features"] if not (ROOT / f["evidence"]).is_file()})
    unknown = sorted(set(WIZARD) - {f["id"] for f in data["features"]})
    if unknown or any(f["group"] not in GROUPS or f["status"] not in STATUS for f in data["features"]):
        raise SystemExit(f"catalogue mismatch: {unknown}")
    for language, name in (("en", "CAPABILITIES.md"), ("es", "CAPABILITIES.es.md")):
        (ROOT / "docs" / name).write_text(render(language, data), encoding="utf-8", newline="\n")
    print(f"{len(data['features'])} capabilities; missing evidence files: {missing}")
    raise SystemExit(1 if missing else 0)
