# Biblioteca de prompts

**Español** · [English](PROMPT-LIBRARY.md) · [Volver al README](../README.es.md)

48 prompts para copiar en su agente. Cambie los nombres de archivo y las cifras por los suyos. **Los informes salen en español**, el único idioma de informe que admite el motor. Ningún prompt puede aprobar un informe.

## Índice

- **Principiantes**: [B1](#b1) · [B2](#b2) · [B3](#b3) · [B4](#b4)
- **Diseño editorial**: [D1](#d1) · [D2](#d2) · [D3](#d3) · [D4](#d4)
- **Identidad corporativa**: [I1](#i1) · [I2](#i2) · [I3](#i3)
- **Análisis financiero**: [F1](#f1) · [F2](#f2) · [F3](#f3) · [F4](#f4)
- **Comparaciones de períodos**: [P1](#p1) · [P2](#p2) · [P3](#p3)
- **Series temporales**: [T1](#t1) · [T2](#t2) · [T3](#t3) · [T4](#t4)
- **Análisis estadístico**: [S1](#s1) · [S2](#s2) · [S3](#s3) · [S4](#s4)
- **Calidad de datos**: [Q1](#q1) · [Q2](#q2) · [Q3](#q3) · [Q4](#q4)
- **Narrativa ejecutiva**: [N1](#n1) · [N2](#n2) · [N3](#n3)
- **Inteligencia fotográfica**: [H1](#h1) · [H2](#h2) · [H3](#h3)
- **Revisión humana**: [R1](#r1) · [R2](#r2) · [R3](#r3)
- **Configuraciones avanzadas**: [A1](#a1) · [A2](#a2) · [A3](#a3)
- **Casos por industria**: [X1](#x1) · [X2](#x2) · [X3](#x3) · [X4](#x4) · [X5](#x5) · [X6](#x6)

## Principiantes

<a id="b1"></a>

### B1 · Primer informe desde una tabla

**Objetivo:** Obtener un borrador completo sin saber nada de la herramienta.  
**Datos necesarios:** Un archivo con dos períodos y la unidad de cada cifra.

**Prompt**

```text
Con la Skill corporate-editorial-reports y el archivo datos.csv, prepare un informe para la gerencia, de seis páginas de contenido, con portada e índice, en A4 horizontal. Pregúnteme solo lo que no pueda decidir por su cuenta.
```

**Resultado esperado:** HTML, PDF y hoja de revisión, como borrador pendiente de su revisión.  
**Opciones:** Número de páginas, sin índice, sin contraportada.  
**Límites:** Si los datos solo dan para menos páginas, recibirá menos.

<a id="b2"></a>

### B2 · No sé qué preguntar

**Objetivo:** Descubrir qué preguntas pueden contestar sus datos antes de decidir.  
**Datos necesarios:** Cualquier archivo admitido.

**Prompt**

```text
Revise datos.csv y, sin construir todavía nada, dígame qué preguntas pueden contestar estas cifras, cuáles no y qué información falta.
```

**Resultado esperado:** Una lista de preguntas posibles con sus límites.  
**Opciones:** Indicar la decisión que está preparando.  
**Límites:** Los candidatos no son conclusiones.

<a id="b3"></a>

### B3 · Este año contra el anterior

**Objetivo:** Mostrar qué mejoró y qué empeoró.  
**Datos necesarios:** Dos años por indicador; qué sentido es mejor, cuando corresponda.

**Prompt**

```text
Compare 2026 con 2025 usando datos.csv. Informe de cinco páginas de contenido. Diga con claridad qué mejoró, qué empeoró y qué no se puede juzgar porque no se declaró qué sentido es mejor.
```

**Resultado esperado:** Cambios calculados por el motor, juzgados solo donde declaró una regla.  
**Opciones:** Añadir la columna Mejor (mayor/menor).  
**Límites:** Dos observaciones son un cambio, no una tendencia.

<a id="b4"></a>

### B4 · Explíqueme el informe

**Objetivo:** Entender qué se calculó y qué es interpretación.  
**Datos necesarios:** Un informe ya construido.

**Prompt**

```text
Recorra conmigo el informe de la carpeta salida, página por página: qué frases son calculadas, cuáles son interpretación suya y qué avisos quedan.
```

**Resultado esperado:** Una explicación llana apoyada en evidence-map.md.  
**Opciones:** Pedir una sola página.  
**Límites:** La explicación no aprueba nada.

## Diseño editorial

<a id="d1"></a>

### D1 · Informe premium para directorio

**Objetivo:** Un informe denso pero legible para un directorio.  
**Datos necesarios:** Datos con comparables o varios períodos.

**Prompt**

```text
Prepare con datos.xlsx un informe para el directorio: gráficos premium, diez páginas de contenido, portada, resumen ejecutivo en página propia, índice y contraportada. Encabece cada página con una conclusión, no con un tema.
```

**Resultado esperado:** Titulares que concluyen, cifras clave en el resumen y página final de decisiones.  
**Opciones:** Estilo de portada: full, split o type.  
**Límites:** Solo se leen valores de celda de XLSX sencillos.

<a id="d2"></a>

### D2 · Informe institucional sobrio

**Objetivo:** Un aspecto contenido para comités, auditores o reguladores.  
**Datos necesarios:** Cualquier dato admitido.

**Prompt**

```text
Arme el informe con datos.txt, gráficos sobrios, sin fotografías, portada tipográfica y página de método. Redacción formal y breve.
```

**Resultado esperado:** Estilo de gráficos editorial y portada tipográfica.  
**Opciones:** Contraportada light.  
**Límites:** El estilo no cambia las cifras.

<a id="d3"></a>

### D3 · Mantener el aspecto clásico

**Objetivo:** Continuar una serie de informes hechos con los gráficos clásicos.  
**Datos necesarios:** Los datos del período y, si puede, el plan anterior.

**Prompt**

```text
Actualice el informe del trimestre anterior con datos.csv usando gráficos clásicos y el mismo orden de páginas de plan-anterior.json. Dígame qué conclusiones ya no se sostienen.
```

**Resultado esperado:** Un borrador nuevo y la lista de afirmaciones que cambiaron o se refutaron.  
**Opciones:** Comparar ambas versiones con quality_diff.  
**Límites:** Las aprobaciones anteriores no pasan al contenido que cambió.

<a id="d4"></a>

### D4 · Minuta ejecutiva de tres páginas

**Objetivo:** Lo esencial en muy pocas páginas.  
**Datos necesarios:** Una tabla con los indicadores que importan.

**Prompt**

```text
Con datos.csv, haga un informe de tres páginas de contenido para la gerencia general: las tres cosas que debe saber. Sin índice, sin contraportada y sin fotografías. Liste lo que dejó fuera.
```

**Resultado esperado:** Un informe corto y la lista de preguntas que no cupieron.  
**Opciones:** De una a dieciséis páginas de contenido.  
**Límites:** Menos páginas implica omisiones reales.

## Identidad corporativa

<a id="i1"></a>

### I1 · Aplicar logotipo y colores

**Objetivo:** Que el informe se vea como el de su organización.  
**Datos necesarios:** Logotipo PNG o SVG restringido; tres colores HEX.

**Prompt**

```text
Use logo.svg y estos colores: principal #0d3352, secundario #3f6b8a, acento #b4752b. Organización: Organización Ejemplo. Mantenga los colores de favorable y desfavorable.
```

**Resultado esperado:** Logotipo en portada y contraportada y colores aplicados.  
**Opciones:** Añadir tipografías del catálogo.  
**Límites:** Sin logotipo en páginas interiores; accesibilidad no certificada.

<a id="i2"></a>

### I2 · Seguir un manual de marca

**Objetivo:** Trasladar un manual a lo que el informe puede aplicar.  
**Datos necesarios:** Las páginas del manual que pueda compartir; archivo del logotipo.

**Prompt**

```text
Lea las notas de marca que pego abajo, cree el perfil de identidad con lo que la Skill admite y liste cada regla del manual que no pudo aplicar.
```

**Resultado esperado:** Un perfil y una lista explícita de lo no aplicado.  
**Opciones:** Pedir los avisos de contraste.  
**Límites:** No se aplican retículas, tipografías propietarias ni zonas de respeto.

<a id="i3"></a>

### I3 · Sin logotipo disponible

**Objetivo:** Una identidad limpia solo con el nombre.  
**Datos necesarios:** El nombre legal o comercial exacto.

**Prompt**

```text
Arme el informe con el nombre de la organización como marca tipográfica, sin logotipo. Color principal #23403a. No invente logotipo ni símbolo.
```

**Resultado esperado:** Nombre como marca en portada y contraportada.  
**Opciones:** Elegir una tipografía del catálogo para títulos.  
**Límites:** Las tipografías se aplican solo si están instaladas.

## Análisis financiero

<a id="f1"></a>

### F1 · Balance entre dos fechas

**Objetivo:** Explicar cómo cambiaron activos, pasivos y patrimonio.  
**Datos necesarios:** Un estado en TXT por fecha, con códigos de cuenta y relaciones declaradas.

**Prompt**

```text
Analice estado-2025.txt y estado-2026.txt. Muestre qué movió el total, cómo cambió la mezcla y qué merece atención. Sugiera jerarquías de cuentas, pero pregúnteme antes de usarlas.
```

**Resultado esperado:** Páginas de aporte y composición y tablas con códigos de cuenta.  
**Opciones:** Indicar la unidad si los archivos no la traen.  
**Límites:** No se calculan ROE, ROA ni eficiencia.

<a id="f2"></a>

### F2 · Benchmark competitivo

**Objetivo:** Situar a su entidad frente a comparables.  
**Datos necesarios:** Los mismos indicadores para 2 a 10 entidades en dos períodos.

**Prompt**

```text
Con banca.xlsx, muestre dónde Banco Ejemplo ganó y perdió terreno frente a sus comparables entre 2025 y 2026, para el comité de dirección, en ocho páginas de contenido. No llame líder a nadie salvo que los datos declaren qué sentido es mejor.
```

**Resultado esperado:** Tabla de posiciones, rankings, brechas y prioridades.  
**Opciones:** Indicar la entidad foco.  
**Límites:** No comprueba que las cifras de los comparables lo sean más allá de lo que declaren los archivos.

<a id="f3"></a>

### F3 · Ingresos, gastos y eficiencia

**Objetivo:** Ver si los gastos crecen más que la actividad.  
**Datos necesarios:** Ingresos, gastos y una medida de volumen.

**Prompt**

```text
Con datos.csv, compare cómo cambiaron ingresos, gastos de apoyo y volumen, y calcule el gasto por unidad de volumen. Diga qué definiciones supuso y pregunte si ambas cifras tienen el mismo alcance.
```

**Resultado esperado:** Comparaciones de cambio y un cociente aritmético con sus reservas.  
**Opciones:** Pedir un gráfico por indicador.  
**Límites:** El cociente no tiene definición normativa.

<a id="f4"></a>

### F4 · De qué está hecho un total

**Objetivo:** Separar el cambio de un total en sus partes declaradas.  
**Datos necesarios:** Un total, sus partes y su confirmación de la relación.

**Prompt**

```text
Ingresos operativos es igual a margen de intereses más comisiones netas más otros ingresos; lo confirmo. Muestre cuánto aportó cada parte al cambio y si cambió la mezcla.
```

**Resultado esperado:** Gráfico de aportes y composición al 100 %.  
**Opciones:** Se admiten restas declaradas.  
**Límites:** Si las partes no cuadran, no se descompone.

## Comparaciones de períodos

<a id="p1"></a>

### P1 · Cambios con regla de mejora

**Objetivo:** Separar cambios favorables de desfavorables.  
**Datos necesarios:** Dos períodos y la columna Mejor.

**Prompt**

```text
Compare los dos períodos de datos.csv y agrupe las páginas en lo que mejoró, lo que empeoró y lo neutro.
```

**Resultado esperado:** Gráficos de cambio con marcas favorable y desfavorable.  
**Opciones:** Limitar a ciertos indicadores.  
**Límites:** Sin regla declarada no hay juicio.

<a id="p2"></a>

### P2 · Dos períodos concretos de una serie

**Objetivo:** Comparar dos meses elegidos sin perder la historia.  
**Datos necesarios:** Una serie mensual de tres períodos o más.

**Prompt**

```text
Mi datos.csv es mensual. Haga la comparación principal entre mayo y abril de 2026 y añada una página con la serie completa destacando ambos meses.
```

**Resultado esperado:** Una comparación principal y un gráfico de serie con los meses destacados.  
**Opciones:** Elegir cualquier par de períodos presente.  
**Límites:** Los gráficos de serie necesitan 120 mm y no admiten imagen lateral.

<a id="p3"></a>

### P3 · Mismo trimestre del año anterior

**Objetivo:** No comparar estaciones distintas.  
**Datos necesarios:** Datos trimestrales de al menos dos años.

**Prompt**

```text
Informe el último trimestre frente al mismo trimestre del año anterior y mencione el inmediatamente anterior solo como contexto.
```

**Resultado esperado:** Comparación principal interanual.  
**Opciones:** Pedir acumulado y tasa anual.  
**Límites:** Los trimestres que falten se informan, no se rellenan.

## Series temporales

<a id="t1"></a>

### T1 · ¿Cómo evolucionamos?

**Objetivo:** Un relato sobre muchos períodos.  
**Datos necesarios:** Al menos cinco períodos; mejor doce o más.

**Prompt**

```text
Con datos.txt, muestre cómo evolucionó el negocio en toda la serie: niveles, rachas, máximos y posición actual. Seis páginas de contenido.
```

**Resultado esperado:** Vista de mini series y páginas de evolución.  
**Opciones:** Mostrar una proporción en vez de una cantidad.  
**Límites:** Una pendiente describe; no prueba una tendencia.

<a id="t2"></a>

### T2 · ¿Hay algo que se salga de lo normal?

**Objetivo:** Encontrar saltos inusuales que investigar.  
**Datos necesarios:** Nueve períodos o más.

**Prompt**

```text
Busque cambios inusuales en las series de datos.txt. Muestre cada uno en el gráfico y diga qué verificar; no presente ninguna causa como hecho.
```

**Resultado esperado:** Saltos marcados con una pregunta por investigar.  
**Opciones:** Aportar hechos conocidos como hipótesis.  
**Límites:** La marca puede ser una falsa alarma.

<a id="t3"></a>

### T3 · Estacionalidad

**Objetivo:** Saber si un patrón se repite cada año.  
**Datos necesarios:** Tres años completos de meses o trimestres.

**Prompt**

```text
¿Algún indicador de datos.csv alcanza su máximo o mínimo en el mismo momento todos los años? Muéstrelo solo donde el motor lo verifique.
```

**Resultado esperado:** Frases de estacionalidad donde hay respaldo y abstención donde no.  
**Opciones:** Combinar con la comparación interanual.  
**Límites:** Que se haya repetido no garantiza el futuro.

<a id="t4"></a>

### T4 · Proyección de referencia y escenarios

**Objetivo:** Planificar con trayectorias condicionadas.  
**Datos necesarios:** Ocho períodos o más.

**Prompt**

```text
Deme una proyección de referencia de la cartera y tres escenarios con variaciones ya observadas. Deje claro que son condicionados y sin probabilidad.
```

**Resultado esperado:** Valores proyectados en trazo discontinuo y con su error fuera de muestra.  
**Opciones:** Cambiar el horizonte.  
**Límites:** Sin intervalos de predicción; no es un pronóstico que prometer.

## Análisis estadístico

<a id="s1"></a>

### S1 · Tendencia con un supuesto declarado

**Objetivo:** Añadir una prueba solo si puede sostener la independencia.  
**Datos necesarios:** Cinco períodos o más.

**Prompt**

```text
Describa la tendencia de los reclamos. Si cabe una prueba de significancia, muéstreme la declaración en la hoja de revisión para que la complete yo; nunca la rellene usted.
```

**Resultado esperado:** La pendiente; un valor p solo tras su declaración y sin dependencia detectada.  
**Opciones:** Quedarse en lo descriptivo.  
**Límites:** Declarar independencia no la hace cierta.

<a id="s2"></a>

### S2 · ¿Se mueven juntos dos indicadores?

**Objetivo:** Explorar una asociación sin afirmar causa.  
**Datos necesarios:** Ocho pares o más.

**Prompt**

```text
Explore si las transacciones digitales y la morosidad se mueven juntas, en niveles y en cambios. Diga si el resultado depende de un solo paso.
```

**Resultado esperado:** Coeficientes con sus reservas, sin valor p.  
**Opciones:** Comparar como proporciones de un total.  
**Límites:** Una tercera variable puede explicarlo; correlación no es causa.

<a id="s3"></a>

### S3 · Comparar dos proporciones

**Objetivo:** Diferencia en puntos porcentuales entre grupos o períodos.  
**Datos necesarios:** Recuentos de éxitos y total en la misma unidad.

**Prompt**

```text
Compare la proporción de casos resueltos en plazo en 2025 y 2026. Son todos los casos, no una muestra: informe la diferencia sin intervalos.
```

**Resultado esperado:** Ambas proporciones y la diferencia en pp.  
**Opciones:** Si es una muestra de casos independientes, decirlo y declararlo.  
**Límites:** Un recuento completo no tiene error de muestreo.

<a id="s4"></a>

### S4 · ¿Volumen o precio?

**Objetivo:** Separar un cambio en efecto volumen y efecto precio.  
**Datos necesarios:** Total, volumen y precio unitario que concilien.

**Prompt**

```text
Descomponga el cambio del ingreso por comisiones en número de transacciones y comisión media. Muestre lo que quede sin explicar.
```

**Resultado esperado:** Ambos efectos y el residuo si lo hay.  
**Opciones:** Graficar volumen y precio lado a lado.  
**Límites:** La identidad debe cuadrar; es aritmética, no causalidad.

## Calidad de datos

<a id="q1"></a>

### Q1 · Revisar el archivo primero

**Objetivo:** Detectar duplicados, unidades mezcladas y universos incompletos.  
**Datos necesarios:** El archivo sin modificar.

**Prompt**

```text
Antes de cualquier informe, revise datos.csv y liste duplicados, valores contradictorios, unidades faltantes, huecos y bases incompatibles. No corrija nada en silencio.
```

**Resultado esperado:** Una lista de problemas con las líneas afectadas.  
**Opciones:** Pedir una copia corregida después de decidir.  
**Límites:** El motor no puede saber si una cifra es verdadera.

<a id="q2"></a>

### Q2 · Desde un PDF, con su confirmación

**Objetivo:** Usar con cuidado cifras de un documento.  
**Datos necesarios:** El PDF o el escaneo.

**Prompt**

```text
Transcriba las tablas de memoria.pdf a texto anclado, con archivo y línea para cada cifra, muéstreme la transcripción y espere mi confirmación antes de construir nada.
```

**Resultado esperado:** Una tabla para que la revise y después el informe.  
**Opciones:** Preguntar cuántas cifras quedaron fuera.  
**Límites:** El anclaje prueba que la cifra está en la línea, no que se asignara bien.

<a id="q3"></a>

### Q3 · Preparar una planilla compleja

**Objetivo:** Convertir un libro complejo en una entrada legible y dejar registro.  
**Datos necesarios:** El libro; qué hoja y rango importan.

**Prompt**

```text
Mi planilla tiene varias tablas y fórmulas. Extraiga solo el rango que indico a una tabla simple, escriba transformacion.md con la huella del original, las reglas y los totales de control, y dígame que la Skill no verificó este paso.
```

**Resultado esperado:** Una tabla limpia y un registro trazable de la transformación.  
**Opciones:** Pedir la conciliación con los totales.  
**Límites:** Esa transformación es trabajo del agente, no está verificada.

<a id="q4"></a>

### Q4 · Huecos y unidades faltantes

**Objetivo:** Decidir qué hacer con datos incompletos.  
**Datos necesarios:** Una serie con huecos.

**Prompt**

```text
Construya con los datos tal como están: informe los períodos ausentes, no interpole y excluya las cifras sin unidad, diciéndome cuáles.
```

**Resultado esperado:** Un informe que muestra sus huecos.  
**Opciones:** Aportar la unidad y reconstruir.  
**Límites:** Las líneas se cortan donde faltan períodos.

## Narrativa ejecutiva

<a id="n1"></a>

### N1 · Tesis y decisiones

**Objetivo:** Un informe que argumenta y termina en acciones.  
**Datos necesarios:** Los datos y la decisión por tomar.

**Prompt**

```text
El comité debe decidir las prioridades del próximo año. Abra con una tesis de una frase, ordene las páginas como argumento y cierre con un máximo de cuatro recomendaciones, cada una ligada a las cifras en que se apoya.
```

**Resultado esperado:** Tesis en el resumen y página de decisiones con sus premisas.  
**Opciones:** Pedir puntos por investigar.  
**Límites:** Las recomendaciones son interpretación y requieren su revisión.

<a id="n2"></a>

### N2 · Para un público no especialista

**Objetivo:** Las mismas cifras en lenguaje más llano.  
**Datos necesarios:** Cualquier dato.

**Prompt**

```text
Lo leerán socios sin formación financiera. Evite siglas, explique cada indicador en una frase corta y conserve todas las reservas y negaciones.
```

**Resultado esperado:** Un informe más llano con la misma certeza.  
**Opciones:** Comprobar la reescritura con style.py.  
**Límites:** La legibilidad no se mide automáticamente.

<a id="n3"></a>

### N3 · Decir lo que no se puede concluir

**Objetivo:** Explicitar los límites para evitar lecturas de más.  
**Datos necesarios:** Los datos y sus preguntas abiertas.

**Prompt**

```text
Para cada una de mis preguntas, diga si quedó contestada, en parte o no se puede contestar con estos archivos, y qué archivo haría falta.
```

**Resultado esperado:** Una tabla de cobertura en la hoja de revisión y límites en las páginas.  
**Opciones:** Añadir las preguntas a la solicitud.  
**Límites:** La cobertura es juicio de quien redacta.

## Inteligencia fotográfica

<a id="h1"></a>

### H1 · Usar mi biblioteca de imágenes

**Objetivo:** Añadir imágenes que acompañen sin aplastar los gráficos.  
**Datos necesarios:** Una carpeta de imágenes que pueda usar; quién aparece en ellas.

**Prompt**

```text
Catalogue la carpeta fotos, mire cada imagen, etiquete las que tengan menores y úselas con fotografías en la mayoría de las páginas solo donde sean pertinentes. Dígame cuáles descartó y por qué.
```

**Resultado esperado:** Imágenes elegidas con sus razones y la resolución incrustada.  
**Opciones:** Pedir salida para impresión (300 ppp).  
**Límites:** Los derechos son su declaración; la pertinencia requiere sus ojos.

<a id="h2"></a>

### H2 · Solo portada y contraportada

**Objetivo:** Mantener limpias las páginas interiores.  
**Datos necesarios:** Dos o tres imágenes.

**Prompt**

```text
Use fotografía institucional: solo portada, índice y contraportada. Deje las páginas interiores para los gráficos.
```

**Resultado esperado:** Imágenes en las páginas de apertura y cierre.  
**Opciones:** Elegir portada dividida.  
**Límites:** Se descarta una imagen de menos de 150 ppp.

<a id="h3"></a>

### H3 · Auditar un catálogo

**Objetivo:** Saber qué imágenes sirven antes de construir.  
**Datos necesarios:** La carpeta de imágenes.

**Prompt**

```text
Sin construir el informe, revise las imágenes de fotos: resolución, posibles personas o menores, clichés y derechos desconocidos. Proponga cuáles conservar; no las publique ni las suba a ningún sitio.
```

**Resultado esperado:** Una tabla breve por imagen.  
**Opciones:** Añadir conceptos a cada imagen.  
**Límites:** Su proveedor de IA recibe las imágenes que el agente abra.

## Revisión humana

<a id="r1"></a>

### R1 · Guíeme en la revisión

**Objetivo:** Revisar con eficiencia sin saltar lo delicado.  
**Datos necesarios:** Un informe construido.

**Prompt**

```text
Revise conmigo la hoja de revisión: qué textos tienen avisos u objeciones, qué es interpretación y qué debe mostrar cada página. No decida por mí.
```

**Resultado esperado:** Un recorrido de revisión priorizado.  
**Opciones:** Empezar por las páginas con gráficos.  
**Límites:** Solo usted puede aprobar.

<a id="r2"></a>

### R2 · Aplicar mis decisiones

**Objetivo:** Reconstruir conservando lo que ya aceptó.  
**Datos necesarios:** El decisiones.json que usted exportó.

**Prompt**

```text
Aplique decisiones.json: lea todos los comentarios, también los de textos aceptados, corrija el plan, reconstruya con las aprobaciones y dígame qué volvió a quedar pendiente y por qué.
```

**Resultado esperado:** Una versión nueva con pendiente solo lo que cambió.  
**Opciones:** Añadir notas de revisión por cambio.  
**Límites:** El agente no debe modificar el archivo de decisiones.

<a id="r3"></a>

### R3 · ¿Qué cambió entre versiones?

**Objetivo:** Asegurar que no se perdió nada al corregir.  
**Datos necesarios:** Dos carpetas de salida.

**Prompt**

```text
Copie la salida actual antes de cambiarla, reconstruya, compare ambas versiones e informe cualquier cifra, fuente o aviso perdido, o letra más pequeña.
```

**Resultado esperado:** Un informe de diferencias con las regresiones marcadas.  
**Opciones:** Declarar los cambios esperados.  
**Límites:** No dice cuál versión es mejor.

## Configuraciones avanzadas

<a id="a1"></a>

### A1 · Mis preguntas, en mi orden

**Objetivo:** Controlar el argumento página a página.  
**Datos necesarios:** Nombres de indicador exactos como en los datos.

**Prompt**

```text
Cree un resumen de requisitos con estas preguntas en este orden, cada una con sus indicadores y gráfico preferido, y complete las páginas restantes. Diga si un gráfico no sirve para esos datos.
```

**Resultado esperado:** Primero sus preguntas y después las del motor.  
**Opciones:** Fijar la imagen por página.  
**Límites:** Se rechazan claves desconocidas o gráficos no válidos.

<a id="a2"></a>

### A2 · Reproducir y verificar

**Objetivo:** Comprobar que un informe corresponde a sus entradas.  
**Datos necesarios:** Entradas originales, plan y carpeta de salida.

**Prompt**

```text
Ejecute verify sobre la carpeta salida con los mismos datos, solicitud y plan, y explique el resultado sin reconstruir nada.
```

**Resultado esperado:** PASS o FAIL con las comprobaciones que lo respaldan.  
**Opciones:** Comprobar también la huella del paquete.  
**Límites:** Solo con la misma versión del motor; coincidir no es ser cierto.

<a id="a3"></a>

### A3 · Elegir el gráfico para la pregunta

**Objetivo:** Sustituir un gráfico que necesita explicación.  
**Datos necesarios:** Un informe construido y el número de página.

**Prompt**

```text
La página 4 cuesta leerla. Pruebe las composiciones y gráficos que contesten la misma pregunta, conserve todas las cifras y fuentes y muéstreme las opciones antes de elegir.
```

**Resultado esperado:** Alternativas medidas en el navegador.  
**Opciones:** Usar composición automática.  
**Límites:** El motor puntúa geometría, no gusto.

## Casos por industria

<a id="x1"></a>

### X1 · Administración de edificios: gastos comunes

**Objetivo:** Explicar los gastos del mes al comité.  
**Datos necesarios:** Gastos por categoría de al menos dos meses; sin nombres de residentes.

**Prompt**

```text
Con gastos.csv, informe al comité de administración qué cambió entre abril y mayo, qué partidas concentran el cambio y qué conviene verificar. No incluya datos personales.
```

**Resultado esperado:** Cambios, pesos y puntos por verificar.  
**Opciones:** Añadir la serie completa si la tiene.  
**Límites:** Declare la relación total y partes para descomponerlo.

<a id="x2"></a>

### X2 · Ventas por local

**Objetivo:** Comparar locales y períodos.  
**Datos necesarios:** Ventas, boletas y unidades de hasta diez locales.

**Prompt**

```text
Compare mis locales de ventas.csv entre las dos temporadas: cuáles crecieron por más boletas y cuáles por un ticket medio mayor.
```

**Resultado esperado:** Rankings y una lectura de volumen y precio.  
**Opciones:** Agrupar locales si son más de diez.  
**Límites:** La agrupación hecha por el agente no la verifica la Skill.

<a id="x3"></a>

### X3 · Indicadores de personas

**Objetivo:** Informar dotación, rotación y capacitación.  
**Datos necesarios:** Solo indicadores agregados; nunca registros individuales.

**Prompt**

```text
Con el archivo agregado personas.csv, informe qué cambió en dotación, rotación, capacitación y accidentes. No pida ni incluya datos individuales.
```

**Resultado esperado:** Un informe tipo sostenibilidad.  
**Opciones:** Declarar qué sentido es mejor.  
**Límites:** Los grupos pequeños pueden identificar personas: revíselo antes de compartir.

<a id="x4"></a>

### X4 · Cartera de proyectos

**Objetivo:** Mostrar avance, desviación y uso del presupuesto.  
**Datos necesarios:** Valores planificados y reales por proyecto o mes.

**Prompt**

```text
Con proyectos.csv, muestre avance y gasto planificados frente a reales, marque los proyectos con mayor brecha y diga qué falta para explicarla.
```

**Resultado esperado:** Brechas y una lista de seguimiento.  
**Opciones:** Tratar plan y real como dos entidades o dos períodos.  
**Límites:** No hay cronogramas ni diagramas de Gantt.

<a id="x5"></a>

### X5 · Operación de transporte

**Objetivo:** Entender costo, puntualidad y uso de la flota.  
**Datos necesarios:** Envíos, kilómetros, costo, puntualidad y flota en dos períodos.

**Prompt**

```text
Con operacion.json, explique por qué subió el costo, cómo va la puntualidad y si la flota nueva rinde. Muestre costo por envío y por tonelada con sus límites.
```

**Resultado esperado:** Cocientes con reservas y una página de decisiones.  
**Opciones:** Añadir la serie mensual.  
**Límites:** Por qué subió el costo solo puede ser hipótesis.

<a id="x6"></a>

### X6 · Junta de un colegio o institución

**Objetivo:** Llevar a una junta pequeña la foto del año.  
**Datos necesarios:** Matrícula, retiros, asistencia y resultados, agregados.

**Prompt**

```text
Prepare un informe de cinco páginas para la junta de padres comparando ambos años y el colegio vecino: ¿por qué subieron los retiros y en qué concentrarnos? Trate las causas como hipótesis.
```

**Resultado esperado:** Comparaciones, hipótesis y los datos que conviene reunir.  
**Opciones:** Quitar el colegio comparador.  
**Límites:** Colegios de distinto tamaño no se comparan en recuentos brutos.
