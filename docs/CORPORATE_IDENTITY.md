# Identidad corporativa configurable (ID-01)

**[EXPERIMENTAL]** · preliminar · sin validación independiente · sin revisión humana de los informes generados.

Un **perfil de identidad** es un archivo JSON **independiente** de `report-input` y de la presentación (`--presentation`). Solo cambia la **apariencia** del HTML y del PDF: colores corporativos, logotipo local opcional, preferencia tipográfica y tratamiento de marca. **No** cambia datos, cálculos, fuentes, estados de evidencia, advertencias, comparabilidad ni el significado de los indicadores, y **no** se pasa a FUNC-02/03/04: el modelo semántico es el mismo con cualquier perfil.

```text
python -I -B -X utf8 tools/report_build.py ENTRADA.json --directives D.json --identity PERFIL.json --out salida
python -I -B -X utf8 tools/identity.py PERFIL.json        # valida y muestra la identidad resuelta (JSON)
python -I -B -X utf8 tools/identity.py --print-schema     # esquema (schemas/corporate-identity-v0.1.schema.json)
```

## Por qué un perfil independiente (decisión de diseño)

Se evaluó ampliar `--presentation` (alternativa A) frente a un perfil propio (alternativa B). Se eligió **B**:

| Criterio | A · ampliar `--presentation` | B · perfil `--identity` (elegida) |
|---|---|---|
| Separación | Mezcla datos de emisión (fecha, versión, modo) con marca | La marca vive aparte de los datos del informe |
| Reutilización | La presentación es de **cada emisión** | Un perfil sirve a todos los informes de una organización |
| Rutas de logotipo | Archivo que puede venir de la entrada estándar | Archivo con carpeta propia: las rutas se resuelven y confinan respecto del perfil |
| Mantenimiento | Crece una lista de claves que ignora lo desconocido | Contrato estricto: lo desconocido se rechaza |
| Portabilidad | Igual | Igual; sin dependencias |

`report-input` (v0.1 y v0.2), las directivas de FUNC-04 y `--presentation` no cambian.

## Contrato `corporate-identity` v0.1

Todos los campos son opcionales. Un perfil `{}` o ausente conserva el comportamiento predeterminado, **byte a byte** (el HTML sin perfil, con `{}` y el del motor anterior son idénticos). Las claves desconocidas son ERROR.

| Campo | Contenido |
|---|---|
| `identity_version` | `"0.1"` |
| `organization.name` | Nombre de la organización (texto alternativo del logotipo) |
| `logo.path`, `logo.path_on_dark`, `logo.alt` | Logotipo PNG o SVG restringido, ruta **relativa** al perfil; variante opcional para fondo de color; texto alternativo |
| `colors.primary` / `secondary` / `accent` | Colores de marca (`#RRGGBB`) |
| `colors.background` / `surface` / `text` / `heading` | Fondo, panel, texto y títulos (`#RRGGBB`) |
| `typography.body` / `heading` | Familia **solicitada**, del catálogo (abajo) |
| `brand.treatment` | `restrained` (predeterminado) · `expressive` · `structural` |
| `contrast_policy` | `fallback` (predeterminada) · `strict` |
| `metadata.*` | `legal_name`, `tagline`, `website`, `notes`: solo se copian al informe de construcción; **no** se muestran |

Los colores semánticos (conflicto, respaldo insuficiente, pendiente, aviso de eje) **no son configurables**: `sem_*` en el perfil es ERROR (`IDN-SEMANTIC-LOCKED`). Un color corporativo no puede cambiar el significado de una advertencia ni de un estado de evidencia, y ningún estado se comunica solo con color (se conservan los rótulos y bordes redundantes del motor). **No se infiere polaridad de los colores.**

### Procedencia de cada valor

Cada token resuelto declara su procedencia en `build-report.json` → `identity.tokens`: `explicit` (lo dio el perfil, normalizado a minúsculas; el valor original queda en `supplied`), `default` (paleta provisional del motor), `derived` (regla determinista, con su texto en `rule`) o `unconfigured` (en `not_configured`: logotipo, tipografía, metadatos sin definir). Derivaciones: `secondary` = `primary` mezclado 22 % con el fondo; `accent` = `secondary`; series `seg2…seg5` = mezclas de `secondary` con el fondo; `surface`/`surface_2` = mezclas mínimas de `heading` con el fondo cuando se cambia el fondo; el texto de la cabecera de tabla es el más contrastado entre blanco y `heading`.

### Tratamientos de marca

