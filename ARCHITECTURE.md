# ARCHITECTURE

**Estado: cadena técnica preliminar implementada; Skill, empaquetado y motor definitivo sin implementar.** Hay cuatro componentes funcionales **[PROPUESTO]** (FUNC-02 contrato y validador, ver `docs/CONTRACT.md`; FUNC-03 libro de evidencia; FUNC-04 composición editorial; FUNC-05 maquetación HTML/PDF e inspección). Lo demás está **[NO IMPLEMENTADO]**. Las decisiones detalladas (DA41–DA110) están pendientes de transcribir desde los informes fuente (ver `DECISIONS.md`).

## Estructura conceptual

```
canonical/   fuentes canónicas del contenido y de la documentación de la Skill  [NO IMPLEMENTADO]
skills/      empaquetado de la Skill por host                                    [NO IMPLEMENTADO]
engines/     adaptadores de motor de salida (candidatos: Tectonic, LuaLaTeX,
             WeasyPrint, Typst; referencia/QA: Chromium+Playwright)             [NO IMPLEMENTADO]
schemas/     esquemas de datos de informes                                       [PARCIAL: report-input v0.1]
examples/    ejemplos sintéticos rotulados como ficticios                        [PARCIAL: escenarios base y extendido]
tests/       pruebas y QA (PASS/FAIL/BLOCKED/NOT TESTED/N/A)                     [PARCIAL: pruebas de FUNC-02 a FUNC-05]
tools/       herramientas de la cadena (ver tools/README.md)                     [PARCIAL: validación, evidencia, composición, maquetación, PDF]
docs/        documentación y expediente de publicación (separado del producto)
.github/     configuración de GitHub                                             [NO IMPLEMENTADO]
experiments/ evidencia experimental aislada (excluida de Git y de la distribución)
_private/    contenido confidencial futuro (NO CREADA; ignorada por Git)
```

## Estado funcional

| Situación | Elementos |
|---|---|
| **Implementado** (FUNC-02 a FUNC-05, **[PROPUESTO]** preliminar) | FUNC-02: contrato `report-input` v0.1 (JSON Schema 2020-12), validador, CLI `--strict`. FUNC-03: libro de evidencia y recálculo decimal exacto. FUNC-04: modelo semántico `report-semantic` v0.1 y propuestas de visualización con límites. FUNC-05: plan de página, HTML A4 autónomo, PDF con Edge headless local (herramienta de desarrollo, sin elegir motor definitivo) e inspección independiente del PDF. **[EXPERIMENTAL]**, sin commit: FUNC-04-R2 añade fuentes por figura (campos aditivos; el modelo sigue siendo `report-semantic` v0.1) y FUNC-05.6 una política numérica de presentación (`number_policy.py`, archivo `--presentation`) con modo lector (por defecto) y modo auditoría. CONTRACT-02 (diseño ratificado por el propietario el 2026-12-21; implementación preliminar): `report-input` v0.2 (extensión aditiva y opcional: `derivations[].result_data_id`, `sources[].date_kind`), totales vinculados explícitamente (AUD-006, solo con vínculo), comprobación cronológica de fechas (`date_check.py`), estados de polaridad y notas de figuras no incluidas. **[EXPERIMENTAL]** ID-01 (arquitectura aprobada en ID-01-C; commit local sin push): identidad corporativa configurable (`identity.py`, perfil independiente `--identity`: colores, logotipo local opcional, tipografía del catálogo, tratamiento de marca; contraste medido, alternativas seguras sin alterar en silencio el color suministrado; `docs/CORPORATE_IDENTITY.md`). Pruebas (857 aprobadas en Windows 11 / Python 3.12.3 / Edge 159) |
| **Diseñado, no implementado** | Arquitectura editorial por etapas (diseño funcional FUNC-01, **[PROPUESTO]**, entregado en el chat y no versionado); fotografías en el informe; identidad propia del proyecto (ID-02); paleta sugerida desde el logotipo; fondos oscuros; tablas e índices de varias páginas; QA editorial y visual integral con revisión humana |
| **Pendiente** | Selección del motor PDF definitivo; licencias y redistribución (LIC-01); compatibilidad multiplataforma; pruebas con documentos reales; validación independiente adicional, si se requiere; verificación autenticada de la visibilidad del repositorio |

