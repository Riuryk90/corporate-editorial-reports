#!/usr/bin/env python3
"""Lo que la prosa libre afirma sobre los datos, comprobado contra ellos (**[EXPERIMENTAL]**, CER-INTEGRIDAD).

El redactor escribe lecturas y titulares propios. Aquí se buscan en ellos las **afirmaciones factuales** (un cambio, una
comparación, un puesto, un extremo, un juicio) y se exige a cada una dos cosas:

1. que los datos no la contradigan (`CONTRADICTS`), sea cual sea la clase de frase;
2. en las clases que presentan hechos, que lo afirmado esté entre lo que sus premisas, cifras citadas o evidencias
   cubren (`UNSUPPORTED`): una evidencia sobre otra cosa no respalda nada.

Solo se miran verbos en indicativo, nombres de cambio, comparaciones y superlativos. Lo que se plantea como posibilidad,
objetivo o pregunta no es una afirmación. Es un reconocedor de formas del español, no un lector: una paráfrasis que no
reconozca pasa como interpretación pendiente de revisión. Que una frase pase nunca significa que sea cierta.
"""

from __future__ import annotations

import re

import claims_check
from txt_intake import plain

CLAIM_MARK = "◆"                       # una afirmación calculada ya está comprobada: no se vuelve a leer


_PRETERITS = (("bajó", "disminuyo"), ("aumentó", "aumentaron"), ("superó", "supera"), ("incrementó", "incrementaron"))
_FRAMING = re.compile(r"\b(?:como se puede (?:ver|observar|apreciar),?\s*|se puede (?:ver|afirmar|decir) que\s*|"
                      r"(?:conviene|cabe|hay que|es de) (?:destacar|senalar|subrayar|recordar|reconocer|decir) que\s*)")


def _rx(*patterns):
    return re.compile(r"\b(?:" + "|".join(patterns) + r")\b")


# ------------------------------------------------------------------------------------------------ cómo se nombran las cosas
# (frases que dice el redactor, raíces que identifican al indicador en los datos). Las largas van primero.
_SYNONYMS = (
    (r"riesgo (?:de (?:la )?(?:cartera|credito)|crediticio)", r"morosidad|\bmora\b|vencid|deteriorad|provision|riesgo"),
    (r"(?:gastos?|cargos?|costos?) (?:por|de|en) (?:riesgo|provisiones)", r"provision"),
    (r"cartera (?:vencida|morosa|deteriorada|atrasada)", r"morosidad|\bmora\b|vencid|deteriorad"),
    (r"calidad de (?:la |nuestra )?cartera|atrasos? en (?:los )?pagos(?: a noventa dias)?", r"morosidad|\bmora\b|vencid|deteriorad"),
    (r"(?:factura|importe) (?:por|de) riesgo(?: de credito)?|(?:importe )?apartado para (?:creditos )?(?:dudosos|morosos)",
     r"provision"),
    (r"morosidad|mora|impagos?|atrasos", r"morosidad|\bmora\b|vencid|deteriorad"),
    (r"creditos(?: colocados)?|colocaciones|prestamos|cartera", r"cartera|colocacion|credito|prestamo"),
    (r"provisiones|provisiona\w+", r"provision"),
    (r"depositos|captaciones", r"deposito|captacion"),
    (r"comisiones", r"comision"),
    (r"gastos|costos|costes", r"gasto|costo|coste"),
    (r"socios|afiliados|asociados", r"socio|afiliad|asociad"),
    (r"clientes", r"cliente"),
    (r"sucursales|oficinas|agencias", r"sucursal|oficina|agencia"),
    (r"ingresos|ventas|facturacion", r"ingreso|venta|facturacion"),
    (r"eficiencia", r"eficiencia|costo.?ingreso"),
    (r"solvencia|capital", r"solvencia|capital|cet|patrimonio"),
    (r"rentabilidad", r"rentabilidad|roe|roa|utilidad|resultado"),
)

# ------------------------------------------------------------------------------------------------ formas que afirman
_UP = (r"(?:ha(?:n)? permitido (?:subir|aumentar)|ganaron (?:peso|terreno)|sube|suben|subio|subieron|subia|subimos|crece|crecen|crecio|crecieron|crecia|crecimos|aumenta|aumentan|"
       r"aumentaron|avanza|avanzan|avanzo|avanzaron|avanzamos|repunta|repuntan|repunto|repuntaron|"
       r"v(?:e|en|io|ieron) (?:subir|crecer|aumentar)|logr\w+ (?:subir|aumentar|crecer)|hayan? (?:subido|crecido|aumentado)|"
       r"se (?:incrementa|incrementan|incremento|incrementaron|eleva|elevan|elevo|elevaron|dispara|disparan|disparo|"
       r"dispararon|expande|expandio|amplia|amplian|amplio|duplico|duplica)|"
       r"ha(?:n)? (?:subido|crecido|aumentado|avanzado)|gana(?:n|mos)? (?:peso|terreno)|gano (?:peso|terreno)|"
       r"(?:al|en) alza|en aumento|crecientes?)")
