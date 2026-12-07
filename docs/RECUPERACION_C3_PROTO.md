# Rescate parcial y prototipo de recuperación exacta C3

## Rescate del servicio actual

Se observó que `/api/brain/snapshot?limit=1000` devuelve solo los 30 episodios más recientes aunque el contador total sea 34. La ruta pública `/api/brain/expertise?backend=C3&limit=1000` devolvió los **34 episodios, 34 lecciones y 34 contribuciones**, IDs de episodio 1–34. También se consultaron snapshot y evolution. Esas tres respuestas se guardaron en `results/pre_supabase_recovery_partial.json` y su copia comprimida `results/pre_supabase_recovery_partial.json.gz`.

SHA256 del `.gz`: `da0e14c31668ec69a5d0764e73a9f333de3af6d028cd4b8bfb35534dc6bcfb1e`. Este es un **rescate parcial de la API**: no contiene el archivo SQLite, pesos neuronales exactos, todos los datos de otras tablas, las credenciales ni todos los artefactos. Las solicitudes se hicieron en momentos diferentes; no es un snapshot transaccional. No llamar a este archivo backup exacto ni considerar la migración completa.

Se guardó una copia y se comprobó lectura/hash e idempotencia en PostgreSQL **local de pruebas**. La base local no es una copia fuera del entorno. Además se guardó la respuesta expertise íntegra en la tabla privada de Supabase `estudante_staging.checkpoints`, clave `C3-PARTIAL-EXPERTISE-001`: se comprobó hash `a41dab429491e1ea5b7aedd643c01f68dc84f80a709884ef3d5cac96887ab2f2`, 34 episodios, 34 lecciones y 34 contribuciones. No contiene la base ni los pesos. Para transferirla se usó temporalmente la extensión HTTP en el esquema privado; se eliminó después y se verificó que el checkpoint sigue accesible.

## Checkpoint exacto C3: prototipo local

`src/estudiante/persistence/checkpoint.py` exporta el SQLite C3 mediante SQLite backup API, matrices exactas C3, configuración, neuromoduladores y últimos riesgos. Incluye manifest con hashes; la restauración valida esos hashes y crea una base nueva sin sobrescribir. No guarda los otros backends, artefactos del workspace, trabajos ni secretos. Es exclusivamente para archivos de confianza: no abrir archivos arbitrarios de terceros. Para consistencia el servicio debe mantener sus bloqueos durante la captura y bloquear otras mutaciones. No hay un endpoint ni tarea de captura en el servicio desplegado.

`src/estudiante/persistence/postgres_checkpoint.py` implementa un almacén privado, de prueba, para checkpoints en PostgreSQL, con SHA256 e idempotencia. El esquema de staging remoto incluye la tabla protegida, pero no hay integración ejecutándose en producción ni checkpoints exactos subidos a Supabase. Existe un solo rescate parcial API, almacenado por operación manual a través del conector. El conector de Arena no suministra credenciales de ejecución al servidor de Render. No poner contraseñas o claves privadas en Git o el chat.

## Pruebas

- SQLite/estado C3 local: exportación y restauración preservaron arrays exactamente, episodios, configuración, neuromoduladores, riesgos y valencia. No se sobrescribe una base existente. Corrupción de archivo rechazada.
- PostgreSQL local: escribir y leer el rescate parcial preserva SHA256 y 34 episodios; reintento idempotente y colisiones detectadas.
- Supabase remoto: tabla `estudante_staging.checkpoints` creada y comprobada con RLS, sin lectura ni uso de esquema por `anon`, trigger de protección habilitado. Actualmente contiene el checkpoint **parcial** de expertise; no contiene ninguna captura exacta.
- Original CR7 v7.1 conserva SHA256 `57d6ed7e3746be59c7a17638fd51307ecc032c019a86e9065b30fca1c8c979c4`.

## Reconstrucción aislada del rescate parcial

`partial_recovery.py` crea una base SQLite nueva a partir de la respuesta pública de expertise. Se probó con los 34 episodios, 34 lecciones y 34 contribuciones y se compararon todos sus campos publicados. La base resultante es `results/rescate_c3_parcial_reconstruido.sqlite`; no sustituye la original: los vectores se recalculan, los metadatos de tareas se reconstruyen y faltan estado neural, arquitectura y otras tablas. Nunca colocarla en producción afirmando que es una restauración exacta.

`export_service_c3`/`restore_service_c3` se probaron contra una instancia local aislada, con la misma valencia y estado tras restaurar, sin reemplazar una base existente.

## Trabajo pendiente

1. Capturar el archivo SQLite y las matrices **del proceso activo de producción**, sin reiniciarlo, con un canal seguro; el endpoint de producción actual no lo ofrece. Si el servicio se reinicia antes, el estado en memoria se perderá y no se debe afirmar que se recuperó exactamente.
2. Diseñar integración transaccional de memoria, estado del núcleo y object storage, o un mecanismo duradero equivalente, con límites de tamaño, protección de secretos y control de acceso.
3. Configurar credenciales directamente como secretos del servidor y verificar un backup remoto y una restauración real en otro entorno. No activar un despliegue destructivo hasta tener una copia y rollback verificables.
4. Integrar la evidencia entre API/MCP y PostgreSQL. Ninguna de las piezas de prueba de este documento hace que los agentes externos vean automáticamente los checkpoints o propuestas de staging.
