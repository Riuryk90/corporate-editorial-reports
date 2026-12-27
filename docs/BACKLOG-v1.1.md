# Backlog v1.1 — aprendizajes de la aceptación

Detectados el 26-12-2026 en la prueba de aceptación de la versión 1.0.0 (benchmark de datos sintéticos). El propietario los aceptó como limitaciones menores. **Solo CER-11-11 está resuelto en el motor (1.0.0); los demás siguen pendientes.** En 1.0.0 solo hay, donde se indica, una *regla para el agente*: orienta a quien redacta el plan, no es un control ni resuelve la mejora.

Una mejora se marca resuelta solo con cambio de código, una prueba que falle antes y pase después, resultado registrado y versión de entrega. Las pruebas de lo pendiente son propuestas: todavía no existen.

Prioridad: **P0** integridad analítica · **P1** experiencia editorial y funcional · **P2** refinamiento visual. Orden sugerido: CER-11-01 a 04 juntas; después 05 a 08; al final 09 y 10.

## P0 — integridad analítica

### CER-11-01 · Evidencia pertinente, no solo existente
- **Problema:** en la página de decisiones, «12 de 13 indicadores mejoran» aparecía como apoyo de verificar la homogeneidad de los datos. «Se apoya en» recoge también lo citado en `evidence` y toda frase libre exige alguna, así que no cabe una condición metodológica sin cifra. Tras moverla a la entradilla quedaron operaciones heredadas en `review.html`.
- **Esperado:** hecho, interpretación, recomendación y condición metodológica son tipos distintos; una condición no necesita cifra; no se hereda evidencia por proximidad; antes de «Se apoya en» se comprueba indicador, entidad, período y relación.
- **Aceptación:** una condición sin dato se muestra sola, sin cifras ni operaciones ajenas; una recomendación con evidencia que no corresponde se rechaza o pide corrección; las válidas se mantienen.
- **Prueba:** plan con una condición sin evidencia, una recomendación bien apoyada y otra con evidencia de otro indicador; comprobar página, `review.html` y códigos de error.
- **Estado:** Pendiente. Regla para el agente en 1.0.0.

### CER-11-02 · Dueño de cada cifra
- **Problema:** el CET1 12,8 % del comparador aparecía bajo el 12,0 % de la entidad foco rotulado solo «en 2026».
- **Esperado:** cada cifra de contexto conserva entidad, indicador, período, unidad y referencia; si el rótulo no cabe, se omite la cifra o se elige otra composición.
- **Aceptación:** con foco 12,0 %, antecedente 11,4 % y comparador 12,8 % se lee de quién y de cuándo es cada una; un rótulo ambiguo se detecta.
- **Prueba:** figura con `context` de otra entidad; hoy sale sin nombre, debe nombrarla o fallar.
- **Estado:** Pendiente. Regla para el agente en 1.0.0.

### CER-11-03 · Redacción natural sin perder la verificación
- **Problema:** al convertir frases calculadas en prosa, los textos verificados bajaron (de 16 a 8 entre la revisión inicial y la reconstruida, una de ellas excluida) y cifras correctas quedaron con ◇.
- **Esperado:** componer hechos calculados con lenguaje editorial conservando la referencia verificable de cada uno, sin presentar como certificada la prosa que no lo esté.
- **Aceptación:** frases sobre 12 de 13, −40 %, brecha de 0,13 pp y uso digital +8,4 pp conservan clasificación y trazabilidad si cumplen el contrato; la variante adversarial se bloquea.
- **Prueba:** los cuatro casos anteriores y una negación, un cambio de entidad y un cambio de signo de cada uno.
- **Estado:** Pendiente.

### CER-11-04 · Precisión y hechos citables coherentes
- **Problema:** `gap_abs` y la afirmación `gap` dan «0,1 pp» donde `gap` da «+0,13 pp». No hay hecho citable para el peso de una parte en el cambio (76,0 %) ni para la diferencia con una entidad que no sea la primera (73 miles de clientes). `report` no permite elegir la precisión decimal.
- **Esperado:** un motor de hechos único, precisión coherente con tasa y unidad, comparadores identificados, esos cálculos disponibles como referencia y sin redondeos engañosos.
- **Aceptación:** 2,12 − 1,99 = 0,13 pp en texto y gráfico; 47,4 / 62,4 = 76,0 %; 1.428 − 1.355 = 73 miles.
- **Prueba:** esos tres casos más valores negativos, cero y empates.
- **Estado:** Pendiente. Regla para el agente en 1.0.0 (una sola precisión).

## P1 — experiencia editorial y funcional

