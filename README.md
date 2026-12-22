# Corporate Editorial Reports — Community

> **Estado: pre-alfa.** Aún no existe una Skill instalable. Hay gobernanza, estructura conceptual y una cadena técnica preliminar de cuatro componentes funcionales (FUNC-02 a FUNC-05): validación de entrada, libro de evidencia, composición editorial y maquetación HTML/PDF. Todos son **[PROPUESTO]**, preliminares y sin validación técnica independiente; falta la aprobación editorial humana de los informes que producen.

Corporate Editorial Reports (nombre técnico provisional: `editorial-report-build`) busca producir informes editoriales corporativos (PDF/HTML) con control de calidad verificable, empaquetados como Agent Skill.

## Ediciones

| Edición | Estado | Licencia | Repositorio |
|---|---|---|---|
| **Community** | En desarrollo temprano (pre-alfa) | **Sin licencia oficial; pendiente de revisión** (LIC-01) | este repositorio |
| **Professional** | Planificada | Propietaria (por definir) | separado, no creado |
| **Studio / Teams** | Futuras | por definir | no iniciadas |

## Qué hay hoy

- Documentos de gobernanza (`AGENTS.md`, `CLAUDE.md`, `DECISIONS.md`, …). Los documentos de estado `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` son **exclusivamente locales** y no forman parte del repositorio.
- Estructura conceptual: `canonical/ skills/ engines/ .github/` (sin implementación) y las carpetas `schemas/ examples/ tests/ tools/ docs/`, que además alojan los componentes funcionales.
- **Primer componente funcional (FUNC-02) [PROPUESTO], preliminar:** contrato interno `report-input` v0.1 (JSON Schema 2020-12), validador determinista en Python 3 (solo biblioteca estándar), CLI con salida de texto y JSON y modo `--strict`, hallazgos `ERROR`/`WARNING`/`INFO`, separación entre validez estructural y preparación para entrega, ejemplo sintético y una suite de 109 pruebas aprobadas (PASS con Python 3.12.3 en Windows 11; otras versiones y sistemas: NOT TESTED). Especificación y límites: [`docs/CONTRACT.md`](docs/CONTRACT.md); uso: [`tools/README.md`](tools/README.md).
- **Libro de evidencia y trazabilidad (FUNC-03) [PROPUESTO], preliminar:** fuente → dato → derivación → afirmación; recálculo decimal exacto, estados `EXACT_MATCH`/`ROUNDED`/`MISMATCH`/`NOT_CALCULABLE`; todo queda como «trazable, no verificado» (el motor no verifica fuentes). Ver [`docs/EVIDENCE_LEDGER.md`](docs/EVIDENCE_LEDGER.md).
- **Composición editorial (FUNC-04) [PROPUESTO], preliminar:** modelo semántico `report-semantic` v0.1 con secciones, indicadores, propuestas de visualización con sus límites y advertencias, limitaciones y estado de preparación; no redacta interpretaciones ni recomendaciones. Ver [`docs/EDITORIAL_COMPOSITION.md`](docs/EDITORIAL_COMPOSITION.md).
- **Maquetación HTML y PDF multipágina (FUNC-05) [PROPUESTO], preliminar:** plan de página determinista, informe HTML autónomo A4 (sin recursos externos, contenido escapado), PDF generado con Edge headless local, e inspección independiente del PDF (texto, cifras y bloques conservados, fuentes incrustadas, tamaño de página, desbordes). El PDF **no** se declara conforme con WCAG, PDF/UA, PDF/A ni PDF/X, y la aprobación del informe es siempre humana. Flujo y límites: [`tools/README.md`](tools/README.md). Probado solo en Windows 11 con Python 3.12.3 y Edge 159; otras plataformas **NOT TESTED**.
- **Identidad corporativa configurable (ID-01) [EXPERIMENTAL]:** perfil JSON independiente (`report_build.py --identity`) con colores, logotipo local opcional, tipografía del catálogo y tratamiento de marca. Solo cambia la apariencia (datos, evidencia y advertencias no cambian); sin perfil el HTML es idéntico al anterior. Un acento explícito participa discretamente en `restrained` (solo separadores de marca). Contraste medido, sin declaración de accesibilidad; arquitectura aprobada por el propietario, implementación preliminar, sin validación independiente ni aprobación editorial de los informes. Ver `docs/CORPORATE_IDENTITY.md`.
- Un experimento técnico aislado (Tectonic 0.17.0, datos ficticios), resumido en `docs/EXPERIMENTS.md`. Sus artefactos se conservan **localmente** en `experiments/`, que **no se versiona** y no forma parte del producto ni de la distribución.

