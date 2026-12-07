# Estudiante — preparación en Supabase

## Estado

- Proyecto Supabase indicado por el usuario: `hgmwqesqqpxwkjmemfqi`. PostgreSQL, REST y Storage figuraban saludables al consultar el conector.
- Se creó la migración `estudiante_staging_event_log_v1` (versión `20261207051658`) en el esquema **`estudante_staging`**. La grafía del esquema es `estudante`, sin la `i` después de `d`: conservarla en consultas o renombrar mediante migración planificada.
- La tabla `estudante_staging.experiment_events` tiene RLS activado; los roles `anon` y `authenticated` no tienen USAGE del esquema, y `anon` no tiene SELECT de la tabla. Se observó el trigger `protect_event_history` habilitado. Es una barrera ordinaria; propietario/superusuario puede desactivarla.
- Se registró y leyó el evento `CR7-V7.2-PROPOSAL-001`, tipo `proposal`, estado `proposed`, `verified:false`; identifica las imágenes públicas de v7.1 y el SHA256 del BLEND original. No representa una ejecución ni una aprobación.
- **Importante:** el backend Flask/MCP sigue usando SQLite efímero; no consulta ni escribe esta tabla de staging. Otros agentes no ven automáticamente el evento de staging a través de Estudiante. El cerebro online conserva una propuesta análoga en su propia memoria efímera (episodio 34), no sincronizada con la tabla Supabase.
- No se ha creado un bucket ni subido ningún BLEND a Supabase Storage. Los renders referenciados continúan en el catálogo público previo.
- No se han migrado episodios, lecciones, contribuciones, mutaciones, archivos de modelos ni pesos del cerebro. No se dispone de una copia completa y consistente del estado productivo; el snapshot online entrega solo 30 episodios, aunque las métricas indiquen 34. El snapshot no captura necesariamente todo el estado neuronal. No debe considerarse backup íntegro.

## Incidencia de comprobación

La consulta inicial buscó por error el nombre `estudiante_staging` (con `i`), por lo que devolvió cero filas. La migración había creado `estudante_staging`; un intento posterior de creación fue rechazado por PostgreSQL porque ese esquema ya existía. Se comprobó posteriormente la tabla en el nombre real. No se borró ni modificó ningún otro esquema.

## Próximos pasos seguros

1. Asegurar backup completo de SQLite, archivos del núcleo y arquitectura, fuera del servicio efímero. Hacerlo sin reiniciar o desplegar hasta que se garantice una recuperación fiel; el snapshot truncado no basta.
2. Implementar adaptador PostgreSQL completo, transacciones y control de acceso, migración preservando IDs, secuencias, timestamps y estructura de verificaciones. Separar propuestas de ejecuciones para no tratarlas como fallos ni modificar pesos automáticamente.
3. Diseñar Storage privado y acceso público explícito únicamente para evidencia seleccionada. Configurar credenciales del servidor de forma segura en el servicio, nunca en el repositorio ni en el chat; el conector no transfiere automáticamente credenciales al backend desplegado.
4. Probar migración y restauración sobre una copia aislada, incluyendo pesos, integridad de artefactos y coincidencia de conteos y hashes.
5. Solo entonces activar la persistencia y probar reinicio/despliegue con rollback. La propuesta de validación estructural + visual A/B debe convertirse en un control autenticado y comprobable, no solo un campo declarativo.
