# tools

Motor de Community 1.0.0; el paquete de la Skill incluye los módulos declarados en `packaging/build_package.py`. Las secciones siguientes conservan la documentación por componente, con las marcas de estado con que se construyeron.

**[PROPUESTO]** Utilidades de desarrollo. Hoy hay tres herramientas preliminares de contrato, evidencia y composición (FUNC-02, FUNC-03 y FUNC-04) y seis módulos de maquetación y PDF (FUNC-05); el resto sigue **[NO IMPLEMENTADO]**.

## `validate_input.py` — validador de `report-input` v0.1 **[PROPUESTO]**

Valida un documento JSON del contrato [`report-input`](../docs/CONTRACT.md) y emite hallazgos con `code`, `severity` (`INFO`/`WARNING`/`ERROR`), `path`, `message` y `action_required`. Determinista, de **solo lectura** y con **solo biblioteca estándar** de Python.

```powershell
python -I -B -X utf8 tools/validate_input.py examples/synthetic-report-input.json
python -I -B -X utf8 tools/validate_input.py --format json examples/synthetic-report-input.json
python -I -B -X utf8 tools/validate_input.py --strict examples/synthetic-report-input.json
python -I -B -X utf8 tools/validate_input.py --print-schema
```

- Entrada: un archivo explícito, o `-` para la entrada estándar. **No** acepta rutas de salida: nunca escribe archivos.
- Códigos de salida (política B):

  | Código | Significado |
  |---|---|
  | `0` | Entrada estructuralmente válida, aunque haya `WARNING` o acciones pendientes. **No significa que el informe esté aprobado.** |
  | `1` | Solo con `--strict`: entrada válida, pero con `WARNING` o hallazgos con `action_required`. |
  | `2` | Entrada inválida (errores de estructura, referencias o límites). |
  | `3` | Error de lectura o de uso (archivo ilegible, argumentos incorrectos). |
  | `4` | Error interno del validador: es un defecto. No se muestran trazas ni datos de entrada. |

  `--strict` no cambia el contenido ni la estructura del resultado JSON. Un agente debe leer `delivery_readiness` y `findings`, no inferir el estado solo del código de salida.
- Límites: 1 MiB, profundidad 32, 1000 elementos por arreglo, 20 000 caracteres por cadena, 100 000 nodos.
- No abre los localizadores de fuentes, no usa la red, no ejecuta contenido del JSON y no recalcula cifras.
- Verificado con Python 3.12.3. Otras versiones: **NOT TESTED**.
- «Estructura válida» **no** significa «informe aprobado»: la preparación para entrega es un estado aparte y la aprobación es siempre humana.

## `evidence_ledger.py` — libro de evidencia y trazabilidad **[PROPUESTO]**

Consume un documento `report-input` v0.1 (lo valida primero con `validate_input.py`, sin modificarlo) y devuelve un JSON determinista con el libro de evidencia: elementos (`source`, `reference`, `data`, `derivation`, `claim`), relaciones, derivaciones **recalculadas con `Decimal`**, dos ejes de estado **separados**: `traceability_status` (`DECLARED`, `TRACEABLE`, `INSUFFICIENT`, `CONFLICTING`, `PENDING`; `VERIFIED` queda reservado y no se asigna) y `calculation_status` (`EXACT_MATCH`, `ROUNDED_MATCH`, `MISMATCH`, `NOT_CALCULABLE`, `NOT_COMPARED`, `NOT_APPLICABLE`), más hallazgos y acciones pendientes. Solo biblioteca estándar; de **solo lectura**; sin red; no abre localizadores. Especificación en [`docs/EVIDENCE_LEDGER.md`](../docs/EVIDENCE_LEDGER.md).

```powershell
python -I -B -X utf8 tools/evidence_ledger.py examples/synthetic-report-input.json
python -I -B -X utf8 tools/evidence_ledger.py --format text examples/synthetic-report-input.json
python -I -B -X utf8 tools/evidence_ledger.py --strict examples/synthetic-report-input.json
```

