# Cambios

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
