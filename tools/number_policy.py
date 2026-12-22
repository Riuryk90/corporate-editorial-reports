#!/usr/bin/env python3
"""Política numérica de presentación (FUNC-05.6, [PROPUESTO], preliminar y revisable).

Decisiones del propietario que implementa (DEC-01, 2026-12-21): NUM-01 = B (tabla por familia de unidad; sin regla →
decimales de la entrada y aviso), NUM-02 = A (configuración inicial revisable), NUM-03 = C (la precisión se configura en un
archivo de **presentación**, no en los datos), NUM-04 (mismos decimales dentro de una serie comparable), NUM-06 = C
(variaciones con signo; niveles y saldos entre paréntesis), NUM-07 = B (cercano a cero con signo inequívoco) y NUM-12
(el cálculo conserva la precisión íntegra; solo se redondea el texto mostrado).

**Precisión contextual [EXPERIMENTAL, CER-MACRO-02; sin ratificar]**: opt-in con `"precision": "contextual"`. Añade decimales a
todo el grupo comparable solo cuando el redondeo de la política (a) mostraría iguales dos cifras distintas o (b) llevaría
una cifra distinta a un límite (0; o 100 en porcentajes). Nunca supera los decimales significativos de las cifras, ni 2
más que la política, ni 6. Con la precisión estándar (predeterminada) las coincidencias se anotan como aviso, sin cambiar nada.

Solo presentación: no cambia valores, estados, polaridad ni recalcula nada. Aritmética con `decimal.Decimal` sobre cadenas;
nunca `float`. Redondeo ROUND_HALF_UP (el mismo que usa FUNC-03 para comparar). Biblioteca estándar únicamente; no lee ni
escribe archivos (`parse_presentation` recibe ya el JSON cargado).

Los valores de `DEFAULT_DECIMALS` son una **configuración inicial revisable**, no umbrales con evidencia.
"""

from __future__ import annotations

import datetime
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import number_format as nf

MINUS = "\u2212"
NBSP = "\u00a0"
NB_HYPHEN = "\u2011"  # guion no separable; su glifo se verifica en el PDF (PDF-04)
NNBSP = nf.NNBSP

#: Familia → decimales de partida (NUM-02 A, revisable).
DEFAULT_DECIMALS = {
    "percent": 1,          # %
    "pp": 1,               # puntos porcentuales
    "pb": 0,               # puntos básicos
    "currency_scaled": 1,  # MUSD, MM USD…
    "currency_unit": 2,    # USD por envío…
    "count": 0,            # incidentes, envíos…
    "scaled_quantity": 0,  # miles de envíos, miles de m²…
    "quantity": 1,         # cantidades continuas (m², kg…)
    "ratio": 1,            # índices y puntajes (puntos (0-10))
    "duration": 1,         # días, horas…
}
FAMILIES = tuple(DEFAULT_DECIMALS)
MODES = ("reader", "audit")
PRECISIONS = ("standard", "contextual")
CONTEXT_EXTRA, CONTEXT_CAP = 2, 6
COMPUTED_SIG = 6   # con 6 o más decimales significativos, la cifra es un resultado de cálculo
PRESENTATION_KEYS = ("presentation_version", "mode", "decimals", "unit_families", "issue_date", "issue_date_iso", "version", "footer_text", "precision")
MAX_TEXT = 120
MAX_ENTRIES = 200

_COUNT_WORDS = {"incidentes", "envíos", "envios", "unidades", "clientes", "casos", "empleados", "pedidos", "viajes"}
_DURATION_WORDS = {"días", "dias", "horas", "minutos", "semanas", "meses", "años", "anios"}
_QUANTITY_WORDS = {"m²", "m2", "km", "kg", "t", "toneladas", "litros", "mw", "mwh"}
_CURRENCY = r"(?:USD|EUR|CLP|UF|GBP|MXN|COP|PEN|ARS|BRL)"
_SCALED_CURRENCY = re.compile(rf"^(?:M|MM|K)?{_CURRENCY}$")
_UNIT_CURRENCY = re.compile(rf"^{_CURRENCY}\s+por\s+\S+")
_SCALED = re.compile(r"^(?:miles|millones)\s+de\s+\S+", re.I)
_RATIO = re.compile(r"^(?:puntos?|índice|indice|ratio|x)(?:\s*\(.*\))?$", re.I)


