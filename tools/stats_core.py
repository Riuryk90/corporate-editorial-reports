#!/usr/bin/env python3
"""Núcleo estadístico determinista y con abstención explícita (**[EXPERIMENTAL]**, CER-FINAL-VALIDATION).

Solo biblioteca estándar. Cada método declara cuándo **no** se aplica: en ese caso lanza `NotApplicable` con el motivo,
en lugar de devolver una cifra. No decide qué significa un resultado, no lo redacta y no elige la prueba «que sale».

Convenciones (parte del resultado, no detalles internos):
- percentiles y cuartiles: interpolación lineal entre estadísticos de orden, posición (n − 1)·p (tipo 7);
- varianza muestral con n − 1 y poblacional con n, siempre nombradas por separado;
- MAD sin escalar: mediana de |x − mediana|; el z modificado usa 0,6745·(x − mediana) / MAD;
- asimetría: Fisher–Pearson ajustada G1;
- las sumas se hacen con aritmética racional exacta antes de pasar a coma flotante.

Las distribuciones t, F y normal se calculan aquí (fracción continua de la beta incompleta, DLMF 8.17.22, y `math.erf`);
su exactitud se comprueba en las pruebas contra tablas publicadas e integración numérica independiente.
"""

from __future__ import annotations

import math
from fractions import Fraction

VERSION = "0.1"


class NotApplicable(Exception):
    """El método no puede aplicarse a estos datos: el motivo es legible por una persona."""


# ---- utilidades -------------------------------------------------------------------------------------------------------
def _exact(values) -> list:
    out = []
    for v in values:
        try:
            out.append(Fraction(v))
        except (ValueError, OverflowError, TypeError):
            raise NotApplicable("hay valores que no son números finitos") from None
    return out


def _need(values, minimum: int, what: str) -> list:
    data = _exact(values)
    if len(data) < minimum:
        raise NotApplicable(f"{what} necesita al menos {minimum} observaciones y hay {len(data)}")
    return data


def mean(values) -> float:
    data = _need(values, 1, "la media")
    return float(sum(data) / len(data))


def weighted_mean(values, weights) -> float:
    data, w = _need(values, 1, "la media ponderada"), _exact(weights)
    if len(data) != len(w):
        raise NotApplicable("cada valor necesita su ponderación")
    if any(x < 0 for x in w) or not sum(w):
        raise NotApplicable("las ponderaciones deben ser no negativas y sumar más que cero")
    return float(sum(x * y for x, y in zip(data, w)) / sum(w))


def pooled_ratio(numerators, denominators) -> float:
    """Razón agregada: Σ numeradores / Σ denominadores. Es la forma correcta de «promediar» una tasa entre grupos."""
    top, base = _need(numerators, 1, "la razón agregada"), _exact(denominators)
    if len(top) != len(base):
        raise NotApplicable("numeradores y denominadores no están emparejados")
    if any(x < 0 for x in base) or not sum(base):
        raise NotApplicable("el denominador agregado es cero o hay denominadores negativos")
    return float(sum(top) / sum(base))


def median(values) -> float:
    return quantile(values, 0.5)


def _quantile(values, p) -> Fraction:
    data = sorted(_need(values, 1, "el percentil"))
    if not 0 <= p <= 1:
        raise NotApplicable("el percentil debe estar entre 0 y 1")
    position = (len(data) - 1) * Fraction(p)
    low = math.floor(position)
    high = min(low + 1, len(data) - 1)
    return data[low] + (data[high] - data[low]) * (position - low)


def quantile(values, p: float) -> float:
    return float(_quantile(values, p))


def modes(values) -> list:
    """Valores que más se repiten; [] si ninguno se repite (no hay moda informativa)."""
    data = _need(values, 1, "la moda")
    counts = {}
    for x in data:
        counts[x] = counts.get(x, 0) + 1
    top = max(counts.values())
    return [] if top == 1 else sorted(float(x) for x, c in counts.items() if c == top)


