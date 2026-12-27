#!/usr/bin/env python3
"""Lectura de datos en TXT para un informe comparativo (**[EXPERIMENTAL]**, CER-MACRO-04; series: CER-FINAL-VALIDATION).

Con más de dos períodos de la misma clase, la comparación principal usa un par (ver `comparison_pair`) y la serie completa se
conserva aparte para analizarla: el motor de comparación no cambia.

Convierte archivos de texto en observaciones (entidad, indicador, unidad, período, valor, archivo y línea) y en un
`report-input` v0.2 que se valida y recalcula con las etapas existentes. Solo biblioteca estándar; no usa red.

Reglas deliberadas:
- Ninguna línea se descarta en silencio: lo que no se entiende se informa con su número de línea.
- No se adivina el formato numérico: «1.234» sin otra pista es ambiguo y se rechaza.
- Un dato ausente es un hueco, nunca un cero. Dos valores distintos para lo mismo son un conflicto y no se usan.
- No se infiere si «más» es mejor: solo cuenta si el archivo lo declara en una columna «Mejor».

Formatos admitidos (separador `|`, `;` o tabulador):
    Entidad: <nombre>            Período: <2025 | 2025-T1 | S1 2025 | 2025-03>        Fuente: <título>
    Entidad foco: <nombre>       (la entidad propia en una comparación)
    Indicador | Unidad | 2025 | 2026 [| Mejor]           (columnas de período)
    Indicador | Unidad | Banco A | Banco B [| Mejor]     (columnas de entidad; requiere «Período:»)
    Entidad | Indicador | Unidad | Período | Valor       (formato largo)
    <Indicador>: <valor> [unidad]                        (con «Entidad:» y «Período:» vigentes)
    Composición: <Total> = <Parte 1> + <Parte 2> [+ …]   (relación declarada; solo se usa si la suma coincide)
Columnas opcionales «Archivo» y «Línea» (formato largo): anclan cada cifra transcrita a un documento original, y
`verify_anchors` comprueba que la cifra aparezca realmente en esa línea (CER-MACRO-05).
"""

from __future__ import annotations

import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation

import series

INTAKE_VERSION = "0.1"
MAX_FILES, MAX_BYTES, MAX_OBSERVATIONS = 20, 1024 * 1024, 2000
OWN = "__organizacion__"   # observaciones sin entidad declarada: son de la organización del informe

_META = {"entidad": "entity", "banco": "entity", "entidad foco": "focus", "entidad informante": "focus",
         "periodo": "period", "fuente": "source_title", "moneda": "currency", "organizacion": "focus",
         "composicion": "composition"}
_COLUMNS = {"indicador": "indicator", "metrica": "indicator", "concepto": "indicator", "variable": "indicator",
            "unidad": "unit", "periodo": "period", "ano": "period", "entidad": "entity", "banco": "entity",
            "institucion": "entity", "valor": "value", "mejor": "polarity", "polaridad": "polarity",
            "archivo": "anchor_file", "linea": "anchor_line"}
_MISSING = {"", "-", "—", "–", "s/d", "n/d", "nd", "n/a", "na", "sin dato", "sin datos", "no disponible"}
_POLARITY = {"mayor": "higher", "alto": "higher", "higher": "higher", "menor": "lower", "bajo": "lower", "lower": "lower"}
_MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
           "noviembre", "diciembre")
_UNIT_SUFFIX = re.compile(r"^\s*([+\-−]?[\d.,\s\u00a0\u202f]+)\s*(%|pp|[A-Za-zÁÉÍÓÚáéíóúñ$€][^\d|;]{0,24})?\s*$")


def plain(text) -> str:
    """Minúsculas sin acentos (para reconocer claves; nunca para mostrar)."""
    return "".join(c for c in unicodedata.normalize("NFKD", str(text).strip().lower()) if not unicodedata.combining(c))


def _part(word: str, n: int, year: int):
    """Semestre o trimestre escrito con palabras, con la misma clave que «S1 2025» o «T2 2025»."""
    if word == "semestre" and n > 2:
        return None
    letter = "S" if word == "semestre" else "T"
    return ("semester" if letter == "S" else "quarter"), (year, n), f"{letter}{n} {year}"


