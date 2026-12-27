# Corporate Editorial Reports Community 1.0.0 — notas de la versión

*English summary at the end.*

## Qué hace

Convierte sus datos y una solicitud en lenguaje natural en un informe corporativo editorial en español, horizontal A4 o carta (HTML y PDF), con resumen ejecutivo, titulares, gráficos, imágenes que usted aporte, cifras recalculadas y trazables y una hoja de revisión humana (`review.html`). El motor funciona en local, sin red, con la biblioteca estándar de Python.

## Incluye

- Entradas: TXT, CSV, XLSX sencillo, JSON, DOCX y estados financieros; PDF o texto narrativo mediante transcripción que usted confirma.
- Comparación entre dos períodos o entre entidades, y series de hasta 120 períodos.
- Afirmaciones calculadas por el motor (cambios, puestos, brechas, pesos, cocientes) y control léxico del texto libre: lo que contradice los datos o no tiene respaldo detiene la construcción.
- Tres estilos de gráficos, identidad corporativa, fotografías propias.
- Aprobación humana en tres niveles ligada al contenido. El programa nunca aprueba.
- Instalador que verifica el manifiesto y no sobrescribe.

## Antes de usarlo

- **El control de veracidad es léxico.** Solo las frases construidas con afirmaciones calculadas están verificadas. En una prueba ciega con 90 frases nuevas **no se rechazaron 25 de 60 falsedades**. Por eso todo texto del redactor queda marcado con ◇ como no verificado, antes y después de aprobar. Revise cada frase restante contra sus datos antes de aprobar.
- Un informe de datos sintéticos generado con el paquete instalado fue aprobado por el propietario. Sin validación independiente del informe, del código ni de la seguridad.
- Probado solo en Windows 11 con Microsoft Edge. Activación en un agente y subida a claude.ai: **NOT TESTED**. Sin Edge no hay PDF ni se puede aprobar un informe con gráficos.
- Solo español; solo horizontal A4 o carta; hasta 16 páginas de contenido y 10 entidades.
- En la aceptación se detectaron defectos menores (evidencia asociada a una recomendación que no la sostiene, cifras de contexto sin entidad, precisión desigual en brechas, desbordes al anotar la página de decisiones). Siguen en el motor; ver [BACKLOG v1.1](BACKLOG-v1.1.md).
- No es asesoramiento financiero, contable, de inversión ni legal.

Lista completa: [limitaciones](../skill/references/LIMITATIONS.md). Lo pospuesto a la v1.1: [ROADMAP](../ROADMAP.md).

## Cambios respecto de las candidatas experimentales

- Un plan que antes se construía puede rechazarse: las afirmaciones contradichas o sin respaldo son ahora errores.
- El signo ◇ sobre el texto del redactor ya no desaparece al aprobar, y ahora lo llevan también las frases.
- La versión aprobada ya no pide «revisión de una persona» en la última página.
- Una solicitud que niega que los datos sean ficticios ya no rotula el informe como «datos sintéticos».
- Instrucciones de instalación para Claude Code y claude.ai, y número de versión en los metadatos de la Skill.

## Instalación

Ver [INSTALL](../skill/references/INSTALL.md). Compare la huella SHA-256 del ZIP antes de ejecutar nada. Licencia [MIT](../LICENSE); no cubre tipografías, fotografías, logotipos ni datos ([avisos](../skill/NOTICE.md)).

## English summary

Community 1.0.0 turns your own data and a plain-language request into a Spanish-language editorial report (landscape A4 or US Letter, HTML and PDF) with recalculated, traceable figures and a human review sheet. The engine runs locally with the Python standard library. **The truthfulness checks on free text are lexical: only calculated claims are verified, so read every other sentence against your data.** In a blind test, 25 of 60 new false sentences were not rejected, so all free text stays marked ◇ as unverified. Tested only on Windows 11 with Microsoft Edge; activation in an agent and upload to claude.ai are not tested. MIT licence, no warranty, not financial or legal advice.