def variance(values, sample: bool = True) -> float:
    data = _need(values, 2 if sample else 1, "la varianza muestral" if sample else "la varianza")
    mu = sum(data) / len(data)
    return float(sum((x - mu) ** 2 for x in data) / (len(data) - (1 if sample else 0)))


def stdev(values, sample: bool = True) -> float:
    return math.sqrt(variance(values, sample))


def _mad(data) -> tuple:
    """(mediana, MAD) exactas: pasar antes por coma flotante pierde las diferencias cuando las cifras son muy grandes."""
    centre = _quantile(data, Fraction(1, 2))
    return centre, _quantile([abs(x - centre) for x in data], Fraction(1, 2))


def mad(values) -> float:
    return float(_mad(_need(values, 1, "la desviación absoluta mediana"))[1])


def cv(values) -> float:
    """Coeficiente de variación (%). Solo con valores positivos: con base cercana a cero o signos mezclados no se lee."""
    data = _need(values, 2, "el coeficiente de variación")
    if any(x <= 0 for x in data):
        raise NotApplicable("el coeficiente de variación exige valores estrictamente positivos")
    return stdev(data) / mean(data) * 100


def skewness(values) -> float:
    data = _need(values, 3, "la asimetría")
    n = len(data)
    mu = sum(data) / n
    m2 = sum((x - mu) ** 2 for x in data) / n
    if not m2:
        raise NotApplicable("sin dispersión no hay asimetría que medir")
    m3 = sum((x - mu) ** 3 for x in data) / n
    return float(m3) / float(m2) ** 1.5 * math.sqrt(n * (n - 1)) / (n - 2)


def describe(values) -> dict:
    """Resumen descriptivo. Lo que no se puede calcular queda en `abstentions` con su motivo (nunca un cero de relleno)."""
    data = _need(values, 1, "el resumen")
    out = {"n": len(data), "min": float(min(data)), "max": float(max(data)), "range": float(max(data) - min(data)),
           "mean": mean(data), "median": median(data), "modes": modes(data), "q1": quantile(data, 0.25),
           "q3": quantile(data, 0.75), "mad": mad(data), "abstentions": {},
           "conventions": "cuartiles por interpolación lineal (tipo 7); varianza muestral con n−1"}
    out["iqr"] = out["q3"] - out["q1"]
    for key, call in (("var_pop", lambda: variance(data, False)), ("var_sample", lambda: variance(data)),
                      ("sd_sample", lambda: stdev(data)), ("cv_pct", lambda: cv(data)), ("skew", lambda: skewness(data))):
        try:
            out[key] = call()
        except NotApplicable as exc:
            out["abstentions"][key] = str(exc)
    return out


# ---- valores atípicos ---------------------------------------------------------------------------------------------------
def iqr_outliers(values, k: float = 1.5) -> dict:
    data = _need(values, 4, "el criterio de rango intercuartílico")
    q1, q3 = _quantile(data, Fraction(1, 4)), _quantile(data, Fraction(3, 4))
    if q3 == q1:
        raise NotApplicable("el rango intercuartílico es cero: el criterio señalaría cualquier diferencia")
    low, high = q1 - Fraction(k) * (q3 - q1), q3 + Fraction(k) * (q3 - q1)
    return {"flagged": [i for i, x in enumerate(data) if not low <= x <= high], "low": float(low), "high": float(high),
            "method": f"cercas de Tukey (k = {k})", "n": len(data)}


def z_outliers(values, threshold: float = 3.0) -> dict:
    """Puntuación z clásica. Con n pequeño no puede superar el umbral: |z| ≤ (n − 1)/√n."""
    data = _need(values, 3, "la puntuación z")
    if (len(data) - 1) / math.sqrt(len(data)) <= threshold:
        raise NotApplicable(f"con {len(data)} observaciones ninguna puntuación z puede superar {threshold}: el criterio no sirve")
    s = stdev(data)
    if not s:
        raise NotApplicable("la desviación estándar es cero")
    mu = sum(data) / len(data)
    scores = [float(x - mu) / s for x in data]
    return {"flagged": [i for i, z in enumerate(scores) if abs(z) > threshold], "scores": scores,
            "method": f"z clásico (|z| > {threshold})", "n": len(data)}


