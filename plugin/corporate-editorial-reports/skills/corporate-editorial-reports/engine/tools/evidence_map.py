#!/usr/bin/env python3
"""Mapa de evidencias auxiliar (**[EXPERIMENTAL]**, CER-EVOLUTION-01, E1). Solo biblioteca estándar.

Registro de razonamiento: para cada proposición del plan anota pregunta, clase (hecho, cálculo, interpretación,
hipótesis, recomendación), respaldo, objeciones visibles en los propios datos, condiciones, información ausente y lecturas
alternativas, y el estado de su evidencia: compatible, insuficiente, contradictoria o incompatible. Solo la
incompatibilidad **comprobada** tiene efecto: `planned` no deja presentar ese texto como hecho confirmado. Lo demás avisa.
**No certifica** nada: una fuente válida no hace correcta una interpretación ni una relación numérica demuestra causa.
Las objeciones se buscan con reglas léxicas y aritméticas: su ausencia no significa que no existan.
"""

from __future__ import annotations

import re

import claims
import narrative
import pageplan
from txt_intake import plain

VERSION = "0.1"
_POSITIVE = re.compile(r"\b(mejor\w*|favorable\w*|avanz\w*|fortalez\w*|fortaleci\w*|ganamos|ganan\w*|solid\w*|recuper\w*"
                       r"|progres\w*|buen\w*|destaca\w*)\b")
_NEGATIVE = re.compile(r"\b(empeor\w*|peor\w*|deterior\w*|retroce\w*|desfavorable\w*|debilid\w*|preocupa\w*|perdemos"
                       r"|pierd\w*|rezag\w*)\b")
_NEGATED = re.compile(r"\b(no|sin|ni|tampoco|nunca)\s+(\w+\s+){0,2}$")
_GENERAL = re.compile(r"\b(todos?|todas?|generaliz\w*|en general|integral\w*|transversal\w*|en conjunto|global\w*)\b")
_CONTRAST = re.compile(r"\b(pero|aunque|mientras|salvo|excepto|sin embargo|en cambio|no obstante|foco\w*|atender|vigilar)\b")
_DEFINITION = re.compile(r"\b(reexpresad\w*|re-expresad\w*|cambio (?:de |en la )?(?:metodolog\w*|criterio|definicion|base"
                         r"|perimetro|alcance)|nueva metodologia|metodologia distinta|nuevo perimetro|perimetro distinto|"
                         r"alcance distinto|proforma|pro forma|no comparable\w*|cifras? preliminar\w*)")
_RESTATED = re.compile(r"\b(reexpresad|re-expresad|proforma|pro forma|preliminar)")       # condición, no incompatibilidad
_PARTIAL = re.compile(r"\b(periodo parcial|ejercicio parcial|cifras? parciales?|(?:solo|corresponde a|abarca) (?:\d+|tres|seis|"
                      r"nueve) (?:meses|trimestres)|enero a (?:marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre))\b")
# Bases que no se pueden relacionar sin conciliarlas: cada tupla reúne alternativas excluyentes.
_EXCLUSIVE = (("saldo promedio o de cierre", (r"\bpromedio\b|\b(?:saldo|cartera|activos?|patrimonio) medi[oa]s?\b",
                                              r"\bal cierre\b|\bde cierre\b")),
              ("base temporal", (r"\bacumulad\w*", r"\banualizad\w*", r"\btrimestral\w*", r"\bmensual\w*")),
              ("alcance", (r"(?<!no )\bconsolidad\w+", r"\bindividual\b|\bno consolidad\w+")),
              ("precios", (r"\bnominal\w*", r"\bprecios constantes\b|\ben terminos reales\b")))
_DENOMINATOR = re.compile(r"\b(?:sobre|como (?:proporcion|porcentaje) de)\s+(.+)$")
_RELATES = re.compile(r"\b(mas que|menos que|mayor que|menor que|frente a|supera\w*|por encima de|por debajo de|a mayor ritmo|"
                      r"mas rapido|al mismo ritmo)\b")
