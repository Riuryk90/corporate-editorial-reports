#!/usr/bin/env python3
"""Source of the bilingual prompt library. Writes docs/PROMPT-LIBRARY.md and docs/PROMPT-LIBRARY.es.md.

One entry holds both languages, so the two files cannot drift apart. Usage:
python -I -B -X utf8 docs/prompts/build_library.py
"""

from pathlib import Path

DOCS = Path(__file__).resolve().parents[1]
CATEGORIES = [
    ("B", "Beginners", "Principiantes"), ("D", "Editorial design", "Diseño editorial"),
    ("I", "Corporate identity", "Identidad corporativa"), ("F", "Financial analysis", "Análisis financiero"),
    ("P", "Period comparisons", "Comparaciones de períodos"), ("T", "Time series", "Series temporales"),
    ("S", "Statistical analysis", "Análisis estadístico"), ("Q", "Data quality", "Calidad de datos"),
    ("N", "Executive narrative", "Narrativa ejecutiva"), ("H", "Photo intelligence", "Inteligencia fotográfica"),
    ("R", "Human review", "Revisión humana"), ("A", "Advanced configuration", "Configuraciones avanzadas"),
    ("X", "Industry cases", "Casos por industria"),
]

# (id, title, objective, data, prompt, expected result, options, limits); each text is (English, Spanish).
P = []


def add(ident, title, goal, data, prompt, result, options, limits):
    P.append((ident, title, goal, data, prompt, result, options, limits))


add("B1", ("First report from one table", "Primer informe desde una tabla"),
    ("Get a complete draft without knowing anything about the tool.", "Obtener un borrador completo sin saber nada de la herramienta."),
    ("One file with two periods, a unit per figure.", "Un archivo con dos períodos y la unidad de cada cifra."),
    ("Using the corporate-editorial-reports skill and the file data.csv, prepare a report in Spanish for management, six content pages, with cover and contents, A4 landscape. Ask me only what you cannot decide yourself.",
     "Con la Skill corporate-editorial-reports y el archivo datos.csv, prepare un informe para la gerencia, de seis páginas de contenido, con portada e índice, en A4 horizontal. Pregúnteme solo lo que no pueda decidir por su cuenta."),
    ("HTML, PDF and review sheet, as a draft pending your review.", "HTML, PDF y hoja de revisión, como borrador pendiente de su revisión."),
    ("Number of pages, no contents, no back cover.", "Número de páginas, sin índice, sin contraportada."),
    ("If the data only supports fewer pages, you get fewer.", "Si los datos solo dan para menos páginas, recibirá menos."))
add("B2", ("I do not know what to ask", "No sé qué preguntar"),
    ("Discover which questions the data can answer before committing.", "Descubrir qué preguntas pueden contestar sus datos antes de decidir."),
    ("Any supported data file.", "Cualquier archivo admitido."),
    ("Inspect data.csv and tell me, without building anything yet, which questions these figures can answer, which they cannot, and what information is missing.",
     "Revise datos.csv y, sin construir todavía nada, dígame qué preguntas pueden contestar estas cifras, cuáles no y qué información falta."),
    ("A list of candidate questions with their limits.", "Una lista de preguntas posibles con sus límites."),
    ("Name the decision you are preparing.", "Indicar la decisión que está preparando."),
    ("Candidates are not conclusions.", "Los candidatos no son conclusiones."))
add("B3", ("Simple year-on-year", "Este año contra el anterior"),
    ("Show what improved and what worsened.", "Mostrar qué mejoró y qué empeoró."),
    ("Two years per indicator; which direction is better, when it applies.", "Dos años por indicador; qué sentido es mejor, cuando corresponda."),
    ("Compare 2026 with 2025 using data.csv. Report in Spanish, five content pages. Say clearly what improved, what worsened and what cannot be judged because no better direction was declared.",
     "Compare 2026 con 2025 usando datos.csv. Informe de cinco páginas de contenido. Diga con claridad qué mejoró, qué empeoró y qué no se puede juzgar porque no se declaró qué sentido es mejor."),
    ("Changes computed by the engine, judged only where you declared a rule.", "Cambios calculados por el motor, juzgados solo donde declaró una regla."),
    ("Add the column Mejor (mayor/menor).", "Añadir la columna Mejor (mayor/menor)."),
    ("Two observations are a change, not a trend.", "Dos observaciones son un cambio, no una tendencia."))
add("B4", ("Explain the report to me", "Explíqueme el informe"),
    ("Understand what was calculated and what is opinion.", "Entender qué se calculó y qué es interpretación."),
    ("A report already built.", "Un informe ya construido."),
    ("Walk me through the report in the folder salida page by page: which sentences are calculated, which are your interpretation, and which warnings remain.",
     "Recorra conmigo el informe de la carpeta salida, página por página: qué frases son calculadas, cuáles son interpretación suya y qué avisos quedan."),
    ("A plain explanation using evidence-map.md.", "Una explicación llana apoyada en evidence-map.md."),
    ("Ask for one page only.", "Pedir una sola página."),
    ("The explanation does not approve anything.", "La explicación no aprueba nada."))

add("D1", ("Board-ready premium report", "Informe premium para directorio"),
    ("A dense but readable report for a board.", "Un informe denso pero legible para un directorio."),
    ("Data with comparators or several periods.", "Datos con comparables o varios períodos."),
    ("Prepare a report in Spanish for the board using data.xlsx: premium charts, ten content pages, cover, executive summary on its own page, contents and back cover. Lead each page with a conclusion, not a topic.",
     "Prepare con datos.xlsx un informe para el directorio: gráficos premium, diez páginas de contenido, portada, resumen ejecutivo en página propia, índice y contraportada. Encabece cada página con una conclusión, no con un tema."),
    ("Conclusion headlines, key figures on the summary, decisions page at the end.", "Titulares que concluyen, cifras clave en el resumen y página final de decisiones."),
    ("Cover style: full, split or type.", "Estilo de portada: full, split o type."),
    ("Only simple XLSX cell values are read.", "Solo se leen valores de celda de XLSX sencillos."))
