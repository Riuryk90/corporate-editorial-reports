# Matriz de adopción de la investigación

CER-FINAL-VALIDATION · 2026-12-23 · **[EXPERIMENTAL]**

La investigación previa (CER-RESEARCH-01, local) revisó 41 candidatos. **No se instaló ni se copió ninguna Skill, código o instrucción externa.** Lo que figura como implementación es propio, escrito sobre la biblioteca estándar.

- **Versión consultada.** Los repositorios se leyeron en su rama principal visible, **sin fijar una revisión**; son fuentes cambiantes. S02, S03 y S01 se releyeron el 2026-12-23; el resto se apoya en la lectura registrada por CER-RESEARCH-01.
- **Licencias.** K: Apache 2.0 · F, G, S, V, T, D, C, H, R, E, P: MIT (R, E y P solo declarada) · A: Apache 2.0 · B: MIT con Commons Clause · O: propietaria · NV: no verificada. Como no se reutiliza texto ni código, ninguna obligación de atribución recae hoy sobre el paquete; la mención de fuentes es informativa. Ninguna fuente certifica, aprueba ni respalda este producto.
- **Estados:** adoptado (principio aplicado tal cual) · adaptado (rehecho para este producto) · equivalente (ya existía) · descartado · investigación futura.

## 1. Analítica y estadística

