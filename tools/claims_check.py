#!/usr/bin/env python3
"""Comprueba comparaciones y superlativos de la redacción contra las cifras (**[EXPERIMENTAL]**, CER-MACRO-06).

Cubre las formas frecuentes: «A crece más que B», «A es el mayor cambio», «A explica casi todo el alza de T». Lo que
reconoce como comparación y no puede comprobar lo devuelve como aviso; lo que no reconoce pasa sin más: no es una
demostración de que las frases sean ciertas.
"""

from __future__ import annotations

import re
from decimal import Decimal

from txt_intake import plain

_SKIP = {"de", "del", "la", "las", "el", "los", "y", "en", "por", "con", "a"}
_COMPARATIVE = re.compile(r"\b(crece\w*|crecio|sube\w*|subio|aumenta\w*|aumento|avanza\w*|cae\w*|cayo|baja\w*|disminu\w+|"
                          r"retrocede\w*)\b[^.;:]{0,30}?\b(mas|menos)\b[^.;:]{0,20}?\bque\b")
_SUPERLATIVE = re.compile(r"\b(mayor|principal|menor)\w*\s+(cambio|alza|aumento|crecimiento|avance|variacion|caida|baja|"
                          r"retroceso|deterioro|movimiento)(\s+(relativ\w+|porcentual\w*|absolut\w+))?")
_QUANTIFIER = re.compile(r"\b(casi tod[oa]s?|la mayor parte|la mayoria|gran parte|buena parte|tod[oa])\b")
_EXPLAINS = re.compile(r"\b(explica\w*|aporta\w*|concentra\w*|representa\w*|responde por|da cuenta)\b")
_LOOSE = re.compile(r"\b(mas|menos)\b[^.;:]{0,30}\bque\b|\b(el|la|los|las) (mayor|menor|principal)\w*\b|\bcasi tod|"
                    r"\bla mayor parte\b|\bmayoria\b|\bsupera\w*\b")
_CHANGE = re.compile(r"\b(alza|aumento|cambio|crecimiento|caida|baja|avance|variacion|incremento|mejora)\b")
_LIMITS = {"casi tod": Decimal("0.8"), "tod": Decimal("0.99"), "la mayor parte": Decimal("0.5"),
           "la mayoria": Decimal("0.5"), "gran parte": Decimal("0.35"), "buena parte": Decimal("0.25")}


def mentions(text: str, names: list, totals: dict) -> list:
    """[(posición, indicador)] de los indicadores nombrados en `text` (ya normalizado)."""
    def key(name):               # sin «total» y en singular: «el pasivo» nombra «Total pasivos»
        kept = [w.rstrip("s") if len(w) > 3 else w for w in plain(name).split() if w not in ("total", "totales")]
        return kept or plain(name).split()

    phrases = {}
    for name in names:
        full = key(name)
        for size in range(len(full), 0, -1):
            if full[size - 1] not in _SKIP:
                phrases.setdefault(" ".join(full[:size]), set()).add(name)
    resolved = {}
    for phrase, found in phrases.items():
        exact = [n for n in found if " ".join(key(n)) == phrase]
        exact = exact if len(exact) == 1 else []
        chosen = exact or (list(found) if len(found) == 1 else [])
        # «gastos» nombra el total de gastos, no una de sus líneas: el que tiene partes, el que resta de otro total o el «total»
        for keep in (lambda n: n in totals, lambda n: any(t.get(n) == -1 for t in totals.values()),
                     lambda n: re.search(r"total|operacional|operativ", plain(n))):
            head = [n for n in found if keep(n)]
            if not chosen and len(head) == 1:
                chosen = head
        if chosen:
            resolved[phrase] = chosen[0]
    out, taken = [], []
    for phrase in sorted(resolved, key=len, reverse=True):
        pattern = r"\s+(?:total(?:es)?\s+)?".join(re.escape(w) + ("" if w in _SKIP else "(?:es|s)?") for w in phrase.split())
        for m in re.finditer(rf"\b{pattern}\b", text):
            if not any(a < m.end() and m.start() < b for a, b in taken):
                taken.append((m.start(), m.end()))
                out.append((m.start(), resolved[phrase]))
    return sorted(out)


