# Libro de evidencia (FUNC-03)

**Estado: [PROPUESTO] — preliminar.** Segundo componente funcional. Consume el contrato [`report-input` v0.1](CONTRACT.md) (FUNC-02) **sin cambiarlo** y produce un resultado JSON independiente de HTML y PDF. Todo el contenido de ejemplo es **sintético y ficticio**. Implementación: `tools/evidence_ledger.py`; pruebas: `tests/test_evidence_ledger.py`; resultado de ejemplo: `examples/synthetic-evidence-output.json`.

## 1. Qué hace y qué no hace

Responde, a partir del JSON recibido: de dónde sale cada dato, qué cálculos se le aplicaron, qué afirmaciones usan esos resultados y qué evidencia está incompleta, pendiente o contradicha.

No hace: abrir localizadores de fuentes, leer documentos reales, usar la red, comparar el **texto** de una afirmación con sus cifras, aprobar informes ni alterar la preparación para entrega calculada por el validador. Solo biblioteca estándar de Python; cálculo con `Decimal` (nunca `float`); no modifica la entrada ni escribe archivos.

## 2. Uso

```powershell
python -I -B -X utf8 tools/evidence_ledger.py examples/synthetic-report-input.json
python -I -B -X utf8 tools/evidence_ledger.py --format text examples/synthetic-report-input.json
python -I -B -X utf8 tools/evidence_ledger.py --strict examples/synthetic-report-input.json
```

Entrada: un archivo explícito o `-` (entrada estándar). No hay opción de salida a archivo: el resultado va a la salida estándar. API: `build_ledger(doc)` y `build_ledger_bytes(raw)` (validan con FUNC-02 y construyen el libro); `analyze(doc)` construye el libro **sin validar** y es defensivo ante tipos inesperados.

Códigos de salida (la misma política `0/1/2/3/4` de FUNC-02, sin cambios): `0` entrada válida y libro construido (aunque haya advertencias o acciones pendientes; **no** significa informe aprobado); `1` solo con `--strict`: hay advertencias o acciones pendientes; `2` entrada inválida; `3` error de lectura o de uso; `4` error interno (sin traza ni datos de entrada).

## 3. Modelo

Cada elemento del documento es un registro con `id`, `kind` (`source`, `reference`, `data`, `derivation`, `claim`), `subtype`, `path` (p. ej. `$.data[0]`), `depends_on`, `used_by`, **`traceability_status`**, `status_reasons`, **`calculation_status`** y `upstream_count` (elementos distintos aguas arriba, transitivo). Las afirmaciones añaden `review_status`. `reference` es un puntero a un lugar de una fuente (`references[]` del contrato): el esquema no permite que una afirmación cite una fuente directamente, así que esa referencia directa a una fuente se expresa con `claim → reference → source`.

Relaciones (`relations`, de dependiente a dependencia): `data.source`, `reference.source`, `derivation.input` (con `position`), `claim.data`, `claim.reference`, `claim.derivation` y `claim.supports`. `used_by` es la inversa. El libro **no copia** textos de afirmaciones, localizadores ni títulos: solo identificadores, estados y las cifras de las derivaciones.

### Dos ejes separados

**Verificar la aritmética no es verificar la evidencia.** Recalcular una derivación comprueba que la operación es coherente con sus operandos *tal como se declararon*; no dice nada sobre si esos datos son ciertos ni sobre si la fuente dice lo que se declara. Por eso el resultado tiene dos ejes independientes:

- `traceability_status`: estado de la **cadena de evidencia** (fuente → dato → derivación → afirmación).
- `calculation_status`: estado de la **operación matemática**; solo las derivaciones lo tienen, el resto es `NOT_APPLICABLE`.

Un cálculo exacto no mejora la trazabilidad de nada, ni de la derivación ni de sus datos o afirmaciones; y una derivación con evidencia insuficiente sigue siéndolo aunque su cálculo coincida (`calculation_status: EXACT_MATCH`, `traceability_status: INSUFFICIENT`).

### Estados de trazabilidad

