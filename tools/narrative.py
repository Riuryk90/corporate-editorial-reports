#!/usr/bin/env python3
"""Valida el plan editorial que redacta el agente y sustituye los `{hecho}` (**[EXPERIMENTAL]**, CER-MACRO-06).

El agente razona y redacta; aquí se comprueba lo comprobable: ninguna cifra escrita a mano, toda frase interpretativa ligada
a hechos, causas solo como hipótesis, sin tendencias ni pronósticos con dos períodos, sin «mejora» donde los datos no dicen
qué es mejor, verbos de dirección coherentes con el signo, sin métricas ni comparadores que no están en los datos. Son
controles léxicos: atrapan errores frecuentes, **no** demuestran que una interpretación sea acertada.
"""

from __future__ import annotations

import re
import unicodedata

import art_direction
import assertions
import claims
import claims_check
from txt_intake import plain

PLAN_VERSION = "0.2"          # 0.2: control semántico obligatorio (CER-MACRO-08)
# tipo de frase → (etiqueta visible, tipo de afirmación del contrato)
KINDS = {"fact": ("Dato calculado", "fact"), "reading": ("Lectura", "interpretation"), "strength": ("Fortaleza", "interpretation"),
         "weakness": ("Debilidad", "interpretation"), "hypothesis": ("Hipótesis", "inference"),
         "recommendation": ("Recomendación", "recommendation"), "research": ("Por investigar", "unknown"),
         "conclusion": ("Conclusión", "interpretation"), "implication": ("Implicación ejecutiva", "interpretation")}
COVERAGE = {"answered": "respondida", "partial": "respondida en parte",
            "unanswerable": "no respondible con los datos disponibles"}
ROLES = ("overview", "analysis", "contrast", "detail", "conclusions", "method")
COMPOSITIONS = ("split", "split-right", "stack", "editorial", "hero", "cards", "register")
SCALES = ("normal", "grande")
COVERS, BACKS = ("full", "split", "type"), ("panel", "light")
MAX_SUMMARY_FIGURES = 4
CHARTS = ("ranking", "dumbbell", "slope", "gaps", "changes", "bridge", "share", "columns", "table", "positions", "scatter",
          "series", "forecast", "scenario", "sparks")                              # las cuatro últimas, con series
CHART_STYLES = ("classic", "editorial", "premium")
PLACEMENTS = ("band", "side-right", "side-left", "wide")
LIMITS = {"headline": 110, "lead": 340, "statement": 270, "question": 120, "note": 220, "title": 70, "topic": 34,
          "exhibit": 70, "label": 60}
CALCULATED = 600                    # frase formada solo por afirmaciones calculadas (la geometría se audita aparte)
MAX_PAGES, MAX_STATEMENTS, MAX_FIGURES, MAX_EXHIBITS = 16, 4, 4, 3
_REF = re.compile(r"\{([A-Za-z0-9_.]+)\}")


def _words(*patterns):
    return re.compile(r"\b(" + "|".join(patterns) + r")\b")


_CAUSAL = _words(r"porque", r"debido al?", r"gracias al?", r"a causa del?", r"explicad[oa]s? por", r"se explica\w*", r"impulsad[oa]s? por",
                 r"provocad[oa]s? por", r"provoco\w*", r"como resultado de", r"por efecto de", r"atribuible\w*", r"se debe al?", r"obedece al?",
                 r"llevo a", r"permitio", r"genero que", r"a raiz del?", r"consecuencia del?",
                 r"caus(o|an|aron|a que)", r"provoca(n|ria)?", r"origin(a|an|o|aron)", r"explica(n)? (la|el|las|los|parte|gran parte)",
                 r"oblig(o|a|an|aron|aba) a", r"(hizo|hace|hacen|hicieron) que", r"empujo", r"arrastro", r"desencaden\w+",
                 r"(fruto|producto|resultado) del?", r"responde(n)? (a (la|una) |al )(mayor |menor )?(crecimiento|alza|aumento|caida|baja|deterioro|expansion|salto|estrategia|politica|cambio|rebaja|recorte|subida|reduccion|descenso)", r"(vino|vinieron) (sobre todo |principalmente )?de(l)?", r"detras de(l)?(?= .{0,40}(esta|estan|hay))",
                 r"(esta|estan) detras de(l)?", r"por culpa de(l)?", r"merced al?", r"(dio|da) lugar a", r"se deriva de(l)?",
                 r"deriva(n)? de(l)?", r"trajo consigo", r"repercuti\w+",
                 r"por (el|la|su|un|una) (mayor )?(crecimiento|alza|aumento|caida|baja|deterioro|expansion|salto)",
                 r"(el|la|lo|los|las) que (disparo|dispararon|elevo|elevaron|impulso|empujo|provoco|freno|hundio)")
# una hipótesis no puede afirmar certeza («sin duda posible» sigue siendo una afirmación)
_CERTAINTY = _words(r"sin duda(s| alguna)?", r"sin lugar a dudas?", r"no cabe duda", r"indudablemente", r"evidentemente",
                    r"claramente", r"con (toda )?certeza", r"con seguridad", r"es seguro que", r"esta claro", r"es evidente",
                    r"inequivoc\w+", r"demuestra(n)?", r"confirma(n)?", r"definitivamente", r"obviamente")
# «qué» con tilde que abre una pregunta directa o indirecta («identificar qué productos explican…») pregunta por la causa; no
# la atribuye. Sin tilde, o con artículo en medio («qué parte de la caída provocó la demora»), sigue contando.
_OPEN_WHY = re.compile(r"((?:^\s*|[:¿]\s*|\b(?:identificar|determinar|averiguar|entender|saber|establecer|revisar|analizar|investigar|"
                       r"aclarar)\s+)qué(?:\s+es\s+lo\s+que)?\s+(?:(?!(?:de|la|el|los|las)\b)[\wáéíóúñ]+\s+){0,2}?)"
                       r"(?:explic|origin|provoc|caus)\w*", re.IGNORECASE)
