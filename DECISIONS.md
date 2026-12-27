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
| H-02 | Community: gratuita. (El handoff mencionaba «futura licencia MIT»; ratificada el 2026-12-24, ver LIC-01-R.) | [APROBADO] |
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
| GIT-02 | `git init` y primer commit local **ejecutados** (GIT-02A, GIT-02B). El remoto se configuró en GIT-03B y se hizo el primer push en GIT-03C, bajo autorizaciones separadas. Cada commit nuevo, cambio de remoto y push **siguen requiriendo autorización explícita y separada**. | [APROBADO] · cada operación nueva [PENDIENTE] de autorización | 2026-12-17 / 2026-12-18 |
| LIC-01 | Licencia Community pendiente de revisión; `LICENSE` es borrador provisional, no autoriza publicar bajo MIT y **no está versionado** (ignorado; ausente del primer commit). Community **no está oficialmente licenciada bajo MIT**. No modificar el borrador. (Sustituida por LIC-01-R.) | [APROBADO] · histórica | 2026-12-17 |
| LIC-01-R | El propietario ratifica **MIT** para Community 1.0 y fija `Riuryk90` como titular del aviso de copyright. `LICENSE` pasa a ser versionable. Quedan sin cubrir tipografías, fotografías, logotipos y datos. | [APROBADO] | 2026-12-24 |
| LIC-01-T | El propietario pide que su nombre figure como autor y titular: el aviso de copyright pasa a `Wincenth Matthews Muñoz (Riuryk90)` en `LICENSE`, el paquete, el README y el sitio. La identidad de los commits no cambia (GIT-01). | [APROBADO] · ejecutada | 2026-12-26 |
| MIG-01 | Alcance original: solo preflight y planificación. Migración física **ejecutada y verificada** en PATH-01-M1 bajo autorización expresa y separada (619/619 archivos con SHA-256; manifiesto histórico en `experiments\05B1\env\migration-manifest-sha256.txt`, **no modificar**). Carpetas de origen (obsoletas, **no operativas**): `C:\Proyectos\Corporate_Editorial_Reports` y `C:\Proyectos\Corporate_Editorial_Reports_Experiments`; **no eliminadas**, retiro sujeto a autorización. | [APROBADO] · ejecutada | 2026-12-17 |
| M2-DOC | Saneamiento documental autorizado (PATH-01-M2): corregir rutas, gobernanza y estado sin reconstruir información no verificada. | [APROBADO] · ejecutada | 2026-12-17 |
| GIT-01A-EXCL | **Exclusiones del repositorio (primer commit y siguientes)**: `LICENSE` (provisional), `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `docs/publication-dossier/` (completo), `experiments/` (evidencia, caché y artefactos), `_private/`, `.claude/`. Se conservan localmente; quedan en `.gitignore`. `AGENTS.md`, `CLAUDE.md` y `DECISIONS.md` **no** se excluyen. | [APROBADO] | 2026-12-17 |
| GIT-01A-LF | Política de saltos de línea LF para texto (`.gitattributes`); binarios sin conversión. | [APROBADO] | 2026-12-17 |
| GIT-01A-VIS | Visibilidad **Private** de `Riuryk90/corporate-editorial-reports` **confirmada por el propietario**. Verificación técnica mediante API autenticada **no realizada**; permisos de escritura **no verificados**. No hacer push sin autorización (GIT-02). | [APROBADO] · verificación técnica [PENDIENTE] | 2026-12-17 |
| GIT-02A | Evidencia: `git init -b main --object-format=sha1` solo en la raíz oficial; rama `main`, formato SHA-1, 0 commits, 0 remotos. `git check-ignore -v` confirmó la exclusión de `LICENSE`, `HANDOFF.md`, `PROJECT_STATUS.md`, `TASKS.md`, `docs/publication-dossier/` y los 592 archivos de `experiments/`; `git add -n` propuso exactamente los 23 candidatos. | [APROBADO] · ejecutada | 2026-12-18 |
| GIT-02B | Evidencia: identidad **local** `Riuryk90` + correo `noreply` confirmado por el propietario (configuración global sin cambios); staging explícito de 23 archivos; validaciones previas (`diff --cached --check`, `ls-files --eol`, barrido de secretos) sin hallazgos; primer commit local `daa10d2e141daf78937922470d4f4594ce893d15` (árbol `36fb4774f8e1a939207128af3db2efa4ed4db02f`), sin trailers, `git fsck --full` limpio. | [APROBADO] · ejecutada | 2026-12-18 |
| GIT-02C | Segundo commit local exclusivamente documental que sincroniza `CHANGELOG`, `README`, `AGENTS` y `DECISIONS` con el estado real. No reescribe el primer commit; sin trailers; en ese momento sin remoto ni push. | [APROBADO] · ejecutada | 2026-12-18 |
| GIT-03A | Verificación autenticada de visibilidad y permisos del repositorio: **NO VERIFICABLE** (sin `gh`, sin tokens, navegador sin sesión). La visibilidad Private sigue siendo una declaración del propietario. | [PENDIENTE] verificación | 2026-12-18 |
| GIT-03B / GIT-03C | Remoto `origin` configurado (`https://github.com/Riuryk90/corporate-editorial-reports.git`) y primer push de `main` (`f17b06a237897090b3397217217f348fadab3bd2`), sin `--force`, bajo autorización expresa del propietario. | [APROBADO] · ejecutada | 2026-12-18 |
| FUNC-02 | Contrato `report-input` v0.1 preliminar (JSON Schema 2020-12), validador determinista Python, CLI con `--strict` y 109 pruebas (Python 3.12.3, Windows 11). Política de códigos de salida `0/1/2/3/4`, **aprobada por el propietario**; exit `0` no significa informe aprobado. El resto del contrato v0.1 **no está ratificado formalmente**. Auditoría R1 no independiente. Commits `a08dd39` y `460943a`. | [PROPUESTO] · ejecutada; política de salida [APROBADO] | 2026-12-18 |
| GIT-04 | Push de FUNC-02 a `origin/main` (`f17b06a..460943a`), fast-forward, sin `--force`. | [APROBADO] · ejecutada | 2026-12-18 |
| FUNC-03 | Libro de evidencia y trazabilidad (`tools/evidence_ledger.py`): recálculo decimal exacto, estados de cálculo y de evidencia; todo «trazable, no verificado». Commit `9ba641d`. El orden de operandos de las derivaciones se toma de la posición en `inputs` y **no está ratificado por el contrato**. | [PROPUESTO] · preliminar | 2026-12 |
| FUNC-04 | Composición editorial y modelo semántico `report-semantic` v0.1 (`tools/editorial_composer.py`); no redacta interpretaciones ni recomendaciones propias. Commit `21f3826`. | [PROPUESTO] · preliminar | 2026-12 |
| FUNC-05 | Plan de página, HTML multipágina autónomo, PDF con Edge headless local como herramienta de desarrollo (**no** se elige motor definitivo) e inspección independiente del PDF. Commit `9fbee90`, publicado en `origin/main`. Tolerancia A4 de 1 pt provisional; impresión, accesibilidad, otros visores y plataformas **NOT TESTED**. | [PROPUESTO] · preliminar | 2026-12 |