_ASSOCIATION = re.compile(r"\b(correlaci\w+|asociad\w+|relacion entre|se relaciona\w*|va de la mano|van de la mano)\b")
_SUPERLATIVE = re.compile(r"\b(lugar|posicion|puesto|encabeza\w*|lidera\w*|el mayor|la mayor|el menor|la menor)\b")
_LIMIT = re.compile(r"\b(no (?:es|son) comparables?|no comparables?|no (?:se )?permiten? comparar|distint[oa]s? (?:base|"
                    r"definicion|metodologia|denominador)\w*|cambio (?:de )?(?:metodologia|criterio|perimetro|alcance)|"
                    r"nueva metodologia|periodo parcial)\b")
_MOVES = re.compile(r"\b(sube\w*|subi\w+|crec\w+|aument\w+|baj[aoó]\w*|cae\w*|cay\w+|disminu\w+|reduc\w+|mejor\w+|empeor\w+|"
                    r"deterior\w+|retroce\w+|avanz\w+|gana\w*|pierd\w+|perdi\w+)\b")
STATES = ("compatible", "insuficiente", "contradictoria", "incompatible")
FACTUAL = ("hecho declarado", "cálculo reproducible")      # clases que el informe presenta como confirmadas
_BASIS = {"promedio": r"\bpromedio\b|\bmedi[oa]\b", "saldo de cierre": r"\bcierre\b|\bfinal\b|\bsaldo\b",
          "acumulado": r"\bacumulad\w*", "anualizado": r"\banualizad\w*"}


def _issue(code, level, message, **extra):
    return {"code": code, "level": level, "message": message, **extra}


