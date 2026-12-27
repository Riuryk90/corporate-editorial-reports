# El plan editorial (`--plan plan.json`)

```json
{
 "version": "0.2",
 "title": "Título corto del informe",
 "chart_style": "premium",
 "claims": [{"id": "A1", "op": "change", "indicator": "I04"}],
 "cover": {"photo": "IMG-39", "kicker": "Rótulo de portada opcional"}, "back": {"photo": "IMG-50"},
 "index": {"photo": "IMG-09"},
 "summary": {"headline": "La tesis en una frase", "basis": ["A1"], "statements": [
   {"kind": "conclusion", "text": "… {I01.new} …", "evidence": ["I01.delta"], "basis": ["A1"]}]},
 "pages": [{
   "role": "analysis", "topic": "Ingresos", "composition": "split",
   "question": "¿De dónde sale el crecimiento?",
   "headline": "{A1}", "basis": [],
   "lead": "",
   "figures": [{"fact": "I04.new", "label": "ingresos en {new}", "context": ["I04.pct"]}],
   "exhibits": [{"chart": "bridge", "indicators": ["I04"], "title": "Aporte de cada línea", "weight": 1}],
   "statements": [{"kind": "reading", "text": "…", "evidence": ["I01.share_new"], "basis": ["A1"]}],
   "photo": {"id": "IMG-12", "placement": "side-right", "why": "qué une la foto con la conclusión"}
 }]
}
```

## Límites que conviene saber antes de escribir
- Los `id` de `claims` son `A1`, `A2`…; no admiten otros nombres.
- Longitudes, ya resueltas las cifras: titular 110 · frase 270 · pregunta 120 · título 70 · `topic` 34 · rótulo de cifra 60 caracteres. Una afirmación calculada ocupa a menudo más de 110: como titular escribe texto propio (con `basis`), y en las frases pon **una afirmación por frase**. Una frase formada solo por una afirmación calculada admite hasta 600. Si una afirmación no cabe donde la pusiste, **no la sustituyas por texto propio**: déjala sola en su frase.
- `title` y rótulos no llevan cifras escritas a mano: para los períodos usa `{old}` y `{new}`.
- Anchos mínimos: `ranking` 85 mm, `dumbbell` 100, `slope` 105. Dos exhibiciones en `stack` caben; con una foto lateral, normalmente no (si la foto es `optional`, el motor la quita).
- Con unidades largas («solicitudes», «toneladas»), `dumbbell` en media página puede no caber: usa `ranking`.
- El rótulo de portada por defecto es «Benchmark comercial» con varias entidades. Si la comparación no es comercial (áreas, sedes, centros propios), pon `cover.kicker`.
- Sin índice (`executive_index: false`), el resumen va en su propia página.

## Lenguaje gráfico
`chart_style`: `premium` (el de la Skill si no se dice nada; el motor suelto usa `classic`), `editorial` (institucional y sobrio) o `classic` (compatible con el motor histórico). `premium` (cambios en etiquetas de color, mediana de las entidades mostradas, anotación del mayor cambio). Una frase de la solicitud como «gráficos sobrios» manda sobre el plan. Con los tres, las cifras y las longitudes son las mismas. `scatter` (dos indicadores, cuatro o más entidades, solo comparación entre entidades) dibuja una dispersión con medianas; no sugiere causalidad.

## Dos canales

| | Factual | Interpretativo |
|---|---|---|
| Cómo se escribe | solo `{A1}` (y conectores) | texto libre |
| Quién redacta | el motor | tú |
| Qué exige | afirmación verificada | `basis`: afirmaciones verificadas de las que parte (en frases, además `evidence`) |
| Cómo se ve | dato calculado | ◇ (sin verificar), antes y después de aprobar |
| ¿Puede quedar verificado? | sí | **no**, aunque la persona lo acepte |

El canal depende de cómo está construido el texto, no de sus palabras ni del `kind`. Una paráfrasis de una afirmación es texto libre. Sin `basis` el plan se rechaza (`BASIS-MISSING`). `question` debe ser una pregunta («¿…?»). `coverage` (ver abajo), `title`, `cover.kicker`, `topic`, rótulos de cifra y títulos de exhibición son rótulos libres: se listan en la hoja de revisión; si afirman algo, llevan ◇ (el `title` y las preguntas no se marcan en la página: no afirmes nada en ellos).

