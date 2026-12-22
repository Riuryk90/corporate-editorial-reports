# Contrato de entrada `report-input` v0.1

**Estado: [PROPUESTO] — preliminar (FUNC-02).** No es la arquitectura definitiva ni está aprobado por el propietario. Puede cambiar sin compatibilidad hacia atrás. Todo el contenido de ejemplo es **sintético y ficticio**.

## 1. Qué es y qué no es

- Es la **representación interna** (JSON) que el agente construye progresivamente a partir de los documentos y la instrucción natural de una persona. La persona **no** rellena este esquema a mano.
- Es **independiente del motor PDF**: no selecciona ni nombra ningún motor, y no renderiza nada.
- **No** implementa el agente, la extracción de documentos, el motor editorial, el HTML ni el PDF **[NO IMPLEMENTADO]**.
- **No** abre ni descarga fuentes: el validador inspecciona únicamente el JSON recibido.
- **No** prueba la veracidad de las afirmaciones ni la fiabilidad de las fuentes, y **no** aprueba informes.

Archivos relacionados: `schemas/report-input.schema.json`, `examples/synthetic-report-input.json`, `tools/validate_input.py`, `tests/test_validate_input.py`.

## 2. Contrato mínimo

Obligatorios: **cuatro campos de primer nivel** (`schema_version`, `report`, `request`, `sources`), con `report.id` y `request.instructions` dentro de ellos, **más el idioma**, que tiene valor por defecto. El esquema JSON declara `required` solo para los cuatro primeros; `locale.language` no es obligatorio porque su ausencia se resuelve con `es` y se informa:

| Campo | Significado |
|---|---|
| `schema_version` | Debe ser `"0.1"`. |
| `report.id` | Identificador estable del informe. |
| `request.instructions` | Instrucción natural **original** de la persona (no se reescribe). |
| `sources[]` | Fuentes disponibles (puede ser `[]`, con aviso `SRC-EMPTY`). Cada fuente exige `id` y `locator`. |
| `locale.language` | Idioma BCP 47. **Por defecto `es`**: si falta, se aplica el valor y se informa (`CTR-DEFAULT-LANGUAGE`). |

Opcionales: título, audiencia, objetivo, organización, período, confidencialidad, preferencias visuales, secciones sugeridas, datos estructurados, afirmaciones y referencias, derivaciones, formatos solicitados, restricciones y decisiones. **No se exige** que la persona entregue afirmaciones, cálculos, títulos, secciones ni evidencia.

Convenciones: claves técnicas en inglés; mensajes y documentación de usuario en español; identificadores `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`; fechas `AAAA-MM-DD`. Los campos desconocidos no son error: se ignoran con aviso `STR-UNKNOWN-FIELD`.

## 3. Qué puede inferir el agente y qué exige confirmación

Cada campo del esquema lleva `x-agent-policy`. **Faltar información nunca se convierte en información inventada.**

| Nivel | Significado | Campos (ejemplos) |
|---|---|---|
| `user` | Lo aporta la persona; el agente no lo inventa. | `request.instructions`, `sources[].locator`, `outputs.formats`, `constraints.page_limit`, `constraints.must_include` |
| `infer` | El agente puede completarlo sin confirmación. | `schema_version`, `report.id`, `locale.language`, `sources[].id`, `sources[].kind`, `data[].role`, ids de colecciones, `decisions[].path` |
| `propose` | El agente puede **proponerlo**; requiere confirmación. | `report.title`, `report.audience`, `report.purpose`, `report.period`, `sources[].provenance`, `sources[].date`, `data[]`, `claims[]`, `derivations[]`, `suggested_sections[]`, `visual_preferences` |
| `confirm` | **Nunca se asume**; confirmación humana explícita aunque el agente la sugiera. | `report.confidentiality`, `sources[].permissions.*`, `sources[].usage_basis`, `sources[].sensitivity`, `claims[].review_status`, `constraints.assumptions`, `decisions[].status` |

La lista completa y vigente está en el esquema (`x-agent-policy`) y en `FIELD_POLICY` de `tools/validate_input.py`. Los valores por defecto aplicados se informan siempre como `INFO` (`CTR-DEFAULT-*`) y en `defaults_applied` del resultado.

## 4. Fuentes y permisos

Por fuente se registra, cuando se conoce: `id`, `kind`, `title`, `locator`, `provenance` (`publisher`/`author`/`origin`), `date`, `retrieved_at`, `usage_basis`, `sensitivity` y `permissions`. Los permisos se separan en **tres niveles** (`granted` / `denied` / `unknown`, por defecto `unknown`):

