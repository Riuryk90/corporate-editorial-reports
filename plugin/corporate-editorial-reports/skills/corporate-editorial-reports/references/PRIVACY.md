# Privacidad

Que el motor sea local **no aísla toda la solución**. Son cinco cosas distintas:

| Parte | Qué hace con sus datos | Quién la controla |
|---|---|---|
| Motor (`engine/tools`) | los lee en su equipo; su código no abre conexiones de red ni llama a API | esta Skill |
| Acceso del agente a archivos | el agente lee lo que necesita para trabajar, y puede abrir otros archivos a su alcance | la configuración y los permisos de su agente |
| Proveedor de IA | recibe lo que el agente lee o escribe (datos, textos, imágenes) | las condiciones de ese producto |
| Navegador (Microsoft Edge local) | imprime y mide con un perfil temporal; sus conexiones propias no las controla la Skill | su equipo y su organización |
| Distribución | el informe y el paquete salen de su equipo si usted los envía | usted |

No entregue al agente datos que no pueda compartir con su proveedor. Para reproducir un problema, use datos ficticios.
- Las salidas quedan en la carpeta que se indique. `report.html` y `report.pdf` **incrustan** las fotografías usadas: compártalos solo si tiene derechos para hacerlo.
- Las huellas SHA-256 y el libro de evidencia detectan cambios; no prueban autenticidad ni autoría. `decisiones.json` no es una firma: registra una aceptación, no autentica a quien la escribió; consérvelo bajo su custodia.
- `MANIFEST.sha256` viaja con el paquete: detecta archivos alterados, no quién lo distribuyó. Antes de ejecutar `install.py`, compare la huella SHA-256 del ZIP con la que su responsable publique por un canal aparte.
- El instalador no modifica configuración global, variables ni registro.
