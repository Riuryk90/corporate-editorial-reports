# Cambios

## 1.0.0 — Community — 2026-12-26
- Primera versión con alcance funcional congelado.
- Todo texto del redactor queda marcado con ◇ como no verificado, también las frases y también después de aprobar.
- Las declaraciones de lo que los datos no permiten saber ya no se rechazan por tendencia o métrica ausente.
- Instrucciones para Claude Code y claude.ai; versión en los metadatos de la Skill.
- Corregido: «los datos no son ficticios» ya no rotula el informe como datos sintéticos (CER-11-11).
- Reglas para el agente aprendidas en la aceptación: pertinencia de la evidencia, identificación de cada cifra, condiciones metodológicas, precisión, conservación de lo aceptado y procedencia de los datos. No son controles del motor.

## Candidato de integridad analítica — 2026-12-24 [EXPERIMENTAL, sin publicar]
Cambia el comportamiento: **planes que antes se construían pueden rechazarse**.
- La prosa libre que afirma un cambio, comparación, puesto, extremo, juicio o causa se comprueba contra los datos, con llaves o sin ellas: `CONTRADICTS`, `UNSUPPORTED`, `BASIS-IRRELEVANT`, `HYPOTHESIS-CERTAINTY`. Es reconocimiento de formas: no garantiza que una frase aceptada sea cierta.
- Las causas con «debido al», «a causa del», «nos obligó a», «la que disparó»… se rechazan fuera de las hipótesis.
- Preguntas compuestas separadas en `coverage`; aviso si se deja alguna fuera. «Somos …» identifica a la organización.
- Si los datos traen ingresos y gastos sin resultado ni relación declarada, el borrador y `facts.json` piden preguntarlo; no se calcula.
- Portada: «Informe comparativo» fuera de la banca; manda el título y no los años. Hasta cuatro tarjetas, a todo el ancho y con un solo rótulo. Cifras del resumen con el mismo cuerpo y con `context`. Contraportada más legible. El borrador ya no llama «Eficiencia» a un gasto en importe.
- Salida en UTF-8 también con la consola canalizada en Windows.
- La última página de una versión aprobada ya no pide «revisión de una persona».

## Candidato de estabilización — 2026-12-24 [EXPERIMENTAL, sin publicar]
- Carta (Letter) horizontal además de A4 horizontal, pedida en la solicitud o con `--page-size`, en los tres lenguajes gráficos; A4 sigue siendo el predeterminado y su salida no cambia. Vertical y A3 siguen sin estar disponibles.
- Licencia MIT.
- Las declaraciones de independencia quedan ligadas también a entidades, unidades, fuente y archivos de entrada; las exportadas antes no se aplican.
- Valor p de tendencia solo con 50 períodos o más y sin señales de dependencia (retardos largos y Ljung–Box).
- Volumen × precio y cocientes usan solo las unidades declaradas; `M$`, `MUSD`, `$` y `billones` no se interpretan; `pp` y puntos básicos sin variación en %.
- Un emisor distinto de las entidades analizadas necesita confirmación de una persona.
- Sin comprobar en el navegador qué se ve de los gráficos no hay aprobación; nuevos controles `QE-CHART-STRUCTURE` y `QE-CHART-VISIBLE`.
- Resolución de fotografías verificada por página e identidad de bytes.
- Texto entre «…» leído como dato; campos de emisor y entidad en el asistente; nombres de archivo fuera del prompt.
- Verificador e instalador rechazan enlaces, entradas peligrosas y paquetes no íntegros; ZIP sin compresión y reproducible.

## Candidato 0.9 · cierre técnico — 2026-12-24 [EXPERIMENTAL]
Correcciones sobre la candidata anterior. Cambian el comportamiento:
- La aprobación exige textos, páginas y versión; cualquier cambio visible la hace caducar. Formato de decisiones 2; los anteriores conservan solo textos sin cambios.
- Sin declaración humana de independencia no hay valores p ni intervalos. La dependencia en retardos 1, 2 o estacional impide el valor p.
- Una identidad aritmética exige unidades que la expliquen; proporciones imposibles y bases nulas se abstienen; el residuo de volumen y precio se informa sin atribuirlo.
- Los cálculos usados como premisa se imprimen con sus cautelas; no se omiten series ni notas por espacio.
- El control de gráficos comprueba líneas completas, rótulos visibles y transformaciones.
- Fotografías: resolución incrustada y medida en el PDF, aviso de preferencia no cumplida, contraste sin «PASS» cuando no se mide.
- Rutas con `#`, espacios o tildes; autoprueba ausente informada como `NOT TESTED`; verificador del paquete y ZIP reproducible.

## Candidato 0.9 — 2026-12-23 [EXPERIMENTAL]
- Series de tres períodos o más: comparación principal declarada y serie completa conservada.
- Operaciones calculadas nuevas: evolución, tasa compuesta, interanual, tendencia, cambios inusuales, estacionalidad, proyección y escenarios, relación entre indicadores, proporciones, volumen y precio, concentración.
- Gráficos de línea, proyección, escenarios y mini series, con auditoría geométrica.
- La hoja de revisión muestra método, valores, supuestos y límites de cada cálculo.
- Las asociaciones que son pura aritmética se declaran como tales y no como hallazgo.
- Estructura oficial de la Skill fuera de la carpeta de experimentos.

## Iteraciones anteriores
Control semántico de dos canales y hoja de revisión; dirección artística fotográfica; estilos `premium` (predeterminado), `editorial` y `classic`; inteligencia analítica inicial.