_TREND = _words(r"tendencia", r"sostenid[oa]s?", r"ano tras ano", r"consistentemente", r"historic\w+", r"seguir[aá]\w*",
                r"continuar[aá]\w*", r"proyect\w+", r"se espera", r"estimamos", r"pronostic\w+", r"en adelante")
# decir lo que los datos no permiten saber no es afirmarlo
_LIMIT = re.compile(r"\b(?:no (?:es posible|se puede|se pueden|cabe|permite\w*) (?:\w+ ){0,2}?(?:establecer|hablar de|afirmar|medir|"
                    r"determinar|concluir|inferir|saber)|no (?:incluye|incluyen|contiene|contienen|recoge|recogen|trae|traen|hay) "
                    r"(?:datos?|informacion|cifras?) (?:sobre|de|del))\b[^.;:]*$")
_UP = _words(r"sube\w*", r"subio", r"subieron", r"crece\w*", r"crecio", r"crecieron", r"aumenta\w*", r"aumento", r"avanza\w*", r"avanzo", r"se incrementa",
             r"se incremento", r"al alza")
_DOWN = _words(r"baja\w*", r"cae\w*", r"cayo", r"cayeron", r"caida", r"disminu\w+", r"reduce\w*", r"reduj\w+", r"retrocede\w*", r"retrocedi\w+",
               r"se contrae", r"se contrajo", r"a la baja")
_BETTER = _words(r"mejora\w*", r"mejoro", r"favorable\w*", r"progres\w+")
_WORSE = _words(r"empeora\w*", r"empeoro", r"deterior\w+", r"desfavorable\w*", r"retroceso")
_LEADS = _words(r"lidera\w*", r"encabeza\w*", r"primer lugar", r"primera posicion", r"lider", r"la mayor del grupo")
# sin hecho citado solo se rechaza lo inequívoco: ante la duda la frase pasa y queda pendiente de revisión
_CLAIMS_LEAD = _words(r"lideramos", r"encabezamos", r"lidera", r"encabeza", r"somos (?:el |la )?lider(?:es)?",
                      r"(?:estamos en|ocupamos|tenemos) (?:el )?primer (?:lugar|puesto)")
_WE_LEAD = _words(r"lideramos", r"encabezamos", r"somos (?:el |la )?lider(?:es)?")
_DOUBT = _words(r"no", r"sin", r"ni", r"nunca", r"tampoco", r"evitar", r"frenar", r"contener", r"para", r"otr[oa]s?",
                r"demas", r"amb[oa]s", r"competidor\w*", r"quien(?:es)?")
_SUBJECT = re.compile(r"\A\w+(?:\s+(?:\d+|de|del|dias|o|mas|periodo|netas?|propi[oa]s?|total(?:es)?|operacional(?:es)?|"
                      r"operativ[oa]s?))*")
_RATIO_WORDS = _words(r"doble", r"triple", r"la mitad", r"un tercio", r"dos tercios", r"cuadruple")
_NUMBER_WORDS = _words(r"tres", r"cuatro", r"cinco", r"seis", r"siete", r"ocho", r"nueve", r"diez", r"once", r"doce")
_SIGNED_AFTER_VERB = re.compile(r"\b(crece\w*|sube\w*|baja\w*|cae\w*|aporta\w*|aumenta\w*|retrocede\w*|supera\w* por)\s+"
                                r"(en\s+)?\{[A-Za-z0-9_.]+\.(delta|pct|gap)\}", re.I)
_SERIES_TALK = _words(r"(tod[oa]s|cada uno de|cada|a lo largo de|durante) (los |las |el |la )?(trimestres?|mes(es)?|semestres?|periodos?|anos?|serie)",
                      r"(\d+|varios|los ultimos) (trimestres|meses|semestres|periodos|anos)", r"serie", r"salto", r"maximo\w*",
                      r"minimo\w*", r"consecutiv\w+", r"seguid[oa]s", r"racha", r"historic\w+")
# negar lo calculado es afirmar lo contrario
_WONDERING = re.compile(r"\b(?:averiguar|comprobar|determinar|verificar|saber|revisar|analizar|estudiar|investigar)\b"
                        r"[^.;:]{0,30}\b(?:si|cuanto|que parte)\b[^.;:]*$")
_DENIED = re.compile(r"(?i)\b(?:no es (?:cierto|verdad|así|asi) que|es falso que|no puede decirse que|nadie diría que)\s*"
                     r"\{([A-Za-z0-9_.]+)\}")
_HYPOTHESIS = _words(r"podri\w+", r"puede\w*", r"posible\w*", r"posiblemente", r"hipotesis", r"quiza\w*", r"habria que comprobar",
                     r"tal vez", r"acaso", r"cabe preguntarse")
_METRICS = {"roe": r"\broe\b", "roa": r"\broa\b", "rentabilidad": r"rentabilidad|\broe\b|\broa\b|utilidad|resultado",
            "eficiencia": r"eficiencia|costo.?ingreso|gasto", "morosidad": r"morosidad|\bmora\b|vencid|deteriorad",
            "solvencia": r"solvencia|capital|cet|patrimonio", "liquidez": r"liquidez|lcr|nsfr|disponible",
            "participacion de mercado": r"participacion de mercado|cuota", "cuota de mercado": r"participacion de mercado|cuota",
            "provisiones": r"provision|cobertura", "nps": r"\bnps\b|satisfac", "satisfaccion": r"satisfac|\bnps\b",
            "productividad": r"productividad", "margen": r"margen|\bnim\b"}
_COMPARATORS = _words(r"(?:la|a la|de la) industria", r"(?:el|al|del) (?:sector|mercado|promedio)", r"la media",
                      r"benchmark del sector")
