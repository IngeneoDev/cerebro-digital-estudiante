"""MCP Streamable HTTP para el cerebro; stdio para Blender local."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

TOOLS = [
    {"name": "brain_capabilities", "description": "Descubre habilidades, endpoints y autenticación del cerebro.", "inputSchema": {"type": "object", "properties": {"backend": {"type": "string", "default": "C3"}}}},
    {"name": "brain_exchange", "description": "Lista informes, renders, inventarios y paquetes compartidos por todos los agentes.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "brain_read_artifact", "description": "Lee un informe o inventario textual del intercambio usando su path relativo.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "brain_snapshot", "description": "Lee episodios, lecciones, contribuciones y métricas.", "inputSchema": {"type": "object", "properties": {"backend": {"type": "string", "default": "C3"}, "limit": {"type": "integer", "default": 100, "minimum": 1, "maximum": 1000}}}},
    {"name": "brain_handoff", "description": "Obtiene la transferencia Markdown para otro agente.", "inputSchema": {"type": "object", "properties": {"backend": {"type": "string", "default": "C3"}, "skill": {"type": "string"}}}},
    {"name": "brain_consult", "description": "Consulta riesgo y evidencia antes de ejecutar una acción.", "inputSchema": {"type": "object", "properties": {"backend": {"type": "string", "default": "C3"}, "task_id": {"type": "string", "default": "T12"}, "tool": {"type": "string", "default": "blender.cr7"}, "op": {"type": "string", "default": "build_footballer"}, "params": {"type": "object"}, "context_tags": {"type": "array", "items": {"type": "string"}}, "agent": {"type": "string"}, "model": {"type": "string"}}, "required": ["task_id", "tool", "op"]}},
    {"name": "brain_teach", "description": "Registra una propuesta o resultado. verified=false para propuestas; external_id obligatorio para idempotencia.", "inputSchema": {"type": "object", "properties": {"backend": {"type": "string", "default": "C3"}, "task_id": {"type": "string"}, "tool": {"type": "string"}, "op": {"type": "string"}, "params": {"type": "object"}, "context_tags": {"type": "array", "items": {"type": "string"}}, "outcome": {"type": "string", "enum": ["ok", "fail", "partial"]}, "cause": {"type": "string"}, "remedy": {"type": "string"}, "verified": {"type": "boolean"}, "agent": {"type": "string"}, "model": {"type": "string"}, "prompt": {"type": "string"}, "evidence": {"type": "object"}, "external_id": {"type": "string"}}, "required": ["task_id", "tool", "op", "outcome", "cause", "agent", "model", "external_id"]}},
]


def mcp_result(value: Any, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, default=str)}], "isError": is_error}


def dispatch(service, method: str, params: dict) -> dict:
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-03-26"), "capabilities": {"tools": {}}, "serverInfo": {"name": "estudiante-brain", "version": "1.0.0"}, "instructions": "Cerebro compartido. Enseña con evidencia y external_id; no confundas propuesta con verificación."}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method != "tools/call":
        raise ValueError(f"Método MCP no soportado: {method}")
    name = params.get("name")
    args = params.get("arguments") or {}
    if not isinstance(args, dict):
        raise ValueError("arguments debe ser un objeto")
    backend = str(args.get("backend", "C3"))
    if name == "brain_capabilities":
        return mcp_result(service.brain_capabilities(backend))
    if name == "brain_exchange":
        return mcp_result(service.brain_exchange())
    if name == "brain_read_artifact":
        path = str(args.get("path", ""))
        target = (Path(__file__).resolve().parents[2] / "static" / "brain_exchange" / path).resolve()
        root = (Path(__file__).resolve().parents[2] / "static" / "brain_exchange").resolve()
        if root not in target.parents or target.suffix.lower() not in {".md", ".txt", ".json"} or not target.is_file():
            raise ValueError("Artefacto textual no permitido o inexistente")
        return mcp_result({"path": path, "content": target.read_text(encoding="utf-8")})
    if name == "brain_snapshot":
        limit = min(1000, max(1, int(args.get("limit", 100))))
        return mcp_result(service.brain_snapshot(backend, limit=limit))
    if name == "brain_handoff":
        return mcp_result(service.brain_handoff(backend, skill=str(args.get("skill", ""))))
    if name == "brain_consult":
        return mcp_result(service.brain_consult(backend=backend, task_id=str(args.get("task_id", "T12")), tool=str(args.get("tool", "blender.cr7")), op=str(args.get("op", "build_footballer")), params=args.get("params") or {}, context_tags=args.get("context_tags") or [], agent=str(args.get("agent", "mcp-agent")), model=str(args.get("model", "unknown"))))
    if name == "brain_teach":
        if not all(str(args.get(key, "")).strip() for key in ("agent", "model", "external_id")):
            raise ValueError("agent, model y external_id son obligatorios")
        if args.get("verified") is True:
            raise ValueError("brain_teach por MCP solo admite propuestas identified; las lecciones verificadas requieren HTTP con Bearer token")
        args = {**args, "verified": False}
        return mcp_result(service.brain_teach(backend=backend, task_id=str(args.get("task_id", "")), tool=str(args.get("tool", "")), op=str(args.get("op", "")), params=args.get("params") or {}, context_tags=args.get("context_tags") or [], outcome=str(args.get("outcome", "partial")), cause=str(args.get("cause", "")), remedy=str(args.get("remedy", "")), verified=args["verified"], agent=str(args.get("agent", "mcp-agent")), model=str(args.get("model", "unknown")), prompt=str(args.get("prompt", "")), evidence=args.get("evidence") or {}, external_id=str(args["external_id"])))
    return mcp_result({"error": f"Herramienta desconocida: {name}"}, True)