| Estado | Significado en este motor |
|---|---|
| `DECLARED` | La fuente está declarada. Su localizador **no se abre**: no hay nada aguas arriba que resolver. Solo las fuentes lo tienen. |
| `TRACEABLE` | La cadena de referencias se resuelve hasta una fuente declarada. **No** implica que el contenido sea cierto. Una derivación correctamente recalculada es `TRACEABLE`, igual que cualquier otra. |
| `VERIFIED` | **Reservado; no se asigna nunca.** Exigiría un mecanismo implementado para comprobar la evidencia (abrir y contrastar la fuente), que no existe. El recálculo no cuenta. |
| `INSUFFICIENT` | Respaldo insuficiente: afirmación sin apoyo o rechazada, dato sin fuente, fuente cuyo análisis interno está denegado, ciclo de apoyos, derivación no calculable (salvo `other`) o referencia no resuelta. |
| `CONFLICTING` | Contradicción **demostrable** (sección 5). |
| `PENDING` | Revisión humana pendiente (misma regla que `CLM-REVIEW-PENDING` de FUNC-02: afirmaciones `interpretation` o `recommendation` sin revisión confirmada). |

Propagación: el estado de un elemento es el más grave entre el suyo y el de sus dependencias, con la precedencia `CONFLICTING` > `INSUFFICIENT` > `PENDING`; si ninguno es un problema, vale el estado propio. Una afirmación confirmada por una persona **no** pasa a `VERIFIED`: la confirmación humana consta, pero el motor no puede comprobarla (`EVL-REVIEW-CONFIRMED-NOT-VERIFIED`). El estado de problema se informa como hallazgo solo en su causa raíz; los dependientes reciben un motivo en `status_reasons` (último párrafo de la sección 7). `upstream_count` permite ver cuánta cadena sostiene a un elemento; ningún elemento de ella tiene verificación de evidencia (`summary.evidence_verification.performed` es siempre `false`).

Los ciclos solo pueden darse entre afirmaciones (`supports`); se detectan con un algoritmo iterativo (sin recursión).

### Estados de cálculo (`calculation_status`)

| Estado | Significado |
|---|---|
| `EXACT_MATCH` | El resultado matemático coincide **exactamente** con el declarado (igualdad de `Decimal`, y el cálculo no tuvo que redondearse internamente). |
| `ROUNDED_MATCH` | No son iguales, pero el cálculo, redondeado a los decimales con que se declaró el resultado, coincide. **No** es una igualdad matemática: se informa con `EVL-CALC-ROUNDED-MATCH` (INFO, sin acción). |
| `MISMATCH` | Ni exacta ni por redondeo: diferencia real. Hallazgo `EVL-CALC-MISMATCH` y trazabilidad `CONFLICTING`. |
| `NOT_CALCULABLE` | No pudo calcularse (división por cero, unidades, aridad, entradas inválidas, base negativa, precisión) o la operación es `other`. El motivo está en `reason`. |
| `NOT_COMPARED` | Se calculó pero no hay `declared_result` con que compararlo. |
| `NOT_APPLICABLE` | El elemento no es una derivación. |

## 4. Derivaciones

### Orden de los operandos

El contrato no define el orden de `inputs`. **Convención de FUNC-03**, fija y positiva (la posición en `inputs`, tal cual): **no se infiere** de etiquetas, períodos, fechas ni del ejemplo, y no se corrige si parece invertida. Se informa en `conventions.operand_order` de cada resultado, y cada entrada de una derivación lleva su `role`.

| Operación | Orden de `inputs` | Roles |
|---|---|---|
| `sum` | todos los operandos, sin orden significativo | `operand` |
| `mean` | todos los operandos, sin orden significativo | `operand` |
| `delta` | `[referencia, actual]` | `reference`, `current` |
| `delta_pp` | `[referencia, actual]` | `reference`, `current` |
| `pct_change` | `[referencia, actual]` | `reference`, `current` |
| `ratio` | `[numerador, denominador]` | `numerator`, `denominator` |

Es una decisión del motor, no del contrato `report-input` v0.1 (que sigue sin modificarse). Hasta que el propietario la ratifique o el contrato la incorpore, `EVL-ORDER-CONVENTION` la recuerda en cada resultado con derivaciones.

### Operaciones

| `op` | Cálculo | Unidad del resultado | Condiciones |
|---|---|---|---|
| `sum` | Σ operandos | la común | ≥ 1 entrada |
| `mean` | Σ operandos / n | la común | ≥ 1 entrada |
| `delta` (resta, variación absoluta) | actual − referencia | la común | exactamente 2 |
| `pct_change` (variación porcentual) | (actual − referencia) / referencia × 100 | `%` | 2 entradas; referencia > 0 |
| `delta_pp` | actual − referencia | `pp` | 2 entradas; ambas con unidad `%` |
| `ratio` (división) | numerador / denominador | `adimensional` si las unidades coinciden; `A/B` si difieren; sin unidad si falta alguna | 2 entradas; denominador ≠ 0 |
| `other` | no recalculable | — | `NOT_CALCULABLE`, `EVL-CALC-NOT-RECALCULABLE` (INFO); trazabilidad `TRACEABLE` |