def parse_period(text):
    """(clase, orden, etiqueta) o None. Clases: year, semester, quarter, month."""
    t, p = str(text).strip(), plain(text)
    if m := re.fullmatch(r"(?:fy\s*|ano\s*|ejercicio\s*)?((?:19|20)\d\d)", p):
        return "year", (int(m[1]), 0), m[1]
    for pattern, kind in ((r"((?:19|20)\d\d)[\s\-]*([ts])([1-4])", None), (r"([ts])([1-4])[\s\-]*((?:19|20)\d\d)", "rev"),
                          (r"([1-4])([ts])[\s\-]*((?:19|20)?\d\d)", "num")):
        if m := re.fullmatch(pattern, p):
            if kind is None:
                year, letter, n = int(m[1]), m[2], int(m[3])
            elif kind == "rev":
                letter, n, year = m[1], int(m[2]), int(m[3])
            else:
                n, letter, year = int(m[1]), m[2], int(m[3])
            year += 2000 if year < 100 else 0
            if letter == "s" and n > 2:
                return None
            return ("quarter" if letter == "t" else "semester"), (year, n), f"{letter.upper()}{n} {year}"
    # como se escribe en español: «1er semestre 2025», «segundo trimestre de 2025», «semestre 1 2025»
    spoken = (r"(?:([1-4])\s*\.?\s*(?:er|ro|do|to|o|°)?\.?|(primero?|segundo|tercero?|cuarto))\s*(semestre|trimestre)"
              r"(?:\s+(?:de|del))?\s+((?:19|20)\d\d)")
    if m := re.fullmatch(spoken, p):
        n = int(m[1]) if m[1] else {"pri": 1, "seg": 2, "ter": 3, "cua": 4}[m[2][:3]]
        return _part(m[3], n, int(m[4]))
    if m := re.fullmatch(r"(semestre|trimestre)\s+([1-4])(?:\s+(?:de|del))?[\s\-]+((?:19|20)\d\d)", p):
        return _part(m[1], int(m[2]), int(m[3]))
    if m := re.fullmatch(r"((?:19|20)\d\d)-(0[1-9]|1[0-2])", p):
        return "month", (int(m[1]), int(m[2])), t
    if m := re.fullmatch(r"([a-z]{3,10})\.?[\s\-]*(?:de\s+)?((?:19|20)\d\d)", p):
        for i, name in enumerate(_MONTHS, 1):
            if m[1] in (name, name[:3]):
                return "month", (int(m[2]), i), f"{name.capitalize()} {m[2]}"
    return None


def _number_style(tokens) -> str:
    """«es» (1.234,5), «en» (1,234.5), «mixed» o «unknown» según las cifras de un archivo."""
    es = en = False
    for tok in tokens:
        t = re.sub(r"[\s\u00a0\u202f%+\-−]", "", tok)
        if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+|\d+,\d{1,2}|\d+,\d{4,}|\d{1,3}(\.\d{3}){2,}", t):
            es = True
        elif re.fullmatch(r"\d{1,3}(,\d{3})+\.\d+|\d+\.\d{1,2}|\d+\.\d{4,}|\d{1,3}(,\d{3}){2,}", t):
            en = True
    return "mixed" if es and en else "es" if es else "en" if en else "unknown"


def parse_number(token: str, style: str):
    """Decimal o None. Lanza ValueError si es ambiguo."""
    t = re.sub(r"[\s\u00a0\u202f]", "", str(token)).replace("−", "-").rstrip("%")
    if not re.fullmatch(r"[+\-]?\d[\d.,]*", t):
        return None
    if style == "unknown" and re.fullmatch(r"[+\-]?\d{1,3}[.,]\d{3}", t):
        raise ValueError(f"«{token}» puede ser miles o decimales: escriba decimales en otra cifra o quite el separador")
    if style == "en":
        if not re.fullmatch(r"[+\-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?", t):
            return None
        t = t.replace(",", "")
    else:
        if not re.fullmatch(r"[+\-]?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?", t):
            return None
        t = t.replace(".", "").replace(",", ".")
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