No confundas saldo y cambio: «las reservas suman {I15.delta_abs}» se rechaza (`LEVEL-CHANGE`); escribe «aumentan {I15.delta_abs} hasta {I15.new}», o cita una afirmación `change`.

## Cuidados del motor (1.0.0)
El motor no los resuelve ni siempre los avisa; tenlos en cuenta al declarar el plan.

- **`register`:** «Se apoya en» imprime las afirmaciones de `basis` **y las citadas en `evidence` o en el texto**, y toda frase libre exige alguna. Declara solo las pertinentes; una condición metodológica va en `lead`, no como frase del registro.
- **`register` con `note`:** puede desbordar la página. No la uses en esa composición.
- **`context`:** se rotula sin nombre de entidad («en 2026»). Pon solo hechos de la misma entidad que la cifra, o `.gap`, que sí dice «frente a…».
- **Brechas:** `.gap_abs` y la afirmación `gap` pueden redondear más que `.gap` («0,1 pp» frente a «+0,13 pp»). Compáralos en `facts.json` y usa una sola precisión.

## Revisión de la persona
`report` escribe `review.html` (autónoma, sin red): página, texto, canal, evidencia, operación, fuente, veredicto y estado. La persona exporta `decisiones.json`; con `--approvals` se aplica. La aprobación tiene tres niveles y hacen falta los tres:

1. **texto**: ligada al texto, su evidencia completa y el método, supuestos y límites del cálculo; en lo libre, también a todos los datos (`REVIEW-STALE` si cambian);
2. **página**: ligada a lo que se ve en ella (gráficos, tablas, fotografías, textos y composición);
3. **versión**: aprobación integral ligada al documento completo; caduca con cualquier cambio.

Si el emisor declarado no es ninguna de las entidades analizadas (`ORG-MISMATCH`), la hoja pide además que una persona lo confirme; sin esa marca no hay aprobación.

Un archivo del formato anterior (`review_version` 1) conserva las decisiones de texto cuyas huellas coinciden, nunca las de página ni la integral (`REVIEW-LEGACY`). Los supuestos de independencia se declaran en la misma hoja (ver `STATISTICS.md`). No es una firma. **No la escribas tú.**

Escribir que algo «explica», «origina», «provoca» o «causa» otra cosa solo se admite como hipótesis; una pregunta («¿Qué explica…?», «identificar qué productos explican…») no atribuye causa.

## Afirmaciones calculadas (`claims`)
```json
"claims": [
 {"id": "A1", "op": "largest_change", "scope": "I01", "metric": "abs", "direction": "up", "expect": ["I03"]},
 {"id": "A2", "op": "share", "total": "I08", "part": "I10", "of": "change", "expect": "nearly_all"}
]
```
y en una frase: `{"kind": "fact", "text": "{A1}. {A2}.", "evidence": []}`. Una frase `fact` admite solo afirmaciones verificadas unidas por conectores.

| `op` | Parámetros |
|---|---|
| `value` | `indicator`, `entity?`, `period?` |
| `change` | `indicator`, `entity?`, `expect?` up·down·same |
| `judgement` | `indicator`, `entity?`, `expect?` better·worse·same — exige «mejor» declarado |
| `compare_change` | `subject`, `reference` (I.. o E..), `entity?`, `metric?` pct·abs, `expect?` greater·less·equal |
| `compare_level` | `indicator`, `reference`, `entity?`, `period?`, `expect?` |
| `gap` | `indicator`, `reference` (otra entidad), `entity?`, `period?` — «queda X por debajo de…»; úsala en vez de «casi alcanza» |
| `rank` | `indicator`, `entity?`, `period?`, `expect?` |
| `extreme` | `indicator`, `end` highest·lowest·best·worst, `of?` level·change, `period?`, `expect?` (todos los ganadores) |
| `largest_change` | `scope` (all, un total o una lista), `metric?`, `direction?` up·down·any, `expect?` |
| `share` | `total`, `part`, `of?` change·level, `expect?` most·nearly_all·all |
| `count` | `what` up·down·same·improved·worsened·lead·rank_up·rank_down, `expect?`, `period?` (solo con `lead`) |
| `ratio` | `indicator`, `per`, `per_label?` (el nombre de `per` en singular: «camión»), `entity?`, `expect?` up·down·same — cociente de dos indicadores: cuenta/cuenta, dinero/cuenta o dinero/dinero en la misma unidad. Porcentajes y plazos no se dividen |
| `cause` | siempre insuficiente: una causa posible va como `hypothesis` |
| `series`, `between`, `forecast`, `scenario`, `relation`, `rate`, `decompose`, `distribution`, `concentration`, `outlier` | ver `STATISTICS.md` |

