# Matriz de capacidades: documentado frente a real

[English](CAPABILITIES.md) · **Español** · [Volver al README](../README.es.md)

Lo que dicen la documentación y el asistente, junto a lo comprobado en el código el 2026-12-26. La columna de evidencia apunta a la prueba o referencia que sostiene el estado; una prueba demuestra el comportamiento en los casos sintéticos que contiene, no en sus datos. Versión: **Community 1.0.0**, sin validación independiente.

## Estados

- **Implementado**: presente en el motor y ejercitado por pruebas automáticas o ejemplos generados.
- **Depende del anfitrión**: requiere algo fuera del motor (el agente de IA, Microsoft Edge, tipografías).
- **Sin verificar**: puede funcionar; aquí no se ha comprobado.
- **No admitido**: no está disponible. Se lista para que no se dé por supuesto.

## Límites en números

De 1 a 16 páginas de contenido; hasta 10 organizaciones o unidades y 120 períodos; hasta 20 archivos de datos de 1024 KiB; logotipo PNG de hasta 512 KiB o SVG de hasta 128 KiB, proporción máxima 10:1.

## Idioma

| Capacidad | Estado real | Evidencia | Asistente |
|---|---|---|---|
| Informe redactado en español | Implementado | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | Se ofrece |
| Informe en cualquier otro idioma | No admitido | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | Se muestra como no admitido |

## Datos de entrada

| Capacidad | Estado real | Evidencia | Asistente |
|---|---|---|---|
| Tablas TXT | Implementado | [`tests/test_inputs.py`](../tests/test_inputs.py) | Se ofrece |
| Archivos CSV | Implementado | [`tests/test_inputs.py`](../tests/test_inputs.py) | Se ofrece |
| XLSX sencillos (solo valores de celda) | Implementado | [`tests/test_inputs.py`](../tests/test_inputs.py) | Se ofrece |
| Párrafos y tablas simples de DOCX | Implementado | [`tests/test_inputs.py`](../tests/test_inputs.py) | Se ofrece |
| Registros JSON | Implementado | [`tests/test_inputs.py`](../tests/test_inputs.py) | Se ofrece |
| Estados financieros con códigos de cuenta (TXT) | Implementado | [`skill/references/STATEMENTS.md`](../skill/references/STATEMENTS.md) | Se ofrece |
| PDF, imágenes o texto narrativo, transcritos por el agente y confirmados por usted | Depende del anfitrión | [`skill/references/DATA-FORMATS.md`](../skill/references/DATA-FORMATS.md) | Se ofrece con aviso |
| Libros complejos: fórmulas, celdas combinadas, varias tablas por hoja | No admitido | [`skill/references/DATA-FORMATS.md`](../skill/references/DATA-FORMATS.md) | No se pregunta |

## Maquetación y diseño

| Capacidad | Estado real | Evidencia | Asistente |
|---|---|---|---|
| A4 horizontal, de 1 a 16 páginas de contenido | Implementado | [`tools/request_brief.py`](../tools/request_brief.py) | Se ofrece |
| Carta horizontal, de 1 a 16 páginas de contenido | Implementado | [`tests/test_formats.py`](../tests/test_formats.py) | Se ofrece |
| Vertical (cualquier tamaño) o A3 | No admitido | [`tools/geometry.py`](../tools/geometry.py) | Se muestra como no admitido |
| Portada, resumen ejecutivo, índice y contraportada opcionales | Implementado | [`docs/GALLERY.md`](GALLERY.md) | Se ofrece |
| Estilos de gráficos Premium, Editorial y Classic | Implementado | [`docs/GALLERY.md`](GALLERY.md) | Se ofrece |
| 15 tipos de gráfico | Implementado | [`skill/references/PLAN.md`](../skill/references/PLAN.md) | No se pregunta |

## Análisis

| Capacidad | Estado real | Evidencia | Asistente |
|---|---|---|---|
| Cambios, posiciones, brechas, pesos, cocientes y composiciones declaradas | Implementado | [`tests/test_claims.py`](../tests/test_claims.py) | Se ofrece |
| Series: crecimiento, rachas, máximos, cambios inusuales, estacionalidad, proyección y escenarios | Implementado | [`tests/test_series.py`](../tests/test_series.py) | Se ofrece con aviso |
| Valores p e intervalos solo con su declaración de independencia | Implementado | [`tests/test_stats_core.py`](../tests/test_stats_core.py) | Se ofrece |
| Regresión múltiple, modelos de series, ANOVA, análisis causal | No admitido | [`skill/references/STATISTICS.md`](../skill/references/STATISTICS.md) | No se pregunta |

## Integridad y revisión

| Capacidad | Estado real | Evidencia | Asistente |
|---|---|---|---|
| Controles léxicos de las afirmaciones contra los datos (dirección, puesto, comparaciones, causas, cifras a mano) | Implementado | [`tests/test_assertions.py`](../tests/test_assertions.py) | No se pregunta |
| Verificar que las fuentes o la prosa libre sean ciertas | No admitido | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | No se pregunta |
| Aprobación humana en tres niveles ligada al contenido | Implementado | [`tests/test_approval.py`](../tests/test_approval.py) | Se ofrece |
| Firmar o autenticar decisiones | No admitido | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | No se pregunta |

## Imágenes

| Capacidad | Estado real | Evidencia | Asistente |
|---|---|---|---|
| Selección desde su propio catálogo de imágenes | Implementado | [`tests/test_photo_intelligence.py`](../tests/test_photo_intelligence.py) | Se ofrece |
| Buscar o generar imágenes (solo si su agente puede y usted confirma los derechos) | Depende del anfitrión | [`skill/references/PHOTOS-IDENTITY.md`](../skill/references/PHOTOS-IDENTITY.md) | Se ofrece con aviso |

## Identidad corporativa

| Capacidad | Estado real | Evidencia | Asistente |
|---|---|---|---|
| Nombre, tres colores y logotipo PNG o SVG restringido en portada y contraportada | Implementado | [`tests/test_identity.py`](../tests/test_identity.py) | Se ofrece |
| Logotipo en todas las páginas | No admitido | [`tools/premium.py`](../tools/premium.py) | Se ofrece con aviso |

## Salidas y plataformas

| Capacidad | Estado real | Evidencia | Asistente |
|---|---|---|---|
| PDF y medición de cabida (requiere Microsoft Edge) | Depende del anfitrión | [`skill/references/COMPATIBILITY.md`](../skill/references/COMPATIBILITY.md) | Se ofrece |
| Activación automática en Claude Code u otros anfitriones | Sin verificar | [`skill/references/COMPATIBILITY.md`](../skill/references/COMPATIBILITY.md) | No se pregunta |
| macOS y Linux | Sin verificar | [`skill/references/COMPATIBILITY.md`](../skill/references/COMPATIBILITY.md) | No se pregunta |
| Accesibilidad de los informes HTML y PDF | Sin verificar | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | No se pregunta |