_GOALS = _words(r"(?:la|a la|de la) meta", r"las metas", r"(?:el|al|del) (?:objetivo|presupuesto)", r"los objetivos",
                r"lo presupuestado")


# nivel frente a cambio: «las reservas suman {I15.delta_abs}» presenta un aumento como si fuera el saldo
_CHANGE_REF = re.compile(r"\.(delta|delta_abs|pct|pct_abs)\}$")
_LEVEL_REF = re.compile(r"\.(new|old|new_abs|old_abs)\}$")
_LEVEL_VERB = re.compile(r"\b(suma[n]?|sumaron|totaliza\w*|asciende\w* a|alcanza\w*|son de|es de|llega[n]? a|llego a|"
                         r"queda[n]? en|se situa\w* en|se ubica\w* en)\s+(?:(?:los|las|el|la|unos|unas)\s+)?$")
_CHANGE_NOUN = _words(r"alza", r"aumento", r"caida", r"cambio", r"incremento", r"variacion", r"avance", r"mejora", r"retroceso",
                      r"reduccion", r"diferencia", r"brecha", r"aporte")
_BARE_VERB = re.compile(r"\b(sube[n]?|subio|subieron|baja[n]?|bajaron|crece[n]?|crecio|cae[n]?|cayo|aumenta[n]?)\s+$")
_NEGATED_EXPLANATION = re.compile(r"\bno\s+(?:se\s+|es\s+)?(?:\w+\s+)?$")
# clases de frase que no presentan un hecho: se rechaza en ellas lo que los datos contradicen, no lo que no se puede comprobar
_NOT_ASSERTING = ("fact", "hypothesis", "recommendation", "research")


def confusions(value: str) -> list:
    """Frases que presentan un cambio como nivel, o un nivel como cambio. Se apoya en el tipo del hecho citado."""
    out = []
    for match in _REF.finditer(value):
        before = plain(_REF.sub(" \u25a1 ", value[:match.start()])).rstrip() + " "
        clause = re.split(r"[.;:]", before)[-1]
        if _CHANGE_REF.search(match[0]) and (verb := _LEVEL_VERB.search(clause)):
            if not _CHANGE_NOUN.search(clause[:verb.start()]):
                out.append(f"«{verb[1]} {match[0]}» presenta un cambio como si fuera el saldo o nivel")
        if _LEVEL_REF.search(match[0]) and (verb := _BARE_VERB.search(clause)):
            out.append(f"«{verb[1]} {match[0]}» presenta un nivel como si fuera el cambio (escriba «a» o cite el cambio)")
    return out


def resolve(text: str, facts: dict) -> str:
    def sub(match):
        if match[1] not in facts:
            return match[0]
        fact = facts[match[1]]
        value = fact["text"]
        before = text[:match.start()].rstrip()
        if fact.get("claim") and (not before or before.endswith(".")):     # una afirmación calculada abre frase
            value = value[:1].upper() + value[1:]
        return value
    return _REF.sub(sub, text)


def verified_claims(facts: dict) -> set:
    return {k for k, f in facts.items() if f.get("claim") and f.get("status") == "verified"}


