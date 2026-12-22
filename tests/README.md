# tests

**[PROPUESTO]** Pruebas y QA. Resultados solo como PASS/FAIL/BLOCKED/NOT TESTED/N/A. Hoy existen las suites de FUNC-02, FUNC-03, FUNC-04 y FUNC-05; el resto de la QA sigue **[NO IMPLEMENTADO]**.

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

## `test_editorial_composer.py` — pruebas del motor de composición editorial (FUNC-04)

Solo biblioteca estándar (`unittest`), documentos sintéticos construidos en memoria y la misma disciplina que las suites anteriores (sin red, entrada intacta, sin bytecode). Se ejecuta con el mismo comando `discover`; la suite completa suma las de FUNC-02, FUNC-03 y FUNC-04.

Cobertura: composición del ejemplo sintético y su resultado almacenado (debe coincidir **byte a byte** con el motor y con la CLI), entrada inválida y directivas inválidas sin composición, tratamiento de la evidencia (trazable no es verificado; `EXACT_MATCH`, `ROUNDED_MATCH`, `MISMATCH`, `NOT_CALCULABLE`, `NOT_COMPARED` y operación `other`; evidencia insuficiente presentada como hipótesis, contradictoria como controvertida, pendiente de revisión, confirmada y rechazada), niveles de síntesis (umbrales, anidamiento, nada se pierde sin registro, advertencias y limitaciones en todos los niveles, nunca aprobado), densidad como intención, selección de visualizaciones (líneas, barras, composición, tabla, ausencia de gráfico por falta de unidad, de puntos o por datos contradictorios, sin series inventadas), dirección matemática frente a significado contextual (favorable y desfavorable para aumento y descenso, neutro, desconocido, nunca deducido de palabras clave, polaridad heredada solo si coincide, significado retenido sin evidencia), contenido no inventado (texto de afirmaciones idéntico al de entrada, cifras solo de la entrada o del libro, localizadores nunca copiados), estructura (orden estable, identificadores únicos y reproducibles, los 13 tipos de bloque, independencia del orden de claves), capas de preparación (nunca `approved: true`), directivas, determinismo (en proceso y entre procesos con distintas semillas de *hash*), cadenas hostiles tratadas como datos, mutaciones de tipo sin excepciones, escala, ausencia de red, solo biblioteca estándar, CLI y códigos de salida, y coherencia entre `docs/EDITORIAL_COMPOSITION.md` y los catálogos `CMP-`, `LMT-`, `CHT-` y `TBL-`.

Desde FUNC-04-R1 también: política de ejes por tipo de gráfico (barras y barras apiladas con base cero sin truncar, valores negativos, composición absoluta y porcentual, líneas con rango adaptable identificado, proporcionales y métricas/tablas sin propiedades de ejes, autochequeo de coherencia), selección de tablas por relevancia y tamaño (tabla breve en síntesis ejecutiva y equilibrada, tabla extensa solo en `detailed` sin recortar filas, omisiones con motivo, evidencia, limitaciones y condición de recuperación, datos contradictorios nunca mostrados como valor) y el escenario sintético integral (validez de la entrada, directivas, salida reproducible byte a byte, significado favorable, desfavorable y desconocido solo por directivas, estados de evidencia y cálculo, precisión decimal, referencias válidas de las cuatro visualizaciones, exclusión de datos contradictorios, independencia del renderizador).

- Verifican **reglas de composición** sobre datos sintéticos, no la calidad editorial de ningún informe ni la veracidad de su contenido.
- Verificado solo con Python 3.12.3 en Windows 11; otras versiones y sistemas: **NOT TESTED**.

## Pruebas de FUNC-05 (maquetación y PDF) **[PROPUESTO]** · preliminar

Seis suites y una fixture compartida. Solo biblioteca estándar (`unittest`), contenido sintético ficticio, sin red. Se ejecutan con el mismo comando `discover`; la suite completa suma hoy **857 pruebas** (778 de la línea base más 79 de ID-01: 68 iniciales y 11 de ID-01-C sobre el acento en `restrained`): 686 de la línea base (413 de FUNC-02/03/04 y 273 de FUNC-05, incluidas las de FUNC-05.6) y 92 nuevas de CONTRACT-02 y las correcciones D-01…D-05 (cifra por archivo en la tabla inferior; algunas pruebas de los archivos existentes se ajustaron).

