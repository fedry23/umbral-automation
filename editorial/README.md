# Motor editorial autónomo (causal-v1)

El Centro de control existente actúa como modelo de redacción (la IA de ChatGPT
que ya ejecuta la tarea). No se llama a una API de pago, no se usa un token nuevo
y no hay otro cron. El compilador es deliberadamente determinista y no es una
IA generativa independiente. Si el agente no dispone de tiempo, herramientas o
conexión, informa de la franja pendiente y no altera producción.

## Ejecución editorial

1. Leer main, instrucciones y catálogos, archivo histórico, reservas interactivas,
   Archivo, mejora editorial y políticas. Obtener árbol íntegro, runs y PR
   abiertos; comprobar recibos, intentos y ediciones activas de cada franja,
   nunca escribir si la lectura es incierta. No tocar las fechas de hoy o anteriores.
2. En un checkout o snapshot aislado ejecutar `python -m scripts.editorial_engine`.
   "missing" es hueco; "conflict" exige revisión, no reparación automática;
   "archive_review" exige fuentes reales y la vía editorial de Archivo.
3. La IA del Centro de control escribe una propuesta original JSON siguiendo los
   ejemplos de editorial/drafts. Cada uno de seis beats tiene una causa y efecto
   concretos, unidos literalmente al siguiente, y un fragmento largo y breve
   que cuentan el mismo hecho completo. Secuencia: anomalía, pista, prueba,
   consecuencia, decisión y desenlace. La pista vuelve en el final, que no
   introduce poderes o explicaciones nuevas. Releer ambas narraciones en voz alta,
   comprobar qué sabe el protagonista, eliminar contradicciones y acciones sin motivo.
   No reutilizar premisas, comparar catálogos, revisar las recomendaciones
   verificadas sin copiar datos privados a GitHub.
4. Redactar cada action como una sola acción observable en inglés; cámara
   concreta; objeto y lugar con anclas inmutables de forma, color y material
   (no incluir estados variables en ellas). No pedir cuerpos o manos si no
   son indispensables. Evitar collage, texto, prompts de ambiente sin acción y
   acciones imposibles de visualizar. Usar pocos elementos y detalle concreto.
   Generar una toma 3D original de una frase del plano (no zoom); el ejemplo
   story_motion/blender_editorial.py muestra seis mecanismos. Para futuras
   tomas, modelar geometría/materiales específicos y guardar el fuente.
   Renderizar a 720x1280 H.264 yuv420p silencioso, 1,5–4 s, visualizar el inicio,
   centro y final. No reutilizar bytes ni inventar hashes. El flujo oficial
   exporta el GIF independiente; se puede previsualizar localmente sin publicar.
5. Con el clip en story_motion/assets, ejecutar
   `python -m scripts.editorial_engine --slot AAAA-MM-DD_09 --draft propuesta.json`
   (o _21). El motor construye largo/corto, anclas, semillas y manifiesto 3D,
   rechaza títulos repetidos y solapamiento textual, valida estructura y hace
   rollback local ante errores. No es una aprobación semántica ni visual plena.
   Ejecutar también editorial_preflight y story_motion para las nuevas fechas.
6. Releer main y revalidar ausencia de estados protegidos; commit atómico por
   franja con largo, corte, índice y asset, sin force. Ante conflicto, repetir
   sobre la nueva base; no recuperar versiones antiguas de catálogos.
   Verificar en GitHub. Mantener el mínimo de 14 franjas D+1 a D+7.
   Las reservas interactivas y Archivo se mantienen mediante su flujo autorizado,
   no se crean votos o datos factuales con el generador de ficción.

## Fidelidad

Los clips 3D son planos de acción propios, no recreaciones de personas reales.
El nuevo perfil de autoría conserva un objeto canónico en ambas versiones.
La selección CLIP existente compara acciones; causal-v1 añade el objeto concreto
a los objetivos y usa similitud de apariencia del objeto como desempate de
candidatos con margen positivo. CLIP no garantiza anatomía ni continuidad:
la similitud es de fotograma completo y no una prueba de identidad. No se
modifican los bloqueos, política de publicación, modelos de difusión, costes,
intentos ni recibos. Los Reels finales se verifican en el flujo habitual.