_DOWN = (r"(?:(?<!mora )(?<!tasa )baja(?= (?:el|la|los|las)\b)|(?<=¤ )baja(?= (?:en|y|\d)\b|[.,;:]|$)|"
         r"recorta|recortan|recorto|recortaron|se (?:ha |han )?(?:aligero|alivio|aligerado|aliviado)|se vio disminuid[oa]|"
         r"v(?:e|en|io|ieron) (?:reducirse|caer|bajar|disminuir)|logr\w+ (?:recortar|reducir|bajar)|"
         r"(?:ha(?:n)? permitido|permitio) (?:reducir|bajar|recortar)|hayan? (?:bajado|caido|disminuido)|bajan|bajaron|bajamos|cae|caen|cayo|cayeron|caia|caimos|"
         r"disminuye|disminuyen|disminuyo|disminuyeron|reduce|reducen|redujo|redujeron|retrocede|retroceden|retrocedio|"
         r"retrocedieron|retrocedimos|desciende|descienden|descendio|descendieron|cede|ceden|cedio|cedieron|"
         r"se (?:reduce|reducen|redujo|redujeron|contrae|contraen|contrajo|desploma|desplomo|recorta|recorto)|"
         r"ha(?:n)? (?:bajado|caido|disminuido|retrocedido|cedido)|pierde(?:n)? (?:peso|terreno)|perdio (?:peso|terreno)|"
         r"a la baja|en descenso|decrecientes?)")
_NOT_UP = (r"(?:se (?:contuvo|contuvieron|contiene|controlo|freno)|(?:esta|estan|quedo|quedaron|sigue|siguen) "
           r"(?:contenid|controlad)[oa]s?|bajo control)")
_SAME = (r"(?:se mantiene|se mantienen|se mantuvo|se mantuvieron|permanece|permanecen|sigue igual|siguen igual|"
         r"se estanca|se estanco|sin cambios?|estables?|no (?:se )?(?:mueve|mueven|movio|movieron|cambia|cambian|cambio de))")
_NOUN_UP = r"(?:alza|aumento|crecimiento|incremento|avance|expansion|repunte|subida|salto)"
_NOUN_DOWN = r"(?:ahorro|caida|descenso|reduccion|contraccion|merma|recorte|(?<=la )baja|(?<=una )baja)"
_BETTER = (r"(?:mejoras|buen(?:os)? (?:resultado|desempeno|comportamiento)s?|hayan? mejorado|favorablemente|a (?:nuestro )?favor|buena salud|mejora(?!r)|mejoran|mejoro|mejoraron|mejoramos|mejoria|se fortalece|se fortalecio|ha(?:n)? mejorado)")
_WORSE = (r"(?:mal(?:os)? (?:resultado|desempeno|comportamiento)s?|hayan? empeorado|desfavorablemente|en (?:nuestra )?contra|empeora|empeoran|empeoro|empeoraron|empeoramos|se deteriora|se deterioran|se deterioro|deterioro|"
          r"se debilita|se debilito|se resiente|retroceso|ha(?:n)? empeorado)")
_LEAD = (r"(?:referente|nadie nos gana|no tienen? (?:igual|rival)|sin rival|encabezaba(?:mos)?|lideraba(?:mos)?|lidera|lideran|lideramos|liderando|lider|lideres|liderazgo|encabeza|encabezan|encabezamos|encabezando|"
         r"a la cabeza|en cabeza|primer (?:lugar|puesto)|primera posicion|(?:somos|es|son|quedamos|queda) (?:el |la |los )?"
         r"primer[oa]s?|primer[oa]s? en|nadie (?:nos )?(?:supera|iguala))")
_ORDINAL_WORDS = {"segund": 2, "tercer": 3, "cuart": 4, "quint": 5, "sext": 6}
_ORDINAL = (r"(?:somos|es|son|queda|quedan|quedamos|sigue|siguen|seguimos|ocupa|ocupan|ocupamos|estamos|esta) "
            r"(?:en )?(?:el |la |los )?(?P<ord>segund|tercer|cuart|quint|sext)[oa]?s?|"
            r"(?P<ord2>segund|tercer|cuart|quint|sext)(?:o|a|os|as) en|de (?:(?:primer|segund|tercer|cuart|quint)[oa]? )?a "
            r"(?P<ord3>primer|segund|tercer|cuart)[oa]?")
_GOOD_ADJ = r"(?:san[oa]s?|solid[oa]s?|segur[oa]s?|rentables?|eficientes?|fuertes?|rapid[oa]s?|mejor(?:es)?)"
_BAD_ADJ = r"(?:debil(?:es)?|riesgos[oa]s?|lent[oa]s?|fragil(?:es)?|peor(?:es)?)"
_HIGH_ADJ = r"(?:grandes?|alt[oa]s?|elevad[oa]s?|mayor(?:es)?)"
_LOW_ADJ = r"(?:pequen[oa]s?|baj[oa]s?|reducid[oa]s?|menor(?:es)?)"
_ADJ = rf"(?:{_GOOD_ADJ}|{_BAD_ADJ}|{_HIGH_ADJ}|{_LOW_ADJ})"
_SUPER = (rf"(?:(?:el|la) (?:[\wñ¤§]+ )?(?:mas|menos) {_ADJ}(?= es (?:la nuestra|el nuestro))|(?<!con )(?<!de )(?<!a )(?<!que )(?:el|la|los|las) (?:[\wñ¤§]+ )?(?:mas|menos) {_ADJ}|"
          rf"(?:somos|es|son|tenemos|tiene) (?:el|la|los|las) (?:mejor(?:es)?|peor(?:es)?|mayor(?:es)?|menor(?:es)?)|"
          rf"(?:mejor|peor|mayor|menor)(?:es)? [\wñ¤§ ]{{0,30}}?(?:del grupo|de las cooperativas|de las entidades|de todas|de todos)|"
          rf"(?:mas|menos) [\wñ¤§ ]{{0,30}}?(?:que nadie|del grupo|de todas|de todos))")
_ONLY = r"(?:(?:el|la|los|las) unic[oa]s?|solo (?:nosotros|nuestra))"