def compatibility(intake: dict, table: dict, texts=()) -> list:
    """Incompatibilidades y condiciones de los datos. `level`: alta (cambia la lectura), media, informativa.
    El motor ya rechaza períodos de distinta clase, valores en conflicto y unidades que cambian; esto no lo repite."""
    out = []
    old, new = (p[2] for p in intake["periods"])
    entities = [e for e in intake["entities"]]
    for name, rows in table.items():
        missing = [e for e in entities if e not in rows]
        if len(entities) > 1 and missing:
            out.append(_issue("UNIVERSE", "media", f"«{name}» no tiene dato para {', '.join(missing)}: la posición se refiere "
                                                   f"solo a las {len(rows)} entidades con dato", indicator=name))
        polarities = {r[s]["polarity"] for r in rows.values() for s in ("old", "new")}
        if len(polarities - {None}) > 1:
            out.append(_issue("POLARITY-MIXED", "alta", f"«{name}» declara sentidos opuestos según la entidad o el período",
                              indicator=name))
    names = list(table)
    signature = {n: (frozenset(r[s]["unit"] for r in table[n].values() for s in ("old", "new")),
                     tuple(sorted((e, r["old"]["value"], r["new"]["value"]) for e, r in table[n].items()))) for n in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if signature[a] == signature[b]:
                out.append(_issue("DUPLICATE-INDICATOR", "media", f"«{a}» y «{b}» tienen exactamente las mismas cifras: "
                                  "compruebe si es el mismo registro repetido; no son dos evidencias", indicator=a))
    if len(entities) > 1:
        rows_of = {e: tuple((n, table[n][e]["old"]["value"], table[n][e]["new"]["value"]) for n in names if e in table[n])
                   for e in entities}
        for i, a in enumerate(entities):
            for b in entities[i + 1:]:
                if rows_of[a] and rows_of[a] == rows_of[b] and len(rows_of[a]) > 1:
                    out.append(_issue("DUPLICATE-ENTITY", "alta", f"«{a}» y «{b}» tienen cifras idénticas en todos los "
                                                                  "indicadores: posible copia de filas"))
    origins = sorted({s.get("title") or s.get("file") for s in intake.get("sources") or []})
    if len(origins) == 1:
        out.append(_issue("SINGLE-ORIGIN", "informativa", "todas las cifras vienen de un solo origen: no hay contraste "
                                                          "independiente"))
    elif origins:
        by_period = {}
        for o in intake["observations"]:
            by_period.setdefault(o["period"][2], set()).add(o["file"])
        if by_period.get(old) and by_period.get(new) and not by_period[old] & by_period[new] and len(by_period[old]) == 1:
            out.append(_issue("SOURCE-PER-PERIOD", "informativa", f"{old} y {new} vienen de archivos distintos: confirme que "
                                                                  "usan las mismas definiciones"))
    out += _notes(texts, names, old, new)
    kinds = {key: [n for n in names if re.search(pattern, plain(n))] for key, pattern in _BASIS.items()}
    used = [k for k, v in kinds.items() if v]
    if len(used) > 1:
        out.append(_issue("BASIS-MIXED", "media", "hay indicadores de distinta base (" + "; ".join(
            f"{k}: {', '.join(kinds[k])}" for k in used) + "): no los relacione sin conciliar la base"))
    return out


def _notes(texts, names: list, old: str, new: str) -> list:
    """Avisos escritos en los propios archivos. Solo dos casos son incompatibilidad comprobada: un cambio de método, alcance
    o perímetro que **nombra** el indicador, y un período parcial declarado para uno solo de los dos períodos."""
    out, seen = [], set()
    for label, raw in texts:
        text = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
        for number, line in enumerate(text.splitlines(), 1):
            flat = plain(line)
            where = f"{label}, línea {number}: el archivo avisa"
            part = _PARTIAL.search(flat)
            if part and (plain(old) in flat) != (plain(new) in flat):
                out.append(_issue("PERIOD-PARTIAL", "alta", f"{where} «{part.group(1)}» en uno solo de los dos períodos: los "
                                  "flujos y conteos no son comparables"))
            found = _DEFINITION.search(flat)
            if not found or _NEGATED.search(flat[:found.start()]):
                continue
            named = [] if _RESTATED.search(flat) else [n for n in names if plain(n) in flat]
            if named:
                out.append(_issue("METHOD-CHANGE", "alta", f"{where} «{found.group(1)}» para {', '.join(named)}: su cambio "
                                  "entre períodos no es comparable", blocks=named))
            elif (label, found.group(1)) not in seen:
                seen.add((label, found.group(1)))
                out.append(_issue("DEFINITION-CHANGE", "alta", f"{where} «{found.group(1)}»; compruebe que los dos períodos "
                                  "son comparables antes de interpretar el cambio", open=not _RESTATED.search(flat)))
    return out


def conflict(a: str, b: str) -> str:
    """Motivo por el que dos indicadores no se pueden relacionar (base o denominador excluyentes), o cadena vacía."""
    x, y = plain(a), plain(b)
    for label, patterns in _EXCLUSIVE:
        first = {i for i, p in enumerate(patterns) if re.search(p, x)}
        second = {i for i, p in enumerate(patterns) if re.search(p, y)}
        if first and second and not first & second:
            return f"«{a}» y «{b}» usan distinta base ({label})"
    under, over = _DENOMINATOR.search(x), _DENOMINATOR.search(y)
    if under and over and under.group(1).strip() != over.group(1).strip():
        return f"«{a}» y «{b}» tienen denominadores distintos"
    return ""


def states_limit(text: str) -> bool:
    """¿El propio texto declara que las cifras no se pueden comparar?"""
    return bool(_LIMIT.search(plain(text)))


def _spec_names(spec: dict, indicators: dict) -> list:
    """Indicadores que una afirmación calculada relaciona entre sí."""
    out = []
    for key in ("indicator", "subject", "reference", "total", "part", "per"):
        value = spec.get(key)
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, str) and item in indicators:
                out.append(indicators[item])
    return list(dict.fromkeys(out))


