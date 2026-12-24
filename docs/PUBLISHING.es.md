# Publicar el asistente y la página del proyecto

[English](PUBLISHING.md) · **Español** · [Volver al README](../README.es.md)

**No se ha publicado nada y GitHub Pages no está activado.** Estas son instrucciones para un paso posterior que solo puede decidir el propietario.

## Antes de publicar cualquier cosa

1. **Licencia.** Todavía no hay (la decisión LIC-01 sigue abierta). Publicar sin ella no permite que otros reutilicen el trabajo.
2. **Visibilidad.** Un sitio de GitHub Pages es público en internet aunque el repositorio sea privado, y publicar desde un repositorio privado exige un plan de pago de GitHub. Compruebe las condiciones vigentes en la documentación de GitHub.
3. **Revisión del contenido.** Todo archivo versionado debe poder publicarse: sin datos reales, imágenes privadas, credenciales, rutas de usuario ni nombres privados.
4. **Imágenes.** Solo las de la galería, generadas con datos sintéticos e ilustraciones dibujadas por un guion. Nunca la colección privada de fotografías.
5. **Controles.** Ejecute `python -I -B -X utf8 docs/checks/check_docs.py` y corrija cada FAIL.

## Opción A (recomendada): publicar solo el asistente con GitHub Actions

Solo se sube `docs/wizard`, de modo que el resto de la documentación no se convierte en sitio web. En el repositorio, elija **Settings → Pages → Source → GitHub Actions** y añada `.github/workflows/pages.yml`:

```yaml
name: pages
on:
  workflow_dispatch:
permissions:
  contents: read
  pages: write
  id-token: write
concurrency:
  group: pages
  cancel-in-progress: false
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v3
        with:
          path: docs/wizard
      - id: deployment
        uses: actions/deploy-pages@v4
```

Solo se ejecuta cuando se lanza a mano. Este flujo **no se ha probado**; compruebe las versiones principales vigentes de las acciones antes de usarlo.

## Opción B: publicar la carpeta `docs` desde una rama

**Settings → Pages → Deploy from a branch → `main` / `docs`.** Es más simple, pero todos los archivos de `docs/` quedan accesibles como páginas web. El asistente estaría en `/wizard/`.

## Después de publicar

- Abra el sitio y confirme que aparecen los pasos, que se genera un prompt y que el panel de red del navegador muestra solo archivos del propio sitio.
- Añada la dirección al README y al campo **About** del repositorio.
- Para retirarlo, despublique en **Settings → Pages**. Pueden quedar copias en cachés y buscadores.

El asistente no necesita servidor: basta abrir `docs/wizard/index.html` desde una copia descargada del repositorio.

## Metadatos de descubrimiento

Los textos propuestos para GitHub van en inglés, el idioma principal del repositorio; están en [PUBLISHING.md](PUBLISHING.md#discovery-metadata). En español:

**Descripción breve:**

> Skill para agentes, experimental, que convierte sus datos en un informe editorial en español: cifras recalculadas, afirmaciones comprobadas y nada aprobado sin usted.

**Descripción extensa:**

> Corporate Editorial Reports es una Skill para agentes de IA que construye informes HTML y PDF de varias páginas a partir de datos TXT, CSV, XLSX, DOCX y JSON. Un motor determinista calcula cada cifra y comprueba lo comprobable; su agente redacta el relato; usted revisa y aprueba. Incluye tres estilos de gráficos, identidad corporativa, selección de imágenes desde su propia biblioteca y un asistente de prompts que funciona solo en el navegador. Los informes se redactan en español. Experimental: sin validación independiente y todavía sin licencia.

La imagen social es [brand/social-preview.png](brand/social-preview.png) (1280×640). No se ha comprobado ningún directorio ni mercado de Skills: cada uno tiene sus propias reglas de nombres, iconos y búsqueda.