`facts.json` trae `cocientes_posibles` (unidades compatibles). Que un cociente sea pertinente, y que ambas cifras tengan el mismo alcance y definición, lo decides y compruebas tú: cada uno llega con sus `caveats` (definición y alcance no declarados, saldo o flujo del período, denominador sin cambio). Pregunta a la persona lo que no conste, y no uses un cociente cuyo denominador no cambia si solo repite la variación del numerador.

`period` admite el nombre del período o `old`/`new`.

Veredictos: **verificada** (se escribe), **refutada** (`expect` no coincide: el informe no se construye) o **insuficiente** (los datos no permiten decidir: error si la usas).

## Composición automática, resumen y portadas
- `"composition": "auto"` (o `"alternatives": [...]`): el motor mide las candidatas, con escala `normal` o `grande` y con o sin la foto opcional, y elige. `"scale"` la fija.
- `"summary": {…, "layout": "own_page", "figures": [{"fact": "I04.new", "label": "…"}]}`: resumen en página propia (índice aparte) con hasta 4 cifras; `with_index` lo comparte.
- En `own_page`, `"summary": {…, "photo": {"id": "IMG-02", "why": "…"}}` pone una banda; se retira si la página no cabe.
- `"cover": {"style": "full" | "split" | "type", "photo"?}` · `"back": {"style": "panel" | "light", "photo"?}`.
- `"photo": {…, "concepts": ["riesgo"], "optional": true}`.

`role`: `overview`, `analysis`, `contrast`, `detail`, `conclusions`, `method` (ordena las secciones del registro; no cambia el diseño). `lead`: entradilla opcional (grande en `editorial`). `context`: hasta tres hechos bajo una cifra (en las páginas y en el resumen). `weight`: 1 a 3, ancho relativo entre exhibiciones. El resumen admite hasta 4 frases y comparte página con el índice si caben.

## Cobertura de las preguntas de la solicitud
```json
"coverage": [
 {"question": "¿Cómo se está financiando el crecimiento?", "status": "partial", "pages": [4, 6], "why": "no hay gasto por intereses"}
]
```
`status`: `answered` · `partial` · `unanswerable`. `pages` son páginas de contenido (obligatorias salvo en `unanswerable`); `why` es obligatorio si no es `answered`. Es tu juicio: aparece en la hoja de revisión como texto sin verificar, no en el documento. El motor avisa (`PLAN-COVERAGE`) si hubo preguntas y no lo declaras.

## Lo que el motor rechaza en la redacción
La prosa libre se lee frase a frase y lo que afirma sobre los datos (un cambio, una comparación, un puesto, un extremo, un juicio, una causa) se comprueba contra ellos, con llaves o sin ellas. Es un reconocedor de **formas del español**, no un lector: **que una frase pase no significa que sea cierta**. Una paráfrasis poco corriente o un juicio sobre algo que los datos no miden («la atención es mejor») pueden pasar como «por revisar».

| Código | Qué significa | Cómo se arregla |
|---|---|---|
| `CONTRADICTS` | los datos dicen lo contrario (en cualquier clase de texto, también en una recomendación que lo da por hecho) | corrige la frase |
| `UNSUPPORTED` | se presenta como hecho y no se puede comprobar en prosa (p. ej. «la única…») | pídelo como afirmación calculada, o redáctalo como hipótesis o recomendación |
| `BASIS-IRRELEVANT` | la frase habla de un indicador que ni sus premisas, ni sus evidencias ni la página cubren. Una frase que declara `basis` o `evidence` responde con ellas | añade la premisa o evidencia que lo demuestra |
| `HYPOTHESIS-CERTAINTY` | una hipótesis que afirma certeza («sin duda», «demuestra») | quita la certeza |
| Regla | Ejemplos rechazados |
|---|---|
| Cifras a mano o proporciones en palabras | «30 millones», «el doble», «la mitad» |
| Causa (salvo en hipótesis) | porque, debido a, gracias a, explicado por, impulsado por |
| Tendencia o futuro (salvo hipótesis e investigación) | tendencia, sostenido, seguirá, se espera, proyección |
| Hipótesis sin posibilidad | usa «podría», «puede», «posible», «tal vez», «cabe preguntarse» |
| Dirección, juicio, puesto o liderazgo contrarios a los datos | «las comisiones crecen», «somos la cartera más sana», «ninguna tiene menos mora», «el gasto se contuvo», «superamos a X» |
| Métrica, comparador o meta inexistentes | ROE, eficiencia, «el promedio», «la meta» |
| Comparación o superlativo falso | «los gastos crecen más que los ingresos», «el mayor cambio», «casi toda el alza» |

