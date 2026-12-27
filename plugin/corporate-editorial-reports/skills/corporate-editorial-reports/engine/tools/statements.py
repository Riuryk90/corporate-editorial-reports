#!/usr/bin/env python3
"""Lee estados financieros en TXT con cabecera y tabla de cuentas y los pasa a la entrada comparativa (**[EXPERIMENTAL]**).

Reconoce: institución y su código, período, tipo de estado, unidad declarada, códigos de cuenta, montos, controles de
calidad declarados y relaciones jerárquicas **declaradas** que cuadran. Lo que no está declarado no se supone: una jerarquía
sugerida por los códigos se informa como candidata, sin usarla, y no se calcula ningún ratio. Cada monto queda anclado a su
línea del original. Un formato distinto no se adivina: lo transcribe el agente con anclas y lo confirma el usuario.
"""

from __future__ import annotations

import re
from decimal import Decimal

from txt_intake import _MONTHS, _split, parse_period, plain

_HEAD = {"institucion": "institution", "entidad": "institution", "banco": "institution", "nombre institucion": "institution",
         "nombre de la institucion": "institution", "codigo de institucion": "code", "codigo institucion": "code",
         "codigo de la institucion": "code", "codigo entidad": "code", "codigo banco": "code", "periodo": "period",
         "fecha": "period", "fecha de corte": "period", "fecha de cierre": "period", "estado": "statement",
         "tipo de estado": "statement", "estado financiero": "statement", "informe": "statement", "unidad": "unit",
         "moneda": "unit", "cifras en": "unit", "total de cuentas": "count", "registros": "count",
         "numero de registros": "count", "relacion": "relation", "composicion": "relation", "cuadratura": "balance",
         "fuente": "source", "menor es mejor": "lower", "mayor es mejor": "higher"}
_COLUMNS = {"cuenta": "code", "codigo": "code", "codigo de cuenta": "code", "codigo cuenta": "code", "cod. cuenta": "code",
            "cod": "code", "cod.": "code", "descripcion": "name", "nombre": "name", "glosa": "name", "concepto": "name",
            "nombre de cuenta": "name", "monto": "amount", "saldo": "amount", "importe": "amount", "valor": "amount",
            "monto total": "amount", "padre": "parent", "cuenta padre": "parent", "unidad": "unit", "mejor": "better"}
_UNITS = {"millones de pesos": "MM$", "miles de pesos": "M$", "pesos": "$", "millones de dolares": "MUSD",
          "miles de dolares": "kUSD", "dolares": "USD"}
UNKNOWN_UNIT = "u.n.d."
_CODE = re.compile(r"\d{2,12}|\d+(\.\d+){1,6}")
_AMOUNT = re.compile(r"(\()?\s*([+\-−])?\s*(\d[\d.,\u00a0\u202f ]*\d|\d)\s*(-)?\s*(\))?")


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _columns(cells):
    cols = [_COLUMNS.get(plain(c)) for c in cells]
    return cols if "code" in cols and "amount" in cols and "name" in cols else None


def is_statement(raw: bytes) -> bool:
    text = _decode(raw[:20000])
    header = any(_columns(_split(line) or []) for line in text.splitlines())
    named = any(_HEAD.get(plain(line.split(":", 1)[0])) == "institution" for line in text.splitlines() if ":" in line)
    return header and named


def _month(year: str, month: str):
    return f"{_MONTHS[int(month) - 1].capitalize()} {year}" if 1 <= int(month) <= 12 else None


def _period(text: str):
    """Etiqueta de período; las fechas de corte se nombran por su mes («Diciembre 2025»)."""
    found = parse_period(text)
    if found:
        return _month(*found[2].split("-")) if re.fullmatch(r"\d{4}-\d\d", found[2]) else found[2]
    if m := re.fullmatch(r"\s*(\d{1,2})[/.\-](\d{1,2})[/.\-]((?:19|20)\d\d)\s*", text):
        return _month(m[3], m[2])
    if m := re.fullmatch(r"\s*((?:19|20)\d\d)[/.\-](\d{1,2})([/.\-]\d{1,2})?\s*", text):
        return _month(m[1], m[2])
    return None


def _style(tokens: list) -> str | None:
    """«es» o «en» según los montos del archivo; None si mezclan comas y puntos decimales."""
    es = any(re.search(r",\d{1,2}$", t) for t in tokens)
    en = any(re.search(r"\.\d{1,2}$", t) for t in tokens)
    if es and en:
        return None
    if not es and not en:
        return "en" if any(re.fullmatch(r"\d{1,3}(,\d{3})+", t) for t in tokens) else "es"
    return "es" if es else "en"