add("D2", ("Sober institutional report", "Informe institucional sobrio"),
    ("A restrained look for regulators, auditors or committees.", "Un aspecto contenido para comités, auditores o reguladores."),
    ("Any supported data.", "Cualquier dato admitido."),
    ("Build the report from data.txt with gráficos sobrios, no images, typographic cover, method page included. Keep wording formal and short.",
     "Arme el informe con datos.txt, gráficos sobrios, sin fotografías, portada tipográfica y página de método. Redacción formal y breve."),
    ("Editorial chart style and a type cover.", "Estilo de gráficos editorial y portada tipográfica."),
    ("Light back cover.", "Contraportada light."),
    ("Style does not change figures.", "El estilo no cambia las cifras."))
add("D3", ("Keep the classic look", "Mantener el aspecto clásico"),
    ("Continue a series of reports made with the classic charts.", "Continuar una serie de informes hechos con los gráficos clásicos."),
    ("This period's data and, ideally, the previous plan.", "Los datos del período y, si puede, el plan anterior."),
    ("Update last quarter's report with data.csv using gráficos clásicos and the same page order as plan-anterior.json. Tell me which conclusions no longer hold.",
     "Actualice el informe del trimestre anterior con datos.csv usando gráficos clásicos y el mismo orden de páginas de plan-anterior.json. Dígame qué conclusiones ya no se sostienen."),
    ("A new draft plus a list of claims that changed or were refuted.", "Un borrador nuevo y la lista de afirmaciones que cambiaron o se refutaron."),
    ("Compare both versions with quality_diff.", "Comparar ambas versiones con quality_diff."),
    ("Previous approvals do not carry over to changed content.", "Las aprobaciones anteriores no pasan al contenido que cambió."))
add("D4", ("Three-page executive brief", "Minuta ejecutiva de tres páginas"),
    ("The essentials on very few pages.", "Lo esencial en muy pocas páginas."),
    ("A table with the indicators that matter.", "Una tabla con los indicadores que importan."),
    ("Make a three-content-page report from data.csv for the general manager: the three things to know. No contents page, no back cover, no images. List what you left out.",
     "Con datos.csv, haga un informe de tres páginas de contenido para la gerencia general: las tres cosas que debe saber. Sin índice, sin contraportada y sin fotografías. Liste lo que dejó fuera."),
    ("A short report and the list of questions that did not fit.", "Un informe corto y la lista de preguntas que no cupieron."),
    ("One to sixteen content pages.", "De una a dieciséis páginas de contenido."),
    ("Fewer pages means real omissions.", "Menos páginas implica omisiones reales."))

add("I1", ("Apply logo and colours", "Aplicar logotipo y colores"),
    ("Make the report look like your organisation.", "Que el informe se vea como el de su organización."),
    ("PNG or restricted SVG logo; three HEX colours.", "Logotipo PNG o SVG restringido; tres colores HEX."),
    ("Use logo.svg and these colours: primary #0d3352, secondary #3f6b8a, accent #b4752b. Organisation: Example Organisation. Keep favourable and unfavourable colours as they are.",
     "Use logo.svg y estos colores: principal #0d3352, secundario #3f6b8a, acento #b4752b. Organización: Organización Ejemplo. Mantenga los colores de favorable y desfavorable."),
    ("Logo on cover and back cover, colours applied.", "Logotipo en portada y contraportada y colores aplicados."),
    ("Add fonts from the catalogue.", "Añadir tipografías del catálogo."),
    ("No logo on inner pages; accessibility not certified.", "Sin logotipo en páginas interiores; accesibilidad no certificada."))
add("I2", ("Follow a brand manual", "Seguir un manual de marca"),
    ("Translate a manual into what the report can apply.", "Trasladar un manual a lo que el informe puede aplicar."),
    ("The manual pages you may share; logo file.", "Las páginas del manual que pueda compartir; archivo del logotipo."),
    ("Read the brand notes I pasted below, create the identity profile with what the skill supports, and list every rule of the manual that you could not apply.",
     "Lea las notas de marca que pego abajo, cree el perfil de identidad con lo que la Skill admite y liste cada regla del manual que no pudo aplicar."),
    ("A profile plus an explicit gap list.", "Un perfil y una lista explícita de lo no aplicado."),
    ("Ask for contrast warnings.", "Pedir los avisos de contraste."),
    ("Grids, proprietary fonts and clear-space rules are not enforced.", "No se aplican retículas, tipografías propietarias ni zonas de respeto."))
add("I3", ("No logo available", "Sin logotipo disponible"),
    ("A clean identity with just the name.", "Una identidad limpia solo con el nombre."),
    ("The exact legal or trade name.", "El nombre legal o comercial exacto."),
    ("Build the report with the organisation name as a typographic mark, no logo. Primary colour #23403a. Do not invent a logo or symbol.",
     "Arme el informe con el nombre de la organización como marca tipográfica, sin logotipo. Color principal #23403a. No invente logotipo ni símbolo."),
    ("Wordmark on cover and back cover.", "Nombre como marca en portada y contraportada."),
    ("Choose a catalogue font for headings.", "Elegir una tipografía del catálogo para títulos."),
    ("Fonts apply only if installed.", "Las tipografías se aplican solo si están instaladas."))

