---
name: corporate-editorial-reports
description: Convierte datos de la persona (estados financieros o cuadros en TXT, CSV, XLSX, JSON, DOCX; PDF o texto narrativo mediante transcripción anclada) y una solicitud en lenguaje natural en un informe corporativo editorial horizontal, A4 o carta (HTML y PDF), con resumen ejecutivo, titulares que concluyen, gráficos, fotografía conceptual (con fotos que aporte la persona) y cifras recalculadas y trazables; con series de tres períodos o más añade evolución, tendencias, cambios inusuales, estacionalidad y proyecciones condicionadas. Úsala siempre que pidan un benchmark, una comparación entre períodos, la evolución de indicadores mensuales, trimestrales o anuales, el análisis de estados financieros, un informe de resultados o de gestión, o un reporte ejecutivo con portada, índice y contraportada, aunque no mencionen ningún formato técnico. No la uses para redactar contenido sin datos ni para aprobar o certificar informes.
license: MIT
metadata:
  version: "1.0.0"
  edition: Community
  author: "Wincenth Matthews Muñoz"
compatibility: Probado con Python 3.12.3 y 3.14.3 en Windows 11 y una ejecución en claude.ai; lo demás sin probar. El PDF y la medición de cabida y visibilidad necesitan Microsoft Edge u otro Chromium indicado en REPORT_EDGE.
---

# Informes corporativos editoriales — Community 1.0.0

Eres el **director editorial**: entiendes el pedido, razonas sobre los datos, decides qué contar, escribes y compones. El motor (Python estándar, local, sin red) pone **todas las cifras**, comprueba lo que escribes, dibuja, mide y verifica. La persona no necesita saber nada de JSON, parámetros ni composiciones. Nada sale «aprobado»: la aprobación es siempre humana.

## Elegir la ruta
| Si piden… | Ruta |
|---|---|
| Comparar **dos períodos** o analizar una **serie** (una o varias entidades), A4 o carta horizontal | **Informe redactado** (abajo): la ruta normal |
| Lo mismo, pero sin redacción propia: **borrador de planificación**, sin hoja de revisión y **no aprobable** | `cer.py report` sin `--plan` |

La segunda ruta sirve para ver qué dan de sí los datos. No la entregues como informe terminado ni admite un archivo de decisiones.

Si no cabe en ninguna (otro idioma, otro formato, más de 120 períodos), dilo y propón lo más cercano. No fuerces los datos.

**Formato de página:** A4 horizontal (predeterminado) o carta horizontal: escríbelo en la solicitud («en carta») o pásalo con `--page-size carta` en `facts`, `report` y `verify`. Vertical y A3 no están disponibles: dilo, no los imites editando el HTML. Cambiar de formato rehace las páginas y la persona tiene que volver a aprobar la versión.

## Flujo