_PREDICATES = (                        # (familia, patrón); ante solapamiento gana el primero
    ("only", _rx(_ONLY)),
    ("top", _rx(r"entre (?:los|las) primer[oa]s")),
    ("ordinal", re.compile(rf"\b(?:{_ORDINAL})\b")),
    ("lead", _rx(_LEAD)),
    ("super", re.compile(rf"\b(?:{_SUPER})\b")),
    ("same", _rx(_SAME)),
    ("not_up", _rx(_NOT_UP)),
    ("up", _rx(_UP)),
    ("down", _rx(_DOWN)),
    ("better", _rx(_BETTER)),
    ("worse", _rx(_WORSE)),
    ("noun_up", _rx(_NOUN_UP)),
    ("noun_down", _rx(_NOUN_DOWN)),
)
_MORE = re.compile(r"(?<!cada vez )(?<!ade)\b(mas|menos)\b")
_AGAINST_PAST = (r"(?:el (?:del? )?|la (?:del? )?)?(?:en {old}|(?:el |del )?(?:ano|ejercicio|periodo) (?:anterior|pasado|previo)|"
                 r"antes|hace un ano|{old})")
_PAST_SUBJECT = re.compile(r"^\W*(?:hace un ano|(?:el|en el) (?:ano|ejercicio|periodo) (?:pasado|anterior|previo)|en {old})\b")
_THAN_NOW = r"que (?:ahora|este(?: ano| ejercicio)?|hoy|en {new}|el actual|el de este)\b"
_ABOVE = re.compile(r"\bpor (encima|debajo) (?:del?|a) (?:nivel(?:es)? de )?(?:{old}|(?:el |del )?ano (?:anterior|pasado))")
_MODAL = _rx(r"podri\w*", r"puede\w*", r"podra\w*", r"quiza\w*", r"tal vez", r"acaso", r"habria\w*", r"seria\w*", r"haria",
             r"si(?! bien\b)", r"para que", r"sin que", r"hasta que", r"cuando", r"antes de", r"conviene", r"hay que",
             r"posiblemente", r"probablemente", r"es posible que", r"meta", r"objetivo de")
_NEGATION = re.compile(r"\b(?:no|sin|ni|tampoco|nunca|jamas)\s+(?:(?:se|nos|lo|la|le|les|ha|han|habia|volvio a|llega a|ocupamos|tenemos|estamos|somos|seguimos|quedamos|mantenemos|"
                       r"hay|existe|es|fue)\s+){0,2}(?:(?:un|una|el|la)\s+)?$|\bningun\w*\s+(?:[\wñ¤§]+\s+){0,3}$"
                       r"|\bno es (?:cierto|verdad) que (?:[\wñ¤§]+\s+){0,4}$"
                       r"|\b(?:perdimos|perdio|perdieron|dejamos de (?:ser|estar)|dejo de (?:ser|estar))\s+"
                       r"(?:[\wñ¤§]+\s+){0,4}$")
_ELSEWHERE = re.compile(r"(?:\b(?:quien(?:es)?|el|la|del|al|con el|con la|otro|otra)\s+(?:(?:banco|entidad|cooperativa|que)\s+){0,2})$")
_OTHER_LINES = _rx(r"(?:el resto de |las demas |los demas |las otras |los otros )(?:las |los )?(?:lineas|indicadores|partidas|rubros)")
_OTHERS = _rx(r"las otras", r"los otros", r"las demas", r"los demas", r"el resto", r"ningun[oa] otr[oa]", r"otras cooperativas",
              r"otras entidades", r"los competidores", r"sus pares", r"nuestros pares", r"las tres", r"las otras tres")
_SOMEONE = _rx(r"(?:el|la|un|una) (?:\w+ )?vecin[oa]", r"otr[oa] (?:banco|entidad|cooperativa|colegio|empresa|sede|hostal|centro)\w*",
              r"(?:el|la|un|una) competidor\w*", r"el lider", r"quien(?:es)? (?:lidera|encabeza)\w*")
_EXPENSE = re.compile(r"gasto|costo|coste|provision|cargo|perdida")
_CLIMB = re.compile(r"\s+(?:(?:de|en) )?(?:puestos?|posiciones|lugares)\b")
_WE = _rx(r"nuestr[oa]s?", r"nosotros", r"propi[oa]s?", r"\w+amos", r"somos", r"tenemos")
_NOBODY = _rx(r"ningun[oa]", r"nadie")
_EVERY = _rx(r"tod[oa]s (?:los |las )?(?:indicadores|lineas|metricas|frentes)",
             r"todo(?= (?:mejora|empeora|sube|baja|crece|cae|avanza|retrocede)\b)")
_EVERYONE = _rx(r"tod[oa]s (?:las |los )?(?:cooperativas|entidades|bancos|empresas|colegios|sedes|centros|competidores)")
_MOST = _rx(r"(?:la )?(?:mayor parte|mayoria) de (?:los )?(?:indicadores|metricas|lineas)")
_NONE_OF = _rx(r"(?:indicador|puesto) alguno", r"ningun (?:indicador|puesto|metrica)", r"ninguna (?:linea|metrica|posicion)", r"nada")


# ------------------------------------------------------------------------------------------------ lectura de una frase
def _entity_names(context: dict) -> dict:
    """{forma normalizada: entidad}: el nombre completo y su palabra distintiva («boldo»)."""
    names = [context["focus"], *context["others"]] if context.get("focus") else list(context.get("others") or [])
    words = {}
    for name in names:
        for word in plain(name).split():
            words.setdefault(word, set()).add(name)
    out = {plain(n): n for n in names}
    for word, owners in words.items():
        if len(owners) == 1 and len(word) > 2 and word not in ("banco", "cooperativa", "entidad", "del", "los", "las"):
            out.setdefault(word, next(iter(owners)))
    return out


