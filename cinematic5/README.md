> **Producción desde el 07/12/2026:** el corte corto oficial queda reservado a Archivo UMBRAL. Las Historias usan su versión completa con intro y cierre; los cortes breves de Historias se conservan para revisión interna.

# Cinematic 5.0 — operación y mantenimiento

## Estructura

- policy.json: interruptor editorial versionado. enabled=false devuelve la selección al sistema anterior.
- scheduled.json: cortes originales por fecha civil y franja (AAAA-MM-DD_09 o AAAA-MM-DD_21).
- pilots.json: tres guiones históricos de desarrollo; no forman parte de la cola oficial.
- scripts/cinematic5_policy.py: selección compartida y lectura del índice, sin red ni credenciales.
- scripts/cinematic5.py: render de cortes cortos, validación y empaquetado compatible.
- scripts/cinematic5_learning.py: comparación descriptiva a igual antigüedad; no aplica cambios automáticamente.
- render.py: intento cinematográfico cuando hay corte autorizado; recuperación del relato largo.
- scripts/umbral3_rollout.py: evita que la ruta V3.1 sustituya una fecha/franja cinematográfica.
- scripts/stage_daily_reel.py y stage_morning_reel.py: verifican índice, fecha, título y formato antes de entregar a Meta.
- scripts/publish_daily.py y reconcile_publications.py: conservan la protección de duplicados y registran render_format cuando está confirmado.

## Operación

1. Preparar versiones larga y corta juntas con antelación.
2. Mantener el número de episodio real asignado por la ruta oficial; episode_number=0 en el corte es sólo un marcador interno.
3. No reescribir fechas que ya tengan un intento persistido o recibo oficial.
4. Si el render corto no pasa las comprobaciones, conservar el original largo; nunca etiquetar ese respaldo como Cinematic 5.
5. En caso de incidente, desactivar policy.json para nuevas preparaciones y recuperar con los workflows existentes. Nunca borrar docs/pending ni repetir un POST de resultado ambiguo.
6. Confirmar el formato y la publicación mediante docs/published; la aprobación artística no se deduce de la validación técnica.
7. Mantener los horarios y las marcas de deduplicación del sistema existente. La retirada de estas marcas exige una migración coordinada y no se realiza durante este lanzamiento.
8. Medir a 24, 72 y 168 horas cuando haya observaciones reales; no inventar instantáneas pasadas ni mezclar el formato largo con el corto.

Cobertura inicial: 28/11/2026–01/12/2026, ambas franjas. Después de esa fecha, hay que ampliar scheduled.json junto a los nuevos relatos. No se garantiza el primer estreno hasta recibir un recibo real. Se mantiene la decisión del propietario de evaluar creativamente en publicaciones reales, sin renderizar pilotos adicionales.

### Ilustraciones verificadas para Historias

Para una Historia que tenga imágenes revisadas, registra un pack de nombre
fijo en `scripts/archive_art.py` y adjunta el manifiesto con título, lista
exacta de escenas y SHA-256 de cada JPEG vertical en `cinematic5/assets`. El
mismo pack se usa para corte y respaldo cuando ambos describen el mismo
plano. El render no sustituye un pack por imágenes al azar. Las imágenes
pueden tener procedencia generativa, pero se revisan una por una antes de
fijarlas. La primera Historia cubierta es «La butaca diecisiete».

### Voz original y ambiente de suspense

El render programado usa la voz original de UMBRAL (Kokoro, `em_alex`) con
su tono grave habitual. Piper queda como opción local de diagnóstico: preparar
sus dependencias y pesos verificados antes de usar `UMBRAL_VOICE_PROFILE=piper`.
Si no está disponible o falla, se repite la pieza completa con Kokoro, sin
mezclar voces.
El MP4 conserva los tiempos de la voz real en los subtítulos. La pista
`umbral-dread-v1` es original y sintetizada: capas graves desafinadas,
disonancias lentas y texturas metálicas. Baja aproximadamente 6 dB bajo
la locución y sube con suavidad en pausas. Los perfiles de audio quedan
registrados en el artefacto de generación.

### Reserva de Reels terminados

`scripts.finished_reserve` cuenta únicamente paquetes con vídeo, portada,
subtítulos, descripción, marcas y revisión automática de planos. Los ZIP
privados se verifican byte a byte; los guiones y los candidatos solo visuales
no cuentan. El mismo workflow de almacenamiento repone hasta una pieza por
franja cada día. Un arranque explícito puede preparar los siete días, sin
publicar anticipadamente ni entregar material a un artefacto público.

El número de reserva es una previsión por serie. Al llegar la hora, el flujo
oficial vuelve a comprobar recibos, fecha, número, guion, corte y perfil
audiovisual. Un paquete distinto no se reutiliza; quedan disponibles los
publicadores de respaldo y sus protecciones. Un plano no semánticamente
válido no entra en esta reserva: solo se intenta corregir ese plano, con
hasta dos intentos extra por plano rechazado y ocho por vídeo. Una criba automática no es una
certificación humana de anatomía o continuidad.

### Rechazos visuales específicos

Si una revisión comprueba un defecto real en un MP4, registrar en
`ops/visual-holds.json` su fecha, franja, SHA-256 de los bytes del MP4,
motivo y, cuando existan, IDs de run y artefacto. Hacerlo en main antes
de que el publicador recupere el candidato. Los dos stagers comprueban
el rechazo antes de copiar el MP4 y prueban el siguiente artefacto
válido o usan la recuperación local existente. La reserva privada y la
finalización de imágenes también comprueban el hash. Un paquete privado
inmutable retenido no se cuenta como listo ni se sobrescribe: corregir el
plan para una nueva clave o utilizar los caminos oficiales existentes.
No se bloquea una fecha completa ni se exige aprobación manual de cada
vídeo. Un rechazo registrado después de publicar es solo evidencia
histórica: nunca tocar el recibo, borrar el Reel ni repetirlo.
