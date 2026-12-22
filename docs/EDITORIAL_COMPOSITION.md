# Composición editorial (FUNC-04)

**Estado: [PROPUESTO] — preliminar.** Tercer componente funcional. Consume el contrato [`report-input` v0.1](CONTRACT.md) (FUNC-02) y el [libro de evidencia](EVIDENCE_LEDGER.md) (FUNC-03) **sin cambiarlos** y produce una representación semántica del informe, independiente de HTML y PDF. Todo el contenido de ejemplo es **sintético y ficticio**. Implementación: `tools/editorial_composer.py`; pruebas: `tests/test_editorial_composer.py`; resultados de ejemplo: `examples/synthetic-editorial-output.json` y, para el escenario integral (FUNC-04-R1), `examples/synthetic-editorial-extended-output.json` (entrada y directivas incluidas en `examples/`).

## 1. Qué hace y qué no hace

Decide, con reglas deterministas y comprobables, **qué contenido de la entrada se presenta, en qué orden, con qué prioridad y con qué advertencias**, y lo expresa como secciones y bloques semánticos con referencias explícitas al libro de evidencia.

No hace: redactar texto, resumir, interpretar el negocio, proponer recomendaciones, decidir qué significa una variación, verificar fuentes, datos o afirmaciones, aprobar informes, renderizar HTML o PDF, ni seleccionar un motor PDF. No usa red, modelos de lenguaje ni servicios externos. Solo biblioteca estándar de Python.

## 2. Reparto de responsabilidades

| Capa | Responsable | Qué aporta |
|---|---|---|
| **A. Razonamiento editorial** | El agente (futuro; **[NO IMPLEMENTADO]**) | Interpretar el propósito, redactar afirmaciones (`claims`), proponer la narrativa y las secciones (`suggested_sections`), formular interpretaciones y recomendaciones, decidir la polaridad de los indicadores y el nivel de síntesis |
| **B. Composición determinista** | Este motor | Organizar lo recibido, validar referencias (vía FUNC-02), asociar cada bloque con su evidencia (vía FUNC-03), aplicar reglas editoriales comprobables, construir un resultado reproducible |

El motor **no redacta**: todo texto de afirmación que aparece en un bloque es el texto recibido, sin cambios. Los textos fijos del motor (limitaciones, metodología, títulos por defecto) están solo en español. La capa A se comunica con el motor por dos vías: el propio documento `report-input` y un archivo opcional de **directivas** (sección 4).

## 3. Uso

```powershell
python -I -B -X utf8 tools/editorial_composer.py examples/synthetic-report-input.json
python -I -B -X utf8 tools/editorial_composer.py --format text examples/synthetic-report-input.json
python -I -B -X utf8 tools/editorial_composer.py --directives directivas.json examples/synthetic-report-input.json
python -I -B -X utf8 tools/editorial_composer.py --strict examples/synthetic-report-input.json
```

Entrada: un archivo explícito o `-` (entrada estándar). No hay opción de salida a archivo: el resultado va a la salida estándar. API: `compose(doc, directives=None)` y `compose_bytes(raw, directives_raw=None)`; ambas validan con FUNC-02, construyen el libro con FUNC-03 y componen. Nunca lanzan por el contenido del documento.

Códigos de salida (la misma política `0/1/2/3/4` de FUNC-02): `0` composición realizada (aunque haya advertencias o acciones pendientes; **no** significa informe aprobado); `1` solo con `--strict`: hay advertencias, acciones pendientes o avisos del validador; `2` entrada o directivas inválidas (no se compone nada); `3` error de lectura o de uso; `4` error interno (sin traza ni datos de entrada).

## 4. Interfaz agente → motor: directivas

Archivo JSON opcional (UTF-8, sin claves repetidas, máximo 1 MiB). Todas las claves son opcionales:

```json
{
  "directives_version": "0.1",
  "synthesis_level": "executive",
  "density": "low",
  "indicator_polarity": { "V-01": "higher_is_better", "D-03": "lower_is_better" }
}
```

