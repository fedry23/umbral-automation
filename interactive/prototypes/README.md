# Prototipos 3D para El saco de dormir

El inicio aprobado como referencia de movimiento es la cremallera: el objeto se desplaza, cambia de estado y conserva el entorno. Zoom, parpadeos o deformaciones ligeras de una foto no sustituyen esa acción. Se pueden usar de apoyo, no como prueba de animación narrativa.

`action_3d.py` construye dos tomas originales sin recursos externos: cuerda de tres hebras que pasa de floja a tensa y cerrojo que se retrae entre guías fijas. La cámara no cambia. Son pruebas de estilo, no adelantan opciones ganadoras ni sustituyen el capítulo 2. La producción y los recibos de Instagram quedan intactos.

Con Blender 4.3/Cycles en CPU:
```sh
blender -b -t 4 --python interactive/prototypes/action_3d.py -- rope /tmp/umbral-rope full
blender -b -t 4 --python interactive/prototypes/action_3d.py -- bolt /tmp/umbral-bolt full
```
Cada comando crea 36 fotogramas a 12 fps de animación. `test` produce un fotograma para revisar encuadre. Para generalizar a los próximos capítulos, preparar una acción visible para cada plano clave e inspeccionar fotogramas al inicio, durante y al final. No utilizar el prototipo del cerrojo si el relato exige que permanezca inmóvil o se cierre. Mantener la mezcla musical tenue ya integrada.
