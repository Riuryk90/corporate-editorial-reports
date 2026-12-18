# tools

**[PROPUESTO]** Utilidades de desarrollo. Hoy hay dos herramientas preliminares (FUNC-02 y FUNC-03); el resto sigue **[NO IMPLEMENTADO]**.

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

No añadir implementaciones funcionales definitivas sin autorización del propietario.