- Entrada: un archivo explícito o `-`. **No** hay opción de salida a archivo: el resultado va a la salida estándar.
- Códigos de salida: los mismos `0/1/2/3/4` de `validate_input.py`. `0` = entrada válida y libro construido (**no** significa informe aprobado); `1` solo con `--strict` si hay advertencias o acciones pendientes; `2` entrada inválida (resultado controlado, sin cálculos); `3` lectura o uso; `4` error interno.
- Operaciones recalculables: `sum`, `mean`, `delta`, `pct_change`, `delta_pp`, `ratio`. **No hay multiplicación** (el contrato no la representa). `other` no es recalculable. Orden de operandos (convención de FUNC-03, no del contrato; se informa en `conventions`): `delta`, `delta_pp`, `pct_change` = `[referencia, actual]`; `ratio` = `[numerador, denominador]`; `sum` y `mean` sin orden.
- **Recalcular no es verificar la evidencia:** ningún elemento es `VERIFIED`. Una coincidencia exacta (`EXACT_MATCH`) no es lo mismo que una coincidencia por redondeo (`ROUNDED_MATCH`), y ninguna de las dos eleva la trazabilidad.
- Verificado con Python 3.12.3 en Windows 11. Otras versiones y sistemas: **NOT TESTED**. Sin validación técnica independiente.

## `editorial_composer.py` — motor de composición editorial **[PROPUESTO]**

Consume un documento `report-input` v0.1 (lo valida con `validate_input.py` y construye el libro con `evidence_ledger.py`, por importación y sin modificarlos) y devuelve un JSON determinista `report-semantic` v0.1: secciones y bloques semánticos (`heading`, `paragraph`, `bullet_list`, `metric`, `metric_group`, `table`, `chart_spec`, `finding`, `recommendation`, `callout`, `note`, `methodology`, `source_reference`), con prioridad, referencias al libro de evidencia y limitaciones. Propone un nivel de síntesis (`executive`, `balanced`, `detailed`; nunca aprobado) y una densidad como intención; separa la dirección matemática de una variación de su significado favorable o desfavorable, que **solo** sale de una directiva del agente; propone visualizaciones solo a partir de relaciones estructuradas, con una **política de ejes por tipo de gráfico** (barras y barras apiladas con base cero sin truncar; líneas con base cero o rango ajustado identificado; gráficos proporcionales sin ejes; métricas y tablas sin propiedades de ejes) y sin decidir límites visuales; selecciona **tablas por relevancia y tamaño**, sin que el nivel de síntesis prohíba ningún tipo de bloque, y registra cada omisión con su motivo, su evidencia y la condición para recuperarla; y separa siete capas de preparación (nunca marca `approved: true`). Especificación en [`docs/EDITORIAL_COMPOSITION.md`](../docs/EDITORIAL_COMPOSITION.md).

```powershell
python -I -B -X utf8 tools/editorial_composer.py examples/synthetic-report-input.json
python -I -B -X utf8 tools/editorial_composer.py --format text examples/synthetic-report-input.json
python -I -B -X utf8 tools/editorial_composer.py --directives directivas.json examples/synthetic-report-input.json
python -I -B -X utf8 tools/editorial_composer.py --strict examples/synthetic-report-input.json
```

- Entrada: un archivo explícito o `-`; `--directives` es un archivo JSON opcional del agente (nivel de síntesis, densidad y polaridad de indicadores). **No** hay opción de salida a archivo.
- Códigos de salida: los mismos `0/1/2/3/4`. `0` = composición realizada (**no** significa informe aprobado); `1` solo con `--strict` si hay advertencias o acciones pendientes; `2` entrada o directivas inválidas (no se compone nada); `3` lectura o uso; `4` error interno.
- **No redacta, no resume, no verifica evidencia y no renderiza**: no genera HTML ni PDF ni elige motor. No usa red ni servicios externos; solo biblioteca estándar; de solo lectura; no abre localizadores. Los textos fijos del motor están solo en español.
- Umbrales de síntesis y reglas de visualización: heurísticas preliminares **[PROPUESTO]**.
- Verificado con Python 3.12.3 en Windows 11. Otras versiones y sistemas: **NOT TESTED**. Sin validación técnica independiente.