def concepts(text: str, context: dict) -> list:
    """[(inicio, fin, {indicadores})] de lo que `text` (normalizado) nombra, por su nombre o por un sinónimo."""
    names = list(context["table"])
    found, taken = [], []

    def add(a, b, indicators):
        if indicators and not any(x < b and a < y for x, y in taken):
            taken.append((a, b))
            found.append((a, b, set(indicators)))

    for spoken, stem in (("comisiones", "comision"), ("intereses", "interes")):
        for m in re.finditer(rf"\bingresos (?:por|de) {spoken}\b", text):   # un solo concepto, no dos
            add(m.start(), m.end(), [n for n in names if re.search(stem, plain(n))])
    for name in sorted(names, key=len, reverse=True):          # el nombre completo, tal cual
        for m in re.finditer(rf"\b{re.escape(plain(name))}\b", text):
            add(m.start(), m.end(), [name])
    for spoken, stems in _SYNONYMS:
        for m in re.finditer(rf"\b(?:{spoken})\b", text):
            add(m.start(), m.end(), [n for n in names if re.search(stems, plain(n))])
    for at, name in claims_check.mentions(text, names, context["totals"]):      # formas abreviadas del nombre
        add(at, at + len(re.match(r"\w*", text[at:])[0]), [name])
    return sorted(found, key=lambda f: f[0])


class _Reading:
    """Una frase ya sustituida y normalizada, con sus entidades, indicadores y predicados."""

    def __init__(self, sentence: str, context: dict):
        self.context = context
        self.old, self.new = (plain(p) for p in context["periods"])
        for accented, unambiguous in _PRETERITS:                # «bajó» no es «bajo» ni «aumentó» es «aumento»
            sentence = re.sub(rf"\b{accented}\b", unambiguous, sentence, flags=re.IGNORECASE)
        text = _FRAMING.sub("", plain(sentence))
        self.entities = []
        for form, name in sorted(_entity_names(context).items(), key=lambda kv: -len(kv[0])):
            for m in re.finditer(rf"\b{re.escape(form)}\b", text):
                if not any(a < m.end() and m.start() < b for a, b, _n in self.entities):
                    self.entities.append((m.start(), m.end(), name))
        for a, b, _name in self.entities:                      # un nombre de entidad no es un verbo ni un indicador
            text = text[:a] + "§" * (b - a) + text[b:]
        self.entities.sort()
        self.text = text
        # «otro banco» no nombra a «Otros ingresos»
        self.concepts = concepts(_SOMEONE.sub(lambda m: "§" * len(m[0]), text), context)
        masked = text
        for a, b, _found in self.concepts:                     # «mora», «baja» o «alta» dentro de un nombre no predican
            masked = masked[:a] + "¤" * (b - a) + masked[b:]
        self.masked = masked


def _clauses(text: str) -> list:
    return [c for c in re.split(r"(?<=[.;:!?])\s+|,?\s+(?=(?:pero|aunque|mientras|sino|sin embargo)\b)", text) if c.strip()]


def _predicates(masked: str, old: str, new: str) -> list:
    """[(inicio, fin, familia, dato)] sin solapamientos, en orden de aparición."""
    found = []

    def add(a, b, family, extra=None):
        if not any(x < b and a < y for x, y, *_ in found):
            found.append((a, b, family, extra))

    past = _AGAINST_PAST.replace("{old}", re.escape(old))
    if re.search(_PAST_SUBJECT.pattern.replace("{old}", re.escape(old)), masked):
        than = _THAN_NOW.replace("{new}", re.escape(new))       # «antes era mayor que ahora»: ha bajado
        for m in re.finditer(rf"\b(mas (?:alt|grand|elevad)\w*|mayor|mas (?:baj|pequen)\w*|menor|menos|mas)\b[^.;:]{{0,40}}?"
                             rf"\b{than}", masked):
            add(m.start(), m.end(), "up" if re.match(r"menor|menos|mas (?:baj|pequen)", m[1]) else "down", "frente al pasado")
    for m in re.finditer(rf"\b(mas|menos)\b[^.;:]{{0,60}}?\bque {past}", masked):
        smaller = re.match(rf"\w+ {_LOW_ADJ}\b", m[0]) is not None
        add(m.start(), m.end(), "up" if (m[1] == "mas") != smaller else "down", "frente al pasado")
    for m in re.finditer(_ABOVE.pattern.replace("{old}", re.escape(old)), masked):
        add(m.start(), m.end(), "up" if m[1] == "encima" else "down", "frente al pasado")
    for m in re.finditer(r"\bdonde mas (?:se )?(dispar|subi|creci|aument|redu|caye|baj)\w*", masked):
        add(m.start(), m.end(), "top_up" if m[1] in ("dispar", "subi", "creci", "aument") else "top_down")
    for m in re.finditer(r"\bpor (encima|debajo) de (?:(?:la|el|las|los) de )?(?=§)", masked):
        add(m.start(), m.end(), "level", m[1] == "encima")
    for m in re.finditer(r"\bse (duplico|duplica|triplico|triplica)\w*", masked):
        add(m.start(), m.end(), "double", 2 if m[1].startswith("dup") else 3)
    for m in re.finditer(r"\b(crec|aument|subi|redu|baj)\w* mas que (?:la |el )?(?:de )?(?:cualquier|ningun)\w*(?: otr[oa])?", masked):
        add(m.start(), m.end(), "top_up" if m[1] in ("crec", "aument", "subi") else "top_down")
    for m in re.finditer(r"\b(?:perdimos|perdio|perdieron|cerramos|cerro|cerraron)(?= ¤)", masked):
        add(m.start(), m.end(), "down")
    for m in re.finditer(r"\b(?:sumamos|sumo|sumaron|abrimos|abrio|abrieron)(?= ¤)", masked):
        add(m.start(), m.end(), "up")
    for m in re.finditer(r"\bsin (?:aumentar|subir|incrementar|elevar)\b", masked):
        add(m.start(), m.end(), "not_up")
    for m in re.finditer(r"\b(?:supera|superan|superamos|aventaja|aventajan|aventajamos|rebasa|rebasamos)\b", masked):
        add(m.start(), m.end(), "beats")
    for family, pattern in _PREDICATES:
        for m in pattern.finditer(masked):
            add(m.start(), m.end(), family, m)
    for m in _MORE.finditer(masked):
        add(m.start(), m.end(), "more", m[1])
    return sorted(found)