| Clave | Valores | Efecto |
|---|---|---|
| `directives_version` | `"0.1"` | Versión de la interfaz; cualquier otra se rechaza |
| `synthesis_level` | `executive`, `balanced`, `detailed` | Fija el nivel de síntesis (sección 7); no equivale a aprobación |
| `density` | `low`, `balanced`, `high` | Fija la intención de densidad (sección 8) |
| `indicator_polarity` | id de dato o derivación → `higher_is_better`, `lower_is_better` o `neutral` | Único origen del significado contextual de una variación (sección 10) |

Una directiva inválida detiene la composición (`status: directives_invalid`, código de salida `2`): aplicar a medias una indicación del agente podría presentar un significado equivocado. Una clave desconocida se ignora con aviso (`CMP-DIRECTIVE-UNKNOWN-KEY`); una polaridad dirigida a un identificador inexistente se ignora y se avisa (`CMP-DIRECTIVE-UNRESOLVED`). Con entrada inválida prevalece el error de la entrada. `agent_interface.agent_inputs_needed` del resultado indica qué debe aportar aún el agente (por ejemplo, la polaridad de las variaciones sin significado).

## 5. Modelo semántico (`report-semantic` v0.1)

Objeto JSON determinista, sin fechas ni aleatoriedad y sin `float` (las cifras son cadenas decimales). No contiene HTML, CSS, LaTeX ni instrucciones de ningún renderizador; una comprobación interna lo verifica.

| Campo | Contenido |
|---|---|
| `engine`, `model`, `contract` | Identificación del motor, del modelo semántico y del contrato de entrada |
| `status` | `ok`, `input_invalid` o `directives_invalid` |
| `report` | Metadatos: `id`, título, organización, idioma (con su origen), audiencia, propósito, período, alcance (`must_include`, `must_avoid`, límites), confidencialidad, `synthetic` |
| `editorial_profile` | Perfil editorial, nivel de síntesis y densidad con su origen, sector (`agnostic`) y principios |
| `executive_summary` | Puntero a la sección con rol `executive_summary` (o `null`: el motor no la redacta) |
| `sections` | Secciones ordenadas, cada una con sus bloques |
| `indicators` | Índice de cifras: valor, estado de la cifra, dirección matemática, significado contextual y bloques que las muestran |
| `visualizations` | Bloques `chart_spec` propuestos y motivos por los que no se propuso ninguno |
| `interpretations`, `recommendations` | Afirmaciones de esos tipos, con su nivel de aserción, revisión y bloques |
| `limitations` | Limitaciones del informe |
| `methodology` | Pasos del método y convenciones de cálculo del libro |
| `sources` | Fuentes con procedencia y permisos; **sin localizadores** |
| `evidence` | Estado de trazabilidad y de cálculo de cada elemento (los bloques apuntan aquí) |
| `omissions` | Todo lo que no aparece en la presentación y por qué |
| `findings`, `pending_actions` | Hallazgos del motor (`CMP-*`) y del libro (`EVL-*`), con su origen |
| `readiness` | Preparación en capas separadas (sección 12) |
| `agent_interface` | Directivas aplicadas y lo que aún debe aportar el agente |

No todos los informes incluyen todas las secciones: solo se generan las que el contenido y la estructura sugerida justifican, más una sección de metodología y limitaciones y, si hay fuentes, una de fuentes.

## 6. Bloques semánticos

Cada bloque tiene: `id` estable (`<sección>.<tipo>.<elemento>`), `type`, `purpose`, `priority`, `appears_from` (menor nivel de síntesis en que aparece), `content`, `evidence` (ids del libro), `evidence_state` y `limitations`. No es un lenguaje de maquetación.

| `type` | Finalidad (`purpose`) | Contenido |
|---|---|---|
| `heading` | `structure` | Título de sección |
| `paragraph` | `state_unclassified` | Afirmación de tipo no clasificado (no se presenta como hecho) |
| `bullet_list` | `list_limitations` | Limitaciones del informe |
| `metric` | `quantify` | Una cifra (dato o derivación) |
| `metric_group` | `compare_indicators` | Varias cifras de una sección |
| `table` | `exact_values` | Valores de datos que varían en más de una dimensión (sección 11) |
| `chart_spec` | `visualize` | Propuesta de visualización (sección 11) |
| `finding` | `state_finding` | Hecho, inferencia o interpretación respaldados o pendientes de revisión |
| `recommendation` | `propose_action` | Recomendación recibida |
| `callout` | `warn_evidence` | Hipótesis (respaldo insuficiente) o afirmación controvertida (evidencia contradictoria) |
| `note` | `disclose_assumption` | Supuestos declarados y no confirmados |
| `methodology` | `explain_method` | Método y convenciones de cálculo |
| `source_reference` | `cite_source` | Fuente, procedencia y permisos |

