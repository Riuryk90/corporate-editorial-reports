"""Validación numérica de `tools/stats_core.py` (**[EXPERIMENTAL]**, CER-FINAL-VALIDATION).

Cada método se contrasta con una referencia que no comparte implementación: conjuntos de referencia publicados (NIST),
casos con solución analítica, el módulo `statistics` de la biblioteca estándar, integración numérica de la densidad,
tablas de valores críticos o enumeración por fuerza bruta.
"""

import itertools
import math
import statistics
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import stats_core as s  # noqa: E402

SAMPLE = [12.5, 7, 9.25, 14, 3, 9.25, 21, 8, 11, 6.5, 13]

# NIST/SEMATECH e-Handbook 1.3.5.17.3, ejemplo de la prueba ESD generalizada (datos de Rosner; dominio público).
ROSNER = [-0.25, 0.68, 0.94, 1.15, 1.20, 1.26, 1.26, 1.34, 1.38, 1.43, 1.49, 1.49, 1.55, 1.56, 1.58, 1.65, 1.69, 1.70, 1.76,
          1.77, 1.81, 1.91, 1.94, 1.96, 1.99, 2.06, 2.09, 2.10, 2.14, 2.15, 2.23, 2.24, 2.26, 2.35, 2.37, 2.40, 2.47, 2.54,
          2.62, 2.64, 2.90, 2.92, 2.92, 2.93, 3.21, 3.26, 3.30, 3.59, 3.68, 4.30, 4.64, 5.34, 5.42, 6.01]
ROSNER_R = [3.118, 2.942, 3.179, 2.810, 2.815, 2.848, 2.279, 2.310, 2.101, 2.067]
ROSNER_LAMBDA = [3.158, 3.151, 3.143, 3.136, 3.128, 3.120, 3.111, 3.103, 3.094, 3.085]

# NIST StRD, regresión lineal «Norris» (pares y, x) y sus valores certificados.
NORRIS = [(0.1, 0.2), (338.8, 337.4), (118.1, 118.2), (888.0, 884.6), (9.2, 10.1), (228.1, 226.5), (668.5, 666.3),
          (998.5, 996.3), (449.1, 448.6), (778.9, 777.0), (559.2, 558.2), (0.3, 0.4), (0.1, 0.6), (778.1, 775.5),
          (668.8, 666.9), (339.3, 338.0), (448.9, 447.5), (10.8, 11.6), (557.7, 556.0), (228.3, 228.1), (998.0, 995.8),
          (888.8, 887.6), (119.6, 120.2), (0.3, 0.3), (0.6, 0.3), (557.6, 556.8), (339.3, 339.1), (888.0, 887.2),
          (998.5, 999.0), (778.9, 779.0), (10.2, 11.1), (117.6, 118.3), (228.9, 229.2), (668.4, 669.1), (449.2, 448.9),
          (0.2, 0.5)]


def simpson(f, a, b, n=4000):
    h = (b - a) / n
    total = f(a) + f(b) + sum((4 if i % 2 else 2) * f(a + i * h) for i in range(1, n))
    return total * h / 3


def t_density(df):
    norm = math.gamma((df + 1) / 2) / (math.sqrt(df * math.pi) * math.gamma(df / 2))
    return lambda x: norm * (1 + x * x / df) ** (-(df + 1) / 2)


