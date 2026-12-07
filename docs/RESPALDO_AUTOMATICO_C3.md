# Respaldo automático de la memoria C3

## Qué hace

Con `ESTUDIANTE_PG_DSN` definida, cada enseñanza correcta (`POST /api/brain/teach`, backends C3) crea un checkpoint completo C3 —SQLite, matrices del núcleo, configuración y neuromoduladores— y lo guarda en `estudante_staging.checkpoints` de PostgreSQL. Al arrancar, si la base local no existe (reinicio o spin-down de Render), el servicio restaura el último checkpoint automático antes de atender peticiones.

Sin la variable de entorno, el comportamiento es idéntico al anterior: nada se escribe fuera del disco local.

## Cobertura y límites

Cubre: episodios, lecciones, contribuciones, estado exacto del núcleo C3 y neuromodulación.

No cubre: otros backends, artefactos del workspace, trabajos en curso, credenciales, pesos de otros modelos ni objetos de storage. Tampoco es un registro transaccional por operación: si el proceso muere entre la enseñanza y el respaldo, ese episodio se pierde. La restauración solo ocurre sobre una instancia vacía; no sobrescribe datos existentes.

## Retención

Cada respaldo ronda los 190 KB. Se conservan los 20 más recientes (`ESTUDIANTE_CKPT_KEEP`); los anteriores se eliminan para no agotar la cuota gratuita. La tabla no crece sin control.

## Activación en Render (pendiente, requiere decisión del usuario)

1. Elegir proveedor PostgreSQL gratuito y **el rol mínimo** de la aplicación; nunca con credenciales de propietario.
2. Crear la tabla `estudante_staging.checkpoints` con el SQL de `docs/SUPABASE_ESTUDIANTE_STAGING.md`.
3. Añadir en Render, como secreto, `ESTUDIANTE_PG_DSN` con la cadena TLS del proveedor. No debe pegarse en el chat ni en el repositorio.
4. Desplegar y comprobar en `/api/brain/teach` que la respuesta incluye `backup` con `sha256`.
5. Reiniciar el servicio (manual o por despliegue), verificar que `/api/brain/expertise` conserva el número de episodios y que `ESTUDIANTE_RESTORE_STATE` aparece aplicado en `app.config`.

Hasta completar 4 y 5 con evidencia, **no puede decirse que la persistencia online esté resuelta**.

## Pruebas

`tests/test_auto_backup.py` (4 pruebas): sin DSN no respalda; respaldo y restauración tras pérdida total de la base; no sobrescribe una base con datos; retención elimina los antiguos. Ejecutadas contra PostgreSQL local. La suite completa queda en 92 pruebas aprobadas.

## Riesgos abiertos

- Un fallo de PostgreSQL tras guardar el episodio deja la operación aplicada pero sin respaldo; la respuesta lo informa en `backup.error`.
- El respaldo copia también el estado de riesgo y neuromodulación, que ahora dependen del último episodio.
- No hay cifrado adicional sobre el payload más allá del TLS y del control de acceso de la base.