**Resumen de estado (GIT-02C, histórico; ver el resumen vigente más abajo).** Identidad Git local: configurada y comprobada. Correo `noreply`: confirmado por el propietario. GitHub Private: confirmado por el propietario. Verificación autenticada de permisos de escritura: **pendiente**. Remoto: **no configurado**. Push: **no autorizado**. LIC-01: **pendiente**.

**Resumen de estado vigente.** Remoto `origin` configurado; `main` publicado en `origin/main`, incluidos FUNC-02 a FUNC-05. GitHub Private: **declarado por el propietario; la existencia de acceso anónimo denegado y autenticado permitido es evidencia indirecta, no certificación**. FUNC-02 a FUNC-05: preliminares, probados solo en Windows 11 con Python 3.12.3 (y Edge 159 para el PDF), sin validación técnica independiente. LIC-01: **pendiente**.

### C.2 DEC-01 (2026-12-21): respuesta del propietario

Registro detallado (58 decisiones con alternativa elegida, condiciones y estado) en el material local de auditoría; aquí solo el resumen. **19** aprobadas, **13** aprobadas con condiciones, **11** aprobadas para prueba experimental (candidatas de implementación; ratificación visual pendiente sobre el informe completo regenerado) y **15** (Bloque 4) pendientes, sin aprobación automática. ED-01 se respondió con la alternativa B (directivas de presentación; no se modifica `report-input` v0.1). No se reabren D-4, D-5 ni D-8. VIS-06, VIS-07 y VIS-09 quedan registradas para bloques futuros; la recomendación automática de comparadores y los títulos analíticos automáticos son funciones futuras. **No autorizados:** `report-input` v0.2, cambios funcionales en FUNC-02/03, identidad visual definitiva, integración fotográfica completa, FUNC-05.7. [APROBADO] por el propietario; implementación [EXPERIMENTAL].