class PolicyError(ValueError):
    """Archivo de presentación inválido."""


def family_of(unit, overrides=None):
    """Familia de una unidad o None si no hay regla (nunca se inventa una)."""
    if not isinstance(unit, str) or not unit.strip():
        return None
    u = unit.strip()
    if overrides and u in overrides:
        return overrides[u]
    low = u.lower()
    if u == "%":
        return "percent"
    if low in ("pp", "puntos porcentuales"):
        return "pp"
    if low in ("pb", "puntos básicos", "puntos basicos", "bps"):
        return "pb"
    if _SCALED.match(u):
        return "scaled_quantity"
    if _SCALED_CURRENCY.match(u):
        return "currency_scaled"
    if _UNIT_CURRENCY.match(u):
        return "currency_unit"
    if low in _DURATION_WORDS:
        return "duration"
    if low in _COUNT_WORDS:
        return "count"
    if low in _QUANTITY_WORDS:
        return "quantity"
    if _RATIO.match(u):
        return "ratio"
    return None


class Presentation:
    """Configuración de presentación (inmutable salvo los registros de avisos que llena el render)."""

    def __init__(self, mode="reader", by_unit=None, by_metric=None, unit_families=None, issue_date=None, version=None,
                 footer_text=None, warnings=None, issue_date_iso=None, precision="standard"):
        self.mode = mode
        self.precision = precision
        self.collisions = set()  # (unidad, cifras) que la precisión estándar muestra iguales o en un límite
        self.issue_date_iso = issue_date_iso  # AAAA-MM-DD para la comprobación cronológica (D-01); `issue_date` es el texto mostrado
        self.by_unit = dict(by_unit or {})
        self.by_metric = dict(by_metric or {})
        self.unit_families = dict(unit_families or {})
        self.issue_date = issue_date
        self.version = version
        self.footer_text = footer_text
        self.warnings = list(warnings or [])
        self.no_rule_units = set()
        # CER-MACRO-04 (solo estilo adaptativo): protección de límites y coincidencias con independencia del modo, y
        # decimales comunes por cifra para todo el documento {(Decimal, unidad): n}. Inactivos por defecto.
        self.protect = False
        self.floors = {}

    # -- reglas --------------------------------------------------------------------------------------------
    def rule(self, unit, metric_id=None):
        """Decimales configurados para (métrica, unidad) o None si no hay regla."""
        if metric_id is not None and metric_id in self.by_metric:
            return self.by_metric[metric_id]
        if isinstance(unit, str) and unit.strip() in self.by_unit:
            return self.by_unit[unit.strip()]
        fam = family_of(unit, self.unit_families)
        return DEFAULT_DECIMALS[fam] if fam else None

    def decimals_for(self, items):
        """Decimales comunes de un grupo comparable. `items`: (valor, unidad, id_métrica|None).

        Cada cifra aporta su regla (o, si no hay, sus propios decimales de entrada y se registra la unidad «sin regla»);
        el grupo usa el máximo, de modo que ninguna cifra pierda más precisión que la de su regla (NUM-04)."""
        best = 0
        for value, unit, metric in items:
            r = self.rule(unit, metric)
            if r is None:
                if isinstance(unit, str) and unit.strip():
                    self.no_rule_units.add(unit.strip())
                try:
                    r = nf.decimals_of(value)
                except nf.NumberFormatError:
                    r = 0
            best = max(best, r)
        shown = self._contextual(items, best)
        for value, unit, _metric in items if self.floors else ():
            try:
                dec = nf.parse_decimal(value if isinstance(value, str) else str(value))
            except nf.NumberFormatError:
                continue
            shown = max(shown, self.floors.get((dec, str(unit or "").strip()), 0))
        return shown

    def _contextual(self, items, base):
        """Decimales que evitan que el redondeo iguale cifras distintas o las lleve a un límite (ver cabecera)."""
        values = []
        for value, unit, _metric in items:
            try:
                dec = nf.parse_decimal(value if isinstance(value, str) else str(value))
            except nf.NumberFormatError:
                continue
            values.append((dec, unit, _significant(dec)))
        if not values:
            return base

        def shown(dec, n):
            return quantized(dec, Decimal(1).scaleb(-n))

        def limit_hit(dec, unit, n):
            limits = (0, 100) if family_of(unit, self.unit_families) == "percent" else (0,)
            q = shown(dec, n)
            return any(q == limit and dec != limit for limit in limits)

        def same_figure(a, b):
            """Un cálculo con muchos decimales y su cifra declarada (8,6165… y 8,6) no son dos cifras que distinguir."""
            (x, sx), (y, sy) = sorted((a, b), key=lambda item: item[1])
            return sy >= COMPUTED_SIG and shown(y, sx) == x

        def collide(n):
            """Primer par de cifras distintas que se mostrarían iguales, o None."""
            seen = {}
            for dec, unit, sig in values:
                for other in seen.setdefault((unit, shown(dec, n)), []):
                    if other[0] != dec and not same_figure(other, (dec, sig)):
                        return other[0], dec
                seen[(unit, shown(dec, n))].append((dec, sig))
            return None

        def cap_for(sig):
            return min(CONTEXT_CAP, base + CONTEXT_EXTRA, sig)

        # 1) límites, cifra a cifra (así el grupo nunca muestra menos decimales que una de sus cifras por separado);
        # 2) coincidencias entre cifras del grupo. Solo se añaden decimales si de verdad resuelven el problema.
        n, culprits = base, []
        for dec, unit, sig in values:
            if limit_hit(dec, unit, base):
                better = next((k for k in range(base + 1, cap_for(sig) + 1) if not limit_hit(dec, unit, k)), base)
                if better > base:
                    n, culprits = max(n, better), culprits + [(unit, "lleva a un límite", [dec])]
        pair = collide(n)
        if pair:
            top = cap_for(max(sig for _d, _u, sig in values))
            better = next((k for k in range(n + 1, top + 1) if not collide(k)), n)
            if better > n:
                n, culprits = better, culprits + [(values[0][1], "muestra iguales", list(pair))]
        if collide(n) or any(limit_hit(d, u, n) for d, u, _ in values):
            msg = "Precisión insuficiente incluso al límite contextual. Consultar valores de origen."
            if msg not in self.warnings:
                self.warnings.append(msg)
        if self.precision == "contextual" or self.protect:
            return n
        for unit, what, decs in culprits:
            self.collisions.add((str(unit), what, " y ".join(_plain(d) for d in decs)))
        return base

    def chronology_date(self):
        """Fecha de emisión para comparar con las fuentes: la ISO explícita o, si no hay, `issue_date` (que date_check
        solo acepta en formato AAAA-MM-DD). Nunca la fecha de compilación."""
        return self.issue_date_iso or self.issue_date

    def summary(self):
        extra = {} if self.precision == "standard" else {"precision": self.precision}
        if self.collisions:
            extra["precision_notes"] = [f"el redondeo estándar {what} {values} ({unit})"
                                        for unit, what, values in sorted(self.collisions)][:20]
        return {"mode": self.mode, "issue_date": self.issue_date, "version": self.version,
                "units_without_rule": sorted(self.no_rule_units), "warnings": list(self.warnings), **extra}


