# Política de seguridad

**Estado: borrador [PENDIENTE de aprobación del propietario antes de publicar].** El proyecto es experimental: existe un paquete distribuible de la Skill, sin publicar y sin auditoría de seguridad independiente.

## Reporte de vulnerabilidades

Canal de contacto: **[PENDIENTE]**. Aún no existe un canal formal; debe definirse antes de publicar (por ejemplo, el aviso privado de vulnerabilidades de GitHub). No usar issues públicos para vulnerabilidades. Hasta entonces, comunicarse directamente con el propietario del repositorio.

## Qué existe hoy (verificable)

| Elemento | Estado |
|---|---|
| Reglas de exclusión en `.gitignore` para secretos, claves, credenciales y contenido privado | Configuradas. Su efecto se **verificó con Git real en el repositorio local** durante GIT-02A (`git check-ignore -v` y `git add -n`): los 592 archivos de `experiments/` permanecieron ignorados, y los documentos internos y `LICENSE` quedaron excluidos; los commits posteriores no los incorporaron. Esto solo demuestra el comportamiento de las exclusiones en este repositorio local: **no constituye aislamiento de seguridad, no impide fugas por otros mecanismos ni garantiza la confidencialidad de los archivos locales** |
| Sin módulos de red en el código distribuido | Búsqueda acotada en `tools/`, `skill/` y `packaging/`: ninguna importación de red. No se probó con la red bloqueada a nivel de sistema (NOT TESTED); Microsoft Edge es un programa aparte y su actividad de red propia no se ha medido |
| Navegador local | Edge en modo headless, con perfil temporal y sin extensiones |
| Hoja de revisión (`review.html`) | Política de contenido `default-src 'none'` |
| Logotipos | PNG o SVG restringido: sin referencias remotas, scripts ni contenido activo |
| Paquete | Manifiesto SHA-256; `verify_package.py` compara el ZIP con una huella publicada y con las fuentes, y rechaza entradas que no sean archivos normales |

## Qué conviene saber antes de usarlo

- El motor trabaja en su equipo, pero **su agente de IA sí lee los datos que le entregue**: qué envía a su proveedor depende de ese producto y de su configuración, no de esta Skill.
- `report.html`, `report.pdf`, `review.html` y los archivos de trabajo contienen sus datos: compártalos solo si puede.
- `decisiones.json` registra decisiones; no es una firma ni autentica a nadie.

## Pendiente

- Canal de reporte.
- Revisión de seguridad independiente.
- Prueba con la red bloqueada a nivel de sistema.

## Higiene del repositorio

- No versionar secretos, tokens, claves ni documentos confidenciales. Ver `.gitignore`.
- Los componentes propietarios de otras ediciones no se alojan aquí.
