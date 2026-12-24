# Series y estadística

Con **tres períodos o más** el motor conserva la serie completa. La comparación principal sigue siendo un par de períodos (por defecto, el último frente al mismo período del año anterior si la serie es mensual, trimestral o semestral; si no, frente al anterior) y la serie se analiza aparte. Puede elegirse el par con `"compare": ["T1 2025", "T4 2025"]` en `--brief`.

`facts.json` → `analisis_estadistico` dice, para **estos** datos:
- `aplicables`: qué puede pedirse en `claims` y la frase que saldría;
- `no_aplicables`: qué no, y por qué (dilo si la persona lo preguntó).

Pide solo lo que responda una pregunta del informe. Nada de esto demuestra causas.

## Operaciones (`claims`)

| `op` | Parámetros | Qué calcula | Se abstiene si |
|---|---|---|---|
| `series` `what:"cumulative"` | `indicator`, `entity?` | cambio entre el primer y el último período | — |
| `series` `cagr` | ídem | tasa anual compuesta (no es el promedio de las variaciones) | porcentajes; un año o menos; valores no positivos |
| `series` `yoy` | ídem | frente al mismo período del año anterior | no existe ese período |
| `series` `streak` | ídem | pasos consecutivos en una dirección | huecos o cambios de sentido |
| `series` `trend` | ídem | pendiente de mínimos cuadrados; Mann–Kendall (p < 0,05) **solo** con un supuesto declarado por una persona, sin dependencia detectada, sin huecos y con 50 períodos o más | menos de 5 períodos; sin eso, solo descripción. Con más de 60 períodos y sin valores repetidos se abstiene entera |
| `series` `peak` · `low` · `average` · `moving_average` · `acceleration` | ídem | extremos, promedio, media móvil, cambio de ritmo | promedio de porcentajes; aceleración con estacionalidad |
| `series` `anomaly` | ídem | cambios inusuales (z modificado con MAD, umbral 3,5) | menos de 8 cambios; MAD cero o del tamaño del redondeo |
| `series` con `total` | `indicator`, `total`, `what` | la serie **proporción** `indicator`/`total` (puntualidad, resueltos en plazo…), sin redondear | no es parte del total |
| `between` | `indicator`, `from`, `to`, `per?` | las cifras de dos períodos concretos; con `per`, proporción (si es parte) o cociente por unidad («por cada mil») | el período no está; unidades que no se dividen |
| `series` `seasonality` | ídem | mismo máximo o mínimo en todos los años completos, sin tendencia | menos de 3 años completos |
| `forecast` | `indicator`, `entity?`, `horizon?` | proyección de referencia elegida fuera de muestra, con su error | menos de 8 períodos; horizonte largo |
| `scenario` | ídem | repetir la mayor, la media y la menor variación observada | historia insuficiente |
| `relation` | `indicator`, `per`, `total?`, `entity?` (con `total`, `per` entra como proporción) | Pearson y Spearman en niveles y en cambios; si hay estacionalidad, cambios interanuales. No informa valor p | menos de 8 pares; si la variación está en uno o dos pasos, no concluye; la identidad aritmética exige unidades que la expliquen y conciliación período a período |
| `rate` | `success`, `total`, `reference?`, `sample?` | dos proporciones y su diferencia en pp; con `sample` **y** el supuesto declarado por una persona, z o Fisher e intervalo de Newcombe | no son recuentos en la misma unidad; base nula o negativa; éxitos fuera de 0…total |
| `decompose` | `total`, `volume`, `price` | volumen × precio (volumen al precio inicial); el factor de escala sale solo de las unidades declaradas | la identidad no cuadra dentro del redondeo (tope 0,5 %); escala o moneda ambiguas; volumen o precio nulos o negativos |
| `distribution` `what:"median"\|"quartiles"` | `indicator` | posición entre las entidades | pocas entidades |
| `concentration` | `indicator` | peso de la mayor y de las tres mayores | no es repartible (porcentajes) |
| `outlier` | `indicator` | entidad atípica entre las comparadas | pocas entidades o sin dispersión |

**Cantidad o proporción.** «Entregas a tiempo» es una cantidad; «puntualidad» es una proporción. Si el texto habla de la proporción, pide `series`, `between` o `relation` con `total`: la relación puede ser muy distinta.

**Tendencia con valores dependientes.** Se miran los residuos de la recta: retardos 1, 2 y estacional (|r| > 2/√n), los demás hasta un horizonte largo con límite corregido (Bonferroni) y la prueba de Ljung–Box. Con cualquier señal, con huecos o con menos de 50 períodos, la frase da la pendiente y declara que no hay valor p fiable, aunque exista una declaración. Es un criterio del proyecto: no detectar dependencia no prueba independencia, un ciclo débil puede pasar y a veces se bloquea una serie que sí era independiente. No añadas un valor p por tu cuenta.