1. `internal_analysis` — lectura y análisis interno autorizado.
2. `excerpt_inclusion` — incorporar fragmentos al informe.
3. `redistribution` — redistribución o publicación.

**Tener un documento no concede permiso de redistribución**: si no consta, se informa (`SRC-PERM-REDIST`, `SRC-PERM-EXCERPT`) y no se asume. Los localizadores **no se abren**.

## 5. Evidencia y cifras (opcional)

- `data[]`, `references[]`, `derivations[]`, `claims[]` son opcionales. Cuando están presentes se validan identificadores únicos (en **todo** el contrato) y referencias existentes **del tipo correcto**.
- Una afirmación (`claims[]`) tiene tipo `fact`/`inference`/`interpretation`/`recommendation`/`unknown` (por defecto `unknown`) y estado de revisión humana (`pending`/`confirmed`/`rejected`, por defecto `pending`).
- **Qué afirmaciones generan `CLM-REVIEW-PENDING`:** solo las de tipo `interpretation` y `recommendation` cuyo `review_status` siga en `pending` (o ausente). **No** lo generan `fact`, `inference` ni `unknown`, aunque su estado por defecto sea `pending`: para ellas el contrato no exige revisión humana previa en esta versión. Es una decisión de diseño preliminar, no una garantía de revisión. `CLM-NO-EVIDENCE` (afirmación sin datos, referencias, derivaciones ni apoyo) sí se aplica a **todos** los tipos.
- El validador **no** demuestra la verdad de una afirmación. Solo avisa de afirmaciones sin apoyo (`CLM-NO-EVIDENCE`) o pendientes de revisión humana (`CLM-REVIEW-PENDING`).
- No toda cifra es un indicador financiero: `data[].role` distingue `indicator` de `date`, `version`, `identifier`, `ordinal`, `reference` y `other`. Las advertencias de unidad y de valor no numérico solo se aplican a `indicator`.
- Las derivaciones (`delta`, `delta_pp`, `pct_change`, `sum`, `ratio`, `mean`, `other`) se **declaran**, no se recalculan. Se comprueban aridad y unidades homogéneas. El recálculo y la trazabilidad profunda quedan **reservados a FUNC-03 [NO IMPLEMENTADO]**.

## 6. Salidas

`outputs.formats` admite `html` y `pdf` como **intención**; no se renderiza nada. Si no se declara, se asume `html` (`CTR-DEFAULT-FORMATS`).

- Si se pide PDF y no hay motor seleccionado: hallazgo `INFO` `OUT-PDF-NO-ENGINE`; la capacidad `pdf` queda `no_engine_selected` (solicitada). **No invalida el contrato.**
- Si se pide HTML: `INFO` `OUT-HTML-NOT-IMPLEMENTED` (capacidad `not_implemented`).
- La selección de motor es una decisión futura y no forma parte de este contrato.

## 7. Hallazgos, severidades y capas

Cada hallazgo tiene: `code` (identificador estable), `severity`, `path` (ubicación en el JSON, p. ej. `$.sources[0].provenance`), `message` (en español) y `action_required` (booleano). Orden estable: severidad (`ERROR`, `WARNING`, `INFO`), luego `path`, `code` y `message`.

| Severidad | Uso |
|---|---|
| `ERROR` | Estructura inválida, tipos erróneos, IDs duplicados, referencias rotas, límites excedidos, período invertido. |
| `WARNING` | Datos incompletos, procedencia insuficiente, confidencialidad no declarada, decisiones pendientes. **Una advertencia nunca se convierte automáticamente en error.** |
| `INFO` | Valores por defecto aplicados, opcionales omitidos, capacidades aún no evaluadas. |

Capas de validación: **estructura** (`STR-*`, `LIM-*`), **referencias** (`ID-*`, `REF-*`), **coherencia básica** (`COH-*`), **advertencias y decisiones pendientes** (el resto).