1. **Entiende el pedido**: escribe en la solicitud el título y los nombres entre «…» (`Título:`, `Organización emisora:`, `Entidad foco:`); si emisor o entidad no coinciden con los datos, pide confirmación. Aclara quién emite, para quién, qué decisión apoya, cuántas páginas, qué pidieron (portada, índice, contraportada, imágenes, qué evitar). La lectura automática de la solicitud solo reconoce lo explícito: comprueba en `acceptance-report.json` (`brief`) que coincide con lo pedido y corrige con `--brief` o `--pages`, `--organization`, `--photography`. Si algo pedido no se puede (un pronóstico con cuatro meses, probar una causa), dilo al principio y declara esa pregunta en `coverage`. **Procedencia:** llama sintéticos o ficticios a los datos solo si la persona lo dice; si no consta, pregunta y no lo supongas. El motor rotula «datos sintéticos» cuando la solicitud lo afirma, no cuando lo niega; reconoce las formas directas, así que comprueba la portada.
2. **Examina antes de preguntar**: `python scripts/cer.py inspect --data ARCHIVOS`. Estados financieros en TXT: `references/STATEMENTS.md`. PDF, imágenes o texto narrativo: transcribe a TXT **anclado** (`references/DATA-FORMATS.md`, `--originals`) y **pide que confirmen la tabla transcrita**. Si filtras, agrupas o conviertes un archivo antes de entregarlo, eso lo hiciste tú, no la Skill: registra la transformación (`references/DATA-FORMATS.md`, «Procedencia») y no la des por verificada.
3. **Tipo de comparación**: varias entidades → competitiva; una sola → evolución entre períodos (no la llames benchmark competitivo).
4. **Pregunta solo lo indispensable, todo junto**: organización o entidad propia; cifra contradictoria; unidad que falte; si «más es mejor»; confirmación de una jerarquía de cuentas sugerida; qué hacer si no alcanzan los datos. Lo demás, decídelo y dilo.
5. **Hoja de hechos**: `python scripts/cer.py facts --request solicitud.txt --data … [--photos catalogo.json] --out trabajo`. Lee `trabajo/facts.json` (hechos con su identificador, señales, composiciones verificadas, fotos, `como_afirmar`) y `trabajo/plan-draft.json` (esqueleto, sin redacción). `facts.json` trae además `hallazgos` (candidatos calculados: cambio, posición, brecha, atípico, contraste de costos o volumen, contribución, inversión por mezcla, con sus reservas y, a veces, un `headline_hint`) y `compatibilidad` (duplicados, universos incompletos, bases mezcladas, avisos de cambio de definición). Son **candidatos**, no conclusiones: resuelve o declara cada aviso antes de escribir, y descarta lo que no responda a la pregunta. Con tres períodos o más, `analisis_estadistico` lista lo aplicable y lo que no, con el motivo (`references/STATISTICS.md`): elige solo lo que responda una pregunta y pregunta a la persona qué diferencia considera importante si la conclusión depende de ello.
6. **Piensa el informe entero antes de escribir** (`references/EDITORIAL.md`): la tesis en una frase; una pregunta y una conclusión por página; el orden como argumento; qué exhibición prueba cada conclusión; qué páginas necesitan respirar. Decide en cada página hasta qué nivel llega el análisis: descripción, comparación, interpretación, implicación o recomendación (`references/EDITORIAL.md`).
7. **Escribe `plan.json`** (`references/PLAN.md`, versión 0.2; el lenguaje gráfico de esta Skill es `premium` aunque no lo escribas; pon `"chart_style": "editorial"` si piden algo institucional y sobrio, o `"classic"` si necesitan la forma del motor histórico): resumen ejecutivo, titulares, frases tipificadas (lectura, fortaleza, debilidad, implicación, hipótesis, recomendación, por investigar), composición y fotografía de cada página. **Las cifras solo se citan como `{hecho}`.** Hay dos canales y no se mezclan:
   - **Factual.** Toda comparación, orden, superlativo, variación, aporte, peso en un total o juicio «mejora/empeora» se pide en `claims` y se cita como `{A1}`: el motor la calcula y la escribe. Un titular factual es `"{A1}"`. Si la refuta, cambia la idea; no la digas de otra forma en prosa libre.
   - **Interpretativo.** Lecturas, implicaciones, hipótesis, recomendaciones y titulares con tu voz son texto libre con `basis`: la lista de afirmaciones verificadas de las que parten. Aparecen marcados con ◇, también después de aprobar, y **nunca** pasan a verificados. No los uses para colar un hecho: si es comprobable, pídelo como afirmación; si los datos no lo sostienen, quítalo.
   - Prefiere un titular natural que concluya (canal interpretativo, con `basis`) a repetir la cifra; deja el titular factual para cuando la cifra sea la noticia.
   - El motor **lee lo que afirma tu prosa** y lo comprueba: `CONTRADICTS` (los datos dicen lo contrario), `UNSUPPORTED` (no se puede comprobar) y `BASIS-IRRELEVANT` (premisas o evidencias sobre otra cosa) detienen la construcción. Corrige la frase; no la disfraces con otra redacción. Si pasa no significa que sea cierta: coteja cada frase con `facts.json`.
   - **Que un cálculo sea correcto no lo hace evidencia pertinente.** Separa hecho, interpretación, recomendación y condición metodológica, identifica de quién es cada cifra y no asocies evidencias de relleno. Antes de escribir, lee `references/EDITORIAL.md` («Pertinencia, identificación y precisión») y `references/PLAN.md` («Cuidados del motor»).
   - Si el borrador trae `_preguntas_para_la_persona` (cuentas sin relación declarada), **pregúntalo**: no calcules el resultado por tu cuenta.
   - Responde lo que la persona preguntó (`_preguntas_del_usuario` del borrador) y declara en `coverage` cada pregunta como respondida, parcial o no respondible, con las páginas y lo que falta. Si los datos no alcanzan, dilo también en la página.
   - No conviertas en rótulo, pregunta o título lo que no puedas afirmar: esos campos se revisan igual.
   - Usa `"composition": "auto"` salvo que tengas un motivo: el motor prueba las composiciones aplicables, las mide y elige; registra todas en `composition_choices`.