class Descriptive(unittest.TestCase):
    def test_against_standard_library(self):
        d = s.describe(SAMPLE)
        self.assertAlmostEqual(d["mean"], statistics.fmean(SAMPLE), 12)
        self.assertAlmostEqual(d["median"], statistics.median(SAMPLE), 12)
        self.assertAlmostEqual(d["var_sample"], statistics.variance(SAMPLE), 12)
        self.assertAlmostEqual(d["var_pop"], statistics.pvariance(SAMPLE), 12)
        self.assertAlmostEqual(d["sd_sample"], statistics.stdev(SAMPLE), 12)
        q = statistics.quantiles(SAMPLE, n=4, method="inclusive")
        self.assertAlmostEqual(d["q1"], q[0], 12)
        self.assertAlmostEqual(d["q3"], q[2], 12)
        self.assertEqual(d["modes"], [9.25])
        self.assertAlmostEqual(d["mad"], statistics.median([abs(x - statistics.median(SAMPLE)) for x in SAMPLE]), 12)

    def test_skewness_definition(self):
        data, n = [1, 2, 3, 4, 50], 5
        mu = sum(data) / n
        g1 = (sum((x - mu) ** 3 for x in data) / n) / (sum((x - mu) ** 2 for x in data) / n) ** 1.5
        self.assertAlmostEqual(s.skewness(data), g1 * math.sqrt(n * (n - 1)) / (n - 2), 12)
        self.assertAlmostEqual(s.skewness([1, 2, 3]), 0.0, 12)

    def test_nist_numerical_accuracy_datasets(self):
        """NumAcc2–4 del NIST: media, desviación y autocorrelación certificadas, con cifras casi iguales."""
        for centre, low, high in ((1.2, "1.1", "1.3"), ("1000000.2", "1000000.1", "1000000.3"),
                                  ("10000000.2", "10000000.1", "10000000.3")):
            from fractions import Fraction
            data = [Fraction(str(centre))] + [Fraction(low), Fraction(high)] * 500
            self.assertAlmostEqual(s.mean(data), float(Fraction(str(centre))), 7)
            self.assertAlmostEqual(s.stdev(data), 0.1, 12)
            self.assertAlmostEqual(s.autocorrelation(data), -0.999, 12)

    def test_weighted_and_pooled(self):
        self.assertAlmostEqual(s.weighted_mean([10, 20], [1, 3]), 17.5)
        self.assertAlmostEqual(s.pooled_ratio([9, 20], [10, 100]), 29 / 110)      # no la media de 90 % y 20 %
        self.assertRaises(s.NotApplicable, s.weighted_mean, [1, 2], [0, 0])
        self.assertRaises(s.NotApplicable, s.pooled_ratio, [1], [0])

    def test_abstentions_are_explicit(self):
        d = s.describe([5])
        self.assertIn("var_sample", d["abstentions"])
        self.assertNotIn("sd_sample", d)
        self.assertRaises(s.NotApplicable, s.cv, [-1, 2, 3])
        self.assertRaises(s.NotApplicable, s.cv, [0, 2, 3])
        self.assertRaises(s.NotApplicable, s.skewness, [4, 4, 4])
        self.assertRaises(s.NotApplicable, s.mean, [])
        self.assertRaises(s.NotApplicable, s.mean, [float("nan")])


class Outliers(unittest.TestCase):
    def test_gesd_matches_the_nist_example(self):
        out = s.gesd_outliers(ROSNER, 10)
        for step, r, lam in zip(out["steps"], ROSNER_R, ROSNER_LAMBDA):
            self.assertAlmostEqual(step["r"], r, 2)
            self.assertAlmostEqual(step["lambda"], lam, 2)
        self.assertEqual(sorted(ROSNER[i] for i in out["flagged"]), [5.34, 5.42, 6.01])

    def test_single_step_methods_can_be_masked(self):
        """Dos extremos se ocultan entre sí: la z clásica calla y la MAD los señala."""
        data = [10, 11, 9, 10, 12, 11, 10, 9, 11, 10, 40, 41]
        self.assertEqual(s.z_outliers(data)["flagged"], [])
        self.assertEqual(s.modified_z_outliers(data)["flagged"], [10, 11])
        self.assertEqual(s.iqr_outliers(data)["flagged"], [10, 11])

    def test_guards(self):
        self.assertRaises(s.NotApplicable, s.z_outliers, [1, 2, 3, 4, 100])          # |z| ≤ (n−1)/√n < 3
        self.assertRaises(s.NotApplicable, s.modified_z_outliers, [5, 5, 5, 5, 9])   # MAD = 0
        self.assertRaises(s.NotApplicable, s.iqr_outliers, [5, 5, 5, 5, 9])
        self.assertRaises(s.NotApplicable, s.gesd_outliers, list(range(10)), 2)


