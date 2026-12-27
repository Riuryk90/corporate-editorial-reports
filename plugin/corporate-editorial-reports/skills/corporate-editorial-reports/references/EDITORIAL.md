# Criterio editorial

## Antes de escribir
1. **Tesis**: una frase que responda lo que la persona necesita decidir. Es el titular del resumen.
2. **Argumento**: ordena las páginas como se lo contarías a un directorio: dónde estamos → qué lo mueve → dónde no avanzamos → qué hacer.
3. Por página: su propósito, **una** pregunta, **una** conclusión, la evidencia que la prueba y la jerarquía (qué se ve primero).
4. Relación entre páginas: cada una debe llevar a la siguiente; si dos dicen lo mismo, fúndelas.

## Argumento de cada tema
Responde, en la medida en que los datos lo permitan: qué ocurrió · por qué merece atención · qué lo respalda · qué podría implicar · qué **no** puede concluirse · qué conviene comprobar o decidir. No es una plantilla: no repitas las seis partes en cada página ni rellenes la que no tengas.

## Audiencia
Cambia la profundidad y el vocabulario, nunca el significado. Directorio: la decisión primero, pocas cifras. Finanzas y auditoría: base, unidad, alcance y conciliación visibles. Operaciones y tecnología: dónde ocurre y qué medir. Clientes o público general: sin siglas sin explicar. En todos: mismas cifras, negaciones, reservas y grado de certeza.

## Niveles de análisis
No son adornos: cada nivel exige algo distinto. Sube de nivel solo cuando los datos lo sostengan.
| Nivel | Qué dice | Cómo se escribe |
|---|---|---|
| Descripción | cuánto hay y cuánto cambió | afirmaciones calculadas (`fact`) |
| Comparación | frente a qué: otro período, otra entidad, otra partida | afirmaciones calculadas (`compare_*`, `rank`, `gap`, `share`) |
| Interpretación analítica | qué relación muestran dos o más hechos: cambio de mezcla, concentración, compensación | `reading`, `strength`, `weakness`, con `basis` |
| Implicación ejecutiva | qué significa para quien decide: qué vigilar, qué queda expuesto | `implication`, con `basis` y en condicional si no está demostrado |
| Hipótesis y recomendación | causa posible o acción | `hypothesis` («podría», y cómo comprobarlo), `recommendation`, `research` |

Una página buena no se queda en la descripción: el gráfico ya la muestra.

## Informes financieros
Busca, **si los datos lo permiten**:
- cambios de composición del activo, del pasivo o de los ingresos (`share`, `bridge`);
- relaciones entre indicadores: lo que crece y lo que no lo acompaña (`compare_change`);
- concentraciones: una partida que explica casi todo el cambio o depende casi todo el total;
- riesgos potenciales, dichos como potenciales y con lo que falta para medirlos;
- compensaciones: qué se gana y qué se cede a la vez;
- las preguntas que un comité haría y qué archivo las respondería.

No inventes causalidad, ratios, promedios del sector, contexto externo ni conclusiones sin sustento. Con dos períodos no hay tendencia.

## Lenguaje
Técnico, formal y preciso, pero natural: frases cortas, un sujeto claro, sin jerga hueca ni adjetivos de venta. «El fondeo se desplaza hacia depósitos a plazo» antes que «se observa una interesante dinámica de fondeo».

## Titulares
- Concluyen; no nombran el tema ni solo la posición. No: «Banco A, 3.º de 6 en ingresos». Sí: «El margen de intereses aporta casi todo el alza».
- Una línea, dos como mucho. Sin adjetivos que los datos no sostengan.

## Frases
- Un titular interpretativo es legítimo y deseable; queda «por revisar» aunque parafrasee una cifra calculada.
- Cada una añade algo que el gráfico no dice por sí solo: una relación, un contraste, una condición, una decisión. Si solo repite la cifra, bórrala.
- Entre 2 y 3 por página; las recomendaciones, concretas y con a quién o qué medir.
- Di qué **no** se puede saber con estos datos y qué pedir.

