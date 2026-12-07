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

## Ronda posterior: ensayo integral local

Se consultó Estudiante antes de actuar. Riesgo heurístico devuelto: `0.5374298453`; no es una probabilidad calibrada ni una verificación.

Se añadió `postgres_c3.py` y se probó en un PostgreSQL local real: capturar C3, almacenar el archivo en tabla staging, cerrar la instancia local y restaurar a otra raíz vacía. Se compararon bit a bit las seis matrices, además de episodio, configuración, neuromodulación y último riesgo. Se rechazaron copia parcial como checkpoint exacto y restauración sobre una base existente. Los archivos ZIP ahora tienen fecha fija para que un reintento sin cambios mantenga el mismo hash incluso después de más de 2 segundos. No es replicación continua ni un respaldo del proceso online.

El conjunto completo ejecutado localmente: **83 pruebas aprobadas**; los avisos de Brian2 sobre objetos sin incluir en red fueron advertencias, no fallos. Se registró en Estudiante el episodio #35 `C3-PG-CHECKPOINT-LOCAL-ROUNDTRIP-001`, como hipótesis/no verificado; su evidencia se refiere al ensayo local, no a producción. El respaldo remoto inicial de 34 registros no lo incluye; se guardó una copia separada del registro #35 en `estudante_staging.experiment_events`. No es un snapshot transaccional ni backup completo de la base.

**Pendiente:** proporcionar al proceso de producción un canal seguro de captura y al futuro proceso credenciales privadas de PostgreSQL, con un plan de continuidad. El servicio desplegado aún no incorpora este código; desplegar ahora destruiría el estado efímero del proceso actual. No es posible afirmar que se haya capturado sus pesos exactos.

## Evidencia nueva (2026-12-07): el despliegue volvió a borrar la memoria

Al publicar el commit `a64876b` (CR7 v7.2), Render reinició el servicio y el cerebro volvió a 0 episodios. Se restauraron a mano los 35 registros del archivo `results/c3_expertise_after_roundtrip.json` (reenviados como no verificados, con `external_id` `CR7-RESTORE-C3-001..035`) y se volvió a enseñar el experimento v7.2. Estado posterior comprobado por API: **36 episodios, 36 lecciones, 36 contribuciones**, con `CR7-V7.2-ANATOMY-ITER1-001` presente.

Este incidente es la demostración práctica del riesgo ya documentado: mientras la API use SQLite efímero, cualquier despliegue o spin-down elimina lo aprendido. La restauración fue manual, no transaccional y no incluye pesos neuronales originales; el núcleo se reconstruyó (2000 KC base). No es persistencia online.

Acciones pendientes inalteradas: integrar el almacén PostgreSQL en la API, configurar la credencial en Render, probar reinicio real con datos y solo entonces declarar persistencia.

## Incidente 2026-12-07 (segundo): la restauración nunca podía ejecutarse

Tras registrar `I2S-METHOD-001`, `/api/brain/expertise` devolvió **episodio 1**: el despliegue
había reiniciado `/var/data` y la memoria acumulada (39 episodios) se perdió otra vez.

Causa exacta, encontrada leyendo el código y reproducida en local:

1. `webapp.py` sí llamaba a `restore_if_empty(service)` al arrancar.
2. `restore_if_empty` exigía que `db/c3.sqlite` **no existiera** (`db.stat().st_size > 0` → "base local existente").
3. Pero `BrainService.__init__` ya crea el directorio y `restore_service_c3` abortaba con
   `FileExistsError('C3 ya existe')` en cuanto el archivo existía, aunque estuviera vacío.
4. Resultado: en cada reinicio la restauración devolvía "base local existente" y la memoria quedaba en cero.

Correcciones (probadas):

- `restore_if_empty` decide por **contenido** (`SELECT COUNT(*) FROM episodes`), no por existencia del archivo.
- `restore_service_c3` acepta una base vacía: la aparta y escribe la restaurada; solo se niega si hay episodios
  o un cliente en uso con memoria.
- `/api/health` ahora informa `pg_dsn_configured`, `restore` y `lazy_restore`, para auditar el arranque real.
- Se descartó una restauración "perezosa" dentro de `BrainService.get()`: provocaba un **deadlock** con
  `export_service_c3` (el respaldo dispara `get("C3")`, que a su vez intentaba restaurar). La restauración
  queda solo en el arranque, que es donde corresponde.

Prueba nueva `tests/test_durability_cycle.py`: enseña 2 episodios → respalda → **borra `/var/data`** →
nueva instancia → restaura → verifica que los episodios sobreviven. Pasa en 1,55 s con PostgreSQL local.

Lección registrada: antes de este arreglo, el respaldo existía pero **nunca se usaba**; un respaldo que
nadie restaura no es persistencia.