# ------------------------------------------------------------------------------------------------ la verdad de cada forma
def _values(context, name) -> dict:
    """{entidad: (antes, ahora)}. Un gasto anotado en negativo se compara por su tamaño: «más provisiones» es más importe."""
    rows = context["table"][name]
    if _EXPENSE.search(plain(name)) and all(a <= 0 and b <= 0 for a, b in rows.values()):
        return {e: (abs(a), abs(b)) for e, (a, b) in rows.items()}
    return rows


def _move(context, name, entity):
    pair = _values(context, name).get(entity)
    return None if pair is None else pair[1] - pair[0]


def _rank(context, name, entity, side, polarity) -> int | None:
    rows = _values(context, name)
    if entity not in rows or len(rows) < 2:
        return None
    index = 0 if side == "old" else 1
    mine = rows[entity][index]
    return 1 + sum((r[index] < mine) if polarity == "lower" else (r[index] > mine) for r in rows.values())


def _holds(family, extra, name, entity, side, context, against=None):
    """True, False o None (los datos no permiten decidirlo)."""
    rows, polarity = _values(context, name), context["polarity"].get(name)
    if entity not in rows:
        return None
    delta = _move(context, name, entity)
    if family in ("top_up", "top_down"):
        moves = [_move(context, name, e) for e in rows]
        return delta == (max(moves) if family == "top_up" else min(moves))
    if family == "beats":
        index = 0 if side == "old" else 1
        others = [o for o in against or [] if o in rows and o != entity]
        sign = -1 if extra == "mejor" and polarity == "lower" else 1
        return all(sign * rows[entity][index] > sign * rows[o][index] for o in others) if others else None
    if family == "double":
        return rows[entity][0] != 0 and abs(rows[entity][1]) >= abs(rows[entity][0]) * extra * 19 / 20
    if family in ("up", "noun_up"):
        return delta > 0
    if family in ("down", "noun_down"):
        return delta < 0
    if family in ("climb", "fall"):
        if polarity is None or len(rows) < 2:
            return None
        before, after = (_rank(context, name, entity, s, polarity) for s in ("old", "new"))
        return after < before if family == "climb" else after > before
    if family == "top":
        if polarity is None or len(rows) < 2:
            return None
        return _rank(context, name, entity, side, polarity) <= (len(rows) + 1) // 2
    if family == "not_up":
        return delta <= 0
    if family == "same":
        flat = delta == 0 or abs(delta) * 50 <= abs(rows[entity][0])          # «estable»: menos de un 2 %
        return flat or (bool(extra) and len(rows) > 1 and _rank(context, name, entity, "old", polarity)
                              == _rank(context, name, entity, "new", polarity))
    if family in ("better", "worse"):
        if polarity is None:
            return None
        if delta == 0:
            return False
        return ((delta > 0) == (polarity == "higher")) == (family == "better")
    if family in ("lead", "ordinal"):
        if polarity is None and family == "lead":
            return None
        rank = _rank(context, name, entity, side, polarity or "higher")
        return None if rank is None else rank == (extra if family == "ordinal" else 1)
    if family == "super":
        kind = extra
        if len(rows) < 2 or (kind in ("good", "bad") and polarity is None):
            return None
        index = 0 if side == "old" else 1
        values = [r[index] for r in rows.values()]
        high = kind == "high" or (kind == "good" and polarity == "higher") or (kind == "bad" and polarity == "lower")
        return rows[entity][index] == (max(values) if high else min(values))
    if family in ("level", "level_none"):              # (mas|menos, frente a quién)
        more, others = extra, against or []
        index = 0 if side == "old" else 1
        compared = [rows[entity][index] > rows[o][index] if more else rows[entity][index] < rows[o][index]
                    for o in others if o in rows and o != entity]
        if not compared:
            return None
        return all(compared) if family == "level" else not any(compared)
    return None


def _super_kind(match_text: str) -> str:
    for kind, adjectives in (("good", _GOOD_ADJ), ("bad", _BAD_ADJ), ("high", _HIGH_ADJ), ("low", _LOW_ADJ)):
        if re.search(rf"\b{adjectives}\b", match_text):
            if re.search(rf"\bmenos {adjectives}\b", match_text):
                return {"good": "bad", "bad": "good", "high": "low", "low": "high"}[kind]
            return kind
    return "low" if "menos" in match_text else "high"