## FUNC-05 — del JSON al PDF **[PROPUESTO]** · preliminar

Seis módulos nuevos (FUNC-05.1 y FUNC-05.2) completan la cadena. **No modifican** `validate_input.py`, `evidence_ledger.py` ni `editorial_composer.py`: `report_build.py` los invoca como subprocesos.

```text
report-input (JSON)
  → validate_input.py        FUNC-02  valida la estructura
  → evidence_ledger.py       FUNC-03  libro de evidencia y recálculos
  → editorial_composer.py    FUNC-04  modelo semántico report-semantic v0.1
  → layout_plan.py           FUNC-05.1  plan de páginas (presupuesto de espacio por página)
  → layout_html.py           FUNC-05.1  un único HTML con CSS y SVG embebidos
  → pdf_build.py             FUNC-05.2  PDF con el Edge ya instalado + comprobaciones
  → pdf_inspect.py           FUNC-05.2  lectura mínima del PDF para esas comprobaciones
```

| Archivo | Propósito |
|---|---|
| `number_format.py` | Formato numérico es-CL (coma decimal, negativos entre paréntesis, unidad siempre explícita). Solo presentación, con `Decimal`; nunca cambia valores. |
| `number_policy.py` | **FUNC-05.6 [EXPERIMENTAL].** Política numérica de presentación: decimales por familia de unidad (valores iniciales **revisables**), series y tablas con los mismos decimales, variaciones con «+» y «−», valores cercanos a cero con signo inequívoco, unidades que no se parten y lectura del archivo `--presentation`. Solo presentación: nunca cambia ni redondea los valores almacenados. |
| `layout_plan.py` | Función pura `build_plan(semantic)`: reparte secciones y bloques en páginas con un presupuesto de espacio provisional por página; geometría de figuras compartida con `layout_html.py`. Informa `LAY-OVERFLOW-STATIC` (ERROR) si una sección o el índice no caben; no recorta nada en silencio. |
| `layout_html.py` | Función pura `render_html(semantic, plan)`: HTML multipágina determinista, sin scripts ni recursos externos. Copia los textos tal cual, nunca calcula cifras nuevas y nunca presenta el informe como aprobado. Cada figura muestra su período, el aviso de eje no nulo (si procede) y el estado de cálculo de su total tal como lo entrega el modelo. |
| `report_build.py` | Orquestador JSON → HTML. Escribe solo `layout-plan.json`, `report.html` y `build-report.json` dentro de `--out` (directorio nuevo o vacío). |
| `pdf_build.py` | HTML → PDF con el Edge instalado (modo headless, sin red). Escribe solo `report.pdf` y `pdf-report.json` dentro de `--out`, con resultados PASS/FAIL/BLOCKED/NOT_TESTED/N/A y su carácter bloqueante o no. |
| `identity.py` | **ID-01 [EXPERIMENTAL].** Contrato `corporate-identity` v0.1: valida un perfil de identidad corporativa (colores, logotipo PNG/SVG restringido, tipografía del catálogo, tratamiento de marca), resuelve tokens con procedencia (`explicit`/`default`/`derived`), mide el contraste y aplica alternativas seguras sin alterar en silencio el color suministrado. Solo biblioteca estándar; no accede a la red. CLI: `identity.py PERFIL.json` (salidas `0` válido, `2` inválido, `3` lectura/uso, `4` interno) y `--print-schema`. Ver `docs/CORPORATE_IDENTITY.md`. |
| `pdf_inspect.py` | Inspector de solo lectura del subconjunto de PDF que produce Edge/Chromium (tamaño de página, texto con posición, fuentes, metadatos). No es un lector de PDF general. |

