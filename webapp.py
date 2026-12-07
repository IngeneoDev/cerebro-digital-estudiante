#!/usr/bin/env python3
"""Consola web del Estudiante para la vista previa y despliegue."""

from __future__ import annotations

import hmac
import os
from functools import wraps
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, send_from_directory

from estudiante.web_service import BrainService


app = Flask(__name__, template_folder="templates", static_folder="static")
service = BrainService(os.environ.get("ESTUDIANTE_WEB_ROOT", "data/web"))

# Si la base local desapareció (reinicio de Render) y hay respaldo remoto,
# restaurar el último checkpoint C3 antes de aceptar peticiones.
if os.environ.get("ESTUDIANTE_PG_DSN", "").strip():
    try:
        from estudiante.persistence.auto_backup import restore_if_empty as _restore_if_empty
        _restore_state = _restore_if_empty(service)
    except Exception as _exc:  # no ocultar: queda visible en logs y en /api/health si se consulta
        _restore_state = {"restored": False, "error": f"{type(_exc).__name__}: {_exc}"}
    app.config["ESTUDIANTE_RESTORE_STATE"] = _restore_state


def _brain_token_configured() -> bool:
    return bool(os.environ.get("ESTUDIANTE_BRAIN_TOKEN", "").strip())


def _brain_authorized() -> bool:
    if not _brain_token_configured():
        return True
    expected = os.environ.get("ESTUDIANTE_BRAIN_TOKEN", "").strip()
    supplied = request.headers.get("Authorization", "").strip()
    if supplied.lower().startswith("bearer "):
        supplied = supplied[7:].strip()
    if not supplied:
        supplied = request.headers.get("X-Estudiante-Token", "").strip()
    return bool(supplied) and hmac.compare_digest(supplied, expected)