def _state(flat, stated, used, cited, specs, indicators, issues, table, against, missing):
    """(estado, motivos). Precedencia: incompatible, contradictoria, insuficiente, compatible. `stated`: hechos que el
    propio texto escribe (no solo los que declara como apoyo)."""
    mine = [specs[r] for r in used if r in specs]
    related = [_spec_names(s, indicators) for s in mine]
    names = list(dict.fromkeys(cited + [n for group in related for n in group]))
    if _RELATES.search(flat):
        related.append(cited)
    broken = []
    for group in related:
        broken += [c for i, a in enumerate(group) for b in group[i + 1:] if (c := conflict(a, b))]
    changes = any(r.split(".")[-1] in ("delta", "pct", "delta_abs", "pct_abs") for r in used) or \
        any("change" in str(s.get("op")) or s.get("op") == "contribution" or s.get("of") == "change" for s in mine)
    short = []
    for issue in issues if changes else ():
        if issue["code"] == "METHOD-CHANGE":
            broken += [f"cambio de método declarado para «{n}»" for n in names if n in issue["blocks"]]
        elif issue["code"] == "PERIOD-PARTIAL":
            broken += [f"período parcial declarado: «{n}» no es comparable" for n in names
                       if n in table and claims.unit_kind(next(iter(table[n].values()))["new"]["unit"]) in ("money", "count")
                       and not re.search(r"\bsaldo\b|\bcierre\b", plain(n))]
        elif issue["code"] == "DEFINITION-CHANGE" and issue.get("open"):
            short.append("el archivo avisa un cambio de definición sin decir a qué indicador afecta")
    short += [m for m in missing if m.startswith(("los datos no permiten atribuir causa", "no cita ningún hecho"))]
    if _ASSOCIATION.search(flat):
        short.append("con dos períodos no se puede medir una asociación, y una asociación no sería causa")
    if _SUPERLATIVE.search(flat) and any(i["code"] == "UNIVERSE" and i["indicator"] in names for i in issues):
        short.append("posición o superlativo sobre un universo incompleto")
    asserts = stated or _MOVES.search(flat) or _RELATES.search(flat) or any(plain(n) in flat for n in names)
    if broken and not asserts:      # un rótulo apoyado en esos datos no afirma la comparación: se avisa, no se bloquea
        short.append("se apoya en datos que no se pueden comparar, sin afirmar la comparación")
        broken = []
    if broken:
        return "incompatible", list(dict.fromkeys(broken))
    if against:
        return "contradictoria", list(dict.fromkeys(against))
    if short:
        return "insuficiente", list(dict.fromkeys(short))
    return "compatible", []


# ------------------------------------------------------------------------------------------------ proposiciones
def _propositions(plan: dict):
    """(clave como en la hoja de revisión, página de contenido, pregunta, texto, tipo, apoyos)."""
    summary = plan.get("summary")
    if summary:
        yield "summary.headline", None, "Resumen ejecutivo", summary["headline"], None, summary.get("basis") or []
        for n, s in enumerate(summary["statements"], 1):
            yield f"summary.s{n}", None, "Resumen ejecutivo", s["text"], s["kind"], s.get("support") or []
    for number, page in enumerate(plan["pages"], 1):
        question = page["question"]
        yield f"p{number}.headline", number, question, page["headline"], None, page.get("basis") or []
        if page.get("lead"):
            yield f"p{number}.lead", number, question, page["lead"], "reading", page.get("basis") or []
        for n, s in enumerate(page["statements"], 1):
            yield f"p{number}.s{n}", number, question, s["text"], s["kind"], s.get("support") or []


def _says(pattern, text: str) -> bool:
    """Afirma el juicio: ni negado ni como propósito («recuperar la puntualidad» no dice que se haya recuperado)."""
    return any(not _NEGATED.search(text[:m.start()]) and not re.search(r"(?:ar|er|ir)$", m.group(0))
               for m in pattern.finditer(text))


def _classify(text, kind, facts, refs, verified) -> str:
    if claims.only_claims(text, verified):
        return "hecho declarado" if all(facts[r]["kind"] == "declarado" for r in refs) else "cálculo reproducible"
    return {"hypothesis": "hipótesis", "recommendation": "recomendación",
            "research": "pregunta abierta"}.get(kind, "interpretación")


def _pct(fig, row) -> str:
    return fig.pct(row["pct"]) if row["pct"] is not None else "sin variación relativa"


