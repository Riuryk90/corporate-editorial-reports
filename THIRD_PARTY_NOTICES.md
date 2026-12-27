# Avisos de terceros

**Estado:** ni el paquete de la Skill ni el repositorio **incorporan o redistribuyen** código, archivos de tipografía, fotografías, cachés o binarios de terceros (los PDF de ejemplo de `docs/downloads/` incrustan subconjuntos de Linux Libertine, Noto Sans y DejaVu Sans, cuyas licencias se indican abajo) (búsqueda acotada de cabeceras, identificadores SPDX, importaciones y tipos de archivo; análisis de similitud de código: NOT TESTED). La licencia MIT del proyecto (`LICENSE`) no se extiende a lo que aquí se lista.

## Requisitos que instala cada persona (no se distribuyen)

| Componente | Para qué | Licencia |
|---|---|---|
| Python 3.12 o superior y su biblioteca estándar | Motor, instalador y pruebas | Python Software Foundation License |
| Microsoft Edge | PDF, medición de cabida y comprobación visual, en local | Software propietario, con los términos de Microsoft |
| Pillow (opcional) | Reducir y recortar imágenes | HPND, según los metadatos de la versión 10.3.0 usada en las pruebas |

## Tipografías (se usan las instaladas; no se incluye ninguna)

Los PDF incrustan subconjuntos de las fuentes del equipo donde se generan.

| Familia | Licencia |
|---|---|
| Linux Libertine | GPL con excepción tipográfica, u OFL 1.1 |
| Noto Sans y Noto Serif | OFL 1.1 |
| Liberation Sans y Liberation Serif | OFL 1.1 |
| DejaVu Sans y DejaVu Serif | Bitstream Vera y Arev (permisiva; no trata la incrustación de forma expresa) |
| Carlito | OFL 1.1 (según el catálogo del proyecto; no comprobado en línea) |
| Caladea | Apache 2.0 (según el catálogo del proyecto; no comprobado en línea) |

Si falta alguna, el navegador usa la siguiente o una del sistema, cuya licencia es la suya. El control `PDF-FONTS-LICENSE` avisa cuando un PDF incrusta una familia sin licencia registrada.

## Datos de referencia en las pruebas

National Institute of Standards and Technology (NIST): *Statistical Reference Datasets* (NIST Standard Reference Database 140) y *e-Handbook of Statistical Methods*. Son cifras factuales, citadas con atribución. NIST indica que sobre sus bases de referencia puede asegurarse copyright: **su situación fuera de EE. UU. no está resuelta**. NIST no certifica ni respalda este producto.

## Métodos consultados

[`docs/RESEARCH-ADOPTION-MATRIX.md`](docs/RESEARCH-ADOPTION-MATRIX.md) registra las metodologías revisadas; declara que no se copió código ni texto.

## Histórico: herramientas usadas solo en experimentos locales

Nada de esto se distribuye. Sus licencias **no se han verificado** y no se afirman aquí; los experimentos y sus archivos quedan fuera de Git (`docs/EXPERIMENTS.md`).

### Uso experimental (no redistribuido)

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

### Candidatos y referencias (no incluidos)

| Componente | Rol | Estado | Licencia |
|---|---|---|---|
| LuaLaTeX | motor PDF candidato | no instalado | [PENDIENTE verificar] |
| WeasyPrint | motor PDF candidato | no instalado | [PENDIENTE verificar] |
| Typst | motor PDF candidato | no instalado | [PENDIENTE verificar] |
| Chromium / Playwright | referencia experimental y QA | herramienta externa del entorno; no usado | [PENDIENTE verificar] |
| Diagram Design | referencia técnica; adaptador opcional futuro | no incorporado | [PENDIENTE verificar] |

Toda tipografía, imagen, biblioteca o dato que se incorpore en adelante se registra aquí, con su licencia y su huella SHA-256, antes de distribuirlo.