### C.3 CONTRACT-02 (2026-12-21): evolución controlada del contrato y ratificación (CONTRACT-02-C)

Autorizado por el propietario: commit local de FUNC-04-R2 y FUNC-05.6 (`64b5879`), diseño e implementación acotada de `report-input` v0.2, resolución de AUD-006 mediante relaciones semánticas explícitas y correcciones objetivas D-01…D-05. En CONTRACT-02-C el propietario **ratificó el diseño**, autorizó el commit local de CONTRACT-02 y, después, el push controlado de los dos commits pendientes (`64b5879` y el de CONTRACT-02), sin force. No se autorizó rediseño visual general ni migración obligatoria de v0.1.

| ID | Decisión | Estado |
|---|---|---|
| CON-02-A | v0.2 = v0.1 + `derivations[].result_data_id` y `sources[].date_kind`, ambos opcionales; el vínculo vive en la derivación; **nunca** se infiere por valor, nombre, período ni proximidad. Diseño ratificado por el propietario. | [APROBADO] (diseño); implementación preliminar |
| CON-02-B | Compatibilidad obligatoria con v0.1: se valida con sus reglas y su salida no cambia; sin migración obligatoria. | [APROBADO] |
| CON-02-C | AUD-006 se considera resuelto **únicamente para totales vinculados explícitamente**; los totales sin vínculo son una limitación conocida. | [APROBADO] |
| CON-02-D | La comprobación cronológica exige una fecha de emisión explícita (`issue_date_iso`) y nunca modifica las fechas de las fuentes. | [PROPUESTO] (incluida en la implementación; no mencionada de forma específica en la ratificación) |
| CON-02-E | Capacidad futura: que la Skill identifique posibles relaciones entre datos y consulte al usuario cuando haya incertidumbre, antes de construir el contrato. **No se implementa ahora.** | [PENDIENTE] |
| CON-02-F | La tolerancia A4 de 1 pt se mantiene como **provisional**; `PDF-A4-STRICT` sigue siendo FAIL conocido y no bloqueante. | [APROBADO] |
| CON-02-G | Las figuras siguen pendientes de aprobación editorial humana. No se declara validación independiente ni portabilidad multiplataforma. | [PENDIENTE DE EVIDENCIA] |
| ID-01 | Identidad corporativa configurable: **perfil independiente** (`--identity`), no una ampliación de `--presentation`; contrato estricto, procedencia por token, colores semánticos no configurables, contraste medido con alternativa segura por rol sin alterar en silencio el color suministrado, logotipo PNG/SVG restringido incrustado e inerte, tipografía solo del catálogo local con familia solicitada/efectiva informada. Implementación preliminar; commit local `feat: add configurable corporate identity profiles`, sin push. | Arquitectura **[APROBADO]** (ID-01-C); implementación [EXPERIMENTAL] |
| ID-01-D02 | Acento corporativo explícito en `restrained`: solo separadores de marca (regla de portada y filete de cabecera); nunca estados, advertencias, polaridad ni retícula; sin perfil o con perfil vacío la salida no cambia. | [APROBADO] (implementación preliminar) |
| ID-01-D03 | Contraste: `fallback` por rol (predeterminado, con advertencia, valor original, valor aplicado y justificación; la variante propuesta no se aplica sola) y `strict` para fidelidad estricta de marca. | [APROBADO] |
| ID-01-D04 | Umbrales de contraste diferenciados por función, provisionales; contraste 3,10 del perfil tecnológico registrado como margen estrecho; sin nuevos mínimos definitivos ni declaración normativa de accesibilidad. | [APROBADO] (provisional) |
| ID-01-D05 | Catálogo tipográfico de ocho familias locales, provisional; sin instalar ni distribuir fuentes; el sistema tipográfico definitivo es de ID-02. | [APROBADO] (provisional) |
| ID-01-D06 | Capacidades futuras pendientes: fondos oscuros, paletas recomendadas, logotipos por página, portabilidad multiplataforma, validación de enlaces simbólicos y glifo U+2011. | [PENDIENTE] |