add("F1", ("Balance sheet between two dates", "Balance entre dos fechas"),
    ("Explain how assets, liabilities and equity changed.", "Explicar cómo cambiaron activos, pasivos y patrimonio."),
    ("Statement TXT per date with account codes and declared relationships.", "Un estado en TXT por fecha, con códigos de cuenta y relaciones declaradas."),
    ("Analyse estado-2025.txt and estado-2026.txt. Show what moved the total, how the mix shifted and what deserves attention. Suggest account hierarchies but ask me before using them.",
     "Analice estado-2025.txt y estado-2026.txt. Muestre qué movió el total, cómo cambió la mezcla y qué merece atención. Sugiera jerarquías de cuentas, pero pregúnteme antes de usarlas."),
    ("Bridge and composition pages, tables with account codes.", "Páginas de aporte y composición y tablas con códigos de cuenta."),
    ("State the unit if the files do not.", "Indicar la unidad si los archivos no la traen."),
    ("No ROE, ROA or efficiency ratios are computed.", "No se calculan ROE, ROA ni eficiencia."))
add("F2", ("Competitive benchmark", "Benchmark competitivo"),
    ("Position your entity against peers.", "Situar a su entidad frente a comparables."),
    ("Same indicators for 2 to 10 entities, two periods.", "Los mismos indicadores para 2 a 10 entidades en dos períodos."),
    ("Using banks.xlsx, show where Example Bank gained and lost ground against its peers between 2025 and 2026, for the steering committee, eight content pages. Do not call any peer the leader unless the data declares which direction is better.",
     "Con banca.xlsx, muestre dónde Banco Ejemplo ganó y perdió terreno frente a sus comparables entre 2025 y 2026, para el comité de dirección, en ocho páginas de contenido. No llame líder a nadie salvo que los datos declaren qué sentido es mejor."),
    ("Position table, rankings, gaps and priorities.", "Tabla de posiciones, rankings, brechas y prioridades."),
    ("Name the focus entity.", "Indicar la entidad foco."),
    ("It does not check that the peers' figures are comparable beyond what the files declare.", "No comprueba que las cifras de los comparables lo sean más allá de lo que declaren los archivos."))
add("F3", ("Income, costs and efficiency", "Ingresos, gastos y eficiencia"),
    ("See whether costs grow faster than activity.", "Ver si los gastos crecen más que la actividad."),
    ("Income, costs and a volume measure.", "Ingresos, gastos y una medida de volumen."),
    ("From data.csv, compare how income, operating expense and volume changed, and compute cost per unit of volume. Tell me which definitions you assumed and ask if the two figures share the same scope.",
     "Con datos.csv, compare cómo cambiaron ingresos, gastos de apoyo y volumen, y calcule el gasto por unidad de volumen. Diga qué definiciones supuso y pregunte si ambas cifras tienen el mismo alcance."),
    ("Comparisons of change plus an arithmetic ratio with its caveats.", "Comparaciones de cambio y un cociente aritmético con sus reservas."),
    ("Ask for a chart per indicator.", "Pedir un gráfico por indicador."),
    ("The ratio has no regulatory definition.", "El cociente no tiene definición normativa."))
add("F4", ("What explains a total", "De qué está hecho un total"),
    ("Break a total change into its declared parts.", "Separar el cambio de un total en sus partes declaradas."),
    ("A total, its parts and your confirmation of the relationship.", "Un total, sus partes y su confirmación de la relación."),
    ("Operating income equals net interest plus fees plus other income; I confirm it. Show how much each part contributed to the change and whether the mix shifted.",
     "Ingresos operativos es igual a margen de intereses más comisiones netas más otros ingresos; lo confirmo. Muestre cuánto aportó cada parte al cambio y si cambió la mezcla."),
    ("Bridge and 100 % composition.", "Gráfico de aportes y composición al 100 %."),
    ("Subtractions are allowed when declared.", "Se admiten restas declaradas."),
    ("If the parts do not add up, it is not decomposed.", "Si las partes no cuadran, no se descompone."))

add("P1", ("Change with a better rule", "Cambios con regla de mejora"),
    ("Separate favourable from unfavourable changes.", "Separar cambios favorables de desfavorables."),
    ("Two periods and the Mejor column.", "Dos períodos y la columna Mejor."),
    ("Compare both periods in data.csv and group the pages into what improved, what worsened and what is neutral.",
     "Compare los dos períodos de datos.csv y agrupe las páginas en lo que mejoró, lo que empeoró y lo neutro."),
    ("Change charts with favourable and unfavourable marks.", "Gráficos de cambio con marcas favorable y desfavorable."),
    ("Limit to selected indicators.", "Limitar a ciertos indicadores."),
    ("Without a declared rule there is no judgement.", "Sin regla declarada no hay juicio."))
add("P2", ("Two specific periods inside a series", "Dos períodos concretos de una serie"),
    ("Compare two chosen months keeping the history visible.", "Comparar dos meses elegidos sin perder la historia."),
    ("A monthly series of three periods or more.", "Una serie mensual de tres períodos o más."),
    ("My data.csv is monthly. Compare May 2026 with April 2026 as the main comparison, and add one page showing the whole series with both months highlighted.",
     "Mi datos.csv es mensual. Haga la comparación principal entre mayo y abril de 2026 y añada una página con la serie completa destacando ambos meses."),
    ("A main comparison plus a highlighted series chart.", "Una comparación principal y un gráfico de serie con los meses destacados."),
    ("Choose any two periods present.", "Elegir cualquier par de períodos presente."),
    ("Series charts need at least 120 mm and no side image.", "Los gráficos de serie necesitan 120 mm y no admiten imagen lateral."))