def require_brain_auth(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not _brain_authorized():
            return jsonify({"error": "Token de cerebro requerido o inválido"}), 401
        return view(*args, **kwargs)

    return wrapped


@app.after_request
def enable_cross_agent_access(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Estudiante-Token"
    response.headers["Access-Control-Max-Age"] = "600"
    return response


@app.route("/mcp", methods=["GET", "POST", "OPTIONS"])
def mcp_bridge():
    from estudiante.mcp_bridge import dispatch
    if request.method == "GET":
        return Response("Estudiante MCP Streamable HTTP. Usa POST con JSON-RPC 2.0. Herramientas: brain_exchange, brain_read_artifact, brain_snapshot, brain_handoff, brain_consult, brain_teach.", mimetype="text/plain")
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        return jsonify({"jsonrpc": "2.0", "error": {"code": -32600, "message": "Request inválido"}}), 400
    request_id = payload.get("id")
    if request_id is None:
        return ("", 202)
    try:
        result = dispatch(service, str(payload.get("method", "")), payload.get("params") or {})
        return jsonify({"jsonrpc": "2.0", "id": request_id, "result": result})
    except ValueError as error:
        return jsonify({"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": str(error)}}), 400
    except Exception as error:
        return jsonify({"jsonrpc": "2.0", "id": request_id, "error": {"code": -32603, "message": f"{type(error).__name__}: {error}"}}), 500


@app.get("/agents")
def agents_guide():
    return render_template("agents.html")


@app.get("/llms.txt")
def llms_txt():
    base = request.host_url.rstrip("/")
    return Response(f"""# Estudiante · cerebro compartido para agentes

API: {base}/api/brain/capabilities?backend=C3
Guía: {base}/agents
OpenAPI: {base}/openapi.json
Memoria: {base}/api/brain/snapshot?backend=C3
Transferencia: {base}/api/brain/handoff.md?backend=C3
Intercambio de evidencias: {base}/api/brain/exchange
MCP JSON-RPC: {base}/mcp

Enseñar: POST {base}/api/brain/teach
Consultar: POST {base}/api/brain/consult
No afirmes verificación sin evidencia. Usa external_id estable.
Si falla DNS, consulta la guía: el servicio admite --resolve con IP y SNI.
""", mimetype="text/plain")


@app.get("/openapi.json")
def openapi_json():
    base = request.host_url.rstrip("/")
    paths = {}
    for name in ("capabilities", "snapshot", "expertise", "handoff", "handoff.md", "evolution", "exchange"):
        paths[f"/api/brain/{name}"] = {"get": {"responses": {"200": {"description": "OK"}}}}
    for name in ("consult", "teach", "evolve"):
        paths[f"/api/brain/{name}"] = {"post": {"requestBody": {"required": True, "content": {"application/json": {"schema": {"type": "object"}}}}, "responses": {"200": {"description": "OK"}, "400": {"description": "Solicitud inválida"}}}}
    return jsonify({"openapi": "3.0.3", "info": {"title": "Estudiante Brain API", "version": "1.0.0", "description": "Memoria compartida para Claude, ChatGPT, Gemini y otros agentes."}, "servers": [{"url": base}], "paths": paths})


@app.get("/robots.txt")
def robots_txt():
    return Response("User-agent: *\nAllow: /\n", mimetype="text/plain")


@app.errorhandler(ValueError)
def invalid_request(error):
    return jsonify({"error": str(error)}), 400


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/brain3d")
def brain3d():
    return render_template("brain3d.html")


@app.get("/cortex3d")
def cortex3d():
    return render_template("cortex3d.html")


@app.get("/thor")
def thor():
    return render_template("thor.html")


@app.get("/api/thor-evidence")
def thor_evidence():
    return jsonify(service.thor_evidence(request.args.get("backend", "C3")))


@app.get("/api/master/status")
def master_status():
    return jsonify(service.master_status(request.args.get("backend", "C3")))


@app.post("/api/master/config")
def master_config():
    payload = request.get_json(silent=True) or {}
    result = service.configure_master(
        provider=str(payload.get("provider", "openai")),
        model=str(payload.get("model", "")),
        api_key=str(payload.get("api_key", "")),
    )
    return jsonify({"config": result, "state": service.state(str(payload.get("backend", "C3")))})


@app.post("/api/master/run")
def master_run():
    payload = request.get_json(silent=True) or {}
    result = service.run_master(
        prompt=str(payload.get("prompt", "")),
        backend=str(payload.get("backend", "C3")),
        task_id=str(payload.get("task_id", "T12")),
    )
    return jsonify(result)


@app.post("/api/feedback")
def feedback():
    payload = request.get_json(silent=True) or {}
    result = service.rate(
        target=str(payload.get("target", "")),
        run_id=str(payload.get("run_id", "")),
        rating=int(payload.get("rating", 0)),
        backend=str(payload.get("backend", "C3")),
    )
    return jsonify(result)


@app.post("/api/master/agent")
def master_agent():
    payload = request.get_json(silent=True) or {}
    return jsonify(service.run_agent_master(
        backend=str(payload.get("backend", "C3")),
        task_id=str(payload.get("task_id", "T12")),
        variant=int(payload.get("variant", 1)),
        prompt=str(payload.get("prompt", "")),
    ))


@app.get("/api/maestro/outbox")
def maestro_outbox():
    return jsonify({"items": service.master_outbox()})


@app.post("/api/maestro/outbox")
def submit_to_master():
    payload = request.get_json(silent=True) or {}
    prompt = str(payload.get("prompt", "")).strip()
    if not prompt:
        raise ValueError("Escribe un prompt antes de enviarlo al maestro")
    item = service.submit_to_master(
        prompt=prompt,
        backend=str(payload.get("backend", "C3")),
        task_id=str(payload.get("task_id", "T12")),
        variant=int(payload.get("variant", 1)),
        plan_mode=str(payload.get("plan_mode", "safe")),
    )
    return jsonify({"item": item, "state": service.state(str(payload.get("backend", "C3")))})


@app.post("/api/maestro/update")
def update_master_item():
    payload = request.get_json(silent=True) or {}
    item = service.update_master_item(str(payload["id"]), str(payload.get("status", "completed")), str(payload.get("note", "")))
    return jsonify({"item": item})


@app.post("/api/preview")
def preview():
    payload = request.get_json(silent=True) or {}
    result = service.preview(
        backend=str(payload.get("backend", "C3")),
        task_id=str(payload.get("task_id", "T11")),
        variant=int(payload.get("variant", 1)),
        plan_mode=str(payload.get("plan_mode", "safe")),
        instruction=str(payload.get("instruction", "")),
        urls=[str(url) for url in payload.get("urls", [])][:3] if isinstance(payload.get("urls", []), list) else None,
    )
    return jsonify(result)


@app.get("/artifacts/<path:filename>")
def artifacts(filename: str):
    return send_from_directory(service.workspace_dir, filename)


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "backend_default": "C3",
        "persistence": str(service.root),
        "pg_dsn_configured": bool(os.environ.get("ESTUDIANTE_PG_DSN", "").strip()),
        "restore": app.config.get("ESTUDIANTE_RESTORE_STATE", {"restored": False, "reason": "sin DSN o no ejecutado"}),
        "lazy_restore": getattr(service, "_restore_result", None),
    })


