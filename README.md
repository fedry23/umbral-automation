# UMBRAL

## Recuperación de turnos desde el 28 de diciembre de 2026

El control de publicación usa la hora de Madrid al ejecutarse. Si recibe una alarma de publicación adelantada o retrasada, puede solicitar la preparación desde las 05:30 o las 17:30 hasta el cierre de la franja. Esto respeta los 240 minutos disponibles para esperar al turno. El publicador oficial conserva sus propias ventanas y la salida a las 09:00 y 21:00. El control diurno de guiones sigue siendo solo editorial. Un informe editorial correcto jamás acredita una publicación.

Antes de solicitar la recuperación se comprueban fecha, relato, publicadores activos e intentos. Tras consultar los trabajos se vuelve a leer el árbol de main. Un árbol incompleto o una intención sobrevenida detiene la solicitud. Los reintentos de red de este control solo se aplican a lecturas. Comprobar el recibo con lectura de Meta y la hora local real para medir el retraso. Después de esperar, justo antes del intento persistente, el publicador vuelve a comprobar la versión interactiva y los rechazos visuales específicos de la franja.

Al auditar la cobertura 3D, una fecha ausente o duplicada da error. Solo se excluyen las franjas explícitas de Archivo. Los reintentos visuales de planos alternan encuadres con la misma acción y referencias del guion, sin modificar límites ni la puntuación exigida de la reserva.

## Producción desde el 21 de diciembre de 2026

Las Historias que llevan `editorial_protocol: scene-first-v1` abren con la frase original, un plano elegido y el subtítulo desde el primer fotograma. Después se presentan número y título y continúa el guion sin repetir la frase. Se mantienen los seis planos, el relato de 140–170 palabras y el cierre. La portada usa el plano de apertura. Las fechas ya preparadas con otra versión siguen siendo válidas según su propio contrato. Archivo conserva su montaje y contador independientes. Horas oficiales de Madrid, 09:00 y 21:00.

La guía de escritura y comprobación está en [creative_guidelines.md](creative_guidelines.md). El archivo de intercambio de texto conserva la cabecera numerada para que generación, reserva y publicación comprueben su identidad. Solo se reordena el texto validado al preparar la descripción final. La marca de control sigue en su propia línea. El código de auditoría distingue franjas y series.

La mezcla se mantiene en control tras el último turno preasignado del 20 de diciembre. El perfil anterior queda archivado para reproducir los paquetes ya preparados. No se presume que un cambio haya aumentado la audiencia. Para medir en privado, usar `scripts.growth_review.summarize(receipts, snapshots, hours=24)` con los recibos leídos de Instagram y capturas locales de Windsor. Admite también 72 y 168 horas. La ventana corresponde a la consulta, que puede tener retraso de proveedor. Agrupa por serie, turno, formato, apertura, mezcla y tramo de duración. Nunca subir las capturas, salidas ni métricas a este repositorio público.

Comprobar el catálogo futuro con `python -m scripts.editorial_preflight --reserve --strict`. El resultado indica disponibilidad de guiones. Los vídeos terminados requieren validación privada aparte. Para volver al formato convencional en un guion futuro sin preparar, elegir `fixed-v1` antes de generar, sin modificar reservas en curso, intentos ni recibos.

Las notas fechadas de operación más abajo describen revisiones anteriores. Para conocer el estado vigente, comprobar los workflows activos, recibos y preflight de Meta. No usar fechas históricas de credenciales para determinar la caducidad actual.

## Política editorial desde el 07/12/2026

Las **Historias** oficiales usan el guion completo de 140–170 palabras, al menos 35 segundos de narración y secciones separadas de intro y cierre, con voz e imagen de marca. El corte de 25–35 segundos solo se publica en **Archivo UMBRAL**. Se conservan las imágenes aprobadas, el storyboard, la voz habitual, la música, los horarios y la numeración. Un render viejo de una Historia corta se descarta antes de publicar y el publicador puede regenerar la versión completa por la ruta existente.

## Cinematic 5.0 — política de base del 28/11/2026

El propietario autorizó evaluar el formato con publicaciones reales, sin renderizar los tres pilotos por separado. Mantener los controles técnicos automáticos, las horas 09:00 y 21:00 Europe/Madrid, la numeración, las credenciales y la deduplicación. No publicar material que falle las comprobaciones técnicas.

