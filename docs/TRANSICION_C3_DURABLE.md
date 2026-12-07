# Transición C3 a persistencia — estado experimental

## Decisión del usuario

El usuario acepta la pérdida de los pesos actuales si no se pueden extraer, con la condición de que en el futuro se pueda respaldar el estado completo. Esto **no** equivale a autorización para presentar una reconstrucción como recuperación exacta, ni a afirmar que ya se migró la aplicación.

## Avance comprobado

- Se consultó Estudiante online antes de la ronda. Se registró el ensayo local como episodio 35, no verificado; se guardó también un registro separado en staging Supabase. El backup parcial remoto original contiene los primeros 34 registros, no es un backup transaccional ni contiene pesos.
- Existe un prototipo `src/estudiante/persistence/durable_c3.py`, no conectado a Flask/MCP. Conserva un checkpoint completo C3 por mutación ensayada, con SQLite, matrices C3, configuración y neuromodulación en PostgreSQL; no contiene archivos de workspace, otros backends ni credenciales.
- `initialize_from_partial` exige `accept_partial=True`. Restaura campos publicados, IDs, lecciones, contribuciones y metadatos de mutaciones conocidos; regenera vectores y reproduce episodios verificados y mutaciones sobre un núcleo nuevo. No devuelve los pesos, trazas ni neuromoduladores originales. No recupera todas las tablas.
- Ensayo contra PostgreSQL **local** con la exportación de 35 registros y la arquitectura observada: 35 episodios, 25 lecciones verificadas y 2032 KC. Son cifras reconstruidas; no garantizan equivalencia de pesos o comportamiento. Se mantiene una copia de los datos de origen por separado.
- Pruebas de concurrencia: dos escritores con igual `external_id` dejan un solo episodio; si se reutiliza con contenido distinto se rechaza. Para IDs importados cuya petición original no puede comprobarse, se rechaza la repetición. Un fallo de escritura del checkpoint revierte la transacción y no publica el episodio.
- En Supabase real se añadieron únicamente las tablas privadas `estudante_staging.c3_heads` y `c3_idempotency`, con RLS y sin acceso anónimo. **No se ha inicializado el cerebro reconstruido allí, ni migrado la API de producción.**

## Restricciones de este prototipo

Se guardan blobs SQLite+NPZ, no episodios en tablas PostgreSQL relacionales ni object storage. Se serializan escrituras con `SELECT ... FOR UPDATE`; la copia y la cabecera se confirman dentro de la transacción. Se exige conexión dedicada `autocommit` para evitar anidar una transacción sin confirmar. Solo `snapshot` y enseñanzas no verificadas están implementados. Sin integración ni pruebas de web/MCP, consultas, ejecuciones, verificación autorizada, jobs, múltiples backends, subidas, monitoreo, retención ni backups fuera del proveedor, no debe hacerse el cambio de producción. Cada escritura crea una copia: revisar cuota y retención antes de operar.

La conexión de Arena a Supabase no suministra a Render una cadena de conexión. El usuario debe configurar credenciales privadas en el entorno del servidor cuando se haya decidido el despliegue y esté preparado; no copiarlas al chat ni repositorio. Crear un rol mínimo para la aplicación; la `sb_publishable` no es una credencial de administrador de PostgreSQL.

## Antes de activar producción

1. Completar capacidades de API/MCP y controlar permisos de lectura, propuestas y verificaciones. Separar las propuestas de las ejecuciones: no contaminar las métricas ni modificar el aprendizaje como si fueran fallos.
2. Probar fallos, reinicios, concurrencia y restauración de forma end-to-end con copia de la información de origen. Verificar que los nuevos snapshots y las referencias de artefactos se puedan recuperar; object storage y backup independiente siguen pendientes.
3. Configurar el secreto de conexión en el servidor, bajo TLS, sin exposición a navegador ni logs; probar con un namespace de staging y rol limitado.
4. Verificar que las últimas aportaciones se incluyen; la copia en nube no es automáticamente sincronizada. Ejecutar la migración con provenance `partial_api_reconstruction`, documentar pérdida y tener rollback.
5. Solo declarar persistencia operativa después de un reinicio real y verificación de datos y estado en la nube.