Prioridad editorial (`priority`): `essential` (nunca se omite por síntesis: títulos, afirmaciones, advertencias de evidencia, limitaciones del informe y las cifras de secciones de resumen o recomendaciones), `important` (cifras sueltas, propuestas de visualización, metodología y fuentes) y `supporting` (tablas extensas). La prioridad de una tabla o de un gráfico **no es fija por tipo de bloque**: depende de su relevancia (sección 11).

## 7. Política de síntesis

Niveles: `executive`, `balanced` y `detailed`. La propuesta inicial parte **solo de información explícita del contrato**:

| Criterio | Resultado |
|---|---|
| `constraints.page_limit` ≤ 4 / ≤ 15 / mayor | `executive` / `balanced` / `detailed` |
| `constraints.word_limit` ≤ 1200 / ≤ 6000 / mayor | `executive` / `balanced` / `detailed` |
| Ambos presentes | Prevalece el más restrictivo |
| Ninguno | `balanced` **provisional**, con `CMP-SYNTHESIS-DEFAULT` |

Los umbrales son una heurística preliminar **[PROPUESTO]**, no una decisión del propietario. El resultado siempre lleva `approved: false` y `confirmation: pending` (o `requested_by_directive` si lo fijó una directiva); el motor nunca afirma que el propietario lo aprobó (`CMP-SYNTHESIS-PROPOSED`, `CMP-SYNTHESIS-DIRECTIVE`).

Efecto del nivel: se muestran los bloques con `appears_from` menor o igual que el nivel (`essential` desde `executive`, `important` desde `balanced`, `supporting` desde `detailed`). El nivel influye en **cuánta** información se selecciona, no prohíbe ningún tipo de bloque: una tabla breve y relevante puede formar parte de la síntesis ejecutiva. Una afirmación repetida en una sección posterior aparece desde `balanced`; la primera aparición se conserva. En `detailed` la metodología añade el detalle de cada cálculo y las fuentes añaden sus referencias. Una sección que se queda sin contenido se retira.

El motor **no resume texto**: filtra bloques por prioridad y elimina repeticiones. Resumir es tarea de la capa A. Nada se elimina de forma irreversible: cada bloque o sección omitida consta en `omissions` con su motivo (`reason_code`, `reason`), la referencia al contenido original (`section_id`, `block_id`, `block_type`), la evidencia afectada (`element_ids`), los códigos de limitación que llevaba el bloque (`limitation_codes`) y las condiciones para recuperarlo (`recovery.condition` y `recovery.synthesis_level`) (`CMP-OMISSIONS`). Las tablas nunca se recortan: se muestran completas o se omiten completas, con ese registro. Las afirmaciones rechazadas y los datos que no son indicadores numéricos también se registran.

## 8. Densidad editorial

Valores: `low`, `balanced` y `high`. Se toma de las directivas o de `visual_preferences.density` del contrato (`airy` → `low`, `balanced` → `balanced`, `compact` → `high`); sin ninguna de las dos, `balanced` (`CMP-DENSITY-DEFAULT`). Es una **intención para futuros renderizadores**, no una instrucción de tamaño de fuente ni de número de páginas, y no cambia qué bloques se componen: reducir contenido es asunto de la síntesis, y la legibilidad no se sacrifica para cumplir una densidad.

## 9. Tratamiento de la evidencia

