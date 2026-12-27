#!/usr/bin/env python3
"""Formato numérico es-CL para la maquetación (FUNC-05.1, [PROPUESTO], preliminar).

Solo presentación: no cambia valores, estados ni polaridad. Aritmética con
`decimal.Decimal` sobre las cadenas del modelo semántico; nunca `float`.

Convención propuesta (pendiente de aprobación del propietario):
- coma decimal y punto de miles (solo desde 1.000);
- decimales = los de la cadena de entrada, sin redondeo adicional;
- negativos entre paréntesis y sin signo menos: «(0,5) pp»;
- positivos sin signo «+»;
- espacio fino no separable (U+202F) entre cifra y unidad;
- la unidad siempre se muestra aparte de la cifra y nunca se omite.

Biblioteca estándar únicamente. No lee ni escribe archivos.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

NNBSP = "\u202f"
_NUM_RE = re.compile(r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$")


class NumberFormatError(ValueError):
    """La cadena no es un decimal plano válido (sin exponente, sin separadores)."""


def parse_decimal(value) -> Decimal:
    """Convierte una cadena decimal plana (`-12.50`) en `Decimal`.

    Rechaza `float`, `bool`, `None`, exponentes, separadores de miles y valores
    no finitos: el modelo semántico entrega los números como cadenas.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise NumberFormatError("se esperaba una cadena decimal, no float/bool")
    if isinstance(value, int):
        value = str(value)
    if not isinstance(value, str) or not _NUM_RE.match(value):
        raise NumberFormatError("cadena decimal no válida")
    try:
        return Decimal(value)
    except InvalidOperation as exc:  # pragma: no cover - cubierto por el regex
        raise NumberFormatError("cadena decimal no válida") from exc


def decimals_of(value) -> int:
    """Número de decimales de la cadena de entrada (`'8.10'` → 2)."""
    parse_decimal(value)
    text = str(value)
    return len(text.split(".")[1]) if "." in text else 0


def _group_thousands(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    groups = []
    while digits:
        groups.append(digits[-3:])
        digits = digits[:-3]
    return ".".join(reversed(groups))


def format_number(value, *, negative_parens: bool = True) -> str:
    """Formatea solo la cifra: «9,5», «1.290», «(0,5)»."""
    dec = parse_decimal(value)
    text = str(value)
    negative = text.startswith("-") and not dec.is_zero()
    body = text[1:] if text.startswith("-") else text
    integer, _, fraction = body.partition(".")
    out = _group_thousands(integer)
    if fraction:
        out += "," + fraction
    if negative:
        return f"({out})" if negative_parens else f"-{out}"
    return out


def format_quantity(value, unit: str | None, *, negative_parens: bool = True) -> str:
    """Cifra y unidad: «9,5 %», «(0,5) pp», «92 MUSD». La unidad es obligatoria."""
    if not isinstance(unit, str) or not unit.strip():
        raise NumberFormatError("la unidad es obligatoria")
    return f"{format_number(value, negative_parens=negative_parens)}{NNBSP}{unit.strip()}"


def is_negative(value) -> bool:
    dec = parse_decimal(value)
    return dec < 0