def check(sentence: str, context: dict) -> list:
    """[(código, severidad, mensaje)] de una frase con los hechos ya sustituidos."""
    text = plain(sentence)
    changes, totals = context["changes"], context["totals"]
    found = mentions(text, list(changes), totals)
    foreign = any(plain(e) in text for e in context["others"])
    out, handled = [], []

    def unverified(what):
        out.append(("COMPARISON-UNVERIFIED", "WARNING", f"«{what}»: comparación o superlativo que no se pudo comprobar; "
                    "verifíquelo contra los hechos"))

    for m in _COMPARATIVE.finditer(text):
        handled.append(m.span())
        left = [n for at, n in found if at < m.start() + len(m[1])]
        right = [n for at, n in found if at >= m.end()]
        if foreign or not left or not right or left[-1] == right[0]:
            unverified(m[0])
            continue
        a, b, more = left[-1], right[0], m[2] == "mas"
        verdicts = {}
        for label, i in (("en variación relativa", 1), ("en monto", 0)):
            x, y = changes[a][i], changes[b][i]
            if x is not None and y is not None and (i or changes[a][2] == changes[b][2]):
                verdicts[label] = (abs(x) > abs(y)) if more else (abs(x) < abs(y))
        if re.search(r"relativ|porcentu", text):
            verdicts.pop("en monto", None)
        if re.search(r"en monto|absolut", text):
            verdicts.pop("en variación relativa", None)
        if not verdicts:
            unverified(m[0])
        elif not any(verdicts.values()):
            out.append(("COMPARISON", "ERROR", f"«{m[0]}» es falso: {a} no cambia {m[2]} que {b}"))
        elif not all(verdicts.values()):
            true = next(k for k, v in verdicts.items() if v)
            out.append(("COMPARISON-AMBIGUOUS", "WARNING", f"«{m[0]}» solo es cierto {true}: añada «{true}» a la frase (con esas mismas palabras)"))

    for m in _SUPERLATIVE.finditer(text):
        handled.append(m.span())
        if foreign or not found:
            unverified(m[0])
            continue
        before = [n for at, n in found if at < m.start()]
        subject = before[-1] if before else found[0][1]
        named = [n for _at, n in found if n in totals and n != subject and subject in totals[n]]
        if re.search(r"\bentre (las|los) (lineas|partes|componentes)", text) and not named:
            named = [n for n, parts in totals.items() if subject in parts]
        pool = list(totals[named[0]]) if named else list(changes)
        falling = m[2] in ("caida", "baja", "retroceso")
        rising = m[2] in ("alza", "aumento", "crecimiento", "avance")
        metric = m[4] or ""
        verdicts = []
        for i, wanted in ((1, not metric.startswith("absolut")), (0, not metric.startswith(("relativ", "porcentu")))):
            values = {n: changes[n][i] for n in pool if changes[n][i] is not None
                      and (i == 1 or changes[n][2] == changes[subject][2])
                      and not (rising and changes[n][i] <= 0) and not (falling and changes[n][i] >= 0)}
            if wanted and len(values) > 1:
                size = {n: abs(v) for n, v in values.items()}
                best = min(size.values()) if m[1] == "menor" else max(size.values())
                verdicts.append(subject in size and size[subject] == best)
        if not verdicts:
            unverified(m[0])
        elif not any(verdicts):
            where = f"entre las partes de {named[0]}" if named else "entre todos los indicadores"
            out.append(("SUPERLATIVE", "ERROR", f"«{m[0]}» es falso para {subject} {where}"
                        + ("" if named else "; si vale solo dentro de un total, nómbrelo")))

    for m in _QUANTIFIER.finditer(text):
        if not _EXPLAINS.search(text):
            continue
        handled.append(m.span())
        total = next((t for _at, t in found if t in totals and any(p in totals[t] for _b, p in found)), None)
        if foreign or total is None:
            unverified(m[0])
            continue
        parts = list(dict.fromkeys(p for _at, p in found if p in totals[total]))     # «margen y comisiones»: suman juntos
        part = " + ".join(parts)
        limit = next(v for k, v in _LIMITS.items() if m[1].startswith(k))
        by_change = bool(_CHANGE.search(text)) or "explica" in text
        if by_change:
            moved = changes[total][0]
            ratio = sum(totals[total][p] * changes[p][0] for p in parts) / moved if moved else None
        else:
            level = context["levels"][total]
            ratio = sum(context["levels"][p] for p in parts) / level if level else None
        if ratio is None:
            unverified(m[0])
        elif ratio < limit:
            what = "del cambio" if by_change else "del total"
            out.append(("SHARE", "ERROR", f"«{m[1]}» es falso: {part} {'son' if len(parts) > 1 else 'es'} "
                        f"{float(ratio) * 100:.0f} % {what} de {total}"))

    for m in _LOOSE.finditer(text):
        if not any(a <= m.start() < b or m.start() <= a < m.end() for a, b in handled):
            unverified(m[0])
            break
    return out
