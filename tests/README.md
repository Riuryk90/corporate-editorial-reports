# tests

**[PROPUESTO]** Pruebas y QA. Resultados solo como PASS/FAIL/BLOCKED/NOT TESTED/N/A. Hoy solo existe la suite de FUNC-02; el resto de la QA sigue **[NO IMPLEMENTADO]**.

## `test_validate_input.py` — pruebas del validador `report-input` v0.1

Solo biblioteca estándar (`unittest`). Todos los documentos de prueba se construyen en memoria con datos **sintéticos**; los únicos archivos que se crean viven en un directorio temporal del sistema y se borran al terminar. Las pruebas no usan la red (se bloquea con simulaciones) y comprueban que el archivo de entrada no se modifica.

Ejecutar desde la raíz del repositorio, sin generar bytecode:

```powershell
python -I -B -X utf8 -m unittest discover -s tests -v
```

Cobertura: ejemplo válido, JSON mal formado, campos obligatorios, tipos, identificadores duplicados, referencias inexistentes, idioma, procedencia y permisos de fuentes, confidencialidad, PDF sin motor, opcionales omitidos, determinismo, entrada maliciosa tratada como dato, ausencia de red, archivo de entrada intacto, límites (profundidad, incluido el borde exacto, tamaño, nodos, números inválidos), coherencia de esquema y CLI. Desde FUNC-02-R2 también: tipos inesperados en los campos de H-1 y mutación de tipo de cada campo del ejemplo (sin excepciones), caracteres Unicode sustitutos en claves y referencias (texto y JSON), error interno con código `4` sin traza ni datos, y la política de códigos de salida `0/1/2/3/4` con y sin `--strict`.

- Estas pruebas verifican **reglas estructurales** del contrato, no la veracidad de ningún informe ni la seguridad absoluta del validador (ver limitaciones en [`docs/CONTRACT.md`](../docs/CONTRACT.md)).
- Verificado solo con Python 3.12.3. Una de las pruebas usa `sys.stdlib_module_names`, que exige Python 3.10 o superior. Cualquier otra versión es **NOT TESTED** hasta ejecutarla.

No añadir implementaciones funcionales definitivas sin autorización del propietario.
