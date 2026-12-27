# AGENTS.md — Instrucciones para asistentes de desarrollo

Archivo compartido por Claude Code y Codex. `CLAUDE.md` lo extiende con notas específicas de Claude Code.
Ningún asistente debe depender solo de su historial de conversación: el estado vive en `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md`, que son documentos **exclusivamente locales**, excluidos del repositorio (ver §3.1).

## 1. Proyecto

- Nombre comercial: **Corporate Editorial Reports**. Nombre técnico provisional: `editorial-report-build`.
- Objetivo: una Skill/Agent Skill para producir informes editoriales corporativos (PDF/HTML) con control de calidad verificable.
- Este repositorio es la edición **Community** (gratuita; propietario `Riuryk90`, rama `main`). Licencia **MIT**, ratificada por el propietario el 2026-12-24 (LIC-01).
- Desarrollo alternado entre Claude Code y Codex.

## 2. Leyenda de estado (usar siempre en documentos)

| Marca | Significado |
|---|---|
| **[APROBADO]** | Decisión ratificada por el propietario (en el chat o en un handoff firmado por él). |
| **[PROPUESTO]** | Propuesta de un asistente; el propietario no la ha ratificado. |
| **[PENDIENTE]** | Requisito o decisión aún no resuelta. |
| **[PENDIENTE DE EVIDENCIA]** | Se afirma que existe o se aprobó, pero el documento fuente no está disponible; no se puede transcribir ni verificar. |
| **[NO IMPLEMENTADO]** | Funcionalidad que no existe todavía en el código. |
| **[EXPERIMENTAL]** | Probado solo en entorno aislado; no es decisión de producto. |

Resultados de verificación: solo **PASS / FAIL / BLOCKED / NOT TESTED / N/A**. Distinguir siempre lo observado de lo supuesto o pendiente de validar.

## 3. Reglas de gobernanza vigentes

