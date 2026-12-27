# Changelog

Formato basado en Keep a Changelog y versionado semántico.

## [Sin publicar]

- Plugin para Claude en `plugin/` y marketplace en `.claude-plugin/marketplace.json`, generados desde las mismas fuentes que el ZIP.
- La Skill indica cómo usar un Chromium ya instalado cuando no hay Edge.
- Primeras ejecuciones en claude.ai (2026-12-27), como Skill y como plugin.

## [1.0.0] — Community — 2026-12-26 (preparada; sin publicar hasta que el propietario lo autorice)

Primera versión. Alcance funcional congelado. Notas completas: [docs/RELEASE-NOTES-1.0.0.md](docs/RELEASE-NOTES-1.0.0.md).

- Informe editorial en español, A4 o carta horizontal (HTML y PDF), con cifras calculadas y trazables y aprobación humana en tres niveles.
- Las afirmaciones del texto libre que el control reconoce como contradichas o sin respaldo detienen la construcción. El control es léxico (25 de 60 falsedades no rechazadas en la medición ciega): por eso todo texto del redactor queda marcado con ◇ antes y después de aprobar.
- Las declaraciones de límites («con dos períodos no se puede establecer una tendencia») ya no se rechazan.
- Autoría y titular del aviso de licencia: Wincenth Matthews Muñoz (Riuryk90).
- Sitio de documentación en `docs/` (inglés y español), ejemplos descargables y matriz de tipos de informe.
- Corregido CER-11-11: una negación explícita ya no rotula los datos como sintéticos.
- Aprendizajes de la aceptación incorporados como reglas para el agente (no como controles del motor) y backlog en `docs/BACKLOG-v1.1.md`.
- Instalación desde ZIP con manifiesto SHA-256; instrucciones para Claude Code y claude.ai; versión en los metadatos de la Skill.
- Documentación, política de seguridad, plan v1.1 y diferenciación Community / Professional.

No incluido: validación independiente, pruebas en macOS y Linux, activación en un agente y subida a claude.ai.

## Historial de desarrollo anterior a 1.0.0

### Cierre de integridad analítica (CER-INTEGRITY-01) — 2026-12-24 [EXPERIMENTAL]
- Nuevo `tools/assertions.py`: lo que la prosa libre afirma se comprueba contra la tabla completa (dirección, período, puesto, comparación, extremo, juicio) y contra la pertinencia de sus premisas. Cubre formas frecuentes; las paráfrasis no reconocidas siguen quedando «por revisar».
- Léxico causal ampliado; certeza prohibida en hipótesis.
- Solicitud: preguntas compuestas, organización en primera persona, preguntas sobre relaciones no declaradas.
- Correcciones visuales (portada, tarjetas, contraportada, cifras del resumen). Detalle en `skill/CHANGELOG.md`.

### Estabilización para Community 1.0 — 2026-12-24 [EXPERIMENTAL]
- Licencia MIT (LIC-01-R).
- Carta horizontal además de A4 (`--page-size`, o en la solicitud); el A4 no cambia. Vertical y A3 siguen desactivados.
- Corregidos los 13 hallazgos de la reauditoría CER-INDEPENDENT-REAUDIT-01 (verificación del constructor; pendiente de revisión independiente). Detalle para la persona usuaria en `skill/CHANGELOG.md`.
- Sin comprobar que los gráficos se ven no hay aprobación; valor p de tendencia solo con 50 períodos o más; escalas de moneda solo si se declaran.
- Paquete reproducible (texto en LF, ZIP sin compresión) y verificación más estricta: `python -I -B -X utf8 packaging/verify_package.py ZIP --sha256 HUELLA --source`.

Estado de Git: repositorio inicializado (rama `main`, SHA-1), con el primer commit `daa10d2e141daf78937922470d4f4594ce893d15`. El remoto `origin` está configurado y `main` se ha publicado en GitHub (visibilidad Private declarada por el propietario; sin verificación autenticada). Identidad local confirmada: autor `Riuryk90` y correo privado `noreply` de GitHub; sin trailers `Co-Authored-By`. No existe ninguna versión publicada.