class Checker:
    def __init__(self, facts: dict, indicators: list, entities: list, extra_literals: list, context: dict | None = None):
        self.context = context
        self.facts = facts
        self.indicators = indicators
        self.vocabulary = plain(" ".join(indicators))
        literals = [facts["old"]["text"], facts["new"]["text"], *indicators, *entities, *[x for x in extra_literals if x]]
        self.literals = sorted({plain(x) for x in literals if x}, key=len, reverse=True)
        self.findings = []
        self.series = any(str(f.get("operation") or "").startswith("serie:") for f in facts.values())

    def _backed(self, word: str, cited: list) -> bool:
        """Tendencia: solo citando una prueba o una racha calculada. Proyección: solo citando una proyección o un
        escenario. «Seguirá», «continuará» o «se espera» nunca se presentan como hecho."""
        used = {self.facts[r].get("operation") for r in cited if self.facts[r].get("status") == "verified"}
        if re.match(r"(proyect|pronostic|estimamos)", word):
            return bool(used & {"proyección", "escenario"})
        if re.match(r"(seguir|continuar|se espera|en adelante)", word):
            return False
        return bool(used & {"serie:trend", "serie:streak", "serie:cagr", "serie:anomaly"})

    def note(self, code, where, message, severity="ERROR"):
        self.findings.append({"code": code, "severity": severity, "where": where, "message": f"{where}: {message}"})

    def text(self, where: str, value, field: str, kind: str | None = None, required: bool = True) -> list:
        """Comprueba un texto del plan. Devuelve los hechos citados."""
        if not isinstance(value, str) or not value.strip():
            if required:
                self.note("PLAN-TEXT", where, "falta el texto")
            return []
        cited = _REF.findall(value)
        unknown = [r for r in cited if r not in self.facts]
        if unknown:
            self.note("FACT-UNKNOWN", where, f"hechos inexistentes: {', '.join(sorted(set(unknown)))}")
            return []
        limit = LIMITS[field]
        if field == "statement" and claims.only_claims(value, verified_claims(self.facts)):
            limit = CALCULATED              # la longitud de una frase calculada es cosa del motor, no del redactor
        if len(resolve(value, self.facts)) > limit:
            hint = ("; no sustituya la afirmación calculada por texto propio: déjela sola en su frase"
                    if set(cited) & verified_claims(self.facts) else "")
            self.note("TEXT-LONG", where, f"más de {limit} caracteres ({len(resolve(value, self.facts))}){hint}")
        bare = plain(_REF.sub(" \u25a1 ", value))
        for literal in self.literals:
            bare = bare.replace(literal, " ")
        if re.search(r"\d", bare):
            self.note("NUM-LITERAL", where, "hay una cifra escrita a mano: cítela como {hecho}")
        if "{" in bare or "}" in bare:
            self.note("PLAN-TEXT", where, "llaves sin cerrar o mal formadas")
        if _RATIO_WORDS.search(bare):
            self.note("NUM-WORDS", where, "una proporción en palabras es una cifra sin comprobar: use hechos")
        if _NUMBER_WORDS.search(bare):
            self.note("NUM-WORDS", where, "hay un número en letras: compruebe que sea correcto o cite un hecho", "WARNING")
        for message in confusions(value):
            self.note("LEVEL-CHANGE", where, message)
        asked = plain(_REF.sub(" \u25a1 ", _OPEN_WHY.sub("\\1\u25a1", unicodedata.normalize("NFC", value))))
        for literal in self.literals:
            asked = asked.replace(literal, " ")
        found = next((m for m in _CAUSAL.finditer(asked)            # cada aparición: una eximida no tapa la siguiente
                      if not _NEGATED_EXPLANATION.search(asked[:m.start()]) and not _WONDERING.search(asked[:m.start()])), None)
        if kind != "hypothesis" and found:
            self.note("CAUSAL", where, f"«{found[0]}» atribuye una causa que los datos no muestran (solo como hipótesis)")
        if kind not in ("hypothesis", "research") and (found := _TREND.search(bare)) and not self._backed(found[0], cited) \
                and not _LIMIT.search(bare[:found.start()]):
            reason = ("sin citar en la misma frase la afirmación calculada que lo respalda" if self.series
                      else "con solo dos períodos")
            self.note("TREND", where, f"«{found[0]}» habla de tendencia o futuro {reason}")
        if self.context and kind not in ("hypothesis", "research", "recommendation") and field != "question":
            prose = _REF.sub(lambda m: "\u25a1" if self.facts[m[1]].get("claim") else m[0], value)  # ya calculadas
            for sentence in re.split(r"(?<=[.;:])\s+", resolve(prose, self.facts)):
                for code, severity, message in claims_check.check(sentence, self.context):
                    self.note(code, where, message, severity)
        if kind == "hypothesis" and not _HYPOTHESIS.search(bare):
            self.note("HYPOTHESIS-WORDING", where, "una hipótesis debe redactarse como posibilidad («podría», «puede»)")
        if kind == "hypothesis" and any(not _NEGATED_EXPLANATION.search(bare[:m.start()]) for m in _CERTAINTY.finditer(bare)):
            self.note("HYPOTHESIS-CERTAINTY", where, "una hipótesis no puede afirmar certeza («sin duda», «demuestra», "
                      "«confirma»…): quítela o demuéstrelo con una afirmación calculada")
        if kind not in ("research", "recommendation", "hypothesis"):
            if _COMPARATORS.search(bare) and not re.search(r"industria|sector|mercado|promedio", self.vocabulary):
                self.note("COMPARATOR", where, "compara con la industria, el mercado o un promedio que no está en los datos")
            if _GOALS.search(bare) and not re.search(r"\bmeta\b|objetivo|presupuesto", self.vocabulary):
                self.note("GOAL", where, "menciona una meta u objetivo que no está en los datos")
        if kind != "research":
            for word, needs in _METRICS.items():
                named = re.search(rf"\b{word}\b", bare)
                if named and not re.search(needs, self.vocabulary) and not _LIMIT.search(bare[:named.start()]):
                    self.note("METRIC-ABSENT", where, f"menciona «{word}», que no está en los datos")
        if _SIGNED_AFTER_VERB.search(value):
            self.note("SIGN-IN-PROSE", where, "tras ese verbo sobra el signo: use el hecho terminado en `_abs`", "WARNING")
        self._direction(where, value, kind)
        if field != "question" and kind not in ("hypothesis", "research", "recommendation"):
            self._named(where, value)
        if field in ("title", "topic", "question", "label", "exhibit"):
            self.asserted(where, value, [], factual=False)
        return cited

    def support(self, references) -> set:
        """{(entidad, indicador)} que cubren las afirmaciones y hechos dados, por los datos de que salen."""
        by_id = (self.context or {}).get("by_id") or {}
        return {by_id[d] for r in references if r in self.facts for d in self.facts[r]["data"] if d in by_id}

    def asserted(self, where, value, references, factual, shown=(), declared_only=False) -> None:
        """Lo que la prosa afirma sobre los datos: contradicho siempre es error; sin respaldo, en las clases que presentan
        hechos. `shown`: indicadores que la propia página muestra."""
        if not self.context or not isinstance(value, str) or not value.strip():
            return
        if claims.only_claims(value, verified_claims(self.facts)) or any(r not in self.facts for r in _REF.findall(value)):
            return
        for m in _DENIED.finditer(value):
            if m[1] in verified_claims(self.facts):
                self.note("CONTRADICTS", where, f"niega la afirmación calculada {m[1]}, que los datos sostienen")
        prose = _REF.sub(lambda m: assertions.CLAIM_MARK if self.facts[m[1]].get("claim") else m[0], value)
        cited = [r for r in _REF.findall(value)]
        cover = self.support(list(references) + cited)
        if not (declared_only and cover):     # una frase que declara en qué se apoya responde con eso, no con la página
            seen, queue = set(), list(shown)
            while queue:                      # mostrar la composición de un total es mostrar sus partes
                name = queue.pop()
                if name not in seen:
                    seen.add(name)
                    queue += list((self.context.get("totals") or {}).get(name, {}))
            cover |= {(e, n) for n in seen for e in self.context["table"].get(n, {})}
        series = {(e, n) for e, n in cover} if self.series else set()
        for code, message in assertions.check(resolve(prose, self.facts), self.context, cover, factual):
            if series and code in ("CONTRADICTS", "UNSUPPORTED") and _SERIES_TALK.search(plain(value)):
                continue          # con series, «en todos los trimestres» lo comprueban las afirmaciones estadísticas
            self.note(code, where, message)

    def _named(self, where, value):
        """Dirección y liderazgo de una frase que nombra un indicador sin citar su cambio. Solo las formas directas (verbo
        pegado al indicador, liderazgo afirmado sobre la entidad propia): una paráfrasis pasa, y por eso la prosa libre
        nunca se da por verificada."""
        if not self.context:
            return
        changes, totals = self.context["changes"], self.context["totals"]
        others = [plain(e) for e in self.context["others"]]
        for sentence in re.split(r"(?<=[.;:])\s+", value):
            cited = [self.facts[r] for r in _REF.findall(sentence) if r in self.facts]
            spoken = plain(resolve(sentence, self.facts))       # los nombres citados también cuentan
            bare = plain(_REF.sub(" \u25a1 ", sentence)).strip()
            bare = re.sub(r"\b(mas|menos|tan) baj([oa]s?)\b", lambda m: m[1] + " \u25a1", bare)       # «la mora más baja» no baja
            if (_DOUBT.search(bare) or any(e in spoken for e in others) or plain(self.facts["old"]["text"]) in spoken):
                continue
            found = claims_check.mentions(bare, list(changes), totals)
            named = {n for _at, n in found}
            name = next(iter(named)) if len(named) == 1 else None
            signed = any(f["sign"] is not None for f in cited) or any(f.get("claim") for f in cited)
            if name and not signed:
                at, delta = found[0][0], changes[name][0]
                for pattern, against, message in ((_UP, delta < 0, "sube, pero «{}» baja"),
                                                  (_DOWN, delta > 0, "baja, pero «{}» sube")):
                    verb = f"(?:{pattern.pattern})"
                    after = _SUBJECT.sub("\u25c6", bare[at:], count=1)
                    if against and (re.match(f"\u25c6\\s+(?:se\\s+)?{verb}", after)
                                    or re.search(f"{verb}\\s+(?:el|la|los|las|nuestr[oa]s?)\\s+$", bare[:at])):
                        self.note("DIRECTION", where, f"dice que {message.format(name)} en los datos")
            if any("posición" in f["label"] for f in cited):
                continue
            ranks = self.context.get("ranks") or {}
            if name in ranks and ranks[name] > 1 and _CLAIMS_LEAD.search(bare):
                self.note("LEADER", where, f"afirma liderazgo en «{name}» y la posición es la {ranks[name]}.ª")
            elif not named and ranks and min(ranks.values()) > 1 and _WE_LEAD.search(bare):
                self.note("LEADER", where, "afirma liderazgo y la entidad propia no encabeza ningún indicador")

    def _direction(self, where, value, kind):
        """Frase a frase: dirección, juicio y liderazgo coherentes con los hechos que cita."""
        whole = [self.facts[r] for r in _REF.findall(value) if r in self.facts]
        for sentence in re.split(r"(?<=[.;:])\s+", value):
            cited = [self.facts[r] for r in _REF.findall(sentence) if r in self.facts]
            bare = plain(_REF.sub(" \u25a1 ", sentence))
            moved = [f for f in cited if f["sign"] is not None and not f["label"].startswith("diferencia")]
            signs = {f["sign"] for f in moved if f["sign"] != 0}
            if len(signs) == 1:
                sign = signs.pop()
                if _UP.search(bare) and not _DOWN.search(bare) and sign < 0:
                    self.note("DIRECTION", where, "dice que sube, pero el hecho citado baja")
                if _DOWN.search(bare) and not _UP.search(bare) and sign > 0:
                    self.note("DIRECTION", where, "dice que baja, pero el hecho citado sube")
            better, worse = bool(_BETTER.search(bare)), bool(_WORSE.search(bare))
            if (better or worse) and kind not in ("recommendation", "research", "hypothesis"):
                judged = [f for f in moved if f.get("polarity") is not None]
                if moved and not judged:
                    self.note("POLARITY", where, "califica un cambio sin que los datos declaren qué es mejor")
                verdicts = {"mejora" if (f["sign"] > 0) == (f["polarity"] == "higher") else "retroceso"
                            for f in judged if f["sign"] != 0}
                if len(verdicts) == 1 and (better != worse) and ("mejora" if better else "retroceso") not in verdicts:
                    self.note("VERDICT", where, "el juicio contradice la regla declarada para ese indicador")
            if _LEADS.search(bare) and not re.search(r"\bno (lidera|encabeza)", bare):
                ranks = [f for f in cited if "posición" in f["label"]] or [f for f in whole if "posición" in f["label"]]
                if ranks and not any(f.get("judged", True) for f in ranks):
                    self.note("LEADER-UNJUDGED", where, "habla de liderazgo donde los datos no declaran qué es mejor")
                if ranks and all(f["value"] != 1 for f in ranks):
                    self.note("LEADER", where, "afirma liderazgo y la posición citada no es la primera")

    def premises(self, where, references, text) -> list:
        """Afirmaciones verificadas en que se apoya una interpretación. Las calculadas no lo necesitan: son su propia base."""
        verified = verified_claims(self.facts)
        if references is None:
            references = []
        if not isinstance(references, list) or any(r not in verified for r in references):
            self.note("BASIS-UNKNOWN", where, "`basis` debe listar identificadores de afirmaciones verificadas (A1, A2…)")
            return []
        return references

    def interpretive(self, where, text, references) -> None:
        """Todo texto libre con contenido declara de qué afirmaciones calculadas parte."""
        verified = verified_claims(self.facts)
        if not text or claims.only_claims(text, verified):
            return
        if not set(references) | (set(_REF.findall(text)) & verified):
            self.note("BASIS-MISSING", where, "interpretación sin premisas: añada en `basis` las afirmaciones calculadas "
                      "en que se apoya, o escríbala solo con afirmaciones ({A1})")

    def coverage(self, items, pages: int) -> list:
        """Qué se preguntó y hasta dónde se contesta. Es juicio del redactor: va a la hoja de revisión, nunca verificado."""
        if items is None:
            return []
        if not isinstance(items, list):
            self.note("PLAN-COVERAGE", "cobertura", "`coverage` debe ser una lista")
            return []
        out = []
        for n, item in enumerate(items, 1):
            where = f"cobertura, pregunta {n}"
            numbers = item.get("pages") or [] if isinstance(item, dict) else None
            if (numbers is None or not str(item.get("question") or "").strip() or item.get("status") not in COVERAGE
                    or not isinstance(numbers, list) or any(type(p) is not int or not 1 <= p <= pages for p in numbers)):
                self.note("PLAN-COVERAGE", where, f"necesita `question`, `status` ({', '.join(COVERAGE)}) y `pages` "
                          "con números de página de contenido")
                continue
            why = str(item.get("why") or "").strip()
            if item["status"] != "unanswerable" and not numbers:
                self.note("PLAN-COVERAGE", where, "indique en `pages` dónde se contesta")
            if item["status"] != "answered" and not why:
                self.note("PLAN-COVERAGE", where, "explique en `why` qué falta para contestarla")
            out.append({"question": str(item["question"]).strip()[:400], "status": item["status"], "pages": numbers,
                        "why": why[:400]})
        return out

    def statement(self, where, item, shown=()) -> dict | None:
        if not isinstance(item, dict) or item.get("kind") not in KINDS:
            self.note("PLAN-STATEMENT", where, f"cada frase necesita `kind` ({', '.join(KINDS)}) y `text`")
            return None
        cited = self.text(where, item.get("text"), "statement", item["kind"])
        basis = self.premises(where, item.get("basis"), item.get("text"))
        evidence = item.get("evidence") or []
        if not isinstance(evidence, list) or any(e not in self.facts for e in evidence):
            self.note("EVIDENCE-UNKNOWN", where, "`evidence` debe listar identificadores de hechos existentes")
            return None
        if item["kind"] == "fact" and not claims.only_claims(item.get("text"), verified_claims(self.facts)):
            self.note("PLAN-FACT", where, "una frase `fact` solo puede contener afirmaciones calculadas ({A1}, {A2}) y "
                      "conectores; si añade lectura propia, use `reading`")
        support = list(dict.fromkeys(basis + list(evidence) + cited))
        if not any(self.facts[s]["data"] or self.facts[s]["derivations"] for s in support):
            self.note("EVIDENCE-MISSING", where, "sin evidencia: toda interpretación, hipótesis o recomendación se apoya en hechos")
        premises = [s for s in support if s in verified_claims(self.facts)]
        if item["kind"] != "fact":
            self.interpretive(where, item.get("text"), premises)
            self.asserted(where, item.get("text"), support, item["kind"] not in _NOT_ASSERTING, shown, declared_only=True)
        return {"kind": item["kind"], "text": item.get("text") or "", "support": support, "basis": premises}