**Multiplicación: no soportada.** El contrato v0.1 no tiene una operación que la represente y `other` no es calculable; no se inventó una fórmula ni se modificó FUNC-02. Si hiciera falta, requiere ampliar el contrato con autorización.

Reglas para evitar resultados engañosos: solo entran datos con `role` `indicator` y valor numérico JSON (los textos como `"8,9"` **no** se interpretan; `true` no es número); unidades comparadas **exactamente** (tras normalizar espacios; `MUSD` ≠ `mUSD`), sin conversiones; unidades ausentes en solo algunas entradas → no se calcula; base cero o negativa en `pct_change`, división por cero, aridad incorrecta, entradas ausentes o de magnitud ≥ 10²⁵ → `NOT_CALCULABLE` con su código; ninguna se convierte en un valor.

### Precisión y redondeo

Se separan cinco cosas en cada derivación evaluada:

| Campo | Qué es |
|---|---|
| `computed` | Resultado matemático calculado, **mostrado** con hasta 12 decimales (`ROUND_HALF_UP`, sin ceros finales). |
| `declared` | Resultado declarado, tal cual. |
| `precision.declared_decimals` | Decimales con que se declaró (máx. 40). |
| `computed_rounded_for_comparison` | El calculado redondeado (`ROUND_HALF_UP`) a esos decimales. |
| `exact_match`, `rounded_match`, `calculation_status` | Igualdad matemática, igualdad tras redondear y el estado resultante. |

`difference` es calculado − declarado y `difference_after_rounding` es redondeado − declarado. Un valor no nulo nunca se muestra como `0`: si no cabe en los decimales mostrados se escribe en notación científica.

**Sin precisión artificial:** `precision.computed_exact` indica si `computed` es el valor completo. Si es `false`, el valor mostrado fue redondeado para serializar (`precision.computed_rounding: "ROUND_HALF_UP"`) y el cálculo interno tiene más dígitos (80 significativos). Ejemplo, `pct_change` de 84 a 91,5 declarado como `8.9`:

```text
computed: 8.928571428571 (redondeado a 12 decimales)   declared: 8.9
exact_match: false   rounded_match: true   → ROUNDED_MATCH
```

## 5. Contradicciones

Solo se declara una contradicción cuando se demuestra con los datos del propio documento:

1. **Datos:** misma etiqueta (sin distinguir mayúsculas ni espacios), mismo `period`, misma unidad, misma `kind` conocida (no `unknown`) y mismo `role`, con valores distintos (numéricos por valor, textos por contenido). Sin período, sin etiqueta o con `kind` desconocida **no** hay base para afirmar que es la misma magnitud. Períodos, unidades, naturalezas (`measured`/`estimated`…) o etiquetas distintas son diferencias legítimas.
2. **Derivaciones:** el resultado declarado no coincide con el recálculo.

No se comparan los textos de las afirmaciones entre sí.

## 6. Resultado

Objeto JSON determinista (sin fechas ni aleatoriedad; sin `float`): `engine`, `contract`, `status` (`ok` o `input_invalid`), `conventions` (orden de operandos y redondeo), `input_validation` (estructura, `delivery_readiness` copiada del validador con `approved: false`, y los errores si la entrada es inválida), `summary`, `elements`, `relations`, `derivations` (operandos con `role`, valor y unidad acotados, fórmula, `calculation_status`, `computed`, `declared`, `precision`, diferencias), `findings`, `traceability` (`by_status`, `counts_by_kind`) y `pending_actions` (los hallazgos con acción requerida). `summary` trae `by_traceability_status`, `by_calculation_status` y `evidence_verification` (siempre `performed: false`). Con entrada inválida: sin elementos ni cálculos y un único hallazgo `EVL-INPUT-INVALID`.

### Vínculos de resultado (`result_links`, CONTRACT-02) **[EXPERIMENTAL]**

Solo para entradas v0.2: el libro añade `result_links` (lista determinista con `derivation_id`, `data_id`, `operation`, `unit`, `period`, `inputs`, valor declarado, valor recalculado, `declared_from` — `linked_data`, `declared_result` o `both` —, `calculation_status` y estado de trazabilidad del dato). Si `declared_result` falta, el valor declarado es el del dato vinculado. El vínculo **no** entra en la propagación de trazabilidad (la lista es separada) y con entradas v0.1 el resultado del libro es idéntico al anterior.

