# ROADMAP

**Community 1.0.0** tiene el alcance funcional **congelado**. Nada de lo que sigue está disponible salvo que se indique, no hay fechas comprometidas y cada punto requiere autorización del propietario. Las versiones son un orden propuesto, no un compromiso. El historial de bloques anteriores está en [CHANGELOG.md](CHANGELOG.md) y en el historial de Git.

## v1.1 (propuesta)

- **Primero:** los aprendizajes de la aceptación (CER-11-01 a CER-11-10), con criterios y pruebas propuestas en [docs/BACKLOG-v1.1.md](docs/BACKLOG-v1.1.md). Ninguno está implementado (CER-11-11 se resolvió en 1.0.0).
- Mejoras estéticas menores y optimización de espacios vacíos (índice y resumen).
- Nuevas composiciones fotográficas y nuevos tipos de informe.
- Ampliaciones estadísticas.
- Volver a medir el control de afirmaciones con frases nuevas y decidir si la prosa libre necesita un contrato más estricto.
- Funciones nuevas que no eran imprescindibles para publicar.

## Community y Professional

| | Community | Professional |
|---|---|---|
| Situación | 1.0.0, este repositorio | **[NO IMPLEMENTADO]**, no existe |
| Precio y licencia | Gratuita, MIT | Comercial; licencia propietaria **[PENDIENTE]** |
| Repositorio | Este | Separado, aún no creado |
| Alcance | Capacidades fundamentales completas, sin dependencias remotas obligatorias | Sin definir: qué funciones tendrá es decisión pendiente del propietario |
| Relación | Núcleo | Partirá de una versión identificada de Community |

Ninguna limitación de Community se ha introducido para vender otra edición.

## Backlog

Prioridad: **P1** afecta la confianza básica; **P2** mejora importante; **P3** deseable.

| ID | Trabajo | Estado | Prioridad | Versión propuesta |
|---|---|---|---|---|
| BL-01 | Reauditoría independiente de la versión publicada | [PENDIENTE] | P1 | 1.0.x |
| BL-02 | Derechos: titularidad frente a terceros, material asistido por IA y tipografías incrustadas en los informes (licencia **MIT** ya ratificada) | [PENDIENTE] decisión del propietario | P1 | Antes de publicar |
| BL-03 | Validación del informe por una persona lectora ajena al desarrollo | [NO IMPLEMENTADO] | P1 | 1.0.x |
| BL-20 | Control de afirmaciones: es léxico y deja pasar paráfrasis, premisas dentro de recomendaciones y juicios sobre lo que los datos no miden | [EXPERIMENTAL] contenido con revisión humana obligatoria | P1 | 1.1 |
| BL-04 | Lista de revisión humana para criterios sin automatización (fotografías, claridad, jerarquía) | [PROPUESTO] | P2 | 1.1 |
| BL-05 | Accesibilidad de PDF y HTML (etiquetado, orden de lectura, textos alternativos) | [NO IMPLEMENTADO] | P2 | 1.x |
| BL-06 | Probar macOS, Linux y otros navegadores | [PENDIENTE DE EVIDENCIA] | P2 | 1.x |
| BL-07 | Excel complejo: fórmulas, celdas combinadas, varias tablas por hoja | [NO IMPLEMENTADO] | P2 | 1.x |
| BL-10 | Narrativa adaptada a la audiencia sin cambiar certeza ni reservas | [PROPUESTO] | P2 | 1.x |
| BL-12 | Informes en otros idiomas | [NO IMPLEMENTADO] | P2 | 1.x |
| BL-13 | Vertical y A3 (A4 y carta horizontales ya disponibles) | [NO IMPLEMENTADO] | P2 | 1.1 |
| BL-14 | Activación en Claude Code, claude.ai y otros anfitriones, probada y documentada | [PENDIENTE DE EVIDENCIA] | P1 | 1.0.x |
| BL-08 | Nuevos tipos de gráfico, cada uno con su control de fidelidad | [PROPUESTO] | P3 | 1.x |
| BL-09 | Analítica avanzada (modelos de series, regresión, comparaciones múltiples) | [NO IMPLEMENTADO] | P3 | 1.x |
| BL-11 | Inteligencia fotográfica avanzada | [PROPUESTO] | P3 | 1.x |
| BL-19 | Logotipo en páginas interiores | [NO IMPLEMENTADO] | P3 | 1.x |
| BL-16 | CER Review: revisión de informes como producto aparte | [NO IMPLEMENTADO] | P3 | Sin asignar |
| BL-17 | CER Professional (repositorio separado) | [NO IMPLEMENTADO] | P3 | Sin asignar |

`HANDOFF.md`, `PROJECT_STATUS.md` y `TASKS.md` son archivos de estado locales, excluidos del repositorio. Ver `AGENTS.md`.