add("P3", ("Same quarter, previous year", "Mismo trimestre del año anterior"),
    ("Avoid comparing across seasons.", "No comparar estaciones distintas."),
    ("Quarterly data for at least two years.", "Datos trimestrales de al menos dos años."),
    ("Report the latest quarter against the same quarter of the previous year, and mention the quarter just before only as context.",
     "Informe el último trimestre frente al mismo trimestre del año anterior y mencione el inmediatamente anterior solo como contexto."),
    ("Year-on-year main comparison.", "Comparación principal interanual."),
    ("Ask for cumulative and annual growth.", "Pedir acumulado y tasa anual."),
    ("Missing quarters are reported, never filled.", "Los trimestres que falten se informan, no se rellenan."))

add("T1", ("How did we evolve?", "¿Cómo evolucionamos?"),
    ("A narrative over many periods.", "Un relato sobre muchos períodos."),
    ("At least five periods; twelve or more work better.", "Al menos cinco períodos; mejor doce o más."),
    ("Using data.txt, show how the business evolved over the whole series: levels, streaks, peaks and the current position. Six content pages.",
     "Con datos.txt, muestre cómo evolucionó el negocio en toda la serie: niveles, rachas, máximos y posición actual. Seis páginas de contenido."),
    ("Small multiples overview and series pages.", "Vista de mini series y páginas de evolución."),
    ("Show a proportion instead of a count.", "Mostrar una proporción en vez de una cantidad."),
    ("A slope is a description, not a proof of trend.", "Una pendiente describe; no prueba una tendencia."))
add("T2", ("Is anything out of the ordinary?", "¿Hay algo que se salga de lo normal?"),
    ("Find unusual steps worth investigating.", "Encontrar saltos inusuales que investigar."),
    ("Nine or more periods.", "Nueve períodos o más."),
    ("Check the series in data.txt for unusual changes. For each one, show it on the chart and tell me what to verify; do not propose a cause as fact.",
     "Busque cambios inusuales en las series de datos.txt. Muestre cada uno en el gráfico y diga qué verificar; no presente ninguna causa como hecho."),
    ("Flagged steps with a research question.", "Saltos marcados con una pregunta por investigar."),
    ("Add your knowledge of events as hypotheses.", "Aportar hechos conocidos como hipótesis."),
    ("A flag can be a false alarm.", "La marca puede ser una falsa alarma."))
add("T3", ("Seasonality", "Estacionalidad"),
    ("Know whether a pattern repeats every year.", "Saber si un patrón se repite cada año."),
    ("Three complete years of months or quarters.", "Tres años completos de meses o trimestres."),
    ("Does any indicator in data.csv reach its maximum or minimum at the same time every year? Show it only where the engine verifies it.",
     "¿Algún indicador de datos.csv alcanza su máximo o mínimo en el mismo momento todos los años? Muéstrelo solo donde el motor lo verifique."),
    ("Seasonality statements where supported, an abstention otherwise.", "Frases de estacionalidad donde hay respaldo y abstención donde no."),
    ("Combine with year-on-year comparison.", "Combinar con la comparación interanual."),
    ("Past repetition does not guarantee the future.", "Que se haya repetido no garantiza el futuro."))
add("T4", ("Reference projection and scenarios", "Proyección de referencia y escenarios"),
    ("Plan with conditional paths.", "Planificar con trayectorias condicionadas."),
    ("Eight periods or more.", "Ocho períodos o más."),
    ("Give me a reference projection for loans and three scenarios based on variations already observed. Make clear they are conditional and have no probability.",
     "Deme una proyección de referencia de la cartera y tres escenarios con variaciones ya observadas. Deje claro que son condicionados y sin probabilidad."),
    ("Dashed projected values with the backtest error.", "Valores proyectados en trazo discontinuo y con su error fuera de muestra."),
    ("Change the horizon.", "Cambiar el horizonte."),
    ("No prediction intervals; not a forecast to promise.", "Sin intervalos de predicción; no es un pronóstico que prometer."))

add("S1", ("Trend with a declared assumption", "Tendencia con un supuesto declarado"),
    ("Add a test only if you can defend independence.", "Añadir una prueba solo si puede sostener la independencia."),
    ("Five or more periods.", "Cinco períodos o más."),
    ("Describe the trend of complaints. If a significance test is possible, show me the declaration in the review sheet and let me fill it in; never fill it yourself.",
     "Describa la tendencia de los reclamos. Si cabe una prueba de significancia, muéstreme la declaración en la hoja de revisión para que la complete yo; nunca la rellene usted."),
    ("Slope; a p-value only after your declaration and without detected dependence.", "La pendiente; un valor p solo tras su declaración y sin dependencia detectada."),
    ("Stay descriptive.", "Quedarse en lo descriptivo."),
    ("Declaring independence does not make it true.", "Declarar independencia no la hace cierta."))
add("S2", ("Do two indicators move together?", "¿Se mueven juntos dos indicadores?"),
    ("Explore an association without claiming cause.", "Explorar una asociación sin afirmar causa."),
    ("Eight or more paired periods.", "Ocho pares o más."),
    ("Explore whether digital transactions and delinquency move together, in levels and in changes. Tell me if the result depends on a single step.",
     "Explore si las transacciones digitales y la morosidad se mueven juntas, en niveles y en cambios. Diga si el resultado depende de un solo paso."),
    ("Coefficients with their caveats, no p-value.", "Coeficientes con sus reservas, sin valor p."),
    ("Compare as proportions of a total.", "Comparar como proporciones de un total."),
    ("A third variable may explain it; correlation is not cause.", "Una tercera variable puede explicarlo; correlación no es causa."))
