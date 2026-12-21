# Animación 3D dentro de las Historias

Cada entrada aprobada liga una acción física original a un título, un plano y una frase del relato. Un objeto se desplaza, cambia de estado o interactúa con su entorno. No cuentan el zoom de cámara, parpadeos sobre una foto ni una textura deformada sin acción reconocible. El montaje conserva el resto de los seis planos, la voz, los subtítulos y la numeración. Las Historias con inserto usan la mezcla de suspense más audible ya comprobada en el ejemplo 3D.

Los clips silenciosos en `assets/` tienen modelos e iluminación originales. Se insertan en el momento en que se oye la frase, dentro del plano aprobado. El render también exporta de cada toma un GIF independiente, sin sonido, y un registro con los hashes del MP4 final, de sus GIFs y de los originales 3D. Si falta o no coincide un elemento en el artefacto, el publicador normal lo descarta y usa sus mecanismos de regeneración existentes. Las reservas exactas incorporan las mismas piezas. No se toca Instagram directamente ni se añade un publicador o cron.

## Ampliar la siguiente reserva

1. Escoge al menos una acción decisiva, visible y narrada que se pueda animar para cada nueva Historia; una segunda cuando aporte algo distinto. No alteres un capítulo ya publicado ni el resultado de una encuesta.
2. Fabrica el plano con herramientas gratuitas, idealmente Blender (modelos/poses/luz reales) o una animación procedural original. Renderiza a 720×1280 H.264, yuv420p, no audio, entre 1,5 y 4 s. Comprueba visualmente el inicio, el movimiento y el final. El GIF se exporta automáticamente.
3. En `index.json` registra `version: 1` y la lista `clips` por título: índice de plano del 1 al 6, texto exacto de `action`, `cue` literal del plano o de la apertura, `asset` y `sha256`. La marca `anchor` es la fracción de la animación que coincide con la frase y tiene un valor predeterminado de 0,22. No asignes la misma animación a dos guiones. Mantén los casos A/B y finales como rutas propias.
4. Ejecuta `python -m scripts.story_motion --from AAAA-MM-DD --to AAAA-MM-DD` y los tests. Comprueba el MP4 y los GIFs de la generación real; la cobertura del índice no es una publicación confirmada. Si el calendario prevé una ruta reservada pendiente de votos, mantén las variantes listas y deja decidir únicamente al flujo existente.

El índice 3D no modifica Archivo UMBRAL ni convierte sus cortes de 25–35 segundos en Historias. El Reel de estreno ya publicado no se remonta.

## Revisión del 21 de diciembre de 2026

Las 19 historias tienen 27 tomas distintas. Se conservaron nueve originales sin recodificación y se revisaron diez. Ocho segundas acciones amplían el relato. El registro `editorial_21_29dec.json` identifica la escena de Blender y el archivo de cada toma. Los números de la tabla son los planos del guion.

| Historia o ruta posible | Acción revisada o conservada | Segunda acción |
| --- | --- | --- |
| La baldosa del vestíbulo | 2. Cae la fila por tramos y queda el hueco | 3. La pared avanza respecto al mostrador fijo |
| El botón de nácar | 1. Rebota y gira sobre el tambor hasta asentarse | 5. Sube el agua y aparece el corazón en el vaho |
| La cortina del fotomatón | 1. Sale la tira por la ranura | 3. Caen las monedas y se separan |
| El perro de los azulejos | 4. El perro avanza moviendo las patas | |
| El asiento del velatorio | 2. Giro corto de las sillas, conservado | |
| La ventosa de la estrella | 2. Cae la estrella y queda su reflejo, conservado | 5. La llave gira sin arrastrar la cerradura |
| La silla plegable | 2. Se despliega la silla, conservado | 5. Sale la goma roja bajo la puerta |
| La bayeta de las marcas | 6. La bayeta se desplaza por el cristal y se pliega una esquina | |
| La arandela de cobre | 3. Oscila el gancho, conservado | |
| El teléfono de la curva | 6. El móvil vibra hasta el freno de mano | |
| Tres golpes en el cristal | 4. La luna de madera oscila del cordón | |
| El molde de escayola | 5. La llave cae en el plato, conservado | 3. Las gotas caen y se disipan las ondas |
| El último probador | 3. Se abre la cortina y aparece la etiqueta, conservado | |
| A · El grito del refugio | 4. El anillo golpea tres veces la madera | |
| B · La nieve de agosto | 5. Se tensa la cuerda, conservado | 1. Los copos salen hacia arriba |
| AA · Al otro lado de la costura | 6. Avanza la cremallera, conservado | 4. Se deshace la costura y cae el hilo verde |
| AB · La habitación que respiraba | 1. Se cierra el cerrojo, conservado | |
| BA · El hueco bajo la cama | 4. La navaja corta la cuerda y se separan los cabos | |
| BB · El segundo guante | 4. La puerta gira sobre la bisagra y deja ver los nudos | |

### Reproducir un plano revisado

Desde la raíz, con Blender 4.3 y FFmpeg, para el botón se ejecuta lo siguiente.

```sh
mkdir -p /tmp/umbral-frames
blender -b -t 7 -noaudio --python-exit-code 1 -P story_motion/blender_21dec.py -- button /tmp/umbral-frames layers
python3 story_motion/plates.py button /tmp/umbral-frames /tmp/boton-nacar.mp4
```

Usa `blender_21dec.py` para `tile`, `wall` y `button`. Las escenas revisadas de las ramas usan `blender_routes.py`. Las demás usan `blender_collection.py`. Los pases de Cycles a 12 poses por segundo usan 360 × 640 o 288 × 512. FFmpeg compone los objetos y sus sombras sobre la misma cámara, filtra el ruido y escala a 720 × 1280 y 24 fps. Las nueve tomas conservadas siguen usando sus archivos originales. Solo se versionan las fuentes y los clips silenciosos de producción.

### Sincronía y control

El montaje estima el comienzo de la frase dentro del subtítulo de la voz. La estimación vuelve a empezar al cambiar de subtítulo para respetar pausas. Las aperturas se ajustan antes del título. El GIF de 288 × 512 repite la acción con la velocidad del montaje, sin los tiempos de espera previos y posteriores. Los dos planos del vestíbulo mantienen el estado inicial y final de cada encuadre hasta el corte. Así se evita que se reconstruya el suelo. En las tomas que usan el tercio inferior se sube el texto del plano completo.

Se abrieron los 19 originales y se inspeccionaron el inicio, la acción y el final de los 27 GIF y sus clips. Para el vestíbulo se usaron la pista de audio de la generación y los tiempos reconstruidos a partir de sus subtítulos. Para los demás se ensayaron tiempos controlados. La alineación verbal es aproximada y la comprobación de cada voz definitiva queda ligada a la generación de su Reel. Se mantiene la intro grave y la narración natural de la serie interactiva con su cierre original.

El preflight del 21 al 27 cubre 14 franjas, incluidas las dos de Archivo. Del 22 al 28 cubre 12 de 14. Faltan ambos guiones del 28. El índice de animación solo cuenta los títulos existentes. Las seis ramas son alternativas y la reserva del 29 no sustituye las franjas sin guion. Los artefactos anteriores con identidades distintas deben volver a generarse por la ruta existente antes de un envío elegible. No se repite ningún envío por esta revisión.