@app.get("/api/state")
def state():
    backend = request.args.get("backend", "C3")
    return jsonify(service.state(backend))


@app.get("/api/sync")
def sync_status():
    return jsonify(service.sync_status(request.args.get("backend", "C3")))


@app.get("/api/brain/capabilities")
def brain_capabilities():
    result = service.brain_capabilities(request.args.get("backend", "C3"))
    result["auth_required"] = False
    result["verified_write_requires_token"] = True
    result["mutation_requires_token"] = True
    result["proposal_requires"] = ["agent", "model", "external_id"]
    result["auth_header"] = "Authorization: Bearer $ESTUDIANTE_BRAIN_TOKEN" if _brain_token_configured() else None
    return jsonify(result)


@app.get("/api/brain/exchange")
def brain_exchange():
    base = request.host_url.rstrip("/")
    result = service.brain_exchange()
    for item in result.get("items", []):
        for artifact in item.get("files", []):
            artifact["url"] = base + artifact["url"]
    return jsonify(result)


@app.get("/api/brain/artifact")
def brain_artifact():
    relative = request.args.get("path", "")
    root = (Path(__file__).resolve().parent / "static" / "brain_exchange").resolve()
    target = (root / relative).resolve()
    if root not in target.parents or target.suffix.lower() not in {".md", ".txt", ".json"} or not target.is_file():
        return jsonify({"error": "Artefacto textual no permitido o inexistente"}), 404
    return Response(target.read_text(encoding="utf-8"), mimetype="text/plain")


@app.get("/api/brain/snapshot")
def brain_snapshot():
    result = service.brain_snapshot(request.args.get("backend", "C3"), limit=int(request.args.get("limit", 100)))
    result["auth_required"] = False
    return jsonify(result)


@app.post("/api/brain/consult")
def brain_consult():
    payload = request.get_json(silent=True) or {}
    tags = payload.get("context_tags", [])
    if not isinstance(tags, list):
        tags = []
    return jsonify(service.brain_consult(
        backend=str(payload.get("backend", "C3")),
        task_id=str(payload.get("task_id", "T12")),
        tool=str(payload.get("tool", "blender.cr7")),
        op=str(payload.get("op", "build_footballer")),
        params=payload.get("params", {}) if isinstance(payload.get("params", {}), dict) else {},
        context_tags=[str(tag) for tag in tags],
        agent=str(payload.get("agent", "external")),
        model=str(payload.get("model", "unknown")),
    ))


def _identified_agent(payload):
    return all(str(payload.get(key, "")).strip() for key in ("agent", "model", "external_id"))


@app.post("/api/brain/teach")
def brain_teach():
    payload = request.get_json(silent=True) or {}
    if not _identified_agent(payload):
        return jsonify({"error": "Para enseñar se requieren agent, model y external_id identificados"}), 400
    if payload.get("verified") is True and (not _brain_token_configured() or not _brain_authorized()):
        return jsonify({"error": "Las lecciones verificadas requieren ESTUDIANTE_BRAIN_TOKEN configurado y Authorization: Bearer válido"}), 401
    tags = payload.get("context_tags", [])
    if not isinstance(tags, list):
        tags = []
    evidence = payload.get("evidence", {})
    reward = payload.get("reward")
    return jsonify(service.brain_teach(
        backend=str(payload.get("backend", "C3")),
        task_id=str(payload.get("task_id", "T12")),
        tool=str(payload.get("tool", "blender.cr7")),
        op=str(payload.get("op", "build_footballer")),
        params=payload.get("params", {}) if isinstance(payload.get("params", {}), dict) else {},
        context_tags=[str(tag) for tag in tags],
        outcome=str(payload.get("outcome", "ok")),
        error_class=str(payload.get("error_class", "")),
        error_detail=str(payload.get("error_detail", "")),
        cause=str(payload.get("cause", "")),
        remedy=str(payload.get("remedy", "")),
        verified=bool(payload.get("verified", False)),
        reward=None if reward is None else float(reward),
        agent=str(payload.get("agent", "external")),
        model=str(payload.get("model", "unknown")),
        prompt=str(payload.get("prompt", "")),
        evidence=evidence if isinstance(evidence, dict) else {},
        external_id=str(payload["external_id"]) if payload.get("external_id") else None,
    ))