| Código | Capa | Severidad | Acción |
|---|---|---|---|
| `STR-ENCODING`, `STR-JSON`, `STR-JSON-VALUE`, `STR-JSON-CONSTANT`, `STR-DUP-KEY`, `STR-ROOT-TYPE`, `STR-MISSING`, `STR-TYPE`, `STR-ENUM`, `STR-FORMAT`, `STR-VALUE`, `STR-NUMBER`, `STR-VERSION` | estructura | ERROR | sí |
| `STR-UNKNOWN-FIELD` | estructura | WARNING | no |
| `LIM-SIZE`, `LIM-DEPTH`, `LIM-ARRAY`, `LIM-STRING`, `LIM-NODES` | estructura | ERROR | sí |
| `ID-DUPLICATE`, `REF-BROKEN`, `REF-KIND` | referencias | ERROR | sí |
| `COH-PERIOD-ORDER` | coherencia | ERROR | sí |
| `COH-CONFIDENTIALITY`, `COH-DERIVATION-ARITY`, `COH-UNIT-MISMATCH`, `COH-DENIED-SOURCE` | coherencia | WARNING | sí |
| `CTR-CONFIDENTIALITY-MISSING`, `SRC-EMPTY`, `SRC-PROVENANCE`, `SRC-PERM-ANALYSIS`, `SRC-PERM-DENIED`, `SRC-BASIS`, `CLM-NO-EVIDENCE`, `CLM-REVIEW-PENDING`, `DEC-PENDING` | advertencias | WARNING | sí |
| `SRC-DATE`, `DAT-UNIT`, `DAT-SOURCE`, `DAT-NOT-NUMERIC`, `DEC-PATH-UNRESOLVED`, `OUT-DUPLICATE-FORMAT` | advertencias | WARNING | no |
| `CTR-DEFAULT-LANGUAGE`, `CTR-DEFAULT-FORMATS`, `CTR-DEFAULT-ITEMS`, `CTR-OPTIONAL-OMITTED`, `SRC-LOCATORS-NOT-RESOLVED`, `SRC-PERM-EXCERPT`, `SRC-PERM-REDIST`, `DER-NOT-RECALCULATED`, `OUT-PDF-NO-ENGINE`, `OUT-HTML-NOT-IMPLEMENTED` | advertencias | INFO | no |

Los mensajes de error sobre contenido del usuario muestran solo identificadores acotados (40 caracteres, sin caracteres de control) y nunca reproducen textos largos, para no filtrar contenido sensible.

## 8. Validez estructural frente a preparación para entrega

Son **dos cosas distintas**:

- `structure.valid`: no hay hallazgos `ERROR`.
- `delivery_readiness.state`: `not_evaluable` (hay errores), `pending_actions` (hay hallazgos con `action_required`) o `pending_human_approval` (sin acciones pendientes; **solo** queda la aprobación humana). `delivery_readiness.approved` es **siempre `false`**: el validador no aprueba informes, no verifica la veracidad de las afirmaciones ni la fiabilidad de las fuentes.

Códigos de salida de la CLI (política B):

| Código | Significado |
|---|---|
| `0` | Estructuralmente válida, aunque existan `WARNING` o acciones pendientes. **Un `0` no significa que el informe esté aprobado.** |
| `1` | Solo con `--strict`: válida pero con `WARNING` o hallazgos con `action_required`. |
| `2` | Entrada inválida. |
| `3` | Error de lectura o de uso. |
| `4` | Error interno del validador (defecto): sin trazas ni datos de entrada. |

`--strict` no altera la estructura del resultado JSON. La validez estructural (`structure.valid`) y la preparación para entrega (`delivery_readiness`) siguen siendo conceptos separados; para conocer la segunda hay que leer el resultado, no el código de salida.

## 9. Qué comprueba el esquema y qué comprueba el validador

| Comprobación | Esquema JSON | Validador Python |
|---|:-:|:-:|
| Tipos, obligatorios, enumeraciones, patrones, fechas, mínimos, longitudes máximas | sí | sí |
| Campos desconocidos (aviso) | no (permitidos) | sí |
| Identificadores únicos en todo el contrato | no | sí |
| Referencias existentes y del tipo correcto | no | sí |
| Fechas reales (p. ej. `2026-02-30`) y orden del período | parcial (patrón) | sí |
| Sensibilidad frente a confidencialidad, aridad y unidades de derivaciones | no | sí |
| Procedencia, permisos, base de uso, evidencia, decisiones pendientes | no | sí |
| Valores por defecto, capacidades de salida, preparación para entrega | no | sí |
| Claves repetidas, constantes `NaN`/`Infinity`, UTF-8, tamaño, profundidad, nodos | no | sí |

El esquema se **genera** desde la misma especificación que usa el validador; una prueba falla si el archivo se desincroniza.

## 10. Limitaciones verificadas y no verificadas

