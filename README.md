# Corporate Editorial Reports — Community

> **Estado: pre-alfa / bootstrap.** Aún no existe una Skill funcional. Este repositorio contiene solo gobernanza y estructura conceptual.

Corporate Editorial Reports (nombre técnico provisional: `editorial-report-build`) busca producir informes editoriales corporativos (PDF/HTML) con control de calidad verificable, empaquetados como Agent Skill.

## Ediciones

| Edición | Estado | Licencia | Repositorio |
|---|---|---|---|
| **Community** | En bootstrap | **Sin licencia oficial; pendiente de revisión** (LIC-01) | este repositorio |
| **Professional** | Planificada | Propietaria (por definir) | separado, no creado |
| **Studio / Teams** | Futuras | por definir | no iniciadas |

## Qué hay hoy

- Documentos de gobernanza (`AGENTS.md`, `CLAUDE.md`, `DECISIONS.md`, …). Los documentos de estado `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` son **exclusivamente locales** y no forman parte del repositorio.
- Estructura conceptual: `canonical/ skills/ engines/ schemas/ examples/ tests/ tools/ docs/ .github/`.
- Un experimento técnico aislado (Tectonic 0.17.0, datos ficticios), resumido en `docs/EXPERIMENTS.md`. Sus artefactos se conservan **localmente** en `experiments/`, que **no se versiona** y no forma parte del producto ni de la distribución.

## Qué **no** hay todavía

- Skill instalable, motor PDF seleccionado, adaptador de diagramas, paquetes por host, ejemplos finales.
- Declaración de compatibilidad con ningún host (ver `COMPATIBILITY.md`).
- Remoto configurado, push ni publicación: **no hay remoto y no se ha hecho ningún push**. La Skill no está publicada, terminada ni disponible para instalación.

## Estado de Git

- Repositorio Git **local inicializado**, rama `main`, objetos SHA-1.
- **Primer commit local completado** (`daa10d2e141daf78937922470d4f4594ce893d15`).
- Identidad de commits: autor `Riuryk90` y correo privado `noreply` de GitHub, **confirmado por el propietario**. Sin trailers `Co-Authored-By`.
- Los documentos internos de estado (`HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`), el expediente de publicación, el borrador de licencia y `experiments/` están **excluidos** del repositorio.
- **Sin remoto configurado y sin push.** Nuevos commits y cualquier push requieren autorización explícita del propietario.

## Visibilidad y licencia

Repositorio GitHub `Riuryk90/corporate-editorial-reports`: visibilidad **Private, confirmada por el propietario**. La verificación técnica mediante API autenticada todavía no se ha realizado y los permisos de escritura no están verificados.

**Licencia:** Community **no está licenciada oficialmente** (ni bajo MIT ni bajo otra licencia). La licencia definitiva está pendiente de revisión del propietario (LIC-01). Existe un borrador provisional local que **no se incluye** en el repositorio y no autoriza ningún uso ni publicación. Hasta que se decida, rigen los derechos reservados por defecto.

Para colaborar entre asistentes, leer `AGENTS.md` y `DECISIONS.md`. El estado operativo detallado (`PROJECT_STATUS.md`, `TASKS.md`, `HANDOFF.md`) son documentos exclusivamente locales, excluidos del repositorio.
