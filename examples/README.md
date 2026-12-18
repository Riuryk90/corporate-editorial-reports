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

No añadir implementaciones funcionales definitivas sin autorización del propietario.