**ID-01 [EXPERIMENTAL].** `report_build.py --identity PERFIL.json` aplica un perfil de identidad corporativa **independiente** (no es `report-input`, ni las directivas, ni `--presentation`): solo cambia la apariencia (la identidad no llega a FUNC-02/03/04). Sin perfil, o con `{}`, el HTML es idéntico byte a byte al del motor anterior. Un perfil inválido termina con salida `2` y `status: invalid_identity`, sin escribir nada. `build-report.json` añade `identity`, `inputs.identity_sha256`, `semantic_sha256` y los resultados `BLD-IDENTITY` y `BLD-IDENTITY-CONTRAST`. `pdf_build.py` añade `PDF-IDENTITY-FONTS` y conoce las licencias de las familias del catálogo. Detalle en `docs/CORPORATE_IDENTITY.md`.

**FUNC-05.6 [EXPERIMENTAL].** `report_build.py --presentation ARCHIVO.json` acepta un archivo de **presentación** (no es el contrato `report-input` ni las directivas de FUNC-04) con: `mode` (`reader` por defecto, sin códigos internos; o `audit`), `decimals.by_unit` / `decimals.by_metric` (enteros 0–8), `unit_families`, `issue_date`, `version` y `footer_text` (opcionales; **nunca** se usa la fecha de compilación). Claves desconocidas: aviso y se ignoran; archivo inválido: salida `3` sin escribir nada. Los textos que provienen de FUNC-04 (limitaciones, metodología) conservan sus códigos también en modo lector.

Generar un informe de ejemplo (`--out` debe estar vacío o no existir; cada salida va a un directorio distinto):

```powershell
python -I -B -X utf8 tools/report_build.py examples/synthetic-editorial-extended-input.json --directives examples/synthetic-editorial-extended-directives.json --out salida/html
python -I -B -X utf8 tools/pdf_build.py salida/html/report.html --plan salida/html/layout-plan.json --out salida/pdf --repeat
```

- Códigos de salida de `report_build.py`: `0` HTML generado (**no** significa aprobado); `1` solo con `--strict`; `2` entrada inválida o no maquetable (no se escribe nada); `3` lectura o uso; `4` error interno.
- Códigos de salida de `pdf_build.py`: `0` PDF generado sin fallos bloqueantes (**no** significa aprobado); `1` fallos bloqueantes (el PDF se escribe para inspeccionarlo) o, con `--strict`, cualquier FAIL; `2` HTML que no es un informe de FUNC-05.1; `3` lectura, uso o Edge no encontrado (variable `REPORT_EDGE` para indicar `msedge.exe`); `4` error interno.
- `--repeat` imprime dos veces y compara el contenido de las páginas (el PDF no es idéntico byte a byte: Chromium escribe la fecha de creación). El HTML sí es determinista.
- Estado de las **cuatro figuras** del escenario sintético: **[PENDIENTE DE EVIDENCIA]**, pendientes de revisión semántica humana. Que se rendericen y pasen las comprobaciones **no** las aprueba, y ningún componente marca un informe como aprobado.

### Limitaciones conocidas (FUNC-05)

- **A4 estricto:** Edge imprime 595,92 × 841,92 pt, no 595,28 × 841,89 pt. La comprobación `PDF-A4-STRICT` falla (no bloqueante); `PDF-A4-TOLERANCE` acepta 1 pt de diferencia, tolerancia **provisional**.
- **Índices extensos:** el índice ocupa una sola página; con unas 17 secciones de título corto (menos si los títulos son largos) el plan informa `LAY-OVERFLOW-STATIC` y no genera el informe. El límite sale de una medición con Edge, no de una norma.
- **Presupuesto de páginas provisional:** los costes y los factores por densidad se calibraron con un escenario sintético y casos derivados. Otros contenidos, idiomas o fuentes: **NOT TESTED**. Una sección que no cabe en una página se avisa, no se divide.
- **Cobertura parcial del detector de desbordamiento:** `PDF-OVERFLOW` solo ve texto que cruza el borde del cuerpo. El contenido que queda por completo fuera de la página no se emite al PDF; ese caso lo detectan `PDF-TEXT-CONSERVED`, `PDF-NUMBERS-CONSERVED` y `PDF-BLOCKS` (bloqueantes). Las figuras no se miden dentro del PDF (solapamientos de etiquetas en barras verticales con muchas categorías: **NOT TESTED**).
- **Fuentes:** el HTML pide Noto Sans y Noto Serif por nombre de familia, con respaldo DejaVu; el repositorio no contiene ni redistribuye archivos de fuente. El PDF incrusta subconjuntos de las fuentes del sistema donde se imprime. La licencia (OFL 1.1) se leyó de la tabla de nombres del archivo local; sin verificación jurídica ni independiente. Antes de distribuir PDF hay que confirmar la licencia de las fuentes usadas.
- **Accesibilidad:** el PDF sale etiquetado (*tagged*), con idioma `es-CL`, título y enlaces internos. **No** se evalúan PDF/UA, el orden de lectura ni lectores de pantalla (`PDF-A11Y`: NOT TESTED); tampoco contraste, impresión real (`PDF-PRINT`) ni otros visores (`PDF-OTHER-VIEWERS`).
- **Plataforma:** solo Windows 11, Python 3.12.3 y Edge 159. Otras plataformas y versiones: **NOT TESTED**. Sin validación técnica independiente.
- **Alcance:** los textos fijos están solo en español; las figuras del escenario sintético no enlazan una fuente concreta porque el modelo no la entrega.