def modified_z_outliers(values, threshold: float = 3.5) -> dict:
    """z modificado sobre la mediana y la MAD. El 3,5 es la referencia habitual del método, no un umbral del negocio."""
    data = _need(values, 5, "el z modificado")
    centre, spread = _mad(data)
    if not spread:
        raise NotApplicable("la MAD es cero (más de la mitad de los valores coinciden): el z modificado no está definido")
    scores = [0.6745 * float((x - centre) / spread) for x in data]
    return {"flagged": [i for i, z in enumerate(scores) if abs(z) > threshold], "scores": scores,
            "method": f"z modificado con MAD (|M| > {threshold})", "n": len(data)}


def gesd_outliers(values, max_outliers: int, alpha: float = 0.05) -> dict:
    """ESD generalizada (Rosner): hasta `max_outliers` atípicos; supone normalidad aproximada del resto (NIST 1.3.5.17.3)."""
    exact = _need(values, 15, "la prueba ESD generalizada")
    data = [float(x - exact[0]) for x in exact]      # la prueba no cambia al trasladar: así no se pierden diferencias
    if not 1 <= max_outliers <= len(data) // 2:
        raise NotApplicable("el máximo de atípicos a probar debe estar entre 1 y la mitad de las observaciones")
    remaining, n, steps, found = list(enumerate(data)), len(data), [], 0
    for i in range(1, max_outliers + 1):
        current = [x for _k, x in remaining]
        s = stdev(current)
        if not s:
            break
        mu = mean(current)
        index, value = max(remaining, key=lambda item: abs(item[1] - mu))
        statistic = abs(value - mu) / s
        df = n - i - 1
        t = t_ppf(1 - alpha / (2 * (n - i + 1)), df)
        critical = (n - i) * t / math.sqrt((df + t * t) * (n - i + 1))
        steps.append({"index": index, "r": statistic, "lambda": critical})
        if statistic > critical:
            found = i
        remaining = [item for item in remaining if item[0] != index]
    return {"flagged": [step["index"] for step in steps[:found]], "steps": steps, "n": n,
            "method": f"ESD generalizada (hasta {max_outliers}, α = {alpha})"}


# ---- distribuciones ------------------------------------------------------------------------------------------------------
def normal_cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2))


def normal_ppf(p: float) -> float:
    return _bisect(normal_cdf, p, -40.0, 40.0)


def _bisect(cdf, p: float, low: float, high: float) -> float:
    if not 0 < p < 1:
        raise NotApplicable("la probabilidad debe estar entre 0 y 1 (sin incluirlos)")
    for _ in range(200):
        mid = (low + high) / 2
        if cdf(mid) < p:
            low = mid
        else:
            high = mid
        if high - low <= 1e-12 * max(1.0, abs(mid)):
            break
    return (low + high) / 2


def _beta_fraction(a: float, b: float, x: float) -> float:
    """Fracción continua de la beta incompleta (DLMF 8.17.22), evaluada con el algoritmo de Lentz."""
    tiny = 1e-300
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1)
    d = 1.0 / (d if abs(d) > tiny else tiny)
    value = d
    for m in range(1, 10000):
        for numerator in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                          -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1.0 + numerator * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + numerator / c
            c = c if abs(c) > tiny else tiny
            value *= d * c
        if abs(d * c - 1.0) < 1e-15:
            return value
    raise NotApplicable("la beta incompleta no converge con estos parámetros")


