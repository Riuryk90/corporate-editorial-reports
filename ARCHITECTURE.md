# ARCHITECTURE

Community 1.0.0. El agente de IA entiende el pedido y redacta; un motor local (Python, solo biblioteca estándar, sin red) calcula, comprueba, dibuja, mide y verifica; una persona aprueba.

## Flujo

```
solicitud + datos → lectura (TXT, CSV, XLSX, DOCX, JSON, estados financieros)
  → validación de contrato, libro de evidencia y composición semántica
  → hoja de hechos (facts.json) → plan.json redactado por el agente
  → control del texto y afirmaciones calculadas → maquetación y gráficos → cabida medida en Edge
  → HTML / PDF + review.html → decisiones de la persona → verificación
```

## Estructura

| Carpeta | Contenido |
|---|---|
| `tools/` | Motor. Ver `tools/README.md` |
| `skill/` | Instrucciones de la Skill, referencias, ejemplos sintéticos e instalador |
| `packaging/` | Construcción y verificación del paquete distribuible |
| `tests/` | Pruebas |
| `schemas/`, `examples/` | Contrato `report-input` y ejemplos sintéticos |
| `docs/` | Documentación pública, galería y asistente de prompts |
| `canonical/`, `engines/`, `skills/` | Carpetas conceptuales sin implementación **[NO IMPLEMENTADO]** |
| `experiments/`, `assets-reference/` | Locales: excluidas de Git y de la distribución |

El paquete lleva solo lo declarado en la lista positiva de `packaging/build_package.py`, con `MANIFEST.sha256`.

## Principios aprobados

- Contenido y presentación separados.
- Community funciona sin servicios remotos obligatorios.
- Professional, si se desarrolla, partirá de una **versión identificada** del núcleo Community, en repositorio separado; el núcleo no depende de Professional.
- Integridad de paquetes con SHA-256.

## Pendiente

Selección de un motor PDF propio (hoy se imprime con Microsoft Edge; ver `DECISIONS.md`), compatibilidad multiplataforma y validación independiente. Las decisiones DA/REC/REV sin documento fuente siguen **[PENDIENTE DE EVIDENCIA]**.
