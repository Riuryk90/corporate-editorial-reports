# Instalación aislada

Antes de ejecutar nada, compare la huella del ZIP con la publicada por el responsable por un canal aparte (`Get-FileHash -Algorithm SHA256 corporate-editorial-reports.zip`): el instalador que viene dentro no puede acreditarse a sí mismo.

```powershell
python -I -B -X utf8 install.py C:\ruta\destino\corporate-editorial-reports --selftest
```
Comprueba `MANIFEST.sha256` antes de escribir (si un archivo falta, sobra o cambió, o hay enlaces, no instala nada), copia lo declarado a una carpeta nueva o vacía, ejecuta el diagnóstico y, con `--selftest`, las pruebas del paquete. No sobrescribe. Salida `2`: paquete no íntegro; `3`: destino no admitido. No cambia configuración global, variables de entorno, registro ni PATH. Sin dependencias: Python estándar (Pillow opcional para reducir fotografías); para PDF y medición, Microsoft Edge instalado (o `REPORT_EDGE`). Desinstalar: borrar la carpeta.
