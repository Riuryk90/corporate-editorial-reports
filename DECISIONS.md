# DECISIONS — Registro de decisiones

Leyenda: **[APROBADO]** ratificado por el propietario · **[PROPUESTO]** propuesta de un asistente sin ratificar · **[PENDIENTE]** sin resolver · **[PENDIENTE DE EVIDENCIA]** declarado pero sin documento fuente disponible · **[NO IMPLEMENTADO]** sin código.

> **Aviso de procedencia.** El texto de las decisiones DA, REC y REV reside en los informes EDITORIAL-SKILL-01…04, 05A, EDITORIAL-RECOVERY-01 y EDITORIAL-SKILL-05B.0 (versión completa con Diagram Design, vigente DA65–DA110). **Esos informes no han sido entregados.** Este archivo registra únicamente identificadores y lo que el handoff del 2026-12-17 y el propietario afirman expresamente. **No se reconstruye ninguna decisión.** Al recibir los informes, transcribir cada decisión con su identificador; en caso de discrepancia prevalece el informe 05B.0 completo sobre la versión interrumpida.

## A. Decisiones históricas por identificador

La columna «Estado» refleja lo que el handoff declara; «Evidencia» indica si existe el texto fuente. **Que un identificador conste como ratificado no autoriza implementar su contenido ni instalar dependencias.**

| Rango | Estado | Evidencia (texto fuente) |
|---|---|---|
| DA01–DA40 | **[PENDIENTE DE EVIDENCIA]** — el handoff no los menciona; no se asume que estén ratificados | no recibida |
| DA41–DA64 | [APROBADO] según el handoff 2026-12-17 | **[PENDIENTE DE EVIDENCIA]** |
| DA65–DA110 | [APROBADO] según el handoff (05B.0 completo) | **[PENDIENTE DE EVIDENCIA]** |
| REC01–REC12 | [APROBADO] según el handoff | **[PENDIENTE DE EVIDENCIA]** |
| REV01–REV18 | [APROBADO] según el handoff | **[PENDIENTE DE EVIDENCIA]** |
| Arquitectura documental canónica | [APROBADO] según el handoff | **[PENDIENTE DE EVIDENCIA]** |
| Experimentos E01–E09 | [APROBADO] según el handoff | **[PENDIENTE DE EVIDENCIA]** (solo E09 se menciona: reservado a Diagram Design) |

Las decisiones de investigaciones anteriores **no se declaran aprobadas automáticamente**: solo las que el propietario ratificó de forma expresa.

## B. Decisiones expresadas en el handoff

Los identificadores `H-xx` son **provisionales, asignados por el asistente para este registro**; no son identificadores del propietario.

| ID provisional | Decisión | Estado |
|---|---|---|
| H-01 | Community y Professional se desarrollan de forma independiente. | [APROBADO] |
| H-02 | Community: gratuita. (El handoff mencionaba «futura licencia MIT»; ver LIC-01: licencia **pendiente de revisión**.) | [APROBADO] gratuita · licencia [PENDIENTE] |
| H-03 | Professional: comercial, de pago, repositorio separado, licencia propietaria por definir, basada en versión identificada del núcleo Community. | [APROBADO] |
| H-04 | Studio y Teams: ediciones futuras; no implementar. | [APROBADO] |
| H-05 | Candidatos principales de motor: Tectonic, LuaLaTeX, WeasyPrint, Typst. | [APROBADO] |
| H-06 | Chromium y Playwright: referencias experimentales y herramientas de QA. | [APROBADO] |
| H-07 | Diagram Design: referencia técnica prioritaria y candidato a adaptador opcional; SVG como intercambio sujeto a validación; visualizaciones fundamentales en Community; sin dependencias remotas obligatorias; E09 reservado. | [APROBADO] |
| H-08 | Repositorio Community: `Riuryk90/corporate-editorial-reports`, rama `main`, objetos Git SHA-1, integridad de artefactos SHA-256, visibilidad inicial privada, pública solo con autorización. | [APROBADO] (estado de visibilidad: ver I-01) |
| H-09 | Ubicación local: ver **PATH-01**. La ubicación del handoff (`C:\Proyectos\Corporate_Editorial_Reports` y `…_Experiments\05B1`) **quedó obsoleta**, ver MIG-01. | **Sustituida por PATH-01** |
| H-10 | Sin commits/pushes, sin dependencias nuevas, sin APIs facturables; costo variable adicional USD 0. | [APROBADO] |

## C. Reglas del propietario posteriores al handoff

