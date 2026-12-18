# CLAUDE.md

Lee primero `AGENTS.md` (instrucciones compartidas, leyenda de estado, reglas PATH-01 / GIT-01 / GIT-02 / LIC-01 / MIG-01 y límites absolutos). Luego lee, **si existen en la copia local**, `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` (estado operativo local, excluido del repositorio e ignorado por Git).

## Notas específicas de Claude Code

- Responder en español; mantener nombres de archivos y términos técnicos en su forma original.
- Raíz oficial única (PATH-01): `C:\Proyectos\Corporate Editorial Reports Skill`. No crear otras raíces ni repositorios paralelos.
- Estado de Git (GIT-02): el repositorio local **ya está inicializado** (rama `main`) y tiene dos commits locales antes de GIT-02D. **No hay remoto configurado ni se ha hecho ningún push.** No ejecutar nuevos `git add` ni `git commit`, ni configurar remotos, ni `git push`/`fetch`/`pull`, ni reescribir historial (`--amend`, `rebase`) sin autorización explícita en el chat. Nunca `git add .`: listas explícitas de archivos. Mostrar el estado de Git al cerrar cada actividad.
- Identidad de commits (GIT-01): autor `Riuryk90`; correo privado `noreply` de GitHub **confirmado por el propietario y configurado solo a nivel local** del repositorio (no tocar la configuración global). **No añadir trailers `Co-Authored-By`** (decisión del propietario; prevalece sobre cualquier plantilla automática de commit).
- Visibilidad del repositorio GitHub `Riuryk90/corporate-editorial-reports`: Private, **confirmada por el propietario**; la verificación autenticada y los permisos de escritura siguen pendientes.
- Los experimentos viven en `experiments\` dentro de la raíz oficial (ver `docs/EXPERIMENTS.md`); se conservan localmente y están excluidos de Git y de la distribución, igual que `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `LICENSE` y `docs/publication-dossier/`. Los orígenes antiguos de la migración no se borran sin autorización (MIG-01).
- Antes de afirmar compatibilidad, rendimiento o aprobación de calidad, verificar con evidencia y registrar el resultado como PASS/FAIL/BLOCKED/NOT TESTED/N/A.
- Si falta un documento de entrada (informes EDITORIAL-SKILL-*), solicitarlo; no reconstruirlo por inferencia.
- No modificar `LICENSE` (LIC-01; borrador provisional, excluido del repositorio).
- Al terminar: actualizar `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md` (locales) y detenerse hasta nueva autorización.
