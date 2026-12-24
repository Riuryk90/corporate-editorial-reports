# Formatos de datos

| Formato | Lectura |
|---|---|
| TXT | directa (disposición abajo) |
| CSV | `,`, `;`, tabulador o `\|`; coma o punto decimal, sin mezclar en un archivo |
| XLSX | valores de celdas, hoja por hoja; porcentajes con formato de % se leen como %; sin fórmulas recalculadas, celdas combinadas ni gráficos |
| DOCX | párrafos y tablas simples |
| JSON | `{"fuente": "…", "entidad_foco": "…", "records": [{"entidad","indicador","unidad","periodo","valor","mejor"}]}` |
| PDF, imágenes, texto narrativo | **no los lee el motor**: transcripción anclada |

Estados financieros con códigos de cuenta: `STATEMENTS.md`.

## Disposición (vale para TXT, CSV, XLSX y DOCX)
```
Período: 2025                      (o columna «Período», o columnas 2025 | 2026)
Fuente: Cuadro 2025
Entidad foco: Banco A
Composición: Ingresos = Intereses + Comisiones        (solo si la persona confirma la relación)
Indicador | Unidad | Banco A | Banco B | Mejor
ROE | % | 12,1 | 13,4 | mayor
```
También: `Indicador | Unidad | 2025 | 2026`; `Entidad | Indicador | Unidad | Período | Valor`; `Indicador: valor unidad`.

Períodos comparables de la misma clase (año, semestre, trimestre o mes). `Mejor`: `mayor` o `menor`, como columna; vacío = sin juicio. Una línea suelta «Mejor …» no se lee.

Con dos períodos se comparan entre sí. Con tres o más (hasta 120) se conserva la serie completa: la comparación principal es el último frente al mismo período del año anterior (o, si no está, frente al inmediatamente anterior), salvo que el pedido nombre otros dos (`compare` en el brief). Los períodos que faltan se informan y no se rellenan. Qué se calcula sobre la serie: `STATISTICS.md`.

## Transcripción anclada (PDF o narrativa)
Escribe formato largo con dos columnas más y pasa los originales en texto con `--originals`:
```
Entidad | Indicador | Unidad | Período | Valor | Archivo | Línea
Banco A | Ingresos | MUSD | 2025 | 1250,5 | memoria.txt | 14
```
Cada cifra debe aparecer en esa línea del original; si no, no se construye. Los archivos de `--data` sin columnas «Archivo» y «Línea» (un CSV o XLSX entregado como dato) se aceptan como dato directo y quedan señalados; todo original pasado en `--originals` debe estar citado por alguna cifra. El informe dice cuántas cifras de los originales no se transcribieron. La comprobación asegura que la cifra **está** en la línea, no que la hayas asignado al indicador correcto: muéstrale a la persona la tabla transcrita y pide confirmación.

## Procedencia: lo que lee el motor y lo que transforma otro
| Nivel | Qué es | Qué puede afirmarse |
|---|---|---|
| Lectura directa | el motor abre el TXT, CSV, XLSX, DOCX o JSON que se le entrega | las cifras salen de ese archivo |
| Extracción asistida | transcripción anclada de un PDF o texto narrativo | cada cifra está en la línea citada; no que se asignara bien |
| Transformación externa | el agente u otra herramienta filtra, agrupa o convierte antes de entregar | **la Skill no la ejecutó ni la verificó** |
| Agregación del motor | totales, proporciones y variaciones calculados por el motor | recalculables desde el archivo entregado, no desde el anterior |

El motor no es un lector universal de planillas: no recalcula fórmulas ni entiende celdas combinadas, formatos complejos o varias tablas por hoja. Si transformas un archivo antes de entregarlo, guarda junto a la salida un `transformacion.md` y entrégalo con el informe:

- archivo original y su huella SHA-256; hoja y rango leídos; columnas usadas;
- reglas de agrupación, conversiones de unidad o escala, exclusiones y tratamiento de duplicados;
- cómo se distinguió un valor ausente de un cero;
- totales de control del original y del resultado, y si coinciden;
- archivo resultante y su huella; método (herramienta o script) y quién lo hizo.

Huella en Windows: `Get-FileHash -Algorithm SHA256 archivo`. Ese registro permite rastrear la transformación; **no prueba que la interpretación sea correcta**, y una huella no acredita de quién viene el archivo. No escribas en el informe que la Skill comprobó algo que no ejecutó.

## Qué hace el motor con los problemas
| Situación | Comportamiento |
|---|---|
| Dos valores distintos para lo mismo | se detiene y pregunta cuál vale |
| Cifra sin unidad, o ambigua (`1.234`) | no se usa; se informa la línea |
| Un solo período, o períodos de distinta clase | no construye |
| Serie con períodos ausentes | se informa el hueco; no se interpola |
| Indicador con un solo período | no se compara; se informa |
| Unidad que cambia entre períodos o entre entidades | no se compara ni se convierte |
| Escala o moneda abreviadas (`M$`, `MUSD`, `$`, `billones`) | la cifra se usa, pero no los cálculos que necesitan la escala: escribe «miles de USD», «millones de pesos» |
| Base cero o negativa | cambio absoluto, sin porcentaje |
| Total que no cuadra con sus partes | aviso; no se descompone |