No añadir implementaciones funcionales definitivas sin autorización del propietario.

## `date_check.py` y fechas de emisión — **CONTRACT-02 [EXPERIMENTAL]**

`date_check.py` (`check_dates(doc, issue_date)`) compara las fechas de las fuentes con la **fecha de emisión explícita** de la presentación (`issue_date_iso`, AAAA-MM-DD; `issue_date` es solo el texto mostrado y se usa para la comprobación únicamente si ya tiene formato AAAA-MM-DD). Nunca usa la fecha de compilación ni modifica las fechas de las fuentes. Códigos: `DAT-ACCESS-AFTER-ISSUE` y `DAT-PUBLICATION-AFTER-ISSUE` (WARNING), `DAT-DATE-AMBIGUOUS` (WARNING: documento v0.1, fecha sin tipo o de tipo `other` posterior a la emisión), `DAT-COVERAGE-AFTER-ISSUE` y `DAT-PERIOD-AFTER-ISSUE` (INFO); una proyección posterior a la emisión no es hallazgo. `report_build.py` incluye `date_checks` (`N/A`, `PASS`, `INFO`, `WARNINGS`) en `build-report.json` y, con `--strict`, un `WARNINGS` falla. Sin fecha de emisión explícita el resultado es `N/A`.

## `integrity.py` — integridad de extremo a extremo **[EXPERIMENTAL]** (CER-MACRO-02)

| Control | Cuándo | Detecta | No detecta |
|---|---|---|---|
| `BLD-CONSERVATION` (`report_build.py`) | siempre, antes de entregar | El texto visible no conserva el modelo o la entrada: cifras, signos, unidades, períodos, etiquetas, estados, advertencias, totales, filas, páginas. Con diferencias: `status: integrity_failed`, exit 1 | Geometría (alturas de barras); rótulos fijos del motor cambiados en el código |
| `PDF-INTEGRITY` (`pdf_build.py`) | si hay `build-report.json` junto al HTML | HTML o plan cambiados o sustituidos tras la construcción: exit 1, **sin PDF** (`status: rejected_integrity`) | Que también se reescriba el informe de construcción. Sin ese archivo queda `NOT_TESTED` (`--require-integrity` lo rechaza) |
| `integrity.py verify` | después de generar | Re-deriva desde las entradas y compara HTML, plan, PDF y sus informes; detecta manipulación o intercambio entre etapas | Quien altere a la vez código, entradas y verificador |

```
python -I -B -X utf8 tools/report_build.py ENTRADA.json --out DIR
python -I -B -X utf8 tools/pdf_build.py DIR/report.html --plan DIR/layout-plan.json --out DIR/pdf
python -I -B -X utf8 tools/integrity.py verify DIR ENTRADA.json --pdf-dir DIR/pdf
```