def quantized(value, step):
    """Preserva todas las cifras enteras y el acarreo sin tocar el contexto global."""
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = max(ctx.prec, value.adjusted() - step.as_tuple().exponent + 3)
        return value.quantize(step, rounding=ROUND_HALF_UP)


def _significant(dec: Decimal) -> int:
    """Decimales significativos (sin ceros finales): «99.950» → 2; «3.000000000000» → 0."""
    if not dec:
        return 0
    parts = dec.as_tuple()
    exponent = parts.exponent
    for digit in reversed(parts.digits):
        if digit:
            break
        exponent += 1
    return max(0, -exponent)


def _plain(dec: Decimal) -> str:
    """Cifra para un aviso: coma decimal y como máximo 4 decimales."""
    if _significant(dec) > 4:
        return format(quantized(dec, Decimal("0.0001")), "f").replace(".", ",") + "…"
    return format(dec, "f").replace(".", ",")


def default_presentation():
    return Presentation()


def parse_presentation(obj):
    """Valida un archivo de presentación ya cargado. Claves desconocidas: aviso y se ignoran; errores: `PolicyError`."""
    if not isinstance(obj, dict):
        raise PolicyError("la presentación debe ser un objeto JSON")
    warnings = [f"clave de presentación desconocida e ignorada: «{k}»" for k in obj if k not in PRESENTATION_KEYS]
    mode = obj.get("mode", "reader")
    if mode not in MODES:
        raise PolicyError("`mode` debe ser «reader» o «audit»")
    precision = obj.get("precision", "standard")
    if precision not in PRECISIONS:
        raise PolicyError("`precision` debe ser «standard» o «contextual»")
    dec = obj.get("decimals", {})
    if not isinstance(dec, dict):
        raise PolicyError("`decimals` debe ser un objeto")
    out = {}
    for part in ("by_unit", "by_metric"):
        block = dec.get(part, {})
        if not isinstance(block, dict) or len(block) > MAX_ENTRIES:
            raise PolicyError(f"`decimals.{part}` debe ser un objeto de hasta {MAX_ENTRIES} entradas")
        for k, v in block.items():
            if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 8:
                raise PolicyError(f"`decimals.{part}.{k}` debe ser un entero entre 0 y 8")
        out[part] = dict(block)
    warnings += [f"clave de `decimals` desconocida e ignorada: «{k}»" for k in dec if k not in ("by_unit", "by_metric")]
    fams = obj.get("unit_families", {})
    if not isinstance(fams, dict) or len(fams) > MAX_ENTRIES or any(v not in FAMILIES for v in fams.values()):
        raise PolicyError("`unit_families` debe asociar unidades con familias conocidas: " + ", ".join(FAMILIES))
    texts = {}
    for key in ("issue_date", "version", "footer_text"):
        v = obj.get(key)
        if v is None:
            texts[key] = None
            continue
        if not isinstance(v, str) or not v.strip() or len(v) > MAX_TEXT or any(ord(ch) < 32 for ch in v):
            raise PolicyError(f"`{key}` debe ser un texto no vacío de hasta {MAX_TEXT} caracteres, sin saltos de línea")
        texts[key] = v.strip()
    iso = obj.get("issue_date_iso")
    if iso is not None:
        if not isinstance(iso, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", iso):
            raise PolicyError("`issue_date_iso` debe ser una fecha AAAA-MM-DD")
        try:
            datetime.date.fromisoformat(iso)
        except ValueError:
            raise PolicyError("`issue_date_iso` no es una fecha válida") from None
    return Presentation(mode=mode, by_unit=out["by_unit"], by_metric=out["by_metric"], unit_families=fams,
                        issue_date=texts["issue_date"], version=texts["version"], footer_text=texts["footer_text"],
                        warnings=warnings, issue_date_iso=iso, precision=precision)


# ---------------------------------------------------------------------------------------------- formato
def _group(digits: str) -> str:
    return nf._group_thousands(digits)


def _body(dec: Decimal, decimals: int) -> str:
    """Cifra absoluta redondeada (ROUND_HALF_UP) con miles y coma decimal, sin signo."""
    q = quantized(dec.copy_abs(), Decimal(1).scaleb(-decimals))
    text = format(q, "f")
    integer, _, fraction = text.partition(".")
    return _group(integer) + ("," + fraction if fraction else "")


def present_number(value, decimals, *, variation=False) -> str:
    """Cifra presentada con `decimals` decimales. `variation=True` → signo explícito (+ / U+2212); si no, negativos entre
    paréntesis y positivos sin signo. Un valor distinto de cero que se redondea a cero conserva su signo de forma inequívoca:
    «+<0,1» / «−<0,1» en variaciones, «<0,1» / «(<0,1)» en niveles (NUM-07 B)."""
    dec = nf.parse_decimal(value)
    if isinstance(decimals, bool) or not isinstance(decimals, int) or decimals < 0:
        raise nf.NumberFormatError("decimales no válidos")
    rounded = quantized(dec.copy_abs(), Decimal(1).scaleb(-decimals))
    neg = dec < 0
    if dec != 0 and rounded == 0:
        limit = "0," + "0" * (decimals - 1) + "1" if decimals else "1"
        body = f"<{limit}"
        if variation:
            return f"{MINUS if neg else '+'}{body}"
        return f"({body})" if neg else body
    body = _body(dec, decimals)
    if dec == 0:
        return body
    if variation:
        return f"{MINUS if neg else '+'}{body}"
    return f"({body})" if neg else body


def join_unit(text: str, unit) -> str:
    """Une cifra y unidad. Unidades de una palabra (%, pp, MUSD…): espacio fino no separable. Unidades de varias palabras: espacio normal ante la
    unidad y espacios no separables **dentro** de ella, de modo que la unidad completa pase unida a la segunda línea (D1)."""
    if not isinstance(unit, str) or not unit.strip():
        raise nf.NumberFormatError("la unidad es obligatoria")
    u = unit.strip().replace("-", NB_HYPHEN)  # «(0-10)» no se parte en el guion
    if " " not in u:
        return f"{text}{NNBSP}{u}"
    return f"{text} {u.replace(' ', NBSP)}"


def whole_unit(unit) -> str:
    """Unidad que no se parte en un salto de línea (espacios y guiones no separables). Para celdas de «Unidad» (D1)."""
    return str(unit).strip().replace("-", NB_HYPHEN).replace(" ", NBSP)


def present_quantity(value, unit, decimals, *, variation=False) -> str:
    return join_unit(present_number(value, decimals, variation=variation), unit)


def note_decimals(declared, computed, base) -> int:
    """Decimales para una nota de discrepancia: al menos `base` y los de la cifra declarada, y los necesarios para que el
    redondeo no oculte la diferencia (AC-A-04). Tope 10."""
    try:
        n = max(base, nf.decimals_of(declared))
        d, c = Decimal(str(declared)), Decimal(str(computed))
    except (nf.NumberFormatError, InvalidOperation):
        return base
    if d == c:
        return n
    while n < 10:
        q = Decimal(1).scaleb(-n)
        if quantized(d, q) != quantized(c, q):
            break
        n += 1
    return n


def distinguishing_decimals(first, second, base) -> int:
    """Decimales para comparar dos cifras (base y actual): al menos `base` y, solo si hace falta, los necesarios para que el
    redondeo no las muestre iguales cuando son distintas (D-05). Nunca supera los decimales declarados de ambas."""
    try:
        a, b = Decimal(str(first)), Decimal(str(second))
        cap = max(nf.decimals_of(first), nf.decimals_of(second))
    except (nf.NumberFormatError, InvalidOperation):
        return base
    n = base
    while a != b and n < cap:
        q = Decimal(1).scaleb(-n)
        if quantized(a, q) != quantized(b, q):
            break
        n += 1
    return n


def difference(declared, computed) -> Decimal:
    """diferencia = declarado − recalculado (D3 de VIS-QA-01, Paquete A)."""
    return Decimal(str(declared)) - Decimal(str(computed))