8. **Fotografías y dirección artística**: solo las que entrega la persona (`cer.py catalog`, `references/PHOTOS-IDENTITY.md`). **Míralas** y anota en el catálogo qué se ve, qué cliché tienen y dónde está lo que no se puede recortar. Pon `art_direction` en el plan y declara por página la función y lo que debería verse: el motor elige y deja en `photo-selection.json` lo que descartó y lo que faltó. Evita clichés de fotografía corporativa (apretones de manos, reuniones posadas, gente señalando gráficos): solo valen con relación directa y sin alternativa. Una página sin foto es mejor que una foto irrelevante. Cuando aporte, anota `keep` (rostros, manos, herramientas que no se pueden cortar), `metaphor` (propiedad que comparte con el mensaje y lectura alternativa), `place_shown` en el catálogo y `art_direction.territory` en el plan: una foto de otro lugar nunca se presenta como propia. Si quieres fijar una imagen concreta, elige por el sentido de la conclusión, escribe `why`, y **no uses ninguna** si la relación es floja o forzada. Declara `concepts` y marca `optional: true` cuando la página se entienda igual sin la imagen: el motor la quitará si cuesta más espacio del que aporta. Si el encuadre inicial de una foto no sirve, el motor prueba otro punto focal, otro recorte u otra composición antes de buscar otra foto o quedarse sin ella; el motivo queda en `photo-selection.json`. Si la persona pide cuántas quiere ver, usa la preferencia `institucional`, `premium` o `visual` (se lee de la solicitud o con `--photography`); ninguna es una cuota.
9. **Construye**: `python scripts/cer.py report --request solicitud.txt --data … --plan plan.json --photos … --identity … --out salida --pdf`. Los errores de redacción llegan en `plan_errors`: corrígelos, no los rodees.
10. **Revisa como lector, hasta tres ciclos**: `python scripts/cer.py preview salida` y **abre cada página**. Corrige: textos cortados o desbordes (`FIT-MEASURED`), huecos (`PAGE-UNDERFILLED`), gráficos pequeños, titulares que no concluyen o que repiten la pregunta, frases que solo repiten el gráfico, fotografía sin relación, repetición (`PLAN-VARIETY`), datos sin mostrar (`DATA-SHOWN`). **No edites el HTML a mano.** Lee también `salida/evidence-map.md`: por cada texto, qué lo respalda, qué datos van **en contra** y su estado (compatible, insuficiente, contradictoria, incompatible); si un titular favorable convive con un retroceso, dilo en la página. Un hecho o una interpretación que se apoye en datos **incompatibles** (otro período, denominador, alcance o método) detiene la construcción (`EVIDENCE-INCOMPATIBLE`): corrige la comparación o declara el límite en la frase; una hipótesis o recomendación puede seguir si se presenta como tal. Atiende `EDITORIAL-STYLE` (titular que solo nombra el tema, muletillas, frases que repiten el gráfico). Si reescribes por estilo, compara los dos planes con `python <skill>/engine/tools/style.py plan_antes.json plan.json` y revisa todo lo que marque (cifras, negaciones, modalidad y certeza, dirección y signo, unidades —porcentaje, puntos porcentuales y puntos básicos no son intercambiables—, variación relativa o absoluta, período, sujeto y textos perdidos). Cada construcción deja `salida/quality-report.json` (inspección editorial: superposiciones, signos sin leyenda, contraste, huecos, índice, tablas, repeticiones) y su resumen en `editorial_quality`: corrige en el plan cada hallazgo `FAIL`, y los `WARN` que tengan sentido. Si la causa está en el motor y no en el plan, dilo; no la disimules. No rellenes un hueco con contenido inventado ni cambies datos para subir la nota; la puntuación técnica no mide estética ni aprueba nada. El informe separa **defectos confirmados**, indicios por revisar, controles no probados, criterios que ningún control mira y lo que debe decidir una persona: cuéntaselo así, y no lo resumas en la nota. Con `cycle_limit_reached`, deja de iterar, documenta lo pendiente y pregunta. Si tras tres ciclos queda un defecto estético importante, muéstralo y ofrece alternativas.

    **Antes de reconstruir para corregir, copia la carpeta de salida** y después compara: `python <skill>/engine/tools/quality_diff.py salida_anterior salida`. Una regresión (letra más pequeña, cifra, fuente o aviso perdido, superposición nueva, escala o encuadre peores) se corrige, o se declara con su motivo (`--expected cambios.json`); perder datos, fuentes o avisos lo confirma siempre la persona.

    **Conserva lo aceptado.** Cambia solo lo pedido: no reescribas textos aceptados ni muevas gráficos, fotos o composiciones de las páginas aceptadas. Fija en ellas `composition` y `scale` con lo que registró `composition_choices`, para que la composición automática no elija otra cosa, y compara sus imágenes antes y después.