| Estado del libro | Presentación |
|---|---|
| `TRACEABLE` | Se presenta con `LMT-NOT-VERIFIED`: trazable no es verificado |
| `PENDING` | Se presenta con `LMT-REVIEW-PENDING`; conserva la revisión pendiente |
| `INSUFFICIENT` | **Nunca** como hecho: `callout` de tipo hipótesis (`CMP-PRESENTED-AS-HYPOTHESIS`) |
| `CONFLICTING` | Se advierte expresamente: `callout` de tipo conflicto (`CMP-PRESENTED-AS-CONFLICT`) |
| Revisión humana rechazada | Se omite y se registra (`CMP-CLAIM-REJECTED`) |
| `EXACT_MATCH` | Cifra con estado `arithmetic_exact`: certifica solo la aritmética |
| `ROUNDED_MATCH` | Cifra con estado `arithmetic_rounded`; conserva el valor declarado, el calculado y la precisión (`LMT-CALC-ROUNDED`) |
| `MISMATCH` | La cifra **no** se presenta (`value: null`, estado `unconfirmed`); se muestran declarado y calculado (`CMP-FIGURE-UNCONFIRMED`, `LMT-CALC-MISMATCH`) |
| `NOT_CALCULABLE` / `NOT_COMPARED` | Sin valor confirmado (`LMT-CALC-NOT-CALCULABLE`) / solo el cálculo (`LMT-CALC-NOT-COMPARED`); operación `other`: la cifra declarada con `LMT-CALC-NOT-RECALCULABLE` |

Una afirmación de tipo no clasificado se presenta como `paragraph` con `LMT-UNCLASSIFIED`. Una cifra con respaldo insuficiente o contradictorio lleva `LMT-FIGURE-INSUFFICIENT` o `LMT-FIGURE-CONFLICT`; un dato estimado, previsto o derivado, `LMT-NATURE`. Los permisos de una fuente que no concede redistribución o fragmentos se muestran con `LMT-SOURCE-REDISTRIBUTION` y `LMT-SOURCE-EXCERPT`. El motor no inventa citas, afirmaciones, fuentes ni resultados: una prueba comprueba que el texto de cada bloque de afirmación es el recibido y que cada cifra procede de la entrada o del libro.

## 10. Dirección matemática y significado contextual

Son dos cosas distintas. La **dirección** se calcula del signo del resultado recalculado de una variación (`delta`, `delta_pp`, `pct_change`): `increase`, `decrease`, `unchanged` o `unknown`. El **significado** es `favorable`, `unfavorable`, `neutral` o `unknown` y **solo** puede venir de la polaridad que aporta el agente:

| Polaridad | `increase` | `decrease` | `unchanged` |
|---|---|---|---|
| `higher_is_better` | `favorable` | `unfavorable` | `neutral` |
| `lower_is_better` | `unfavorable` | `favorable` | `neutral` |
| `neutral` | `neutral` | `neutral` | `neutral` |

Sin polaridad el significado es `unknown` (`meaning_basis: none`). **No se deduce de palabras clave** ni de etiquetas. Una derivación sin polaridad propia hereda la de sus entradas solo si todas la declaran y coinciden. El significado se retiene (`unknown`, `meaning_basis: withheld`) si la evidencia no es `TRACEABLE`, y la dirección es `unknown` si la cifra no está confirmada (`MISMATCH`, `NOT_CALCULABLE`, datos contradictorios). Una variación distinta de cero pero menor que la precisión declarada conserva su dirección y se avisa (`CMP-DIRECTION-BELOW-PRECISION`).

## 11. Selección semántica de visualizaciones

Solo se proponen visualizaciones a partir de **relaciones estructuradas** presentes en los datos de una sección; nunca se crea una serie ni un total que la entrada no declare.

| Relación | Propuesta |
|---|---|
| Un indicador | `metric` |
| Variación entre dos datos (derivación declarada) | `metric` comparativa |
| Misma etiqueta y unidad en 3 o más períodos distintos | `chart_spec` de tipo `line` (orden cronológico si los períodos tienen formato ordenable) |
| Misma unidad y período con etiquetas distintas | `chart_spec` de tipo `bar` ordenado por valor; horizontal con más de 5 categorías o etiquetas de más de 24 caracteres |
| Derivación `sum` con total declarado y consistente (`EXACT_MATCH` o `ROUNDED_MATCH`), partes no negativas | `chart_spec` de tipo `proportional` (hasta 5 partes) o `stacked_bar` |
| Valores que varían en más de una dimensión | `table` (sección 11.2) |

