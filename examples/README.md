# examples

**[PROPUESTO]** Ejemplos sintéticos, siempre rotulados como ficticios. No contienen datos reales.

| Archivo | Qué es |
|---|---|
| `synthetic-report-input.json` | Entrada `report-input` v0.1 de una empresa ficticia (FUNC-02). Se valida con `tools/validate_input.py`. |
| `synthetic-evidence-output.json` | Resultado de `tools/evidence_ledger.py` sobre el archivo anterior (FUNC-03). Se genera con el motor y una prueba comprueba que coincide exactamente con su salida actual. |

Regenerar el resultado (la CLI no escribe archivos: se redirige la salida estándar):

```powershell
python -I -B -X utf8 tools/evidence_ledger.py examples/synthetic-report-input.json > examples/synthetic-evidence-output.json
```

En PowerShell 5.1 la redirección `>` escribe UTF-16 o añade BOM según el entorno; si el archivo regenerado difiere en bytes, generarlo desde `bash` o con `[IO.File]::WriteAllText(..., [Text.UTF8Encoding]::new($false))`. El archivo versionado usa UTF-8 sin BOM y saltos de línea LF.

El resultado de ejemplo muestra un `EXACT_MATCH` (`V-02`) y un `ROUNDED_MATCH` (`V-01`: 8,928571… declarado como 8,9), elementos `DECLARED` y `TRACEABLE` y afirmaciones `PENDING`; ningún elemento es `VERIFIED` (no hay verificación de evidencia). **No** cubre `MISMATCH`, contradicciones ni evidencia insuficiente: esos casos se ejercitan en `tests/test_evidence_ledger.py`.

No añadir implementaciones funcionales definitivas sin autorización del propietario.