add("S3", ("Compare two proportions", "Comparar dos proporciones"),
    ("Difference in percentage points between groups or periods.", "Diferencia en puntos porcentuales entre grupos o períodos."),
    ("Success and total counts in the same unit.", "Recuentos de éxitos y total en la misma unidad."),
    ("Compare the share of tickets solved on time in 2025 and 2026. These are all tickets, not a sample, so report the difference without intervals.",
     "Compare la proporción de casos resueltos en plazo en 2025 y 2026. Son todos los casos, no una muestra: informe la diferencia sin intervalos."),
    ("Both proportions and the difference in pp.", "Ambas proporciones y la diferencia en pp."),
    ("If it is a sample of independent cases, say so and declare it.", "Si es una muestra de casos independientes, decirlo y declararlo."),
    ("A full count has no sampling error.", "Un recuento completo no tiene error de muestreo."))
add("S4", ("Volume or price?", "¿Volumen o precio?"),
    ("Split a change into volume and price effects.", "Separar un cambio en efecto volumen y efecto precio."),
    ("Total, volume and unit price that reconcile.", "Total, volumen y precio unitario que concilien."),
    ("Decompose the change of fee income into number of transactions and average fee. Show whatever remains unexplained.",
     "Descomponga el cambio del ingreso por comisiones en número de transacciones y comisión media. Muestre lo que quede sin explicar."),
    ("Both effects and any residual.", "Ambos efectos y el residuo si lo hay."),
    ("Chart volume and price side by side.", "Graficar volumen y precio lado a lado."),
    ("The identity must reconcile; it is arithmetic, not causation.", "La identidad debe cuadrar; es aritmética, no causalidad."))

add("Q1", ("Audit the file first", "Revisar el archivo primero"),
    ("Catch duplicates, mixed units and incomplete universes.", "Detectar duplicados, unidades mezcladas y universos incompletos."),
    ("The raw file.", "El archivo sin modificar."),
    ("Before any report, inspect data.csv and list duplicates, conflicting values, missing units, gaps and incompatible bases. Do not fix anything silently.",
     "Antes de cualquier informe, revise datos.csv y liste duplicados, valores contradictorios, unidades faltantes, huecos y bases incompatibles. No corrija nada en silencio."),
    ("A problem list with the affected lines.", "Una lista de problemas con las líneas afectadas."),
    ("Ask for a corrected copy after you decide.", "Pedir una copia corregida después de decidir."),
    ("The engine cannot know whether a figure is true.", "El motor no puede saber si una cifra es verdadera."))
add("Q2", ("From a PDF, with your confirmation", "Desde un PDF, con su confirmación"),
    ("Use figures from a document safely.", "Usar con cuidado cifras de un documento."),
    ("The PDF or scan.", "El PDF o el escaneo."),
    ("Transcribe the tables of report.pdf to anchored text with file and line for every figure, show me the transcription and wait for my confirmation before building anything.",
     "Transcriba las tablas de memoria.pdf a texto anclado, con archivo y línea para cada cifra, muéstreme la transcripción y espere mi confirmación antes de construir nada."),
    ("A table for you to check, then the report.", "Una tabla para que la revise y después el informe."),
    ("Ask how many figures were left out.", "Preguntar cuántas cifras quedaron fuera."),
    ("Anchoring proves the figure is on the line, not that it was assigned correctly.", "El anclaje prueba que la cifra está en la línea, no que se asignara bien."))
add("Q3", ("Prepare a complex spreadsheet", "Preparar una planilla compleja"),
    ("Turn a messy workbook into readable input and keep a record.", "Convertir un libro complejo en una entrada legible y dejar registro."),
    ("The workbook; which sheet and range matter.", "El libro; qué hoja y rango importan."),
    ("My workbook has several tables and formulas. Extract only the range I indicate into a simple table, write transformacion.md with source hash, rules and control totals, and tell me that the skill did not verify this step.",
     "Mi planilla tiene varias tablas y fórmulas. Extraiga solo el rango que indico a una tabla simple, escriba transformacion.md con la huella del original, las reglas y los totales de control, y dígame que la Skill no verificó este paso."),
    ("A clean table and a traceable transformation record.", "Una tabla limpia y un registro trazable de la transformación."),
    ("Ask for reconciliation against totals.", "Pedir la conciliación con los totales."),
    ("That transformation is the agent's work, not a verified one.", "Esa transformación es trabajo del agente, no está verificada."))
add("Q4", ("Gaps and missing units", "Huecos y unidades faltantes"),
    ("Decide what to do with incomplete data.", "Decidir qué hacer con datos incompletos."),
    ("A series with gaps.", "Una serie con huecos."),
    ("Build with the data as it is: report the missing periods, do not interpolate, and exclude any figure whose unit is unknown, telling me which.",
     "Construya con los datos tal como están: informe los períodos ausentes, no interpole y excluya las cifras sin unidad, diciéndome cuáles."),
    ("A report that shows its holes.", "Un informe que muestra sus huecos."),
    ("Provide the unit and rebuild.", "Aportar la unidad y reconstruir."),
    ("Lines break at missing periods.", "Las líneas se cortan donde faltan períodos."))

add("N1", ("Thesis and decisions", "Tesis y decisiones"),
    ("A report that argues and ends in actions.", "Un informe que argumenta y termina en acciones."),
    ("Data and the decision to be made.", "Los datos y la decisión por tomar."),
    ("The committee must decide next year's priorities. Open with a one-sentence thesis, order pages as an argument and close with at most four recommendations, each tied to the figures it rests on.",
     "El comité debe decidir las prioridades del próximo año. Abra con una tesis de una frase, ordene las páginas como argumento y cierre con un máximo de cuatro recomendaciones, cada una ligada a las cifras en que se apoya."),
    ("Summary thesis and a decisions page with premises.", "Tesis en el resumen y página de decisiones con sus premisas."),
    ("Ask for items to investigate.", "Pedir puntos por investigar."),
    ("Recommendations are interpretation and need your review.", "Las recomendaciones son interpretación y requieren su revisión."))
