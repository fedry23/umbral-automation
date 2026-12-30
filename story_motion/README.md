# Animación 3D dentro de las Historias

Cada entrada aprobada liga una acción física original a un título, un plano y una frase del relato. Un objeto se desplaza, cambia de estado o interactúa con su entorno. No cuentan el zoom de cámara, parpadeos sobre una foto ni una textura deformada sin acción reconocible. El montaje conserva el resto de los seis planos, la voz, los subtítulos y la numeración. Las Historias con inserto usan la mezcla de suspense más audible ya comprobada en el ejemplo 3D.

Los clips silenciosos en `assets/` tienen modelos e iluminación originales. Se insertan en el momento en que se oye la frase, dentro del plano aprobado. El render también exporta de cada toma un GIF independiente, sin sonido, y un registro con los hashes del MP4 final, de sus GIFs y de los originales 3D. Si falta o no coincide un elemento en el artefacto, el publicador normal lo descarta y usa sus mecanismos de regeneración existentes. Las reservas exactas incorporan las mismas piezas. No se toca Instagram directamente ni se añade un publicador o cron.

## Ampliar la siguiente reserva

1. Escoge al menos una acción decisiva, visible y narrada que se pueda animar para cada nueva Historia; una segunda cuando aporte algo distinto. No alteres un capítulo ya publicado ni el resultado de una encuesta.
2. Fabrica el plano con herramientas gratuitas, idealmente Blender (modelos/poses/luz reales) o una animación procedural original. Renderiza a 720×1280 H.264, yuv420p, no audio, entre 1,5 y 4 s. Comprueba visualmente el inicio, el movimiento y el final. El GIF se exporta automáticamente.
3. En `index.json` registra `version: 1` y la lista `clips` por título: índice de plano del 1 al 6, texto exacto de `action`, `cue` literal narrado después de la cabecera, `asset` y `sha256`. No asignes la misma animación a dos guiones. Mantén los casos A/B y finales como rutas propias.
4. Ejecuta `python -m scripts.story_motion --from AAAA-MM-DD --to AAAA-MM-DD` y los tests. Comprueba el MP4 y los GIFs de la generación real; la cobertura del índice no es una publicación confirmada. Si el calendario prevé una ruta reservada pendiente de votos, mantén las variantes listas y deja decidir únicamente al flujo existente.

El índice 3D no modifica Archivo UMBRAL ni convierte sus cortes de 25–35 segundos en Historias. El Reel de estreno ya publicado no se remonta.

## Reservas que desplaza una votación

`interactive/reserved-fallbacks.json` conserva íntegramente los relatos y cortes independientes previstos como respaldo de las continuaciones. No es un catálogo de publicación. La prueba verifica sus huellas contra el plan y sus clips contra el storyboard, también cuando el título ya no está en la cola. Las nuevas series deben guardar sus pares de reserva antes de aceptar votos.

## Reserva 28 de diciembre a 1 de enero

Ocho acciones nuevas, originales, realizadas con geometría animada y cámara fija:
tapón que se desenrosca, polea que recoge cinta, ficha que rebota dos veces,
arena que asciende, esponja que se hincha, péndulo con agujas fijas, carrete
que suelta hilo y plomada que se inclina. Fuente: `blender_25dec.py` (Blender
4.3, 28 fotogramas a 12 fps, Cycles), codificados a 720×1280 H.264 / 24 fps
sin audio. El render oficial exporta sus GIF mediante `scripts/story_motion.py`.
No son vídeos completos de Historia: la sincronización definitiva requiere
la locución real y la validación del paquete oficial.

## Iluminación y acción del 31 de diciembre al 4 de enero

Los diez insertos `nocturno-*.mp4` conservan la frase y el plano que disparan
el movimiento. La cámara permanece fija. Blender calcula luces laterales,
sombras y reflejos en las piezas animadas. Los modelos disponibles son
`esponja`, `pendulo`, `carrete`, `plomada`, `bookend`, `lever`, `wedge`,
`shutter`, `drawer` y `roller`. Ejemplo para revisar la esponja en local con
Blender y FFmpeg desde la raíz del repositorio.

```bash
blender -b -t 4 --python-exit-code 1 -P story_motion/blender_nocturno.py -- esponja /tmp/renders full
ffmpeg -framerate 12 -i /tmp/renders/esponja/%04d.png \
  -vf "format=yuv444p,hqdn3d=7:5:7:5,scale=720:1280:flags=lanczos,setsar=1,fps=24,format=yuv420p" \
  -an -c:v libx264 -preset medium -crf 21 -movflags +faststart -threads 3 /tmp/nocturno-esponja.mp4
```

La opción `preview` genera solo los fotogramas 1, 14 y 28. La opción `full`
genera los 28. Verifica cada movimiento y su encuadre antes de actualizar
el archivo y su SHA-256 en el índice. La publicación usa los clips ya
codificados. No necesita ejecutar Blender.
