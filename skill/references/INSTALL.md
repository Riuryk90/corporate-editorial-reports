# Instalación aislada

Antes de ejecutar nada, compare la huella del ZIP con la publicada por el responsable por un canal aparte (`Get-FileHash -Algorithm SHA256 corporate-editorial-reports.zip`): el instalador que viene dentro no puede acreditarse a sí mismo.

```powershell
python install.py C:\ruta\destino\corporate-editorial-reports --selftest
```
Copia la carpeta a un destino vacío, verifica `MANIFEST.sha256`, ejecuta el diagnóstico y, con `--selftest`, las pruebas del paquete. No cambia configuración global, variables de entorno, registro ni PATH. Sin dependencias: Python estándar (Pillow opcional para reducir fotografías); para PDF y medición, Microsoft Edge instalado (o `REPORT_EDGE`). Desinstalar: borrar la carpeta.