| ID | Regla | Estado |
|---|---|---|
| **PATH-01** | La **única raíz oficial** es `C:\Proyectos\Corporate Editorial Reports Skill`. Ningún agente crea nuevas raíces de trabajo, repositorios paralelos ni directorios experimentales externos sin autorización explícita del propietario. Experimentos: `experiments\` dentro de la raíz. Contenido privado futuro: `_private\` dentro de la raíz. | [APROBADO] |
| **GIT-01** | Identidad de commits: autor y committer **`Riuryk90`**; correo **privado `noreply` de GitHub** de la cuenta del propietario, **confirmado por el propietario** y configurado **solo a nivel local** del repositorio (la configuración global de Git no se modifica). **Prohibido añadir trailers `Co-Authored-By`** (de ningún asistente) o cualquier otro trailer automático. | [APROBADO] · configurada y comprobada |
| **GIT-02** | **Estado:** repositorio Git inicializado (rama `main`, SHA-1); primer commit local `daa10d2e141daf78937922470d4f4594ce893d15`. El remoto `origin` está configurado y ya se realizó un push inicial (GIT-03B y GIT-03C). Cada commit nuevo, cualquier cambio de remoto y cualquier push **requieren autorización explícita y separada del propietario**. Nunca `git add .`: listas explícitas de archivos. | [APROBADO] · cada operación nueva [PENDIENTE] de autorización |
| **LIC-01** | Community se licencia bajo **MIT** (ratificado por el propietario el 2026-12-24; titular del aviso: `Wincenth Matthews Muñoz (Riuryk90)`, actualizado el 2026-12-26). `LICENSE` es versionable. No modificarlo sin autorización. No alcanza a Professional ni concede derechos sobre recursos de terceros. Publicar sigue requiriendo autorización aparte. | [APROBADO] |
| **MIG-01** | Migración física a la raíz oficial: **completada** (bloque PATH-01-M1, 619 archivos verificados con SHA-256, manifiesto histórico en `experiments\05B1\env\migration-manifest-sha256.txt`, no modificar). Las carpetas de origen **no se eliminaron** ni se retiran sin autorización. | [APROBADO] · ejecutada |

### 3.1 Exclusiones del repositorio (decisión del propietario, bloque GIT-01A; vigentes tras el primer commit)

Se **conservan localmente** pero no se versionan (están en `.gitignore`):
`HANDOFF.md` · `PROJECT_STATUS.md` · `TASKS.md` · `docs/publication-dossier/` · `experiments/` (evidencia, caché y artefactos generados) · `_private/` · `.claude/`.
Los asistentes siguen usando `HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` como estado operativo **local**; no dependen de que existan en el repositorio. `AGENTS.md`, `CLAUDE.md` y `DECISIONS.md` **sí** son candidatos a versionarse.

**Visibilidad del remoto** (`Riuryk90/corporate-editorial-reports`): **Private, confirmada directamente por el propietario.** La verificación técnica mediante API autenticada **todavía no se ha realizado** y los permisos de escritura **no están verificados**. El remoto `origin` está configurado, lo cual no demuestra la visibilidad; cada push nuevo requiere autorización (GIT-02).

### 3.2 Revisión separada de la construcción — REVIEW-01 [PROPUESTO]

- Revisar en un **contexto de solo lectura**, distinto del que construyó; quien construye no aprueba su propio trabajo.
- Tomar **huellas del árbol** (SHA-256 de los archivos revisados) antes y después; si difieren, la revisión no vale.
- Ante una **denegación** o un modo de solo lectura: **detener todas las escrituras** (incluidos guiones y comandos del mismo lote) e informar; no escribir por otra vía.
- Tras corregir, **repetir la revisión sobre la versión final**.

## 4. Decisiones aprobadas (por identificador)

El handoff Codex → Claude Code (2026-12-17) declara ratificadas por el propietario: DA41–DA64, DA65–DA110, REC01–REC12, REV01–REV18, la arquitectura documental canónica y los experimentos E01–E09.

> **Limitación:** el **texto** de esas decisiones está en informes (EDITORIAL-SKILL-01…05B.0 y EDITORIAL-RECOVERY-01) que **no han sido entregados**. Por eso su contenido es **[PENDIENTE DE EVIDENCIA]**: solo se conservan los identificadores y los resúmenes que el handoff expresa. **No inferir ni inventar el contenido de una decisión.** DA01–DA40 no figuran en la ratificación del handoff: su estado es [PENDIENTE DE EVIDENCIA]. Ver `DECISIONS.md`.

Resumen operativo (expresado en el propio handoff):

- **[APROBADO]** Community y Professional se desarrollan de forma independiente.
- **[APROBADO]** Community: gratuita, capacidades fundamentales completas, sin dependencias remotas obligatorias. Licencia: ver LIC-01.
- **[APROBADO]** Professional: comercial, repositorio separado (`corporate-editorial-reports-pro`, **aún no creado**), licencia propietaria pendiente, basada en una versión identificada del núcleo Community.
- **[APROBADO]** Studio y Teams: ediciones futuras. **[NO IMPLEMENTADO]**.
- **[APROBADO]** Candidatos de motor PDF: Tectonic, LuaLaTeX, WeasyPrint, Typst. Chromium/Playwright: referencia experimental y QA.
- **[PENDIENTE]** Selección del motor PDF definitivo.
- **[APROBADO]** Diagram Design: referencia técnica y candidato a adaptador opcional; SVG como intercambio sujeto a validación. **[NO IMPLEMENTADO]**. Experimento E09 reservado.
- **[APROBADO]** Integridad de artefactos y paquetes con SHA-256. Objetos Git en SHA-1.

## 5. Límites absolutos (vigentes hasta nueva autorización explícita)

1. No acceder ni modificar directorios fuera de la raíz oficial sin autorización específica; no copiar identidad, código ni plantillas ajenos.
2. No instalar dependencias ni descargar paquetes o binarios.
3. No implementar la Skill definitiva ni seleccionar el motor PDF definitivo.
4. No publicar repositorios; no crear el repositorio Professional.
5. **No ejecutar nuevos `git add` ni `git commit`, no configurar remotos y no ejecutar `git push`, `fetch` ni `pull`** sin autorización explícita y posterior del propietario (GIT-02). Nunca `git add .`: usar listas explícitas de archivos. Sin `--amend`, `rebase` ni reescritura de historial.
6. No usar APIs facturables, no comprar créditos, no activar consumo de pago. **Costo variable adicional obligatorio: USD 0.** Ante cualquier duda de cobro, detenerse y consultar.
7. No utilizar documentos confidenciales en pruebas; usar solo datos sintéticos, rotulados como ficticios.
8. No presentar solicitudes a directorios ni declarar compatibilidad con un host sin validación.
9. No eliminar ni mover las carpetas de origen de la migración ni modificar `LICENSE` sin autorización explícita.
10. No reconstruir decisiones DA/REC/REV sin su documento original.

## 6. Separación de ediciones y clasificación de contenido

- No incluir en este repositorio componentes propietarios, licencias comerciales, claves, secretos ni código de Professional/Studio/Teams.
- No implementar pagos, servidores de licencias, DRM ni servicios remotos.
- Documentación administrativa **confidencial**: fuera de Git. Destino futuro: `_private\` en la raíz oficial (**no creada**; ya ignorada en `.gitignore`). El expediente `docs/publication-dossier/` también queda fuera del repositorio.
- Todo archivo versionable debe poder ser público algún día: **no escribir en él nada confidencial** (titularidad, rutas de usuario, credenciales, información de terceros).
- Clasificación de contenido (publicable / interno / evidencia experimental / confidencial / terceros / futuro Professional): ver `ARCHITECTURE.md`.

## 7. Protocolo de traspaso

Al terminar cada actividad autorizada, actualizar los documentos **locales** (no versionados) `HANDOFF.md` (asistente, actividad, decisiones, cambios, archivos, validaciones, resultados, problemas, pendientes, próximo paso, estado Git, restricciones, costos), `PROJECT_STATUS.md` y `TASKS.md`, y detenerse hasta nueva autorización.
Una compilación exitosa no equivale a un informe editorial aprobado.
Esos tres archivos de estado son **locales** (excluidos del repositorio, ver §3.1). Un código de salida `0` del validador tampoco equivale a un informe aprobado.

## 8. Estructura (dentro de la raíz oficial)

`canonical/` fuentes canónicas · `skills/` empaquetado de la Skill · `engines/` adaptadores de motor · `schemas/` esquemas · `examples/` ejemplos sintéticos · `tests/` pruebas y QA · `tools/` utilidades · `docs/` documentación · `.github/` configuración de GitHub · `experiments/` evidencia experimental (**conservada localmente; excluida de Git y de la distribución**). Salvo `experiments/` y los componentes funcionales **[PROPUESTO]**, todo es **estructura conceptual** sin implementación funcional. Componentes: FUNC-02 (`schemas/report-input.schema.json`, `tools/validate_input.py`, `docs/CONTRACT.md`), FUNC-03 (`tools/evidence_ledger.py`, `docs/EVIDENCE_LEDGER.md`), FUNC-04 (`tools/editorial_composer.py`, `docs/EDITORIAL_COMPOSITION.md`) y FUNC-05 (`tools/number_format.py`, `layout_plan.py`, `layout_html.py`, `report_build.py`, `pdf_build.py`, `pdf_inspect.py`), con sus pruebas en `tests/` y ejemplos sintéticos en `examples/`. **No modificar** el código ni las pruebas de FUNC-02, FUNC-03 y FUNC-04 sin autorización expresa y separada.