def check(plan: dict, facts: dict, indicators: dict, entities: list, extra_literals: list,
          context: dict | None = None) -> tuple:
    """(plan normalizado o None, hallazgos). `indicators`: {I01: nombre}; `context`: ver `facts.magnitudes`."""
    checker = Checker(facts, list(indicators.values()), entities, extra_literals, context)
    note = checker.note
    if not isinstance(plan, dict) or plan.get("version") != PLAN_VERSION:
        note("PLAN-VERSION", "plan", f"`version` debe ser «{PLAN_VERSION}»: desde ella los titulares y las lecturas declaran "
             "en `basis` las afirmaciones calculadas en que se apoyan")
        return None, checker.findings
    unknown = set(plan) - {"version", "title", "summary", "pages", "claims", "cover", "back", "index", "transcription_confirmed",
                           "art_direction", "coverage", "chart_style", "_notas", "_preguntas_del_usuario",
                           "_preguntas_para_la_persona"}
    if unknown:
        note("PLAN-KEY", "plan", f"claves no reconocidas: {', '.join(sorted(unknown))}")
    out = {"title": plan.get("title"), "cover": plan.get("cover") or {}, "back": plan.get("back") or {},
           "transcription_confirmed": plan.get("transcription_confirmed") is True, "summary": None, "pages": []}
    out["index"] = plan.get("index") or {}                  # solo para fijar o quitar la foto del índice
    if not isinstance(out["index"], dict) or set(out["index"]) - {"photo"}:
        note("PLAN-KEY", "index", "`index` admite `photo` (identificador, o false para no usar ninguna)")
        out["index"] = {}
    directed = plan.get("art_direction")
    if directed is not None:
        wrong = art_direction.check_spec(directed)
        if wrong:
            note("PLAN-ART", "dirección artística", wrong)
            directed = None
    out["art_direction"] = directed
    out["chart_style"] = plan.get("chart_style")
    if out["chart_style"] not in (None, *CHART_STYLES):
        note("PLAN-KEY", "chart_style", f"`chart_style` debe ser uno de: {', '.join(CHART_STYLES)}")
        out["chart_style"] = None

    def artistic(photo, where):
        """Claves de dirección artística de un hueco de foto; solo cuentan si el plan trae `art_direction`."""
        if directed is None:
            return {}
        extra = {}
        if photo.get("function") is not None:
            if photo["function"] in art_direction.FUNCTIONS:
                extra["function"] = photo["function"]
            else:
                note("PLAN-PHOTO", where, f"`photo.function` debe ser una de: {', '.join(art_direction.FUNCTIONS)}")
        for key in ("subjects", "concepts"):
            value = photo.get(key) or []
            if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
                note("PLAN-PHOTO", where, f"`photo.{key}` debe ser una lista de palabras")
                value = []
            extra[key] = value
        return extra

    def named(photo):
        """`id` es obligatorio salvo que la dirección artística pueda elegir."""
        return isinstance(photo.get("id"), str) or (directed is not None and photo.get("id") is None)
    if out["title"] is not None:
        checker.text("título", out["title"], "title")
    summary = plan.get("summary")
    if summary is not None:
        cited = checker.text("resumen", summary.get("headline"), "headline")
        basis = checker.premises("resumen", summary.get("basis"), summary.get("headline"))
        checker.interpretive("resumen, titular", summary.get("headline"), basis)
        quoted = [f if isinstance(f, str) else f.get("fact") for f in summary.get("figures") or []
                  if isinstance(f, (str, dict))]
        indicated = [facts[r]["indicator"] for r in quoted if r in facts and facts[r].get("indicator")]
        checker.asserted("resumen, titular", summary.get("headline"), basis + quoted, True, indicated)
        statements = [s for n, item in enumerate(summary.get("statements") or [], 1)
                      if (s := checker.statement(f"resumen, frase {n}", item, indicated))]
        if not statements:
            note("PLAN-SUMMARY", "resumen", "el resumen ejecutivo necesita al menos una frase")
        figures = []
        for item in (summary.get("figures") or [])[:MAX_SUMMARY_FIGURES]:
            item = {"fact": item} if isinstance(item, str) else item
            if not isinstance(item, dict) or item.get("fact") not in facts or facts[item["fact"]].get("claim"):
                note("FACT-UNKNOWN", "resumen", f"cifra protagonista inexistente: {item}")
                continue
            checker.text("resumen, rótulo", item.get("label"), "label", required=False)
            context = item.get("context") or []
            if any(c not in facts for c in context) or len(context) > 3:
                note("FACT-UNKNOWN", "resumen", "`context` debe listar como mucho tres hechos existentes")
                context = []
            figures.append({"fact": item["fact"], "label": item.get("label") or facts[item["fact"]]["label"],
                            "context": list(context)})
        if len(summary.get("figures") or []) > MAX_SUMMARY_FIGURES:
            note("PLAN-FIGURES", "resumen", f"como mucho {MAX_SUMMARY_FIGURES} cifras protagonistas")
        layout = summary.get("layout", "with_index")
        if layout not in ("with_index", "own_page"):
            note("PLAN-SUMMARY", "resumen", "`layout` debe ser with_index u own_page")
        photo = summary.get("photo")
        if photo is not None and (not isinstance(photo, dict) or not named(photo)
                                  or not str(photo.get("why") or "").strip() or layout != "own_page"):
            note("PLAN-PHOTO", "resumen", "`summary.photo` necesita `id` y `why`, y el resumen en página propia")
            photo = None
        out["summary"] = {"headline": summary.get("headline") or "", "statements": statements[:MAX_STATEMENTS], "basis": basis,
                          "cited": cited + [f["fact"] for f in figures], "figures": figures, "layout": layout,
                          "photo": {"id": photo.get("id"), "why": str(photo["why"]), **artistic(photo, "resumen")}
                          if photo else None}
    for side, styles in (("cover", COVERS), ("back", BACKS)):
        spec = out[side]
        keys = {"style", "photo", "kicker"} if side == "cover" else {"style", "photo"}
        if not isinstance(spec, dict) or set(spec) - keys or spec.get("style", styles[0]) not in styles:
            note("PLAN-KEY", side, f"`{side}` admite {', '.join(f'`{k}`' for k in sorted(keys))}; `style`: {', '.join(styles)}")
            out[side] = {}
        elif spec.get("kicker") is not None:
            checker.text("rótulo de portada", spec["kicker"], "topic")
    pages = plan.get("pages")
    if not isinstance(pages, list) or not pages or len(pages) > MAX_PAGES:
        note("PLAN-PAGES", "plan", f"`pages` debe tener entre 1 y {MAX_PAGES} páginas")
        return None, checker.findings
    names = indicators
    for number, raw in enumerate(pages, 1):
        where = f"página de contenido {number}"
        if not isinstance(raw, dict):
            note("PLAN-PAGE", where, "no es un objeto")
            continue
        extra = set(raw) - {"role", "topic", "question", "headline", "lead", "composition", "figures", "exhibits", "statements",
                            "photo", "note", "why", "_sugerencia", "alternatives", "scale", "basis"}
        if extra:
            note("PLAN-KEY", where, f"claves no reconocidas: {', '.join(sorted(extra))}")
        role, composition = raw.get("role", "analysis"), raw.get("composition", "split")
        if role not in ROLES:
            note("PLAN-ROLE", where, f"`role` debe ser uno de: {', '.join(ROLES)}")
        if composition not in (*COMPOSITIONS, "auto"):
            note("PLAN-COMPOSITION", where, f"`composition` debe ser auto o una de: {', '.join(COMPOSITIONS)}")
            composition = "split"
        alternatives = raw.get("alternatives") or []
        if not isinstance(alternatives, list) or any(a not in COMPOSITIONS for a in alternatives):
            note("PLAN-COMPOSITION", where, f"`alternatives` debe listar composiciones: {', '.join(COMPOSITIONS)}")
            alternatives = []
        if raw.get("scale") not in (None, *SCALES):
            note("PLAN-COMPOSITION", where, f"`scale` debe ser una de: {', '.join(SCALES)}")
        page = {"role": role, "composition": composition, "topic": raw.get("topic") or "", "question": raw.get("question") or "",
                "headline": raw.get("headline") or "", "lead": raw.get("lead") or "", "note": raw.get("note") or "",
                "figures": [], "exhibits": [], "statements": [], "photo": None, "alternatives": list(alternatives),
                "scale": raw.get("scale") if raw.get("scale") in SCALES else None}
        if page["question"] and not (str(page["question"]).strip().startswith("¿") and str(page["question"]).strip().endswith("?")):
            note("PLAN-QUESTION", where, "`question` debe ser una pregunta («¿…?»); las afirmaciones van en el titular o en frases")
        cited = checker.text(f"{where}, pregunta", page["question"], "question")
        cited += checker.text(f"{where}, titular", page["headline"], "headline")
        cited += checker.text(f"{where}, entradilla", page["lead"], "lead", required=False)
        cited += checker.text(f"{where}, nota", page["note"], "note", required=False)
        checker.text(f"{where}, tema", page["topic"], "topic", required=False)
        figures = raw.get("figures") or []
        if len(figures) > MAX_FIGURES:
            note("PLAN-FIGURES", where, f"como mucho {MAX_FIGURES} cifras protagonistas")
        for item in figures[:MAX_FIGURES]:
            item = {"fact": item} if isinstance(item, str) else item
            if not isinstance(item, dict) or item.get("fact") not in facts:
                note("FACT-UNKNOWN", where, f"cifra protagonista inexistente: {item}")
                continue
            context = item.get("context") or []
            if any(c not in facts for c in context) or len(context) > 3:
                note("FACT-UNKNOWN", where, "`context` debe listar como mucho tres hechos existentes")
                context = []
            label = item.get("label") or facts[item["fact"]]["label"]
            checker.text(f"{where}, rótulo", item.get("label"), "label", required=False)
            page["figures"].append({"fact": item["fact"], "label": label, "context": list(context)})
        exhibits = raw.get("exhibits") or []
        if len(exhibits) > MAX_EXHIBITS:
            note("PLAN-EXHIBITS", where, f"como mucho {MAX_EXHIBITS} exhibiciones")
        for item in exhibits[:MAX_EXHIBITS]:
            if not isinstance(item, dict) or item.get("chart") not in CHARTS:
                note("PLAN-CHART", where, f"`chart` debe ser uno de: {', '.join(CHARTS)}")
                continue
            wanted = item.get("indicators") or []
            if not isinstance(wanted, list) or any(w not in names for w in wanted):
                note("PLAN-INDICATOR", where, f"`indicators` debe listar identificadores existentes (I01…): {wanted}")
                continue
            total, highlight = item.get("total"), item.get("highlight")
            if total is not None and (total not in names or names[total] in [names[w] for w in wanted]
                                      or item["chart"] != "series"):
                note("PLAN-INDICATOR", where, "`total` es otro indicador (I01…) y solo vale en «series»: dibuja la proporción")
                continue
            if highlight is not None and (item["chart"] != "series" or not isinstance(highlight, list) or len(highlight) != 2
                                          or not all(isinstance(x, str) for x in highlight)):
                note("PLAN-CHART", where, "`highlight` son dos períodos de la serie y solo vale en «series»")
                continue
            checker.text(f"{where}, título de exhibición", item.get("title"), "exhibit", required=False)
            page["exhibits"].append({"chart": item["chart"], "indicators": [names[w] for w in wanted],
                                     "title": item.get("title") or "", "weight": min(3, max(1, int(item.get("weight") or 1))),
                                     **{k: item[k] for k in ("entities", "horizon", "highlight")
                                        if item.get(k) is not None},
                                     **({"total": names[item["total"]]} if item.get("total") is not None else {})})
        statements = raw.get("statements") or []
        if len(statements) > MAX_STATEMENTS:
            note("PLAN-STATEMENT", where, f"como mucho {MAX_STATEMENTS} frases")
        shown = [n for e in page["exhibits"] for n in e["indicators"]] + [
            facts[f["fact"]]["indicator"] for f in page["figures"] if facts[f["fact"]].get("indicator")]
        page["statements"] = [s for n, item in enumerate(statements[:MAX_STATEMENTS], 1)
                              if (s := checker.statement(f"{where}, frase {n}", item, shown))]
        photo = raw.get("photo")
        if photo is not None:
            if not isinstance(photo, dict) or not named(photo) or photo.get("placement") not in PLACEMENTS:
                note("PLAN-PHOTO", where, f"`photo` necesita `id` y `placement` ({', '.join(PLACEMENTS)})")
            else:
                if not str(photo.get("why") or "").strip():
                    note("PHOTO-WHY", where, "explique en `why` qué relaciona la foto con la conclusión")
                concepts = photo.get("concepts") or []
                if not isinstance(concepts, list) or any(not isinstance(c, str) for c in concepts):
                    note("PLAN-PHOTO", where, "`photo.concepts` debe ser una lista de palabras")
                    concepts = []
                page["photo"] = {"id": photo.get("id"), "placement": photo["placement"], "why": str(photo.get("why") or ""),
                                 "concepts": concepts, "optional": photo.get("optional") is True, **artistic(photo, where)}
        if role not in ("conclusions", "method") and not (page["figures"] or page["exhibits"]):
            note("PAGE-NO-EVIDENCE", where, "una página de análisis necesita una cifra o una exhibición")
        basis = checker.premises(where, raw.get("basis"), page["headline"])
        for field, label in (("headline", "titular"), ("lead", "entradilla"), ("note", "nota")):
            checker.interpretive(f"{where}, {label}", page[field], basis)
            checker.asserted(f"{where}, {label}", page[field], basis, True, shown)
        page["basis"] = basis
        page["cited"] = list(dict.fromkeys(cited + basis))
        out["pages"].append(page)
    seen = {}
    for number, page in enumerate(out["pages"], 1):
        key = plain(page["headline"])
        if key and key in seen:
            note("HEADLINE-REPEATED", f"página de contenido {number}", f"repite el titular de la página de contenido {seen[key]}")
        seen[key] = number
    out["coverage"] = checker.coverage(plan.get("coverage"), len(out["pages"]))
    errors = any(f["severity"] == "ERROR" for f in checker.findings)
    return (None if errors else out), checker.findings
