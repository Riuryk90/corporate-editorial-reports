# Solución de problemas

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `diagnose` marca `BLOCKED` en Microsoft Edge | no está Edge | si hay un Chromium instalado, indicarlo en `REPORT_EDGE`; si no, el HTML se genera igual, sin PDF ni medición de cabida: revisar cada página |
| `diagnose` marca `BLOCKED` en Medición (DOM), Impresión PDF o Captura | el navegador no respondió como se esperaba con un documento de prueba (la medición tiene dos vías: la salida del navegador y un PDF temporal; la segunda es válida) | repetir; si persiste, ese control queda sin ejecutar: no tomarlo como correcto y revisar las páginas |
| La hoja dice «validación técnica incompleta» y no deja aprobar | no se pudo comprobar en el navegador qué se ve de los gráficos (`QE-CHART-VISIBLE` en `NOT_TESTED`) | ejecutar `diagnose` y reconstruir en un equipo con Edge |
| `QE-CHART-VISIBLE` o `QE-CHART-STRUCTURE` en `FAIL` | algo tapa, oculta o altera una marca, línea o rótulo | no editar el HTML; reconstruir y, si persiste, reportarlo |
| `diagnose` marca `FAIL` en Manifiesto | archivos alterados o añadidos | reinstalar en una carpeta vacía |
| Salida `1` con `questions_for_user` | falta un dato (entidad, unidad, «mejor») | responder y repetir |
| Salida `1` con `plan_errors` | el texto del plan afirma algo que no se puede comprobar | corregir el plan; no editar el HTML |
| `FIT-MEASURED` | un texto o gráfico no cabe | acortar, quitar una exhibición o una foto |
| `PER-GAPS` | faltan períodos en la serie | confirmar si es correcto; no se interpolan |
| Una operación estadística sale `insuficiente` | la serie no cumple sus requisitos | leer el motivo en `analisis_estadistico.no_aplicables` |
| Salida `2` | entrada ilegible o formato no admitido | ver `DATA-FORMATS.md` |
| Salida `4` | defecto interno del motor | anotar el caso y reportarlo; no reintentar con datos forzados |
| Las tildes se ven mal en la consola | consola sin UTF-8 | usar `python -X utf8` |
