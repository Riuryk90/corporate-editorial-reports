# tools

**[PROPUESTO]** Utilidades de desarrollo. Hoy hay una sola herramienta preliminar (FUNC-02); el resto sigue **[NO IMPLEMENTADO]**.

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

No añadir implementaciones funcionales definitivas sin autorización del propietario.
