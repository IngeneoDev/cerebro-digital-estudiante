#!/usr/bin/env python3
"""Puente MCP stdio: Blender local + cerebro remoto. Requiere pip install mcp."""
from pathlib import Path
import json, os, shutil, subprocess, tempfile, urllib.request, urllib.parse
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Estudiante Blender")
BASE = os.environ.get("ESTUDIANTE_URL", "https://estudiante-cerebro-aprendiz.onrender.com")
BLEND = Path(os.environ.get("CR7_BLEND", str(Path(__file__).parent / "static/verified/cr7_v6/cr7.blend")))
TOKEN = os.environ.get("ESTUDIANTE_BRAIN_TOKEN", "")


def http(path, payload=None):
    headers = {"Content-Type": "application/json"}
    if TOKEN: headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(BASE + path, data=None if payload is None else json.dumps(payload).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=150) as response: return json.load(response)


@mcp.tool()
def blender_info() -> dict:
    return {"blend": str(BLEND), "exists": BLEND.is_file(), "blender": shutil.which("blender"), "brain": BASE}


@mcp.tool()
def brain_handoff(skill: str = "") -> dict:
    return http("/api/brain/handoff?backend=C3&skill=" + urllib.parse.quote(skill))


@mcp.tool()
def brain_teach(task_id: str, tool: str, op: str, outcome: str, cause: str, external_id: str, agent: str = "claude", model: str = "claude", evidence: dict | None = None, verified: bool = False, params: dict | None = None, prompt: str = "", remedy: str = "") -> dict:
    return http("/api/brain/teach", {"backend": "C3", "task_id": task_id, "tool": tool, "op": op, "outcome": outcome, "cause": cause, "external_id": external_id, "agent": agent, "model": model, "evidence": evidence or {}, "verified": verified, "params": params or {}, "prompt": prompt, "remedy": remedy, "context_tags": ["blender", "anatomy"]})


@mcp.tool()
def render_cr7_v6(output_dir: str = "") -> dict:
    """Ejecuta el generadorcanónico v6 en Blender headless; no ejecuta código arbitrario."""
    if not shutil.which("blender"): raise RuntimeError("Blender no está en PATH")
    root = Path(__file__).parent
    out = Path(output_dir or tempfile.mkdtemp(prefix="cr7-v6-")).resolve(); out.mkdir(parents=True, exist_ok=True)
    script = (root / "tasks/T12/cr7_refined.py").read_text()
    values = {"__OUTPUT__": str(out / "cr7.png"), "__DETAIL_OUTPUT__": str(out / "cr7_detail.png"), "__HANDS_OUTPUT__": str(out / "cr7_hands.png"), "__BLEND__": str(out / "cr7.blend"), "__METADATA__": str(out / "cr7.json"), "__LABEL__": "CR7 refinado Portugal", "__VARIANT__": "6", "__EDITOR__": "claude-local-mcp"}
    for key, value in values.items(): script = script.replace(key, repr(value))
    path = out / "render.py"; path.write_text(script)
    result = subprocess.run([shutil.which("blender"), "-b", "-t", "8", "--python", str(path)], capture_output=True, text=True, timeout=240)
    return {"returncode": result.returncode, "output_dir": str(out), "files": sorted(p.name for p in out.iterdir()), "stderr_tail": result.stderr[-1500:]}


if __name__ == "__main__": mcp.run()