def incomplete_beta(a: float, b: float, x: float) -> float:
    """Beta incompleta regularizada I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return front * _beta_fraction(a, b, x) / a
    return 1.0 - front * _beta_fraction(b, a, 1.0 - x) / b


def t_two_sided_p(t: float, df: float) -> float:
    if df <= 0:
        raise NotApplicable("sin grados de libertad")
    return incomplete_beta(df / 2, 0.5, df / (df + t * t)) if math.isfinite(t) else 0.0


def t_cdf(t: float, df: float) -> float:
    tail = t_two_sided_p(t, df) / 2
    return 1 - tail if t > 0 else tail


def t_ppf(p: float, df: float) -> float:
    return _bisect(lambda t: t_cdf(t, df), p, -1e7, 1e7)


def chi2_sf(x: float, df: float) -> float:
    """Cola derecha de ji-cuadrado: gamma incompleta regularizada Q(df/2, x/2), por serie o por fracción continua
    (algoritmo de Lentz) según convenga (DLMF, capítulo 8)."""
    if df <= 0:
        raise NotApplicable("sin grados de libertad")
    a, z, tiny = df / 2, x / 2, 1e-300
    if z <= 0:
        return 1.0
    front = math.exp(a * math.log(z) - z - math.lgamma(a))
    if z < a + 1:
        term = total = 1 / a
        for n in range(1, 10000):
            term *= z / (a + n)
            total += term
            if term < total * 1e-16:
                return max(0.0, 1 - front * total)
    else:
        b, c = z + 1 - a, 1 / tiny
        value = d = 1 / b
        for i in range(1, 10000):
            numerator = -i * (i - a)
            b += 2
            d = numerator * d + b
            d = 1 / (d if abs(d) > tiny else tiny)
            c = b + numerator / c
            c = c if abs(c) > tiny else tiny
            value *= d * c
            if abs(d * c - 1) < 1e-15:
                return front * value
    raise NotApplicable("la gamma incompleta no converge con estos parámetros")


def f_sf(f: float, d1: float, d2: float) -> float:
    if d1 <= 0 or d2 <= 0:
        raise NotApplicable("sin grados de libertad")
    return 1.0 if f <= 0 else incomplete_beta(d2 / 2, d1 / 2, d2 / (d2 + d1 * f))


# ---- inferencia ----------------------------------------------------------------------------------------------------------
def mean_ci(values, confidence: float = 0.95) -> dict:
    """Intervalo t para la media. Supone observaciones independientes; con n pequeño, además, normalidad aproximada."""
    data = _need(values, 3, "el intervalo de la media")
    n, mu, s = len(data), mean(data), stdev(data)
    half = t_ppf((1 + confidence) / 2, n - 1) * s / math.sqrt(n)
    return {"mean": mu, "low": mu - half, "high": mu + half, "n": n, "confidence": confidence, "method": "t de Student",
            "assumptions": ["observaciones independientes", "normalidad aproximada de la media"]}


def _count(k, n, what: str):
    k, n = _exact([k, n])
    if k.denominator != 1 or n.denominator != 1 or n <= 0 or not 0 <= k <= n:
        raise NotApplicable(f"{what}: se necesitan recuentos enteros con 0 ≤ aciertos ≤ total")
    return int(k), int(n)


def proportion_ci(successes, total, confidence: float = 0.95) -> dict:
    """Intervalo de Wilson (NIST 7.2.4.1): se comporta bien con proporciones extremas y muestras moderadas."""
    k, n = _count(successes, total, "el intervalo de una proporción")
    z = normal_ppf((1 + confidence) / 2)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return {"proportion": p, "low": max(0.0, centre - half), "high": min(1.0, centre + half), "n": n,
            "confidence": confidence, "method": "Wilson", "assumptions": ["ensayos independientes con la misma probabilidad"]}


def fisher_exact(k1: int, n1: int, k2: int, n2: int) -> float:
    """p bilateral exacto para una tabla 2×2 (suma de las tablas tan o menos probables que la observada)."""
    total_k, total = k1 + k2, n1 + n2
    if total > 20000:
        raise NotApplicable("recuentos demasiado grandes para la prueba exacta")
    low, high = max(0, total_k - n2), min(n1, total_k)
    weights = {x: math.comb(n1, x) * math.comb(n2, total_k - x) for x in range(low, high + 1)}
    observed = weights[k1]
    return min(1.0, sum(w for w in weights.values() if w <= observed) / math.comb(total, total_k))


def two_proportions(k1, n1, k2, n2, confidence: float = 0.95) -> dict:
    """Diferencia entre dos proporciones independientes: z agrupado (o Fisher exacto si algún esperado < 5) e intervalo
    de Newcombe basado en Wilson."""
    k1, n1 = _count(k1, n1, "la primera proporción")
    k2, n2 = _count(k2, n2, "la segunda proporción")
    p1, p2 = k1 / n1, k2 / n2
    pooled = (k1 + k2) / (n1 + n2)
    if pooled in (0.0, 1.0):
        raise NotApplicable("no hay variación: todos los casos tienen el mismo resultado")
    small = min(n1 * pooled, n1 * (1 - pooled), n2 * pooled, n2 * (1 - pooled)) < 5
    if small:
        p_value, test = fisher_exact(k1, n1, k2, n2), "Fisher exacta bilateral"
    else:
        z = (p1 - p2) / math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
        p_value, test = math.erfc(abs(z) / math.sqrt(2)), "z para dos proporciones"
    a, b = proportion_ci(k1, n1, confidence), proportion_ci(k2, n2, confidence)
    low = (p1 - p2) - math.sqrt((p1 - a["low"]) ** 2 + (b["high"] - p2) ** 2)
    high = (p1 - p2) + math.sqrt((a["high"] - p1) ** 2 + (p2 - b["low"]) ** 2)
    return {"difference": p1 - p2, "low": low, "high": high, "p_value": p_value, "test": test, "n": (n1, n2),
            "confidence": confidence, "method": f"{test}; intervalo de Newcombe",
            "assumptions": ["los dos grupos son independientes", "cada caso es independiente de los demás"]}


def paired_t(before, after, confidence: float = 0.95) -> dict:
    a, b = _exact(before), _exact(after)
    if len(a) != len(b):
        raise NotApplicable("los datos pareados deben tener la misma cantidad de observaciones")
    diffs = [y - x for x, y in zip(a, b)]
    _need(diffs, 3, "la prueba pareada")
    n, mu, s = len(diffs), mean(diffs), stdev(diffs)
    if not s:
        raise NotApplicable("todas las diferencias son iguales: no hay variabilidad que contrastar")
    t = mu / (s / math.sqrt(n))
    half = t_ppf((1 + confidence) / 2, n - 1) * s / math.sqrt(n)
    return {"difference": mu, "low": mu - half, "high": mu + half, "t": t, "df": n - 1, "p_value": t_two_sided_p(t, n - 1),
            "effect_dz": mu / s, "n": n, "confidence": confidence, "method": "t pareada",
            "assumptions": ["pares independientes entre sí", "diferencias aproximadamente normales"]}


def welch_t(x, y, confidence: float = 0.95) -> dict:
    a, b = _need(x, 3, "la prueba de Welch"), _need(y, 3, "la prueba de Welch")
    va, vb = variance(a) / len(a), variance(b) / len(b)
    if not va + vb:
        raise NotApplicable("ninguno de los dos grupos varía")
    difference = mean(a) - mean(b)
    t = difference / math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    half = t_ppf((1 + confidence) / 2, df) * math.sqrt(va + vb)
    pooled = math.sqrt(((len(a) - 1) * variance(a) + (len(b) - 1) * variance(b)) / (len(a) + len(b) - 2))
    correction = 1 - 3 / (4 * (len(a) + len(b)) - 9)
    return {"difference": difference, "low": difference - half, "high": difference + half, "t": t, "df": df,
            "p_value": t_two_sided_p(t, df), "effect_g": difference / pooled * correction, "n": (len(a), len(b)),
            "confidence": confidence, "method": "t de Welch (varianzas distintas)",
            "assumptions": ["grupos independientes", "observaciones independientes", "normalidad aproximada"]}


def anova_oneway(groups) -> dict:
    data = [_need(g, 2, "cada grupo del ANOVA") for g in groups]
    if len(data) < 3:
        raise NotApplicable("el ANOVA de un factor se usa con tres grupos o más")
    n, k = sum(len(g) for g in data), len(data)
    grand = sum(sum(g) for g in data) / n
    between = sum(len(g) * (sum(g) / len(g) - grand) ** 2 for g in data)
    within = sum((x - sum(g) / len(g)) ** 2 for g in data for x in g)
    if not within:
        raise NotApplicable("no hay variación dentro de los grupos")
    f = float(between / (k - 1)) / float(within / (n - k))
    return {"f": f, "df": (k - 1, n - k), "p_value": f_sf(f, k - 1, n - k), "eta_squared": float(between / (between + within)),
            "n": n, "method": "ANOVA de un factor",
            "assumptions": ["grupos y observaciones independientes", "residuos aproximadamente normales",
                            "varianzas semejantes"]}


def _midranks2(values) -> list:
    """Rangos con empates promediados, multiplicados por 2 (enteros exactos)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks, i = [0] * len(values), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = i + j + 2
        i = j + 1
    return ranks