### Añadido
- 2026-12-17 — Bootstrap local (EDITORIAL-SKILL-05B.0-R): documentos de gobernanza y estructura conceptual. Sin funcionalidad.
- 2026-12-17 — Experimento técnico aislado (EDITORIAL-SKILL-05B.1): línea base **[EXPERIMENTAL]** con Tectonic 0.17.0 y datos ficticios; resumen en `docs/EXPERIMENTS.md`. No selecciona motor PDF.
- 2026-12-17 — Preparación de Git (GIT-01A): `.gitattributes` (saltos de línea LF) y reglas de exclusión reforzadas en `.gitignore`.
- 2026-12-18 — GIT-02A: inicialización de Git (`git init -b main --object-format=sha1`) y validación de las exclusiones con Git real (`git check-ignore`, `git add -n`). Sin commits en ese bloque.
- 2026-12-18 — GIT-02B: **primer commit local** `daa10d2e141daf78937922470d4f4594ce893d15` (23 archivos), con identidad local `Riuryk90`.
- 2026-12-18 — GIT-03B: remoto `origin` configurado (`https://github.com/Riuryk90/corporate-editorial-reports.git`), sin push.
- 2026-12-18 — GIT-03C: primer push de `main` (`f17b06a237897090b3397217217f348fadab3bd2`), sin `--force`.
- 2026-12-18 — FUNC-02 **[PROPUESTO]**, preliminar: contrato `report-input` v0.1 (JSON Schema 2020-12), validador determinista en Python, CLI de texto y JSON con modo `--strict`, ejemplo sintético y 109 pruebas aprobadas (Python 3.12.3, Windows 11; otras plataformas NOT TESTED). Política de salida `0/1/2/3/4`; exit `0` no equivale a un informe aprobado. Especificación en `docs/CONTRACT.md`. Commit `a08dd396294eb89e53af2680e40dd046205a9fd9`.
- 2026-12-18 — GIT-04: FUNC-02 publicado en `origin/main` (commits `a08dd39` y `460943a`), sin `--force`.

- 2026-12 — FUNC-03 **[PROPUESTO]**, preliminar: libro de evidencia y trazabilidad (`tools/evidence_ledger.py`, commit `9ba641d`).
- 2026-12 — FUNC-04 **[PROPUESTO]**, preliminar: composición editorial y modelo semántico `report-semantic` v0.1 (`tools/editorial_composer.py`, commit `21f3826`).
- 2026-12 — FUNC-05 **[PROPUESTO]**, preliminar: plan de página, informe HTML multipágina, PDF con Edge headless local e inspección del PDF (commit `9fbee90`).
- 2026-12-22 — ID-01-C: **arquitectura de ID-01 aprobada por el propietario** (D01…D06; implementación preliminar); acento explícito discreto en `restrained` (regla de portada y filete de cabecera; `Resolved.accent_in_use()`, el acento explícito se verifica en contraste gráfico también en `restrained`); +11 pruebas (857 en total, 1 omitida); perfil vacío o ausente sigue siendo byte a byte idéntico; modelo semántico y plan sin cambios; `PDF-A4-STRICT` sigue siendo FAIL conocido. Registrada la desviación documental de `DESIGN.md` (redactado tras implementar). Commit local `feat: add configurable corporate identity profiles`, sin push; ID-02 no iniciado.
- 2026-12-21 — ID-01 **[EXPERIMENTAL]** (implementación preliminar, sin validación independiente ni revisión humana de los informes): identidad corporativa configurable como **perfil independiente** (`--identity`; `tools/identity.py`, `schemas/corporate-identity-v0.1.schema.json`, `docs/CORPORATE_IDENTITY.md`, `tests/test_identity.py`, +68 pruebas; 846 en total). Tokens de color centralizados con procedencia (`explicit`/`default`/`derived`), contraste medido con alternativa segura por rol, logotipo local PNG/SVG restringido incrustado como imagen inerte, tipografía del catálogo local, tratamientos `restrained`/`expressive`/`structural`; con perfil vacío o ausente el HTML es idéntico byte a byte. `pdf_build.py` añade `PDF-IDENTITY-FONTS`; `scan_html` admite únicamente la imagen `data:` del logotipo. No modifica FUNC-02/03/04 ni `report-input`.

