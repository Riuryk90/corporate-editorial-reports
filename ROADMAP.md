# ROADMAP

Orientativo; cada bloque requiere autorización explícita del propietario. No hay fechas comprometidas.

| Bloque | Descripción | Estado |
|---|---|---|
| 05B.0-R | Bootstrap del repositorio local y gobernanza | Ejecutado localmente (sin Git); detalle en el archivo local `HANDOFF.md` (no versionado) |
| 05B.1 | Entorno experimental aislado y línea base Tectonic | Ejecutado como línea base **experimental**; no selecciona motor — ver `docs/EXPERIMENTS.md` |
| 05B.1-R | Auditoría de cierre de solo lectura | Ejecutado |
| PATH-01 / PATH-01-P | Raíz oficial única; inventario y preflight | Ejecutado |
| PATH-01-M1 / MIG-01 | Migración física verificada (619/619), sin eliminar orígenes | Ejecutado |
| PATH-01-M2 | Saneamiento documental | Ejecutado |
| GIT-00 / GIT-01A / GIT-01B / GIT-01C | Auditoría previa al primer commit, exclusiones, `.gitattributes` y ajustes documentales | Ejecutado (antes de inicializar Git) |
| GIT-02A | `git init` y auditoría de exclusiones con Git real | Ejecutado |
| GIT-02B | Identidad local (autor `Riuryk90`, correo privado `noreply` confirmado por el propietario, sin trailers `Co-Authored-By`) y primer commit local | Ejecutado |
| GIT-02C | Segundo commit local: sincronización documental | Ejecutado |
| GIT-02D / GIT-02D-R1 | Cierre documental de consistencia (tercer commit local) | Ejecutado |
| GIT-03A | Verificación autenticada de visibilidad y permisos del repositorio GitHub | Intentada: **NO VERIFICABLE** (sin `gh`, sin tokens, navegador sin sesión); sigue **[PENDIENTE]** |
| GIT-03B / GIT-03C | Configuración de `origin` y primer push de `main` | Ejecutado (visibilidad Private declarada por el propietario; sin verificación autenticada) |
| FUNC-01 | Diseño funcional de la Skill | Entregado en el chat, no versionado; **[PROPUESTO]** |
| FUNC-02 (R1, R2, C) | Contrato `report-input` v0.1, validador, CLI y 109 pruebas; ver `docs/CONTRACT.md` | Ejecutado, **[PROPUESTO]**, preliminar; probado solo con Python 3.12.3 en Windows 11 |
| GIT-04 | Push de FUNC-02 a `origin/main` | Ejecutado |
| DOC-05 | Corrección documental final antes de FUNC-03 | Ejecutado |
| FUNC-03 (R1) | Libro de evidencia y trazabilidad (`tools/evidence_ledger.py`); ver `docs/EVIDENCE_LEDGER.md` | Ejecutado, **[PROPUESTO]**, preliminar; commit `9ba641d` |
| FUNC-04 (R1) | Composición editorial y modelo semántico `report-semantic` v0.1 (`tools/editorial_composer.py`); ver `docs/EDITORIAL_COMPOSITION.md` | Ejecutado, **[PROPUESTO]**, preliminar; commit `21f3826` |
| FUNC-05 | Plan de página, HTML multipágina, PDF e inspección del PDF (`layout_plan`, `layout_html`, `report_build`, `pdf_build`, `pdf_inspect`, `number_format`) | Ejecutado, **[PROPUESTO]**, preliminar; commit `9fbee90`; FUNC-05.6 (política numérica y modos lector/auditoría, `number_policy`) **[EXPERIMENTAL]** sin commit; A4 estricto FAIL no bloqueante (tolerancia provisional 1 pt); impresión, accesibilidad y otros visores **NOT TESTED** |
| CONTRACT-02 | `report-input` v0.2 (vínculo `result_data_id`, `date_kind`), AUD-006 con vínculo explícito, comprobación cronológica y correcciones D-01…D-05; ver `docs/CONTRACT.md` §12 y `docs/EDITORIAL_COMPOSITION.md` §11.4 | Ejecutado; diseño **[APROBADO]** por el propietario (CONTRACT-02-C, 2026-12-21), implementación preliminar. AUD-006 resuelto **solo** para totales vinculados; los totales sin vínculo son una limitación conocida |
| Detección asistida de relaciones | Que la Skill identifique posibles relaciones entre datos y consulte al usuario ante la incertidumbre, **antes** de construir el contrato | **[PENDIENTE]**, capacidad futura; no implementada ni diseñada |
| ID-01 | Identidad corporativa configurable | Arquitectura (perfil independiente `--identity`, contrato `corporate-identity` v0.1) **[APROBADO]** en ID-01-C; implementación **[EXPERIMENTAL]** preliminar, commit local sin push (ver `docs/CORPORATE_IDENTITY.md`); la identidad editorial definitiva y las mejoras compositivas pasan a ID-02 (sin iniciar) |
| ID-02 | Identidad propia del proyecto y sistema visual definitivo | **[PENDIENTE]**, no iniciado |
| Revisión humana | Revisión editorial de las cuatro figuras del escenario extendido y de la política numérica (decimales por unidad) | **[PENDIENTE]**; requisito previo del primer informe completo |
| E01–E09 | Experimentos declarados aprobados; contenido en informes fuente | **[PENDIENTE DE EVIDENCIA]** |
| Futuro | Selección del motor PDF definitivo; paleta sugerida desde el logotipo o las preferencias (capacidad futura, con aprobación humana), logotipos por página, fondos oscuros, consulta cuando no hay activos; integración del sistema fotográfico a la maquetación (solo con licencia verificada por archivo); tablas e índices de varias páginas; derivación de la fuente por figura; Skill instalable Community; adaptador Diagram Design; paquetes por host; publicación; licencia definitiva (LIC-01); compatibilidad multiplataforma; validación técnica independiente | [PENDIENTE] |
| Futuro | Edición Professional (repo separado), Studio, Teams | [NO IMPLEMENTADO] |

Nota: `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` son archivos de estado **locales**; no forman parte del repositorio: están excluidos e ignorados por Git. Ver `AGENTS.md`.