- `restrained`: igual al aspecto predeterminado. **ID-01-D02:** si el perfil suministra un acento **explícito**, este participa de forma discreta únicamente en dos separadores de marca: la regla corta de la portada y el filete inferior de la cabecera corrida. No se usa en tarjetas, estados, advertencias, polaridad ni retícula (mismos anchos y rellenos; solo cambia el color de esas dos líneas). Un acento derivado (igual a `secondary`) no se usa; un acento explícito que no cumple el contraste gráfico (≥ 3 contra el papel) se sustituye por el valor predeterminado con `IDN-CONTRAST-FALLBACK` (con `strict`, `IDN-CONTRAST-STRICT`) y deja de usarse.
- `expressive`: banda de color primario en la cabecera de portada, regla de portada y bordes superiores de tarjetas en el acento, filete de la cabecera corrida en el primario. El logotipo va sobre la banda: usa `path_on_dark` o, sin ella, una placa del color de fondo (`IDN-LOGO-PLATE`, INFO).
- `structural`: reglas más gruesas (títulos, tarjetas, totales, recomendaciones, cabecera y pie).

## Color y contraste

Los tokens se resuelven en un solo lugar (`tools/identity.py`; plantilla de CSS con marcadores en `tools/layout_html.py`); ningún componente fija un color institucional. Clases de token: corporativo, editorial, datos, evidencia y advertencia (`tools/identity.py::TOKEN_CLASS`).

El contraste se **mide** con la razón de luminancia relativa (≥ 4,5 para texto, ≥ 3 para objetos gráficos, y una heurística propia de ≥ 1,25 entre series contiguas). **Es una medida de apoyo: no se declara conformidad con ninguna norma de accesibilidad.** Pares verificados: texto, títulos, rótulos, colores semánticos y texto de cabecera de tabla sobre papel y paneles; primario, secundario y acento contra el papel (el acento, cuando el tratamiento no es `restrained` o cuando se suministra explícito en `restrained`). El margen del perfil tecnológico de demostración es estrecho (acento sobre papel 3,10 frente al mínimo 3,0): observación registrada, sin nuevos mínimos definitivos.

Un color institucional suministrado **nunca se modifica en silencio**. Si un rol no cumple:

1. `contrast_policy: "fallback"` → ese **rol** usa una alternativa segura (valor predeterminado del motor o tinta de títulos) y el informe registra `IDN-CONTRAST-FALLBACK` con el valor suministrado, la razón, el mínimo, lo aplicado y una **variante propuesta que no se aplica**. Los demás roles conservan el color suministrado.
2. `contrast_policy: "strict"` → el perfil se rechaza (`IDN-CONTRAST-STRICT`).

Si el primario y el secundario producen series contiguas casi iguales, se usa una escala de respaldo derivada del primario (`IDN-SERIES-FALLBACK`). **Los fondos oscuros no están implementados**: un `background` oscuro no cumple el contraste con el texto predeterminado y cae al fondo del motor con aviso. Una paleta sugerida a partir del logotipo o de preferencias es una **capacidad futura** (no implementada; exige aprobación humana expresa).

## Logotipo

Opcional, solo en la portada, esquina superior izquierda, con zona libre; sin logotipo no hay elemento ni espacio reservado. Se incrusta como `<img class="logo" src="data:image/…;base64,…">` (inerte; el informe sigue siendo autónomo y sin scripts).

- Formatos: **PNG** (firma, bloques con CRC, IHDR primero, IEND último, sin datos sobrantes, sin APNG, 1–8000 px) y **subconjunto estricto de SVG**: solo `svg g path rect circle ellipse line polyline polygon defs linearGradient radialGradient stop title desc`; sin `text`, `style`, `script`, `foreignObject`, `image`, `use`, atributos `style`/`on*`/enlaces, `DOCTYPE`, entidades ni hojas de estilo; las únicas referencias admitidas son `url(#id)` locales. Los rótulos del logotipo deben ir convertidos a trazados.
- Rutas: relativas a la carpeta del perfil, sin unidad, UNC, URL, `..` ni caracteres especiales; la ruta real (enlaces simbólicos resueltos) debe permanecer dentro de esa carpeta. Tamaño máximo 512 KiB (PNG) / 128 KiB (SVG); proporción hasta 10:1.
- Visualización: caja de hasta 60 × 14 mm, `object-fit: contain` (no deforma ni recorta), sin ampliar un PNG por debajo de 150 ppp; un PNG de menos de 200 px de ancho emite `IDN-LOGO-SMALL`.
- Una sola configuración global; **configuraciones por página: capacidad futura**.

## Tipografía