El contrato no depende del motor PDF. Especificación, severidades, límites y limitaciones: `docs/CONTRACT.md`.

## Principios aprobados

- Contenido y presentación separados; motor de salida intercambiable. **[PENDIENTE: selección]**
- Community funciona sin servicios remotos obligatorios.
- Professional se construye sobre una **versión identificada** del núcleo Community, en repositorio separado; el núcleo no depende de Professional.
- Diagram Design: adaptador **opcional**; SVG como formato de intercambio sujeto a validación; visualizaciones fundamentales siempre disponibles en Community.
- Integridad de paquetes con SHA-256.

## Separación producto / expediente

El expediente de publicación (`docs/publication-dossier/`) no forma parte del paquete distribuible y debe excluirse del empaquetado.

## Clasificación de contenido (Community / Professional)

Clasificación **propuesta** [PROPUESTO]. Estado verificable: la migración de archivos a la raíz oficial está **completada** (PATH-01-M1); Git se inicializó en GIT-02A; el primer commit local se creó en GIT-02B, el segundo en GIT-02C y el tercero en GIT-02D-R1; el remoto `origin` se configuró en GIT-03B y se hizo un push inicial en GIT-03C; el primer componente funcional (FUNC-02) se versionó en un commit posterior. Excluir de Git no equivale a excluir del empaquetado: el empaquetado necesitará su propia regla de exclusión.

| Clase | Contenido | Tratamiento |
|---|---|---|
| Publicable (Community) | `README`, `AGENTS`, `ARCHITECTURE`, `ROADMAP`, `COMPATIBILITY`, `CONTRIBUTING`, `SECURITY`, `CHANGELOG`, `THIRD_PARTY_NOTICES`, `.gitignore`, `.gitattributes`, READMEs de carpetas conceptuales, `docs/README.md`, `docs/EXPERIMENTS.md` | Versionados desde el primer commit local (GIT-02B); sin datos confidenciales; aún no publicados |
| Primer componente funcional (FUNC-02) | `schemas/report-input.schema.json`, `examples/synthetic-report-input.json`, `tools/validate_input.py`, `tests/test_validate_input.py`, `docs/CONTRACT.md` | Versionados; solo datos sintéticos rotulados como ficticios; estado **[PROPUESTO]**, preliminar |
| Gobernanza compartida | `CLAUDE.md`, `DECISIONS.md` (y `AGENTS.md`) | Versionados desde el primer commit local (GIT-02B); revisar antes de cualquier publicación |
| Documentación interna local | `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `docs/publication-dossier/` | **Excluida del repositorio** (`.gitignore`; ausente de todos los commits); se conserva localmente |
| Licencia provisional | `LICENSE` (borrador, LIC-01) | **Excluida del repositorio** (`.gitignore`; ausente de todos los commits); Community sin licencia oficial |
| Evidencia experimental | `experiments\05B1\` (PDF, PNG, logs, QA, manifiestos, scripts, datos sintéticos) | Conservada localmente; excluida de Git (`/experiments/`) y de la distribución. Candidatos a versionar en el futuro (decisión del propietario): scripts y datos sintéticos reproducibles, nunca PDFs/PNG/logs generados |
| Información confidencial | Titularidad, informes originales, rutas de usuario, credenciales | **Fuera de Git**; destino futuro `_private\` (no creada). No escribirla en documentos versionables |
| Material de terceros | Caché de Tectonic (`experiments\05B1\tectonic-cache`, 501 archivos), binario de Tectonic, fuentes del sistema Noto Sans y DejaVu Sans | **Nunca versionar**. Licencias **no verificadas**; ver `THIRD_PARTY_NOTICES.md` (pendiente de revisión) |
| Componentes futuros de Professional | Licencias comerciales, claves, servidores de licencias, DRM, funciones de Studio/Teams | Repositorio separado `corporate-editorial-reports-pro` (no creado). No incluir en Community |
