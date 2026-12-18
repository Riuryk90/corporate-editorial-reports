# ROADMAP

Orientativo; cada bloque requiere autorización explícita del propietario. No hay fechas comprometidas.

| Bloque | Descripción | Estado |
|---|---|---|
| 05B.0-R | Bootstrap del repositorio local y gobernanza | Ejecutado localmente (sin Git); detalle en el archivo local `HANDOFF.md` (no versionado) |
| 05B.1 | Entorno experimental aislado y línea base Tectonic | Ejecutado como línea base **experimental**; no selecciona motor — ver `docs/EXPERIMENTS.md` |
| 05B.1-R | Auditoría de cierre de solo lectura | Ejecutado |
| PATH-01 / PATH-01-P | Raíz oficial única; inventario y preflight | Ejecutado |
| PATH-01-M1 / MIG-01 | Migración física verificada (619/619), sin eliminar orígenes | Ejecutado |
| PATH-01-M2 | Saneamiento documental | Ejecutado |
| GIT-00 / GIT-01A / GIT-01B / GIT-01C | Auditoría previa al primer commit, exclusiones, `.gitattributes` y ajustes documentales | Ejecutado (antes de inicializar Git) |
| GIT-02A | `git init` y auditoría de exclusiones con Git real | Ejecutado |
| GIT-02B | Identidad local (autor `Riuryk90`, correo privado `noreply` confirmado por el propietario, sin trailers `Co-Authored-By`) y primer commit local | Ejecutado |
| GIT-02C | Segundo commit local: sincronización documental | Ejecutado |
| GIT-02D | Cierre documental de consistencia (`CLAUDE.md`, `ROADMAP.md`, `CONTRIBUTING.md`) | En ejecución |
| Remoto y push | Configurar el remoto y primer push a GitHub (Private confirmada por el propietario; verificación autenticada y permisos de escritura pendientes) | **[PENDIENTE]** de autorización explícita; sin remoto ni push |
| 05B.2 | (por definir por el propietario) | **No iniciar sin autorización** |
| E01–E09 | Experimentos declarados aprobados; contenido en informes fuente | **[PENDIENTE DE EVIDENCIA]** |
| Futuro | Selección de motor PDF; Skill funcional Community; adaptador Diagram Design; paquetes por host; publicación; licencia definitiva (LIC-01) | [PENDIENTE] |
| Futuro | Edición Professional (repo separado), Studio, Teams | [NO IMPLEMENTADO] |

Nota: `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` son archivos de estado **locales**; no forman parte del repositorio: están excluidos e ignorados por Git. Ver `AGENTS.md`.