class Distributions(unittest.TestCase):
    def test_t_critical_values_from_tables(self):
        for p, df, value in ((0.975, 1, 12.7062), (0.975, 2, 4.3027), (0.975, 5, 2.5706), (0.975, 10, 2.2281),
                             (0.975, 30, 2.0423), (0.975, 120, 1.9799), (0.995, 10, 3.1693), (0.95, 20, 1.7247)):
            self.assertAlmostEqual(s.t_ppf(p, df), value, 3)

    def test_t_cdf_against_numeric_integration(self):
        for df in (3, 7.5, 24):
            for x in (0.3, 1.7, 4.0):
                self.assertAlmostEqual(s.t_cdf(x, df), 0.5 + simpson(t_density(df), 0, x), 9)

    def test_f_and_normal_tables(self):
        for d1, d2, critical in ((2, 10, 4.1028), (3, 20, 3.0984), (4, 30, 2.6896)):
            self.assertAlmostEqual(s.f_sf(critical, d1, d2), 0.05, 4)
        self.assertAlmostEqual(s.normal_ppf(0.975), 1.959964, 5)
        self.assertAlmostEqual(s.normal_cdf(1.0), 0.8413447460685, 10)


class Inference(unittest.TestCase):
    def test_wilson_solves_its_defining_equation(self):
        out, z = s.proportion_ci(4, 20, 0.90), 1.6448536269515
        for bound in (out["low"], out["high"]):
            self.assertAlmostEqual(abs(0.2 - bound) / math.sqrt(bound * (1 - bound) / 20), z, 6)
        self.assertEqual(s.proportion_ci(0, 10)["low"], 0.0)
        self.assertRaises(s.NotApplicable, s.proportion_ci, 11, 10)
        self.assertRaises(s.NotApplicable, s.proportion_ci, 1.5, 10)

    def test_fisher_known_table(self):
        self.assertAlmostEqual(s.fisher_exact(3, 4, 1, 4), 34 / 70, 12)

    def test_two_proportions(self):
        big = s.two_proportions(450, 500, 380, 450)
        pooled = 830 / 950
        z = (0.9 - 380 / 450) / math.sqrt(pooled * (1 - pooled) * (1 / 500 + 1 / 450))
        self.assertAlmostEqual(big["p_value"], 2 * (1 - statistics.NormalDist().cdf(abs(z))), 10)
        self.assertLess(big["low"], big["difference"])
        self.assertLess(big["difference"], big["high"])
        self.assertIn("Fisher", s.two_proportions(3, 4, 1, 4)["test"])
        self.assertRaises(s.NotApplicable, s.two_proportions, 10, 10, 12, 12)

    def test_paired_and_welch_against_integration(self):
        before, after = [10, 12, 9, 14, 11, 13], [12, 13, 9, 17, 12, 16]
        out = s.paired_t(before, after)
        d = [y - x for x, y in zip(before, after)]
        t = statistics.fmean(d) / (statistics.stdev(d) / math.sqrt(len(d)))
        self.assertAlmostEqual(out["t"], t, 12)
        self.assertAlmostEqual(out["p_value"], 1 - 2 * simpson(t_density(len(d) - 1), 0, abs(t)), 8)
        w = s.welch_t(before, after)
        va, vb = statistics.variance(before) / 6, statistics.variance(after) / 6
        tw = (statistics.fmean(before) - statistics.fmean(after)) / math.sqrt(va + vb)
        df = (va + vb) ** 2 / (va ** 2 / 5 + vb ** 2 / 5)
        self.assertAlmostEqual(w["t"], tw, 12)
        self.assertAlmostEqual(w["p_value"], 1 - 2 * simpson(t_density(df), 0, abs(tw)), 8)
        ci = s.mean_ci(before)
        half = s.t_ppf(0.975, 5) * statistics.stdev(before) / math.sqrt(6)
        self.assertAlmostEqual(ci["high"] - ci["mean"], half, 12)

    def test_wilcoxon_against_brute_force(self):
        before, after = [10, 12, 9, 14, 11, 13, 8, 15], [12, 15, 8, 17, 12, 16, 8, 14]       # con empates y un cero
        diffs = [y - x for x, y in zip(before, after) if y != x]
        order = sorted(abs(d) for d in diffs)
        ranks = [statistics.fmean(i + 1 for i, v in enumerate(order) if v == abs(d)) for d in diffs]
        observed = sum(r for r, d in zip(ranks, diffs) if d > 0)
        centre = sum(ranks) / 2
        hits = sum(abs(sum(r for r, sign in zip(ranks, signs) if sign) - centre) >= abs(observed - centre) - 1e-9
                   for signs in itertools.product((0, 1), repeat=len(diffs)))
        out = s.wilcoxon_signed_rank(before, after)
        self.assertAlmostEqual(out["p_value"], hits / 2 ** len(diffs), 12)
        self.assertEqual(out["zeros"], 1)

    def test_mann_whitney_against_brute_force(self):
        x, y = [1, 4, 6, 7, 9], [2, 3, 5, 5, 8, 10]
        data = x + y
        ranks = [statistics.fmean(i + 1 for i, v in enumerate(sorted(data)) if v == d) for d in data]
        observed, centre = sum(ranks[:5]), 5 * sum(ranks) / len(ranks)
        sums = [sum(c) for c in itertools.combinations(ranks, 5)]
        out = s.mann_whitney(x, y)
        self.assertAlmostEqual(out["p_value"],
                               sum(abs(v - centre) >= abs(observed - centre) - 1e-9 for v in sums) / len(sums), 12)
        self.assertEqual(out["u"], sum((a > b) + 0.5 * (a == b) for a in x for b in y))

    def test_anova_by_definition(self):
        groups = [[6, 8, 4, 5, 3, 4], [8, 12, 9, 11, 6, 8], [13, 9, 11, 8, 7, 12]]
        out = s.anova_oneway(groups)
        grand = statistics.fmean(v for g in groups for v in g)
        between = sum(len(g) * (statistics.fmean(g) - grand) ** 2 for g in groups) / 2
        within = sum((v - statistics.fmean(g)) ** 2 for g in groups for v in g) / 15
        self.assertAlmostEqual(out["f"], between / within, 12)
        self.assertLess(out["p_value"], 0.01)
        self.assertRaises(s.NotApplicable, s.anova_oneway, [[1, 1], [2, 2], [3, 3]])

    def test_holm(self):
        out = s.holm([0.01, 0.04, 0.03, 0.005])
        for row, expected in zip(out, [0.03, 0.06, 0.06, 0.02]):
            self.assertAlmostEqual(row["adjusted"], expected, 12)
        self.assertEqual([row["rejected"] for row in out], [True, False, False, True])


