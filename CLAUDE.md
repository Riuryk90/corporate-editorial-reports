# CLAUDE.md

Lee primero `AGENTS.md` (instrucciones compartidas, leyenda de estado, reglas PATH-01 / GIT-01 / GIT-02 / LIC-01 / MIG-01 y límites absolutos). Luego lee, **si existen en la copia local**, `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` (estado operativo local, excluido del repositorio e ignorado por Git).

## Notas específicas de Claude Code

- Responder en español; mantener nombres de archivos y términos técnicos en su forma original.
- Raíz oficial única (PATH-01): `C:\Proyectos\Corporate Editorial Reports Skill`. No crear otras raíces ni repositorios paralelos.
- Estado de Git (GIT-02): el repositorio **ya está inicializado** (rama `main`), el remoto `origin` está configurado (GIT-03B) y `main` se ha publicado en `origin/main` (primer push en GIT-03C; FUNC-02 en GIT-04; FUNC-03/04/05 en pushes posteriores autorizados por separado). No ejecutar nuevos `git add` ni `git commit`, ni cambiar remotos, ni `git push`/`fetch`/`pull`, ni reescribir historial (`--amend`, `rebase`) sin autorización explícita en el chat; cada push exige su propia autorización. Nunca `git add .`: listas explícitas de archivos. Mostrar el estado de Git al cerrar cada actividad.
- Identidad de commits (GIT-01): autor `Riuryk90`; correo privado `noreply` de GitHub **confirmado por el propietario y configurado solo a nivel local** del repositorio (no tocar la configuración global). **No añadir trailers `Co-Authored-By`** (decisión del propietario; prevalece sobre cualquier plantilla automática de commit).
- Visibilidad del repositorio GitHub `Riuryk90/corporate-editorial-reports`: Private, **declarada por el propietario**; la verificación autenticada de la visibilidad sigue pendiente (GIT-03A: NO VERIFICABLE). Que el remoto esté configurado y que el push funcione no la demuestra.
- Componentes funcionales (**[PROPUESTO]**, preliminares): FUNC-02 (contrato `report-input` v0.1, validador, CLI), FUNC-03 (libro de evidencia), FUNC-04 (composición editorial, `report-semantic` v0.1) y FUNC-05 (plan de página, HTML, PDF con Edge headless local e inspección del PDF); 630 pruebas aprobadas; ver `docs/CONTRACT.md`, `docs/EVIDENCE_LEDGER.md`, `docs/EDITORIAL_COMPOSITION.md` y `tools/README.md`. Un exit `0` de cualquier herramienta **no** significa informe aprobado. Probado solo con Python 3.12.3 en Windows 11 (Edge 159); otras plataformas **NOT TESTED**; sin validación técnica independiente. No modificar FUNC-02/03/04 (código ni pruebas) sin autorización expresa.
- Los experimentos viven en `experiments\` dentro de la raíz oficial (ver `docs/EXPERIMENTS.md`); se conservan localmente y están excluidos de Git y de la distribución, igual que `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `LICENSE` y `docs/publication-dossier/`. Los orígenes antiguos de la migración no se borran sin autorización (MIG-01).
- Antes de afirmar compatibilidad, rendimiento o aprobación de calidad, verificar con evidencia y registrar el resultado como PASS/FAIL/BLOCKED/NOT TESTED/N/A.
- Si falta un documento de entrada (informes EDITORIAL-SKILL-*), solicitarlo; no reconstruirlo por inferencia.
- No modificar `LICENSE` (LIC-01; borrador provisional, excluido del repositorio).
- Al terminar: actualizar `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md` (locales) y detenerse hasta nueva autorización.
