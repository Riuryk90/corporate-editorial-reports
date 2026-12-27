# Estados financieros en TXT

## Lo que el motor lee directamente
Un archivo por período (o por institución y período), con cabecera y tabla de cuentas separada por tabulador, `|` o `;`:

```
Institución: Banco Ficticio Cordillera
Código de institución: 099
Fecha de corte: 31/12/2025
Estado: Estado de situación financiera
Unidad: millones de pesos
Total de cuentas: 3
Relación: 1000000 = 1100000 + 1200000          (jerarquía declarada; también columna «Padre»)
Cuadratura: 1000000 = 2000000 + 3000000        (control de calidad)

Cuenta	Descripción	Monto
1000000	Total activos	8.090.000
1100000	Efectivo	812.400
1200000	Colocaciones	7.277.600
```
**Restas**: `Relación: 7000000 = 4000000 - 5000000 - 6000000` (una sola cuenta que suma). Muestra qué forma el resultado con `bridge`. **«Mejor»**: líneas `Menor es mejor: 5000000, 6000000` o `Mayor es mejor: …` (o una columna «Mejor» con `mayor`/`menor`). Sin ellas, ningún cambio se califica. Añade estas líneas solo con la confirmación de la persona, en una copia del archivo.

Reconoce institución y código, período, tipo de estado, unidad, códigos y montos (incluidos negativos entre paréntesis), recuento declarado, cuadraturas y relaciones declaradas que cuadran en todos los archivos. Cada monto queda anclado a su línea.

| Situación | Comportamiento |
|---|---|
| Relación declarada que no cuadra | aviso; no se descompone |
| Cuadratura que no se cumple, o menos cuentas que las declaradas | se detiene |
| Sin unidad declarada | se muestra «u.n.d.» y se avisa: **pregunta la unidad** |
| Unidades distintas entre archivos | se detiene (no convierte) |
| Los códigos sugieren una jerarquía no declarada | se informa como candidata; **pide confirmación** y añade `Relación:` |
| Instituciones distintas | comparación competitiva: pregunta cuál es la propia |

## Otros formatos (archivo de regulador sin cabecera, PDF, imagen)
No adivines columnas. Transcribe a un TXT anclado (`DATA-FORMATS.md`), pasa los originales con `--originals`, muestra la tabla a la persona y **pide confirmación**, incluido qué significa cada código. Con la confirmación, pon `"transcription_confirmed": true` en el plan. El motor comprueba que la cifra esté en la línea citada, no que sea de la cuenta correcta.

## Lo que no se hace
No se calculan ROE, ROA, eficiencia ni cuotas de mercado. Hay cifras declaradas, sus cambios, las composiciones declaradas que cuadran y, si se piden, cocientes aritméticos (`ratio`) sin definición normativa.