- Límites: 1 MiB, profundidad 32, 1000 elementos por arreglo, 20 000 caracteres por cadena, 100 000 nodos.
- El validador es de solo lectura y no usa la red ni ejecuta contenido (verificado con pruebas que bloquean red, procesos, `eval`/`exec` y `open`). Eso **no es una garantía de seguridad absoluta**: no se auditó el intérprete, el sistema operativo ni el lector JSON de la biblioteca estándar.
- La carga del JSON usa la biblioteca estándar, que construye el documento completo en memoria; los límites de tamaño y profundidad se comprueban **antes** del análisis, pero el consumo de memoria dentro del límite de 1 MiB no se midió.
- Comprobación de profundidad previa al análisis: aproxima los niveles contando `{`/`[` fuera de cadenas; un JSON inválido puede ser rechazado por este límite antes que por su error de sintaxis.
- Ante tipos inesperados (listas o diccionarios donde se espera una cadena) y ante caracteres Unicode sustitutos aislados (`U+D800`–`U+DFFF`), el validador emite hallazgos estructurados y la salida se escapa de forma segura; una excepción inesperada se informa con el código `4`, sin traza. Verificado con 3167 mutaciones de tipo sobre el ejemplo (0 excepciones) y con pruebas de CLI; no es una garantía de ausencia de otros defectos.
- Se probó solo con Python 3.12.3 en Windows 11. Otras versiones y otros sistemas: **NOT TESTED**.
- La coherencia semántica (veracidad, cálculos, fiabilidad de fuentes, licencias) **no** se evalúa. El recálculo y la trazabilidad profunda pertenecen a FUNC-03.
- Pruebas con datos de fuentes reales, documentos reales o volúmenes grandes: **NOT TESTED**.

## 11. Cómo ejecutar

```powershell
python -I -B -X utf8 tools/validate_input.py examples/synthetic-report-input.json
python -I -B -X utf8 tools/validate_input.py --strict examples/synthetic-report-input.json
python -I -B -X utf8 -m unittest discover -s tests -v
```

Contenido bajo revisión: FUNC-02 no ha sido aprobado ni versionado por el propietario.

## 12. Versión 0.2 (CONTRACT-02)

**Estado:** diseño **[APROBADO]** por el propietario (CONTRACT-02-C, 2026-12-21), incluidos los campos opcionales `derivations[].result_data_id` y `sources[].date_kind`, la compatibilidad obligatoria con v0.1 y la prohibición de inferir relaciones. La implementación es preliminar, sin validación independiente. Probado solo con Python 3.12.3 en Windows 11.

`report-input` v0.2 es una extensión **aditiva y opcional** de v0.1. Un documento v0.1 sigue siendo válido, se valida con las reglas de v0.1 y su salida del validador y del libro de evidencia es idéntica byte a byte a la de antes (comprobado, ver `experiments/contract-02/COMPATIBILITY-REPORT.md`). No hay migración obligatoria ni reinterpretación silenciosa: la versión declarada en `schema_version` decide la especificación (`0.1` o `0.2`; cualquier otra: `STR-VERSION`).

| Campo nuevo | Dónde | Significado |
|---|---|---|
| `result_data_id` | `derivations[]` | Id del dato (`data[]`) que es el **resultado declarado** de la derivación. Único por dato. El vínculo vive en la derivación, no en el dato. |
| `date_kind` | `sources[]` | Qué significa `date`: `publication`, `coverage_end`, `projection` u `other` (comprobación cronológica, `tools/date_check.py`). |

Si `declared_result` falta, el valor declarado es el del dato vinculado. Si ambos existen deben coincidir (`LNK-RESULT-VALUE`).

| Código | Severidad | Condición |
|---|---|---|
| `LNK-RESULT-SELF` | ERROR | El dato vinculado es una entrada de la propia derivación. |
| `LNK-RESULT-DUPLICATE` | ERROR | El mismo dato es resultado de dos derivaciones. |
| `LNK-RESULT-ROLE` / `LNK-RESULT-NOT-NUMERIC` | ERROR | El dato no es un indicador numérico. |
| `LNK-RESULT-UNIT` | ERROR | Unidad del dato distinta a la de las entradas (`sum`, `mean`, `delta`). |
| `LNK-RESULT-VALUE` | ERROR | `declared_result` distinto del valor del dato. |
| `LNK-RESULT-CYCLE` | ERROR | El resultado de una derivación es entrada de otra que lo produce (ciclo). |
| `LNK-RESULT-PERIOD` | WARNING | Período del dato distinto al de las entradas. |
| `REF-BROKEN`, `REF-KIND` | ERROR | El id no existe o no es un dato. |
| `CTR-FIELD-FROM-V02` | WARNING | Campo v0.2 en un documento v0.1: se ignora. |

Los vínculos **nunca** se infieren (ni por valor numérico, ni por nombre, período o proximidad). El esquema `schemas/report-input-v0.2.schema.json` se genera desde la misma especificación (`validate_input.schema_text("0.2")`); una prueba falla si el archivo se desincroniza. `--print-schema` imprime el de v0.1. `report-semantic` sigue en v0.1 (solo campos aditivos). Un vínculo válido **no** verifica la fuente ni el cálculo: trazabilidad ≠ verificación.