_SAYS = {"up": "que sube", "noun_up": "un alza", "down": "que baja", "noun_down": "una caída", "not_up": "que no sube",
         "same": "que no cambia", "better": "una mejora", "worse": "un deterioro", "lead": "liderazgo",
         "ordinal": "un puesto", "super": "un extremo", "top": "estar entre los primeros", "climb": "una subida de puestos",
         "fall": "una pérdida de puestos",
         "double": "que se multiplica", "top_up": "la mayor subida", "top_down": "la mayor bajada", "beats": "superar a otra entidad", "level": "una comparación", "level_none": "una comparación",
         "only": "exclusividad"}
_ORDINAL_VALUE = {**_ORDINAL_WORDS, "primer": 1}


_PACE = re.compile(r"\b(?:crec|aument|subi|sube|avanz)\w* (mas|menos)(?: (?:rapido|deprisa|aprisa|fuerte|despacio|lento))? "
                   r"que |\b(?:crec|aument|subi|sube|avanz)\w* (al mismo ritmo) que ")


def _pace(reading, focus, factual) -> list:
    """«Los ingresos crecieron más rápido que los gastos»: se compara la variación relativa de los dos."""
    context, out = reading.context, []
    for m in _PACE.finditer(reading.masked):
        first = [c for c in reading.concepts if c[1] <= m.start()]
        second = [c for c in reading.concepts if m.end() <= c[0] <= m.end() + 8]
        if not first or not second or _MODAL.search(reading.masked[max(0, m.start() - 60):m.start()]) \
                or _NEGATION.search(reading.masked[max(0, m.start() - 40):m.start()]):
            continue
        named = [n for a, _b, n in reading.entities if a < m.start()]
        entity = named[-1] if named else focus
        paces = []
        for found in (first[-1], second[0]):
            pair = _values(context, sorted(found[2])[0]).get(entity)
            if pair is None or pair[0] == 0:
                break
            paces.append((pair[1] - pair[0]) / abs(pair[0]))
        if len(paces) != 2:
            continue
        slow = re.search(r"despacio|lento", m[0]) is not None
        if m[2]:
            holds = abs(paces[0] - paces[1]) * 100 <= 1
        else:
            holds = paces[0] > paces[1] if (m[1] == "mas") != slow else paces[0] < paces[1]
        if not holds:
            out.append(("CONTRADICTS", f"«{m[0].strip()}» compara ritmos y la variación relativa dice otra cosa"))
    return out