## D. Pendientes de decisión

- Motor PDF definitivo. [PENDIENTE]
- Identidad gráfica definitiva. [PENDIENTE]
- Licencia propietaria de Professional. [PENDIENTE]
- Cada push posterior al inicial requiere autorización explícita (GIT-02); el remoto y el primer push ya se ejecutaron. [PENDIENTE por operación]
- Ratificación formal del contrato `report-input` v0.1 y alcance de FUNC-03 (evidencia y trazabilidad). [PENDIENTE]
- Validación técnica independiente y compatibilidad multiplataforma de FUNC-02 a FUNC-05. [PENDIENTE]
- Revisión editorial humana de las cuatro figuras del escenario extendido y política numérica por unidad (decimales). [PENDIENTE]
- Ratificación del orden de operandos de FUNC-03. [PENDIENTE]
- Identidad propia del proyecto (ID-02) y su relación con la identidad corporativa; paleta sugerida (VIS-11), revisión humana de los informes de ID-01 y mejoras compositivas identificadas (jerarquía de cifras, tarjetas menos saturadas, aprovechamiento del espacio, advertencias integradas). [PENDIENTE]
- Desviación documental de ID-01: `DESIGN.md` (local) se redactó después de implementar; la decisión arquitectónica estaba fijada antes de codificar. [REGISTRADO]
- Deuda menor de FUNC-02: evidencia de mutaciones reproducible (H-8) y lógica duplicada (H-10). [PENDIENTE]
- Verificación autenticada de la visibilidad y de los permisos de escritura del repositorio GitHub. [PENDIENTE]
- Canal de reporte de vulnerabilidades (`SECURITY.md`). [PENDIENTE]
- Política del caché experimental (conservar o regenerar) y qué fuentes sintéticas se versionarían en el futuro. [PENDIENTE]
- Retiro de las carpetas de origen de la migración. [PENDIENTE]
- Criterio formal para reclasificar resultados de QA (ver `docs/EXPERIMENTS.md`); hasta que exista, **se mantienen las cifras originales**. [PENDIENTE]
- Revisión de `THIRD_PARTY_NOTICES.md` con licencias verificadas de terceros. [PENDIENTE]

## E. Incidencias

| ID | Estado | Descripción |
|---|---|---|
| I-01 | **Abierta (Private confirmada por el propietario; verificación técnica por API autenticada pendiente)** | Visibilidad del remoto `Riuryk90/corporate-editorial-reports`. El 2026-12-17 un sondeo anónimo lo vio público (HTTP 200). Después el propietario **confirmó directamente** que la visibilidad es **Private**. Evidencia técnica registrada (indirecta, sin leer el campo `visibility`): API anónima HTTP 404; `ls-remote` anónimo falla; `ls-remote` autenticado funciona y el repositorio está vacío. Esa evidencia es **diferencial** y no sustituye una lectura mediante API autenticada, que **no se ha realizado** (GIT-03A: NO VERIFICABLE). Tras el push inicial, un sondeo anónimo devolvió 404 en la página y la API: indica que no es público, pero no prueba Private. **Permisos de escritura: no verificados formalmente** (el push se completó con las credenciales existentes). No se ha modificado ninguna configuración de GitHub. |
| I-02 | Abierta | Informes de entrada no entregados (ver aviso de procedencia). |
| I-03 | Cerrada | Raíces de trabajo duplicadas creadas por error de ubicación → consolidadas en PATH-01 (MIG-01). |
