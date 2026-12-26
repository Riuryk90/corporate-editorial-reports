# Informe comparativo horizontal (A4 o carta), una pregunta por página 

Ruta principal de Community 1.0.0. Las marcas **[EXPERIMENTAL]** de las secciones siguientes indican cómo se construyó y probó cada parte: sin validación independiente.

Ruta aparte del motor multipágina (`report_build.py` no cambia). Sin validación independiente; probada solo con Python
3.12.3 y Edge en Windows 11. Un código de salida 0 **no** significa informe aprobado.

```
solicitud → request_brief → datos (inputs: TXT, CSV, XLSX, DOCX, JSON → txt_intake)
          → report-input v0.2 → validate_input + evidence_ledger + editorial_composer
          → pageplan (preguntas, composición) → report-input con preguntas como secciones y respuestas como afirmaciones
          → mismas tres etapas → premium (páginas, gráficos) → cabida medida → revisión propia → HTML / PDF

No es un motor aparte: validación, libro de evidencia, composición semántica, política numérica, identidad e inspección del
PDF son los del resto del producto; aquí solo se planifica y dibuja la maquetación horizontal.
```

## Uso

```powershell
python -I -B -X utf8 tools/question_report.py --request solicitud.txt --data p1.txt p2.txt --organization "Nombre" --out salida --pdf
```

Opciones: `--brief resumen.json` (en lugar de `--request`), `--identity perfil.json`, `--photos catalogo.json`, `--pages N`,
`--approvals decisiones.json` (con `--plan`: decisiones exportadas por la persona desde `review.html`),
`--review-notes notas.json` (texto anterior y nota del redactor por clave, para la revisión diferencial),
`--photography institucional|premium|visual` (preferencia fotográfica; manda sobre la solicitud),
`--draft` (borrador parcial cuando faltan datos), `--originals` (transcripción anclada a líneas de un original), `--verify`
(reconstruye y compara con el HTML escrito).

## Informe redactado por el agente (`--facts` / `--plan`)

```
--facts  → facts.json (cifras citables con identificador) + plan-draft.json (esqueleto sin redacción)
--plan   → narrative + assertions + claims_check (reglas sobre la redacción) → afirmaciones pendientes en el libro
          → compose (composiciones declaradas, dos pasadas medidas) → planned (revisión) → HTML / PDF + build.json
                  + review.html (hoja de revisión)
--plan … --verify  → reconstruye, compara y comprueba en disco texto, cifras, filas y huellas
```

El agente redacta y compone; las cifras solo se citan como `{hecho}`. No admite HTML, CSS ni JavaScript. Las reglas de
redacción son léxicas y de cifras: atrapan errores frecuentes (causas, tendencias, comparaciones y superlativos falsos) y
**no** demuestran que un texto sea cierto. Toda interpretación queda pendiente de revisión humana. Los estados
financieros en TXT con cabecera y tabla de cuentas los lee `statements.py`: relaciones declaradas (también con restas) y
«mejor» declarado; nada se deduce de los códigos sin confirmación.

### Afirmaciones calculadas (CER-MACRO-07)

El plan puede pedir `claims`: comparaciones de cambio o de nivel, posición, extremos, mayor cambio, peso en un total,
conteos y juicios de mejora. `claims.py` las calcula sobre los datos, redacta la frase y le da un veredicto:

| Veredicto | Significado | Efecto |
|---|---|---|
| verificada | los datos la sustentan | se escribe; una frase `fact` hecha solo de ellas queda como dato calculado |
| refutada | el redactor esperaba (`expect`) otra cosa; en un empate, nombrar a uno solo también | el informe no se construye |
| insuficiente | unidades o períodos no comparables, «mejor» sin declarar, causas, porcentajes engañosos | error si se usa |

El resto del texto queda **pendiente de revisión**. La verificación cubre aritmética, orden y composiciones declaradas;
no la fuente, la causa ni la prosa. Sin «mejor» declarado, el valor más alto no se trata como el mejor ni se habla de
quién encabeza.

### Control semántico de dos canales y revisión (CER-MACRO-08, plan 0.2)

| Canal | Cómo está construido | Requisito | Puede figurar como verificado |
|---|---|---|---|
| factual | solo afirmaciones (`{A1}`) y conectores | afirmación verificada | sí |
| interpretive | texto libre (titulares, lecturas, hipótesis, recomendaciones, entradillas, notas) | `basis`: afirmaciones verificadas | no |
| label | título, rótulos, temas y preguntas | ninguno (`question` debe ser «¿…?») | no |

El canal lo decide la estructura, no las palabras ni el `kind`. El plan 0.1 se rechaza. Todo texto libre del
redactor lleva ◇ en el documento **también después de aprobar**, igual que los rótulos que afirman algo (el título y las
preguntas no se marcan): aceptar un texto no lo convierte en un dato calculado.