Cada `chart_spec` contiene objetivo comunicativo, tipo, orientación (`vertical`, `horizontal` o `not_applicable`), ids de datos, unidad, etiquetas y valores, orden, política de ejes, base de composición, dirección matemática y significado (solo en tendencias), advertencias y una alternativa tabular. Advertencias de gráfico: `CHT-MIXED-NATURE`, `CHT-EVIDENCE-INSUFFICIENT`, `CHT-ORDER-UNKNOWN`, `CHT-TOTAL-DECLARED`, `CHT-TOTAL-EXCLUDED` y `CHT-TOTAL-LINK-NOT-APPLIED` (ver §11.4). Gráfico no propuesto por exclusión de un total: `CHT-TOTAL-ONLY`.

Cuando falta información no se genera el gráfico y se explica (`visualizations.not_proposed`): `CHT-NO-UNIT`, `CHT-FEW-POINTS`, `CHT-DUPLICATE-PERIOD`, `CHT-DUPLICATE-LABEL`, `CHT-CONFLICTING-DATA`, `CHT-TOTAL-INCONSISTENT`, `CHT-PARTS-INCOMPATIBLE`, `CHT-PERCENT-NOT-WHOLE`, `CHT-NO-RELATION`. Con datos contradictorios o un total inconsistente nunca se grafica. Cada serie es un gráfico propio: no se combinan varias series en uno.

### 11.1 Política de escalas y ejes (FUNC-04-R1)

No existe una regla universal de «eje en cero». El compositor registra en `axes_policy` y `axes` una **política semántica** por tipo de gráfico; no calcula dimensiones físicas ni límites visuales definitivos.

| `suggested_type` | `axes_policy` | `axes` |
|---|---|---|
| `bar` | `bar_zero_baseline` | `value_axis`: escala lineal, `baseline: zero`, `truncation: not_allowed`, `includes_negative_values` (los negativos se conservan y divergen de la base) |
| `stacked_bar` | `stacked_zero_baseline` | Igual que `bar`, sin valores negativos (las partes son comparables y no negativas) |
| `line` | `line_zero_or_adjusted` | `value_axis`: escala lineal, `baseline_policy: zero_or_adjusted`, `adjusted_range_must_be_identified: true`, `decided_by: renderer`, `zero_within_data_range` y `data_range` (mínimo y máximo de los datos, como cadenas decimales) |
| `proportional` | `proportional_no_axes` | `null`: no hay eje |

Las partes de una composición se comprueban antes de proponerla: misma unidad, ninguna negativa, total declarado coherente con la suma (`EXACT_MATCH` o `ROUNDED_MATCH`). `composition_basis` distingue la composición `absolute` de la `percentage_of_total` (partes en `%`, que solo es válida si el total declarado es 100; si no, `CHT-PERCENT-NOT-WHOLE`). Los bloques que no son gráficos (`metric`, `metric_group`, `table` y los demás) **no llevan propiedades de ejes**; una comprobación de autoevaluación (`axes_policy_consistent`) lo verifica.

| Decisión | Compositor (este motor) | Futuro renderizador |
|---|---|---|
| Tipo de gráfico, orientación, orden | Propone | Aplica o justifica una variación |
| Base cero en barras y barras apiladas; sin truncar | Fija la política | Debe respetarla |
| Base cero o rango ajustado en líneas | Permite ambas y exige identificar un rango ajustado | Elige, y rotula visiblemente un rango ajustado |
| Límites, marcas, dimensiones, colores, tipografía | **No los decide** | Los decide |
| Escalas que distorsionen (doble eje, transformaciones) | No las propone (solo escala lineal) | No debe introducirlas |

### 11.2 Selección de tablas (FUNC-04-R1)

Una tabla de valores se propone cuando los datos de una sección varían en **más de una dimensión** (`label`, `period`, `unit`) y al menos dos filas tienen valor presentable; los valores contradictorios aparecen como `null` con su estado de evidencia, y sus limitaciones (`LMT-FIGURE-INSUFFICIENT`, `LMT-FIGURE-CONFLICT`, `LMT-NATURE`, `LMT-NOT-VERIFIED`) acompañan al bloque en cualquier nivel. El bloque registra en `content.selection` los criterios aplicados: regla, número de filas y columnas, dimensiones que varían, si las unidades son comparables, si es breve, rol de la sección y filas con límites de evidencia. La **prioridad** (y con ella el nivel de síntesis desde el que aparece) depende de la relevancia y del tamaño:

