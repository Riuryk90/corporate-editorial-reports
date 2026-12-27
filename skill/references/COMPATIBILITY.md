# Matriz de compatibilidad

Solo se declara lo probado. `NOT TESTED` no significa que funcione.

| Elemento | Estado |
|---|---|
| Python 3.12.3 (con Pillow) | PASS: suite completa, 1562 casos, 2 omitidas por enlaces simbólicos |
| Python 3.14.3 (sin Pillow) | PASS: suite completa, 1562 casos, 18 omitidas (por Pillow y por enlaces) |
| Corrección CER-11-11 (posterior a las dos suites) | PASS: solo las pruebas afectadas |
| Otras versiones de Python | NOT TESTED |
| Windows 11 | PASS |
| macOS, Linux | NOT TESTED |
| Microsoft Edge 159 (PDF y medición) | PASS en este equipo; en otro entorno puede no responder: comprobar con `cer.py diagnose` |
| Rutas con `#`, `%`, espacios o tildes | PASS (impresión PDF; suite completa desde una ruta con `#`) |
| Otros navegadores Chromium | NOT TESTED |
| Sin navegador (solo HTML) | parcial: sin PDF ni medición de cabida |
| Claude Code: activación automática de la Skill | NOT TESTED |
| claude.ai: subida y ejecución | PASS, una sola ejecución (2026-12-27): Linux, Python 3.13.18, Chromium 159 en `REPORT_EDGE`; informe de 9 páginas sin fotografías, HTML y PDF, sin aprobar. Como plugin subido: otra ejecución ese día, declarada por el propietario |
| Codex u otros hosts de Skills | NOT TESTED |
| Lectores de PDF: Edge y el rasterizador de Windows | revisados; el velo de la portada con foto difiere |
| Otros lectores de PDF | NOT TESTED |
| Accesibilidad (WCAG, PDF/UA) | NOT TESTED |
| Pillow (opcional) | reduce y recorta fotos si está instalado |
