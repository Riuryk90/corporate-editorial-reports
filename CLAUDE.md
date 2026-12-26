# CLAUDE.md

Lee primero `AGENTS.md` (instrucciones compartidas, leyenda de estado, reglas PATH-01 / GIT-01 / GIT-02 / LIC-01 / MIG-01 y límites absolutos). Luego lee, **si existen en la copia local**, `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` (estado operativo local, excluido del repositorio e ignorado por Git).

## Notas específicas de Claude Code

- Responder en español; mantener nombres de archivos y términos técnicos en su forma original.
- Raíz oficial única (PATH-01): `C:\Proyectos\Corporate Editorial Reports Skill`. No crear otras raíces ni repositorios paralelos.
- Estado del producto: **Community 1.0.0**, alcance funcional **congelado**. Mejoras estéticas, composiciones, tipos de informe, estadística y funciones nuevas van a v1.1 (`ROADMAP.md`). No abrir otro ciclo de desarrollo sin encargo del propietario.
- Estado de Git (GIT-02): repositorio inicializado (rama `main`), remoto `origin` configurado. No ejecutar `git add` ni `git commit`, ni cambiar remotos, ni `git push`/`fetch`/`pull`, ni crear etiquetas o releases remotas, ni reescribir historial (`--amend`, `rebase`) sin autorización explícita en el chat; cada push exige su propia autorización. Nunca `git add .`: listas explícitas de archivos. Mostrar el estado de Git al cerrar cada actividad.
- Identidad de commits (GIT-01): autor `Riuryk90`; correo privado `noreply` de GitHub **confirmado por el propietario y configurado solo a nivel local** del repositorio (no tocar la configuración global). **No añadir trailers `Co-Authored-By`** (decisión del propietario; prevalece sobre cualquier plantilla automática de commit).
- Visibilidad del repositorio GitHub `Riuryk90/corporate-editorial-reports`: Private, **declarada por el propietario**; la verificación autenticada de la visibilidad sigue pendiente (GIT-03A: NO VERIFICABLE). Que el push funcione no la demuestra.
- Código: el motor está en `tools/`, la Skill en `skill/`, el empaquetado en `packaging/` (`build_package.py`, `verify_package.py`); documentación en `docs/` y `skill/references/`. No modificar FUNC-02/03/04 (`validate_input.py`, `evidence_ledger.py`, `editorial_composer.py` y sus pruebas) sin autorización expresa.
- Verificación: `python -X dev -W error -m unittest discover -s tests`, `python -X utf8 docs/checks/check_docs.py` y `python -X utf8 docs/checks/test_wizard.py`. Un exit `0` de cualquier herramienta **no** significa informe aprobado.
- Control de afirmaciones (`tools/assertions.py`, `tools/narrative.py`): es **léxico**. No prometer que garantiza la veracidad; las limitaciones medidas están en `skill/references/LIMITATIONS.md`.
- Los experimentos viven en `experiments\` dentro de la raíz oficial (ver `docs/EXPERIMENTS.md`); están excluidos de Git y de la distribución, igual que `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `assets-reference/` y `docs/publication-dossier/`. Los orígenes antiguos de la migración no se borran sin autorización (MIG-01). No sobrescribir candidatas conservadas.
- Antes de afirmar compatibilidad, rendimiento o aprobación de calidad, verificar con evidencia y registrar el resultado como PASS/FAIL/BLOCKED/NOT TESTED/N/A.
- Si falta un documento de entrada (informes EDITORIAL-SKILL-*), solicitarlo; no reconstruirlo por inferencia.
- Licencia MIT (LIC-01-R): `LICENSE` es versionable; no modificarlo sin autorización. No concede derechos sobre recursos de terceros.
- Al terminar: actualizar `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md` (locales) y detenerse hasta nueva autorización.