Para cada futuro relato oficial, conservar la versión larga original en stories.json o stories_morning.json como respaldo, y añadir simultáneamente un corte cinematográfico original en cinematic5/scheduled.json con clave AAAA-MM-DD_09 o AAAA-MM-DD_21 y título idéntico al de la historia larga. Usar el contrato de scripts/cinematic5.py: format cinematic-5, episode_number 0 (se asigna el número oficial durante el render), gancho como primera frase de hasta diez palabras, 55–85 palabras, 3–8 escenas y storyboard con narración íntegra particionada, referencias de continuidad, localización, iluminación, emoción, encuadre, vestuario, personajes y objetos. Prompts concisos que no superen los límites de los modelos; portada de la primera escena; descripción específica sin marcas editoriales internas en el cuerpo. No reutilizar historias publicadas. Preparar con antelación ambos formatos. El render oficial intenta el nuevo corte y recurre al original si falla. No afirmar que se publicó Cinematic 5 sin revisar el archivo o recibo efectivo.

Los ocho primeros cortes (28/11–01/12) están registrados. Ampliar el índice al preparar nuevas fechas; si falta un corte o no coincide el título, se conserva el formato anterior, no se inventa una historia. El módulo cinematic5_learning.py compara observaciones a 24, 72 y 168 horas, por franja y brazo, con datos suficientes; registrar métricas reales sin confundir recomendaciones con cambios automáticos. Mantener marcas de deduplicación existentes hasta validar su sustitución en todas las rutas. No introducir nuevos horarios, servicios de pago ni automatizaciones paralelas.


## Estado técnico y operación (revisión 17/11/2026)

| Componente | Responsabilidad |
| --- | --- |
| `render.py`, `audio_engine.py`, `music_engine.py` | Voz, seis escenas, música y MP4; sin publicar |
| `scripts/brand_animation.py`, `brand_cards.py`, `thumbnail.py` | Animación original, previsualizaciones y portada |
| `scripts/stage_daily_reel.py`, `ensure_meta_compatible.py`, `wait_public_video.py` | Recuperación, validación y descarga pública comprobada |
| `scripts/publish_daily.py` | Token, contenedor, registro preventivo, publicación y verificación |
| `.github/actions/setup-render/action.yml` | Instalación común y cachés de pip/modelos públicos |
| `requirements-test.txt` | Pruebas offline sin descargar PyTorch, Kokoro ni modelos |
| `requirements.txt` | Runtime completo de generación, con versiones de voz conservadas |

**Operación diaria:** historia anticipada → generación 02:17 UTC → preparación
17:00–20:40 local → publicación 21:00 Europe/Madrid. Se conserva el respaldo
externo 06:20/18:20/21:20, DST y la protección frente a duplicados. Los workflows
de publicación comparten exclusión mutua. No se ejecuta código de publicación
desde el generador. Las pruebas antiguas fechadas no son rutas operativas.

**Optimización medida:** en la misma máquina, tres pasadas de ocho fotogramas:
mediana 1,745 s antes y 1,537 s después (~12 % menos en esa muestra). Los hashes
RGB coinciden exactamente. No es una estimación de aceleración del render completo.
Se reutilizan matrices, texturas y fuentes inmutables. No cambia `audio_engine.py`,
la voz, el ritmo, la resolución, FPS ni los pasos de difusión.

**Cachés:** pip por archivos de dependencias y pesos públicos Hugging Face por
sistema/versión. Se guarda solo `hub/`, no tokens ni credenciales. La primera
pasada sigue descargando; un cache miss no afecta la corrección. Las pruebas
rápidas usan solo cuatro dependencias; la generación completa prueba los modelos
reales. No se reduce la calidad para obtener velocidad.

**Publicación:** los workflows comprueban primero la ventana local
(05:00 para la sesión de mañana y 17:00 para la nocturna). Tras preparar el
contenedor se espera a la hora objetivo **sin dejar un intento persistido**.
Después de la espera y de verificar la fecha, el registro preventivo se guarda
en GitHub justo antes del POST irreversible; si ese registro falla, no se
publica nada. Se vuelve a consultar Meta inmediatamente antes del POST para
detectar duplicados. Las lecturas de Meta pueden reintentarse
hasta tres veces ante errores transitorios; las escrituras jamás se repiten a
ciegas. El token viaja como Bearer y se elimina de mensajes de error. El SHA-256
de Pages se calcula en bloques de 1 MiB, sin cargar todo el MP4; los archivos ya
confirmados no se descargan otra vez durante la espera de la portada.

