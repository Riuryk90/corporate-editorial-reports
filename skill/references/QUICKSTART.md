# Guía rápida

## 1. Instalar en una carpeta aislada
Requiere Python 3.12 y, para el PDF, Microsoft Edge. Desde la carpeta del paquete, con un destino vacío:

```powershell
python -I -B -X utf8 install.py C:\ruta\nueva\corporate-editorial-reports --selftest
```

El instalador solo copia archivos y ejecuta el diagnóstico; no toca configuración global ni registro. `--selftest` ejecuta las pruebas incluidas (varios minutos) y puede omitirse.

## 2. Activarla en Claude Code
Claude Code carga las Skills que encuentra en `.claude\skills\` de la carpeta de trabajo. Instale el paquete en `<carpeta de trabajo>\.claude\skills\corporate-editorial-reports` y abra Claude Code en `<carpeta de trabajo>`.

## 3. Pedir un informe
Deje los datos en la carpeta de trabajo y pida, en sus palabras:

> Con los datos de `datos.txt`, prepare un informe para la gerencia de ocho páginas, con portada e índice. Quiero saber cómo evolucionó la cartera y qué conviene revisar.

No hace falta saber nada de JSON ni de parámetros. La Skill preguntará solo lo indispensable.

## 4. Revisar
Recibirá `report.html`, `report.pdf` y `review.html`. Abra `review.html`, empiece por «Sin decidir que piden atención», acepte, pida corrección o excluya cada texto, revise cada página y, si todo está decidido y conforme, registre la aprobación de la versión; exporte `decisiones.json`. Entréguelo a la Skill para reconstruir: sus decisiones sobre lo que no cambie se conservan. Aceptar los textos no aprueba por sí solo el informe.

Si la hoja muestra «Supuestos que solo una persona puede declarar», complételo únicamente si puede sostener que esas observaciones son independientes; sin ello el informe describe las cifras sin intervalos ni valores p.