add("N2", ("For a non-specialist audience", "Para un público no especialista"),
    ("Same figures, plainer language.", "Las mismas cifras en lenguaje más llano."),
    ("Any data.", "Cualquier dato."),
    ("The readers are community members without financial training. Avoid acronyms, explain each indicator in a short sentence and keep every reservation and negation.",
     "Lo leerán socios sin formación financiera. Evite siglas, explique cada indicador en una frase corta y conserve todas las reservas y negaciones."),
    ("A plainer report with the same certainty.", "Un informe más llano con la misma certeza."),
    ("Check rewrites with style.py.", "Comprobar la reescritura con style.py."),
    ("Readability is not measured automatically.", "La legibilidad no se mide automáticamente."))
add("N3", ("Say what cannot be concluded", "Decir lo que no se puede concluir"),
    ("Make limits explicit to avoid overreading.", "Explicitar los límites para evitar lecturas de más."),
    ("Data and your open questions.", "Los datos y sus preguntas abiertas."),
    ("For each of my questions, state whether it was answered, partly answered or cannot be answered with these files, and what file would be needed.",
     "Para cada una de mis preguntas, diga si quedó contestada, en parte o no se puede contestar con estos archivos, y qué archivo haría falta."),
    ("A coverage table in the review sheet and limits on the pages.", "Una tabla de cobertura en la hoja de revisión y límites en las páginas."),
    ("Add the questions to the request.", "Añadir las preguntas a la solicitud."),
    ("Coverage is the writer's judgement.", "La cobertura es juicio de quien redacta."))

add("H1", ("Use my image library", "Usar mi biblioteca de imágenes"),
    ("Add imagery that supports, without crowding charts.", "Añadir imágenes que acompañen sin aplastar los gráficos."),
    ("A folder of images you may use; who is in them.", "Una carpeta de imágenes que pueda usar; quién aparece en ellas."),
    ("Catalogue the folder fotos, look at each image, tag any with minors, and use them with fotografía en la mayoría de las páginas only where relevant. Tell me what was discarded and why.",
     "Catalogue la carpeta fotos, mire cada imagen, etiquete las que tengan menores y úselas con fotografías en la mayoría de las páginas solo donde sean pertinentes. Dígame cuáles descartó y por qué."),
    ("Selected images with reasons and the embedded resolution.", "Imágenes elegidas con sus razones y la resolución incrustada."),
    ("Set the output for print (300 ppi).", "Pedir salida para impresión (300 ppp)."),
    ("Rights are your declaration; relevance needs your eyes.", "Los derechos son su declaración; la pertinencia requiere sus ojos."))
add("H2", ("Cover and back cover only", "Solo portada y contraportada"),
    ("Keep interior pages clean.", "Mantener limpias las páginas interiores."),
    ("Two or three images.", "Dos o tres imágenes."),
    ("Use fotografía institucional: cover, contents and back cover only. Keep inner pages for charts.",
     "Use fotografía institucional: solo portada, índice y contraportada. Deje las páginas interiores para los gráficos."),
    ("Images on the front and back matter.", "Imágenes en las páginas de apertura y cierre."),
    ("Choose a split cover.", "Elegir portada dividida."),
    ("An image under 150 ppi is rejected.", "Se descarta una imagen de menos de 150 ppp."))
add("H3", ("Audit a catalogue", "Auditar un catálogo"),
    ("Know which images are usable before building.", "Saber qué imágenes sirven antes de construir."),
    ("The image folder.", "La carpeta de imágenes."),
    ("Without building a report, review the images in fotos: resolution, possible people or minors, clichés, unknown rights. Propose which to keep; do not publish or upload them anywhere.",
     "Sin construir el informe, revise las imágenes de fotos: resolución, posibles personas o menores, clichés y derechos desconocidos. Proponga cuáles conservar; no las publique ni las suba a ningún sitio."),
    ("A short table per image.", "Una tabla breve por imagen."),
    ("Add concepts to each image.", "Añadir conceptos a cada imagen."),
    ("Your AI provider receives the images the agent opens.", "Su proveedor de IA recibe las imágenes que el agente abra."))

add("R1", ("Guide my review", "Guíeme en la revisión"),
    ("Review efficiently without skipping the risky parts.", "Revisar con eficiencia sin saltar lo delicado."),
    ("A built report.", "Un informe construido."),
    ("Open the review sheet with me: tell me which texts have warnings or objections, what is interpretation and what each page must show. Do not decide for me.",
     "Revise conmigo la hoja de revisión: qué textos tienen avisos u objeciones, qué es interpretación y qué debe mostrar cada página. No decida por mí."),
    ("A prioritised review path.", "Un recorrido de revisión priorizado."),
    ("Start with pages with charts.", "Empezar por las páginas con gráficos."),
    ("Only you can approve.", "Solo usted puede aprobar."))
add("R2", ("Apply my decisions", "Aplicar mis decisiones"),
    ("Rebuild keeping what you already accepted.", "Reconstruir conservando lo que ya aceptó."),
    ("decisiones.json exported by you.", "El decisiones.json que usted exportó."),
    ("Apply decisiones.json: read every comment, including those on accepted texts, fix the plan, rebuild with the approvals and tell me what became pending again and why.",
     "Aplique decisiones.json: lea todos los comentarios, también los de textos aceptados, corrija el plan, reconstruya con las aprobaciones y dígame qué volvió a quedar pendiente y por qué."),
    ("A new version with only changed items pending.", "Una versión nueva con pendiente solo lo que cambió."),
    ("Add review notes for each change.", "Añadir notas de revisión por cambio."),
    ("The agent must not edit the decisions file.", "El agente no debe modificar el archivo de decisiones."))