### CER-11-05 · Universo evaluado y selección mostrada
- **Problema:** se evaluaban 13 indicadores y la tabla mostraba 10 sin decir dónde estaban los demás.
- **Esperado:** se identifica el universo, la selección y dónde está el resto, sin ambigüedad ni doble conteo.
- **Aceptación:** el resumen cuenta 13, la tabla indica diez y el desglose de ingresos cubre las otras tres líneas.
- **Prueba:** informe con más indicadores que filas de tabla; comprobar la indicación y el recuento.
- **Estado:** Pendiente.

### CER-11-06 · Portada y contraportada desde el plan
- **Problema:** no se pueden personalizar el rótulo de ejemplo («Ejemplo con datos sintéticos») ni el texto de método de la contraportada.
- **Esperado:** rótulo basado en una declaración explícita; extensión controlada de alcance, comparadores, método y límites, sin quitar las advertencias obligatorias.
- **Aceptación:** un ejemplo sintético queda identificado, una procedencia no confirmada no se declara y las notas del plan son legibles y trazables.
- **Prueba:** tres planes (sintético declarado, sin declaración, con nota de método) en carta y A4.
- **Estado:** Pendiente.

### CER-11-07 · Composición estable al corregir
- **Problema:** una `note` en la composición `register` desbordó la página (49 textos fuera); al cambiar textos, la composición automática redujo letra y gráficos en la página de escala.
- **Esperado:** correcciones locales no cambian la composición; hay espacio previsto para notas y leyendas; si no cabe, se explica la decisión en lugar de reducir el cuerpo.
- **Aceptación:** sin desbordes, con tamaños legibles y gráficos conservados en carta y A4.
- **Prueba:** nota en `register` y corrección de un texto, comparando antes y después.
- **Estado:** Pendiente. Regla para el agente en 1.0.0.

### CER-11-08 · Redacción de cantidades
- **Problema:** «73 miles», «1 indicador», «1 de 13 indicadores evaluables retroceden».
- **Esperado:** formateador en español con unidad y flexión según el valor, distinguiendo rótulo, valor compacto y prosa.
- **Aceptación:** «73 mil clientes», «un indicador», «1 de 13 indicadores retrocedió» o equivalente, sin cambiar el valor.
- **Prueba:** recuentos 0, 1 y varios, y unidades «miles» y «millones» en prosa y en tabla.
- **Estado:** Pendiente. Regla para el agente en 1.0.0.

### CER-11-11 · El rótulo «datos sintéticos» no entiende la negación
- **Problema:** la solicitud marcaba datos sintéticos si contenía «sintétic» o «fictici»; «los datos no son ficticios» también lo activaba. Detectado al consolidar, por lectura de `tools/request_brief.py` y comprobado con esa frase.
- **Esperado:** solo una declaración afirmativa lo activa; ante la duda se pregunta.
- **Aceptación:** «datos reales, no sintéticos» no rotula; «datos ficticios» sí.
- **Prueba:** tabla de frases afirmativas, negadas y sin mención.
- **Estado:** **Resuelto en 1.0.0** (`tools/request_brief.py`; pruebas `SyntheticData` en `tests/test_request_brief.py`, 18 del intérprete en verde). Alcance: negaciones directas; una paráfrasis lejana («no crea que son ficticios») puede no reconocerse.

## P2 — refinamiento visual

### CER-11-09 · Aprovechamiento del espacio
- **Problema:** franja libre entre la tabla y la lectura en la página de posición, y bajo el resumen.
- **Esperado:** usar mejor el espacio sin añadir decoración ni repetir información.
- **Aceptación:** ambas páginas sin franja libre apreciable a juicio del propietario, con la misma información.
- **Prueba:** medir el hueco (`quality-report.json`) antes y después en el caso de benchmark.
- **Estado:** Pendiente.

### CER-11-10 · Adaptación al ancho y al papel
- **Problema:** titulares, gráficos y cifras de contexto no siempre se ajustan bien al ancho disponible.
- **Esperado:** adaptación que respete las preferencias editoriales de la entidad y el tamaño de papel.
- **Aceptación:** sin cortes, líneas sueltas ni reducciones ilegibles en carta y A4.
- **Prueba:** titulares y rótulos en el límite de longitud en ambos formatos.
- **Estado:** Pendiente.

## Regresión del flujo de aceptación (propuesta, no construida)

Un caso sintético reproducible: benchmark de seis páginas de contenido y nueve en total, con un conjunto de decisiones de prueba como recurso interno. Sin evidencias privadas en el ZIP público. Debe comprobar:

1. Las cifras, puestos, contribuciones y brechas anteriores.
2. Que una exclusión elimina también el texto repetido.
3. Que una corrección local invalida solo lo afectado y conserva las huellas del resto.
4. Que las páginas no afectadas quedan iguales como imagen.
5. Que ninguna versión se aprueba sola y una versión nueva exige aprobación nueva.
6. Que los datos sintéticos no se confunden con datos de origen real.
7. Que el ZIP que se distribuye contiene la versión vigente, no una salida anterior.