def wilcoxon_signed_rank(before, after) -> dict:
    """Prueba exacta de rangos con signo (distribución de permutación de los signos; los ceros se descartan)."""
    a, b = _exact(before), _exact(after)
    if len(a) != len(b):
        raise NotApplicable("los datos pareados deben tener la misma cantidad de observaciones")
    diffs = [y - x for x, y in zip(a, b) if y != x]
    if not 5 <= len(diffs) <= 50:
        raise NotApplicable(f"la prueba exacta de Wilcoxon se usa con 5 a 50 diferencias no nulas y hay {len(diffs)}")
    ranks = _midranks2([abs(d) for d in diffs])
    observed = sum(r for r, d in zip(ranks, diffs) if d > 0)
    ways = {0: 1}
    for r in ranks:
        step = dict(ways)
        for total, count in ways.items():
            step[total + r] = step.get(total + r, 0) + count
        ways = step
    centre = sum(ranks) / 2
    extreme = sum(c for total, c in ways.items() if abs(total - centre) >= abs(observed - centre))
    return {"w_plus": observed / 2, "p_value": extreme / 2 ** len(ranks), "n": len(diffs), "zeros": len(a) - len(diffs),
            "method": "Wilcoxon de rangos con signo, exacta", "assumptions": ["pares independientes",
                                                                           "diferencias simétricas respecto de su mediana"]}