@app.get("/api/brain/expertise")
def brain_expertise():
    return jsonify(service.brain_expertise(
        request.args.get("backend", "C3"),
        skill=request.args.get("skill", ""),
        limit=int(request.args.get("limit", 30)),
    ))


@app.get("/api/brain/handoff")
def brain_handoff():
    return jsonify(service.brain_handoff(request.args.get("backend", "C3"), skill=request.args.get("skill", "")))


@app.get("/api/brain/handoff.md")
def brain_handoff_markdown():
    result = service.brain_handoff(request.args.get("backend", "C3"), skill=request.args.get("skill", ""))
    return Response(result["handoff_markdown"], mimetype="text/markdown")


@app.get("/api/brain/evolution")
def brain_evolution():
    return jsonify(service.brain_evolution(request.args.get("backend", "C3")))


@app.post("/api/brain/evolve")
@require_brain_auth
def brain_evolve():
    payload = request.get_json(silent=True) or {}
    return jsonify(service.brain_evolve(payload))


@app.get("/api/benchmark")
def benchmark():
    return jsonify(service.benchmark())


@app.post("/api/run")
def run():
    payload = request.get_json(silent=True) or {}
    raw_urls = payload.get("urls", [])
    if isinstance(raw_urls, str):
        raw_urls = raw_urls.splitlines()
    result = service.run(
        backend=str(payload.get("backend", "C3")),
        task_id=str(payload.get("task_id", "T01")),
        variant=int(payload.get("variant", 1)),
        plan_mode=str(payload.get("plan_mode", "safe")),
        instruction=str(payload.get("instruction") or payload.get("prompt", "")),
        urls=[str(url) for url in raw_urls][:3] if isinstance(raw_urls, list) else None,
    )
    return jsonify(result)


@app.post("/api/run/start")
def run_start():
    payload = request.get_json(silent=True) or {}
    raw_urls = payload.get("urls", [])
    if isinstance(raw_urls, str):
        raw_urls = raw_urls.splitlines()
    result = service.start_run(
        backend=str(payload.get("backend", "C3")),
        task_id=str(payload.get("task_id", "T01")),
        variant=int(payload.get("variant", 1)),
        plan_mode=str(payload.get("plan_mode", "safe")),
        instruction=str(payload.get("instruction") or payload.get("prompt", "")),
        urls=[str(url) for url in raw_urls][:3] if isinstance(raw_urls, list) else None,
    )
    return jsonify(result), 202


@app.get("/api/jobs/<run_id>")
def job_status(run_id: str):
    return jsonify(service.job_status(run_id))


@app.post("/api/agent/sync")
@require_brain_auth
def agent_sync():
    payload = request.get_json(silent=True) or {}
    return jsonify(service.sync_agent_lessons(str(payload.get("backend", "C3"))))


@app.post("/api/demo")
def demo():
    payload = request.get_json(silent=True) or {}
    events = service.demo(str(payload.get("backend", "C3")))
    return jsonify({"events": events, "state": service.state(str(payload.get("backend", "C3")))})


@app.post("/api/correct")
@require_brain_auth
def correct():
    payload = request.get_json(silent=True) or {}
    result = service.correct(
        str(payload.get("backend", "C3")),
        int(payload["episode_id"]),
        str(payload.get("new_cause", "")).strip(),
    )
    return jsonify(result)


@app.post("/api/reset")
@require_brain_auth
def reset():
    payload = request.get_json(silent=True) or {}
    backend = str(payload.get("backend", "C3"))
    service.reset(backend)
    return jsonify({"reset": backend, "state": service.state(backend)})


@app.errorhandler(ValueError)
def bad_request(error):
    return jsonify({"error": str(error)}), 400


@app.errorhandler(Exception)
def server_error(error):
    return jsonify({"error": f"{type(error).__name__}: {error}"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), debug=False)