`review.py` escribe `review.html`, autónoma y sin red: página, texto, canal, evidencia, operación, fuente, veredicto y
estado, con aceptar, pedir corrección o excluir. El archivo exportado se aplica con `--approvals`. La aprobación tiene tres
niveles (CER-RELEASE-CLOSURE-01, **[EXPERIMENTAL]**): texto (huella del texto, su evidencia completa, método, supuestos y
límites; en lo libre, también todos los datos), página (huella de lo que se ve en un dibujo neutro) y versión (huella del
documento completo). Lo que cambia se invalida y la aprobación integral caduca. Los supuestos de independencia solo los
declara una persona en la misma hoja; sin ellos no hay intervalos ni valores p.
Estados: borrador generado · validación técnica superada o no · pendiente de revisión editorial · correcciones requeridas ·
aprobado por el propietario. `ready_for_review` no es aprobación; sin medición en navegador no hay aprobación; una
afirmación refutada impide construir. **El archivo de decisiones no está firmado:** no prueba quién lo escribió.

Afirmaciones nuevas: `gap` (distancia cuantificada con otra entidad) y `period` en `count` con `what: lead`. La regla
`LEVEL-CHANGE` rechaza presentar un cambio como saldo o al revés. Composición nueva: `register` (recomendaciones junto a
sus premisas).

### Revisión de la persona: diferencial, cobertura y borradores (CER-MACRO-08-R1, **[PROPUESTO]**)

- Con `--approvals`, la hoja marca cada texto como sin cambios, cambió, nuevo o con corrección pendiente; muestra el texto y
  el comentario anteriores y las notas de `--review-notes`, lista los textos retirados y abre filtrada en lo que cambió o
  falta. Una decisión cuya huella ya no coincide queda invalidada y no se reexporta.
- `coverage` en el plan declara cada pregunta como `answered`, `partial` o `unanswerable`; va a la hoja como juicio sin
  verificar.
- `kind: implication` (implicación ejecutiva) es interpretación, como las lecturas y las hipótesis.
- La ruta sin `--plan` es un **borrador de planificación**: se rotula «no aprobable», no tiene hoja y rechaza `--approvals`.
- `decisiones.json` no es una firma ni autentica a quien lo exportó.

### Composición y portadas

- `"composition": "auto"` (o `alternatives`): `variants.py` mide las candidatas en el navegador (composición, escala
  `normal`/`grande`, con o sin la foto `optional`), descarta las que no caben y elige por geometría; deja registro en
  `composition_choices`. No juzga gusto.
- `summary.layout`: `with_index` u `own_page`, con hasta cuatro `figures`.
- `cover.style`: `full`, `split` o `type`; `back.style`: `panel` o `light`.

#### Validación multidisciplinaria (CER-RELEASE-01, **[EXPERIMENTAL]**)
Seis escenarios ficticios (banca, cooperativa, turismo, logística, tecnología, personas y medio ambiente) generados desde el paquete instalado. Corregido a partir de defectos reproducidos: «sin índice/portada/contraportada/fotografías» y las páginas escritas en letras se respetan; «1er semestre 2025» y «segundo trimestre de 2025» son períodos; una celda «Mejor» vacía al final de una fila de hoja de cálculo ya no descarta la fila; sin índice el resumen va en su propia página; la organización del perfil de identidad es la emisora si no se indica otra; una fotografía opcional sale de una composición fijada cuando la estrecha o desborda; los nombres largos ya no se montan sobre las barras ni se salen de `slope`; un cociente entre recuentos ínfimo se lee «por cada mil» y uno de una medida conserva su unidad; «1 incidentes» se escribe en singular. `per_label` da el singular de `per` («camión en flota») y `index.photo` fija o quita la foto del índice. No es una prueba independiente: los planes los redactó quien conoce el motor.

## Datos

CSV, XLSX, DOCX y JSON se convierten a la misma disposición que un TXT. PDF, imágenes y texto narrativo no se leen: se
transcriben con columnas «Archivo» y «Línea». `Composición: Total = A + B` declara una suma, que solo se usa si cuadra.

## Disposición

Separador `|`, `;` o tabulador. Líneas de contexto: `Entidad:`, `Entidad foco:`, `Período:`, `Fuente:`.

```
Período: 2025
Fuente: Cuadro ficticio 2025
Entidad foco: Banco A
Indicador | Unidad | Banco A | Banco B | Mejor
ROE | % | 12,1 | 13,4 | mayor
```

También: columnas de período (`Indicador | Unidad | 2025 | 2026`), formato largo
(`Entidad | Indicador | Unidad | Período | Valor`) y `Indicador: valor unidad`.

Reglas: ninguna línea se descarta en silencio; un número ambiguo («1.234» sin otra pista) se rechaza; un dato ausente es un
hueco, no un cero; dos valores distintos para lo mismo no se usan; «mejor» solo se interpreta si la columna lo declara.

## Fotografías

`python -I -B -X utf8 tools/photo_library.py scan CARPETA --out catalogo.json` crea el catálogo, que debe revisarse a mano.
Se elige por concepto, formato del hueco y resolución, sin repetir; `menores` nunca; `oficina`, `traje` y `generica` se excluyen
si la solicitud lo pide. La preferencia `institucional`, `premium` («mayoría de las páginas») o `visual` («en todas las
páginas») cambia cuánto se intenta colocar fotografía; nunca es una cuota ni desplaza gráficos o tablas. Con Pillow (opcional) se recorta al punto focal y se reduce; en todo caso sin metadatos. Una fotografía no es evidencia. Sin `distribution: true` el informe es de uso privado.