## Pertinencia, identificación y precisión
Son reglas para ti: **el motor no las comprueba**.

**Qué es cada texto**
- **Hecho:** lo que los datos miden.
- **Interpretación:** qué relación muestran dos o más hechos.
- **Recomendación:** una acción, apoyada en las cifras que la motivan.
- **Condición metodológica:** lo que hay que confirmar para comparar o decidir (definiciones, perímetro, fechas de corte). No la sostiene ninguna cifra: no la presentes como recomendación ni le busques una.

**Evidencia pertinente.** Revisa cada entrada de `basis` y `evidence`: mismo indicador, entidad, período y relación de los que habla la frase. Si al quitarla la frase no pierde apoyo, sobra. No heredes la del titular, del bloque vecino ni de la página. Si no hay ninguna pertinente, cambia la frase, déjala como hipótesis o por investigar, o quítala.

**Cada cifra se identifica sola:** entidad, indicador, período, unidad y, si compara, frente a qué. La cifra de otra entidad nunca aparece junto a la propia sin su nombre; si el nombre no cabe, quita la cifra.

**Precisión y unidades.** Una misma magnitud se escribe igual en texto, cifra destacada, tabla y gráfico. No redondees a mano: elige otro hecho o reformula. No confundas porcentaje, puntos porcentuales y puntos básicos, ni cambio absoluto con relativo.

## Editar sin cambiar el sentido
Quita introducciones, adjetivos sin medida y frases que repiten el gráfico. No conviertas «podría» en «es», no quites un «no», no cambies período, unidad, sujeto ni dirección. Comprueba con `engine/tools/style.py`.

- **No pierdas la trazabilidad al pulir.** Una frase calculada reescrita con tus palabras deja de estar verificada y pasa a llevar ◇. Deja los hechos como `{A1}` y pon tu voz en el titular o la entradilla.
- **Lee el texto ya resuelto**, no la plantilla: «1 indicador», «1 de 13 … retroceden» o «73 miles» se reformulan (nombra el indicador o la cosa contada).
- **Jerarquía:** primero la conclusión, luego la cifra que la prueba, al final la reserva o condición.
- **Legibilidad:** si un texto nuevo obliga a reducir letra o gráficos, acórtalo o quita una frase.

## Composición y ritmo
- Alterna de verdad: densidad (tabla) y aire (cifra protagonista); no tres páginas con la misma forma.
- La foto es argumento o no está. No la alternes por decorar. Ante una metáfora forzada, página sin foto.
- Resumen con protagonismo: tesis, hasta cuatro cifras y en página propia si el informe tiene ocho o más páginas de contenido.
- Titular que se lee en cinco segundos; detalle para quien se quede.
- Si sobra espacio: agrupa, amplía la exhibición, cambia de composición o fusiona páginas. No rellenes con texto redundante ni con decoración.
- Un gráfico que necesita explicación está mal elegido: cambia de forma antes que alargar la leyenda.

## Fotografía conceptual
| La conclusión habla de | Buscar |
|---|---|
| eficiencia, disciplina | ensayo, ballet, precisión |
| protección, riesgo, cobertura | esgrima, resguardo |
| futuro, estrategia | camino que llega al horizonte |
| coordinación, equipo | deporte de equipo, cordada |
| solidez, patrimonio | estructuras o montañas firmes (con medida) |
| orientación, decisiones | faro |

Evita: asociaciones literales (monedas, gráficos en pantalla), oficinas y trajes salvo que se pidan, demasiados paisajes. Nunca imágenes con menores. Portada y contraportada a sangre; interiores por debajo del 50 % de la página.

## Gráficos
El que responde la pregunta. Barras desde cero; puntos y pendientes pueden usar escala acotada, declarándolo. No inventes series: con dos períodos no hay tendencia. Unidades distintas no comparten escala.