Solo familias del catálogo, **existentes en el sistema** y con licencia conocida (leída de la tabla `name` de los archivos locales; sin certificado independiente): Noto Sans, Noto Serif, DejaVu Sans, DejaVu Serif, Liberation Sans, Liberation Serif, Carlito, Caladea. **No se instala ni se distribuye ninguna fuente.** Se informan la familia **solicitada**, la **efectiva** y el respaldo; si la familia no se encuentra, no se declara disponible: se usa la pila del motor (`IDN-FONT-UNAVAILABLE`). Los caracteres del informe sin glifo en la familia solicitada se informan (`IDN-FONT-GLYPHS`; el motor los toma del respaldo). Una familia fuera del catálogo es ERROR (`IDN-FONT-UNSUPPORTED`). `pdf_build.py` agrega `PDF-IDENTITY-FONTS` (las familias solicitadas y disponibles deben quedar incrustadas; informa las demás) y conoce sus licencias en `PDF-FONTS-LICENSE`. Los umbrales tipográficos siguen siendo provisionales; no hay sistema tipográfico definitivo.

Solo se verificó la búsqueda en `%WINDIR%\Fonts` de Windows 11; macOS y Linux: **NOT TESTED**.

## Códigos de hallazgo

`ERROR`: `IDN-JSON`, `IDN-ROOT-TYPE`, `IDN-TYPE`, `IDN-UNKNOWN-KEY`, `IDN-VALUE`, `IDN-COLOR-INVALID`, `IDN-VERSION`, `IDN-SEMANTIC-LOCKED`, `IDN-LOGO-PATH|MISSING|FORMAT|CORRUPT|SIZE|ACTIVE|DIMENSIONS`, `IDN-FONT-UNSUPPORTED`, `IDN-CONTRAST-STRICT`. `WARNING`: `IDN-CONTRAST-FALLBACK`, `IDN-SERIES-FALLBACK`, `IDN-FONT-UNAVAILABLE`, `IDN-FONT-GLYPHS`, `IDN-LOGO-SMALL`. `INFO`: `IDN-LOGO-PLATE`, `IDN-EMPTY`.

Un perfil inválido termina `report_build.py` con salida `2` (`status: invalid_identity`) sin escribir nada. Con perfil válido, `build-report.json` añade `identity` (tokens con procedencia, hallazgos, pares de contraste, decisiones, logotipo sin su contenido, tipografía, tratamiento y metadatos), `inputs.identity_sha256` y `semantic_sha256`; los resultados añaden `BLD-IDENTITY` y `BLD-IDENTITY-CONTRAST`. Las advertencias de identidad marcan el informe con advertencias (y fallan con `--strict`).

## Límites y pendientes

- Sin revisión humana de los informes generados ni validación independiente; el contraste no es una declaración de accesibilidad.
- Fondo oscuro, paleta sugerida desde el logotipo, logotipos por página e identidad propia del proyecto (ID-02): **[NO IMPLEMENTADO]**.
- No hay fotografías ni identidad editorial definitiva. Los perfiles de demostración son sintéticos y viven fuera de Git.
- Las pruebas de enlaces simbólicos se omiten donde el sistema no los permite (NOT TESTED).

## Decisiones del propietario (ID-01-C)

- **ID-01-D01** — Perfil independiente `--identity` y contrato `corporate-identity` v0.1: **[APROBADO]** (arquitectura). La implementación sigue siendo preliminar y la identidad editorial definitiva está pendiente. No se amplía `report-input`.
- **ID-01-D02** — Acento explícito en `restrained`: implementado como se describe arriba. Sin perfil o con perfil vacío el HTML sigue siendo idéntico byte a byte.
- **ID-01-D03** — Políticas `fallback` (predeterminada, con advertencia, valor original, valor aplicado y justificación; la variante sugerida no se aplica sola) y `strict` (fidelidad estricta a la marca): se mantienen.
- **ID-01-D04** — Umbrales por función (texto 4,5; gráficos 3; series 1,25): provisionales, sin declaración de conformidad de accesibilidad.
- **ID-01-D05** — Catálogo de ocho familias: aprobado provisionalmente. Sin instalar ni distribuir fuentes; se mantienen las comprobaciones de disponibilidad, incrustación y glifos. El sistema tipográfico definitivo pertenece a ID-02.
- **ID-01-D06** — Pendientes: fondos oscuros, paletas recomendadas, logotipos por página, portabilidad multiplataforma, validación de enlaces simbólicos y verificación específica del glifo U+2011.

**Desviación documental registrada:** la decisión arquitectónica (perfil independiente frente a ampliar `--presentation`) estaba fijada antes de escribir código, pero `DESIGN.md` (local) se redactó después de la implementación y no antes.