| Regla (`selection.rule`) | Condición | Prioridad / aparece desde |
|---|---|---|
| `TBL-BRIEF-ESSENTIAL` | Hasta 8 filas en una sección de resumen ejecutivo o de recomendaciones | `essential` / `executive` |
| `TBL-BRIEF` | Hasta 8 filas en otra sección | `important` / `balanced` |
| `TBL-LARGE` | Más de 8 filas | `supporting` / `detailed` |

Los valores que muestra una tabla no se repiten como cifras sueltas si la tabla aparece al menos desde el mismo nivel que ellas; si la tabla aparece después, las cifras siguen presentes en los niveles inferiores. Del mismo modo, un `chart_spec` es `essential` en una sección de resumen ejecutivo o de recomendaciones e `important` en las demás. Los umbrales (8 filas) son heurísticos **[PROPUESTO]**.

### 11.3 Fuentes de cada figura y totales (FUNC-04-R2)

Cada `chart_spec` lleva tres campos **aditivos** (el modelo sigue siendo `report-semantic` v0.1 y el contrato de entrada `report-input` v0.1):

| Campo | Contenido |
|---|---|
| `sources` | Fuentes derivadas de los datos de la figura (`data[].source_id`) y, si hay total, de las entradas de su derivación: `{id, data_ids, traceability_status}`. Orden = el de `sources` del documento; sin duplicados. |
| `data_without_source` | Datos de la figura sin `source_id` válido. Nunca se omiten ni se rellenan. |
| `source_basis` | Siempre `declared_not_verified`: una fuente declarada **no** verifica la figura. La limitación `LMT-NOT-VERIFIED` se conserva. |

**Totales y componentes.** El compositor excluye un total de los puntos de un gráfico solo cuando el modelo lo demuestra: una derivación `sum` citada produce una composición cuyos puntos son únicamente las partes y el total va aparte en `total`. Un dato llamado «Total» cuyo valor coincide con la suma **no** se trata como total: el contrato v0.1 no enlaza un dato con el resultado de una derivación y no se infiere por nombre ni por coincidencia numérica. Cerrar ese caso (AUD-006) exige un enlace explícito en el contrato (p. ej. un campo que relacione la derivación con su dato resultado), que no existe en v0.1 y queda como propuesta documentada.

### 11.4 Totales vinculados (AUD-006), notas de figuras (SEM-09) y lectura de la polaridad (CONTRACT-02)

**Totales vinculados.** Con un documento `report-input` v0.2, un dato que es el resultado declarado de una derivación `sum` (`derivations[].result_data_id`) deja de ser tratado como «una categoría más»:

- En un gráfico de comparación por categorías, el total vinculado **se excluye de las barras** solo si todas las entradas de la suma están presentes en el mismo grupo (misma sección, unidad y período) y el total no es una de ellas. El mensaje (`CHT-TOTAL-EXCLUDED`) distingue total completo de subtotal/total parcial y, si el recálculo no coincide (`MISMATCH`), lo dice en lenguaje comprensible.
- El total **no desaparece**: permanece en la alternativa tabular (fila marcada `chart_role: "excluded_total"`), en `content.excluded_data` (`data_id`, `derivation_id`, motivo `declared_sum_of_plotted_categories`, `calculation_status`), en la evidencia y en las fuentes de la figura.
- Si el vínculo existe pero los componentes no están todos en la figura: `CHT-TOTAL-LINK-NOT-APPLIED` y el total se conserva. Si tras excluirlo quedan menos de dos categorías: no se propone el gráfico (`CHT-TOTAL-ONLY`).
- En gráficos de composición (suma citada) el total vinculado aporta `total.data_id`.
- **Sin vínculo no hay inferencia:** nunca se deduce un total por igualdad numérica, nombre («Total»), período ni proximidad. Un total sin vincular se sigue graficando como antes (limitación conocida, aceptada por el propietario: AUD-006 se considera resuelto únicamente para totales vinculados explícitamente).
- Solo la operación `sum` se trata como total. El vínculo **no** altera la propagación de trazabilidad ni la verificación (trazable ≠ verificado).