### Dirección artística (CER-MACRO-09, **[EXPERIMENTAL]**)

Si el plan trae `art_direction`, `tools/art_direction.py` elige las fotos y `photo.id` deja de ser obligatorio. Sin ese
bloque, el comportamiento no cambia. No lee ni escribe texto ni cifras: cambiar de fotografía no altera las huellas de
revisión.

```json
"art_direction": {"sector": "…", "audience": "…", "objective": "…", "subjects": ["ciudad"], "output": "pantalla",
                  "cover": {"function": "identidad", "concepts": ["vision"]},
                  "back": {"function": "estrategica", "concepts": ["horizonte"]}}
"photo": {"placement": "side-right", "why": "…", "function": "operacion", "subjects": ["cajeros"],
          "concepts": ["precision"], "optional": true}
```

- **Relación con la página:** directa (`photo.subjects`), sectorial (`art_direction.subjects`; en una página interior solo si
  además comparte una idea) o metáfora (`concepts`). Sin relación, se descarta.
- **Puertas:** menores, exclusiones de la solicitud, recorte admitido, ≥ 150 ppp sin ampliar, sujeto conservado, sin
  repetidas ni casi duplicadas, y cliché solo con relación directa. Sin candidata, la página va sin foto y no se dibuja
  ningún motivo de relleno.
- **Catálogo:** `subjects`, `concepts`, `functions`, `authenticity`, `cliches`, `subject_box`, `people`, `tags`. Los anota
  quien mira cada imagen; el motor no comprueba que sean ciertos. `tools/art_direction.py measure` añade nitidez, color y
  huella de duplicados (requiere Pillow).
- **Salida:** `photo-selection.json` (asignadas, descartadas con motivo, huecos sin candidata, licencia declarada).
- Los umbrales son hipótesis de partida. No busca, descarga ni genera imágenes.

### Inspección editorial e indicadores derivados (CER-QUALITY-01, **[EXPERIMENTAL]**)

- `tools/quality.py` inspecciona el informe escrito y deja `quality-report.json`; la ruta redactada lo ejecuta sola. Controles
  deterministas (superposiciones, signos sin leyenda, contraste sobre fondo liso, huecos, índice, tablas, repeticiones, PDF),
  puntuación técnica ponderada con su cobertura y contador de ciclos (tres). Si falla la integridad numérica o semántica no
  hay nota. No mide estética, no cambia el estado del informe ni lo aprueba.
- `claims` admite `ratio` (`indicator`, `per`): cuenta/cuenta, dinero/cuenta o dinero/dinero en la misma unidad. Es un
  cociente aritmético, sin definición normativa; su pertinencia la decide quien redacta.

#### Consolidación (CER-QUALITY-01-R1, **[EXPERIMENTAL]**)

- Controles añadidos: geometría de cada gráfico frente a la cifra escrita, leyendas, gráficos vecinos, jerarquía,
  consistencia de cuerpos, interlineado, longitud de línea, cortes, márgenes, columnas y reducción de letra entre ciclos.
  Cada control declara si es regla comprobada, hipótesis experimental o criterio humano, y se listan los que no existen.
- `tools/quality_diff.py ANTES DESPUES` compara dos versiones (tamaños, jerarquía, márgenes, superposiciones, contraste,
  huecos, cifras, fuentes, avisos, gráficos, tablas y encuadres) y clasifica cada diferencia; no usa píxeles.
- Los gráficos de barras vecinos en la misma unidad comparten escala si sus magnitudes lo permiten; si no, se avisa.
- Cada cociente entrega lo que la aritmética no sabe (`caveats`); un denominador cero o negativo es `insufficient`.

## Series y estadística (CER-FINAL-VALIDATION)

Con tres períodos o más, `intake["periods"]` sigue siendo el par comparado y la serie completa queda en `series_periods`. Módulos: `stats_core.py` (cálculo determinista), `series.py` (cronología, análisis, proyección y relación), `claims_stats.py` (afirmaciones calculadas y catálogo de lo aplicable) y `charts_series.py` (líneas, proyección, escenarios, mini series; auditados por `chart_check.py`). Operaciones, requisitos y abstenciones: `skill/references/STATISTICS.md`. Pruebas: `tests/test_stats_core.py`, `tests/test_series.py`. El paquete de la Skill se genera con `packaging/build_package.py` desde `skill/`, `tools/` y `tests/`.

## Límites

La ruta automática (sin `--plan`) no redacta causas, juicios ni comparadores. Comparación principal entre dos períodos (con tres o más se conserva la serie, hasta 120, y se analiza aparte), A4 o carta horizontal y español. Entre 1 y 16 páginas de contenido; hasta 10 entidades (menos si los
nombres son largos: se informa que no cabe) y 6 columnas por tabla competitiva. La cabida se mide imprimiendo una copia temporal con el navegador local; sin navegador, el
informe no se declara listo.