add("R3", ("What changed between versions?", "¿Qué cambió entre versiones?"),
    ("Make sure nothing was lost when fixing something.", "Asegurar que no se perdió nada al corregir."),
    ("Two output folders.", "Dos carpetas de salida."),
    ("Copy the current output before changing it, rebuild, then compare both versions and report any lost figure, source, warning or smaller type.",
     "Copie la salida actual antes de cambiarla, reconstruya, compare ambas versiones e informe cualquier cifra, fuente o aviso perdido, o letra más pequeña."),
    ("A difference report with regressions flagged.", "Un informe de diferencias con las regresiones marcadas."),
    ("Declare expected changes.", "Declarar los cambios esperados."),
    ("It does not say which version is better.", "No dice cuál versión es mejor."))

add("A1", ("My questions, in my order", "Mis preguntas, en mi orden"),
    ("Control the argument page by page.", "Controlar el argumento página a página."),
    ("Exact indicator names as in the data.", "Nombres de indicador exactos como en los datos."),
    ("Create a brief with these questions in this order, each with its indicators and preferred chart, and complete the remaining pages with your own. Say if a chart is not valid for that data.",
     "Cree un resumen de requisitos con estas preguntas en este orden, cada una con sus indicadores y gráfico preferido, y complete las páginas restantes. Diga si un gráfico no sirve para esos datos."),
    ("Your questions first, engine questions after.", "Primero sus preguntas y después las del motor."),
    ("Fix the image per page.", "Fijar la imagen por página."),
    ("Unknown keys or invalid charts are rejected.", "Se rechazan claves desconocidas o gráficos no válidos."))
add("A2", ("Reproduce and verify", "Reproducir y verificar"),
    ("Check that a report matches its inputs.", "Comprobar que un informe corresponde a sus entradas."),
    ("Original inputs, plan and output folder.", "Entradas originales, plan y carpeta de salida."),
    ("Run verify on the folder salida with the same data, request and plan, and explain the result without rebuilding anything.",
     "Ejecute verify sobre la carpeta salida con los mismos datos, solicitud y plan, y explique el resultado sin reconstruir nada."),
    ("PASS or FAIL with the checks behind it.", "PASS o FAIL con las comprobaciones que lo respaldan."),
    ("Check the package hash too.", "Comprobar también la huella del paquete."),
    ("Only with the same engine version; a match is not truth.", "Solo con la misma versión del motor; coincidir no es ser cierto."))
add("A3", ("Choose the chart for the question", "Elegir el gráfico para la pregunta"),
    ("Replace a chart that needs explaining.", "Sustituir un gráfico que necesita explicación."),
    ("A built report and the page number.", "Un informe construido y el número de página."),
    ("Page 4 is hard to read. Try the compositions and charts that answer the same question, keep every figure and source, and show me the options before choosing.",
     "La página 4 cuesta leerla. Pruebe las composiciones y gráficos que contesten la misma pregunta, conserve todas las cifras y fuentes y muéstreme las opciones antes de elegir."),
    ("Alternatives measured in the browser.", "Alternativas medidas en el navegador."),
    ("Use automatic composition.", "Usar composición automática."),
    ("The engine scores geometry, not taste.", "El motor puntúa geometría, no gusto."))

add("X1", ("Property administration: common expenses", "Administración de edificios: gastos comunes"),
    ("Explain the monthly expenses to the committee.", "Explicar los gastos del mes al comité."),
    ("Expenses by category for at least two months; no resident names.", "Gastos por categoría de al menos dos meses; sin nombres de residentes."),
    ("From gastos.csv, report to the building committee what changed between April and May, which categories explain most of the change and what should be checked. Do not include any personal data.",
     "Con gastos.csv, informe al comité de administración qué cambió entre abril y mayo, qué partidas concentran el cambio y qué conviene verificar. No incluya datos personales."),
    ("Changes, shares and items to verify.", "Cambios, pesos y puntos por verificar."),
    ("Add the whole series if you have it.", "Añadir la serie completa si la tiene."),
    ("Declare the total-and-parts relationship to decompose it.", "Declare la relación total y partes para descomponerlo."))
add("X2", ("Retail sales by store", "Ventas por local"),
    ("Compare stores and periods.", "Comparar locales y períodos."),
    ("Sales, tickets and units for up to ten stores.", "Ventas, boletas y unidades de hasta diez locales."),
    ("Compare my stores in ventas.csv between the two seasons: which grew through more tickets and which through a higher average ticket.",
     "Compare mis locales de ventas.csv entre las dos temporadas: cuáles crecieron por más boletas y cuáles por un ticket medio mayor."),
    ("Rankings and a volume-and-price reading.", "Rankings y una lectura de volumen y precio."),
    ("Group stores if there are more than ten.", "Agrupar locales si son más de diez."),
    ("Grouping done by the agent is not verified by the skill.", "La agrupación hecha por el agente no la verifica la Skill."))
add("X3", ("Human resources indicators", "Indicadores de personas"),
    ("Report headcount, turnover and training.", "Informar dotación, rotación y capacitación."),
    ("Aggregated indicators only; never individual records.", "Solo indicadores agregados; nunca registros individuales."),
    ("Using only the aggregated file personas.csv, report what changed in headcount, turnover, training and accidents. Do not ask for or include individual data.",
     "Con el archivo agregado personas.csv, informe qué cambió en dotación, rotación, capacitación y accidentes. No pida ni incluya datos individuales."),
    ("A sustainability-style report.", "Un informe tipo sostenibilidad."),
    ("Declare which direction is better.", "Declarar qué sentido es mejor."),
    ("Small groups may identify people: check before sharing.", "Los grupos pequeños pueden identificar personas: revíselo antes de compartir."))
