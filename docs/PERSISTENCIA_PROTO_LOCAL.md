# Estudiante: prototipo local de persistencia y servicios gratuitos

## Estado real

El servicio activo usa SQLite sobre disco efímero. Este prototipo es independiente: **no reemplaza la base SQLite ni conecta la API/MCP con PostgreSQL**, no migra episodios, pesos neuronales, contribuciones o mutaciones y no sube objetos a la nube. Ningún proveedor, cuenta, bucket ni PostgreSQL remoto ha sido creado. No se ha hecho v7.2. Los eventos de prueba no son evidencia de una ejecución facial.

## Servicios a evaluar

- Neon Free: PostgreSQL 1 GB por proyecto, 100 CU-h por proyecto al mes, 5 GB Object Storage según su página; sin tarjeta para plan Free. Consultar la compatibilidad de su almacenamiento con el adaptador final. https://neon.com/pricing
- Supabase Free: 500 MB de PostgreSQL y 1 GB de archivos, pausa tras una semana de inactividad. https://supabase.com/pricing
- Cloudflare R2 Standard: 10 GB-mes y cuotas gratuitas de operaciones; por encima puede facturar. Revisar los requisitos de facturación de la cuenta antes de activarlo. https://developers.cloudflare.com/r2/pricing/
- Render Postgres Free expira tras 30 días, por lo que no es apropiado para conservar la memoria sin pago. Web Free pierde su disco al parar/reiniciar/desplegar. https://render.com/docs/free

Los planes pueden cambiar; ninguno sustituye a copias independientes, cifradas y restauradas regularmente. No publicar secretos. El acceso libre de lectura se aplica solo a evidencia expresamente pública, no a backups, datos privados ni credenciales.

## Componente local

`src/estudiante/persistence/schema.sql` y `prototype.py`: evento con idempotencia y detección de colisión, trigger contra UPDATE/DELETE, repositorio local de archivos por SHA256, y un filtro de requisitos para aprobar revisiones (incluye resultados estructural/visual, dos hashes distintos y revisor). El filtro comprueba solo campos, no su veracidad ni permisos. Falta autorización real; un propietario o superusuario puede saltar el trigger; no es inmutabilidad criptográfica ni una garantía legal. Todavía no es un flujo completo de estados, no verifica que se hayan registrado eventos previos o que existan los archivos referidos y la consolidación está deshabilitada. Es local y no se debe exponer en producción.

## Pruebas realizadas

PostgreSQL 17 real con socket local, base UTF-8 y psycopg 3. Se comprobó idempotencia, colisión de ID, rechazo de aprobación sin evidencia A/B, rechazo de borrado, duplicación de objeto por contenido y snapshot con más de 30 episodios localmente. Se guardó el SHA256 de una copia de `CR7_v7_1.blend`, se creó una propuesta local (no ejecución), se ejecutó `pg_dump`, se restauró a otra base y se confirmó el registro tras reiniciar PostgreSQL. `results/cr7_local_postgres_test_backup.dump` contiene **solo datos de prueba**, no backup de producción. La base y objeto locales en `/home/user/estudiante_local_pg` pueden perderse cuando se elimine el entorno; el dump dentro del workspace tampoco equivale a un backup externo.

## Reproducir

Instalar PostgreSQL y `python -m pip install 'psycopg[binary]>=3.2,<4' pytest`, crear una base desechable UTF-8, y ejecutar:

```bash
export ESTUDIANTE_TEST_PG_DSN='postgresql://USER:PASS@HOST:PORT/TEST_DATABASE'
python -m pytest -q tests/test_persistence_prototype.py tests/test_snapshot_limit.py
```

Las pruebas crean tablas y registros: usar exclusivamente una base de prueba. Nunca guardar la cadena de conexión en el repositorio.

## Antes de migrar

1. Obtener un backup completo consistente de SQLite, pesos y estado de arquitectura, independiente de la API de snapshot (el endpoint publicado limita episodios a 30); no reconstruir a partir de un snapshot parcial.
2. Definir esquema completo, transacciones y migración preservando IDs, marcas temporales, relaciones y verificaciones existentes. Actualmente el endpoint trata propuestas parciales como episodios con castigo; separar propuesta de ejecución para no contaminar métricas o alterar pesos.
3. Implementar autenticación y autorización de verificación, pruebas estructurales reales, revisión humana visual y trazabilidad con objetos accesibles; no marcar como verificada solo porque existan campos.
4. Añadir adaptador real de object storage, acceso público explícito para evidencia seleccionada, hashes, y backup de bases y objetos en destino independiente; probar restauración y alertas.
5. Hacer pruebas de reinicio y despliegue, migrar con reconciliación de conteos y sin duplicación; no cambiar producción hasta verificar restauración íntegra y plan de rollback.

## Cambio pendiente

La corrección de `brain_snapshot(limit)` está probada localmente pero no desplegada: desplegar en la infraestructura actual reinicia la memoria. No constituye una copia completa de la base ni de los pesos neuronales.