def mann_whitney(x, y) -> dict:
    """Prueba exacta de Mann–Whitney (permutación de los rangos, con empates)."""
    a, b = _need(x, 3, "Mann–Whitney"), _need(y, 3, "Mann–Whitney")
    if len(a) + len(b) > 40:
        raise NotApplicable("la versión exacta se limita a 40 observaciones en total")
    ranks = _midranks2(a + b)
    observed = sum(ranks[:len(a)])
    ways = [{} for _ in range(len(a) + 1)]
    ways[0][0] = 1
    for r in ranks:
        for size in range(len(a), 0, -1):
            for total, count in ways[size - 1].items():
                ways[size][total + r] = ways[size].get(total + r, 0) + count
    centre = len(a) * sum(ranks) / len(ranks)
    extreme = sum(c for total, c in ways[len(a)].items() if abs(total - centre) >= abs(observed - centre) - 1e-9)
    u = observed / 2 - len(a) * (len(a) + 1) / 2
    return {"u": u, "p_value": extreme / math.comb(len(ranks), len(a)), "n": (len(a), len(b)),
            "effect_cliff": 2 * u / (len(a) * len(b)) - 1, "method": "Mann–Whitney exacta",
            "assumptions": ["grupos independientes", "observaciones independientes"]}


def holm(p_values, alpha: float = 0.05) -> list:
    """Corrección de Holm: p ajustados en el orden de entrada y si se rechaza cada hipótesis."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted, running = [0.0] * len(p_values), 0.0
    for position, i in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - position) * p_values[i]))
        adjusted[i] = running
    return [{"p": p, "adjusted": a, "rejected": a <= alpha} for p, a in zip(p_values, adjusted)]


# ---- relaciones ----------------------------------------------------------------------------------------------------------
def pearson(x, y) -> float:
    a, b = _need(x, 3, "la correlación"), _exact(y)
    if len(a) != len(b):
        raise NotApplicable("las dos variables deben estar emparejadas")
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    sa, sb = sum((v - ma) ** 2 for v in a), sum((v - mb) ** 2 for v in b)
    if not sa or not sb:
        raise NotApplicable("una de las variables no varía: la correlación no está definida")
    r = float(sum((p - ma) * (q - mb) for p, q in zip(a, b))) / math.sqrt(float(sa) * float(sb))
    return max(-1.0, min(1.0, r))


def spearman(x, y) -> float:
    a, b = _need(x, 3, "la correlación de rangos"), _exact(y)
    if len(a) != len(b):
        raise NotApplicable("las dos variables deben estar emparejadas")
    return pearson(_midranks2(a), _midranks2(b))


def correlation(x, y, confidence: float = 0.95, minimum: int = 8) -> dict:
    """Pearson y Spearman con su incertidumbre. Con menos de `minimum` pares no se informa ninguna: un coeficiente con tan
    pocas observaciones cambia por completo al añadir una."""
    a, b = _need(x, minimum, "informar una correlación"), _exact(y)
    r, rho = pearson(a, b), spearman(a, b)
    n = len(a)
    if abs(r) < 1:
        t = r * math.sqrt((n - 2) / (1 - r * r))
        p_value = t_two_sided_p(t, n - 2)
        z, half = math.atanh(r), normal_ppf((1 + confidence) / 2) / math.sqrt(n - 3)
        low, high = math.tanh(z - half), math.tanh(z + half)
    else:
        p_value, low, high = 0.0, r, r
    kept = [i for i in range(n) if len(set(a[:i] + a[i + 1:])) > 1 and len(set(b[:i] + b[i + 1:])) > 1]
    leave = [pearson(a[:i] + a[i + 1:], b[:i] + b[i + 1:]) for i in kept]
    degenerate = [i for i in range(n) if i not in kept]      # sin esa observación una variable deja de variar
    return {"r": r, "rho": rho, "n": n, "p_value": p_value, "low": low, "high": high, "confidence": confidence,
            "leave_one_out": (min(leave), max(leave)) if leave else None,
            "influential": bool(degenerate) or bool(leave) and max(abs(v - r) for v in leave) > 0.25,
            "degenerate": degenerate,
            "method": "Pearson y Spearman; intervalo por z de Fisher",
            "assumptions": ["pares independientes (no se cumple en series con tendencia)",
                            "relación aproximadamente lineal para Pearson"]}


# ---- tendencia -----------------------------------------------------------------------------------------------------------
def linear_fit(x, y) -> dict:
    a, b = _need(x, 3, "la recta de tendencia"), _exact(y)
    if len(a) != len(b):
        raise NotApplicable("las dos variables deben estar emparejadas")
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    sxx = sum((v - ma) ** 2 for v in a)
    if not sxx:
        raise NotApplicable("la variable explicativa no varía")
    slope = sum((p - ma) * (q - mb) for p, q in zip(a, b)) / sxx
    intercept = mb - slope * ma
    residuals = [q - (intercept + slope * p) for p, q in zip(a, b)]
    sse = sum(e * e for e in residuals)
    sst = sum((q - mb) ** 2 for q in b)
    n = len(a)
    se = math.sqrt(float(sse) / (n - 2) / float(sxx))
    return {"slope": float(slope), "intercept": float(intercept), "r2": float(1 - sse / sst) if sst else None,
            "se_slope": se, "residual_sd": math.sqrt(float(sse) / (n - 2)), "n": n, "x_mean": float(ma), "sxx": float(sxx),
            "residuals": [float(e) for e in residuals], "method": "mínimos cuadrados"}


def mann_kendall(values) -> dict:
    """Prueba de tendencia monótona. Exacta sin empates (distribución de inversiones); con empates, aproximación normal con
    corrección, solo desde 10 observaciones."""
    data = _need(values, 4, "la prueba de Mann–Kendall")
    n = len(data)
    s = sum((data[j] > data[i]) - (data[j] < data[i]) for i in range(n) for j in range(i + 1, n))
    ties = {}
    for v in data:
        ties[v] = ties.get(v, 0) + 1
    if len(ties) == n:
        if n > 60:
            raise NotApplicable("serie demasiado larga para la distribución exacta")
        counts = [1]
        for m in range(2, n + 1):                                    # número de permutaciones por número de inversiones
            step = [0] * (len(counts) + m - 1)
            for i, c in enumerate(counts):
                for k in range(m):
                    step[i + k] += c
            counts = step
        pairs = n * (n - 1) // 2
        extreme = sum(c for inversions, c in enumerate(counts) if abs(pairs - 2 * inversions) >= abs(s))
        p_value, method = extreme / math.factorial(n), "Mann–Kendall exacta"
    else:
        if n < 10:
            raise NotApplicable("con empates y menos de 10 observaciones no hay un p fiable")
        spread = (n * (n - 1) * (2 * n + 5) - sum(t * (t - 1) * (2 * t + 5) for t in ties.values())) / 18
        if not spread:
            raise NotApplicable("la serie es constante")
        z = 0.0 if not s else (s - (1 if s > 0 else -1)) / math.sqrt(spread)
        p_value, method = math.erfc(abs(z) / math.sqrt(2)), "Mann–Kendall, aproximación normal con empates"
    return {"s": s, "p_value": p_value, "n": n, "method": method,
            "assumptions": ["observaciones sin autocorrelación fuerte aparte de la tendencia"]}


def autocorrelation(values, lag: int = 1) -> float:
    """Coeficiente de autocorrelación (NIST 1.3.5.12)."""
    data = _need(values, max(4, lag + 3), "la autocorrelación")
    mu = sum(data) / len(data)
    base = sum((x - mu) ** 2 for x in data)
    if not base:
        raise NotApplicable("la serie es constante")
    return float(sum((data[i] - mu) * (data[i + lag] - mu) for i in range(len(data) - lag)) / base)


def ljung_box(values, lags: int) -> dict:
    """Contraste conjunto de autocorrelación hasta el retardo `lags` (Ljung–Box; NIST 6.4.4.8.1): Q = n(n+2) Σ r²/(n−k),
    ji-cuadrado con `lags` grados de libertad. Un p alto no demuestra independencia."""
    n = len(values)
    if not 1 <= lags <= n - 3:
        raise NotApplicable("el contraste de Ljung–Box necesita más observaciones que retardos")
    q = n * (n + 2) * sum(autocorrelation(values, k) ** 2 / (n - k) for k in range(1, lags + 1))
    return {"q": q, "lags": lags, "p_value": chi2_sf(q, lags), "method": "Ljung–Box"}


# ---- descomposiciones y concentración ---------------------------------------------------------------------------------
def price_volume(q0, p0, q1, p1) -> dict:
    """Efecto volumen (a precio inicial) y efecto precio (a cantidad final): suman exactamente el cambio de q·p. El término
    conjunto queda en el efecto precio; otra convención lo repartiría de otra forma."""
    a, b, c, d = _exact([q0, p0, q1, p1])
    volume, price = (c - a) * b, (d - b) * c
    return {"volume": volume, "price": price, "total": c * d - a * b, "interaction": (c - a) * (d - b),
            "method": "volumen al precio inicial; precio a la cantidad final"}


def concentration(values) -> dict:
    """Participaciones y HHI (0–10.000) **dentro del conjunto dado**, no de un mercado que no se conoce."""
    data = _need(values, 2, "la concentración")
    total = sum(data)
    if any(x < 0 for x in data) or not total:
        raise NotApplicable("las participaciones exigen valores no negativos con suma mayor que cero")
    shares = sorted((float(x / total) for x in data), reverse=True)
    return {"shares": shares, "top1": shares[0], "top3": sum(shares[:3]), "hhi": sum(s * s for s in shares) * 10000,
            "n": len(data)}