add("X4", ("Project portfolio", "Cartera de proyectos"),
    ("Show progress, deviation and budget use.", "Mostrar avance, desviación y uso del presupuesto."),
    ("Planned and actual values per project or month.", "Valores planificados y reales por proyecto o mes."),
    ("From proyectos.csv, show planned against actual progress and spending, flag the projects with the largest gap and say what evidence is missing to explain it.",
     "Con proyectos.csv, muestre avance y gasto planificados frente a reales, marque los proyectos con mayor brecha y diga qué falta para explicarla."),
    ("Gaps and a follow-up list.", "Brechas y una lista de seguimiento."),
    ("Treat plan and actual as two entities or two periods.", "Tratar plan y real como dos entidades o dos períodos."),
    ("No schedule or Gantt charts.", "No hay cronogramas ni diagramas de Gantt."))
add("X5", ("Transport operations", "Operación de transporte"),
    ("Understand cost, punctuality and fleet use.", "Entender costo, puntualidad y uso de la flota."),
    ("Trips, kilometres, cost, punctuality and fleet for two periods.", "Envíos, kilómetros, costo, puntualidad y flota en dos períodos."),
    ("With operacion.json, explain why cost rose, how punctuality moved and whether the new trucks are paying off. Show cost per shipment and per tonne and state their limits.",
     "Con operacion.json, explique por qué subió el costo, cómo va la puntualidad y si la flota nueva rinde. Muestre costo por envío y por tonelada con sus límites."),
    ("Ratios with caveats and a decisions page.", "Cocientes con reservas y una página de decisiones."),
    ("Add the monthly series.", "Añadir la serie mensual."),
    ("Why cost rose can only be a hypothesis.", "Por qué subió el costo solo puede ser hipótesis."))
add("X6", ("School or institution board", "Junta de un colegio o institución"),
    ("Bring a small board the year's picture.", "Llevar a una junta pequeña la foto del año."),
    ("Enrolment, withdrawals, attendance, results; aggregated.", "Matrícula, retiros, asistencia y resultados, agregados."),
    ("Prepare a five-page report for the parents' board comparing both years and the neighbouring school: why did withdrawals rise and what should we concentrate on? Treat causes as hypotheses.",
     "Prepare un informe de cinco páginas para la junta de padres comparando ambos años y el colegio vecino: ¿por qué subieron los retiros y en qué concentrarnos? Trate las causas como hipótesis."),
    ("Comparisons, a hypothesis list and next data to gather.", "Comparaciones, hipótesis y los datos que conviene reunir."),
    ("Remove the comparator school.", "Quitar el colegio comparador."),
    ("Schools of different size are not comparable in raw counts.", "Colegios de distinto tamaño no se comparan en recuentos brutos."))

TEXT = {
    "en": {"title": "Prompt library", "other": "[Español](PROMPT-LIBRARY.es.md)", "self": "**English**",
           "intro": "{n} prompts to copy into your agent. Replace file names and figures with yours. **Reports come out in Spanish**, the only report language the engine supports, even when you write in English. No prompt can approve a report.",
           "labels": ("Objective", "Data needed", "Prompt", "Expected result", "Options", "Limits"), "index": "Index",
           "back": "[Back to the README](../README.md)"},
    "es": {"title": "Biblioteca de prompts", "other": "[English](PROMPT-LIBRARY.md)", "self": "**Español**",
           "intro": "{n} prompts para copiar en su agente. Cambie los nombres de archivo y las cifras por los suyos. **Los informes salen en español**, el único idioma de informe que admite el motor. Ningún prompt puede aprobar un informe.",
           "labels": ("Objetivo", "Datos necesarios", "Prompt", "Resultado esperado", "Opciones", "Límites"), "index": "Índice",
           "back": "[Volver al README](../README.es.md)"},
}


def render(lang: str) -> str:
    i = 0 if lang == "en" else 1
    t = TEXT[lang]
    out = [f"# {t['title']}", "", f"{t['self']} · {t['other']} · {t['back']}", "", t["intro"].format(n=len(P)), "",
           f"## {t['index']}", ""]
    for letter, *names in CATEGORIES:
        items = [p for p in P if p[0][0] == letter]
        out.append(f"- **{names[i]}**: " + " · ".join(f"[{p[0]}](#{p[0].lower()})" for p in items))
    for letter, *names in CATEGORIES:
        out += ["", f"## {names[i]}"]
        for ident, title, goal, data, prompt, result, options, limits in (p for p in P if p[0][0] == letter):
            labels = t["labels"]
            out += ["", f'<a id="{ident.lower()}"></a>', "", f"### {ident} · {title[i]}", "",
                    f"**{labels[0]}:** {goal[i]}  ", f"**{labels[1]}:** {data[i]}", "", f"**{labels[2]}**", "", "```text",
                    prompt[i], "```", "", f"**{labels[3]}:** {result[i]}  ", f"**{labels[4]}:** {options[i]}  ",
                    f"**{labels[5]}:** {limits[i]}"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    assert len({p[0] for p in P}) == len(P), "duplicate identifiers"
    assert all(p[0][0] in {c[0] for c in CATEGORIES} for p in P)
    for language, name in (("en", "PROMPT-LIBRARY.md"), ("es", "PROMPT-LIBRARY.es.md")):
        (DOCS / name).write_text(render(language), encoding="utf-8", newline="\n")
    print(f"{len(P)} prompts per language in {len(CATEGORIES)} categories")