| Fuente | Capacidad | Ya existía | Brecha cerrada | Implementación propia · pruebas | Lic. | Estado |
|---|---|---|---|---|---|---|
| [NIST/SEMATECH e-Handbook, EDA](https://www.itl.nist.gov/div898/handbook/eda/section1/eda11.htm) | Explorar antes de modelar | Perfil de compatibilidad | Recorrido completo de la serie, no solo dos puntos | `series.py`, `findings.py` · `test_series.py` | guía pública | adoptado |
| [NIST, atípicos](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm) (T02) | Z modificado (umbral 3,5), IQR, límite de z, enmascaramiento, GESD; no borrar datos | IQR entre entidades | MAD, z, z modificado y GESD | `stats_core.py` · `test_stats_core.py` (datos de Rosner publicados por NIST) | guía pública | adaptado |
| [NIST, muestras de referencia](https://www.itl.nist.gov/div898/handbook/) | Valores certificados | No | Validación numérica independiente | `test_stats_core.py` (NumAcc2–4, Norris) | datos públicos | adoptado |
| [statistical-analysis](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/statistical-analysis/SKILL.md) (S02) | Media frente a mediana, medidas robustas, interanual, medias móviles, inferencia, multiplicidad | Cambios y posiciones | Series, inferencia y proyección | `stats_core.py`, `series.py`, `claims_stats.py` · `test_stats_core.py`, `test_series.py` | K | adaptado. Sus umbrales orientativos **no** se toman como universales |
| [validate-data](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/validate-data/SKILL.md) (S03) | Denominadores, promedio de promedios, períodos parciales | Cuadre de totales, universos | Rechazo de media de porcentajes; hueco de períodos visible | `claims_stats.py`, `txt_intake.py` · `test_series.py` | K | adoptado |
| [explore-data](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/explore-data/SKILL.md) (S01) | Grano, cobertura, faltantes, valores de relleno | Lectura de entrada con avisos | Cobertura temporal y huecos | `txt_intake.py`, `series.chronology` · `test_series.py` | K | adaptado. Sin correlación masiva: la multiplicidad se corrige (Holm) |
| [variance-analysis](https://github.com/anthropics/knowledge-work-plugins/blob/main/finance/skills/variance-analysis/SKILL.md) (S04) | Volumen, precio y mezcla | Puente aditivo | Volumen × precio con identidad comprobada y método declarado | `claims_stats._decompose`, `stats_core.price_volume` · `test_stats_core.py`, `test_series.py` | K | adaptado |
| [build-evidence-map](https://github.com/github/awesome-copilot/blob/main/skills/build-evidence-map/SKILL.md) (S07) | Respaldo, objeción, matiz, ausencia | `evidence_map.py` | Condiciones de cada método en el mapa | `evidence_map.py` · `test_intelligence.py` | G | equivalente, ampliado |
| [analyzing-financial-statements](https://github.com/anthropics/claude-cookbooks/blob/main/skills/custom_skills/analyzing-financial-statements/SKILL.md) (S06) | Catálogo de razones con lectura automática | Razones pedidas y verificables | — | — | F | descartado: una lectura automática de razones fabrica señales plausibles |
| [data-analytics](https://github.com/openai/plugins/blob/main/plugins/data-analytics/skills/index/SKILL.md) (S08) | Separar definición, diagnóstico y decisión | Control de dos canales | — | — | O | equivalente; no se traslada texto |
| [analytics-engineer](https://github.com/borghei/Claude-Skills/blob/main/data-analytics/analytics-engineer/SKILL.md) (S09) | Capa semántica y pruebas de claves | Contrato de entrada | — | — | B | descartado (licencia restrictiva e infraestructura excesiva) |
| [Characterizing Automated Data Insights](https://arxiv.org/abs/2008.13060) (T01) | Tipología de hallazgos | `findings.py` | Familias de serie (tendencia, racha, cambio inusual, estacionalidad) | `findings.py` · `test_intelligence.py` | artículo | adaptado |
| [Government Analysis Function](https://analysisfunction.civilservice.gov.uk/policy-store/communicating-quality-uncertainty-and-change/) (T03) | Cautela junto a la cifra | Avisos en mapa y hoja | Límites de cada método en `review.html` | `review.py` | guía pública | adoptado |

## 2. Narrativa y diseño editorial

| Fuente | Capacidad | Ya existía | Brecha cerrada | Implementación propia · pruebas | Lic. | Estado |
|---|---|---|---|---|---|---|
| [data-visualization](https://github.com/anthropics/knowledge-work-plugins/blob/main/data/skills/data-visualization/SKILL.md) (S05) | Elegir gráfico por relación | Catálogo de exhibiciones | Líneas temporales, proyección, escenarios y mini series | `charts_series.py`, `chart_check.py` · `test_series.py` | K | adaptado, sin otro renderizador |
| [data-story](https://github.com/SkillMedev/skills/blob/main/skills/data-story/SKILL.md) (S10) | Titular anclado en una comparación | Titulares con `basis` | — | `narrative.py` | S | equivalente |
| [executive-summary](https://github.com/SkillMedev/skills/blob/main/skills/executive-summary/SKILL.md) (S11) | Separar petición, riesgo y hechos | Resumen independiente del índice | — | — | S | equivalente; nunca se inventa plazo ni responsable |
| [pyramid-principle-memo](https://github.com/ai-champions-hub/skills/blob/main/skills/pyramid-principle-memo/SKILL.md) (S12) | Respuesta primero | Pregunta → titular → evidencia | — | — | NV | equivalente; sin reutilización (licencia no verificada) |
| [brand-voice-pass](https://github.com/microsoft/cat-agent-skills/blob/main/submissions/brand-voice-pass/SKILL.md) (S13) | Editar por audiencia sin alterar hechos | `style.py` (conservación) | — | `style.py` · `test_intelligence.py` | V | equivalente |
| [editorial-tech](https://github.com/MengTo/Skills/blob/main/agent-skills/web-design/editorial-tech/SKILL.md) (S14) | Jerarquía editorial | Estilo premium | — | — | T | descartado: pensado para web con movimiento |
| [ONS, puntos principales](https://service-manual.ons.gov.uk/content/writing-for-users/writing-main-points-and-analysis) (T04) | Una cifra ancla por punto | Cifras protagonistas | — | `narrative.py` | guía pública | equivalente |
| [Cuatro niveles de descripción](https://arxiv.org/abs/2110.04406) (T05) | Separar lectura, estadística, patrón y contexto | Clases de afirmación | Clase «proyección condicionada» | `evidence_map.py` | artículo | adaptado |
| [LVLMs y gráficos](https://arxiv.org/abs/2312.10160) (T06) | Verificar el texto contra la tabla | Afirmaciones calculadas | La geometría de las series se audita contra la cifra escrita | `chart_check.py` · `test_series.py` | artículo | adaptado |
| [W3C G18](https://www.w3.org/WAI/WCAG22/Techniques/general/G18) (T12) | Contraste local | Contraste de paleta | (cerrada en la iteración anterior) contraste sobre foto | `photo_contrast.py` · `test_photo_intelligence.py` | guía pública | adaptado. No es una evaluación WCAG |
| [Canvas getImageData](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/getImageData) (T13) | Leer píxeles en navegador | Captura con Edge | — | — | documentación | descartado: la captura existente basta |

## 3. Fotografía

| Fuente | Capacidad | Ya existía | Implementación propia · pruebas | Lic. | Estado |
|---|---|---|---|---|---|
| [visual-asset-curation](https://github.com/SkillMedev/skills/blob/main/skills/visual-asset-curation/SKILL.md) (S15) | Curar la secuencia | Dirección artística | `art_direction.py` · `test_art_direction.py` | S | equivalente |
| [art-director](https://github.com/stefanoferrao/art-director-skill/blob/main/art-director/SKILL.md) (S16) | Intención antes que encuadre | `function`, `subjects`, `concepts` | `art_direction.py` | D | equivalente |
| [photo-composition-critic](https://github.com/curiositech/some_claude_skills/blob/main/.claude/skills/photo-composition-critic/SKILL.md) (S17) | Comparar recortes | Recorte por hueco | `art_direction.py` · `test_photo_intelligence.py` | C | equivalente; la estética la juzga una persona |
| [photo-dedup](https://github.com/tivojn/photo-dedup/blob/main/SKILL.md) (S18) | Tomas casi iguales | Huella perceptual (dHash) | `art_direction.py` · `test_art_direction.py` | R | equivalente |
| [vlm-image-helper](https://github.com/ClawSkill/vlm-image-helper/blob/main/SKILL.md) (S19) | Ampliar una zona dudosa | Lectura de imagen del host | — | H | equivalente |
| [image_eye_checker](https://github.com/CarGuo/image_eye_checker/blob/main/skills/image_eye_checker_skill/SKILL.md) (S20) | Ojos y pose | — | — | E | investigación futura (exige modelos y tratamiento facial) |
| [photo-cull-retouch](https://github.com/dudachun/photo-cull-retouch/blob/main/SKILL.md) (S21) | Selección y retoque externo | — | — | NV | descartado |
| [adobe-batch-edit-photos](https://github.com/adobe/skills/blob/main/plugins/creative-cloud/adobe-for-creativity/skills/adobe-batch-edit-photos/SKILL.md) (S22) | Lotes en servicio externo | — | — | A | descartado (subida externa) |
| [photo-cull](https://github.com/dennisfriedrichsen/claude-skills) (S23) | Criba con API | — | — | P | descartado (costo por consulta) |
| [IBM Design Language](https://www.ibm.com/design/language/photography/tips-and-techniques/) (T07) | Escenas específicas, no genéricas | Regla anticliché | `art_direction.py` | guía pública | adoptado |
| [IPTC 2023.2](https://iptc.org/std/photometadata/specification/IPTC-PhotoMetadata-2023.2.html) (T08) | Lugar de la toma y lugar representado | Coherencia geográfica | `art_direction.py` · `test_photo_intelligence.py` | CC BY 4.0 (documento) | adaptado |
| [MetaCLUE](https://arxiv.org/abs/2212.09898) (T09) | Explicar la metáfora | `why` obligatorio | `art_direction.py` · `test_photo_intelligence.py` | artículo | adaptado |
| [Cultural Bias Matters](https://arxiv.org/abs/2506.06987) (T10) | Lectura cultural adversa | — | revisión humana | artículo | investigación futura |
| [Grid Anchor Cropping](https://arxiv.org/abs/1904.04441) (T11) | Varios recortes candidatos | Reencuadre | `art_direction.py` · `test_photo_intelligence.py` | artículo | adaptado |
| [KonIQ-10k](https://arxiv.org/abs/1910.06180) (T14) | Calidad percibida | Métricas simples | — | artículo | investigación futura |
| [scikit-image estimate_sigma](https://scikit-image.org/docs/stable/auto_examples/filters/plot_denoise_wavelet.html) (T15) | Estimar ruido | — | — | BSD | investigación futura (dependencia nueva) |
| [MediaPipe Face Detector](https://ai.google.dev/edge/mediapipe/solutions/vision/face_detector) (T16) | Cajas de rostros | — | — | código Apache, pesos NV | investigación futura (modelo) |
| [AAL-Plus IQA](https://huggingface.co/LoliRimuru/AAL-Plus_Image_Quality_Assessment) (T17) | Defectos de compresión | Aviso de compresión | `art_direction.py` | declarada, sin verificar | descartado (modelo) |
| [Tool-IQA-8B](https://huggingface.co/guanq/Tool-IQA-8B) (T18) | Calidad multimodal | — | — | NV | descartado (pesos grandes) |

## Resultado y límites

- Lo adoptado en esta fase se concentra en la **estadística y las series**: era la brecha real del producto. Fotografía y narrativa ya tenían equivalentes de iteraciones anteriores; no se añadió código solo por aparecer en la investigación.
- Las pruebas citadas comprueban el comportamiento propio; **no** demuestran equivalencia con las fuentes ni su eficacia.
- Sin validación estadística por un tercero: ver la matriz de publicación del checkpoint.
