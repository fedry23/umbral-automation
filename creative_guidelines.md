# UMBRAL · Guía creativa basada en datos

**Estado:** inicial. Aún NO hay muestra suficiente para optimizar por rendimiento.

## Identidad y calidad
- Todo es ficción original. No presentar los relatos inventados como «casos reales», investigaciones ni noticias.
- Español de España, suspense realista, gancho intrigante en los primeros 2 segundos y giro coherente.
- 140–170 palabras por relato, con 6 escenas visuales específicas y conectadas con el texto.
- Narrador masculino natural, voz a velocidad aproximada 1,08, evitando cortes por subtítulos.
- Música tétrica original a volumen bajo, que no compita con las palabras; sonidos ambientales discretos.
- Evitar repetir títulos, localizaciones, premisas y finales de `stories.json` y `stories.archive.json`.
- Títulos sencillos, evocadores, originales; subtítulos legibles para móvil.
- Nunca usar material de terceros protegido por copyright, ni contratar servicios de pago.

## Coherencia narrativa: requisito imprescindible (desde 16/11/2026)
Los Reels anteriores han acumulado elementos extraños sin justificar y giros que no se deducían de lo sucedido. **Desde ahora se prioriza una historia que se entienda a la primera** sobre el número de sustos o imágenes inquietantes.

### Estructura causal obligatoria
1. **Protagonista y situación:** dejar claro quién habla, dónde está y por qué se encuentra allí.
2. **Incidente único:** introducir UNA regla anómala principal (p. ej. un ascensor reemplaza a quien baja). Todo lo sobrenatural deriva de esa misma regla, en vez de acumular máquinas, llaves, notas, espejos y dobles sin relación.
3. **Decisión humana motivada:** explicar por qué el protagonista investiga, abre, entra, llama, huye, etc.; sus decisiones deben ser naturales.
4. **Pistas con utilidad:** sembrar al menos dos detalles que luego sean relevantes. No mostrar objetos misteriosos que nunca vuelvan a aparecer.
5. **Escalada comprensible:** cada acontecimiento debe surgir del anterior. Preservar continuidad espacial (qué puerta está abierta/cerrada, dónde está cada persona, qué sabe el protagonista) y temporal (sin contradicciones).
6. **Remate inevitable pero sorprendente:** final que revela la regla o cambia el significado de una pista anterior; no introducir de golpe una criatura, un objeto o un poder nuevo.
7. **Lectura sin dudas innecesarias:** en 140–170 palabras debe poder resumirse como «alguien quería X; ocurrió Y; hizo Z; descubrió W». Dejar una sola duda inquietante deliberada; evitar tres o cuatro cabos sueltos.

### Checklist de publicación editorial
- Causa y efecto: ¿se entiende por qué sucede cada escena y por qué el personaje actúa así?
- Consistencia: ¿las seis escenas visuales representan acciones concretas del guion, en el MISMO lugar, con iguales rasgos/objetos, y en orden?
- Objetos: ¿cada pista importante tiene función real? Eliminar lo puramente decorativo que confunda.
- Sorpresa: ¿el final se apoya en información anterior y NO en una novedad arbitraria?
- Claridad oral: ¿la narración se comprende escuchándola una sola vez, sin tener que leer subtítulos?
- Evitar clichés vagos como «una voz susurró mi nombre», «mi reflejo se movió solo» o «una nota con mi letra» si no aportan a la causalidad.
- Revisar de verdad el borrador: detectar un salto lógico, corregirlo y volver a comprobar todo el texto antes de actualizar stories.json.

### Segunda lectura obligatoria para las Historias completas

Resume en una frase quién está allí, qué quiere, qué regla rompe la normalidad y qué precio paga. Después enlaza los seis planos con «por eso»; si entre dos solo cabe «y entonces», reescribe el enlace. El final debe pagar una pista visible de los primeros planos y no añadir otra regla. Elige para cada plano una acción o consecuencia concreta que encaje con su fragmento. Usa la versión de 140–170 palabras como guion oficial; el corte breve de Historia es solo material interno. No rellenes con pausas ni alargues las cortinillas para alcanzar duración.

### Introducción y cierre de marca
El motor audiovisual agrega automáticamente **«Historia número N: Título»** con voz grave y un cierre grave propio. Son piezas de marca, NO forman parte de narration y no deben repetirse ni aparecer como un giro adicional. La voz del relato no se altera. Asignar episode_number único, creciente e inmutable, incluso en episodios de prueba públicos. El episodio 6 «La luz del rellano» está reservado para la prueba cinematográfica. Calcular siempre el siguiente número como máximo existente + 1; no renumerar el episodio 5 ya programado.