| ID | Regla | Estado | Fecha |
|---|---|---|---|
| PATH-01 | Única raíz oficial `C:\Proyectos\Corporate Editorial Reports Skill`; no crear raíces, repositorios paralelos ni directorios experimentales externos sin autorización. | [APROBADO] | 2026-12-17 |
| GIT-01 | Commits con el correo privado `noreply` de GitHub de la cuenta del propietario; no tocar la configuración global. Ampliada en GIT-01A: **autor `Riuryk90`**; **sin trailers automáticos `Co-Authored-By`**. Actualizada en GIT-02B: correo **confirmado por el propietario** y configurado a nivel **local**. | [APROBADO] · configurada y comprobada | 2026-12-17 |
| GIT-02 | `git init` y primer commit local **ejecutados** (GIT-02A, GIT-02B). Cada commit nuevo, el remoto y cualquier push **requieren autorización explícita y separada**. | [APROBADO] hasta el primer commit · resto [PENDIENTE] de autorización | 2026-12-17 / 2026-12-18 |
| LIC-01 | Licencia Community pendiente de revisión; `LICENSE` es borrador provisional, no autoriza publicar bajo MIT y **no está versionado** (ignorado; ausente del primer commit). Community **no está oficialmente licenciada bajo MIT**. No modificar el borrador. | [APROBADO] regla · licencia [PENDIENTE] | 2026-12-17 |
| MIG-01 | Alcance original: solo preflight y planificación. Migración física **ejecutada y verificada** en PATH-01-M1 bajo autorización expresa y separada (619/619 archivos con SHA-256; manifiesto histórico en `experiments\05B1\env\migration-manifest-sha256.txt`, **no modificar**). Carpetas de origen (obsoletas, **no operativas**): `C:\Proyectos\Corporate_Editorial_Reports` y `C:\Proyectos\Corporate_Editorial_Reports_Experiments`; **no eliminadas**, retiro sujeto a autorización. | [APROBADO] · ejecutada | 2026-12-17 |
| M2-DOC | Saneamiento documental autorizado (PATH-01-M2): corregir rutas, gobernanza y estado sin reconstruir información no verificada. | [APROBADO] · ejecutada | 2026-12-17 |
| GIT-01A-EXCL | **Exclusiones del repositorio (primer commit y siguientes)**: `LICENSE` (provisional), `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `docs/publication-dossier/` (completo), `experiments/` (evidencia, caché y artefactos), `_private/`, `.claude/`. Se conservan localmente; quedan en `.gitignore`. `AGENTS.md`, `CLAUDE.md` y `DECISIONS.md` **no** se excluyen. | [APROBADO] | 2026-12-17 |
| GIT-01A-LF | Política de saltos de línea LF para texto (`.gitattributes`); binarios sin conversión. | [APROBADO] | 2026-12-17 |
| GIT-01A-VIS | Visibilidad **Private** de `Riuryk90/corporate-editorial-reports` **confirmada por el propietario**. Verificación técnica mediante API autenticada **no realizada**; permisos de escritura **no verificados**. No hacer push sin autorización (GIT-02). | [APROBADO] · verificación técnica [PENDIENTE] | 2026-12-17 |
| GIT-02A | Evidencia: `git init -b main --object-format=sha1` solo en la raíz oficial; rama `main`, formato SHA-1, 0 commits, 0 remotos. `git check-ignore -v` confirmó la exclusión de `LICENSE`, `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `docs/publication-dossier/` y los 592 archivos de `experiments/`; `git add -n` propuso exactamente los 23 candidatos. | [APROBADO] · ejecutada | 2026-12-18 |
| GIT-02B | Evidencia: identidad **local** `Riuryk90` + correo `noreply` confirmado por el propietario (configuración global sin cambios); staging explícito de 23 archivos; validaciones previas (`diff --cached --check`, `ls-files --eol`, barrido de secretos) sin hallazgos; primer commit local `daa10d2e141daf78937922470d4f4594ce893d15` (árbol `36fb4774f8e1a939207128af3db2efa4ed4db02f`), sin trailers, `git fsck --full` limpio. | [APROBADO] · ejecutada | 2026-12-18 |
| GIT-02C | Segundo commit local exclusivamente documental que sincroniza `CHANGELOG`, `README`, `AGENTS` y `DECISIONS` con el estado real. No reescribe el primer commit; sin trailers; sin remoto ni push. | [APROBADO] · ejecución en este commit | 2026-12-18 |

**Resumen de estado (GIT-02C).** Identidad Git local: configurada y comprobada. Correo `noreply`: confirmado por el propietario. GitHub Private: confirmado por el propietario. Verificación autenticada de permisos de escritura: **pendiente**. Remoto: **no configurado**. Push: **no autorizado**. LIC-01: **pendiente**.

## D. Pendientes de decisión

- Motor PDF definitivo. [PENDIENTE]
- Identidad gráfica definitiva. [PENDIENTE]
- Licencia Community definitiva y titular legal del copyright (LIC-01). [PENDIENTE]
- Licencia propietaria de Professional. [PENDIENTE]
- Configuración del remoto `origin` y autorización del primer push (GIT-02). [PENDIENTE]
- Verificación autenticada de la visibilidad y de los permisos de escritura del repositorio GitHub. [PENDIENTE]
- Canal de reporte de vulnerabilidades (`SECURITY.md`). [PENDIENTE]
- Política del caché experimental (conservar o regenerar) y qué fuentes sintéticas se versionarían en el futuro. [PENDIENTE]
- Retiro de las carpetas de origen de la migración. [PENDIENTE]
- Criterio formal para reclasificar resultados de QA (ver `docs/EXPERIMENTS.md`); hasta que exista, **se mantienen las cifras originales**. [PENDIENTE]
- Revisión de `THIRD_PARTY_NOTICES.md` con licencias verificadas de terceros. [PENDIENTE]

## E. Incidencias

| ID | Estado | Descripción |
|---|---|---|
| I-01 | **Abierta (Private confirmada por el propietario; verificación técnica por API autenticada pendiente)** | Visibilidad del remoto `Riuryk90/corporate-editorial-reports`. El 2026-12-17 un sondeo anónimo lo vio público (HTTP 200). Después el propietario **confirmó directamente** que la visibilidad es **Private**. Evidencia técnica registrada (indirecta, sin leer el campo `visibility`): API anónima HTTP 404; `ls-remote` anónimo falla; `ls-remote` autenticado funciona y el repositorio está vacío. Esa evidencia es **diferencial** y no sustituye una lectura mediante API autenticada, que **no se ha realizado**. **Permisos de escritura: no verificados.** No se ha modificado ninguna configuración de GitHub. |
| I-02 | Abierta | Informes de entrada no entregados (ver aviso de procedencia). |
| I-03 | Cerrada | Raíces de trabajo duplicadas creadas por error de ubicación → consolidadas en PATH-01 (MIG-01). |
