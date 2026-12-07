# Publicar el Estudiante en Render

Este repositorio está preparado para un servicio web Docker en Render. La
imagen incluye Python 3.13, Blender 4.3.2 y Chromium de Playwright.

## 1. Crear el repositorio

Crea un repositorio vacío, por ejemplo `cerebro-digital-estudiante`, sin README,
licencia ni `.gitignore`. No uses el repositorio del runtime Rust si quieres
conservar ese proyecto.

## 2. Conectar y subir

```bash
git remote set-url origin git@github.com:IngeneoDev/cerebro-digital-estudiante.git
git push -u origin main
```

Cada push a `main` dispara un despliegue si Render está configurado con
auto-deploy.

## 3. Crear el servicio en Render

1. En Render, elige **New → Blueprint**.
2. Selecciona el repositorio nuevo.
3. Render detectará `render.yaml` y creará el servicio
   `estudiante-cerebro-aprendiz`.
4. Confirma el plan y el despliegue.

El servicio usa un solo worker de Gunicorn y cuatro threads. Es intencional:
el cerebro C3 y las tareas Blender/Playwright comparten estado en memoria y
SQLite; varios workers crearían cerebros independientes.

## 4. Persistencia

El plan free usa disco efímero: los episodios se pierden al redesplegar. Para
conservarlos, activa un disco compatible y descomenta el bloque `disk` de
`render.yaml`:

```yaml
    disk:
      name: cerebro-data
      mountPath: /var/data
      sizeGB: 1
```

`ESTUDIANTE_WEB_ROOT=/var/data` hace que SQLite, workspaces y evidencia se
guarden allí. Haz una copia de seguridad antes de migrar o borrar el disco.

## 5. Verificación

- Salud: `GET /api/health`.
- Consola: `/`.
- Cerebro 3D: `/brain3d`.
- Córtex: `/cortex3d`.
- Traza en vivo: `GET /api/sync?backend=C3`.
- Trabajo en segundo plano: `POST /api/run/start` y `GET /api/jobs/<run_id>`.
- Sincronización de lecciones reales del agente: `POST /api/agent/sync`.
- Cerebro multi-LLM: `GET /api/brain/capabilities`, `GET /api/brain/snapshot`,
  `POST /api/brain/consult`, `POST /api/brain/teach` y `GET /api/brain/handoff.md`.
- T12: ejecutar Blender y verificar paleta/cobertura.
- T13: abrir una URL HTTP/S con Playwright y descargar `research.json`.

## Límites

- La imagen es grande porque incluye Blender y Chromium; el primer build puede
  tardar varios minutos.
- T13 bloquea direcciones privadas, loopback y link-local.
- Las claves de proveedores LLM son opcionales y se configuran en la consola o
  en variables de entorno. No se guardan en Git.
- El modelo CR7 sigue siendo procedural estilizado; no verifica identidad
  biométrica.

### Token obligatorio para escritura verificada

En Render > Environment añade `ESTUDIANTE_BRAIN_TOKEN` con un secreto largo y
guárdalo en un gestor de contraseñas. No uses `sync: false` con un valor escrito
en el repositorio. Tras guardar, Render redespliega. Comprueba:

```bash
curl https://estudiante-cerebro-aprendiz.onrender.com/api/brain/capabilities
```

Las lecturas siguen siendo públicas. Una propuesta necesita identificación; una
lección verificada necesita `Authorization: Bearer <token>`. MCP remoto nunca
debe marcarse como verificado sin un ejecutor y evidencias.