### Cambiado
- 2026-12-17 — Migración física (PATH-01-M1, MIG-01): consolidación en la única raíz oficial; 619 archivos verificados con SHA-256; orígenes antiguos intactos.
- 2026-12-17 — Saneamiento documental (PATH-01-M2): reglas PATH-01, GIT-01, GIT-02, LIC-01 y MIG-01; rutas unificadas; estado experimental corregido.
- 2026-12-17 — GIT-00 (auditoría previa al commit, solo lectura), GIT-01A, GIT-01B y GIT-01C: `SECURITY.md` distingue controles reales de objetivos; `THIRD_PARTY_NOTICES.md` registra el uso experimental de terceros; referencias a documentos locales corregidas en `ROADMAP.md`, `CONTRIBUTING.md`, `README.md` y `AGENTS.md`; textos de visibilidad actualizados (Private confirmada por el propietario).
- 2026-12-18 — GIT-02C: sincronización documental de `CHANGELOG.md`, `README.md`, `AGENTS.md` y `DECISIONS.md` con el estado real del repositorio (segundo commit local, solo documentación).
- 2026-12-18 — GIT-03A: la verificación autenticada de visibilidad y permisos resultó **NO VERIFICABLE** (sin `gh`, sin tokens, navegador sin sesión); se mantiene pendiente.
- 2026-12-18 — FUNC-02-R1 (auditoría, no independiente) y FUNC-02-R2: se corrigieron excepciones por tipos inesperados, caracteres Unicode sustitutos aislados y el código de salida de errores internos (ahora `4`).
- 2026-12-18 — Sincronización documental (FUNC-02-DOC y DOC-05) de `README.md`, `AGENTS.md`, `ARCHITECTURE.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `DECISIONS.md` y `ROADMAP.md` con el estado real.

- Auditoría integral (AUDIT-01, commit `fd4a731`, publicado en `origin/main`): el inspector de PDF rechaza con `PdfInspectError` los PDF malformados (árbol de páginas cíclico, referencias inexistentes, MediaBox no numérica) en lugar de lanzar excepciones internas; `pdf_build` avisa si no puede borrar el perfil temporal de Edge; las etiquetas «Ref.:» y «Nota:» de las figuras ya no quedan huérfanas al final de una línea (el HTML de ejemplo se regeneró); pruebas nuevas de escape de HTML, de limpieza de recursos y de robustez del inspector (630 pruebas).

- 2026-12-21 — DEC-01 / FUNC-04-R2 / FUNC-05.6 **[EXPERIMENTAL]**, commit local `64b5879`: FUNC-04 añade a cada `chart_spec` los campos aditivos `sources`, `data_without_source` y `source_basis` (`declared_not_verified`; mismo `report-semantic` v0.1 y mismo contrato de entrada); un dato «Total» **no** se excluye de un gráfico por nombre ni por coincidencia numérica (el contrato v0.1 no enlaza datos con derivaciones; AUD-006 sigue abierto). FUNC-05.6 añade `tools/number_policy.py` (decimales por familia de unidad, series homogéneas, variaciones con signo, valores cercanos a cero inequívocos), `--presentation` en `report_build.py` (modo lector o auditoría, decimales, fecha de emisión, versión y texto de pie opcionales; nunca la fecha de compilación), fuentes por figura, notas «Discrepa [n]» con diferencia = declarado − recálculo, unidades íntegras, etiquetas de valor que no cruzan la serie y texto informativo de al menos 8 pt. El modo lector es el predeterminado: el HTML de ejemplo se regeneró. 686 pruebas. Decisiones del propietario en DEC-01: ver `DECISIONS.md`.
- 2026-12-21 — CONTRACT-02 / CONTRACT-02-C: **diseño de `report-input` v0.2 ratificado por el propietario** (implementación preliminar, sin validación independiente; commit `feat: add backward-compatible report-input v0.2 and explicit derivation links`): `report-input` v0.2 aditivo y opcional (`derivations[].result_data_id`, `sources[].date_kind`; v0.1 sigue siendo válido y su salida no cambia), validación por versión con códigos `LNK-RESULT-*`, `result_links` en el libro (solo v0.2), AUD-006 resuelto únicamente para totales vinculados (se excluyen del gráfico por categorías, permanecen en la tabla con aviso), `tools/date_check.py` (D-01), notas de figuras no propuestas (SEM-09) y modo lector sin códigos (D-02), tablas sin «exactos» y aviso de redondeo (D-03), estados de polaridad (D-04), escenario de cifras límite y símbolos (D-05). 778 pruebas aprobadas. Decisiones del propietario: AUD-006 resuelto únicamente para totales vinculados explícitamente (los totales sin vínculo son una limitación conocida); la detección asistida de relaciones con consulta al usuario queda como capacidad futura, **no implementada**; tolerancia A4 de 1 pt provisional y `PDF-A4-STRICT` como FAIL conocido no bloqueante; figuras pendientes de aprobación editorial humana; sin validación independiente ni portabilidad multiplataforma. Propuesto como próximo bloque (sin diseñar): ID-01, identidad corporativa configurable.

### Pendiente
- Cada push nuevo requiere autorización explícita y separada.
- Revisión editorial humana de las figuras del escenario extendido; política numérica por unidad; identidad corporativa configurable; fotografías en el informe; tablas e índices de varias páginas; impresión y accesibilidad verificadas: **[NO IMPLEMENTADO]** o **NOT TESTED**.
- Selección del motor PDF; compatibilidad multiplataforma (NOT TESTED); validación técnica independiente del validador.
- Deuda menor de FUNC-02: evidencia de mutaciones reproducible (H-8) y simplificación de lógica duplicada (H-10).
- Verificación autenticada de la visibilidad y de los permisos de escritura en GitHub.
- Verificación de licencias de terceros de los componentes experimentales (la licencia Community ya es MIT, LIC-01-R).