def _split(line: str):
    for sep in ("|", "\t", ";"):
        if sep in line:
            cells = [c.strip() for c in line.split(sep)]
            if sep == "|" and line.startswith("|") and line.endswith("|"):   # tablas con borde «| a | b |»
                cells = cells[1:-1]   # sin borde, una última celda vacía es un dato vacío y se conserva
            return cells
    return None


def _header(cells):
    """Describe las columnas de una cabecera, o None si la fila no es una cabecera."""
    cols = []
    for cell in cells:
        key = _COLUMNS.get(plain(cell))
        if key:
            cols.append((key, cell))
        elif parse_period(cell):
            cols.append(("period_column", parse_period(cell)))
        else:
            cols.append(("entity_column", cell))
    kinds = [k for k, _ in cols]
    return cols if "indicator" in kinds and len(cells) >= 2 else None


MAX_SERIES = 120                                # diez años de datos mensuales


def comparison_pair(periods: list, wanted=None) -> tuple:
    """((anterior, actual), motivo). Con más de dos períodos: el par declarado en `wanted`; si no, el último frente al mismo
    período del año anterior (así no se mezcla estacionalidad) y, si no existe, frente al inmediatamente anterior."""
    ordered = sorted(periods, key=lambda p: (p[0], p[1]))
    if wanted:
        chosen = []
        for text in wanted:
            found = parse_period(text)
            match = [p for p in ordered if found and p[2] == found[2]]
            if not match:
                return None, f"el período «{text}» no está en los datos"
            chosen.append(match[0])
        if len(chosen) != 2 or chosen[0][2] == chosen[1][2]:
            return None, "indique exactamente dos períodos distintos"
        return tuple(sorted(chosen, key=lambda p: (p[0], p[1]))), "períodos indicados en la solicitud"
    last = ordered[-1]
    kind, (year, part), _label = last
    if kind != "year":
        same = [p for p in ordered if p[1] == (year - 1, part)]
        if same:
            return (same[0], last), "mismo período del año anterior, para no mezclar estacionalidad"
    return (ordered[-2], last), "los dos períodos más recientes"


