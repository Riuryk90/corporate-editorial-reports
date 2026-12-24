# Resumen de requisitos (`--brief resumen.json`)

Sustituye a `--request` cuando quieres controlar el plan. Todas las claves son opcionales salvo `content_pages` y la organización (o entidad foco). Claves desconocidas: error.

```json
{
  "organization": "Nombre que emite",
  "focus_entity": "Entidad propia, como aparece en los datos",
  "content_pages": 10,
  "audience": "Comité comercial",
  "purpose": "Decidir prioridades del próximo año",
  "sector": "banca",
  "title": null,
  "synthetic": false,
  "confidentiality": "confidential",
  "cover": true, "back_cover": true, "executive_index": true,
  "avoid_imagery": ["oficina", "traje"],
  "photography": "premium",
  "questions": [
    {"text": "¿Ganamos terreno en ingresos?", "indicators": ["Ingresos operativos"], "layout": "ranking",
     "headline": "3.º de 6 en ingresos operativos", "concepts": ["competencia"], "photo": "IMG-16", "topic": "Ingresos"}
  ]
}
```

## Preguntas propias
- `text` y `indicators` obligatorios; los indicadores deben existir, escritos igual, con ambos períodos.
- Van primero y en el orden dado; el motor completa hasta `content_pages` con las suyas.
- `layout` (opcional): `ranking`, `dumbbell` (un indicador, varias entidades), `duo` (dos indicadores), `matrix` (tabla competitiva), `diverging` (qué cambió), `hero` (una cifra), `multiples`, `table`, `bridge` (composición verificada), `conclusions`, `method`. Una forma que no sirve para esos datos se rechaza con el motivo; omítela y el motor elige.
- `headline` y `answer` (opcionales): tu redacción. Deben limitarse a hechos calculables; cifras sin origen o causas hacen fallar la revisión.
- `photo`: identificador del catálogo. `concepts`: para que el motor elija.

La lista que devuelve `acceptance-report.json` en `unused_questions` son páginas que no cupieron en el número pedido: coméntalas.