**Validar cambios:** `python -m pip install -r requirements-test.txt` y
`python -m unittest discover -s tests -v`. Para render real, instalar
`requirements.txt`, FFmpeg, espeak-ng, fuentes DejaVu y libsndfile. La prueba de
voz offline sustituye únicamente la dependencia del modelo dentro del test;
el motor real y sus parámetros se conservan.

Los apartados siguientes conservan el historial y detalles de la puesta en marcha.
La hora exacta depende de servicios externos; un estado pendiente no equivale a
una publicación confirmada. No borrar `docs/pending` para forzar reintentos.


Generación gratuita en CPU de vídeo vertical 720×1280 con voz masculina española
Kokoro `em_alex`, velocidad 1,08, frases completas y subtítulos quemados. La voz
se sintetiza por frases enteras y conserva su prosodia: no se corta en cada
subtítulo, no introduce pausas arbitrarias y solo hay pausas breves al final
de las frases. Los subtítulos se distribuyen por duración de voz y longitud
de texto con detección de silencio; son estimaciones, no alineación fonética
exacta. Conviene revisar visualmente el resultado.
Se muestran como máximo dos líneas breves, con contorno y margen inferior de
235 px para dejar espacio a los controles. Los subtítulos ocupan una zona reducida;
conviene revisar visualmente cada vídeo antes de usarlo.

Las escenas de cada relato (cuatro en los antiguos y seis en los nuevos) se generan localmente con `stabilityai/sd-turbo`
(Diffusers, float32, CPU, cuatro pasos). No usa APIs de pago, claves ni GPU.
La primera ejecución descarga los modelos públicos de Hugging Face y necesita
Internet. La disponibilidad del proveedor puede hacer fallar una descarga; se
falla explícitamente en vez de sustituir las escenas por tarjetas de texto.
Revisar las condiciones de licencia de los modelos antes de distribuir contenido.
Las imágenes son generativas: los detalles y las caras pueden variar entre escenas.

La composición incorpora un zoom de cámara muy suave y una banda sonora original de terror compuesta por código: drones graves, cuerdas oscuras, melodía inquietante de piano/caja de música, ruido ambiental y pulsos lejanos. La pista está normalizada para oírse en móviles, sin tapar la voz. La música baja automáticamente durante la voz y sube ligeramente en los silencios, sin música ajena, bancos de audio ni servicios de pago.

## Episodios con intro, outro y miniatura de marca

Cada nuevo Reel de UMBRAL tiene tres tramos visuales **independientes**:

- **Intro:** escenario animado de arquitectura en perspectiva, puerta roja, niebla y partículas, con un umbral luminoso, número del episodio (fijo) y título; narrador con voz ~3 semitonos más grave.
- **Historia:** seis escenas AI originales del guion, con la **voz masculina habitual sin alterar**, subtítulos y música tétrica propia.
- **Outro:** pasillo animado azul-negro con puerta que gira hasta cerrarse, el cierre **«Has cruzado el umbral. Y ahora... no mires atrás»** y voz grave, distinta de la historia y de la intro.

El motor calcula los límites de audio exactos en `output/branding_timing.json` y superpone dos clips animados originales a los tramos de marca; las tarjetas PNG quedan como vistas previas de compatibilidad para que nunca aparezcan las ilustraciones del relato detrás de la intro o la outro.

Cada Reel recibe `output/cover.jpg` **JPEG RGB de 1080×1920**, basada en una escena del propio episodio y sobreimpresa con UMBRAL, número y título en la zona central legible también en la cuadrícula del perfil. El publicador diario recupera la portada desde los artefactos, valida JPEG y tamaño, copia MP4 y JPEG a GitHub Pages, comprueba SHA-256 de ambos archivos y envía `cover_url` a Meta en el contenedor REELS antes de publicar. Si falta una portada válida o se rechaza el contenedor, el flujo falla explícitamente en lugar de publicar a ciegas.

El generador hace un control final H.264, yuv420p, 9:16, 23–60 FPS y AAC a 48 kHz; el publicador conserva una reparación automática y segura de audio para material antiguo. No requiere API gráfica de pago ni imágenes ajenas.

`quality_gate.yml` valida en GitHub Actions sintaxis, portada, tarjetas, voz, formatos y duplicados sin conectar a Meta ni publicar. Las publicaciones ya realizadas **no se modifican retroactivamente** por estos cambios.

## Generar

En Ubuntu con Python 3.11:

```sh
sudo apt-get update
sudo apt-get install -y ffmpeg espeak-ng fonts-dejavu-core libsndfile1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python render.py
```