`verify` recibe las mismas opciones que `report_build.py` (`--directives`, `--presentation`, `--identity`, `--editorial`, `--photos`,
`--benchmark`). Exit 0 sin diferencias, 1 con diferencias, 3 lectura o uso, 4 error interno. No verifica la veracidad de las fuentes
ni aprueba informes.

## Precisión contextual y avisos de figuras **[EXPERIMENTAL]** (CER-MACRO-02; sin ratificar)

- Presentación (opt-in): `{"precision": "contextual"}`. Añade decimales a todo el grupo comparable solo cuando el redondeo estándar
  igualaría cifras distintas o las llevaría a un límite (0; 100 en %). Nunca supera los decimales significativos, ni 2 más que la
  política, ni 6. La predeterminada (`standard`) no cambia; anota las coincidencias en `presentation.precision_notes`.
- `build-report.json` → `advisories`: `CHT-SCALE-DISPARITY`, `CHT-CONFIRM-COMPARABLE`, `CHT-TOTAL-UNLINKED`. Son avisos para una
  persona; no cambian la salida.
- Benchmark: las diferencias entre porcentajes se presentan en pp (con la variación relativa rotulada); sin base positiva no se
  calcula variación relativa; se indica cuántas entradas no tienen fuente.

## Selector adaptativo y coherencia **[EXPERIMENTAL]** (CER-MACRO-04; sin ratificar)

- `report_build.py --editorial candidate-c-adaptive` elige tarjeta, banda, tabla o gráfico por bloque (`selector.py`), con
  decisiones explicadas en `build-report.json` → `selection`. `classic` sigue siendo el predeterminado.
- `--selection archivo.json` (solo con ese estilo): `strategic`, `cards`, `components`, `cover` (`light`/`dark`), `min_pt` (8).
- En ese estilo la precisión protege siempre los valores límite y los decimales que escribe el texto.
- `build-report.json` → `coherence` (`coherence.py`): título, propósito, período, entidad y secciones. Solo avisa y pregunta.

## `question_report.py` — informe comparativo por preguntas **[EXPERIMENTAL]**

Solicitud en texto y datos de dos períodos o de una serie (TXT, CSV, XLSX, DOCX, JSON) → A4 o carta horizontal, una pregunta por página, sobre las
mismas etapas de validación, evidencia y composición semántica. Ver `docs/QUESTION_REPORT.md` (módulos `request_brief.py`,
`inputs.py`, `txt_intake.py`, `pageplan.py`, `premium.py`, `charts.py` y `photo_library.py`).

## Informe redactado por el agente **[EXPERIMENTAL]** (CER-MACRO-06)

`question_report.py --facts` y `--plan`: ver `docs/QUESTION_REPORT.md`. Módulos: `statements.py` (estados financieros TXT),
`facts.py` (hoja de hechos), `narrative.py`, `assertions.py` y `claims_check.py` (reglas sobre la redacción), `compose.py` (composiciones),
`planned.py` (orquestación, revisión y verificación). Pruebas: `tests/test_planned.py`.

CER-FINAL-VALIDATION añade `stats_core.py`, `series.py`, `claims_stats.py` y `charts_series.py` (series y estadística;
`tests/test_stats_core.py`, `tests/test_series.py`). El paquete se arma con `packaging/build_package.py`.

CER-MACRO-07 añade `claims.py` (afirmaciones que el motor calcula y redacta) y `variants.py` (selección medida entre
composiciones alternativas). Pruebas: `tests/test_claims.py`. Un informe redactado se reproduce con `--verify` solo con la
versión del motor que lo generó.

CER-MACRO-08 añade `review.py` (control semántico de dos canales, hoja de revisión y decisiones versionadas; opción
`--approvals`) y sube el plan redactado a la versión 0.2 (incompatible con 0.1). Pruebas: `tests/test_semantic_gate.py`.

CER-MACRO-08-R1 añade la revisión diferencial (`--review-notes`), la matriz `coverage`, la implicación ejecutiva
(`implication`), la preferencia fotográfica (`--photography`) y los gráficos de dos barras por fila. El paquete de la Skill
no incluye `report_build.py`: ese motor no aplica el control semántico.