## 7. Hallazgos

Misma forma que en FUNC-02 (`code`, `severity`, `path`, `message`, `action_required`) más `element_id`. Orden: severidad, `path`, `code`, `message`.

| Código | Sev. | Acción | Significado |
|---|---|---|---|
| `EVL-INPUT-INVALID` | ERROR | sí | Entrada inválida: no se calculó nada |
| `EVL-REF-UNRESOLVED` | WARNING | sí | Referencia inexistente o de tipo incorrecto (solo alcanzable con `analyze` sin validar) |
| `EVL-CYCLE` | WARNING | sí | Afirmación dentro de un ciclo de `supports` |
| `EVL-CLAIM-NO-SUPPORT` | WARNING | sí | Afirmación sin ningún respaldo |
| `EVL-CLAIM-REJECTED` | WARNING | sí | Afirmación rechazada en la revisión humana |
| `EVL-REVIEW-PENDING` | WARNING | sí | Afirmación pendiente de revisión humana |
| `EVL-SOURCE-DENIED` | WARNING | sí | Fuente con análisis interno denegado |
| `EVL-DATA-NO-SOURCE` | WARNING | sí | Dato sin fuente |
| `EVL-DATA-CONFLICT` | WARNING | sí | Datos de la misma magnitud y contexto con valores distintos |
| `EVL-CALC-MISMATCH` | WARNING | sí | Resultado declarado distinto del calculado (ni exacto ni por redondeo) |
| `EVL-CALC-ROUNDED-MATCH` | INFO | no | Coincidencia solo tras redondear a los decimales declarados |
| `EVL-CALC-DIV-ZERO` | WARNING | sí | División por cero |
| `EVL-CALC-UNITS` | WARNING | sí | Unidades incompatibles o ausentes |
| `EVL-CALC-ARITY` | WARNING | sí | Número de entradas incorrecto |
| `EVL-CALC-INPUT` | WARNING | sí | Entrada ausente, no numérica, no indicador o fuera de rango |
| `EVL-CALC-BASE` | WARNING | sí | Base negativa en variación porcentual |
| `EVL-CALC-ERROR` | WARNING | sí | No calculable con la precisión disponible |
| `EVL-CALC-NOT-RECALCULABLE` | INFO | no | Operación `other` |
| `EVL-CALC-NO-DECLARED` | INFO | no | Derivación sin resultado declarado |
| `EVL-NO-SOURCE-VERIFICATION` | INFO | no | Ninguna fuente se abrió ni comprobó: no hay verificación de evidencia |
| `EVL-CLAIM-TEXT-NOT-CHECKED` | INFO | no | Los textos de las afirmaciones no se comparan con las cifras |
| `EVL-ORDER-CONVENTION` | INFO | no | Convención del orden de los operandos (no definida por el contrato) |

Códigos que solo aparecen en `status_reasons`: `EVL-DEP-INSUFFICIENT`, `EVL-DEP-CONFLICTING`, `EVL-DEP-PENDING` (el estado viene de una dependencia) y `EVL-REVIEW-CONFIRMED-NOT-VERIFIED`.

## 8. Limitaciones

- No se abre ninguna fuente: **no hay verificación de evidencia** (`VERIFIED` queda reservado y sin asignar). Una coincidencia de cálculo prueba la aritmética, no la veracidad de las entradas.
- El orden de los operandos es una convención de FUNC-03 sin respaldo del contrato; el esquema no tiene multiplicación ni referencia directa de afirmación a fuente.
- Solo se detectan contradicciones entre datos estructurados con contexto completo; no se detectan en texto libre ni entre derivaciones con distinta forma pero igual significado.
- Sin conversión de unidades, de moneda ni de escalas.
- Verificado únicamente con Python 3.12.3 en Windows 11 (`tests/test_evidence_ledger.py`); otras versiones y sistemas: **NOT TESTED**. Sin validación técnica independiente. Mutaciones del motor ejecutadas durante el desarrollo no están versionadas (ver deuda H-8 de FUNC-02).
- Una coincidencia por redondeo depende de los decimales con que se declaró el resultado: `9` coincide con 8,93 a cero decimales. Es redondeo correcto, pero no igualdad; por eso es `ROUNDED_MATCH` y no `EXACT_MATCH`.
- Rendimiento medido solo con la prueba de escala (1000 datos, 1000 derivaciones, 1000 afirmaciones) dentro de los límites de FUNC-02.