def parse(files, compare=None) -> dict:
    """`files`: lista de (nombre, bytes). Devuelve observaciones, fuentes, períodos y hallazgos."""
    findings, rejected, observations, sources, focus = [], [], [], [], None
    compositions = []

    def note(code, severity, message, where=None):
        findings.append({"code": code, "severity": severity, "message": message, **({"where": where} if where else {})})

    if not files or len(files) > MAX_FILES:
        note("TXT-NO-FILES", "ERROR", f"Se admiten entre 1 y {MAX_FILES} archivos TXT.")
        files = []
    for index, (name, raw) in enumerate(files, 1):
        sid = f"S-{index:02d}"
        if len(raw) > MAX_BYTES:
            note("TXT-TOO-LARGE", "ERROR", f"{name}: supera 1 MiB.")
            continue
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
            note("TXT-ENCODING", "WARNING", f"{name}: no es UTF-8; se leyó como Windows-1252. Revise los acentos.")
        lines = text.splitlines()
        numeric = []
        for line in lines:
            cells = _split(line) or re.split(r":\s+", line.strip(), maxsplit=1)[1:]
            for cell in cells or []:
                if m := _UNIT_SUFFIX.match(cell):
                    numeric.append(m[1])
        style = _number_style(numeric)
        if style == "mixed":
            note("TXT-NUMBER-STYLE", "ERROR", f"{name}: mezcla coma y punto decimal; unifique el formato.")
            continue
        source = {"id": sid, "file": name, "title": None}
        sources.append(source)
        entity, period, header, currency = None, None, None, None

        def add(number, line_no, label, unit, per, ent, polarity=None, anchor=None):
            value_text, unit = str(number).strip(), (unit or "").strip()
            if plain(value_text) in _MISSING:
                note("TXT-VALUE-MISSING", "INFO", f"{name}:{line_no}: sin dato para «{label}» ({per[2]}).")
                return
            m = _UNIT_SUFFIX.match(value_text)
            if not m:
                rejected.append({"file": name, "line": line_no, "reason": f"«{value_text}» no es una cifra"})
                return
            token, suffix = m[1].strip(), (m[2] or "").strip()
            if not unit:
                unit = suffix
            elif suffix and suffix != unit:
                rejected.append({"file": name, "line": line_no, "reason": f"unidad contradictoria: «{suffix}» y «{unit}»"})
                return
            try:
                value = parse_number(token, style)
            except ValueError as exc:
                rejected.append({"file": name, "line": line_no, "reason": str(exc)})
                return
            if value is None or not unit:
                rejected.append({"file": name, "line": line_no,
                                 "reason": "falta la unidad" if value is not None else f"«{token}» no es una cifra"})
                return
            observations.append({"source": sid, "file": name, "line": line_no, "entity": ent or OWN,
                                 "indicator": label.strip(), "unit": unit, "period": per, "value": value,
                                 "polarity": polarity, **({"anchor": anchor} if anchor else {})})

        for line_no, line in enumerate(lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or re.fullmatch(r"[|\-=:+\s]+", stripped):
                continue
            meta = re.match(r"^([^:|;\t]{2,30}):\s*(.*)$", stripped)
            if meta and plain(meta[1]) == "composicion":
                total, _, parts = meta[2].partition("=")
                parts = [p.strip() for p in parts.split("+") if p.strip()]
                signs = [-1 if p.startswith("(-)") else 1 for p in parts]        # «(-) Cuenta» resta del total
                parts = [p.removeprefix("(-)").strip() for p in parts]
                if total.strip() and len(parts) >= 2:
                    compositions.append({"total": total.strip(), "parts": parts, "file": name, "line": line_no,
                                         **({"signs": signs} if -1 in signs else {})})
                else:
                    rejected.append({"file": name, "line": line_no, "reason": "composición sin «Total = A + B»"})
                header = None
                continue
            if meta and plain(meta[1]) in _META:
                key, val = _META[plain(meta[1])], meta[2].strip()
                header = None
                if key == "entity":
                    entity = val
                elif key == "focus":
                    focus = val
                elif key == "period":
                    period = parse_period(val)
                    if period is None:
                        rejected.append({"file": name, "line": line_no, "reason": f"período no reconocido: «{val}»"})
                elif key == "source_title":
                    source["title"] = val
                else:
                    currency = val
                continue
            cells = _split(stripped)
            if cells:
                found = _header(cells)
                if found:
                    header = found
                    continue
                if header is None:
                    rejected.append({"file": name, "line": line_no, "reason": "fila de tabla sin cabecera reconocida"})
                    continue
                # las hojas de cálculo omiten la última celda vacía: si la que falta es la opcional «Mejor», se completa
                if len(cells) == len(header) - 1 and header[-1][0] == "polarity" and plain(cells[-1]) not in _POLARITY:
                    cells = [*cells, ""]
                if len(cells) != len(header):
                    rejected.append({"file": name, "line": line_no,
                                     "reason": f"{len(cells)} columnas; la cabecera declara {len(header)}"})
                    continue
                row = {k: c for (k, _), c in zip(header, cells)
                       if k in ("indicator", "unit", "period", "entity", "value", "polarity", "anchor_file", "anchor_line")}
                label = row.get("indicator", "")
                polarity = _POLARITY.get(plain(row.get("polarity", "")))
                if row.get("polarity", "").strip() and polarity is None:
                    note("TXT-POLARITY", "WARNING", f"{name}:{line_no}: «{row['polarity']}» no es «mayor» ni «menor».")
                if not label:
                    rejected.append({"file": name, "line": line_no, "reason": "falta el indicador"})
                    continue
                period_cols = [(spec, c) for (k, spec), c in zip(header, cells) if k == "period_column"]
                entity_cols = [(spec, c) for (k, spec), c in zip(header, cells) if k == "entity_column"]
                row_period = parse_period(row["period"]) if row.get("period") else period
                row_entity = row.get("entity") or entity
                if period_cols:
                    for spec, cell in period_cols:
                        add(cell, line_no, label, row.get("unit"), spec, row_entity, polarity)
                elif row_period is None:
                    rejected.append({"file": name, "line": line_no, "reason": "no se conoce el período (añada «Período:»)"})
                elif "value" in row:
                    anchor = (row.get("anchor_file"), row.get("anchor_line")) if row.get("anchor_file") else None
                    add(row["value"], line_no, label, row.get("unit"), row_period, row_entity, polarity, anchor)
                elif entity_cols:
                    for ent, cell in entity_cols:
                        add(cell, line_no, label, row.get("unit"), row_period, ent, polarity)
                else:
                    rejected.append({"file": name, "line": line_no, "reason": "la tabla no tiene columna de valor"})
                continue
            number = meta and _UNIT_SUFFIX.match(meta[2])
            if number and plain(meta[1]) in ("nota", "aviso", "advertencia", "observacion") and len((number[2] or "").split()) > 1:
                rejected.append({"file": name, "line": line_no, "reason": "aviso del archivo: no es un dato"})
                continue
            if number and period is not None:
                add(meta[2], line_no, meta[1], "" if not currency else "", period, entity)
                continue
            rejected.append({"file": name, "line": line_no, "reason": "línea no interpretada"})
        if len(observations) > MAX_OBSERVATIONS:
            note("TXT-TOO-MANY", "ERROR", f"Más de {MAX_OBSERVATIONS} observaciones.")
            observations = observations[:MAX_OBSERVATIONS]
    result = _validate(observations, sources, rejected, findings, focus, compare)
    unique = {(plain(c["total"]), tuple(sorted((plain(x), s) for x, s in zip(c["parts"], c.get("signs") or [1] * len(c["parts"]))))):
              c for c in compositions}
    result["compositions"] = list(unique.values())   # la misma composición repetida en varios archivos cuenta una vez
    totals_declared = [plain(c["total"]) for c in result["compositions"]]
    for name in sorted({n for n in totals_declared if totals_declared.count(n) > 1}):
        result["findings"].append({"code": "TOTAL-CONFLICT", "severity": "WARNING",
                                   "message": "Un total tiene dos composiciones distintas: no se usa ninguna."})
        result["compositions"] = [c for c in result["compositions"] if plain(c["total"]) != name]
    return result


def _readings(line: str) -> list:
    """Por cada cifra escrita en una línea, los valores que puede significar (ambas convenciones de separadores)."""
    out = []
    for token in re.findall(r"[+\-−]?\d[\d.,\u00a0\u202f]*\d|[+\-−]?\d", line):
        found = set()
        for style in ("es", "en"):
            try:
                value = parse_number(token, style)
            except ValueError:
                value = None
            if value is not None:
                found.add(abs(value))
        out.append(found)
    return out


def _figures_in(line: str):
    return set().union(*_readings(line))


def verify_anchors(intake: dict, originals) -> list:
    """Cada cifra anclada debe aparecer en la línea indicada del original. Devuelve hallazgos (ERROR si no coincide)."""
    texts = {name: raw.decode("utf-8-sig", errors="replace").splitlines() for name, raw in originals}
    findings, used, checked = [], set(), 0
    # Un archivo sin ninguna columna «Archivo/Línea» es un dato directo (p. ej. un CSV), no una transcripción; pero todo
    # original entregado debe estar citado, así que una transcripción sin anclas no pasa inadvertida.
    everything = all_observations(intake)
    anchored = {o["file"] for o in everything if "anchor" in o}
    direct = sorted({o["file"] for o in everything} - anchored) if anchored else []
    for name in direct:
        findings.append({"code": "ANCHOR-DIRECT", "severity": "WARNING",
                         "message": f"{name}: se tomó como dato directo, sin comprobarlo contra los originales."})
    for name in sorted(set(texts) - {o["anchor"][0] for o in everything if "anchor" in o}):
        findings.append({"code": "ANCHOR-ORIGINAL-UNUSED", "severity": "ERROR",
                         "message": f"{name}: ninguna cifra transcrita cita este original."})
    for o in everything:
        if o["file"] in direct:
            continue
        if "anchor" not in o:
            findings.append({"code": "ANCHOR-MISSING", "severity": "ERROR",
                             "message": f"«{o['indicator']}» {o['period'][2]}: cifra sin «Archivo» y «Línea» del original."})
            continue
        name, line = o["anchor"]
        lines = texts.get(name)
        number = int(line) if str(line).strip().isdigit() else 0
        if lines is None or not 1 <= number <= len(lines) or abs(o["value"]) not in _figures_in(lines[number - 1]):
            findings.append({"code": "ANCHOR-MISMATCH", "severity": "ERROR",
                             "message": f"«{o['indicator']}» {o['period'][2]}: la cifra no aparece en {name}, línea {line}."})
        else:
            checked += 1
            used.add((name, number, abs(o["value"])))
    if checked:
        findings.append({"code": "ANCHOR-OK", "severity": "INFO",
                         "message": f"{checked} cifras transcritas encontradas en su línea de origen."})
    named = {v for o in everything for v in _figures_in(o["indicator"])}      # «mora a 90 días» no es un dato
    unused = sum(1 for name, lines in texts.items() for i, text in enumerate(lines, 1) for values in _readings(text)
                 if values and not any((name, i, v) in used or v in named or (1900 <= v <= 2100 and v == int(v)) for v in values))
    if unused:
        findings.append({"code": "ANCHOR-UNUSED", "severity": "INFO",
                         "message": f"{unused} cifra(s) de los originales no se transcribieron: revíselas."})
    return findings


def _validate(observations, sources, rejected, findings, focus, compare=None) -> dict:
    def note(code, severity, message):
        findings.append({"code": code, "severity": severity, "message": message})

    for r in rejected:
        note("TXT-LINE-REJECTED", "WARNING", f"{r['file']}:{r['line']}: {r['reason']}.")
    periods = sorted({o["period"] for o in observations}, key=lambda p: (p[0], p[1]))
    if not observations:
        note("TXT-NO-DATA", "ERROR", "No se reconoció ningún dato.")
    elif len({p[0] for p in periods}) > 1:
        note("PER-MIXED", "ERROR", "Los períodos son de distinta clase (" + ", ".join(p[2] for p in periods) +
             "): no son comparables.")
    elif len(periods) == 1:
        note("PER-ONE", "ERROR", f"Solo hay un período ({periods[0][2]}): se necesitan dos para comparar.")
    elif len(periods) > MAX_SERIES:
        note("PER-TOO-MANY", "ERROR", f"Hay {len(periods)} períodos y se admiten como mucho {MAX_SERIES}.")
    unique, conflicts = {}, set()
    for o in observations:
        key = (plain(o["entity"]), plain(o["indicator"]), o["period"][2])
        other = unique.get(key)
        if other is None:
            unique[key] = o
        elif other["value"] != o["value"] or other["unit"] != o["unit"]:
            conflicts.add(key)
    for key in sorted(conflicts):
        a = unique[key]
        note("DATA-CONFLICT", "ERROR", f"«{a['indicator']}» {a['period'][2]} tiene valores distintos en los archivos: no se usa "
             "hasta que se aclare cuál vale.")
    kept = [o for k, o in unique.items() if k not in conflicts]
    everything, series_periods, others = periods, [], []
    if 2 < len(periods) <= MAX_SERIES and len({p[0] for p in periods}) == 1:
        pair, why = comparison_pair(periods, compare)
        if pair is None:
            note("PER-COMPARE", "ERROR", f"No se puede fijar la comparación: {why}.")
            pair, why = comparison_pair(periods)
        series_periods, periods = periods, list(pair)
        note("PER-SERIES", "INFO", f"Serie de {len(everything)} períodos ({everything[0][2]} a {everything[-1][2]}). Comparación "
             f"principal: {pair[1][2]} frente a {pair[0][2]} ({why}). La serie completa se analiza aparte.")
        gaps = series.chronology(everything)["missing"]
        if gaps:
            note("PER-GAPS", "WARNING", "Faltan períodos en la serie (" + ", ".join(gaps[:12]) +
                 ("…" if len(gaps) > 12 else "") + "): no se interpolan.")
    elif compare and len(periods) == 2 and comparison_pair(periods, compare)[0] is None:
        note("PER-COMPARE", "WARNING", "Los períodos pedidos no coinciden con los de los datos: se comparan los dos disponibles.")
    units = {}
    for o in kept:
        units.setdefault((plain(o["entity"]), plain(o["indicator"])), set()).add(o["unit"])
    for (ent, ind), found in sorted(units.items()):
        if len(found) > 1:
            note("DATA-UNITS", "WARNING", f"«{ind}» cambia de unidad entre períodos ({', '.join(sorted(found))}): no se compara.")
    by_indicator = {}
    for o in kept:
        by_indicator.setdefault(plain(o["indicator"]), {}).setdefault(plain(o["entity"]), set()).add(o["unit"])
    for ind, per_entity in sorted(by_indicator.items()):
        if len({u for found in per_entity.values() for u in found}) > 1 and all(len(f) == 1 for f in per_entity.values()):
            note("DATA-UNITS-ENTITY", "WARNING", f"«{ind}» usa unidades distintas según la entidad: solo se comparan las que "
                 "comparten la unidad de la entidad foco (o la más repetida). No se convierte.")
    if len(periods) == 2:
        seen = {}
        for o in kept:
            seen.setdefault((o["entity"], o["indicator"]), set()).add(o["period"][2])
        for (ent, ind), found in sorted(seen.items()):
            if len(found) == 1:
                who = "" if ent == OWN else f" de {ent}"
                note("DATA-INCOMPLETE", "WARNING", f"«{ind}»{who}: solo tiene {next(iter(found))}; falta el otro período.")
    names = []
    for o in kept:
        if o["entity"] not in names:
            names.append(o["entity"])
    if focus and focus not in names:
        match = [n for n in names if plain(n) == plain(focus)]
        if match:
            focus = match[0]
        elif names != [OWN]:
            note("ENT-FOCUS-UNKNOWN", "WARNING", f"La entidad foco «{focus}» no aparece en los datos.")
    extra = {}
    if series_periods:
        labels = {p[2] for p in periods}
        others = [o for o in kept if o["period"][2] not in labels]
        kept = [o for o in kept if o["period"][2] in labels]
        extra = {"series_periods": series_periods, "series_observations": others}
    return {**extra, "version": INTAKE_VERSION, "observations": kept, "sources": sources, "periods": periods, "entities": names,
            "focus": focus, "findings": findings, "rejected": rejected,
            "benchmark": "competitive" if len(names) > 1 else "temporal",
            "ok": not any(f["severity"] == "ERROR" for f in findings)}


def all_observations(intake: dict) -> list:
    """Las del par comparado y, detrás, las del resto de la serie."""
    return intake["observations"] + intake.get("series_observations", [])


def series_points(intake: dict) -> dict:
    """{(entidad, indicador): [{period, value, unit, id}]} de toda la serie. Un indicador que cambia de unidad no forma
    serie."""
    ids = intake.get("ids") or {}
    out, units = {}, {}
    for o in all_observations(intake):
        key = (o["entity"], o["indicator"])
        units.setdefault(key, set()).add(o["unit"])
        out.setdefault(key, []).append({"period": o["period"], "value": o["value"], "unit": o["unit"],
                                        "id": ids.get((*key, o["period"][2]))})
    return {key: sorted(points, key=lambda p: (p["period"][0], p["period"][1])) for key, points in out.items()
            if len(units[key]) == 1}


def to_report_input(intake: dict, meta: dict, extra: dict | None = None) -> tuple:
    """(bytes del `report-input` v0.2, índice id → observación, vínculos de cambio). `meta`: title, organization, audience,
    purpose, synthetic. Las cifras se escriben con sus dígitos originales (sin pasar por coma flotante)."""
    if len(intake["periods"]) != 2:
        raise ValueError("se necesitan exactamente dos períodos comparables")
    old, new = intake["periods"]
    span = intake.get("series_periods") or intake["periods"]
    first, final = span[0], span[-1]
    numbers, data, index, pairs = {}, [], {}, {}

    def number(value: Decimal) -> str:
        key = f"@@N{len(numbers)}@@"
        numbers[f'"{key}"'] = format(value, "f")
        return key

    for i, o in enumerate(all_observations(intake), 1):
        did = f"D-{i:04d}"
        who = "" if o["entity"] == OWN else f" · {o['entity']}"
        data.append({"id": did, "source_id": o["source"], "label": f"{o['indicator']}{who} · {o['period'][2]}"[:200],
                     "value": number(o["value"]), "unit": o["unit"], "period": o["period"][2], "kind": "measured"})
        index[did] = o
        pairs.setdefault((o["entity"], o["indicator"]), {})[o["period"][2]] = (did, o)
    derivations, links = [], {}
    for key, found in pairs.items():
        if old[2] not in found or new[2] not in found:
            continue
        (a, oa), (b, ob) = found[old[2]], found[new[2]]
        if oa["unit"] != ob["unit"]:
            continue
        ops = ["delta_pp"] if oa["unit"] == "%" else ["delta"] + (["pct_change"] if oa["value"] > 0 and not series.is_percent_like(oa["unit"]) else [])
        for op in ops:
            vid = f"V-{len(derivations) + 1:04d}"
            derivations.append({"id": vid, "op": op, "inputs": [a, b]})
            links.setdefault(key, {})[op] = vid

    totals = []
    plain_pairs = {(e, plain(i)): v for (e, i), v in pairs.items()}
    for comp in intake.get("compositions") or []:
        for entity in intake["entities"]:
            for period in (old, new):
                got = [plain_pairs.get((entity, plain(n)), {}).get(period[2]) for n in [comp["total"]] + comp["parts"]]
                if any(g is None for g in got) or len({g[1]["unit"] for g in got}) != 1 or got[0][1]["unit"] == "%":
                    continue
                total, parts = got[0], got[1:]
                signs = comp.get("signs") or [1] * len(parts)
                difference = total[1]["value"] - sum(s * g[1]["value"] for s, g in zip(signs, parts))
                record = {"total": got[0][1]["indicator"], "parts": [g[1]["indicator"] for g in parts], "entity": entity,
                          "period": period[2], "ids": [g[0] for g in parts], "total_id": total[0], "difference": difference}
                if -1 in signs:
                    record["signs"] = signs
                positive = [ident for s, ident in zip(signs, record["ids"]) if s > 0]
                if difference == 0 and (-1 not in signs or len(positive) == 1):
                    # con restas, la misma identidad como suma (total + las que restan = la que suma), sin vincular el
                    # resultado: la cuenta que suma puede ser ya el total de otra composición
                    inputs = record["ids"] if -1 not in signs else \
                        [total[0]] + [ident for s, ident in zip(signs, record["ids"]) if s < 0]
                    record["derivation"] = f"V-{len(derivations) + 1:04d}"
                    derivations.append({"id": record["derivation"], "op": "sum", "inputs": inputs,
                                        **({"result_data_id": total[0]} if -1 not in signs else {})})
                totals.append(record)
    intake["totals"] = totals

    def year(p, end):
        y = p[1][0]
        if p[0] == "year":
            return f"{y}-12-31" if end else f"{y}-01-01"
        step = {"quarter": 3, "semester": 6, "month": 1}[p[0]]
        month = p[1][1] * step if end else (p[1][1] - 1) * step + 1
        day = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month - 1] if end else 1
        return f"{y}-{month:02d}-{day:02d}"

    doc = {
        "schema_version": "0.2",
        "report": {"id": "benchmark-comparativo", "title": meta["title"], "organization": meta["organization"],
                   "audience": meta["audience"], "purpose": meta["purpose"],
                   "period": {"start": year(first, False), "end": year(final, True),
                              "label": f"{first[2]} a {final[2]}" if intake.get("series_periods") else f"{old[2]} y {new[2]}"},
                   "confidentiality": meta.get("confidentiality", "confidential"), "synthetic": bool(meta.get("synthetic"))},
        "request": {"instructions": meta.get("instructions") or meta["purpose"]},
        "locale": {"language": "es"},
        "sources": [{"id": s["id"], "kind": "document", "title": s["title"] or s["file"], "locator": f"txt:{s['file']}",
                     "provenance": {"origin": "Archivo TXT entregado por el usuario"},
                     "permissions": {"internal_analysis": "granted", "excerpt_inclusion": "granted", "redistribution": "unknown"},
                     "usage_basis": "Archivo entregado por el usuario para este informe.",
                     "sensitivity": "synthetic" if meta.get("synthetic") else "confidential"} for s in intake["sources"]],
        "data": data,
        "derivations": derivations,
    }
    for key in ("derivations", "claims", "suggested_sections"):
        if extra and extra.get(key):
            doc[key] = doc.get(key, []) + extra[key]
    text = json.dumps(doc, ensure_ascii=False, indent=1)
    for key, value in numbers.items():
        text = text.replace(key, value)
    return text.encode("utf-8"), index, links