## Ciclo semanal de mejora
- Analizar métricas **reales** de Reels publicados (vistas, alcance, me gusta, compartidos, guardados).
- Esperar a tener al menos 5 Reels con >48h de publicación; no concluir nada con muestras pequeñas.
- Comparar **tasas normalizadas** por alcance, no solo visualizaciones brutas; registrar número de Reels y rango de fechas.
- Probar solamente **un cambio creativo** a la vez (gancho, duración narrativa o escenas), sin cambiar la publicación automática.
- No inventar cifras ni afirmar causalidad a partir de correlaciones; anotar hipótesis y cuándo revisarlas.
- Mantener las decisiones en este archivo para que el generador de relatos pueda aprovecharlas.
- Priorizar comprensión y calidad de voz por encima de perseguir el algoritmo.

## Resultados e hipótesis contrastadas
Por determinar cuando haya suficientes datos.


## Prompts de imagen: límite práctico
Escribir 35–50 palabras inglesas por escena, empezando por la acción concreta y
el encuadre. Añadir después solo los rasgos de continuidad imprescindibles. No
anteponer un párrafo común largo: el codificador puede recortarlo y perder la
acción. Revisar las imágenes generadas: pasar validación MP4 no demuestra que
los seis dibujos representen correctamente los seis momentos de la historia.

### Pautas de la revisión visual de diciembre

La revisión de 39 MP4 vinculados a recibos (incluidas las pruebas históricas)
registró patrones, no puntuaciones de audiencia. Conservar el sujeto y el lugar
entre planos; empezar por una acción que realmente se vea en ese fragmento.
Elegir la huella o consecuencia visible si una acción completa exigiría varias
personas encadenadas, reflejos ambiguos o manos sobrepuestas. Si una persona es
indispensable, usar una figura, encuadre holgado, perspectiva real y oclusión
intencionada. Para un detalle anatómico, mantener la conexión visible (p. ej.
mano y muñeca); no usar cuerpos cortados como atajo. El terror debe salir de
una anomalía concreta, no de anatomía accidental ni fondos abstractos.

En `learning/visual-review.json` registrar el ID del recibo y solo las etiquetas
de fallos realmente vistos al contrastar MP4 y narración. Con dos Reels distintos
por defecto, `scripts/visual_feedback.py` añade un máximo de dos indicaciones
cortas a futuros prompts, según la escena y la frecuencia observada. Si no
caben en el modelo, se conserva la indicación original. La comparación
semántica se centra en la acción del storyboard, no en la estética que
se repite entre planos. No presentar esa comparación como verificación
anatómica. Mantener el respaldo y la duración, y revisar resultados reales
antes de afirmar una mejora.

### Cuando la persona importa

No eliminar al protagonista para evitar que el modelo falle. Si la voz cuenta
una acción humana que debe verse, declarar `storyboard.cast` y marcar a la
persona en `visible_cast`. Dejar la misma referencia concreta de aspecto y
ropa en cada plano donde aparece; no mencionar al personaje en un plano vacío.
Usar un cuerpo completo con aire alrededor, un plano medio intencionado,
una oclusión por un objeto real o un detalle anatómico conectado. Indicar ese
encuadre en `character_framing`. Separar una acción compleja por plano. El
control de estructura comprueba que las referencias no desaparezcan del
guion visual; solo la revisión del fotograma comprueba la anatomía, la
identidad y la posición reales. Si un plano falla visualmente, regenerar el
plano con la misma referencia y pose más sencilla antes de fijar sus imágenes.

Para un solo personaje declarado por plano, el generador conserva como
referencia el primer fotograma válido de ese personaje. Compara los planos
posteriores solo entre candidatos que ya encajen con la acción. La semejanza
visual ordena candidatos próximos; no certifica que sea la misma cara. En el
respaldo prueba como máximo dos candidatos en esos planos y mantiene la vía
normal si el modelo de comparación no está disponible. Este ajuste no usa
reconocimiento facial ni reemplaza la revisión del resultado.

## Prueba de gancho visible desde el primer fotograma (diciembre de 2026)

Mostrar un hecho imposible concreto del propio relato, legible sin sonido,
sobre la intro existente. No alterar voz, cierre, narración, imágenes del
relato, duración, portada ni horas por esta prueba. Archivo UMBRAL no entra.
La lista fija de Historias de prueba está en `learning/opening-hooks.json`;
fuera de esa lista se mantiene la intro habitual.

Controles: 11/12 y 13/12 a las 09:00; 13/12 y 15/12 a las 21:00.
Variantes: 12/12 y 15/12 a las 09:00; 11/12 y 14/12 a las 21:00.
Comparar métricas por Reel a 24 h, con tolerancia de 3 h, y por franja.
La primera lectura es el abandono antes de los tres segundos; comprobar después
tiempo visto, alcance y compartidos. Verificar el primer fotograma del MP4
oficial antes de clasificar una variante. Mantener nulos como no disponibles.
Este tamaño de muestra sirve para orientar una segunda prueba, no para
atribuir el crecimiento al gancho. No publique métricas privadas en este repo.