## Qué **no** hay todavía

- Skill instalable, motor PDF definitivo (el PDF actual usa el navegador local como herramienta de desarrollo, sin declararlo como motor elegido), adaptador de diagramas, paquetes por host, ejemplos finales.
- Extracción de documentos, identidad corporativa configurable (logotipo, colores del cliente), fotografías en el informe, tablas e índices de más de una página, otros idiomas o escrituras no latinas, impresión verificada, accesibilidad verificada y QA editorial o visual integral con revisión humana: **[NO IMPLEMENTADO]** o **NOT TESTED**.
- Declaración de compatibilidad con ningún host (ver `COMPATIBILITY.md`).
- Publicación: la Skill no está publicada, terminada ni disponible para instalación.

## Estado de Git

- Repositorio Git con rama `main`, objetos SHA-1. Primer commit local: `daa10d2e141daf78937922470d4f4594ce893d15`. Los componentes funcionales se versionaron en commits sucesivos (FUNC-02 `a08dd39`, FUNC-03 `9ba641d`, FUNC-04 `21f3826`, FUNC-05 `9fbee90`); la lista completa está en `git log`.
- Remoto `origin` configurado hacia el repositorio de la sección siguiente; ya se realizó un push inicial. El estado de sincronización actual con el remoto no se registra aquí: consultar `git status` y los documentos locales.
- Identidad de commits: autor `Riuryk90` y correo privado `noreply` de GitHub, **confirmado por el propietario**. Sin trailers `Co-Authored-By`.
- Los documentos internos de estado (`HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`), el expediente de publicación, el borrador de licencia y `experiments/` están **excluidos** del repositorio.
- Nuevos commits y cualquier push requieren autorización explícita del propietario.

## Visibilidad y licencia

Repositorio GitHub `Riuryk90/corporate-editorial-reports`: visibilidad **Private, confirmada por el propietario**. Que el remoto esté configurado no demuestra su visibilidad: la verificación técnica autenticada todavía no se ha realizado y los permisos de escritura no están verificados.

**Licencia:** Community **no está licenciada oficialmente** (ni bajo MIT ni bajo otra licencia). La licencia definitiva está pendiente de revisión del propietario (LIC-01). Existe un borrador provisional local que **no se incluye** en el repositorio y no autoriza ningún uso ni publicación. Hasta que se decida, rigen los derechos reservados por defecto.

## Validador: códigos de salida

| Exit | Significado |
|---|---|
| `0` | Entrada estructuralmente válida (puede haber `WARNING` o acciones pendientes) |
| `1` | Solo con `--strict`: entrada válida con advertencias o acciones pendientes |
| `2` | Entrada inválida |
| `3` | Error de lectura o de uso |
| `4` | Error interno del validador |

**Exit `0` no significa aprobación editorial ni informe listo para publicar:** la validez estructural y la preparación para entrega son conceptos separados y la aprobación es siempre humana. Detalle en [`docs/CONTRACT.md`](docs/CONTRACT.md).

Para colaborar entre asistentes, leer `AGENTS.md` y `DECISIONS.md`. El estado operativo detallado (`PROJECT_STATUS.md`, `TASKS.md`, `HANDOFF.md`) son documentos exclusivamente locales, excluidos del repositorio.