def build(plan: dict, facts: dict, intake: dict, table: dict, fig, specs=(), indicators=None, texts=()) -> dict:
    """El mapa completo. `specs`: afirmaciones pedidas por el plan; `indicators`: {I01: nombre}."""
    focus = pageplan.focus_of(intake)
    indicators = indicators or {}
    verified = narrative.verified_claims(facts)
    ratios = {s.get("id"): (indicators.get(s.get("indicator")), indicators.get(s.get("per")))
              for s in specs or [] if isinstance(s, dict) and s.get("op") == "ratio"}
    mine = {n: rows[focus] for n, rows in table.items() if focus in rows}
    verdicts = {n: pageplan.verdict(row, pageplan.polarity_of(table[n])) for n, row in mine.items()}
    located = {did: f"{o['file']}, línea {o['line']}" for did, o in (intake.get("by_id") or {}).items()}
    by_id = {s.get("id"): s for s in specs or [] if isinstance(s, dict)}
    issues = compatibility(intake, table, texts)
    records = []
    for key, page, question, text, kind, support in _propositions(plan):
        if not text:
            continue
        refs = [r for r in narrative._REF.findall(text) if r in facts]
        used = list(dict.fromkeys(refs + [s for s in support if s in facts]))
        shown = narrative.resolve(text, facts)
        flat = plain(shown)
        cited = list(dict.fromkeys(facts[r]["indicator"] for r in used if facts[r].get("indicator") in table))
        data = list(dict.fromkeys(d for r in used for d in facts[r].get("data") or []))
        klass = _classify(text, kind, facts, refs, verified)
        against, conditions, missing, other = [], [], [], []
        judged = klass in ("interpretación", "hipótesis", "recomendación")     # una frase calculada se sostiene sola
        acknowledged = bool(_CONTRAST.search(flat)) or (_says(_POSITIVE, flat) and _says(_NEGATIVE, flat))
        if judged and not acknowledged:
            for words, contrary, label in ((_POSITIVE, "retroceso", "retroceden"), (_NEGATIVE, "mejora", "mejoran")):
                if not _says(words, flat):
                    continue
                inside = [n for n in cited if verdicts.get(n) == contrary]
                outside = [n for n, v in verdicts.items() if v == contrary and n not in cited]
                supported = any(verdicts.get(n) not in (contrary, None) for n in cited)
                if inside and (not supported or _GENERAL.search(flat)):      # nada de lo citado sostiene el juicio
                    against.append(f"indicadores citados que {label}: {', '.join(inside)}")
                if outside and _GENERAL.search(flat):
                    against.append(f"fuera de lo citado, {label}: {', '.join(outside)}")
        for found in pageplan.verified_totals(intake, table, signed=True):
            if judged and not acknowledged and found["total"] in cited and found["total"] in mine:
                way = mine[found["total"]]["delta"]
                opposite = [p for p, s in zip(found["parts"], found["signs"])
                            if p in mine and s * mine[p]["delta"] * way < 0 and plain(p) not in flat]
                if opposite and way:            # un contrapeso no desmiente una frase sobre el total, salvo que diga «todo»
                    (against if _GENERAL.search(flat) else other).append(
                        f"partes que van en sentido contrario a «{found['total']}»: {', '.join(opposite)}")
        statistical = [facts[r] for r in used if facts[r].get("stat")]
        for item in statistical:
            conditions += item["stat"]["limits"]
        if any(item["operation"] in ("proyección", "escenario") for item in statistical) and klass in FACTUAL:
            klass = "proyección condicionada"
        if not statistical and (any(r.split(".")[-1] in ("delta", "pct", "delta_abs", "pct_abs") for r in used) or
                                any(facts[r].get("claim") and facts[r].get("derivations") for r in used)):
            conditions.append("dos períodos: describe una variación, no una tendencia")
        if any(r.split(".")[-1] in ("rank", "rank_old", "leader", "highest") for r in used) or \
                re.search(r"\b(lugar|posicion|puesto|encabeza|lidera)\b", flat):
            conditions.append(f"la posición depende también de las demás: universo de {len(intake['entities'])} entidades")
        for ident, (name, per) in ratios.items():
            if ident in used and name in mine and per in mine:
                conditions.append("cociente de dos cifras declaradas: no comprueba que tengan el mismo alcance")
                if mine[per]["delta"]:
                    other.append(f"el cociente se mueve también por el denominador: «{name}» {_pct(fig, mine[name])}, "
                                 f"«{per}» {_pct(fig, mine[per])}")
                else:
                    other.append(f"denominador «{per}» sin cambio: el cociente repite el movimiento de «{name}», no añade otro")
        if narrative._CAUSAL.search(flat) or kind == "hypothesis":
            missing.append("los datos no permiten atribuir causa: haría falta un dato que distinga esta explicación de otra")
        if klass == "recomendación":
            missing.append("sin meta, plazo ni responsable declarados en los datos")
        if klass == "interpretación" and not used:
            missing.append("no cita ningún hecho")
        state, why = _state(flat, refs, used, cited, by_id, indicators, issues, table, against, missing)
        records.append({
            "state": state, "why": why, "key": key, "page": page, "question": narrative.resolve(question, facts), "text": shown, "class": klass,
            "scope": {"entities": list(dict.fromkeys(facts[r]["entity"] for r in used if facts[r].get("entity"))),
                      "indicators": cited, "periods": [p[2] for p in intake["periods"]],
                      "units": sorted({table[n][e]["new"]["unit"] for n in cited for e in table[n]})},
            "support": [{"fact": r, "text": facts[r]["text"], "kind": facts[r]["kind"]} for r in used],
            "locators": [located[d] for d in data if d in located][:12],
            "origins": len({located[d].split(",")[0] for d in data if d in located}),
            "method": "cálculo del motor" if statistical or any(facts[r].get("derivations") for r in used)
                      else "cifra declarada",
            **({"statistics": [dict(facts[r]["stat"], claim=r) for r in used if facts[r].get("stat")]} if statistical else {}),
            "against": list(dict.fromkeys(against)), "conditions": list(dict.fromkeys(conditions)),
            "missing": missing, "alternatives": other})
    counts = {}
    for r in records:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    return {"version": VERSION, "compatibility": issues, "propositions": records,
            "summary": {"classes": counts, "states": {s: sum(r["state"] == s for r in records) for s in STATES},
                        "with_objections": sum(bool(r["against"]) for r in records),
                        "without_support": sum(not r["support"] for r in records)},
            "note": "Registro auxiliar: no certifica fuentes ni causas. Sin objeción registrada no significa sin objeción."}


