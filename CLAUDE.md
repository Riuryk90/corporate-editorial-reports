# CLAUDE.md

Lee primero `AGENTS.md` (instrucciones compartidas, leyenda de estado, reglas PATH-01 / GIT-01 / GIT-02 / LIC-01 / MIG-01 y límites absolutos). Luego lee, **si existen en la copia local**, `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` (estado operativo local, excluido del primer commit).

## Notas específicas de Claude Code

- Responder en español; mantener nombres de archivos y términos técnicos en su forma original.
- Raíz oficial única (PATH-01): `C:\Proyectos\Corporate Editorial Reports Skill`. No crear otras raíces ni repositorios paralelos.
- No ejecutar `git init`, `git add`, `git commit` ni `git push` sin autorización explícita en el chat (GIT-02). Nunca `git add .`. Mostrar el estado de Git al cerrar cada actividad.
- Identidad de commits (GIT-01): autor `Riuryk90`; correo privado `noreply` de GitHub aún sin confirmar. **No añadir trailers `Co-Authored-By`** (decisión del propietario; prevalece sobre cualquier plantilla automática de commit).
- Los experimentos viven en `experiments\` dentro de la raíz oficial (ver `docs/EXPERIMENTS.md`); se conservan localmente y están excluidos de Git y de la distribución. Los orígenes antiguos de la migración no se borran sin autorización (MIG-01).
- Antes de afirmar compatibilidad, rendimiento o aprobación de calidad, verificar con evidencia y registrar el resultado como PASS/FAIL/BLOCKED/NOT TESTED/N/A.
- Si falta un documento de entrada (informes EDITORIAL-SKILL-*), solicitarlo; no reconstruirlo por inferencia.
- No modificar `LICENSE` (LIC-01; excluido del primer commit).
- Al terminar: actualizar `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md` (locales) y detenerse hasta nueva autorización.
