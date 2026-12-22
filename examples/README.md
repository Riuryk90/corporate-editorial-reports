# examples

**[PROPUESTO]** Ejemplos sintéticos, siempre rotulados como ficticios. No contienen datos reales.

| Archivo | Qué es |
|---|---|
| `synthetic-report-input.json` | Entrada `report-input` v0.1 de una empresa ficticia (FUNC-02). Se valida con `tools/validate_input.py`. |
| `synthetic-evidence-output.json` | Resultado de `tools/evidence_ledger.py` sobre el archivo anterior (FUNC-03). Se genera con el motor y una prueba comprueba que coincide exactamente con su salida actual. |
| `synthetic-editorial-output.json` | Resultado de `tools/editorial_composer.py` sobre `synthetic-report-input.json`, sin directivas (FUNC-04). Se genera con el motor y una prueba comprueba que coincide byte a byte con su salida actual. |
| `synthetic-editorial-extended-input.json` | Escenario sintético integral (FUNC-04-R1) de una empresa ficticia: serie temporal, comparaciones categóricas, composición, indicadores comparativos, tabla ejecutiva y casos de evidencia. Entrada `report-input` v0.1 válida; **no** contiene directivas. |
| `synthetic-editorial-extended-directives.json` | Directivas del agente para el escenario integral (nivel de síntesis, densidad y polaridad de indicadores). No forman parte del contrato `report-input`. |
| `synthetic-editorial-extended-output.json` | Resultado de componer el escenario integral con sus directivas. Una prueba comprueba que coincide byte a byte con la salida actual del motor. |

Regenerar el resultado (la CLI no escribe archivos: se redirige la salida estándar):

```powershell
python -I -B -X utf8 tools/evidence_ledger.py examples/synthetic-report-input.json > examples/synthetic-evidence-output.json
```

En PowerShell 5.1 la redirección `>` escribe UTF-16 o añade BOM según el entorno; si el archivo regenerado difiere en bytes, generarlo desde `bash` o con `[IO.File]::WriteAllText(..., [Text.UTF8Encoding]::new($false))`. El archivo versionado usa UTF-8 sin BOM y saltos de línea LF.

El resultado de ejemplo muestra un `EXACT_MATCH` (`V-02`) y un `ROUNDED_MATCH` (`V-01`: 8,928571… declarado como 8,9), elementos `DECLARED` y `TRACEABLE` y afirmaciones `PENDING`; ningún elemento es `VERIFIED` (no hay verificación de evidencia). **No** cubre `MISMATCH`, contradicciones ni evidencia insuficiente: esos casos se ejercitan en `tests/test_evidence_ledger.py`.

Regenerar la composición editorial (misma advertencia sobre la redirección en PowerShell):

```powershell
python -I -B -X utf8 tools/editorial_composer.py examples/synthetic-report-input.json > examples/synthetic-editorial-output.json
```

Regenerar el escenario integral:

```powershell
python -I -B -X utf8 tools/editorial_composer.py --directives examples/synthetic-editorial-extended-directives.json examples/synthetic-editorial-extended-input.json > examples/synthetic-editorial-extended-output.json
```

El escenario integral propone cuatro visualizaciones (línea de 5 períodos, barras verticales de 5 categorías, barras horizontales de 6 y una composición proporcional), una tabla de cinco indicadores en el resumen ejecutivo que también aparece en la síntesis `executive`, cinco indicadores comparativos con significado favorable, desfavorable o desconocido **solo por directivas**, y casos de evidencia trazable, insuficiente, contradictoria, `EXACT_MATCH`, `ROUNDED_MATCH`, `MISMATCH` y afirmaciones pendientes de revisión. Todo es ficticio.

El primer resultado de ejemplo muestra el nivel de síntesis propuesto (`balanced`, desde `page_limit`, sin aprobar), cinco secciones con sus bloques, las dos variaciones con dirección matemática (`increase`, `decrease`) y significado `unknown` por falta de directiva de polaridad, las afirmaciones pendientes de revisión con su limitación, y las siete capas de preparación (entrega `pending_actions`; aprobación humana pendiente). **No** contiene ningún `chart_spec` (los datos del ejemplo no forman una serie ni una comparación estructuradas) y no ejercita directivas: esos casos los cubren el escenario integral y `tests/test_editorial_composer.py`.

## Ejemplos de FUNC-05 (HTML y plan de maquetación)

| Archivo | Qué es |
|---|---|
| `synthetic-extended-layout-plan.json` | Plan de maquetación (8 páginas, densidad `low`) del escenario integral, generado por `tools/report_build.py`. Una prueba comprueba que coincide byte a byte con la salida actual. |
| `synthetic-extended-report.html` | Informe HTML multipágina del mismo escenario (ficticio; rotulado «No aprobado»), en **modo lector** (el predeterminado desde FUNC-05.6). Una prueba comprueba que coincide byte a byte. Contiene las **cuatro figuras, pendientes de revisión semántica**. |

Regenerar ambos (la herramienta escribe en un directorio de salida vacío; luego se copian los dos archivos):

```powershell
python -I -B -X utf8 tools/report_build.py examples/synthetic-editorial-extended-input.json --directives examples/synthetic-editorial-extended-directives.json --out salida/html
Copy-Item salida/html/layout-plan.json examples/synthetic-extended-layout-plan.json
Copy-Item salida/html/report.html examples/synthetic-extended-report.html
```

`build-report.json` también se escribe en `salida/html`, pero no se versiona. No se versiona ningún PDF: Chromium incluye la fecha de creación, así que el PDF no es idéntico byte a byte; se genera con `tools/pdf_build.py` (ver `tools/README.md`). Todo es ficticio.

No añadir implementaciones funcionales definitivas sin autorización del propietario.

## Ejemplos de CONTRACT-02 **[EXPERIMENTAL]**

| Archivo | Contenido |
|---|---|
| `synthetic-editorial-extended-input-v02.json` | El escenario integral en `report-input` v0.2: dato `M-TOT` («Ingresos totales por segmento», 92,0 MUSD) vinculado a `T-01` con `result_data_id` (sin `declared_result`) y fechas de fuente tipadas (`date_kind: publication`) anteriores a la emisión. El original v0.1 no se modifica. |
| `synthetic-editorial-extended-output-v02.json` | Salida de FUNC-04 para ese documento (una prueba la compara byte a byte). |
| `synthetic-numeric-cases-input.json`, `synthetic-numeric-cases-directives.json` | Escenario sintético de cifras cercanas a cero, cero exacto, niveles negativos, precisiones distintas y símbolos (v0.1). |

Regenerar la salida v0.2: `python -I -B -X utf8 tools/editorial_composer.py --directives examples/synthetic-editorial-extended-directives.json examples/synthetic-editorial-extended-input-v02.json > examples/synthetic-editorial-extended-output-v02.json`.
