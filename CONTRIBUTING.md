# Contribuir

**Estado: el repositorio aún no acepta contribuciones externas.** Hoy lo desarrollan alternadamente Claude Code y Codex bajo la dirección del propietario.

## Reglas para asistentes y colaboradores

1. Leer `AGENTS.md` y `DECISIONS.md` antes de actuar. Además, si existen en tu copia local, leer `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md`: son archivos de estado **locales**, excluidos e ignorados por Git (igual que `experiments/`, `LICENSE` y `docs/publication-dossier/`), que no forman parte del repositorio.
2. Git **ya está inicializado** en el repositorio local (rama `main`); no hay remoto configurado ni se ha hecho ningún push. No ejecutar nuevos commits, operaciones remotas (remoto, `push`, `fetch`, `pull`) ni modificaciones del historial (`--amend`, `rebase`) sin autorización explícita del propietario. Autor de los commits: `Riuryk90`, con su correo privado `noreply` de GitHub ya configurado localmente; no modificar la configuración global de Git. Prohibido añadir trailers `Co-Authored-By`.
3. Distinguir siempre decisiones aprobadas, requisitos pendientes y funcionalidades no implementadas.
4. No añadir dependencias, binarios ni datos confidenciales.
5. Registrar resultados de QA como PASS / FAIL / BLOCKED / NOT TESTED / N/A, con evidencia.
6. Al terminar, actualizar los archivos de estado locales `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` (no versionados).

Una política de contribución externa (CLA/DCO, estilo, revisión) se definirá antes de la publicación. **[PENDIENTE]**
