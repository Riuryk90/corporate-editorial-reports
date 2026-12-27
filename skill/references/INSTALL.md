# Instalación

Antes de ejecutar nada, compare la huella del ZIP con la publicada por el responsable por un canal aparte: el instalador que viene dentro no puede acreditarse a sí mismo.

```powershell
Get-FileHash -Algorithm SHA256 corporate-editorial-reports.zip
```

## Claude Code

Descomprima el ZIP y, desde la carpeta `corporate-editorial-reports`, instale en las Skills de su carpeta de trabajo (el destino debe no existir o estar vacío):

```powershell
python -I -B -X utf8 install.py C:\ruta\trabajo\.claude\skills\corporate-editorial-reports
```

Con la variante que trae ejemplos puede añadir `--selftest` (unos 15 minutos). El instalador comprueba `MANIFEST.sha256` antes de escribir (si un archivo falta, sobra o cambió, o hay enlaces, no instala nada), copia lo declarado y ejecuta el diagnóstico. No sobrescribe ni cambia configuración global, variables de entorno, registro o PATH. Salida `2`: paquete no íntegro; `3`: destino no admitido.

Abra Claude Code en `C:\ruta\trabajo`. Si la Skill no se activa sola, pídala por su nombre.

## claude.ai

1. En los ajustes, active la ejecución de código y la creación de archivos (en Team o Enterprise, además, un propietario debe permitir las Skills).
2. En **Personalizar > Skills** (según la versión de la interfaz, **Plugins > Add > Upload plugin**), suba `corporate-editorial-reports.zip` sin descomprimirlo, en la variante sin ejemplos.
3. Active la Skill y pida el informe adjuntando sus datos.

Los nombres de los menús son los de la ayuda de Claude consultada el 2026-12-26 y pueden cambiar. Se probó una vez (2026-12-27): la subida y un informe sin fotografías funcionaron, con PDF generado por el Chromium de ese entorno. Con fotografías o en otros planes no está probado: si el entorno no tiene ningún navegador, no habrá PDF ni comprobación visual, y un informe con gráficos no se podrá aprobar allí.

## Requisitos y desinstalación

Python 3.12 o superior, sin dependencias (Pillow opcional para reducir fotografías). Para el PDF y la medición, Microsoft Edge instalado (o la variable `REPORT_EDGE`). Desinstalar: borrar la carpeta de la Skill, o quitarla en claude.ai.