`UMBRAL_DATE=2026-11-15` selecciona de forma reproducible el primer relato.
`UMBRAL_SPEED` permite cambiar el ritmo (predeterminado 1,08).
Los tres relatos nuevos tienen 140–170 palabras; los veinte anteriores se
conservan íntegros en `stories.archive.json` para revisión y futuras ampliaciones.
Los relatos nuevos admiten seis descripciones de escenas para mayor dinamismo; los anteriores conservan cuatro.

El workflow valida un MP4 real en cada PR y admite ejecución manual. Su artefacto
incluye MP4 H.264/AAC, voz, música original, imágenes, subtítulos ASS, relato y descripción.
La comprobación usa ffprobe (dimensiones, pistas y duración) y decodifica el vídeo
completo con FFmpeg. La prueba unitaria de codificación usa imágenes y tono de
prueba; el paso posterior ejecuta los modelos reales sin esas sustituciones.
El tiempo depende del runner: las imágenes se procesan secuencialmente para
limitar la memoria. No se contratan servicios externos; Actions está sujeto a las
cuotas gratuitas y a la configuración de facturación de la cuenta.

## Generación diaria y publicación segura

`reel.yml` genera los vídeos y nunca publica Instagram: se han eliminado sus tres pasos heredados de publicación, que ya estaban desactivados. Su cron sigue a las 02:17 UTC, y también admite un disparo de respaldo por `push` limitado a `ops/generate-kick.txt`. La publicación real se realiza mediante el workflow INDEPENDIENTE `publish_daily.yml` y la API oficial de Meta (véase abajo). No se leen secretos de Meta durante la generación. El token del workflow de generación solo tiene lectura y checkout no conserva credenciales.

El relato del día siguiente se prepara por la tarde del día anterior. Los relatos destinados a la generación programada deben llevar `publish_date` con la fecha peninsular del día (`AAAA-MM-DD`) y el generador se detiene si falta el relato fechado. Se evita así publicar inadvertidamente una historia repetida. El workflow `reel.yml` genera el MP4 y sus artefactos: **nunca publica en Instagram**. `publish_daily.yml` lo recupera y publica mediante la API oficial de Meta a las 21:00 Europe/Madrid, comprobando fecha, formato, URL pública y duplicados. Cambiar `IG_PUBLISH_ENABLED` no activa publicación directa en el generador.


## Publicación puntual a las 21:00 (Meta API oficial)

El generador nocturno del Reel está programado a las **02:17 UTC**, con mucha
antelación. La publicación autónoma va en el workflow independiente
`.github/workflows/publish_daily.yml` y se activa solo cuando estén
configurados los permisos correspondientes.

- Preparación: 17:17 UTC, con respaldo a las 18:17 UTC. Se lanza **antes**
  de las 21:00 tanto en invierno como en verano. Los dos lanzamientos
  comparten bloqueo y un registro de publicación; no deben duplicar Reels.
- El workflow verifica un Reel generado hoy, la fecha del relato, el archivo
  H.264/AAC, los subtítulos y la música de fondo original. No utiliza
  vídeos de ayer ni historias sin fecha.
- Publica un MP4 **con nombre único por día** en GitHub Pages para que Meta
  lo descargue. Solicita explícitamente un build de GitHub Pages (los pushes con GITHUB_TOKEN no lanzan builds automáticos) y comprueba que la URL sirve exactamente el archivo generado
  (SHA-256), crea el contenedor con tiempo, espera el estado FINISHED y
  lanza la orden de publicación al llegar a las **21:00 Europe/Madrid**.
- Consulta los Reels recientes mediante Instagram Graph API, adjunta una
  marca de fecha única al pie de foto y guarda recibo en
  `docs/published/AAAA-MM-DD.json`. Nunca reintenta a ciegas una
  publicación ambigua. Si se supera la ventana puntual, aborta y avisa;
  no publica un Reel tarde.
- Se necesita la **API oficial de Instagram** y un token válido autorizado
  para publicar en @umbral.terror. No se usa un navegador ni un servicio
  de pago para publicar.

### Estado operativo desde el 16/11/2026

- **IG_ACCESS_TOKEN** está guardado en GitHub Actions Secrets. La prueba oficial
  de solo lectura confirmó @umbral.terror, acceso a la cuota de publicación,
  permiso `instagram_content_publish` y fecha de caducidad del token
  **15/01/2027** (UTC). No se guarda el valor del token en este repositorio.