| Archivo | Pruebas | Qué cubre |
|---|---|---|
| `test_number_format.py` | 13 | Formato es-CL: separadores, negativos entre paréntesis, unidad aparte, sin `float`, cadenas inválidas. |
| `test_layout_plan.py` | 44 | Plan de páginas: cobertura de bloques, absorción de títulos de figura, presupuesto único por página y escala por densidad (monótonos), geometría y coste de figuras, límite del índice, determinismo, entradas rechazadas. |
| `test_number_policy.py` | 20 | Política numérica de presentación (FUNC-05.6): familias de unidad, redondeo `ROUND_HALF_UP` con `Decimal`, signos de variación, cercano a cero, unidades íntegras, archivo de presentación válido/inválido. |
| `test_layout_html.py` | 81 | HTML: oráculos de aceptación (cifras, unidades, totales, estados de evidencia, figuras, avisos) con **controles negativos** que deben detectar la alteración; período, aviso de eje y estado de cálculo visibles en cada figura; escape de contenido hostil (sin elementos ni atributos activos) y etiquetas «Ref.»/«Nota» sin separarse de su primer dato; HTML de oro comparado byte a byte. |
| `test_report_build.py` | 33 | Orquestador JSON → HTML: archivos escritos, códigos de salida, `--out`, `--strict`, entrada inválida sin escritura. |
| `test_pdf_inspect.py` | 22 | Inspector de PDF sobre PDF generados en memoria; rechazo de lo que no entiende, incluidas estructuras malformadas (árbol de páginas cíclico, referencias inexistentes, MediaBox no numérica). |
| `test_pdf_build.py` | 60 | HTML → PDF con Edge: 8 páginas en las tres densidades, tamaño de página, fuentes, conservación de texto y cifras, casos límite, controles negativos (incluido sobre-presupuesto de página), limpieza del perfil temporal de Edge (con simulacro, sin Edge) y CLI. |
| `test_identity.py` | 79 | **ID-01 [EXPERIMENTAL].** (Incluye la regresión del acento explícito en `restrained`, ID-01-C.) Contrato estricto (claves desconocidas, colores inválidos, colores semánticos bloqueados, JSON estricto, esquema sincronizado), procedencia, contraste y alternativas seguras (política `fallback`/`strict`), logotipos válidos y maliciosos (rutas, formatos, PNG corrupto/APNG, SVG activo), tipografía (catálogo, no disponible, glifos), compatibilidad byte a byte sin identidad, invariancia del contenido y del modelo semántico entre perfiles, determinismo y CLI integrada. Una prueba de enlace simbólico se omite si el sistema no permite crearlos (NOT TESTED). |
| `_pdf_fixture.py` | — | Ayuda compartida (no es una prueba): imprime el HTML de oro una sola vez por proceso. |

- Las pruebas que imprimen PDF requieren Edge instalado; sin él **se omiten** y se informan como omitidas (NOT TESTED), nunca como PASS. Pueden indicar la ruta con la variable `REPORT_EDGE`.
- Los HTML y plan de oro de `examples/` se comparan byte a byte con la salida actual de `report_build.py`.
- Un control negativo es una prueba que altera a propósito el contenido y exige que el oráculo falle; sirve para comprobar que el oráculo no es decorativo.
- Verifican **reglas de maquetación y conservación de contenido** sobre datos sintéticos, no la calidad editorial ni la aprobación semántica de las cuatro figuras, que siguen **[PENDIENTE DE EVIDENCIA]**.
- Verificado solo con Python 3.12.3, Edge 159 y Windows 11; otras versiones y sistemas: **NOT TESTED**.

No añadir implementaciones funcionales definitivas sin autorización del propietario.

## Pruebas de CONTRACT-02 y correcciones D-01…D-05 **[EXPERIMENTAL]**

| Archivo | Pruebas | Qué cubre |
|---|---|---|
| `test_contract_v02.py` | 43 | Validador v0.1/v0.2 (códigos `LNK-*`, `CTR-FIELD-FROM-V02`), libro (`result_links`, v0.1 sin cambios), AUD-006 (total vinculado, sin vínculo, vínculo inválido, coincidencia numérica accidental, total parcial, subtotales, derivaciones encadenadas, períodos y unidades distintos, categorías duplicadas, componentes en secciones distintas, `MISMATCH`, histórico v0.1) y la salida v0.2 byte a byte. |
| `test_date_check.py` | 16 | Comprobación cronológica (D-01): acceso, publicación, cobertura, proyección, ambigüedad v0.1, sin fecha de emisión explícita. |
| `test_corrections.py` | 32 | Modo lector sin códigos ni ids (D-02), notas de figuras (SEM-09), tablas sin «exactos» y aviso de redondeo (D-03), estados de polaridad (D-04) y escenario numérico/símbolos (D-05). |

Los controles negativos por mutación (19 mutaciones, todas detectadas) están en `experiments/contract-02/` (local, fuera de Git).
