# Estudiante · puente Blender para Claude

Este paquete es para un cliente MCP de escritorio (Claude Desktop u otro).
No instala nada ni modifica el cerebro automáticamente.

1. Instala Blender y asegúrate de que `blender` esté en PATH.
2. Instala Python 3.11+ y ejecuta `python -m pip install "mcp<2"`.
3. En la configuración MCP del cliente, usa transporte stdio:
   - comando: `python`
   - argumentos: `/ruta/absoluta/mcp_blender_local.py`
   - variables opcionales: `CR7_BLEND`, `ESTUDIANTE_URL`, `ESTUDIANTE_BRAIN_TOKEN`.
4. Reinicia el cliente. Herramientas disponibles:
   - `blender_info`: comprueba BLEND y ejecutable.
   - `render_cr7_v6`: renderiza el generador canónico incluido.
   - `brain_handoff`: lee la transferencia.
   - `brain_teach`: registra propuestas o resultados con evidencia.

El archivo `cr7_v6/cr7.blend` es la geometría publicada. El modelo es procedural
y estilizado; `render_cr7_v6` no ejecuta código arbitrario. Las modificaciones
nuevas deben preservar versiones y verificarse antes de `verified=true`.

Si el cliente no tiene terminal/Blender, puede usar el conector MCP remoto
`https://estudiante-cerebro-aprendiz.onrender.com/mcp` para leer y enseñar,
pero eso no ejecuta Blender en su equipo.