- **La tarea anterior «UMBRAL · Publicar Reel diario» de ChatGPT está desactivada.**
- **Publicación oficial activada:** el workflow `publish_daily.yml` solo actúa
  en eventos programados; genera una única publicación diaria a las
  **21:00 Europe/Madrid**, si pasa todas las validaciones.
- **Parada de emergencia:** configura la variable de Actions
  `UMBRAL_META_PUBLISH_ENABLED` al valor `false`. Si no está definida,
  el sistema permanece activo. También puedes deshabilitar el workflow desde
  la pestaña Actions de GitHub.
- **No publicar vídeos de prueba:** la ruta `workflow_dispatch` no autoriza
  publicaciones y la generación `reel.yml` mantiene sus pasos directos
  de Instagram bloqueados.
- La primera publicación 100 % desatendida aún debe **verificarse**: el token
  pasó validación de lectura, pero no se ha probado un POST autónomo completo.

### Mantenimiento y precauciones

- El nuevo token de Meta caduca el **15 de enero de 2027**. Renovarlo con
  antelación, actualizar el Secret de GitHub y ejecutar la validación de solo
  lectura. Sin renovación, los Reels dejarían de publicarse.
- Después de las 21:20 Europe/Madrid, la tarea ChatGPT de **verificación**,
  que no publica nada, comprueba el resultado y puede avisar de fallos.
- Antes de publicar, el workflow comprueba fecha del relato, formato de vídeo,
  música, identidad del archivo servido por Pages, procesamiento de Meta,
  y posibles duplicados mediante el registro y los medios de Instagram.
- No se puede garantizar precisión absoluta al segundo: GitHub puede
  retrasar o descartar ejecuciones cron y Meta puede tardar en mostrar el Reel.
  La preparación anticipada reduce el riesgo. Si no está listo a tiempo,
  la publicación se detiene en lugar de salir tarde.

La publicación directa heredada se ha eliminado de `reel.yml`.

## Respaldo contra omisiones del cron de GitHub (desde 16/11/2026)

Los horarios `schedule` pueden retrasarse u omitirse. Para no depender de ellos como única vía, ambos workflows permiten un disparo `push` limitado a su propio archivo `ops/*-kick.txt` en `main`:

- `reel.yml`: `ops/generate-kick.txt` (no publica en Instagram).
- `publish_daily.yml`: `ops/publish-kick.txt` (prepara el contenedor y espera hasta las 21:00 locales; nunca publica tarde).

La automatización ChatGPT existente **UMBRAL · Respaldos y verificación** comprueba a las **06:20** si falta la generación del día, a las **18:20** si falta el arranque del publicador y a las **21:20** si consta un recibo de publicación (siempre hora Europe/Madrid). Solo modifica el archivo disparador correspondiente cuando faltan sus requisitos. No se deben activar publicaciones alternativas ni repetir Reels a ciegas. El recibo `docs/published/AAAA-MM-DD.json` y la consulta a Instagram son la protección contra duplicados.

El 16/11/2026 se verificó con un push de prueba que `publish_daily.yml` arranca y respeta la guarda que impide publicar después de las 20:40 si no estaba preparado. También se comprobó el arranque del generador por push; la ejecución completa y la primera publicación autónoma deben seguir validándose a partir de sus runs y recibos reales.


## Actualización cinematográfica (16/11/2026)

`scripts/brand_animation.py` renderiza fotogramas originales a 24 FPS: geometría
proyectada desde una cámara móvil, hojas de puerta con giro independiente,
niebla multicapa, partículas, reflejos y tipografía con aparición gradual.
Intro roja y outro azul se generan sin utilizar imágenes del relato. Es CGI
procedural en CPU, no vídeo generativo fotorrealista. La duración proviene del
WAV real: no hay cortes de voz. `audio_engine.py` permanece sin modificaciones.
Los dos clips se guardan en `output/branding/`; el MP4 final mantiene 720×1280,
H.264 yuv420p, AAC 48 kHz. La música agrega aire/bisagra sintetizados discretos.

La publicación utiliza una portada JPEG distinta por episodio. Se comprueba
su descarga exacta desde Pages antes de enviar `cover_url`. Tras publicar se
consulta el medio por ID, `permalink`, tipo REELS y `thumbnail_url`; la imagen
que devuelve Meta se compara con la portada local tras normalizar tamaño y
recorte. Una discrepancia queda registrada como fallo de verificación y NO
provoca una segunda publicación. El recibo se conserva aunque falle esa lectura.