def _amount(text: str, style: str):
    """Texto canónico con coma decimal y sin separador de miles; None si no es un monto."""
    m = _AMOUNT.fullmatch(text.strip())
    if not m or bool(m[1]) != bool(m[5]):
        return None
    token = re.sub(r"[\u00a0\u202f ]", "", m[3])
    thousands, decimal = (".", ",") if style == "es" else (",", ".")
    if not re.fullmatch(rf"(\d{{1,3}}({re.escape(thousands)}\d{{3}})+|\d+)({re.escape(decimal)}\d+)?", token):
        return None
    canonical = token.replace(thousands, "").replace(decimal, ",")
    negative = bool(m[1]) or (m[2] or "") in ("-", "−") or bool(m[4])
    return ("-" if negative and canonical.strip("0,") else "") + canonical


def _value(canonical: str) -> Decimal:
    return Decimal(canonical.replace(",", "."))


def _read(name: str, raw: bytes, note) -> dict:
    doc = {"file": name, "institution": None, "code": None, "period": None, "statement": None, "unit": None,
           "source": None, "accounts": {}, "relations": [], "balance": [], "count": None, "better": {}}
    header, rows = None, []
    for number, line in enumerate(_decode(raw).splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or re.fullmatch(r"[|\-=:+\s]+", stripped):
            continue
        cells = _split(stripped)
        if cells and _columns(cells):
            header = _columns(cells)
            continue
        key, sep, value = stripped.partition(":")
        field = _HEAD.get(plain(key)) if sep else None
        if field and not (cells and header and len(cells) == len(header)):
            value = value.strip()
            if field in ("relation", "balance"):
                total, _eq, rest = value.partition("=")
                terms = _terms(rest)
                if total.strip() and terms:
                    doc["relations" if field == "relation" else "balance"].append((total.strip(), terms, number))
                else:
                    note("STMT-LINE", "WARNING", f"{name}:{number}: relación sin la forma «Cuenta = A + B - C».")
            elif field in ("lower", "higher"):
                doc["better"].update({c: field for c in re.split(r"[\s,;]+", value) if c})
            elif field == "period":
                doc["period"] = _period(value)
                if doc["period"] is None:
                    note("STMT-PERIOD", "ERROR", f"{name}:{number}: período no reconocido: «{value}».")
            elif field == "count":
                doc["count"] = int(value) if value.isdigit() else None
            else:
                doc[field] = value
            continue
        if header and cells and len(cells) == len(header):
            rows.append((number, {k: c for k, c in zip(header, cells) if k}))
            continue
        note("STMT-LINE", "WARNING", f"{name}:{number}: línea no interpretada.")
    for field, label in (("institution", "la institución"), ("period", "el período")):
        if not doc[field]:
            note("STMT-MISSING", "ERROR", f"{name}: no declara {label}.")
    if not doc["statement"]:
        note("STMT-MISSING", "WARNING", f"{name}: no declara el tipo de estado financiero.")
    style = _style([m[3] for _n, r in rows if (m := _AMOUNT.fullmatch(r.get("amount", "").strip()))])
    if style is None:
        note("STMT-NUMBER-STYLE", "ERROR", f"{name}: mezcla coma y punto decimal en los montos.")
        style = "es"
    for number, row in rows:
        code = row.get("code", "").strip()
        if not _CODE.fullmatch(code):
            note("STMT-CODE", "WARNING", f"{name}:{number}: «{code}» no es un código de cuenta; fila omitida.")
            continue
        if code in doc["accounts"]:
            note("STMT-DUPLICATE", "ERROR", f"{name}:{number}: la cuenta {code} aparece dos veces.")
            continue
        canonical = _amount(row.get("amount", ""), style)
        if canonical is None:
            note("STMT-AMOUNT", "WARNING", f"{name}:{number}: la cuenta {code} no trae un monto legible.")
        doc["accounts"][code] = {"name": row.get("name", "").strip() or f"Cuenta {code}", "amount": canonical, "line": number,
                                 "unit": row.get("unit", "").strip(), "parent": row.get("parent", "").strip(),
                                 "better": {"mayor": "higher", "menor": "lower"}.get(plain(row.get("better", "")))}
    if doc["count"] is not None and doc["count"] != len(doc["accounts"]):
        note("STMT-COUNT", "ERROR", f"{name}: declara {doc['count']} cuentas y se leyeron {len(doc['accounts'])}: "
             "el archivo puede estar incompleto.")
    return doc


def _terms(text: str) -> tuple:
    """«A + B - C» → ((1, "A"), (1, "B"), (-1, "C"))."""
    pieces = re.split(r"\s*([+\-−])\s*", text.strip())
    if pieces and pieces[0] == "":
        pieces = pieces[1:]
    else:
        pieces = ["+"] + pieces
    out = tuple((1 if sign == "+" else -1, code.strip()) for sign, code in zip(pieces[::2], pieces[1::2]) if code.strip())
    return out if len(out) == len(pieces) // 2 else ()


def _shown(terms) -> str:
    return " ".join(("" if i == 0 and s > 0 else "+ " if s > 0 else "− ") + c for i, (s, c) in enumerate(terms))


def _sums(doc: dict, total: str, terms):
    """True/False si la relación cuadra; None si falta algún monto."""
    got = [doc["accounts"].get(c, {}).get("amount") for c in [total] + [c for _s, c in terms]]
    if any(g is None for g in got):
        return None
    return _value(got[0]) == sum(s * _value(g) for (s, _c), g in zip(terms, got[1:]))


def _candidates(codes: list) -> list:
    """(total, partes) que sugieren los códigos numéricos de igual largo terminados en ceros."""
    numeric = [c for c in codes if c.isdigit()]
    stem = {c: c.rstrip("0") or c[0] for c in numeric}
    out = []
    for parent in numeric:
        below = [c for c in numeric if c != parent and len(c) == len(parent) and stem[c].startswith(stem[parent])]
        children = [c for c in below if not any(o != c and stem[c].startswith(stem[o]) for o in below)]
        if len(children) >= 2:
            out.append((parent, children))
    return out


def convert(files: list) -> dict | None:
    """None si ningún archivo es un estado financiero. Si no, {files, originals, findings, summary, codes, ok}."""
    flags = [is_statement(raw) for _n, raw in files]
    if not any(flags):
        return None
    findings = []

    def note(code, severity, message):
        findings.append({"code": code, "severity": severity, "message": message})

    if not all(flags):
        note("STMT-MIXED", "ERROR", "Hay archivos que no son estados financieros con cabecera y tabla de cuentas: "
             + ", ".join(n for (n, _r), f in zip(files, flags) if not f) + ".")
    docs = [_read(name, raw, note) for (name, raw), f in zip(files, flags) if f]
    ordered = sorted(docs, key=lambda d: ((parse_period(d["period"] or "") or ("", (0, 0)))[1], d["file"]))

    codes_of = {}
    for d in docs:
        if d["institution"] and d["code"]:
            codes_of.setdefault(plain(d["institution"]), set()).add(d["code"])
    for institution, found in codes_of.items():
        if len(found) > 1:
            note("STMT-INSTITUTION", "ERROR", f"La misma institución aparece con códigos distintos: {', '.join(sorted(found))}.")
    by_code = {}
    for d in docs:
        if d["code"] and d["institution"]:
            by_code.setdefault(d["code"], set()).add(plain(d["institution"]))
    for code, names in by_code.items():
        if len(names) > 1:
            note("STMT-INSTITUTION", "ERROR", f"El código de institución {code} identifica a nombres distintos.")
    units = sorted({d["unit"] for d in docs if d["unit"]})
    if len(units) > 1:
        note("STMT-UNITS", "ERROR", f"Los archivos declaran unidades distintas ({', '.join(units)}): no se convierte.")
    if any(not d["unit"] and any(not a["unit"] for a in d["accounts"].values()) for d in docs):
        note("STMT-UNIT-MISSING", "WARNING", "Hay archivos sin unidad declarada: las cifras se muestran como «u.n.d.». "
             "Confirme en qué unidad están.")

    names = {}                       # código → nombre (el del período más reciente)
    for d in ordered:
        for code, account in d["accounts"].items():
            clean = re.sub(r"\s+[-−–]\s+", " ", re.sub(r"\s*[|;+=:\t]\s*", " ", account["name"])).strip()
            if code in names and plain(names[code]) != plain(clean):
                note("STMT-RENAMED", "INFO", f"La cuenta {code} cambia de nombre entre períodos; se usa el más reciente.")
            names[code] = clean
    repeated = {plain(n) for n in names.values() if sum(plain(n) == plain(o) for o in names.values()) > 1}
    for code, name in names.items():
        if plain(name) in repeated:
            names[code] = f"{name} ({code})"

    declared = {}
    for d in docs:
        for total, terms, line in d["relations"]:
            declared.setdefault((total, terms), []).append(f"{d['file']}:{line}")
        parents = {}
        for code, account in d["accounts"].items():
            if account["parent"]:
                parents.setdefault(account["parent"], []).append(code)
        for total, parts in parents.items():
            if len(parts) >= 2 and total in d["accounts"]:
                declared.setdefault((total, tuple((1, c) for c in sorted(parts))), []).append(f"{d['file']}: columna «padre»")
    verified, controls = [], []
    for (total, terms), where in declared.items():
        if any(s < 0 for s, _c in terms) and sum(s > 0 for s, _c in terms) != 1:
            note("STMT-RELATION-UNSUPPORTED", "WARNING", f"{total} = {_shown(terms)}: con restas solo se admite una cuenta "
                 "que suma (p. ej. «Resultado = Ingresos - Gastos - Provisiones»): no se usa.")
            continue
        results = [_sums(d, total, terms) for d in docs]
        if any(r is False for r in results):
            bad = [d["file"] for d, r in zip(docs, results) if r is False]
            note("STMT-RELATION-MISMATCH", "WARNING", f"{total} no coincide con {_shown(terms)} en "
                 f"{', '.join(bad)}: no se usa.")
        elif any(r for r in results):
            verified.append((total, terms))
        else:
            missing = sorted({c for d in docs for c in [total] + [c for _s, c in terms]
                              if d["accounts"].get(c, {}).get("amount") is None})
            note("STMT-RELATION-UNTESTED", "WARNING", f"La relación de {total} no se puede comprobar: faltan los montos de "
                 f"{', '.join(missing)}.")
    for d in docs:
        for total, terms, line in d["balance"]:
            ok = _sums(d, total, terms)
            controls.append({"file": d["file"], "line": line, "control": f"{total} = {_shown(terms)}",
                             "result": "PASS" if ok else "NOT_TESTED" if ok is None else "FAIL"})
            if ok is False:
                note("STMT-BALANCE", "ERROR", f"{d['file']}:{line}: la cuadratura {total} = {_shown(terms)} no se cumple.")
    used = {(t, tuple(sorted(c for _s, c in p))) for t, p in verified}
    for total, parts in _candidates(sorted(names)):
        if (total, tuple(sorted(parts))) not in used and all(_sums(d, total, tuple((1, c) for c in parts)) for d in docs):
            note("STMT-HIERARCHY-CANDIDATE", "INFO", f"Los códigos sugieren que {total} = {' + '.join(parts)} y la suma "
                 "coincide. No se usa sin confirmación: añada «Relación:» si es así.")

    institutions = []
    for d in docs:
        if d["institution"] and d["institution"] not in institutions:
            institutions.append(d["institution"])
    canonical = []
    for d in docs:
        unit = _UNITS.get(plain(d["unit"] or ""), d["unit"] or UNKNOWN_UNIT)
        lines = [f"Entidad: {d['institution']}", f"Período: {d['period']}",
                 f"Fuente: {d['source'] or (d['statement'] or 'Estado financiero') + ' ' + (d['period'] or '')}"]
        if len(institutions) == 1:
            lines.append(f"Entidad foco: {institutions[0]}")
        for total, terms in verified:
            if total in names and all(c in names for _s, c in terms):
                rest = " + ".join(("" if s > 0 else "(-) ") + names[c] for s, c in terms)
                lines.append(f"Composición: {names[total]} = {rest}")
        lines.append("Indicador | Unidad | Valor | Archivo | Línea | Mejor")
        for code, account in d["accounts"].items():
            own = account["unit"]
            lines.append(f"{names[code]} | {_UNITS.get(plain(own), own) if own else unit} | {account['amount'] or ''} | "
                         f"{d['file']} | {account['line']} | "
                         + {"higher": "mayor", "lower": "menor"}.get(account["better"] or d["better"].get(code), ""))
        canonical.append((d["file"], ("\n".join(lines) + "\n").encode("utf-8")))
    summary = {"institutions": [{"name": n, "code": next((d["code"] for d in docs if d["institution"] == n), None)}
                                for n in institutions],
               "files": [{"file": d["file"], "institution": d["institution"], "code": d["code"], "period": d["period"],
                          "statement": d["statement"], "unit_declared": d["unit"], "accounts": len(d["accounts"]),
                          "count_declared": d["count"]} for d in ordered],
               "relations_verified": [{"total": t, "parts": [c for _s, c in p], "signs": [s for s, _c in p]}
                                      for t, p in verified], "controls": controls,
               "not_computed": "No se calculan ROE, ROA, eficiencia, cuotas de mercado ni otros ratios: solo cifras "
                               "declaradas, sus cambios y las composiciones declaradas que cuadran."}
    return {"files": canonical + [(n, r) for (n, r), f in zip(files, flags) if not f], "originals": files,
            "findings": findings, "summary": summary, "codes": {name: code for code, name in names.items()},
            "ok": not any(f["severity"] == "ERROR" for f in findings)}