class Relations(unittest.TestCase):
    def test_pearson_spearman_against_standard_library(self):
        x, y = [1, 2, 3, 4, 5, 6, 7, 8, 9], [2, 4, 5, 4, 5, 7, 8, 9, 12]
        out = s.correlation(x, y)
        self.assertAlmostEqual(out["r"], statistics.correlation(x, y), 12)
        self.assertAlmostEqual(out["rho"], statistics.correlation(x, y, method="ranked"), 12)
        self.assertLess(out["low"], out["r"])
        self.assertLess(out["r"], out["high"])

    def test_influential_point_is_reported(self):
        x, y = [1, 2, 3, 4, 5, 6, 7, 40], [5, 3, 6, 2, 6, 3, 5, 40]
        self.assertTrue(s.correlation(x, y)["influential"])

    def test_guards(self):
        self.assertRaises(s.NotApplicable, s.correlation, [1, 2, 3], [3, 2, 1])          # menos de 8 pares
        self.assertRaises(s.NotApplicable, s.pearson, [1, 1, 1], [1, 2, 3])


class Trend(unittest.TestCase):
    def test_norris_certified_regression(self):
        fit = s.linear_fit([x for _y, x in NORRIS], [y for y, _x in NORRIS])
        self.assertAlmostEqual(fit["slope"], 1.00211681802045, 12)
        self.assertAlmostEqual(fit["intercept"], -0.262323073774029, 11)
        self.assertAlmostEqual(fit["se_slope"], 0.429796848199937e-3, 14)
        self.assertAlmostEqual(fit["residual_sd"], 0.884796396144373, 11)
        self.assertAlmostEqual(fit["r2"], 0.999993745883712, 12)

    def test_mann_kendall_against_brute_force(self):
        for values in ([1, 2, 3, 4], [3, 1, 4, 2, 6, 5], [1, 3, 2, 4, 5, 6, 7]):
            n = len(values)

            def stat(v):
                return sum((v[j] > v[i]) - (v[j] < v[i]) for i in range(n) for j in range(i + 1, n))

            perms = [stat(p) for p in itertools.permutations(range(n))]
            out = s.mann_kendall(values)
            self.assertAlmostEqual(out["p_value"], sum(abs(v) >= abs(stat(values)) for v in perms) / len(perms), 12)

    def test_four_points_cannot_reach_significance(self):
        self.assertAlmostEqual(s.mann_kendall([1, 2, 3, 4])["p_value"], 2 / 24, 12)
        self.assertRaises(s.NotApplicable, s.mann_kendall, [1, 2, 2, 3, 4])           # empates y pocos datos
        self.assertRaises(s.NotApplicable, s.mann_kendall, [2] * 12)


