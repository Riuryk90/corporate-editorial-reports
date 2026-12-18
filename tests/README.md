# tests

**[PROPUESTO]** Pruebas y QA. Resultados solo como PASS/FAIL/BLOCKED/NOT TESTED/N/A. Hoy existen las suites de FUNC-02 y FUNC-03; el resto de la QA sigue **[NO IMPLEMENTADO]**.

## `test_validate_input.py` — pruebas del validador `report-input` v0.1

Solo biblioteca estándar (`unittest`). Todos los documentos de prueba se construyen en memoria con datos **sintéticos**; los únicos archivos que se crean viven en un directorio temporal del sistema y se borran al terminar. Las pruebas no usan la red (se bloquea con simulaciones) y comprueban que el archivo de entrada no se modifica.

Ejecutar desde la raíz del repositorio, sin generar bytecode:

```powershell
python -I -B -X utf8 -m unittest discover -s tests -v
```

Cobertura: ejemplo válido, JSON mal formado, campos obligatorios, tipos, identificadores duplicados, referencias inexistentes, idioma, procedencia y permisos de fuentes, confidencialidad, PDF sin motor, opcionales omitidos, determinismo, entrada maliciosa tratada como dato, ausencia de red, archivo de entrada intacto, límites (profundidad, incluido el borde exacto, tamaño, nodos, números inválidos), coherencia de esquema y CLI. Desde FUNC-02-R2 también: tipos inesperados en los campos de H-1 y mutación de tipo de cada campo del ejemplo (sin excepciones), caracteres Unicode sustitutos en claves y referencias (texto y JSON), error interno con código `4` sin traza ni datos, y la política de códigos de salida `0/1/2/3/4` con y sin `--strict`.

- Estas pruebas verifican **reglas estructurales** del contrato, no la veracidad de ningún informe ni la seguridad absoluta del validador (ver limitaciones en [`docs/CONTRACT.md`](../docs/CONTRACT.md)).
- Verificado solo con Python 3.12.3. Una de las pruebas usa `sys.stdlib_module_names`, que exige Python 3.10 o superior. Cualquier otra versión es **NOT TESTED** hasta ejecutarla.

## `test_evidence_ledger.py` — pruebas del libro de evidencia (FUNC-03)

Solo biblioteca estándar (`unittest`), documentos sintéticos construidos en memoria y la misma disciplina que la suite de FUNC-02 (sin red, entrada intacta, sin bytecode). Se ejecuta con el mismo comando `discover`; la suite completa suma las pruebas de ambos componentes.

Cobertura: ejemplo sintético y su resultado almacenado (debe coincidir **exactamente** con el motor), trazabilidad directa e indirecta, dependencias múltiples y precedencia de estados, referencias inexistentes (resultado controlado y modo defensivo), ciclos (autociclo, de 2 y de 3, dependientes y cadena de 5000 sin recursión), separación entre `traceability_status` y `calculation_status` (ningún elemento es `VERIFIED`; el cálculo no mejora la trazabilidad; `NOT_APPLICABLE` fuera de las derivaciones), `EXACT_MATCH` frente a `ROUNDED_MATCH` frente a `MISMATCH`, `NOT_CALCULABLE` y `NOT_COMPARED`, resultados parciales, convención del orden de operandos (posicional, no inferida de etiquetas ni períodos), evidencia insuficiente, contradicciones reales frente a diferencias legítimas, las seis operaciones, `Decimal` frente a `float`, división por cero, base negativa, unidades incompatibles o ausentes, valores ausentes o no numéricos, redondeo `ROUND_HALF_UP`, precisión mostrada y diferencias no nulas, determinismo (en proceso y entre procesos con distintas semillas de *hash*), JSON serializable sin `float`, cadenas hostiles tratadas como datos, 500+ mutaciones de tipo sin excepciones, escala dentro de los límites de FUNC-02, ausencia de red, localizadores nunca abiertos, solo biblioteca estándar, integración con el validador (entrada inválida sin cálculos, significado de la preparación para entrega intacto, entrada no modificada), CLI y códigos de salida, y coherencia entre `docs/EVIDENCE_LEDGER.md` y el catálogo de hallazgos.

- Verifican **reglas de cálculo y trazabilidad** sobre datos sintéticos, no la veracidad de ningún informe.
- Verificado solo con Python 3.12.3 en Windows 11; otras versiones y sistemas: **NOT TESTED**.

No añadir implementaciones funcionales definitivas sin autorización del propietario.
