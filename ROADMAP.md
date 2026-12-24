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

## Backlog

Lista oficial de trabajo pendiente (registrada el 2026-12-24). Nada de esto está implementado salvo que se indique, y cada punto requiere autorización del propietario. Las versiones son **propuestas** de orden, no compromisos ni fechas. `0.x` = Community antes de la primera versión pública; `1.0` = primera Community pública; `1.x` = posteriores.

Prioridad: **P1** bloquea la publicación o la confianza básica; **P2** mejora importante; **P3** deseable.

| ID | Trabajo | Estado | Prioridad | Depende de | Versión propuesta |
|---|---|---|---|---|---|
| BL-01 | Auditoría externa de la candidata de cierre (reauditoría independiente) | [PENDIENTE] | P1 | Autorización del propietario | 1.0 |
| BL-02 | Licencia (LIC-01): **MIT** ratificada el 2026-12-24. Quedan el material asistido por IA, la titularidad frente a terceros y las tipografías incrustadas en los informes | [APROBADO] licencia · resto [PENDIENTE] | P1 | Decisión del propietario | 1.0 |
| BL-03 | Validación independiente por una persona lectora del informe | [NO IMPLEMENTADO] | P1 | Candidata congelada; persona ajena al desarrollo | 1.0 |
| BL-04 | Criterios editoriales sin automatización (pertinencia de fotografías, claridad, jerarquía): lista de revisión humana | [PROPUESTO] | P2 | BL-03 | 1.0 |
| BL-05 | Accesibilidad de PDF y HTML: estructura etiquetada, orden de lectura, textos alternativos, comprobación externa | [NO IMPLEMENTADO] | P2 | Herramienta de verificación y lectores de pantalla | 1.x |
| BL-06 | Multiplataforma: probar macOS, Linux y otros navegadores | [PENDIENTE DE EVIDENCIA] | P2 | Acceso a esos entornos | 1.0 |
| BL-07 | Excel complejo: fórmulas, celdas combinadas y varias tablas por hoja, con registro de transformación verificado | [NO IMPLEMENTADO] | P2 | Cambio en FUNC-02 (autorización expresa) | 1.x |
| BL-08 | Nuevos tipos de gráfico, cada uno con su control de fidelidad | [PROPUESTO] | P3 | Casos de uso reales | 1.x |
| BL-09 | Analítica avanzada (modelos de series con intervalos, regresión, comparaciones múltiples) | [NO IMPLEMENTADO] | P3 | Validación estadística independiente | 1.x |
| BL-10 | Narrativa adaptada a la audiencia, sin cambiar certeza ni reservas | [PROPUESTO] | P2 | Criterios de BL-04 | 1.x |
| BL-11 | Inteligencia fotográfica avanzada (pertinencia visual, recorte, detección asistida de personas) | [PROPUESTO] | P3 | Recursos con derechos verificados | 1.x |
| BL-12 | Informes en otros idiomas | [NO IMPLEMENTADO] | P2 | Cambios en motor y contratos | 1.x |
| BL-13 | CER-ADAPTIVE-LAYOUT-01: A4, carta y A3, en horizontal y vertical, con los tres estilos, en la Skill y en el asistente | [APROBADO] (2026-12-24). Parcial [EXPERIMENTAL]: A4 y carta horizontal; vertical y A3 [NO IMPLEMENTADO] | P1 | Iniciado tras el Gate A por el mandato CER-RELEASE-MARATHON-01; reauditoría pendiente | 1.0 |
| BL-14 | Activación real en Claude Code y otros anfitriones, probada y documentada | [PENDIENTE DE EVIDENCIA] | P1 | Instalación autorizada | 1.0 |
| BL-15 | Evolución de los experimentos E1–E6 | [PENDIENTE DE EVIDENCIA]: su contenido está en informes que no constan en el repositorio | P3 | Recibir los informes fuente | Sin asignar |
| BL-16 | CER Review: revisión de informes como producto aparte | [NO IMPLEMENTADO], eventual | P3 | 1.0 publicada | Sin asignar |
| BL-17 | CER Professional (repositorio separado) | [NO IMPLEMENTADO], eventual | P3 | 1.0 publicada; decisión de negocio | Sin asignar |
| BL-18 | El intérprete de solicitudes reconoce `Titulo:` pero no `Título:` con tilde (defecto detectado el 2026-12-24) | [EXPERIMENTAL] corregido en CER-RELEASE-MARATHON-01; pendiente de revisión independiente | P2 | Reauditoría | 1.0 |
| BL-19 | Logotipo en páginas interiores (antes parte de BL-13; no está en CER-ADAPTIVE-LAYOUT-01) | [NO IMPLEMENTADO] | P3 | Cambios en la maquetación | 1.x |

Nota: `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` son archivos de estado **locales**; no forman parte del repositorio: están excluidos e ignorados por Git. Ver `AGENTS.md`.
