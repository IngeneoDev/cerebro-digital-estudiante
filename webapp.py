#!/usr/bin/env python3
"""Consola web del Estudiante para la vista previa y despliegue."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory

from estudiante.web_service import BrainService


app = Flask(__name__, template_folder="templates", static_folder="static")
service = BrainService(os.environ.get("ESTUDIANTE_WEB_ROOT", "data/web"))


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
    return jsonify({"status": "ok", "backend_default": "C3", "persistence": str(service.root)})


@app.get("/api/state")
def state():
    backend = request.args.get("backend", "C3")
    return jsonify(service.state(backend))


@app.get("/api/sync")
def sync_status():
    return jsonify(service.sync_status(request.args.get("backend", "C3")))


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
def agent_sync():
    payload = request.get_json(silent=True) or {}
    return jsonify(service.sync_agent_lessons(str(payload.get("backend", "C3"))))


@app.post("/api/demo")
def demo():
    payload = request.get_json(silent=True) or {}
    events = service.demo(str(payload.get("backend", "C3")))
    return jsonify({"events": events, "state": service.state(str(payload.get("backend", "C3")))})


@app.post("/api/correct")
def correct():
    payload = request.get_json(silent=True) or {}
    result = service.correct(
        str(payload.get("backend", "C3")),
        int(payload["episode_id"]),
        str(payload.get("new_cause", "")).strip(),
    )
    return jsonify(result)


@app.post("/api/reset")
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
