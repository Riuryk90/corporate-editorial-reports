<p align="center"><img src="docs/brand/banner.es.svg" alt="Corporate Editorial Reports" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

<p align="center"><a href="https://github.com/Riuryk90"><img src="docs/brand/author.es.svg" alt="Diseñado y desarrollado por Wincenth Matthews Muñoz" width="480"></a></p>

<p align="center">
<a href="https://riuryk90.github.io/corporate-editorial-reports/es.html"><b>Sitio web</b></a> ·
<a href="docs/wizard/index.html"><b>Asistente de prompts</b></a> ·
<a href="docs/GALLERY.es.md">Galería</a> ·
<a href="#5-instalación">Instalación</a> ·
<a href="docs/PROMPT-LIBRARY.es.md">Biblioteca de prompts</a> ·
<a href="docs/CAPABILITIES.es.md">Matriz de capacidades</a>
</p>

> [!IMPORTANT]
> **Community 1.0.0.** Sin revisión de un tercero independiente: compruebe cada informe antes de usarlo. Los controles automáticos sobre lo que se escribe son léxicos y **no garantizan que un informe sea cierto**. El proyecto tiene licencia [MIT](LICENSE). **Los informes se redactan en español**: es el único idioma de informe que admite hoy el motor. Lea [Limitaciones conocidas](#28-limitaciones-conocidas) antes de apoyarse en él.

Corporate Editorial Reports es una Skill para agentes de IA que convierte **sus propios datos** y una solicitud en lenguaje natural en un informe editorial en A4 o carta, horizontal (HTML y PDF): resumen ejecutivo, titulares que concluyen, gráficos, imágenes opcionales y cifras recalculadas y trazables. Su agente redacta y compone; un motor local en Python pone todas las cifras, comprueba lo que se escribe, dibuja, mide y verifica. **El programa nunca marca nada como aprobado: la aprobación es suya.**

## Índice

| Empezar | Diseño | Análisis | Confianza | Referencia |
|---|---|---|---|---|
| [1 Presentación](#1-presentación) | [10 Estilos](#10-estilos-editoriales) | [15 Analítica](#15-inteligencia-analítica) | [19 Evidencia](#19-evidencia-cálculos-y-trazabilidad) | [24 Avanzado](#24-configuración-avanzada) |
| [2 Filosofía](#2-filosofía) | [11 Identidad](#11-identidad-corporativa) | [16 Estadística](#16-inteligencia-estadística) | [20 Revisión humana](#20-revisión-corrección-y-aprobación-humana) | [27 Problemas](#27-solución-de-problemas-y-preguntas-frecuentes) |
| [3 Galería](#3-galería) | [12 Extensión y estructura](#12-orientación-extensión-y-estructura) | [17 Narrativa](#17-inteligencia-narrativa) | [25 Calidad](#25-controles-de-calidad) | [28 Limitaciones](#28-limitaciones-conocidas) |
| [4 Funciones](#4-funcionalidades) | [13 Portadas](#13-portadas-índices-resúmenes-y-contraportadas) | [21 Prompts](#21-biblioteca-de-prompts) | [26 Privacidad](#26-privacidad-y-tratamiento-de-datos) | [29 Plan](#29-plan-de-trabajo-y-contribuciones) |
| [5 Instalación](#5-instalación) | [14 Gráficos](#14-gráficos) | [22 Industrias](#22-casos-de-uso-por-industria) | | [30 Licencia y créditos](#30-licencia-créditos-y-metodologías) |
| [6 Inicio rápido](#6-inicio-rápido) | [18 Imágenes](#18-inteligencia-fotográfica) | [23 Flujos](#23-flujos-de-trabajo-completos) | | |
| [7 Actualizar y desinstalar](#7-actualización-y-desinstalación) | | | | |
| [8 Compatibilidad](#8-compatibilidad-comprobada) | | | | |
| [9 Datos de entrada](#9-formatos-de-entrada-y-preparación-de-datos) | | | | |

**Cómo leer las etiquetas de estado**

| Etiqueta | Significado |
|---|---|
| **Implementado** | Existe en el código y se ejercitó con datos sintéticos en el equipo probado. |
| **Depende del agente** | Depende de lo que pueda hacer su agente de IA o su equipo. La Skill no lo garantiza. |
| **Sin verificar** | Está presente o previsto, pero no probado. No suponga que funciona. |
| **Futuro** | No implementado. |

---

## 1. Presentación

Usted aporta una tabla de cifras (dos períodos o una serie de muchos) y dice para quién es el informe y qué quiere saber. Recibe:

- `report.html` y `report.pdf`: informe horizontal (A4 de forma predeterminada, o carta) con portada, resumen ejecutivo, índice, una pregunta y una conclusión por página, y una página de método.
- `review.html`: hoja autónoma donde acepta, corrige o excluye cada frase y aprueba cada página y la versión.
- Rastro de auditoría: `facts.json`, `evidence-map.md`, `quality-report.json`, `acceptance-report.json`.

Sirve a quien debe entregar a quien decide algo legible y defendible: informes de gestión, comparaciones de períodos, benchmarks competitivos, resúmenes de estados financieros, informes de operación, sostenibilidad o de un consejo escolar.

**No** sirve para redactar contenido sin datos, para aprobar o certificar nada, ni para proyectar lo que los datos no sostienen.

## 2. Filosofía

1. **Las cifras salen del motor, nunca de la prosa.** Quien redacta cita `{hechos}`; las cifras escritas a mano se rechazan.
2. **Dos canales que no se mezclan.** Las frases *calculadas* se verifican recalculando. Las *interpretativas* (lecturas, implicaciones, hipótesis, recomendaciones) quedan marcadas como pendientes de revisión y nunca pasan a «verificadas».
3. **Abstenerse antes que exagerar.** Sin datos suficientes, o sin una declaración humana cuando el método la exige, el informe describe y no infiere.
4. **Editorial, no decorativo.** Una pregunta, una conclusión y una exhibición por página. Mejor sin imagen que con una irrelevante.
5. **Decide una persona.** Superar todos los controles automáticos significa *listo para revisión*, no *aprobado* ni *cierto*.

## 3. Galería

Todas las imágenes las generó esta Skill con **datos sintéticos** de organizaciones ficticias. Las imágenes de las portadas son **ilustraciones abstractas dibujadas por un guion**, no fotografías. Se regeneran con `python -I -B -X utf8 docs/gallery/build_gallery.py`.

<table>
<tr>
<td width="33%"><img src="docs/gallery/img/cover-image.jpg" alt="Portada a sangre con una ilustración abstracta"></td>
<td width="33%"><img src="docs/gallery/img/summary.png" alt="Página de resumen ejecutivo"></td>
<td width="33%"><img src="docs/gallery/img/positions.png" alt="Tabla de posición competitiva"></td>
</tr>
<tr>
<td><img src="docs/gallery/img/series-overview.png" alt="Mini series de una serie trimestral"></td>
<td><img src="docs/gallery/img/statement-mix.png" alt="Composición de un balance"></td>
<td><img src="docs/gallery/img/identity-back.jpg" alt="Contraportada con logotipo ficticio y notas de método"></td>
</tr>
</table>

**[Ver la galería completa →](docs/GALLERY.es.md)**: los tres estilos lado a lado, portadas con y sin imagen, gráficos, tablas, identidad corporativa y seis industrias.

## 4. Funcionalidades

| Área | Qué hace | Estado |
|---|---|---|
| Entrada | TXT, CSV, XLSX, DOCX, JSON; estados financieros con códigos de cuenta | Implementado |
| Entrada de PDF, imágenes o texto narrativo | El agente los transcribe a una tabla anclada línea a línea al original; usted la confirma | Depende del agente |
| Recálculo | Cambios, posiciones, pesos, cocientes y composiciones, con aritmética decimal exacta | Implementado |
| Análisis de series | Tendencia, rachas, cambios inusuales, estacionalidad, proyecciones condicionadas, relaciones | Implementado, con requisitos ([§16](#16-inteligencia-estadística)) |
| Control de la redacción | Rechaza causas, tendencias y comparaciones sin respaldo y cifras a mano | Implementado (reglas léxicas) |
| Maquetación | A4 (predeterminado) o carta, horizontal, medida en un navegador real, elección automática de composición | Implementado |
| Gráficos | 15 tipos dibujados como SVG incrustado | Implementado |
| Imágenes | Selección desde **su** catálogo por concepto, resolución y encuadre | Implementado; la pertinencia la juzga usted |
| Identidad | Nombre, colores, logotipo PNG o SVG restringido, tipografías de un catálogo | Implementado |
| Revisión | Aprobación de texto, página y versión con huellas; nueva revisión solo de lo que cambió | Implementado |
| Inspección de calidad | Superposiciones, contraste, huecos, fidelidad de gráficos, páginas y texto del PDF | Implementado, cobertura parcial |
| Vertical, A3, otros idiomas de informe | — | Futuro |

### Tipos de informe

| Tipo de informe | Qué necesita | Estado | Ejemplo |
|---|---|---|---|
| Benchmark competitivo | Varias entidades (hasta 10), dos períodos | Implementado | [PDF](docs/downloads/benchmark.pdf) |
| Comparación entre períodos | Una entidad, dos períodos | Implementado | — |
| Revisión de estados financieros | Estados con códigos de cuenta; usted confirma la jerarquía sugerida | Implementado | [PDF](docs/downloads/estado-financiero.pdf) |
| Evolución y series | Tres o más períodos (hasta 120); la estadística pide más | Implementado, con requisitos | [PDF](docs/downloads/serie-trimestral.pdf) |
| Informe desde PDF o escaneo | El agente transcribe con archivo y línea; usted confirma | Depende del agente | — |
| Borrador de planificación | Datos y solicitud, sin redacción | Implementado; no se puede aprobar | — |

## 5. Instalación

**Requisitos:** Python 3.12 o posterior, solo la biblioteca estándar. Microsoft Edge para el PDF, la medición de cabida y la comprobación de que los gráficos se ven; sin esa comprobación el informe se puede revisar, pero no aprobar. [Pillow](https://pypi.org/project/pillow/) es opcional (reduce y recorta imágenes). Sin más dependencias, sin cuentas y sin servicios de pago.

Use el ZIP de la versión (`corporate-editorial-reports.zip`) o ármelo desde una copia local de este repositorio. Qué cambió: [notas de la versión](docs/RELEASE-NOTES-1.0.0.md).

**claude.ai:** active la ejecución de código en los ajustes y suba el ZIP, sin descomprimirlo, en **Personalizar > Skills** (o **Plugins > Add > Upload plugin**, según su interfaz). Probado una vez: funcionó, con PDF generado por el Chromium de ese entorno (informe sin fotografías). También puede instalarse como plugin: **Plugins > Add > Add marketplace** con la URL de este repositorio; en Claude Code, `claude plugin marketplace add Riuryk90/corporate-editorial-reports` y `claude plugin install corporate-editorial-reports@riuryk90-tools`.

**Paso 1 — armar el paquete**

```powershell
python -I -B -X utf8 packaging/build_package.py --out build --zip
```

**Paso 2 — instalarlo en la carpeta de Skills de su agente** (el destino no debe existir o debe estar vacío)

```powershell
python -I -B -X utf8 build/corporate-editorial-reports/install.py "C:\trabajo\mis-informes\.claude\skills\corporate-editorial-reports" --selftest
```

`--selftest` ejecuta las pruebas incluidas (varios minutos) y puede omitirse. El instalador solo copia archivos, verifica `MANIFEST.sha256` y ejecuta un diagnóstico: no cambia configuración global, variables de entorno, registro ni PATH.

**Paso 3 — comprobar la instalación**

```powershell
python -I -B -X utf8 "C:\trabajo\mis-informes\.claude\skills\corporate-editorial-reports\scripts\cer.py" diagnose
```

Cada línea dice `PASS`, `FAIL`, `BLOCKED`, `NOT TESTED` o `N/A`. `BLOCKED` en Edge o en la medición significa que esos controles **no** se ejecutarán: lea usted cada página.

**Claude Code** carga las Skills que encuentra en `.claude/skills/` de la carpeta de trabajo (Skill de proyecto) o de su carpeta de usuario (Skill personal). La activación automática por Claude Code **no está verificada**: si no se activa, pídala por su nombre. Otros agentes: **sin verificar**.

Si alguien le envía un ZIP, compare su huella SHA-256 con la que publique por un canal aparte **antes** de ejecutar el instalador que trae dentro:

```powershell
Get-FileHash -Algorithm SHA256 corporate-editorial-reports.zip
```

Desde una copia de este repositorio puede además cotejar las entradas, el manifiesto y el contenido del ZIP con las fuentes, sin ejecutar nada de lo que trae:

```powershell
python -I -B -X utf8 packaging/verify_package.py corporate-editorial-reports.zip --sha256 HUELLA_PUBLICADA --source
```

## 6. Inicio rápido

1. Cree una carpeta de trabajo vacía y deje ahí su archivo de datos. No trabaje nunca dentro de la carpeta de la Skill.
2. Abra su agente en esa carpeta.
3. Pida con sus palabras:

> Con los datos de `datos.csv`, prepare un informe para la gerencia de ocho páginas de contenido, con portada e índice. Quiero saber cómo evolucionó la cartera y qué conviene revisar.

4. El agente pregunta solo lo que no puede decidir: quién emite el informe, unidades que falten, si «más es mejor», cifras contradictorias.
5. Abra `review.html`, filtre por *lo pendiente que pide atención* y acepte, pida corrección o excluya cada texto. Revise cada página y, si todo está conforme, registre la aprobación de la versión.
6. Exporte `decisiones.json` y devuélvaselo al agente. Las decisiones sobre lo que no cambie se conservan.

**Pruébela sin datos propios** con un ejemplo sintético incluido, desde cualquier carpeta vacía:

```powershell
$skill = "C:\trabajo\mis-informes\.claude\skills\corporate-editorial-reports"
python -I -B -X utf8 "$skill\scripts\cer.py" report --request "$skill\examples\serie-trimestral\solicitud.txt" --data "$skill\examples\serie-trimestral\datos.txt" --plan "$skill\examples\serie-trimestral\plan.json" --out demo --pdf
```

La ruta normal no exige saber programar ni escribir JSON: el agente maneja los archivos.

## 7. Actualización y desinstalación

- **Actualizar:** arme el paquete nuevo, borre la carpeta instalada `corporate-editorial-reports` e instale otra vez. El instalador rechaza un destino con contenido (salida 3), así que nunca sobrescribe en silencio. Los informes y las decisiones están en su carpeta de trabajo y no se tocan.
- **Desinstalar:** borre la carpeta instalada. No se cambió nada más en su equipo.
- Un informe solo se puede volver a verificar con `verify` usando la misma versión del motor que lo generó. Guarde el ZIP del paquete junto a los informes que quizá deba reproducir.

## 8. Compatibilidad comprobada

Solo lo que se ejecutó en el equipo de desarrollo. `NOT TESTED` no significa que funcione.

| Elemento | Estado |
|---|---|
| Windows 11 | PASS |
| Python 3.12.3 con Pillow 10.3.0 | PASS — suite del repositorio (1562 pruebas, 2 omitidas) |
| Python 3.14.3 sin Pillow | PASS — 1562 pruebas, 18 omitidas |
| Microsoft Edge 159 (PDF, medición, vista previa) | PASS en este equipo; compruebe el suyo con `diagnose` |
| Rutas con espacios, tildes, `#`, `%` | PASS |
| macOS, Linux fuera de claude.ai, otras versiones de Python y otros navegadores | NOT TESTED |
| Activación automática en Claude Code | NOT TESTED |
| Subida y ejecución en claude.ai | PASS — una ejecución (Linux, Python 3.13.18, Chromium), sin fotografías |
| Codex y otros anfitriones de Skills | NOT TESTED |
| Lectores de PDF distintos de Edge y el rasterizador de Windows | NOT TESTED |
| Accesibilidad (WCAG, PDF/UA) | NOT TESTED |

La suite completa se ejecutó antes de la última corrección puntual (CER-11-11); después solo se repitieron las pruebas afectadas. Detalle: [skill/references/COMPATIBILITY.md](skill/references/COMPATIBILITY.md).

## 9. Formatos de entrada y preparación de datos

| Formato | Cómo se lee |
|---|---|
| TXT | Directamente |
| CSV | `,` `;` tabulador o `\|`; coma o punto decimal, sin mezclar en un archivo |
| XLSX | Valores de celda, hoja por hoja; las celdas con formato de porcentaje, como %. **No recalcula fórmulas ni entiende celdas combinadas o gráficos** |
| DOCX | Párrafos y tablas simples |
| JSON | `{"fuente", "entidad_foco", "records": [{"entidad","indicador","unidad","periodo","valor","mejor"}]}` |
| PDF, imágenes, narrativa | El motor no los lee: el agente transcribe con archivo y línea para cada cifra y usted confirma |

**Disposición recomendada** (vale para TXT, CSV, XLSX y DOCX):

```
Período: 2025
Fuente: Cuadro anual 2025
Entidad foco: Banco Ejemplo
Indicador | Unidad | Banco Ejemplo | Otro Banco | Mejor
ROE | % | 12,1 | 13,4 | mayor
```

También se admite `Indicador | Unidad | 2025 | 2026` y la forma larga `Entidad | Indicador | Unidad | Período | Valor`.

**Prepare sus datos**

- Dé la **unidad** de cada cifra; escriba `mayor` o `menor` en `Mejor` solo cuando un sentido sea de verdad mejor. Vacío significa sin juicio.
- Use períodos comparables: todos años, o todos semestres, trimestres o meses.
- No rellene huecos con ceros: los períodos que faltan se informan y nunca se interpolan.
- Si usted o su agente filtran, agrupan o convierten un archivo antes, esa transformación **no** la comprobó la Skill. Guarde una nota (archivo de origen y huella, rango, reglas, totales de control).

Límites: hasta 20 archivos de 1 MiB, 2 000 observaciones, 10 entidades y 120 períodos. Referencia completa: [DATA-FORMATS.md](skill/references/DATA-FORMATS.md) y [STATEMENTS.md](skill/references/STATEMENTS.md).

## 10. Estilos editoriales

Tres lenguajes gráficos sobre las mismas cifras. `premium` es el predeterminado de la Skill.

| Estilo | Carácter | Se pide con |
|---|---|---|
| **Premium** (predeterminado) | El cambio en etiquetas de color, mediana de las entidades mostradas, anotación del mayor cambio | nada, o «gráficos premium» |
| **Editorial** | Institucional y sobrio | «gráficos sobrios» o «gráficos editoriales» |
| **Classic** | Las formas del motor original, barras huecas y sólidas | «gráficos clásicos» o `--chart-style classic` |

| Classic | Editorial | Premium |
|---|---|---|
| ![Classic](docs/gallery/img/style-classic.png) | ![Editorial](docs/gallery/img/style-editorial.png) | ![Premium](docs/gallery/img/style-premium.png) |

## 11. Identidad corporativa

Entregue un perfil pequeño y un archivo de logotipo; el informe los usa. Sin perfil, el nombre de la organización aparece como marca tipográfica.

```json
{"identity_version": "0.1",
 "organization": {"name": "Organización Ejemplo"},
 "logo": {"path": "logo.svg", "alt": "Organización Ejemplo"},
 "colors": {"primary": "#0d3352", "secondary": "#3f6b8a", "accent": "#b4752b"},
 "brand": {"treatment": "restrained"}}
```

- **Logotipo:** PNG de hasta 512 KiB o SVG restringido de hasta 128 KiB (solo formas y degradados: sin scripts, texto, referencias externas ni hojas de estilo), con proporción no mayor de 10:1. Conserva sus proporciones.
- **Dónde aparece:** portada y, si la hay, contraportada. **No** se admite un logotipo en todas las páginas.
- **Colores:** principal, secundario y de acento. Los colores semánticos (favorable, desfavorable) no se sustituyen. Con poco contraste se usa un color seguro y se avisa.
- **Tipografías:** solo familias del catálogo (Noto, DejaVu, Liberation, Carlito, Caladea) y solo si están instaladas en su equipo. No se distribuye ningún archivo tipográfico.
- No se certifica la **accesibilidad** de una combinación de colores.

Para aplicar su manual de marca, dé los valores a su agente; en esta ruta de informe solo se comprobó el tratamiento `restrained`. Contrato completo: [docs/CORPORATE_IDENTITY.md](docs/CORPORATE_IDENTITY.md).

## 12. Orientación, extensión y estructura

| Opción | Admitido |
|---|---|
| Orientación | **Solo horizontal** |
| Tamaño de página | **A4** (predeterminado) o **carta**: pídalo en la solicitud o pase `--page-size`; cambiarlo rehace las páginas y exige aprobar de nuevo |
| Extensión | De 1 a 16 páginas de contenido (portada, resumen, índice y contraportada van aparte) |
| Portada, índice, contraportada | Cada una se incluye u omite |
| Resumen ejecutivo | Opcional; en página propia o compartida con el índice |
| Recomendaciones | Como frases, o una página final de decisiones |

Si sus datos solo dan para siete páginas y pidió diez, recibe siete y se le dice por qué. Con muy pocas páginas y muchos indicadores quedan preguntas fuera, y se informa la lista de lo que no cupo.

## 13. Portadas, índices, resúmenes y contraportadas

| Parte | Variantes |
|---|---|
| Portada | `full` (imagen a sangre), `split` (imagen en media página), `type` (solo tipografía) |
| Resumen ejecutivo | Tesis, hasta cuatro cifras clave y hasta cuatro frases |
| Índice | Repite la conclusión de cada página, de modo que se lee como el argumento |
| Contraportada | `panel` (imagen con panel de método) o `light` (solo método). Siempre declara alcance, períodos, fuentes y lo que no se verificó |

<table>
<tr>
<td width="33%"><img src="docs/gallery/img/cover-type.png" alt="Portada tipográfica"></td>
<td width="33%"><img src="docs/gallery/img/cover-split.jpg" alt="Portada dividida"></td>
<td width="33%"><img src="docs/gallery/img/contents.png" alt="Página de índice"></td>
</tr>
</table>

## 14. Gráficos

| Pregunta que responde | Gráfico |
|---|---|
| Quién está dónde, antes y después | `ranking`, `dumbbell`, `slope`, `gaps` |
| Qué cambió | `changes`, `columns` |
| De qué está hecho un total | `bridge` (exige una composición declarada que cuadre), `share` |
| Cifras exactas | `table`, `positions` |
| Dos indicadores entre entidades | `scatter` (cuatro entidades o más; no sugiere causalidad) |
| En el tiempo (tres períodos o más) | `series`, `forecast`, `scenario`, `sparks` |

Las barras parten de cero. Los gráficos de puntos y pendientes pueden usar una escala acotada y lo dicen. Los gráficos se comprueban contra las cifras de su propio documento, no contra su fuente. Criterios de selección: [PLAN.md](skill/references/PLAN.md).

## 15. Inteligencia analítica

El motor propone **candidatos** (mayores cambios, brechas, atípicos, costos que crecen más que el volumen, cambios de mezcla, bases incompatibles, universos duplicados o incompletos), cada uno con sus reservas. El agente debe resolverlos o declararlos; no son conclusiones.

Afirmaciones calculadas disponibles: valores, cambios, juicios según su regla «mejor», comparaciones de cambio y de nivel, brechas, posiciones, extremos, mayor cambio, pesos, recuentos y cocientes aritméticos. No se calcula ni se insinúa ningún indicador normativo (ROE, ROA, eficiencia, cuota de mercado). Ninguna causa queda nunca «verificada».

## 16. Inteligencia estadística

Disponible con tres períodos o más. Cada operación se abstiene si no se cumplen sus requisitos.

| Operación | Necesita | Lo que nunca afirma |
|---|---|---|
| Cambio acumulado, tasa anual compuesta, interanual | los períodos implicados; valores positivos para las tasas | — |
| Tendencia (mínimos cuadrados) | 5 períodos o más | un valor p, salvo que **usted** declare independencia, no se detecte dependencia serial y haya 50 períodos o más (no disponible con más de 60 períodos sin valores repetidos) |
| Cambios inusuales (z modificado con MAD) | 8 cambios o más | que sean errores |
| Estacionalidad | 3 años completos o más | que se mantenga en el futuro |
| Proyección de referencia, escenarios | 8 períodos o más | intervalos de predicción ni probabilidades |
| Relación (Pearson, Spearman) | 8 pares o más | valores p ni causalidad; dice cuando un solo paso decide el resultado |
| Proporciones y su diferencia | recuentos en la misma unidad | intervalos o significancia sin su declaración de que los casos son independientes |
| Descomposición volumen × precio | una identidad declarada que concilie con las unidades declaradas (escriba las escalas: `M$`, `MUSD` y `$` no se interpretan) | una potencia de diez deducida de las cifras |

**La declaración.** El motor no puede comprobar la independencia. `review.html` le pide población, unidad de observación y fuente; solo entonces se añade la inferencia, y esa frase vuelve a quedar pendiente de revisión. Declararlo no lo hace cierto. **Su agente nunca debe rellenarla.**

No disponible: regresión con varias variables, modelos tipo ARIMA, contrastes de medias o ANOVA como operaciones de informe. Referencia: [STATISTICS.md](skill/references/STATISTICS.md).

## 17. Inteligencia narrativa

El agente escribe una tesis, una pregunta y una conclusión por página, y frases etiquetadas: dato calculado, lectura, fortaleza, debilidad, implicación, hipótesis, recomendación, por investigar. El motor rechaza, en sus formas directas:

- cifras escritas a mano y proporciones en palabras;
- causas fuera de una hipótesis, y tendencias o futuro sin una afirmación de tendencia verificada;
- una dirección, un juicio o un liderazgo contrarios a los datos;
- métricas, metas o comparadores que no existen;
- comparaciones y superlativos falsos.

Las reglas son **léxicas**: una frase falsa redactada de otro modo puede pasar. Por eso toda frase interpretativa queda marcada y le necesita. La solicitud puede nombrar al público; cambian la profundidad y el vocabulario, no las cifras ni la certeza.

## 18. Inteligencia fotográfica

- Usa **solo las imágenes que usted entrega**, desde un catálogo que el agente arma y anota.
- Elige por concepto y sujeto; nunca toma imágenes **etiquetadas** con menores (no puede detectarlos: etiquételos) y descarta las de menos de 150 ppp tras recortar, con el sujeto cortado, repetidas o casi duplicadas, y los clichés corporativos sin relación directa.
- Informa la resolución realmente incrustada, qué descartó y por qué, y si se cumplió su preferencia de fotografías.
- Preferencias: `institucional` (portada, índice, contraportada), `premium` (la mayoría de las páginas), `visual` (todas las que lo admitan). Ninguna es una cuota.
- La búsqueda o generación de imágenes por su agente **depende del agente**, y solo si usted la pide y confirma los derechos.

Los derechos los **declara usted; no se verifican**. Los informes incrustan las imágenes: compártalos solo si puede.

## 19. Evidencia, cálculos y trazabilidad

Fuente → dato → cálculo → frase. Cada cifra queda anclada a un archivo y una línea; los cálculos conservan sus operandos; bajo la página se imprimen las notas de cálculo cuando la frase no basta (coeficientes, pasos usados, el paso del que depende el resultado). `evidence-map.md` lista, para cada frase, qué la respalda, qué la contradice y si las bases son compatibles; una evidencia incompatible detiene la construcción.

Trazabilidad **no** es verificación: el motor comprueba aritmética y referencias, nunca que su fuente diga la verdad. Las huellas SHA-256 detectan cambios; no prueban autoría.

## 20. Revisión, corrección y aprobación humana

Tres niveles, y la aprobación necesita los tres:

1. **Texto**: ligado a la frase, su evidencia, método, supuestos y límites.
2. **Página**: ligada a todo lo visible en ella.
3. **Versión**: ligada al documento completo.

Si la organización emisora no es ninguna de las entidades analizadas, una persona debe además confirmarlo. No se aprueba cuando el navegador no pudo comprobar que los gráficos se ven. Cambie algo visible y la aprobación afectada caduca; solo se vuelve a pedir lo que cambió. `decisiones.json` registra una decisión; **no es una firma** ni autentica a nadie. Un informe sin sus decisiones es un borrador, y el programa nunca las escribe.

## 21. Biblioteca de prompts

Más de 40 prompts listos para copiar (principiantes, diseño editorial, identidad, finanzas, comparación de períodos, series, estadística, calidad de datos, narrativa ejecutiva, imágenes, revisión, avanzados e industrias), cada uno con objetivo, datos necesarios, resultado esperado, opciones y límites: **[docs/PROMPT-LIBRARY.es.md](docs/PROMPT-LIBRARY.es.md)**.

¿Prefiere un formulario guiado? Abra **[el asistente de prompts](docs/wizard/index.html)** en su navegador. Funciona sin conexión, no envía nada y produce un prompt que usted pega en su agente.

## 22. Casos de uso por industria

| Industria | Pregunta típica | Ejemplo sintético |
|---|---|---|
| Banca y finanzas | ¿Dónde ganamos y perdimos terreno frente a los comparables? | [banking-peers](examples/gallery/banking-peers) |
| Contabilidad y cooperativas | ¿Cómo cambió el balance? | `estado-financiero` (incluido en el paquete) |
| Turismo y hospedaje | ¿Funcionan las reservas directas? ¿Conviene subir la tarifa? | [tourism-hostels](examples/gallery/tourism-hostels) |
| Logística y transporte | ¿Por qué subió el costo? ¿Rinde la flota nueva? | [logistics-operations](examples/gallery/logistics-operations) |
| Tecnología | ¿La migración coincidió con menos incidentes? | [it-infrastructure](examples/gallery/it-infrastructure) |
| Sostenibilidad | ¿Estamos produciendo de manera más limpia? | [sustainability-food](examples/gallery/sustainability-food) |
| Educación | ¿Por qué subieron los retiros y en qué concentrarse? | [education-school](examples/gallery/education-school) |

También encaja, con sus datos: administración de edificios, retail, recursos humanos, gestión de proyectos. Esos no tienen ejemplo incluido.

## 23. Flujos de trabajo completos

**Informe normal (redacta el agente).** solicitud → `inspect` → preguntas → `facts` → plan → `report --pdf` → `preview` y corregir (hasta tres ciclos) → `verify` → usted revisa → se reconstruye con sus decisiones.

**Ronda de correcciones.** Pide cambios en `review.html` → exporta → el agente lee *todos* los comentarios, ajusta el plan y reconstruye con `--approvals decisiones.json --review-notes notas.json`; lo que no cambia conserva su decisión.

**Desde PDF o escaneos.** El agente transcribe a una tabla con archivo y línea → **usted confirma la tabla** → `--originals` exige que cada cifra esté en su línea.

**Mirada rápida, sin redacción.** `report` sin `--plan` produce un borrador de planificación. No tiene hoja de revisión y **no se puede aprobar**.

## 24. Configuración avanzada

```powershell
python <skill>/scripts/cer.py diagnose
python <skill>/scripts/cer.py inspect --data a.txt b.txt
python <skill>/scripts/cer.py catalog CARPETA_DE_FOTOS --out catalogo.json
python <skill>/scripts/cer.py facts   --request solicitud.txt --data a.txt b.txt --out trabajo
python <skill>/scripts/cer.py report  --request solicitud.txt --data a.txt b.txt --plan plan.json --out salida --pdf
python <skill>/scripts/cer.py preview salida
python <skill>/scripts/cer.py verify  --request solicitud.txt --data a.txt b.txt --plan plan.json --out salida
```

Opciones útiles de `report`: `--brief resumen.json` (en lugar de `--request`), `--pages N`, `--organization "Nombre"`, `--identity perfil.json`, `--photos catalogo.json`, `--photography institucional|premium|visual`, `--chart-style classic|editorial|premium`, `--originals doc.txt`, `--approvals decisiones.json`, `--review-notes notas.json`, `--draft`.

Códigos de salida de `report`: `0` listo para revisión (**no es aprobación**) · `1` falta información o hay que corregir el plan · `2` entrada inválida · `3` error de lectura o escritura · `4` defecto interno.

Formatos del plan, resumen y catálogo: [PLAN.md](skill/references/PLAN.md), [BRIEF.md](skill/references/BRIEF.md), [PHOTOS-IDENTITY.md](skill/references/PHOTOS-IDENTITY.md). El contrato interno `report-input` y su validador se documentan en [docs/CONTRACT.md](docs/CONTRACT.md).

## 25. Controles de calidad

| Control | Qué hace |
|---|---|
| Reglas del plan | Rechaza la prosa sin respaldo antes de dibujar |
| Compatibilidad de evidencia | Bloquea períodos, denominadores, alcances o métodos mezclados |
| Medición de cabida | Imprime y mide las páginas; una página que desborda falla |
| Fidelidad de gráficos | Comprueba marcas, orden, recorrido de líneas y rótulos contra las cifras del documento |
| Contraste sobre fotografía | `PASS`/`FAIL` solo con texto medido; si no, `N/A` o `NOT TESTED` |
| Comprobaciones del PDF | Número y tamaño de páginas, dígitos por página, resolución de las imágenes incrustadas |
| Inspección editorial | `quality-report.json`: superposiciones, signos sin leyenda, huecos, repeticiones |
| `quality_diff.py`, `style.py` | Comparan dos versiones en busca de cifras, fuentes, avisos o sentido perdidos |

Un control que no pudo ejecutarse dice `NOT TESTED`; nunca se informa como superado. Algunos de esos **no** impiden por sí solos la aprobación: mire cada página; el de visibilidad de los gráficos sí la impide. Ninguna puntuación mide el gusto ni la pertinencia.

## 26. Privacidad y tratamiento de datos

- El motor se ejecuta en su equipo; su código no abre conexiones de red.
- **Eso no hace privada toda la solución.** Su agente de IA y su proveedor reciben lo que el agente lee o escribe. No le entregue datos que no pueda compartir con ese proveedor.
- Microsoft Edge se ejecuta sin interfaz con un perfil temporal; sus conexiones propias no las controla la Skill.
- `report.html` y `report.pdf` incrustan las imágenes y el logotipo usados.
- El asistente de prompts se ejecuta por completo en su navegador y no guarda nada.

Detalle: [PRIVACY.md](skill/references/PRIVACY.md).

## 27. Solución de problemas y preguntas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `BLOCKED` en Edge | no hay navegador local | el HTML se genera igual; sin PDF ni medición: revise cada página |
| `FAIL` en el manifiesto | archivos alterados o añadidos | reinstale en una carpeta vacía |
| Salida 1 con `questions_for_user` | falta entidad, unidad o sentido | responda y reconstruya |
| Salida 1 con `plan_errors` | el texto afirma algo que no se puede comprobar | corrija el plan; nunca edite el HTML |
| `FIT-MEASURED` | algo no cabe | acorte, quite una exhibición o una imagen |
| Operación `insuficiente` | la serie no cumple sus requisitos | lea el motivo en `facts.json` |
| Tildes mal en la consola | consola sin UTF-8 | ejecute `python -X utf8` |

**¿El informe puede salir en inglés?** Todavía no. Las reglas, los textos de maquetación y los controles son en español. Puede escribir a su agente en inglés; el informe sale en español.

**¿Aprueba informes?** Nunca.

**La Skill no se activa sola.** Pídala por su nombre; la activación automática no está verificada.

**Mis datos son reales. ¿La portada dirá «sintéticos»?** Solo si su solicitud afirma que son sintéticos o ficticios. Una negación directa se reconoce; compruebe igualmente la portada.

**¿Puedo editar el HTML?** No lo haga: cambie el plan y reconstruya; si no, la verificación falla y las aprobaciones caducan.

**¿Carta, vertical o A3?** Se admite carta horizontal (`--page-size carta`). Vertical y A3 no: un prototipo de A4 vertical superó los controles automáticos pero no alcanzó la calidad editorial exigida, así que sigue desactivado.

**¿Por qué no hay valor p?** Porque nadie declaró que las observaciones son independientes, se detectó dependencia o la serie tiene menos de 50 períodos.

Más: [TROUBLESHOOTING.md](skill/references/TROUBLESHOOTING.md).

## 28. Limitaciones conocidas

- Sin validación independiente; la calidad editorial la juzga usted.
- Solo español; solo A4 o carta, en horizontal; como máximo 16 páginas de contenido y 10 entidades.
- Probado en un solo equipo (Windows 11, Edge 159).
- Las reglas sobre el texto son léxicas: **una prosa falsa puede llegar a «listo para revisión»**. En una prueba ciega **no se rechazaron 25 de 60 frases falsas nuevas**; por eso toda frase libre queda marcada con ◇ como no verificada, antes y después de aprobar. Solo las afirmaciones calculadas están verificadas; coteje con sus datos cada frase restante.
- El motor no verifica sus fuentes, las causas ni la relevancia.
- No interpreta planillas complejas (fórmulas, celdas combinadas, varias tablas por hoja).
- La revisión automática no juzga el gusto, la pertinencia de una imagen ni la claridad de un titular.
- La accesibilidad del HTML y del PDF no está evaluada.
- Los archivos de decisiones no están firmados.

Lista completa: [LIMITATIONS.md](skill/references/LIMITATIONS.md).

## 29. Plan de trabajo y contribuciones

Pendientes con estado, prioridad y dependencias: **[ROADMAP.md](ROADMAP.md#backlog)**. Nada de lo que allí figura está disponible hoy.

| | Community | Professional |
|---|---|---|
| Situación | 1.0.0, este repositorio | No implementada; no existe |
| Precio y licencia | Gratuita, MIT | Comercial, por definir |
| Alcance | Las capacidades completas descritas aquí, sin dependencias remotas obligatorias | Sin definir |

El repositorio **todavía no** acepta contribuciones externas ([CONTRIBUTING.md](CONTRIBUTING.md)). Política de seguridad: [SECURITY.md](SECURITY.md). El sitio web se construye desde `docs/`; vea [docs/PUBLISHING.md](docs/PUBLISHING.es.md).

## 30. Licencia, créditos y metodologías

**Diseñado y desarrollado por Wincenth Matthews Muñoz** ([Riuryk90](https://github.com/Riuryk90)).

**Licencia MIT**, copyright (c) 2026 Wincenth Matthews Muñoz (Riuryk90): vea [LICENSE](LICENSE). Sin garantía. La licencia no cubre tipografías, fotografías, logotipos ni los datos que usted aporte; vea [skill/NOTICE.md](skill/NOTICE.md).

- No se incluye código, texto ni recursos de terceros. Python, Microsoft Edge y Pillow son los suyos; los informes incrustan las tipografías instaladas en su equipo, cuyas licencias debe comprobar antes de distribuir.
- Los métodos estadísticos son estándar: mínimos cuadrados, Mann–Kendall, z modificado con MAD, Pearson, Spearman, prueba exacta de Fisher, intervalos de Newcombe. Las pruebas usan valores de referencia publicados por NIST; NIST no certifica ni respalda este proyecto.
- Parte del proyecto se escribió con ayuda de agentes de IA.