**Notas de figuras no propuestas (SEM-09).** Cada motivo de `visualizations.not_proposed` se publica como un bloque `note` (`content.kind: "figures_not_proposed"`; `items` en texto comprensible, `entries` con código, ids y etiquetas). El bloque no hereda el estado de evidencia de los datos que menciona. Prioridad `supporting` si todos los motivos son benignos (`CHT-NO-RELATION`, `CHT-FEW-POINTS`) y `important` en otro caso. El modo lector muestra el texto sin códigos; el modo auditoría añade códigos e ids.

**Polaridad.** Cada indicador de cambio expone, además de `contextual_meaning`, dos campos aditivos: `polarity_status` (`higher_is_better`, `lower_is_better`, `neutral`, `not_declared`) y `meaning_status` (`favorable`, `unfavorable`, `neutral_declared`, `polarity_not_declared`, `not_determined`, `no_change`). La ausencia de polaridad **no** equivale a neutralidad: se muestra «Polaridad no declarada: no se califica como favorable ni desfavorable»; la neutralidad solo aparece si fue declarada expresamente.

**Texto para el lector.** Los pasos de metodología llevan `reader_text` aditivo (sin nombres de herramientas ni de campos internos); `text` conserva la redacción técnica para el modo auditoría.

## 12. Preparación para entrega

`readiness` separa siete capas, sin mezclarlas:

| Capa | Pregunta | Estados |
|---|---|---|
| `input_validity` | ¿La entrada cumple el contrato? | `valid`, `invalid` |
| `traceability` | ¿Cómo está la cadena de evidencia? | `traceable_not_verified`, `pending_review`, `insufficient`, `conflicting` (nunca «verificada») |
| `calculations` | ¿Cómo están los cálculos? | `none`, `consistent`, `consistent_with_rounding`, `incomplete`, `inconsistent` |
| `editorial_completeness` | ¿Hay título, audiencia, propósito, período, contenido y fuentes? | `complete`, `incomplete` (con `missing`); límites de páginas o palabras: `NOT_EVALUABLE_BEFORE_RENDER`; `must_include`: `MATCHED` o `NOT_CHECKED` |
| `render_readiness` | ¿El modelo semántico es coherente para un renderizador? | `semantic_model_ready`, `not_ready`; HTML y PDF: `NOT_IMPLEMENTED` |
| `delivery_readiness` | ¿Quedan acciones pendientes? | `not_evaluable`, `pending_actions`, `pending_human_approval`; `approved` siempre `false` |
| `human_approval` | ¿Quién aprueba? | Siempre `pending`; lista confirmaciones y decisiones pendientes |

Un informe estructuralmente válido no está necesariamente listo para publicarse, y el motor nunca marca `approved: true`.

## 13. Hallazgos del motor

Misma forma que en FUNC-02 más `element_id` y `origin`. Los hallazgos del libro (`EVL-*`) se copian con `origin: evidence-ledger`. Orden: severidad, `path`, `code`, `message`.

| Código | Sev. | Acción | Significado |
|---|---|---|---|
| `CMP-INPUT-INVALID` | ERROR | sí | Entrada inválida: no se compuso nada |
| `CMP-DIRECTIVES-INVALID` | ERROR | sí | Directivas inválidas: no se compuso nada |
| `CMP-DIRECTIVE-UNKNOWN-KEY` | WARNING | no | Clave de directiva desconocida, ignorada |
| `CMP-DIRECTIVE-UNRESOLVED` | WARNING | sí | Polaridad dirigida a un identificador inexistente |
| `CMP-SYNTHESIS-DIRECTIVE` | INFO | no | Nivel de síntesis solicitado por directiva |
| `CMP-SYNTHESIS-PROPOSED` | INFO | no | Nivel propuesto desde criterios explícitos del contrato |
| `CMP-SYNTHESIS-DEFAULT` | INFO | no | Sin criterios: `balanced` provisional |
| `CMP-DENSITY-DEFAULT` | INFO | no | Sin preferencia de densidad: `balanced` |
| `CMP-PRESENTED-AS-HYPOTHESIS` | WARNING | no | Afirmación con respaldo insuficiente presentada como hipótesis |
| `CMP-PRESENTED-AS-CONFLICT` | WARNING | no | Afirmación con evidencia contradictoria presentada como controvertida |
| `CMP-FIGURE-UNCONFIRMED` | WARNING | no | Cifra no confirmada: no se presenta como valor |
| `CMP-CLAIM-REJECTED` | INFO | no | Afirmación rechazada: omitida y registrada |
| `CMP-CLAIM-NO-TEXT` | WARNING | sí | Afirmación sin texto presentable: omitida |
| `CMP-CLAIM-NOT-PLACED` | WARNING | sí | Afirmación que ninguna sección sugerida incluye |
| `CMP-NO-CONTENT` | WARNING | sí | Sin afirmaciones ni indicadores que componer |
| `CMP-NO-EXECUTIVE-SUMMARY` | INFO | no | Sin sección de resumen ejecutivo: debe proponerla el agente |
| `CMP-DIRECTION-BELOW-PRECISION` | INFO | no | Variación menor que la precisión declarada |
| `CMP-LANGUAGE-TEMPLATES` | INFO | no | Textos fijos solo en español |
| `CMP-OMISSIONS` | INFO | no | Elementos fuera de la presentación por el nivel de síntesis |
| `CMP-NOT-VERIFIED` | INFO | no | El motor no verifica fuentes, datos ni afirmaciones |

