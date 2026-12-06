from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class _ResearchHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/second"):
            title = "Segunda fuente de prueba"
            body = "Esta segunda página contiene evidencia independiente para contrastar la investigación del Estudiante."
        else:
            title = "Primera fuente de prueba"
            body = "Esta página contiene información estable sobre Playwright y evidencia verificable para la investigación."
        content = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{title}</title></head>
        <body><h1>{title}</h1><p>{body}</p><a href="/second">Segunda fuente</a></body></html>""".encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format, *args):
        return


@pytest.fixture
def local_site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ResearchHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