Los números en letras («tres focos») y las comparaciones que no se pueden comprobar dan aviso, no error.

## Hechos (`facts.json`)
`I01`… son indicadores; `E0` la entidad propia, `E1`… las demás. Sin `E`, el hecho es de la entidad propia.

| Hecho | Qué es |
|---|---|
| `I01.new` `.old` `.name` | valor de cada período y nombre |
| `.delta` `.pct` | cambio y variación, **con signo** |
| `.delta_abs` `.pct_abs` `.gap_abs` | la magnitud sin signo, para la prosa («crece {I01.pct_abs}») |
| `.new_abs` `.old_abs` | solo si el valor es negativo (provisiones) |
| `.rank` `.rank_old` `.leader` `.among` | posiciones (solo con varias entidades) |
| `.gap` `.other` | brecha con quien encabeza (o el segundo) |
| `.share_new` `.share_old` | peso de una parte en un total verificado |
| `count.*` | indicadores, liderados, que mejoran, que suben de puesto… |

Los textos admiten `{hecho}`; no admiten cifras escritas a mano (salvo los nombres de período, indicador o entidad).

## Frases (`kind`)
`fact` dato calculado (solo `{A…}`) · `reading` lectura · `strength` fortaleza · `weakness` debilidad · `implication` implicación ejecutiva · `hypothesis` hipótesis (redactada como posibilidad) · `recommendation` recomendación · `research` por investigar · `conclusion`. Las libres necesitan `evidence` (hechos) y `basis` (afirmaciones). Todas quedan **pendientes de revisión humana**.

## Composiciones
| `composition` | Forma | Úsala para |
|---|---|---|
| `split` / `split-right` | columna de texto + exhibición (derecha / izquierda) | una tesis con una prueba |
| `stack` | cifras arriba, exhibiciones en fila, frases abajo | dos comparaciones; páginas con foto lateral |
| `editorial` | columna narrativa ancha con entradilla grande | la página que explica |
| `hero` | cifra enorme + exhibición | un solo dato que importa |
| `cards` | tarjetas numeradas | conclusiones y decisiones |
| `register` | recomendaciones numeradas junto a las afirmaciones en que se apoyan | decidir viendo las premisas (sin exhibiciones) |

Como mucho 4 cifras, 3 exhibiciones y 4 frases por página.

## Exhibiciones (`chart`)
| `chart` | Datos | Nota |
|---|---|---|
| `ranking` | 1 indicador, varias entidades | dos barras por entidad, desde cero y con su cifra: hueca = período inicial |
| `dumbbell` | 1 indicador, varias entidades | antes → después; diferencias pequeñas (escala acotada, se declara) |
| `slope` | 1 indicador, varias entidades | cambios de orden y de ritmo entre dos períodos |
| `gaps` | 1 indicador, varias entidades | diferencia de cada una con la propia, desde cero |
| `changes` | 1 indicador (todas las entidades) o varios (una) | cambios desde cero |
| `bridge` | total verificado (también con restas) | efecto de cada parte; si los cambios son diminutos frente al total, solo las barras de aporte |
| `share` | total verificado, partes no negativas | composición al 100 % en ambos períodos |
| `columns` | 1 indicador, 1 entidad | dos columnas desde cero |
| `table` | varios indicadores | cifras exactas; con una entidad, cambio, variación y códigos de cuenta; **con varias entidades, solo el período final** (para mostrar movimiento usa `ranking`, `dumbbell` o `slope`) |
| `positions` | varios indicadores, varias entidades | dónde está la entidad propia en cada uno |
| `series` · `forecast` · `scenario` · `sparks` | series de tres períodos o más | ver `STATISTICS.md`; ancho mínimo 120 mm |

Anchos: `dumbbell` y `slope` necesitan unos 100 mm; si no caben, el motor lo dice.

## Fotografía
`"index": {"photo": "IMG-09"}` fija la foto del índice; `false` la quita; sin la clave, la elige el motor.

`placement`: `side-right`, `side-left`, `wide` (máximo: 132 mm en A4, 122 mm en carta), `band`. `photo: null` en portada o contraportada las deja sin foto. `why` es obligatorio.
