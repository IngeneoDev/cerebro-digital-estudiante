"""Investigación web real con Playwright y evidencia verificable.

El navegador solo abre HTTP/S. Las comprobaciones de red son una política de
seguridad básica, no un sandbox endurecido. No se ejecuta JavaScript proporcionado
por el usuario ni se guardan cookies entre sesiones.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import socket
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urldefrag, urlparse

MAX_PAGES = 3
PAGE_TIMEOUT_MS = 30_000
MAX_TEXT_CHARS = 30_000

_URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"'`]+", re.IGNORECASE)
_BARE_DOMAIN_RE = re.compile(
    r"(?<![\w@])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:com|org|net|edu|gov|io|dev|app|ec|es|uk|de|fr|mx|br|ar|cl|co|info|me)(?:/[^\s<>\"'`]*)?",
    re.IGNORECASE,
)
_STOPWORDS = {
    "a", "al", "ante", "bajo", "como", "con", "contra", "de", "del", "desde", "donde",
    "e", "el", "ella", "ellas", "ellos", "en", "entre", "era", "es", "esa", "ese", "esto",
    "esta", "este", "ha", "hasta", "la", "las", "le", "les", "lo", "los", "más", "mas",
    "no", "o", "para", "pero", "por", "porque", "que", "qué", "se", "sin", "sobre", "su",
    "sus", "the", "and", "for", "with", "that", "this", "from", "are", "was", "you", "your",
    "investiga", "investigar", "abre", "abrir", "pagina", "página", "web", "extrae", "extraer",
    "guarda", "guardar", "evidencia", "fuente", "fuentes", "texto", "titulo", "título",
}


def _clean_url(candidate: str) -> str:
    value = candidate.strip().rstrip(".,;:!?)]}”’")
    if value.lower().startswith("www."):
        value = "https://" + value
    elif not urlparse(value).scheme and _BARE_DOMAIN_RE.fullmatch(value):
        value = "https://" + value
    return urldefrag(value)[0]


def extract_urls(text: str) -> list[str]:
    """Extrae URLs HTTP/S sin duplicados; no acepta otros esquemas."""
    candidates = _URL_RE.findall(text) + _BARE_DOMAIN_RE.findall(text)
    result: list[str] = []
    for candidate in candidates:
        value = _clean_url(candidate)
        parsed = urlparse(value)
        if parsed.scheme.lower() in {"http", "https"} and parsed.hostname and value not in result:
            result.append(value)
    return result


def normalize_urls(urls: Iterable[str] | None, instruction: str = "", *, limit: int = MAX_PAGES) -> list[str]:
    if limit < 1:
        raise ValueError("El límite de páginas debe ser positivo")
    candidates: list[str] = []
    for item in urls or []:
        if not str(item).strip():
            continue
        candidates.extend(extract_urls(str(item)) or [_clean_url(str(item))])
    if not candidates:
        candidates = extract_urls(instruction)
    result: list[str] = []
    for candidate in candidates:
        value = _clean_url(candidate)
        parsed = urlparse(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Solo se permiten páginas HTTP o HTTPS")
        if parsed.username or parsed.password:
            raise ValueError("No se permiten credenciales dentro de la URL")
        if value not in result:
            result.append(value)
    if not result:
        raise ValueError("Escribe al menos una URL HTTP/S para investigar")
    if len(result) > limit:
        raise ValueError(f"Esta variante permite como máximo {limit} página(s)")
    return result


def _is_public_ip(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if ip.is_global:
        return True
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
        return False
    return False


def validate_public_url(url: str, *, allow_private: bool = False) -> str:
    value = _clean_url(url)
    parsed = urlparse(value)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Solo se permiten páginas HTTP o HTTPS")
    if parsed.username or parsed.password:
        raise ValueError("No se permiten credenciales dentro de la URL")
    if allow_private:
        return value
    host = parsed.hostname
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        if not _is_public_ip(str(literal)):
            raise ValueError("La URL apunta a una dirección privada o local")
        return value
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)}
    except socket.gaierror as error:
        raise ValueError(f"No se pudo resolver el dominio: {host}") from error
    if not addresses or any(not _is_public_ip(address) for address in addresses):
        raise ValueError("El dominio no resuelve exclusivamente a direcciones públicas")
    return value


def research_query(instruction: str) -> str:
    return " ".join(_URL_RE.sub(" ", _BARE_DOMAIN_RE.sub(" ", instruction)).split())[:500]


def _fold(text: str) -> str:
    return "".join(character for character in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(character))


def _terms(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9áéíóúüñ]{3,}", _fold(text))
    return list(dict.fromkeys(word for word in words if word not in _STOPWORDS))


def relevant_excerpts(blocks: list[dict[str, Any]], query: str, limit: int = 5) -> list[dict[str, Any]]:
    terms = _terms(query)
    ranked: list[tuple[int, int, dict[str, Any]]] = []
    for index, block in enumerate(blocks):
        text = str(block.get("text", "")).strip()
        if len(text) < 20:
            continue
        folded = _fold(text)
        score = sum(min(4, folded.count(term)) for term in terms)
        ranked.append((score, -index, block))
    selected = [item[2] for item in sorted(ranked, key=lambda item: (item[0], item[1]), reverse=True)[:limit]]
    if not selected:
        selected = [block for block in blocks if len(str(block.get("text", "")).strip()) >= 20][:limit]
    return [{"tag": str(item.get("tag", "p")), "text": str(item.get("text", "")).strip()[:1200]} for item in selected]


_EXTRACT_SCRIPT = r"""
() => {
  const clean = value => (value || '').replace(/\s+/g, ' ').trim();
  const blocks = Array.from(document.querySelectorAll('h1,h2,h3,p,li,blockquote'))
    .map(node => ({tag: node.tagName.toLowerCase(), text: clean(node.innerText)}))
    .filter(item => item.text.length >= 20).slice(0, 400);
  const links = Array.from(document.querySelectorAll('a[href]'))
    .map(node => {
      try { return {url: new URL(node.href, location.href).href, text: clean(node.innerText).slice(0, 180)}; }
      catch (_) { return null; }
    }).filter(item => item && /^https?:\/\//i.test(item.url)).slice(0, 80);
  return {
    title: clean(document.title),
    language: document.documentElement.lang || '',
    headings: Array.from(document.querySelectorAll('h1,h2')).map(node => clean(node.innerText)).filter(Boolean).slice(0, 20),
    text: clean(document.body ? document.body.innerText : '').slice(0, 30000),
    blocks,
    links
  };
}
"""


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def run_research(
    *,
    instruction: str,
    urls: Iterable[str],
    workspace: str | Path,
    variant: int = 1,
    allow_private: bool = False,
) -> dict[str, Any]:
    """Abre páginas reales y escribe capturas, texto y evidencia JSON."""
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RuntimeError("Playwright no está instalado. Ejecuta: playwright install chromium") from error

    if variant not in (1, 2, 3):
        raise ValueError("La variante de investigación debe ser 1, 2 o 3")
    targets = normalize_urls(urls, instruction, limit=variant)
    targets = [validate_public_url(url, allow_private=allow_private) for url in targets]
    query = research_query(instruction)
    directory = Path(workspace)
    directory.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    pages: list[dict[str, Any]] = []
    resolution_cache: dict[str, set[str]] = {}
    browser_version = "unknown"

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        browser_version = browser.version
        context = browser.new_context(
            locale="es-ES",
            viewport={"width": 1280, "height": 720},
            accept_downloads=False,
            service_workers="block",
        )
        context.set_default_timeout(PAGE_TIMEOUT_MS)

        def guard_route(route: Any) -> None:
            request = route.request
            url = request.url
            try:
                parsed = urlparse(url)
                if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
                    raise ValueError("esquema no permitido")
                if not allow_private:
                    host = parsed.hostname
                    if host not in resolution_cache:
                        resolution_cache[host] = {
                            item[4][0]
                            for item in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
                        }
                    if not resolution_cache[host] or any(not _is_public_ip(address) for address in resolution_cache[host]):
                        raise ValueError("dirección no pública")
                route.continue_()
            except (ValueError, socket.gaierror):
                route.abort("blockedbyclient")

        context.route("**/*", guard_route)
        for index, target in enumerate(targets, start=1):
            page_started = time.perf_counter()
            page = context.new_page()
            item: dict[str, Any] = {
                "index": index,
                "requested_url": target,
                "final_url": target,
                "status": None,
                "title": "",
                "loaded": False,
                "error": "",
                "text_file": f"page_{index:03d}.txt",
                "screenshot_file": f"page_{index:03d}.png",
            }
            try:
                response = page.goto(target, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
                page.wait_for_timeout(600)
                item["status"] = response.status if response else None
                item["final_url"] = page.url
                extracted = page.evaluate(_EXTRACT_SCRIPT)
                body_text = str(extracted.get("text", ""))[:MAX_TEXT_CHARS]
                blocks = extracted.get("blocks", [])
                links = []
                seen_links: set[str] = set()
                for link in extracted.get("links", []):
                    url = str(link.get("url", ""))
                    if url.startswith(("http://", "https://")) and url not in seen_links:
                        seen_links.add(url)
                        links.append({"url": url, "text": str(link.get("text", ""))[:180]})
                screenshot_path = directory / item["screenshot_file"]
                text_path = directory / item["text_file"]
                page.screenshot(path=str(screenshot_path), full_page=False)
                text_path.write_text(body_text + "\n", encoding="utf-8")
                screenshot_bytes = screenshot_path.read_bytes()
                text_bytes = text_path.read_bytes()
                html_bytes = page.content().encode("utf-8", errors="replace")
                item.update(
                    {
                        "loaded": bool(item["status"] and 200 <= item["status"] < 400 and body_text),
                        "title": str(extracted.get("title", "")),
                        "language": str(extracted.get("language", "")),
                        "headings": extracted.get("headings", []),
                        "text_chars": len(body_text),
                        "text_sha256": _sha256_bytes(text_bytes),
                        "html_sha256": _sha256_bytes(html_bytes),
                        "screenshot_sha256": _sha256_bytes(screenshot_bytes),
                        "screenshot_size": list(page.viewport_size.values()) if page.viewport_size else [1280, 720],
                        "links": links[:40],
                        "link_count": len(links),
                        "excerpts": relevant_excerpts(blocks, query),
                        "elapsed_ms": round((time.perf_counter() - page_started) * 1000, 2),
                    }
                )
            except PlaywrightTimeoutError:
                item["error"] = "Tiempo de espera agotado al abrir la página"
            except PlaywrightError as error:
                item["error"] = str(error)[:500]
            except (ValueError, OSError) as error:
                item["error"] = str(error)[:500]
            finally:
                item["elapsed_ms"] = round((time.perf_counter() - page_started) * 1000, 2)
                pages.append(item)
                page.close()
        context.close()
        browser.close()

    first = next((page for page in pages if page.get("loaded")), pages[0] if pages else {})
    evidence = {
        "schema": "estudiante.research.v1",
        "engine": "playwright-chromium",
        "browser_version": browser_version,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "variant": variant,
        "query": query,
        "requested_urls": targets,
        "url_policy": "test_private" if allow_private else "public_http_only",
        "page_count": len(pages),
        "loaded_count": sum(bool(page["loaded"]) for page in pages),
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
        "pages": pages,
        "method": "Extracción determinista de texto y enlaces; no usa LLM ni inventa una respuesta.",
    }
    evidence_path = directory / "research.json"
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "output": str(directory / first.get("screenshot_file", "page_001.png")),
        "screenshot": first.get("screenshot_file", "page_001.png"),
        "evidence": str(evidence_path),
        "pages": pages,
        "page_count": len(pages),
        "loaded_count": evidence["loaded_count"],
        "query": query,
        "engine": evidence["engine"],
        "browser_version": browser_version,
        "elapsed_ms": evidence["elapsed_ms"],
        "variant": variant,
    }
