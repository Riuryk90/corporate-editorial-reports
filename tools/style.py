#!/usr/bin/env python3
"""Edición editorial controlada (**[EXPERIMENTAL]**, CER-EVOLUTION-01, E3). Solo biblioteca estándar.

`lint` señala redacción mejorable (muletillas, titulares que solo nombran el tema o que son una frase calculada, frases
que repiten el gráfico u otra frase, aperturas repetidas); **avisa**, nunca reescribe. `preservation` compara dos versiones
de un plan y lista lo que una edición no puede cambiar sin revisión: hechos citados, cifras, unidades (por ciento, puntos
porcentuales, puntos básicos), magnitud relativa o absoluta, signo, sujeto, negaciones, modalidad y certeza, sentido del
movimiento, períodos y textos o advertencias retirados. Son controles léxicos: no juzgan si el texto es bueno ni si es
cierto, y un sinónimo legítimo también se marca.

Uso: python style.py ANTES.json DESPUES.json
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # con `-I` la carpeta del guion no entra sola

import narrative
from txt_intake import plain

FILLERS = {
    r"\bcabe (destacar|senalar|mencionar|resaltar)\b": "muletilla: diga el dato directamente",
    r"\bes (importante|necesario|relevante) (destacar|senalar|mencionar)\b": "muletilla: diga el dato directamente",
    r"\ben este sentido\b|\bde esta manera\b|\bpor otro lado\b": "conector de relleno: quítelo si no une dos ideas",
    r"\ben (resumen|conclusion|definitiva)\b": "anuncio de cierre: concluya sin anunciarlo",
    r"\bcomo (se )?(puede )?(observa|apreciar|observar|ver)\w*\b": "describe el gráfico en vez de concluir",
    r"\ba nivel de\b|\ben terminos de\b|\bde cara a\b": "giro burocrático: use una preposición",
    r"\bsignificativ\w+\b|\bnotable\w*\b|\bimportante (alza|baja|crecimiento|aumento|caida)\b": "adjetivo sin medida: cite el cambio",
    r"\bclaramente\b|\bsin (lugar a )?dudas?\b|\bevidentemente\b": "certeza añadida que los datos no dan",
    r"\brobust\w+\b|\bsolid[oa] desempeno\b|\bexcelente\w*\b|\bextraordinari\w+\b": "elogio sin criterio declarado",
    r"\boptimiza\w+\b|\bsinergi\w+\b|\bapalanc\w+\b|\bpotenciar\b|\bde manera integral\b": "jerga sin contenido verificable",
}
_VERBS = re.compile(
    r"\b(es|son|fue|fueron|esta|estan|hay|tiene|tienen|sigue|siguen|queda|quedan|crece|crecen|crecio|crecieron|sube|suben|"
    r"subio|subieron|baja|bajan|bajo|bajaron|cae|caen|cayo|cayeron|aumenta|aumentan|aumento|aumentaron|disminuye\w*|"
    r"disminuyo|mejora|mejoran|mejoro|mejoraron|empeora\w*|empeoro|supera|superan|supero|lidera|lideran|encabeza|encabezan|"
    r"concentra\w*|explica\w*|pesa|pesan|mantiene\w*|mantuvo|pierde\w*|perdio|gana|ganan|gano|avanza\w*|avanzo|"
    r"retrocede\w*|retrocedio|compensa\w*|acompana\w*|muestra\w*|depende\w*|exige\w*|requiere\w*|plantea\w*|cierra\w*|"
    r"cerro|suma|suman|sumo|resta\w*|aporta\w*|aporto|sostiene\w*|llega\w*|llego|alcanza\w*|alcanzo|puede|pueden|podria\w*|"
    r"falta|faltan|sale|salen|viene|vienen|pasa|pasan|paso|empieza\w*|sostener|ocupa|ocupan|dejo|deja|dejan|no|"
    r"registra\w*|conviene\w*|reune|reunen|acumula\w*|presenta\w*|obtiene\w*|logra\w*|atrae\w*|recibe\w*|cuesta\w*|"
    r"entender|decidir|revisar|priorizar|consolidar|medir|mantener|atender|registrar|corregir|proteger|sostener|cerrar|"
    r"recuperar|ampliar|fijar|definir|pedir|vigilar|seguir|mas|menos)\b")
_NEGATION = re.compile(r"\b(no|ni|sin|nunca|tampoco|ningun\w*|nada|jamas)\b")
_MODAL = re.compile(r"\b(podri\w+|puede\w*|posible\w*|posiblemente|quiza\w*|hipotesis|probable\w*|aparente\w*|declarad\w+|"
                    r"no comprobad\w+|habria|seria|sugiere\w*|parece\w*|al menos|como maximo|cerca de|aproximad\w+|confirm\w+|"
                    r"demuestr\w+|demostr\w+|garantiz\w+|asegur\w+|definitiv\w+|sin duda|claramente|evidente\w*|siempre|sera|seran|"
                    r"estimad\w+|preliminar\w*|proyectad\w+|esperad\w+)\b")
_DUTY = {"obligación": re.compile(r"\b(debe|deben|debemos|hay que|es necesario|es obligatorio)\b"),
         "sugerencia": re.compile(r"\b(conviene\w*|deberia\w*|se sugiere|recomendable)\b")}
_UNIT = re.compile(r"(puntos? porcentual(?:es)?|p\.p\.|\bpp\b|puntos? basicos?|\bpbs?\b|%|\bpor ciento\b|\bpuntos?\b|\bmillones\b|"
                   r"\bmiles\b|\bmusd\b|\busd\b|\bclp\b|\buf\b|\bveces\b|\bdias?\b|\bhoras?\b|\bmeses\b|\btoneladas?\b|\bcasos?\b)")
_RELATIVE = re.compile(r"\b(relativ\w+|absolut\w+|(?<!punto )(?<!puntos )porcentual(?:es|mente)?|doble|triple|mitad|tercio|duplic\w+|triplic\w+|"
                       r"proporcional\w*|en proporcion)\b")
_SIGN = re.compile(r"(?<![\w.,])([+\-−–])\s?(?=\d)")
_SIGN_WORDS = re.compile(r"\b(positiv\w+|negativ\w+|superavit|deficit|ganancia\w*|perdida\w*|utilidad(?:es)?)\b")
# Sustantivos: los que siguen a un determinante, el que abre la frase y los nombres propios.
_AFTER_ARTICLE = re.compile(r"\b(?:el|la|los|las|un|una|del|al|de|su|sus|nuestr[oa]s?)\s+([a-zñ]{4,})")
_FIRST_WORD = re.compile(r"(?:^|[.:;]\s+)([a-zñ]{4,})")
_PROPER = re.compile(r"(?<=[\w,] )([A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,})")
_NOT_SUBJECT = set("cabe como ademas tambien segun antes todavia mientras pero aunque para este esta estos estas durante sobre "
                   "entre menos tres falta faltan cambio cambios dato datos periodo periodos misma mismo cifra cifras ano anos "
                   "sube suben baja bajan crece crecen mejora mejoran mejoraron cayo caen ganamos hay sigue siguen queda quedan "
                   "priorizar consolidar registrar medir fijar pedir comparar definir probar entender cruzar condicionar "
                   "revisar seguir continuar destacar senalar mencionar".split())
_UP = re.compile(r"\b(sube\w*|subio|subieron|crece\w*|crecio|crecieron|aumenta\w*|aumento|alza|avanza\w*|mejora\w*|mejoro)\b")
_DOWN = re.compile(r"\b(baja\w*|cae\w*|cayo|caida|disminu\w+|reduc\w+|retroce\w+|empeora\w*|deterior\w+)\b")
_PERIOD = re.compile(r"\b((19|20)\d\d|enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|"
                     r"diciembre|[tqs][1-4]|trimestres?|semestres?|trimestral|semestral|anual|mensual|interanual|intermensual|"
                     r"acumulad[oa]|promedio|cierre|primer[oa]?|segund[oa]|tercer[oa]?|cuart[oa]|ultim[oa]s?)\b")
MAX_WORDS = 38


def _elements(plan: dict):
    """(clave, papel, texto, hechos de la exhibición de la página) del plan ya normalizado o en crudo."""
    summary = plan.get("summary") or {}
    if summary:
        yield "summary.headline", "headline", summary.get("headline") or "", ()
        for n, s in enumerate(summary.get("statements") or [], 1):
            yield f"summary.s{n}", "statement", s.get("text") or "", ()
    for i, page in enumerate(plan.get("pages") or [], 1):
        shown = tuple(name for e in page.get("exhibits") or [] for name in e.get("indicators") or [])
        yield f"p{i}.headline", "headline", page.get("headline") or "", shown
        yield f"p{i}.lead", "lead", page.get("lead") or "", shown
        for n, s in enumerate(page.get("statements") or [], 1):
            yield f"p{i}.s{n}", "statement", s.get("text") or "", shown
        yield f"p{i}.note", "note", page.get("note") or "", shown


def lint(plan: dict, facts: dict) -> list:
    """[{where, code, message}] sobre un plan normalizado."""
    out, openings, texts, claimed = [], {}, {}, {}
    verified = narrative.verified_claims(facts)

    def add(where, code, message):
        out.append({"where": where, "code": code, "message": message})

    for key, role, raw, shown in _elements(plan):
        if not raw:
            continue
        refs = narrative._REF.findall(raw)
        computed = any(r in verified for r in refs)
        text = narrative.resolve(raw, facts)
        own = plain(narrative._REF.sub(" ", raw))           # solo lo que escribió la persona o el agente
        for pattern, message in FILLERS.items():
            found = re.search(pattern, own)
            if found:
                add(key, "STYLE-FILLER", f"«{found.group(0)}»: {message}")
        if role == "headline" and not computed and not _VERBS.search(plain(text)):
            add(key, "STYLE-NOMINAL", "el titular nombra un tema y no dice qué pasa")
        only_computed = computed and not narrative._REF.sub("", raw).strip(" .,;:")
        if role == "headline" and only_computed:
            add(key, "STYLE-MECHANICAL", "el titular es una frase calculada: diga qué significa y deje el cálculo en el cuerpo")
        if only_computed:
            for ref in refs:
                claimed.setdefault(ref, []).append(key)
        if role == "statement" and refs and not computed and shown:
            cited = {facts[r].get("indicator") for r in refs if r in facts}
            only_levels = all(r.split(".")[-1] in ("new", "old", "name") for r in refs)
            if only_levels and len(cited - {None}) == 1 and cited & set(shown):
                add(key, "STYLE-REPEATS-CHART", "repite cifras que el gráfico ya muestra: añada la comparación o qué implica")
        if len(text.split()) > MAX_WORDS:
            add(key, "STYLE-LONG", f"{len(text.split())} palabras: parta la frase")
        if role == "statement" and not computed:
            openings.setdefault(" ".join(own.split()[:3]), []).append(key)
        flat = plain(text)
        if flat in texts and role != "note":
            add(key, "STYLE-REPEATED", f"la misma frase ya está en {texts[flat]}")
        texts.setdefault(flat, key)
    for ref, keys in claimed.items():
        if len(keys) > 1:
            add(keys[1], "STYLE-REPEATED-CLAIM", f"la misma frase calculada se repite en {', '.join(keys)}: dígalo una vez y en "
                                                 "los demás sitios añada qué implica")
    for start, keys in openings.items():
        if start and len(keys) >= 3:
            add(keys[2], "STYLE-OPENING", f"{len(keys)} frases empiezan igual («{start}…»): {', '.join(keys)}")
    return out


def _unit(found: str) -> str:
    if found.startswith(("puntos porcentual", "punto porcentual")) or found in ("pp", "p.p."):
        return "puntos porcentuales"
    if found.startswith(("puntos basico", "punto basico")) or found in ("pb", "pbs"):
        return "puntos básicos"
    return "%" if found in ("%", "por ciento") else found.rstrip("s")


def _subjects(bare: str, flat: str) -> list:
    """De qué habla la frase, por sus sustantivos (aproximación léxica: un sinónimo también se marca)."""
    words = _AFTER_ARTICLE.findall(flat) + _FIRST_WORD.findall(flat) + [plain(w) for w in _PROPER.findall(bare)]
    return sorted({w.rstrip("s") for w in words if w not in _NOT_SUBJECT and not _UNIT.fullmatch(w)
                   and not _PERIOD.fullmatch(w)})


def _signature(text: str) -> dict:
    bare = narrative._REF.sub(" ", text)
    flat = plain(bare)
    return {"hechos citados": sorted(narrative._REF.findall(text)),
            "cifras escritas": sorted(re.findall(r"\d+(?:[.,]\d+)?", flat)),
            "unidades": sorted(_unit(m) for m in _UNIT.findall(flat)),
            "magnitud relativa o absoluta": sorted(m.group(0) for m in _RELATIVE.finditer(flat)),
            "signo": sorted("+" if s == "+" else "-" for s in _SIGN.findall(flat))
            + sorted(m.group(0) for m in _SIGN_WORDS.finditer(flat)),
            "sujeto": _subjects(bare, flat),
            "negaciones": sorted(m.group(0) for m in _NEGATION.finditer(flat)),
            "modalidad": sorted(m.group(0) for m in _MODAL.finditer(flat))
            + [name for name, pattern in _DUTY.items() if pattern.search(flat)],
            "sentido": [bool(_UP.search(flat)), bool(_DOWN.search(flat))],
            "períodos": sorted(m.group(0) for m in _PERIOD.finditer(flat))}


def preservation(before: dict, after: dict) -> list:
    """Cambios de una edición que exigen revisión. [] no significa que el sentido se haya conservado."""
    old = {k: (role, t) for k, role, t, _s in _elements(before) if t}
    new = {k: (role, t) for k, role, t, _s in _elements(after) if t}
    out = []
    for key, (role, text) in old.items():
        if key not in new:
            out.append({"where": key, "what": "texto retirado", "before": text, "after": ""})
            continue
        edited = new[key][1]
        if edited == text:
            continue
        a, b = _signature(text), _signature(edited)
        for name in a:
            if a[name] != b[name]:
                out.append({"where": key, "what": name, "before": text, "after": edited})
    out += [{"where": k, "what": "texto nuevo", "before": "", "after": t} for k, (_r, t) in new.items() if k not in old]
    return out


def main(argv=None) -> int:
    paths = list(sys.argv[1:] if argv is None else argv)
    if len(paths) != 2:
        print("uso: style.py ANTES.json DESPUES.json", file=sys.stderr)
        return 2
    plans = []
    for path in paths:
        with open(path, "rb") as fh:
            plans.append(json.loads(fh.read().decode("utf-8-sig")))
    changes = preservation(*plans)
    for item in changes:
        print(f"REVISAR {item['where']} · {item['what']}\n  antes:   {item['before']}\n  después: {item['after']}")
    print(f"{len(changes)} cambio(s) que exigen revisión")
    return 3 if changes else 0


if __name__ == "__main__":
    sys.exit(main())