Antes del POST irreversible, el publicador guarda y sube un intento en
`docs/pending/`. Un intento sin resolver bloquea otro POST incluso tras reiniciar
el runner. Los recibos están en `docs/published/`; no borrar un intento para
reintentar sin consultar antes los medios y el contenedor en Meta. El token,
la identidad y el permiso de publicación se revisan antes de crear el contenedor;
se avisa al quedar menos de diez días y se bloquea si queda menos de un día.
Los fallos quedan en Actions y los recibos/diagnóstico se conservan como artefactos.
La tarea externa de las 21:20 comunica la ausencia de confirmación.

Prueba extraordinaria única: episodio 6 «La luz del rellano», separado de la
cola diaria. `cinematic_test.yml` solo renderiza. `cinematic_publish.yml` requiere
un push a `ops/cinematic-publish.json` que identifique el run exitoso revisado y
la fecha autorizada. Usa el mismo bloqueo de concurrencia que el publicador diario,
recibo `test-cinematic-episode-6.json` e intento persistente exclusivo. No tiene cron
ni autorización para otros episodios. No reutilizar el disparador de la prueba 4.
El episodio 5 conserva su fecha 17/11; la numeración identifica episodios y no
implica que una prueba extraordinaria se publique en orden cronológico.

La preparación diaria, verano/invierno y respaldos se mantienen. GitHub/Meta
pueden retrasarse: pasada la ventana se aborta, se informa y no se publica tarde.
La nueva prueba y sus comprobaciones se documentarán con IDs reales al terminar.


### Revisión del 17/11/2026

El render de prueba 43963282111 terminó correctamente (68,67 s de vídeo),
pero la inspección visual detectó que los prompts largos repetían el ambiente
al principio y perdían acciones específicas por el límite de texto del modelo.
El generador ahora prioriza la acción y las seis escenas del episodio 6 usan
prompts breves. La tarea editorial incorpora el mismo límite para relatos nuevos.
Se solicita un render nuevo antes de publicar; el render anterior no se publicó.

Dos ejecuciones retrasadas del publicador, 43990600566 y 43998945222, llegaron
de madrugada del 17/11 y abortaron antes de Meta por falta del vídeo de ese día.
La guarda admite ahora preparación solo de 17:00 a 20:40 Europe/Madrid y evita
que un cron del día anterior intente preparar una publicación de madrugada.
La hora objetivo permanece en 21:00 y los cron y respaldos no se alteran.

## Historias con encuesta nativa

El estreno de «El saco de dormir» se adelanta a la noche del 20 de diciembre de 2026 como edición especial. La entrega usa el mismo bloqueo de cuenta y publicador, con el registro independiente estreno-el-saco-1. El primer capítulo explica el voto en voz, pantalla y descripción. En los capítulos interactivos la intro lleva la voz grave y la narración lleva la voz natural, incluida la primera frase. El cierre conserva su voz. Los capítulos segundo y tercero mantienen los días 25 y 29 a las 21 h de Madrid. El 21 por la noche queda «El botón de nácar» en el catálogo ordinario. Las dos primeras partes ofrecen opciones en la encuesta de la descripción del Reel. El cierre incluye la elección y el lugar donde votar. Cada continuación muestra la consecuencia, la opción y si hubo sorteo. El final ya no pide votos.

El [publicador de Meta](https://developers.facebook.com/docs/instagram-platform/changelog/) usa Facebook Login. Se añade el parámetro `poll_attachment` únicamente a los capítulos con dos opciones. Tras registrar el ID publicado se vuelve a leer la encuesta. Un fallo del complemento o de la lectura nunca autoriza otro envío. Se conserva el bloqueo de la cuenta.

El trabajo `select-chapter` del flujo técnico consulta por GET la encuesta del ID confirmado. Espera al vencimiento real más dos minutos, verifica las etiquetas en orden, el total y los porcentajes. Decide por mayoría. En un empate comprobado, incluso sin votos, elige con igual probabilidad entre A y B. La primera decisión guardada es definitiva. Solo persiste la ruta y el método junto al guion y al corte en el mismo commit. Ningún recuento privado ni votante se incorpora al repositorio.

Antes de la generación de las 02:17 UTC hay un límite a las 01:55 UTC. Si no existen datos válidos o ha cambiado la reserva, se mantiene el relato independiente y se debe revisar la continuidad. Las franjas con intento o recibo están protegidas. Un fallo del servicio, una encuesta abierta o un total que falta jamás equivalen a cero votos. Las elecciones y los cuatro finales se comprueban sin red con `python -m unittest discover -s tests -p test_interactive.py`.
