# docs

- `CONTRACT.md`, `EVIDENCE_LEDGER.md`, `EDITORIAL_COMPOSITION.md` — especificación de FUNC-02, FUNC-03 y FUNC-04 (preliminares). La maquetación y el PDF de FUNC-05 se describen en `tools/README.md`.
- `CORPORATE_IDENTITY.md` — identidad corporativa configurable (ID-01, **[EXPERIMENTAL]**): contrato del perfil, color y contraste, logotipo, tipografía y límites.
- `EXPERIMENTS.md` — resumen de la línea base experimental 05B.1. Los artefactos están en `experiments/` **dentro de la raíz oficial**, se conservan localmente y **no se versionan** (excluidos de Git y de la distribución).
- `publication-dossier/` — preparación de publicación; **excluir del paquete distribuible**. Material local, **no versionado** (excluido de Git).

- `RELEASE-NOTES-1.0.0.md` — notas de la versión 1.0.0 Community.
- `BACKLOG-v1.1.md` — mejoras pendientes detectadas en la aceptación.
- `index.html`, `es.html`, `site/`, `downloads/` — sitio de documentación (GitHub Pages); se genera con `site/build_site.py`.

Documentación pública (bilingüe, CER-DOCUMENTATION-01):

- `GALLERY.md` / `.es.md` — ejemplos generados con datos sintéticos (`gallery/`).
- `PROMPT-LIBRARY.md` / `.es.md` — prompts listos para copiar; fuente en `prompts/build_library.py`.
- `CAPABILITIES.md` / `.es.md` — capacidades documentadas frente a reales; fuente en `wizard/data/capabilities.js`.
- `PUBLISHING.md` / `.es.md` — publicación futura; nada publicado.
- `wizard/` — asistente de prompts en el navegador; `brand/` — icono y banners; `checks/` — controles de la documentación.
