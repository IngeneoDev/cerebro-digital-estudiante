from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    evidence_path = Path(result["evidence"])
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    pages = evidence.get("pages", [])
    checks: dict[str, bool] = {
        "playwright_engine": evidence.get("engine") == "playwright-chromium",
        "page_limit": 1 <= len(pages) <= int(evidence.get("variant", 1)) <= 3,
        "all_pages_loaded": bool(pages) and all(page.get("loaded") and page.get("status") and 200 <= page["status"] < 400 for page in pages),
        "http_sources": all(str(page.get("requested_url", "")).startswith(("http://", "https://")) for page in pages),
        "titles_present": all(bool(str(page.get("title", "")).strip()) for page in pages),
        "text_present": all(int(page.get("text_chars", 0)) >= 20 for page in pages),
        "evidence_json": evidence_path.is_file() and evidence.get("schema") == "estudiante.research.v1",
        "hashes_present": all(len(str(page.get("text_sha256", ""))) == 64 and len(str(page.get("screenshot_sha256", ""))) == 64 for page in pages),
    }
    screenshot_ok = True
    hashes_ok = True
    for page in pages:
        text_path = evidence_path.parent / page["text_file"]
        image_path = evidence_path.parent / page["screenshot_file"]
        if not text_path.is_file() or hashlib.sha256(text_path.read_bytes()).hexdigest() != page.get("text_sha256"):
            hashes_ok = False
        if not image_path.is_file() or hashlib.sha256(image_path.read_bytes()).hexdigest() != page.get("screenshot_sha256"):
            hashes_ok = False
        try:
            with Image.open(image_path) as image:
                screenshot_ok = screenshot_ok and image.width >= 320 and image.height >= 240
                image.verify()
        except (OSError, ValueError):
            screenshot_ok = False
    checks["hash_integrity"] = hashes_ok
    checks["screenshots_valid"] = screenshot_ok
    first = pages[0] if pages else {}
    metrics = {
        "pages": len(pages),
        "loaded_pages": sum(bool(page.get("loaded")) for page in pages),
        "text_chars": sum(int(page.get("text_chars", 0)) for page in pages),
        "links": sum(int(page.get("link_count", 0)) for page in pages),
        "browser": evidence.get("browser_version"),
        "elapsed_ms": evidence.get("elapsed_ms"),
        "first_title": first.get("title", ""),
        "first_url": first.get("final_url", ""),
        "evidence_sha256": hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
        "llm_used": False,
    }
    notes = "Evidencia real de Playwright: texto, capturas y hashes. La selección de extractos es determinista, no una síntesis de LLM."
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics=metrics, notes=notes)
