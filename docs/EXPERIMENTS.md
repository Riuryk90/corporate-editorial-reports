# EXPERIMENTS — Línea base 05B.1 (EXPERIMENTAL, datos ficticios)

Artefactos en `experiments\05B1` (dentro de la raíz oficial). **Se conservan localmente y no se versionarán en el primer commit**: `experiments/` está excluido de Git y de la distribución, por lo que las rutas y hashes citados aquí no se podrán comprobar desde el repositorio, solo desde la copia local. Migrados desde una ubicación anterior **obsoleta** en PATH-01-M1 y verificados con SHA-256 (manifiesto local: `experiments\05B1\env\migration-manifest-sha256.txt`). **No es selección de motor ni diseño definitivo. El motor PDF definitivo no está seleccionado.**

Convención de este documento: **Observado** = medido o visto en el entorno probado · **Limitación** = restricción conocida · **Pendiente de validación** = afirmación no comprobada.

## 1. Inventario técnico observado (Windows 11, 2026-12-17)

| Componente | Estado | Detalle |
|---|---|---|
| Tectonic | Disponible | 0.17.0, 51 538 432 B, SHA-256 `99FFCFDB…BF08D` (binario fuera de la raíz del proyecto; no se migra) |
| Caché Tectonic | Existe | 501 archivos, 56 686 971 B, bundle v33 + formato latex-33; el caché original no se modificó (manifiesto SHA-256 antes/después idéntico). Copia de trabajo en `experiments\05B1\tectonic-cache` |
| Python | 3.12.3 (anaconda) | PyPDF2 3.0.1, Pillow 10.3.0, fonttools 4.51.0, matplotlib 3.8.4, numpy 1.26.4 |
| Node.js | v24.14.0 (npm 11.9.0) | No usado |
| Playwright / Chromium | Presentes en el equipo; Chrome y Edge instalados | No usados |
| Herramientas PDF | Solo `pdftotext` (Git mingw64) | Faltan `pdftoppm`, `pdffonts`, `pdfinfo`, `mutool`, `qpdf` |
| Render | `Windows.Data.Pdf` (API del SO) | `experiments\05B1\src\render_pdf.ps1` |
| LuaLaTeX, XeLaTeX, Typst, WeasyPrint, Pandoc | **No instalados** | No probados |
| Paquetes LaTeX en caché | OK: geometry, fontspec, xcolor, booktabs, tikz, array, fancyhdr, microtype, graphicx, pgfplots, titlesec, colortbl | |
| Paquetes **faltantes** (BLOCKED) | hyperref, tabularx, lastpage, unicode-math, enumitem, siunitx, multirow, makecell | No se descargaron |
| Fuentes usadas | Noto Sans y DejaVu Sans, del sistema, por ruta absoluta | **Licencia y autorización: NOT TESTED / no verificadas** (no asumir OFL) |

## 2. Funcionamiento offline
- **Observado:** copia del caché en la carpeta experimental (`TECTONIC_CACHE_DIR`), `tectonic -C` (solo caché), proxies a `127.0.0.1:9`. Control negativo: un paquete inexistente falla con `File 'nonexistentpkgzzz.sty' not found` sin descargar.
- **Limitación:** no hay bloqueo de red a nivel de SO (firewall); la garantía es `-C` más la prueba negativa.
- **Observado:** compilación **reproducible byte a byte** en el entorno probado (2 compilaciones, mismo SHA-256).
- **Limitación:** las fuentes se cargan por ruta absoluta del sistema (aviso de Tectonic): reproducible en esta máquina, **no portable**.
- **Pendiente de validación:** compilación desde la ruta oficial actual (con espacios) y en otras máquinas: NOT TESTED.

## 3. Prototipo
Informe sintético A4 apaisado: portada, resumen ejecutivo, 9 indicadores (▲ ▼ ●; 4 aumentan, 3 disminuyen, 2 estables; 5 favorables / 2 desfavorables / 2 neutrales), tabla comparativa, gráfico vectorial TikZ, hallazgos + conclusiones, nota metodológica y fuentes sintéticas, Unicode. Toda la información está rotulada como ficticia y se genera desde una única fuente de datos.

| Versión | Páginas | Tamaño | SHA-256 |
|---|---|---|---|
| Final (`out\report\report.pdf`; idéntica en `out\report-repro\`) | **7** | 52 138 B | `1a5cf6bbb9726d083e756e1f80d42b3d314f7e69607788e328b4ee3687abff1e` |
| Anterior, iteración 1 (`out\report-iter1.pdf`) | **8** | 52 689 B | `dd5235f49b1bbffd787b7b8f5f25cfbd15f66d7a20d0c9fed03a9fc4fce7de3e` |

La diferencia 8 → 7 páginas: se fusionaron Hallazgos y Conclusiones en una sola página (se eliminó un salto de página) y se redujo la altura de las tarjetas de indicadores de 33 mm a 27 mm. Además, la iteración 1 tenía glifos faltantes en Noto Sans (evidencia conservada en `logs\build-report.iter1-missing-glyphs.log`) y defectos de tabla hallados por inspección visual, no por el compilador: pie de tabla cortado, columnas desalineadas, «nps» en minúsculas, signos redundantes. Se corrigieron y se reverificaron.

## 4. QA (PASS / FAIL / BLOCKED / NOT TESTED / N/A)

**Resultado original reportado: 22 PASS · 3 FAIL · 4 NOT TESTED · 1 BLOCKED** (30 controles; detalle en `experiments\05B1\qa\qa-results.md`). Una compilación exitosa no es un informe aprobado.

| Resultado | Áreas |
|---|---|
| PASS (22) | A4 apaisado; numeración; texto seleccionable; integridad de cifras (tabla); integridad de recuentos; consistencia tarjetas/gráfico; unidades; símbolos; Unicode; glifos; sin Overfull/Underfull en el log; fuentes incrustadas; gráfico vectorial; sin imágenes raster; render de todas las páginas; sin páginas en blanco; sin desbordes a márgenes; orden de lectura; título en metadatos; legibilidad; tamaño; reproducibilidad |
| FAIL (3) | Sin PDF etiquetado; sin `/Lang`; sin marcadores/enlaces (faltan hyperref/tagpdf offline) |
| NOT TESTED (4) | Fuentes autorizadas; solapamientos (solo inspección visual manual); contraste medido; conservación de publicaciones anteriores |
| BLOCKED (1) | Regresiones históricas de publicaciones anteriores (informe EDITORIAL-RECOVERY-01 no entregado) |
| N/A | — |

**Accesibilidad: no aprobada** (3 FAIL). Los 3 FAIL dependen de paquetes no disponibles offline, no se atribuyen a un defecto del motor.

### Revisión pendiente de criterio (no aplicada)
**No se reclasifica ningún resultado:** prevalecen las cifras y limitaciones originales (22 / 3 / 4 / 1). Se deja constancia de controles con base débil, para cuando el propietario apruebe un criterio formal de reclasificación:
- **Legibilidad:** PASS por inspección visual, sin criterio medible.
- **Render de todas las páginas:** el control comprueba que se generaron los 7 PNG; no demuestra por sí solo que cada página fue inspeccionada.
- **Sin Overfull/Underfull:** el control se basa en el log y **no detectó** defectos visuales que luego se hallaron a ojo (ver §3); no es evidencia de calidad visual.
- **Solapamientos / contraste:** siguen NOT TESTED.

Observaciones editoriales (no medidas automáticamente): las páginas 2, 4 y 6 tienen baja densidad (media página vacía o más) (diseño provisional).
