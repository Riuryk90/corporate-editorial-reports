# Avisos de terceros

**Estado:** este repositorio **no incorpora ni redistribuye** código, fuentes tipográficas, cachés ni binarios de terceros. Todo lo listado se **usó o se evaluó solo en un experimento local** (`docs/EXPERIMENTS.md`); sus archivos no se versionan (el caché y los artefactos generados quedan en `experiments/`, excluido de Git).

Las licencias **no han sido verificadas** y no se afirman aquí. Esta tabla no concede ningún permiso. Antes de cualquier redistribución habrá que verificar la licencia de cada componente, registrar su versión y hash SHA-256 y revisar los avisos requeridos.

## Uso experimental (no redistribuido)

| Componente | Rol en el experimento | Versión observada | Licencia |
|---|---|---|---|
| Tectonic (binario y caché de paquetes LaTeX) | Motor PDF de la línea base 05B.1 | 0.17.0 | [PENDIENTE verificar] |
| Paquetes LaTeX del bundle de Tectonic usados por el documento de prueba: `fontspec`, `geometry`, `xcolor`, `booktabs`, `array`, `graphicx`, `tikz`, `fancyhdr`, `titlesec` | Maquetación | las del bundle en caché | [PENDIENTE verificar] |
| Paquetes sondeados (disponibles en el caché): `microtype`, `pgfplots`, `colortbl` | Solo comprobación de disponibilidad | las del bundle en caché | [PENDIENTE verificar] |
| Noto Sans | Fuente principal del PDF de prueba (instalada en el sistema, referenciada por ruta) | no registrada | [PENDIENTE verificar] |
| DejaVu Sans | Fuente de símbolos del PDF de prueba (instalada en el sistema, referenciada por ruta) | no registrada | [PENDIENTE verificar] |
| PyPDF2 | Verificación QA del PDF (`qa_report.py`) | 3.0.1 | [PENDIENTE verificar] |
| Pillow | Importado por el script QA | 10.3.0 | [PENDIENTE verificar] |
| `pdftotext` (incluido con Git for Windows) | Extracción de texto para QA | no registrada | [PENDIENTE verificar] |
| API `Windows.Data.Pdf` del sistema operativo | Renderizado de páginas a PNG | del sistema | N/A (componente del SO) |

Nota: los PDF de prueba generados incrustan subconjuntos de Noto Sans y DejaVu Sans. Esos PDF **no se versionan ni se distribuyen**.

## Candidatos y referencias (no incluidos)

| Componente | Rol | Estado | Licencia |
|---|---|---|---|
| LuaLaTeX | motor PDF candidato | no instalado | [PENDIENTE verificar] |
| WeasyPrint | motor PDF candidato | no instalado | [PENDIENTE verificar] |
| Typst | motor PDF candidato | no instalado | [PENDIENTE verificar] |
| Chromium / Playwright | referencia experimental y QA | herramienta externa del entorno; no usado | [PENDIENTE verificar] |
| Diagram Design | referencia técnica; adaptador opcional futuro | no incorporado | [PENDIENTE verificar] |

Toda fuente tipográfica o recurso que se incorpore en el futuro deberá registrarse aquí con su licencia y hash SHA-256.
