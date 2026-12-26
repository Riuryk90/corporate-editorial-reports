/* Capability catalogue of the Skill, as audited on 2026-12-24. Single source for the Prompt Builder and for
   docs/CAPABILITIES*.md. The object is strict JSON; it is wrapped in an assignment so that index.html also works when
   opened from disk (browsers do not let a page read local .json files).
   status: implemented | host (depends on the AI agent or machine) | unverified | unsupported */
window.CER_CAPABILITIES = {
  "catalogVersion": "1.0.0",
  "audited": "2026-12-26",
  "skill": "corporate-editorial-reports",
  "maturity": "1.0.0",
  "limits": { "minContentPages": 1, "maxContentPages": 16, "maxEntities": 10, "maxPeriods": 120, "maxFiles": 20,
              "maxFileKiB": 1024, "logoPngKiB": 512, "logoSvgKiB": 128, "maxLogoRatio": 10 },
  "defaults": { "style": "premium", "reportLanguage": "es", "orientation": "landscape", "pageSize": "a4" },
  "features": [
    { "id": "report-es", "group": "language", "status": "implemented", "en": "Report written in Spanish", "es": "Informe redactado en español", "evidence": "skill/references/LIMITATIONS.md" },
    { "id": "report-other-language", "group": "language", "status": "unsupported", "en": "Report in any other language", "es": "Informe en cualquier otro idioma", "evidence": "skill/references/LIMITATIONS.md" },
    { "id": "in-txt", "group": "input", "status": "implemented", "en": "TXT tables", "es": "Tablas TXT", "evidence": "tests/test_inputs.py" },
    { "id": "in-csv", "group": "input", "status": "implemented", "en": "CSV files", "es": "Archivos CSV", "evidence": "tests/test_inputs.py" },
    { "id": "in-xlsx", "group": "input", "status": "implemented", "en": "Simple XLSX (cell values only)", "es": "XLSX sencillos (solo valores de celda)", "evidence": "tests/test_inputs.py" },
    { "id": "in-docx", "group": "input", "status": "implemented", "en": "DOCX paragraphs and simple tables", "es": "Párrafos y tablas simples de DOCX", "evidence": "tests/test_inputs.py" },
    { "id": "in-json", "group": "input", "status": "implemented", "en": "JSON records", "es": "Registros JSON", "evidence": "tests/test_inputs.py" },
    { "id": "in-statements", "group": "input", "status": "implemented", "en": "Financial statements with account codes (TXT)", "es": "Estados financieros con códigos de cuenta (TXT)", "evidence": "skill/references/STATEMENTS.md" },
    { "id": "in-pdf", "group": "input", "status": "host", "en": "PDF, images or narrative text, transcribed by the agent and confirmed by you", "es": "PDF, imágenes o texto narrativo, transcritos por el agente y confirmados por usted", "evidence": "skill/references/DATA-FORMATS.md" },
    { "id": "in-complex-xlsx", "group": "input", "status": "unsupported", "en": "Complex workbooks: formulas, merged cells, several tables per sheet", "es": "Libros complejos: fórmulas, celdas combinadas, varias tablas por hoja", "evidence": "skill/references/DATA-FORMATS.md" },
    { "id": "page-a4-landscape", "group": "layout", "status": "implemented", "en": "A4 landscape, 1 to 16 content pages", "es": "A4 horizontal, de 1 a 16 páginas de contenido", "evidence": "tools/request_brief.py" },
    { "id": "page-letter-landscape", "group": "layout", "status": "implemented", "en": "Letter landscape, 1 to 16 content pages", "es": "Carta horizontal, de 1 a 16 páginas de contenido", "evidence": "tests/test_formats.py" },
    { "id": "page-portrait", "group": "layout", "status": "unsupported", "en": "Portrait (any size) or A3", "es": "Vertical (cualquier tamaño) o A3", "evidence": "tools/geometry.py" },
    { "id": "structure", "group": "layout", "status": "implemented", "en": "Optional cover, executive summary, contents and back cover", "es": "Portada, resumen ejecutivo, índice y contraportada opcionales", "evidence": "docs/GALLERY.md" },
    { "id": "styles", "group": "layout", "status": "implemented", "en": "Premium, Editorial and Classic chart styles", "es": "Estilos de gráficos Premium, Editorial y Classic", "evidence": "docs/GALLERY.md" },
    { "id": "charts", "group": "layout", "status": "implemented", "en": "15 chart types", "es": "15 tipos de gráfico", "evidence": "skill/references/PLAN.md" },
    { "id": "calc", "group": "analysis", "status": "implemented", "en": "Changes, ranks, gaps, shares, ratios and declared compositions", "es": "Cambios, posiciones, brechas, pesos, cocientes y composiciones declaradas", "evidence": "tests/test_claims.py" },
    { "id": "series", "group": "analysis", "status": "implemented", "en": "Series: growth, streaks, peaks, unusual changes, seasonality, projection, scenarios", "es": "Series: crecimiento, rachas, máximos, cambios inusuales, estacionalidad, proyección y escenarios", "evidence": "tests/test_series.py" },
    { "id": "inference", "group": "analysis", "status": "implemented", "en": "p-values and intervals only with your declaration of independence", "es": "Valores p e intervalos solo con su declaración de independencia", "evidence": "tests/test_stats_core.py" },
    { "id": "advanced-stats", "group": "analysis", "status": "unsupported", "en": "Multiple regression, time-series models, ANOVA, causal analysis", "es": "Regresión múltiple, modelos de series, ANOVA, análisis causal", "evidence": "skill/references/STATISTICS.md" },
    { "id": "narrative-rules", "group": "trust", "status": "implemented", "en": "Lexical checks of claims against the data (direction, ranking, comparisons, causes, hand-typed figures)", "es": "Controles léxicos de las afirmaciones contra los datos (dirección, puesto, comparaciones, causas, cifras a mano)", "evidence": "tests/test_assertions.py" },
    { "id": "truth-check", "group": "trust", "status": "unsupported", "en": "Verifying that sources or free prose are true", "es": "Verificar que las fuentes o la prosa libre sean ciertas", "evidence": "skill/references/LIMITATIONS.md" },
    { "id": "approval", "group": "trust", "status": "implemented", "en": "Three-level human approval bound to content", "es": "Aprobación humana en tres niveles ligada al contenido", "evidence": "tests/test_approval.py" },
    { "id": "signature", "group": "trust", "status": "unsupported", "en": "Signing or authenticating decisions", "es": "Firmar o autenticar decisiones", "evidence": "skill/references/LIMITATIONS.md" },
    { "id": "images", "group": "imagery", "status": "implemented", "en": "Selection from your own image catalogue", "es": "Selección desde su propio catálogo de imágenes", "evidence": "tests/test_photo_intelligence.py" },
    { "id": "image-search", "group": "imagery", "status": "host", "en": "Finding or generating images (only if your agent can and you confirm rights)", "es": "Buscar o generar imágenes (solo si su agente puede y usted confirma los derechos)", "evidence": "skill/references/PHOTOS-IDENTITY.md" },
    { "id": "identity", "group": "identity", "status": "implemented", "en": "Name, three colours, PNG or restricted SVG logo on cover and back cover", "es": "Nombre, tres colores y logotipo PNG o SVG restringido en portada y contraportada", "evidence": "tests/test_identity.py" },
    { "id": "logo-every-page", "group": "identity", "status": "unsupported", "en": "Logo on every page", "es": "Logotipo en todas las páginas", "evidence": "tools/premium.py" },
    { "id": "pdf", "group": "output", "status": "host", "en": "PDF output and fit measurement (needs Microsoft Edge)", "es": "PDF y medición de cabida (requiere Microsoft Edge)", "evidence": "skill/references/COMPATIBILITY.md" },
    { "id": "claude-activation", "group": "output", "status": "unverified", "en": "Automatic activation by Claude Code or other hosts", "es": "Activación automática en Claude Code u otros anfitriones", "evidence": "skill/references/COMPATIBILITY.md" },
    { "id": "other-os", "group": "output", "status": "unverified", "en": "macOS and Linux", "es": "macOS y Linux", "evidence": "skill/references/COMPATIBILITY.md" },
    { "id": "accessibility", "group": "output", "status": "unverified", "en": "Accessibility of the HTML and PDF reports", "es": "Accesibilidad de los informes HTML y PDF", "evidence": "skill/references/LIMITATIONS.md" }
  ]
};