Los hallazgos de consecuencia de presentación (`CMP-PRESENTED-AS-HYPOTHESIS`, `CMP-PRESENTED-AS-CONFLICT`, `CMP-FIGURE-UNCONFIRMED`) no piden acción propia: la acción está en el hallazgo del libro que los origina.

## 14. Limitaciones del informe y de los bloques

Códigos de limitación de bloque: `LMT-NOT-VERIFIED`, `LMT-REVIEW-PENDING`, `LMT-INSUFFICIENT`, `LMT-CONFLICT`, `LMT-UNCLASSIFIED`, `LMT-CALC-ROUNDED`, `LMT-CALC-MISMATCH`, `LMT-CALC-NOT-CALCULABLE`, `LMT-CALC-NOT-RECALCULABLE`, `LMT-CALC-NOT-COMPARED`, `LMT-FIGURE-INSUFFICIENT`, `LMT-FIGURE-CONFLICT`, `LMT-NATURE`, `LMT-SOURCE-REDISTRIBUTION` y `LMT-SOURCE-EXCERPT`. En `limitations` del informe, además: `LMT-ENGINE-ORGANIZES` (el motor organiza, no elabora) y `LMT-KNOWN-GAP` (huecos declarados por la persona en `constraints.known_gaps`, copiados tal cual). Las limitaciones y las advertencias de evidencia se muestran en todos los niveles de síntesis.

## 15. Limitaciones reales

- No redacta ni resume: sin un agente que escriba afirmaciones, secciones y polaridades, el resultado se limita a organizar los datos recibidos y a avisar de lo que falta.
- Sin verificación de evidencia: «trazable» no es «verificado» (ver el libro de evidencia).
- Los umbrales de síntesis y las reglas de visualización son heurísticas preliminares, no decisiones del propietario. Los períodos solo se ordenan si tienen forma `AAAA`, `AAAA-MM` o `AAAA-Tn`.
- Una serie con la misma etiqueta y unidad se detecta por coincidencia exacta de etiqueta (sin distinguir mayúsculas ni espacios); etiquetas distintas no se agrupan, aunque un humano las vea como la misma serie.
- Sin conversión de unidades ni de moneda; sin gráficos de varias series; textos fijos solo en español.
- El primer resultado de ejemplo (`synthetic-editorial-output.json`) no incluye ningún `chart_spec` ni directivas; el escenario integral (`synthetic-editorial-extended-*.json`) ejercita series, comparaciones, composición, tabla ejecutiva, significado por directivas y límites de evidencia. Las heurísticas de agrupación (misma unidad y período ⇒ comparable) pueden proponer comparaciones que un humano no consideraría comparables: el agente debe separar esos datos en secciones distintas.
- La densidad y el estilo solicitado se registran como intención; la identidad visual **no está materializada** (`visual_identity: not_materialized`).
- Verificado únicamente con Python 3.12.3 en Windows 11; otras versiones y sistemas: **NOT TESTED**. Sin validación técnica independiente. Rendimiento medido solo con una prueba de escala (900 datos y afirmaciones) dentro de los límites de FUNC-02.
- El motor no aprueba informes: la aprobación es siempre humana. Un código de salida `0` no significa informe aprobado.