def markdown(doc: dict) -> str:
    """Versión legible: primero lo que conviene mirar."""
    out = ["# Mapa de evidencias (auxiliar)", "", doc["note"], "", "## Compatibilidad de los datos", ""]
    out += [f"- **{i['level']}** · {i['message']}" for i in doc["compatibility"]] or ["- sin observaciones"]
    out += ["", "## Estado de la evidencia", "", " · ".join(f"{s}: {n}" for s, n in doc["summary"]["states"].items())]
    flagged = [r for r in doc["propositions"] if r["state"] != "compatible" or r["missing"] or r["alternatives"]]
    flagged.sort(key=lambda r: -STATES.index(r["state"]))
    out += ["", "## Proposiciones que piden mirada", ""]
    if not flagged:
        out.append("- ninguna objeción ni ausencia detectada por estas reglas")
    for r in flagged:
        out += [f"### {r['key']} · {r['class']} · evidencia {r['state']}", "", f"> {r['text']}", ""]
        out += [f"- {r['state'].capitalize()}: {x}" for x in r["why"] if r["state"] in ("incompatible", "insuficiente")]
        out += [f"- En contra: {x}" for x in r["against"]] + [f"- Falta: {x}" for x in r["missing"]]
        out += [f"- Otra lectura: {x}" for x in r["alternatives"]] + [""]
    out += ["", "## Todas", "", "| Clave | Clase | Estado | Hechos | Orígenes | Texto |", "|---|---|---|---|---|---|"]
    out += [f"| {r['key']} | {r['class']} | {r['state']} | {len(r['support'])} | {r['origins']} | {r['text'].replace('|', '/')} |"
            for r in doc["propositions"]]
    return "\n".join(out) + "\n"


def notes_by_key(doc: dict) -> dict:
    """{clave de revisión: aviso corto} para que la hoja de revisión muestre la objeción junto al texto."""
    out = {}
    for r in doc["propositions"]:
        parts = [f"Evidencia {r['state']}: {x}" for x in r["why"]
                 if r["state"] in ("incompatible", "insuficiente") and x not in r["missing"]] \
            + [f"En contra: {x}" for x in r["against"]] + [f"Otra lectura: {x}" for x in r["alternatives"]] \
            + [f"Falta: {x}" for x in r["missing"]]
        if parts:
            out[r["key"]] = " · ".join(parts)
    return out