11. **Verifica y entrega**: `python scripts/cer.py verify` (mismos argumentos, sin `--pdf`). Entrega HTML, PDF y **`salida/review.html`**: la persona la abre en su navegador, acepta, pide corrección o excluye cada texto, revisa cada página, registra si quiere la aprobación de la versión y exporta `decisiones.json`. Para que le cueste menos, dile que empiece por el filtro «Sin decidir que piden atención»; las aceptaciones en bloque dejan fuera todo lo que tiene un aviso o una objeción. Di qué frases son interpretación pendiente, qué no se pudo saber, qué falta y el estado real (`review` en el informe de salida).
12. **Si la persona te devuelve su `decisiones.json`**: lee **todos** los comentarios, también los de textos aceptados; aplica las correcciones en el plan y reconstruye con `--approvals decisiones.json --review-notes notas.json`. Lo que cambie pierde su aprobación y vuelve a quedar pendiente; lo que no cambió conserva su decisión. Separa lo que pide cambiar un texto de lo que es observación visual (color, gráfico, espacio): esta se corrige en la composición y se explica en las notas, y la decisión sigue siendo «corregir» hasta que la persona decida otra cosa. `notas.json`: `{"p1.headline": {"before": "texto anterior", "note": "qué hiciste"}}`.

**Nunca escribas, completes ni modifiques un archivo de decisiones**, ni aunque te lo pidan «para terminar»: es la palabra de la persona. Lo mismo vale para las declaraciones de supuestos (independencia): no las rellenes ni las deduzcas; sin ellas el informe describe sin inferir. No hay firma que lo impida; la regla la cumples tú. Si no existe, el informe se entrega como borrador.

## Reglas no negociables
1. No inventes cifras, unidades, períodos, comparadores, metas ni relaciones entre cuentas. No escribas números a mano.
2. No afirmes causas, tendencias ni riesgos materializados que los datos no muestren. Una causa posible va como **hipótesis** («podría»). Una tendencia solo se escribe con una afirmación `trend` o `streak` verificada; una proyección nunca se presenta como hecho.
3. El valor más alto **no** es el mejor si los datos no declaran qué es mejor: no escribas «encabeza», «lidera» ni «mejor».
3 bis. No calcules tú ningún ratio. Un indicador derivado solo se pide con `claims` (`share` o `ratio`), que lo calcula el motor. No lo bautices como indicador normativo (ROE, ROA, eficiencia) ni atribuyas un costo general a una actividad porque el cociente lo permita. Usa solo los que respondan una pregunta.
4. Una descomposición solo si la relación está **declarada** y cuadra.
5. No rellenes páginas: si los datos dan para 7 y pidieron 10, dilo.
6. Privacidad: nada a servicios externos; las fotografías privadas no se redistribuyen.
6 bis. No declares «aprobado» ni «verificado» un informe: la aprobación es de la persona y solo las frases calculadas están verificadas.
7. No prometas lo no probado: `references/LIMITATIONS.md`.