**Unidades y escalas.** Escribe la escala completa: «miles de USD», «millones de pesos». `M$`, `MUSD`, `billones` y `$` sin moneda no se interpretan, y los cálculos que dependen de la escala se abstienen. Nunca se deduce una potencia de diez a partir de las cifras. Porcentajes, `pp` y puntos básicos se comparan por diferencia, no con una variación en %.

**Notas de cálculo.** Bajo cada página, el motor imprime solo las cifras que la frase no basta para contar: coeficientes, pasos usados, el paso del que dependen, la proporción en % y pp de un cociente entre parte y total y los tres decimales de un cociente «por cada mil». Salen aunque redactes una lectura propia sobre la afirmación, y también cuando el cálculo solo apoya (`basis`) un titular. No las repitas ni las parafrasees.

**Un coeficiente que depende de un paso.** Si al quitar un solo paso cambia mucho, la frase lo dice y da el valor sin él: no lo presentes como asociación ni como su ausencia.

**Intervalos.** `rate` compara proporciones; solo puede añadir intervalo y prueba con `"sample": "independent"`, unidad de casos (casos, pedidos, personas…), cifras enteras **y** la declaración humana descrita abajo. `sample` por sí solo no habilita nada. Ponlo únicamente si la persona dice que son una muestra de casos independientes: un recuento completo no tiene error de muestreo, y «miles» no es un tamaño de muestra.

## Supuestos que solo una persona puede declarar
El motor no puede comprobar que las observaciones (o los casos) sean independientes. Sin declaración entrega la descripción: pendiente, proporciones y diferencia en pp, sin valor p, intervalo ni «significativo».

1. `review.html` muestra la sección «Supuestos que solo una persona puede declarar» con cada cálculo que la admite.
2. La persona escribe población, unidad de observación o ensayo y fuente del supuesto, marca la casilla y exporta `decisiones.json`.
3. Se reconstruye con `--approvals decisiones.json`; la frase cambia y ese texto vuelve a quedar pendiente de revisión.

La declaración queda ligada a la operación, los indicadores y entidades, los períodos, las cifras, las unidades, el título de la fuente y el contenido de **todos** los archivos de entrada: si cambia cualquiera de ellos, deja de valer (`REVIEW-DECLARATION`) y hay que volver a declarar. Las declaraciones exportadas por una versión anterior no se aplican. Declarar no demuestra que el supuesto sea cierto, y la hoja y el informe lo dicen. **Nunca la rellenes tú ni la deduzcas de los datos.**

**Reconciliar porcentajes.** Todo cociente se calcula sin redondear; la hoja muestra los operandos. Recalcular con las cifras ya redondeadas puede dar otro decimal.

Las palabras «tendencia», «racha» o «estacional» en prosa libre exigen una afirmación verificada citada en el mismo texto. «Seguirá», «se espera» o «en adelante» no se admiten fuera de una hipótesis. Una proyección se marca como **proyección condicionada** en la hoja de revisión: nunca es un hecho.

## Gráficos de serie (`chart`)

| `chart` | Datos | Nota |
|---|---|---|
| `series` | 1 indicador; `entities?` (hasta 4: `["E0","E1"]`); `total?`; `highlight?` (`["Abril 2025","Mayo 2025"]`) | línea en el tiempo, sin suavizar; un período ausente corta la línea. `total` dibuja la proporción; `highlight` marca dos períodos con sus cifras y la diferencia |
| `forecast` | 1 indicador; `horizon?` | observado continuo, proyectado discontinuo y hueco; sin bandas |
| `scenario` | 1 indicador; `horizon?` | tres trayectorias condicionadas |
| `sparks` | 2 a 8 indicadores | mini series, cada una con su escala (se declara) |

Ancho mínimo 120 mm: no caben junto a una foto lateral. El eje parte de cero cuando no aplasta la serie; si no, el gráfico dice «Escala acotada». Hay líneas de referencia cuando no todas las cifras caben escritas bajo su punto.

## Límites
- Dos observaciones describen una variación, no una tendencia.
- Las pruebas estadísticas suponen observaciones independientes; en series temporales esa hipótesis suele ser débil. Sin declaración humana no se informa inferencia.
- No hay significación «empresarial»: la materialidad la decide la persona (pregúntala).
- No hay modelos de series (ARIMA u otros), intervalos de predicción, regresión múltiple ni causalidad.
- Contrastes de medias, ANOVA, Wilcoxon y Mann–Whitney existen en la biblioteca interna, **sin operación expuesta**: no son capacidades del informe.
