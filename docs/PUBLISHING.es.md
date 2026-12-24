# Publicar la Skill, el asistente y la página del proyecto

[English](PUBLISHING.md) · **Español** · [Volver al README](../README.es.md)

**No se ha publicado nada y GitHub Pages no está activado.** Estas son instrucciones para un paso posterior que solo puede decidir el propietario.

## Cuatro vías para distribuir la Skill

Situación al 2026-12-24. Cada vía tiene sus reglas; superar una no dice nada de las demás, y las Skills no se sincronizan entre ellas.

| Vía | Qué se hace | Qué está probado y qué no |
|---|---|---|
| **1. Instalación privada** | Construir y comprobar el ZIP, cotejar su SHA-256 con una huella enviada por un canal aparte, descomprimir y ejecutar `python -I -B -X utf8 install.py <carpeta vacía>`. Claude Code carga Skills desde `~/.claude/skills/<nombre>/` o `.claude/skills/<nombre>/` | Instalación probada en Windows 11. Activación automática por el agente: sin probar |
| **2. Subida personalizada a claude.ai** | Activar la ejecución de código y subir el ZIP en Personalizar > Skills > Añadir > Subir Skill | La estructura del ZIP cumple los requisitos publicados; ejecutarlo allí está **sin probar**. Microsoft Edge no figura en ese entorno: es de esperar que no haya PDF ni comprobación de cabida y visibilidad, y que un informe con gráficos no se pueda aprobar allí (inferencia, sin probar). El entorno de la API documenta Python 3.11 y el motor exige 3.12 |
| **3. Repositorio público en GitHub** | Revisar el historial y cada archivo versionado, hacer commit y push y cambiar la visibilidad; publicar la huella del ZIP junto a la versión | No se ha enviado ni hecho público nada. Una vez público bajo MIT, las copias quedan licenciadas |
| **4. Directorio oficial** | Las Skills se envían dentro de un plugin, desde un plan de pago y con un repositorio de GitHub; se responden las preguntas sobre datos, se aceptan los términos del directorio y se espera la revisión | Sin empezar: no existen la capa de plugin ni su icono. No se puede prometer fecha de aparición |

No entregue nunca una copia de su carpeta de trabajo con su directorio `.git`: comparta el ZIP construido.

## Antes de publicar cualquier cosa

1. **Licencia.** MIT (`LICENSE`). Revise antes que no haya recursos que no pueda redistribuir.
2. **Visibilidad.** Presuma que el sitio será **público en internet, aunque el repositorio sea privado**, hasta haber comprobado el plan, la cuenta titular del repositorio y la configuración de Pages. La visibilidad depende del plan: GitHub Free solo publica desde repositorios públicos; los planes de pago publican también desde repositorios privados, y el sitio sigue siendo público salvo que se configure expresamente lo contrario. Solo las organizaciones con GitHub Enterprise Cloud pueden publicar de forma privada un sitio de proyecto, con control de acceso. Compruebe las condiciones vigentes en la documentación de GitHub: [crear un sitio](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) y [cambiar su visibilidad](https://docs.github.com/en/enterprise-cloud@latest/pages/getting-started-with-github-pages/changing-the-visibility-of-your-github-pages-site).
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

> Corporate Editorial Reports es una Skill para agentes de IA que construye informes HTML y PDF de varias páginas a partir de datos TXT, CSV, XLSX, DOCX y JSON. Un motor determinista calcula cada cifra y comprueba lo comprobable; su agente redacta el relato; usted revisa y aprueba. Incluye tres estilos de gráficos, identidad corporativa, selección de imágenes desde su propia biblioteca y un asistente de prompts que funciona solo en el navegador. Los informes se redactan en español. Licencia MIT. Experimental: sin validación independiente.

La imagen social es [brand/social-preview.png](brand/social-preview.png) (1280×640). No se ha comprobado ningún directorio ni mercado de Skills: cada uno tiene sus propias reglas de nombres, iconos y búsqueda.
