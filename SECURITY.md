# Política de seguridad

**Estado: borrador [PENDIENTE de aprobación del propietario antes de publicar].** El proyecto es pre-alfa: **no existe software distribuible**, por lo que no hay controles de seguridad del producto que declarar.

## Reporte de vulnerabilidades

Canal de contacto: **[PENDIENTE]**. Aún no existe un canal formal; se definirá al aprobar la publicación. No usar issues públicos para vulnerabilidades. Hasta entonces, comunicarse directamente con el propietario del repositorio.

## Qué existe hoy (verificable)

| Elemento | Estado |
|---|---|
| Reglas de exclusión en `.gitignore` para secretos, claves, credenciales y contenido privado | Configuradas. Su efecto se **verificó con Git real en el repositorio local** durante GIT-02A (`git check-ignore -v` y `git add -n`): los 592 archivos de `experiments/` permanecieron ignorados, y los documentos internos y `LICENSE` quedaron excluidos; los commits posteriores no los incorporaron. Esto solo demuestra el comportamiento de las exclusiones en este repositorio local: **no constituye aislamiento de seguridad, no impide fugas por otros mecanismos ni garantiza la confidencialidad de los archivos locales** |
| Integridad por SHA-256 de la migración local (manifiesto interno) | Existe, solo como evidencia local no versionada |
| Experimento técnico aislado con Tectonic: compilación sin descargas mediante caché local, `-C` y proxies a un puerto inexistente, con control negativo | **[EXPERIMENTAL]** y solo en el entorno probado; **sin bloqueo de red a nivel de sistema operativo** |

## Objetivos de diseño (Community) — todos **[NO IMPLEMENTADO]**

- Sin dependencias remotas obligatorias; funcionamiento offline.
- Sin telemetría ni envío de contenido del usuario a servicios externos por defecto.
- Ejecución de motores externos (Tectonic, LuaLaTeX, WeasyPrint, Typst, Chromium/Playwright) con permisos mínimos y sin descargas automáticas en modo de verificación.
- Integridad de artefactos y paquetes con SHA-256 como parte del empaquetado.
- Tratar el SVG de entrada y salida como contenido no confiable: validación sin scripts ni referencias externas **[PENDIENTE]**.

Estos objetivos no son garantías. Ninguno está implementado ni auditado.

## Higiene del repositorio

- No versionar secretos, tokens, claves ni documentos confidenciales. Ver `.gitignore`.
- Los componentes propietarios de otras ediciones no se alojan aquí.
