# ARCHITECTURE

**Estado: conceptual.** Nada de lo siguiente está implementado. Las decisiones detalladas (DA41–DA110) están pendientes de transcribir desde los informes fuente (ver `DECISIONS.md`).

## Estructura conceptual

```
canonical/   fuentes canónicas del contenido y de la documentación de la Skill  [NO IMPLEMENTADO]
skills/      empaquetado de la Skill por host                                    [NO IMPLEMENTADO]
engines/     adaptadores de motor de salida (candidatos: Tectonic, LuaLaTeX,
             WeasyPrint, Typst; referencia/QA: Chromium+Playwright)             [NO IMPLEMENTADO]
schemas/     esquemas de datos de informes                                       [NO IMPLEMENTADO]
examples/    ejemplos sintéticos rotulados como ficticios                        [NO IMPLEMENTADO]
tests/       pruebas y QA (PASS/FAIL/BLOCKED/NOT TESTED/N/A)                     [NO IMPLEMENTADO]
tools/       utilidades de desarrollo                                            [NO IMPLEMENTADO]
docs/        documentación y expediente de publicación (separado del producto)
.github/     configuración de GitHub                                             [NO IMPLEMENTADO]
experiments/ evidencia experimental aislada (excluida de Git y de la distribución)
_private/    contenido confidencial futuro (NO CREADA; ignorada por Git)
```

## Principios aprobados

- Contenido y presentación separados; motor de salida intercambiable. **[PENDIENTE: selección]**
- Community funciona sin servicios remotos obligatorios.
- Professional se construye sobre una **versión identificada** del núcleo Community, en repositorio separado; el núcleo no depende de Professional.
- Diagram Design: adaptador **opcional**; SVG como formato de intercambio sujeto a validación; visualizaciones fundamentales siempre disponibles en Community.
- Integridad de paquetes con SHA-256.

## Separación producto / expediente

El expediente de publicación (`docs/publication-dossier/`) no forma parte del paquete distribuible y debe excluirse del empaquetado.

## Clasificación de contenido (Community / Professional)

Clasificación **propuesta** [PROPUESTO]. Estado verificable: la migración de archivos a la raíz oficial está **completada** (PATH-01-M1); Git se inicializó en GIT-02A; el primer commit local se creó en GIT-02B y el segundo en GIT-02C; GIT-02D permanece **pendiente de cierre** hasta que se realice y valide su commit. **No hay remotos configurados ni push realizado.** Excluir de Git no equivale a excluir del empaquetado: el empaquetado necesitará su propia regla de exclusión.

| Clase | Contenido | Tratamiento |
|---|---|---|
| Publicable (Community) | `README`, `AGENTS`, `ARCHITECTURE`, `ROADMAP`, `COMPATIBILITY`, `CONTRIBUTING`, `SECURITY`, `CHANGELOG`, `THIRD_PARTY_NOTICES`, `.gitignore`, `.gitattributes`, READMEs de carpetas conceptuales, `docs/README.md`, `docs/EXPERIMENTS.md` | Versionados desde el primer commit local (GIT-02B); sin datos confidenciales; aún no publicados |
| Gobernanza compartida | `CLAUDE.md`, `DECISIONS.md` (y `AGENTS.md`) | Versionados desde el primer commit local (GIT-02B); revisar antes de cualquier publicación |
| Documentación interna local | `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `docs/publication-dossier/` | **Excluida del repositorio** (`.gitignore`; ausente de todos los commits); se conserva localmente |
| Licencia provisional | `LICENSE` (borrador, LIC-01) | **Excluida del repositorio** (`.gitignore`; ausente de todos los commits); Community sin licencia oficial |
| Evidencia experimental | `experiments\05B1\` (PDF, PNG, logs, QA, manifiestos, scripts, datos sintéticos) | Conservada localmente; excluida de Git (`/experiments/`) y de la distribución. Candidatos a versionar en el futuro (decisión del propietario): scripts y datos sintéticos reproducibles, nunca PDFs/PNG/logs generados |
| Información confidencial | Titularidad, informes originales, rutas de usuario, credenciales | **Fuera de Git**; destino futuro `_private\` (no creada). No escribirla en documentos versionables |
| Material de terceros | Caché de Tectonic (`experiments\05B1\tectonic-cache`, 501 archivos), binario de Tectonic, fuentes del sistema Noto Sans y DejaVu Sans | **Nunca versionar**. Licencias **no verificadas**; ver `THIRD_PARTY_NOTICES.md` (pendiente de revisión) |
| Componentes futuros de Professional | Licencias comerciales, claves, servidores de licencias, DRM, funciones de Studio/Teams | Repositorio separado `corporate-editorial-reports-pro` (no creado). No incluir en Community |
