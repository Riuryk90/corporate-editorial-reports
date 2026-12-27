# Fotografías e identidad

## Catálogo
`cer.py catalog CARPETA --out catalogo.json` mide cada imagen y propone etiquetas **por el nombre del archivo** (sin revisar). Después, mira cada una y completa:
`concepts` (p. ej. disciplina, camino, vision, resiliencia, montana, precision, riesgo, equilibrio, expansion, crecimiento, transformacion, competencia, solidez, estabilidad), `tags` (`menores`, `oficina`, `traje`, `generica`), `focal` [x, y] de 0 a 1, `license`, `distribution`, `reviewed`.

- Los `concepts` del catálogo se comparan con los de la página (`photo.concepts`): sin coincidencia, una foto opcional se descarta.
- Las imágenes con `menores` no se eligen automáticamente nunca.
- `avoid_imagery` excluye las etiquetadas como oficina, traje o genéricas.
- `license` se escribe como la declare la persona; no la des por verificada. Sin `distribution: true`, el informe es de uso privado.
- Sin una imagen pertinente y con resolución suficiente, la página va sin fotografía. No uses una irrelevante.
- Los derivados incrustados se recortan al punto focal y no llevan metadatos. Sin Pillow instalado no se reducen (HTML más pesado).

## Dirección artística (`art_direction` en el plan)
Anota por imagen: `subjects` (lo que se ve), `concepts` (ideas), `functions` (`identidad`, `humana`, `operacion`, `estrategica`), `authenticity` (`documental`, `editorial`, `escenificada`), `cliches` (`apreton_manos`, `reunion_escenificada`, `pose_camara`, `celebracion_exagerada`, `senalar_graficos`, `persona_computador`, `intercambiable`), `subject_box` [x0, y0, x1, y1] con lo que el recorte no puede perder, `people` (`ninguna`, `principal`, `secundaria`) y `tags` (`menores` si hay duda sobre la edad). Después `python engine/tools/art_direction.py measure catalogo.json --out catalogo-medido.json`.

En el plan:
```json
"art_direction": {"sector": "…", "audience": "…", "objective": "…", "subjects": ["ciudad"], "output": "pantalla",
  "cover": {"function": "identidad", "concepts": ["vision"]}, "back": {"function": "estrategica", "concepts": ["horizonte"]}}
```
y en cada página `"photo": {"placement": "side-right", "why": "…", "function": "operacion", "subjects": ["cajeros"], "concepts": [], "optional": true}` (sin `id`).

Antes de aceptar una foto, di a qué clase pertenece su vínculo con la conclusión de la página:

1. **Documental**: muestra aquello de lo que se habla.
2. **Contextual o sectorial**: muestra el lugar o el oficio donde ocurre.
3. **Conceptual o metafórica**: una idea común (un camino hacia el horizonte para una visión; una red vial para la cobertura). No tiene que representar el indicador, y ningún par imagen-idea vale en automático: tiene que leerse en *esta* página.
4. **Decorativa justificada**: portada, índice, cierre o un respiro, sin fingir que ilustra.
5. **Sin relación suficiente**: no la uses. Cambia por una claramente mejor; si no la hay, deja la página sin foto y comprueba con `quality_diff.py` que la composición no empeora.

- `art_direction` admite solo `sector`, `audience`, `objective`, `subjects`, `output`, `cover` y `back`. La foto del índice se fija con `index.photo` y la del resumen con `summary.photo`.
- `subjects` = relación directa; `art_direction.subjects` = mundo del informe (en páginas interiores solo cuenta si además comparte una idea); `concepts` = metáfora. No inventes relaciones para que entre una foto.
- Se descarta: menores, menos de 150 ppp, sujeto cortado, repetida o casi duplicada, cliché sin relación directa.
- `output: "impresion"` incrusta hasta 300 ppp sin ampliar nunca (lo que dé el original tras el recorte). El archivo pesa más.
- El resultado distingue en `photo_resolution`: píxeles del original, ppp tras recortar al hueco y ppp realmente incrustados; con `--pdf`, `PDF-PHOTO-RESOLUTION` comprueba página por página que el PDF conserva los mismos bytes de imagen y sus ppp al tamaño dibujado; si el navegador la recodifica (por ejemplo, un PNG), queda `NOT_TESTED`. Comunica los incrustados, no los del original.
- `photo_coverage` dice si se cumplió la cantidad de fotografías pedida, por qué no en cada página y qué pasó con cada imagen del catálogo (`PHOTO-COVERAGE` en WARN si no se cumple). Díselo a la persona; no rellenes páginas para cumplirlo.
- Revisa `photo-selection.json` y **mira cada página**: la coincidencia de etiquetas no prueba que la foto sirva.
- Si hay búsqueda o generación de imágenes en tu entorno, **no la uses** salvo que la persona lo pida y confirme los derechos.

Campos opcionales: `keep` [[x0, y0, x1, y1], …] (rostros, manos, herramientas, acción: el recorte no puede cortarlos); `metaphor` {"property", "alternative_reading", "keep"} (una metáfora explicada gana a una sin explicar); `place_shown` (lugar reconocible) junto con `art_direction.territory`: una foto de otro lugar no puede usarse como identidad u operación propia. No deduzcas identidad ni lugar solo por la apariencia. `engine/tools/photo_contrast.py` mide el contraste del texto sobre la foto (también bajo paneles translúcidos): PASS o FAIL solo con textos medidos, N_A si no hay texto sobre imagen o degradado y NOT_TESTED sin navegador, sin Pillow o si queda alguno sin medir. El contraste sobre fondo liso es un cálculo sobre los colores declarados; ninguno sustituye la revisión visual.

## Preferencia fotográfica
| Preferencia | Se pide con | Qué hace |
|---|---|---|
| `institucional` | «institucional» | fotografía en portada, índice y contraportada; el resto solo si pesa |
| `premium` | «editorial premium», «en la mayoría de las páginas» | intenta banda o lateral en cada página que la admita |
| `visual` | «editorial visual», «en todas las páginas» | además, la admite junto a las decisiones |

`--photography` manda sobre la solicitud. Ninguna es una cuota: sin imagen pertinente, o si la foto aplasta un gráfico o una tabla, la página va sin ella. Declara una foto por página candidata (`optional: true`) y deja que el motor mida.

## Identidad corporativa (`--identity perfil.json`)
```json
{"identity_version": "0.1", "organization": {"name": "Nombre"}, "logo": {"path": "logo.png", "alt": "Nombre"},
 "colors": {"primary": "#0d3352", "secondary": "#3f6b8a", "accent": "#b4752b"}, "brand": {"treatment": "restrained"}}
```
Usa solo logotipo y colores que la persona entregue. Sin perfil, la portada lleva el nombre como marca tipográfica. `organization.name` es quien emite el informe (salvo que se indique otra con `--organization`), aunque la entidad foco sea una parte suya (una sede, un centro).
