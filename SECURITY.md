# Política de seguridad

Corporate Editorial Reports Community 1.0.0. Sin auditoría de seguridad independiente.

## Versiones atendidas

| Versión | Correcciones de seguridad |
|---|---|
| 1.0.x | Sí, sin plazo comprometido |
| anteriores (candidatas experimentales) | No |

## Reporte de vulnerabilidades

Use el **reporte privado de vulnerabilidades de GitHub**: en el repositorio, pestaña **Security > Advisories > Report a vulnerability**.

Si el botón no aparece, el canal aún no está activado: pida contacto en un *issue* **sin describir la vulnerabilidad**. Nunca publique los detalles en un *issue* ni incluya datos reales de terceros.

## Qué existe hoy (verificable)

| Elemento | Estado |
|---|---|
| Sin módulos de red en el código distribuido | Búsqueda acotada en `tools/`, `skill/` y `packaging/`: ninguna importación de red. No se probó con la red bloqueada a nivel de sistema (NOT TESTED). Microsoft Edge es un programa aparte y su actividad de red propia no se ha medido |
| Navegador local | Edge en modo headless, con perfil temporal y sin extensiones |
| Hoja de revisión (`review.html`) | Política de contenido `default-src 'none'` |
| Logotipos | PNG o SVG restringido: sin referencias remotas, scripts ni contenido activo |
| Instalador | Comprueba `MANIFEST.sha256` antes de escribir, no sobrescribe y no cambia la configuración del sistema |
| Paquete | `verify_package.py` compara el ZIP con una huella publicada y con las fuentes, y rechaza entradas que no sean archivos normales |

Las huellas SHA-256 detectan cambios; no prueban quién publicó un archivo.

## Qué conviene saber antes de usarlo

- El motor trabaja en su equipo, pero **su agente de IA sí lee los datos que le entregue**: qué envía a su proveedor depende de ese producto y de su configuración, no de esta Skill. Si la sube a claude.ai, los datos se procesan allí.
- `report.html`, `report.pdf`, `review.html` y los archivos de trabajo contienen sus datos: compártalos solo si puede.
- `decisiones.json` registra decisiones; no es una firma ni autentica a nadie.

## Higiene del repositorio

- No versionar secretos, tokens, claves ni documentos confidenciales. `.gitignore` excluye los casos habituales; no es un aislamiento de seguridad.
- Los componentes propietarios de otras ediciones no se alojan aquí.