class Portmanteau(unittest.TestCase):                                                          # RA-05
    def test_chi_square_tail_matches_tables_and_numerical_integration(self):
        # NIST/SEMATECH e-Handbook 1.3.6.7.4, valores críticos de ji-cuadrado (cola 0,05 y 0,10)
        for x, df, p in ((3.841, 1, 0.05), (2.706, 1, 0.10), (18.307, 10, 0.05), (21.026, 12, 0.05), (36.415, 24, 0.05)):
            self.assertAlmostEqual(s.chi2_sf(x, df), p, places=3)
        for x, df in ((3.0, 4), (12.5, 7), (40.0, 12)):
            density = lambda t: math.exp((df / 2 - 1) * math.log(t) - t / 2 - math.lgamma(df / 2) - df / 2 * math.log(2))
            self.assertAlmostEqual(s.chi2_sf(x, df), 1 - simpson(density, 1e-9, x), places=6)
        self.assertEqual(s.chi2_sf(0, 3), 1.0)

    def test_ljung_box_follows_its_definition(self):
        mu = statistics.fmean(SAMPLE)
        base = sum((x - mu) ** 2 for x in SAMPLE)
        r = [sum((a - mu) * (b - mu) for a, b in zip(SAMPLE, SAMPLE[k:])) / base for k in (1, 2, 3)]
        n = len(SAMPLE)
        q = n * (n + 2) * sum(v * v / (n - k) for k, v in enumerate(r, 1))
        out = s.ljung_box(SAMPLE, 3)
        self.assertAlmostEqual(out["q"], q)
        self.assertAlmostEqual(out["p_value"], s.chi2_sf(q, 3))
        self.assertRaises(s.NotApplicable, s.ljung_box, SAMPLE, n - 2)


class Decomposition(unittest.TestCase):
    def test_price_volume_adds_up(self):
        out = s.price_volume(100, 10, 110, 12)
        self.assertEqual((out["volume"], out["price"], out["total"], out["interaction"]), (100, 220, 320, 20))

    def test_concentration(self):
        out = s.concentration([50, 30, 20])
        self.assertAlmostEqual(out["hhi"], 3800.0)
        self.assertEqual(out["top1"], 0.5)
        self.assertRaises(s.NotApplicable, s.concentration, [5, -1])


if __name__ == "__main__":
    unittest.main()