# ------------------------------------------------------------------------------------------------ comprobación
def check(sentence: str, context: dict, support: set, factual: bool) -> list:
    """[(código, mensaje)] de una frase con las cifras ya sustituidas y las afirmaciones como `CLAIM_MARK`.

    `support`: {(entidad, indicador)} que cubren sus premisas, cifras citadas y evidencias. `factual`: la clase de texto
    presenta hechos (exige respaldo); si no (recomendación, hipótesis, pregunta, rótulo) solo se rechaza lo contradicho."""
    reading = _Reading(sentence, context)
    focus = context.get("focus")
    if not context.get("table"):
        return []
    out, previous = [], None
    out += _pace(reading, focus, factual)
    supported = {name for _entity, name in support if name in context["table"]}
    offset = 0
    for clause in _clauses(reading.text):
        start = reading.text.find(clause, offset)
        start = offset if start < 0 else start
        end = offset = start + len(clause)
        masked = reading.masked[start:end]
        question = "¿" in clause or "?" in clause
        inside = [(a - start, b - start, found) for a, b, found in reading.concepts if start <= a < end]
        owners = [(a - start, b - start, name) for a, b, name in reading.entities if start <= a < end]
        found = _predicates(masked, reading.old, reading.new)
        boundary = 0
        for n, (a, b, family, extra) in enumerate(found):
            lead_in = masked[boundary:a]
            following = found[n + 1][0] if n + 1 < len(found) else len(masked)
            boundary = b
            if _MODAL.search(masked[max(0, a - 60):a]) or re.search(r"\b(?:identificar|averiguar|determinar|saber|"
                                                                     r"comprobar|verificar|revisar) (?:si|que|cuant)", masked[:a]):
                continue
            if family == "super" and re.match(r"\s*(?:cambio|alza|aumento|caida|variacion|subida|baja|movimiento|crecimiento)\b",
                                              masked[b:]):
                continue                                   # el mayor cambio entre indicadores: lo comprueba `claims_check`
            if family in ("lead", "ordinal", "super") and _ELSEWHERE.search(masked[:a]) \
                    and not (re.match(r"primer|a la cabeza|en cabeza|liderazgo", clause[a:b]) and _HOLDS_PLACE.search(masked[:a])):
                continue                                   # «a quien encabeza», «con la mejor»: habla de otro
            negated = bool(_NEGATION.search(lead_in[-60:])) and family != "same"
            if family.startswith("noun_"):                  # «no repitió el alza», «evitó la caída»
                negated = bool(re.search(r"\b(?:no|sin|ni|tampoco|evit\w+|fren\w+)\b(?: [\w§¤]+){0,3} ?$", lead_in))
            segment = (boundary - (b - a) - len(lead_in), following)      # lo que rodea a este predicado y no a otro
            text = clause[a:b]
            side = "old" if re.search(rf"\ben {re.escape(reading.old)}\b|\bel (?:ano|ejercicio) (?:anterior|pasado|previo)\b|\bhace un ano\b", clause) \
                and not re.search(rf"\b(?:que|frente a|respecto (?:de|a)|desde|contra|de) (?:en )?(?:{re.escape(reading.old)}|"
                                  r"el ano)", clause) else "new"
            against, kind = None, extra
            noun = family.startswith("noun_")
            if text == "baja" and re.search(r"\b(?:una?|con) [¤ ]+$", masked[:a]):
                continue                                   # «una mora baja» es un adjetivo, no un movimiento
            if family == "same":                            # «se mantiene 2.º» habla del puesto; si no, de la cifra
                kind = re.search(r"puesto|posicion|lugar", clause) is not None
            if noun and _PURPOSE.search(masked[:a]):
                continue                                   # «priorizar el crecimiento» es un propósito, no un hecho

            # ---- de qué indicadores habla
            def concepts_between(lo, hi):
                return [c for c in inside if lo <= c[0] < hi and not _COMPARED_WITH.search(masked[:c[0]])]

            if family == "level":
                subjects = concepts_between(0, len(masked))
            elif family == "more":
                tail = concepts_between(b, min(following, b + 30))
                rest = masked[b:following]
                who = _OTHERS.search(rest) or re.search(r"\bque (?:la nuestra|el nuestro|nosotros|nadie|§)", rest)
                universal = _NOBODY.search(masked[:a]) is not None
                if re.search(r"\bque (?:el|la|los|las) ¤|\bque ¤", rest) and not universal:
                    continue                               # indicador contra indicador: lo comprueba `claims_check`
                if who or universal:
                    family, kind = "level", extra == "mas"
                    tail = tail or concepts_between(0, a)
                elif tail and not _DOUBT_MORE.search(masked[:a]) and tail[0][0] - b <= 3:
                    family, kind, tail = ("up" if extra == "mas" else "down"), "implícito", tail[:1]
                else:
                    continue
                subjects = tail
            elif family in ("up", "down", "noun_up", "noun_down") and _CLIMB.match(masked[b:]):
                better = family in ("up", "noun_up")
                family = "climb" if better else "fall"
                subjects = concepts_between(b, b + 45)[:1] or concepts_between(boundary - (b - a) - len(lead_in), a)[-1:]
            elif family in ("lead", "ordinal", "super", "top"):
                subjects = concepts_between(*segment) or concepts_between(0, len(masked))
                if family in ("lead", "top"):
                    pass
                elif family == "ordinal":
                    value = next((v for v in (extra.group("ord"), extra.group("ord2"), extra.group("ord3")) if v), None)
                    kind = _ORDINAL_VALUE[value]
                else:
                    kind = _super_kind(text)
            elif family == "beats":
                subjects = concepts_between(0, len(masked))
                after = [name for at, _end, name in owners if at >= b]
                before_names = [name for at, _end, name in owners if at < a]
                subject = before_names[-1] if before_names and not text.endswith("amos") else focus
                if re.search(r"\bnos\s*$", masked[:a]) or \
                        not after and re.search(r"^\s*a (?:la|el|los|las) (?:nuestr|propi)", masked[b:]):
                    after = [focus]
                against = [name for name in after if name != subject]
                if not against:
                    continue
                entities = [subject]
                if text.startswith("aventaj") or "calidad" in clause:
                    kind = "mejor"                                 # ventaja: según qué es mejor, no según la cifra
            elif family == "only":
                subjects = concepts_between(0, len(masked))
            else:
                if noun:
                    linked = [c for c in concepts_between(b, b + 30)[:1]        # «alza de las provisiones», no de lo que sigue
                              if re.fullmatch(r"\s*(?:(?:de|del|en)\s+)?(?:(?:la|el|las|los|nuestr[oa]s?|sus?)\s+)?",
                                              masked[b:c[0]])]
                    subjects = linked or concepts_between(max(0, a - 45), a)[-1:]
                else:
                    before = concepts_between(a, b) if extra == "frente al pasado" else []
                    before = before or concepts_between(boundary - (b - a) - len(lead_in), a)
                    subjects = before or concepts_between(b, min(following, b + 40)) or concepts_between(0, a)[-1:]
            names = set().union(*[s[2] for s in subjects]) if subjects else set()
            groups = [s[2] for s in subjects]
            inherited = False
            if not names and previous and not noun:
                names, groups, inherited = previous, [previous], True
            if names and not inherited:
                previous = names
            if family == "same" and not names:
                continue                                   # «el volumen no se mueve»: no se sabe qué cifra es
            around = masked[segment[0]:segment[1]]
            if _OTHER_LINES.search(around):
                continue                                   # «el resto de las líneas»: no se sabe cuáles
            if _MOST.search(masked):
                measured = [name for name, p in context["polarity"].items() if p is not None]
                measure = "better" if family in ("up", "noun_up") else family      # «avanzamos en la mayoría»: mejorar
                truth = [_holds(measure, kind, name, focus, side, context, against) for name in measured]
                if family in ("up", "down", "better", "worse", "noun_up", "noun_down") \
                        and sum(1 for t in truth if t) * 2 <= len(measured):
                    out.append(("CONTRADICTS", f"«{clause.strip()}» afirma {_SAYS[family]} en la mayoría de los indicadores y "
                                "los datos no lo cumplen"))
                continue
            if any(re.match(r"\s+(?:por|de cada|sobre cada) ", masked[hi:]) for _lo, hi, _f in subjects) \
                    and family not in ("level", "level_none", "lead", "ordinal", "super", "top"):
                # «costo por envío»: es una razón, no el indicador; se exige que las premisas la cubran y no se juzga aquí
                if factual and not question and not {n for g in groups for n in g} & supported:
                    out.append(("UNSUPPORTED", f"«{clause.strip()}» habla de una razón entre indicadores que sus premisas "
                                "no calculan: pídala con `ratio`"))
                continue

            # ---- de quién habla
            named = [name for at, _end, name in owners if at < a] or ([] if family.startswith("level") else [name for _a, _e, name in owners])
            we = bool(_WE.search(masked))
            others = _OTHERS.search(masked)
            if family == "beats":
                pass
            elif family in ("level", "level_none") or family == "more":
                after = [name for at, _end, name in owners if at >= b]
                before_names = [name for at, _end, name in owners if at < a]
                if _NOBODY.search(masked[:a]):
                    # «ninguna otra tiene menos mora que la nuestra» ⇔ la propia no está por encima de ninguna
                    subject, against, kind, family = focus, context["others"], not kind, "level_none"
                elif before_names and before_names[0] != focus:
                    subject, against = before_names[0], [focus] if not after else after
                else:
                    subject, against = focus, after or context["others"]
                entities = [subject]
            elif named and not (we and focus not in named and family in ("lead", "ordinal")):
                entities = [named[-1]] if family != "super" else [named[0]]
            elif others and not we and family not in ("lead", "ordinal", "super"):
                entities = [o for o in context["others"]]
            elif _EVERYONE.search(masked):
                entities = [focus, *context["others"]]
            elif _SOMEONE.search(masked):
                if family in ("lead", "ordinal", "super", "top"):
                    continue                               # no se sabe de quién habla: no se comprueba
                entities = list(context["others"])
            else:
                entities = [focus]
            if focus is None and (None in entities or family in ("level_none", "beats") and None in (against or [])):
                continue                                           # sin entidad propia no se sabe quién es «nosotros»

            # ---- veredicto
            if family == "only":
                if factual and not question:
                    out.append(("UNSUPPORTED", f"«{text.strip()}» afirma exclusividad y no se puede comprobar en prosa: "
                                "pídala como afirmación calculada (`extreme` o `count`) o quítela"))
                continue
            universe = None
            if _EVERY.search(around) or _NONE_OF.search(around):
                universe = [name for name, p in context["polarity"].items() if p is not None]
            if universe and (not names or inherited or concepts_between(*segment) == []):
                truth = [_holds(family, kind, name, e, side, context, against) for name in universe for e in entities]
                if _NONE_OF.search(around):
                    ok = not any(t for t in truth)
                    negated = False
                else:
                    ok = all(t is not False for t in truth)
                if not ok:
                    out.append(("CONTRADICTS", f"«{clause.strip()}» afirma {_SAYS[family]} en todos o en ningún indicador y "
                                "los datos no lo cumplen"))
                continue
            if names:
                wanted = [sorted(g & supported) or sorted(g) for g in groups]       # de un grupo basta uno de los suyos
            else:
                wanted = [sorted(supported)]
            verdicts = []
            for options in wanted:
                if _EVERYONE.search(masked):                  # «todas suben»: tiene que cumplirlo cada una
                    each = [[_holds(family, kind, name, e, side, context, against) for name in options] for e in entities]
                    known = [row for row in each if any(r is not None for r in row)]
                    verdicts.append(all(any(r for r in row if r is not None) for row in known) if known else None)
                    continue
                results = [_holds(family, kind, name, e, side, context, against) for name in options for e in entities]
                if not options or all(r is None for r in results):
                    verdicts.append(None)
                    continue
                verdicts.append(any(r for r in results if r is not None))
            if negated:
                verdicts = [None if v is None else not v for v in verdicts]
            subject_text = " y ".join(sorted(names)) if names else "lo que cubren sus premisas"
            if side == "old" and family in ("up", "down", "not_up", "better", "worse", "noun_up", "noun_down") \
                    and extra != "frente al pasado":
                if factual:
                    out.append(("UNSUPPORTED", f"«{text.strip()}» atribuye un cambio al período inicial: los datos solo "
                                "muestran el cambio entre los dos períodos"))
            elif False in verdicts:
                if not question or not negated:
                    out.append(("CONTRADICTS", f"«{clause.strip()}» afirma {_SAYS[family]} y en los datos no es así para "
                                f"{subject_text}"))
            elif factual and not question:
                if not verdicts or None in verdicts:
                    out.append(("UNSUPPORTED", f"«{text.strip()}» afirma {_SAYS[family]} que los datos no permiten comprobar: "
                                "cite una afirmación calculada, o redáctelo como hipótesis o recomendación"))
                elif names and not all(g & supported for g in groups):
                    missing = sorted(set().union(*[g for g in groups if not g & supported]))
                    out.append(("BASIS-IRRELEVANT", f"«{text.strip()}» habla de {' y '.join(missing)} y ni sus premisas ni "
                                "sus evidencias lo cubren: añada en `basis` o `evidence` las que lo demuestran"))
    return out


_COMPARED_WITH = re.compile(r"\b(?:mas|menos|mayor|menor|mejor|peor|igual|tanto)\b[^.;:]{0,40}\bque (?:el|la|los|las)? ?$")
_HOLDS_PLACE = re.compile(r"\b(?:seguimos|estamos|ocupamos|ocupa|ocupan|tenemos|mantenemos|mantiene|conservamos|recuperamos|"
                          r"subido|subimos|llegamos|alcanzamos|logramos|quedamos|perdimos)\b[^.;:]{0,15}$")
_PURPOSE = re.compile(r"\b(?:priorizar|impulsar|buscar|fomentar|lograr|frenar|evitar|contener|acelerar|sostener|promover|"
                      r"estimular|pedir|revisar|medir|vigilar|explicar|analizar|entender) (?:(?:el|la|un|una|su|nuestr[oa]) )?$")
_DOUBT_MORE = _rx(r"pedir", r"revisar", r"medir", r"buscar", r"lograr", r"sumar", r"atraer", r"captar", r"ofrecer",
                  r"necesita\w*", r"requiere\w*", r"falta\w*", r"hace falta", r"quiere\w*", r"debe\w*")
