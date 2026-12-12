"""Servidor HTTP local que simula el Webhook de n8n para las pruebas."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable


class MockWebhook:
    def __init__(self) -> None:
        self.requests: list[Any] = []
        self.responses: list[tuple[int, Any]] = []
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._make_handler())
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}/webhook/consultas"

    def start(self) -> "MockWebhook":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)

    def enqueue(self, body: Any, status: int = 200) -> None:
        self.responses.append((status, body))

    def __enter__(self) -> "MockWebhook":
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        webhook = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                try:
                    payload = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    payload = None
                webhook.requests.append(payload)

                if webhook.responses:
                    status, body = webhook.responses.pop(0)
                else:
                    status, body = 500, {"error": "sin respuesta configurada"}

                if callable(body):
                    result = body(payload)
                    if isinstance(result, tuple) and len(result) == 2:
                        status, body = result
                    else:
                        body = result

                data = json.dumps(body, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args: object) -> None:
                return

        return Handler
