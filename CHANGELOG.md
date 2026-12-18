# Changelog

Formato basado en Keep a Changelog. Versionado semántico cuando exista una primera versión.

## [Sin publicar]

Estado de Git: repositorio local inicializado (rama `main`, SHA-1), con el primer commit `daa10d2e141daf78937922470d4f4594ce893d15`. **Sin remoto configurado y sin push.** Identidad local confirmada: autor `Riuryk90` y correo privado `noreply` de GitHub; sin trailers `Co-Authored-By`. No existe ninguna versión publicada.

### Añadido
- 2026-12-17 — Bootstrap local (EDITORIAL-SKILL-05B.0-R): documentos de gobernanza y estructura conceptual. Sin funcionalidad.
- 2026-12-17 — Experimento técnico aislado (EDITORIAL-SKILL-05B.1): línea base **[EXPERIMENTAL]** con Tectonic 0.17.0 y datos ficticios; resumen en `docs/EXPERIMENTS.md`. No selecciona motor PDF.
- 2026-12-17 — Preparación de Git (GIT-01A): `.gitattributes` (saltos de línea LF) y reglas de exclusión reforzadas en `.gitignore`.
- 2026-12-18 — GIT-02A: inicialización de Git (`git init -b main --object-format=sha1`) y validación de las exclusiones con Git real (`git check-ignore`, `git add -n`). Sin commits en ese bloque.
- 2026-12-18 — GIT-02B: **primer commit local** `daa10d2e141daf78937922470d4f4594ce893d15` (23 archivos), con identidad local `Riuryk90`.

### Cambiado
- 2026-12-17 — Migración física (PATH-01-M1, MIG-01): consolidación en la única raíz oficial; 619 archivos verificados con SHA-256; orígenes antiguos intactos.
- 2026-12-17 — Saneamiento documental (PATH-01-M2): reglas PATH-01, GIT-01, GIT-02, LIC-01 y MIG-01; rutas unificadas; estado experimental corregido.
- 2026-12-17 — GIT-00 (auditoría previa al commit, solo lectura), GIT-01A, GIT-01B y GIT-01C: `SECURITY.md` distingue controles reales de objetivos; `THIRD_PARTY_NOTICES.md` registra el uso experimental de terceros; referencias a documentos locales corregidas en `ROADMAP.md`, `CONTRIBUTING.md`, `README.md` y `AGENTS.md`; textos de visibilidad actualizados (Private confirmada por el propietario).
- 2026-12-18 — GIT-02C: sincronización documental de `CHANGELOG.md`, `README.md`, `AGENTS.md` y `DECISIONS.md` con el estado real del repositorio (segundo commit local, solo documentación).

### Pendiente
- Configuración de remoto y push (requieren autorización explícita y separada).
- Verificación autenticada de la visibilidad y de los permisos de escritura en GitHub.
- Licencia Community definitiva (LIC-01) y verificación de licencias de terceros.
