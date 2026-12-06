"""Cerebro maestro configurable: OpenAI, Anthropic o Gemini.

El servidor ejecuta el código Blender generado por el LLM en un workspace local.
No hay proveedor activo hasta que el usuario configura una clave API.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROVIDER_DEFAULTS = {
    "openai": "gpt-4.1-mini",
    "anthropic": "claude-sonnet-4-20250514",
    "gemini": "gemini-2.0-flash",
}
KEY_ENV = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


class MasterNotConfigured(ValueError):
    pass


@dataclass(frozen=True)
class MasterConfig:
    provider: str
    model: str
    api_key: str

    @property
    def configured(self) -> bool:
        return bool(self.provider and self.model and self.api_key)

    def public_status(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "provider": self.provider or None,
            "model": self.model or None,
            "providers": list(PROVIDER_DEFAULTS),
            "notice": "La clave se guarda solo en data/web/config/master.json y nunca se devuelve por la API.",
        }


def load_config(root: str | Path) -> MasterConfig:
    root = Path(root)
    path = root / "config" / "master.json"
    stored = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    provider = str(stored.get("provider") or os.environ.get("MASTER_PROVIDER") or "").lower()
    model = str(stored.get("model") or os.environ.get("MASTER_MODEL") or PROVIDER_DEFAULTS.get(provider, ""))
    env_key = os.environ.get(KEY_ENV.get(provider, ""), "")
    api_key = str(stored.get("api_key") or env_key)
    return MasterConfig(provider, model, api_key)


def save_config(root: str | Path, *, provider: str, model: str, api_key: str = "") -> MasterConfig:
    provider = provider.strip().lower()
    if provider not in PROVIDER_DEFAULTS:
        raise ValueError("Proveedor no soportado; usa openai, anthropic o gemini")
    current = load_config(root)
    model = model.strip() or PROVIDER_DEFAULTS[provider]
    key = api_key.strip() or (current.api_key if current.provider == provider else "")
    if not key:
        raise ValueError("Falta la clave API del proveedor")
    path = Path(root) / "config" / "master.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"provider": provider, "model": model, "api_key": key}, indent=2), encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return MasterConfig(provider, model, key)


def _post_json(url: str, *, headers: dict[str, str], payload: dict[str, Any], timeout: int = 180) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")[:1200]
        raise RuntimeError(f"El proveedor respondió HTTP {error.code}: {body}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"No se pudo conectar con el proveedor: {error.reason}") from error


def _image_data_uri(path: Path) -> str:
    mime = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def call_master(config: MasterConfig, prompt: str, reference: Path) -> str:
    if not config.configured:
        raise MasterNotConfigured("Configura un proveedor y una clave API para el cerebro maestro")
    if config.provider == "openai":
        payload = {
            "model": config.model,
            "max_tokens": 4000,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": _image_data_uri(reference)}},
                ],
            }],
        }
        data = _post_json(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {config.api_key}"},
            payload=payload,
        )
        return str(data["choices"][0]["message"]["content"])
    if config.provider == "anthropic":
        payload = {
            "model": config.model,
            "max_tokens": 4000,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(reference.read_bytes()).decode("ascii")}},
                ],
            }],
        }
        data = _post_json(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": config.api_key, "anthropic-version": "2023-06-01"},
            payload=payload,
        )
        return "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
    if config.provider == "gemini":
        model = urllib.parse.quote(config.model, safe="")
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(reference.read_bytes()).decode("ascii")}},
                ]
            }],
            "generationConfig": {"maxOutputTokens": 4000},
        }
        data = _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(config.api_key)}",
            headers={},
            payload=payload,
        )
        return "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"])
    raise ValueError("Proveedor no soportado")


def extract_python(response: str) -> str:
    match = re.search(r"```(?:python|py)?\s*(.*?)```", response, flags=re.DOTALL | re.IGNORECASE)
    code = match.group(1).strip() if match else response.strip()
    forbidden = ("import os", "import subprocess", "import socket", "import requests", "import urllib", "__import__", "eval(", "exec(", "open(")
    if any(token in code for token in forbidden):
        raise ValueError("El script del maestro contiene operaciones no permitidas")
    if "import bpy" not in code:
        raise ValueError("El maestro no devolvió un script de Blender")
    return code


def build_prompt(task_prompt: str, *, image_path: Path, blend_path: Path) -> str:
    return f"""Eres el cerebro maestro de un sistema de aprendizaje. Responde únicamente con un bloque de código Python para Blender 4.3.

Tarea del usuario:
{task_prompt}

La imagen adjunta es la referencia real. Crea una escena 3D procedural completa y reconocible, con cuerpo completo, pose de brazos cruzados, camiseta roja de Portugal, detalles verdes, pantalón verde y dorsal 7. No uses archivos externos ni descargues recursos.

Requisitos técnicos:
- import bpy y mathutils si hacen falta.
- Limpia la escena inicial.
- Usa Cycles CPU, 24 samples, use_denoising=False.
- Resolución 640x720, cámara y al menos 3 luces.
- Materiales PBR y geometría con suficiente detalle.
- Guarda la escena exactamente en: {blend_path}
- Renderiza y guarda el PNG exactamente en: {image_path}
- No escribas JSON ni uses open(), os, subprocess, red ni ejecución dinámica.
- Devuelve solo código, sin explicación fuera del bloque.
"""


def execute_master(task_prompt: str, *, root: str | Path, task_id: str = "T12") -> dict[str, Any]:
    config = load_config(root)
    if not config.configured:
        raise MasterNotConfigured(config.public_status()["notice"])
    reference = Path(__file__).resolve().parents[2] / "static" / "references" / "cr7_reference.jpg"
    workspace = Path(root) / "workspaces" / "MASTER" / task_id
    workspace.mkdir(parents=True, exist_ok=True)
    image_path = workspace / "master.png"
    blend_path = workspace / "master.blend"
    script_path = workspace / "master_scene.py"
    for path in (image_path, blend_path):
        if path.exists():
            path.unlink()
    started = time.perf_counter()
    response = call_master(config, build_prompt(task_prompt, image_path=image_path, blend_path=blend_path), reference)
    code = extract_python(response)
    script_path.write_text(code, encoding="utf-8")
    executable = shutil.which("blender")
    if not executable:
        raise RuntimeError("Blender no está instalado")
    result = subprocess.run(
        [executable, "-b", "--factory-startup", "--python", str(script_path)],
        capture_output=True,
        text=True,
        timeout=240,
    )
    if result.returncode != 0 or not image_path.is_file() or not blend_path.is_file():
        raise RuntimeError(f"El maestro no produjo una escena válida. Blender: {result.stderr[-1500:]}")
    metadata = {
        "provider": config.provider,
        "model": config.model,
        "prompt": task_prompt,
        "script_sha256": hashlib.sha256(code.encode("utf-8")).hexdigest(),
        "image_bytes": image_path.stat().st_size,
        "blend_bytes": blend_path.stat().st_size,
        "elapsed_ms": (time.perf_counter() - started) * 1000.0,
        "identity_verified": False,
        "origin": "llm_generated_blender_scene",
    }
    (workspace / "master.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "status": "completed",
        "image": f"/artifacts/MASTER/{task_id}/master.png",
        "blend": f"/artifacts/MASTER/{task_id}/master.blend",
        "script": str(script_path),
        "metadata": metadata,
    }