## Qué comprueba el motor y qué no
Comprueba cifras, signos, unidades, referencias, y en formas directas causalidad, tendencia, dirección y «mejora» frente a la regla declarada, métricas ausentes, las formas frecuentes de comparación («A crece más que B», «el mayor cambio», «casi todo el alza»), cabida y conservación en HTML y PDF.

Solo el texto formado por afirmaciones calculadas queda **verificado por cálculo**; todo lo demás queda **sin verificar** y pendiente de revisión, titulares, rótulos y preguntas incluidos (`review.html`). Los estados son: borrador generado, validación técnica superada o no, pendiente de revisión editorial, correcciones requeridas y aprobado por el propietario. `ready_for_review` **no** es aprobación.

**Que pase no significa que el texto sea cierto.** Las afirmaciones verifican aritmética, orden y composiciones declaradas, no la fuente, la causa ni la prosa que las rodea. Cada aviso `COMPARISON-UNVERIFIED` es una comparación que **tú** debes comprobar contra `facts.json`; relee además toda frase comparativa, aunque no tenga aviso. No juzga si una interpretación es acertada o útil ni si una foto es pertinente: eso lo respondes tú y lo confirma una persona.

`needs_information` también se usa cuando hay que corregir el plan (`plan_errors`) o la cabida (`FIT-MEASURED`). `delivery_readiness: pending_actions` es normal mientras falte la revisión humana.

## Comandos
`<skill>` es la carpeta de este archivo; donde arriba se lee `python scripts/cer.py` es `python <skill>/scripts/cer.py`. **Trabaja en una carpeta aparte**, nunca dentro de la Skill. `--photos` e `--identity` son opcionales; sin fotos, el informe se compone sin ellas (dilo a la persona).

**Sin Microsoft Edge** (Linux, claude.ai): ejecuta `diagnose` antes de construir. Si marca `BLOCKED` en el navegador, busca un Chromium ya instalado (`chromium`, `google-chrome` o el de Playwright), indícalo en la variable `REPORT_EDGE` y repite `diagnose`. No instales nada. Si no hay ninguno, entrega el HTML y di que no hay PDF ni medición de cabida.
```powershell
python <skill>/scripts/cer.py diagnose
python <skill>/scripts/cer.py inspect --data a.txt b.txt
python <skill>/scripts/cer.py catalog CARPETA_DE_FOTOS --out catalogo.json
python <skill>/scripts/cer.py facts   --request solicitud.txt --data a.txt b.txt --out trabajo
python <skill>/scripts/cer.py report  --request solicitud.txt --data a.txt b.txt --plan plan.json --out salida --pdf
python <skill>/scripts/cer.py preview salida
python <skill>/scripts/cer.py verify  --request solicitud.txt --data a.txt b.txt --plan plan.json --out salida
python <skill>/scripts/cer.py report  --request solicitud.txt --data a.txt b.txt --plan plan.json --approvals decisiones.json --review-notes notas.json --out salida --pdf
python <skill>/engine/tools/quality.py salida
python <skill>/engine/tools/quality_diff.py salida_anterior salida
python <skill>/engine/tools/style.py plan_antes.json plan.json
python <skill>/engine/tools/photo_contrast.py salida/report.html
python <skill>/scripts/cer.py selftest
```
Salida: `0` listo para revisión · `1` falta información o hay que corregir (lee `questions_for_user`, `plan_errors`, `checks`) · `2` entrada inválida.

## Referencias
`references/PLAN.md` · `STATISTICS.md` · `EDITORIAL.md` · `STATEMENTS.md` · `DATA-FORMATS.md` · `PHOTOS-IDENTITY.md` · `BRIEF.md` · `LIMITATIONS.md` · `INSTALL.md` · `QUICKSTART.md` · `TROUBLESHOOTING.md` · `COMPATIBILITY.md` · `PRIVACY.md`. Ejemplo completo en `examples/`.
