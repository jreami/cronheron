"""Loopback-only HTTP server behind ``cronheron ui``."""

from __future__ import annotations

import ipaddress
import json
import secrets
import socket
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .api import Api
from .parser import CronError
from .ui import PAGE

MAX_BODY = 100_000
PROXY_HEADERS = ("forwarded", "via", "x-real-ip", "cf-connecting-ip", "true-client-ip")


def is_loopback(host: str) -> bool:
    """True for ``localhost`` and literal loopback addresses."""
    if host.lower() == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped.is_loopback
    return address.is_loopback


class CronServer(ThreadingHTTPServer):
    """A threading server that only ever binds to a loopback address."""

    daemon_threads = True

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 4141,
        file: str | Path | None = None,
        tz: str = "UTC",
    ) -> None:
        if not is_loopback(host):
            raise CronError(f"refusing to bind to non-loopback host {host!r}")
        self.api = Api(file, tz)
        if ":" in host:
            self.address_family = socket.AF_INET6
        super().__init__((host, port), Handler)

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A browser closing a connection early is normal; do not print a traceback."""
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)

    @property
    def url(self) -> str:
        host, port = str(self.server_address[0]), self.server_address[1]
        return f"http://[{host}]:{port}/" if ":" in host else f"http://{host}:{port}/"


class Handler(BaseHTTPRequestHandler):
    server: CronServer
    server_version = "cronheron"
    sys_version = ""
    timeout = 10

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the terminal quiet."""

    def _allowed_authorities(self) -> set[str]:
        port = self.server.server_address[1]
        hosts = ["localhost", "127.0.0.1", "[::1]", str(self.server.server_address[0])]
        names = {f"{host}:{port}" for host in hosts}
        if port == 80:
            names.update(hosts)
        return names

    def _rejection(self) -> str | None:
        """Return why this request must be refused, or ``None``."""
        if not is_loopback(str(self.client_address[0])):
            return "non-loopback client"
        for name in self.headers:
            lowered = name.lower()
            if lowered in PROXY_HEADERS or lowered.startswith("x-forwarded-"):
                return "proxied requests are not accepted"
        allowed = self._allowed_authorities()
        hosts = self.headers.get_all("Host") or []
        if len(hosts) != 1 or hosts[0].lower() not in allowed:
            return "unexpected Host header"  # blocks DNS rebinding
        origin = self.headers.get("Origin")
        if origin is not None and origin.lower() not in {f"http://{a}" for a in allowed}:
            return "cross-origin request"
        if self.headers.get("Sec-Fetch-Site", "none") not in ("same-origin", "none"):
            return "cross-site request"
        return None

    def _send(
        self, status: HTTPStatus, body: bytes, content_type: str, nonce: str | None = None
    ) -> None:
        policy = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        if nonce:
            policy += (
                f"; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'"
                "; img-src data:"
            )
        self.send_response(status)
        for name, value in (
            ("Content-Type", content_type),
            ("Content-Length", str(len(body))),
            ("Content-Security-Policy", policy),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "no-referrer"),
            ("Cross-Origin-Resource-Policy", "same-origin"),
            ("Cache-Control", "no-store"),
        ):
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode()
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 (name required by BaseHTTPRequestHandler)
        reason = self._rejection()
        if reason:
            self._json(HTTPStatus.FORBIDDEN, {"error": reason})
            return
        url = urlsplit(self.path)
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        try:
            if url.path == "/":
                nonce = secrets.token_urlsafe(16)
                page = PAGE.replace("__NONCE__", nonce).encode()
                self._send(HTTPStatus.OK, page, "text/html; charset=utf-8", nonce)
            elif url.path in ("/api/meta", "/api/explain", "/api/calendar", "/api/file"):
                self._json(HTTPStatus.OK, self.server.api.handle(url.path, query))
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        except (CronError, OverflowError) as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    do_HEAD = do_GET

    def do_POST(self) -> None:  # noqa: N802
        """``/api/inspect`` checks pasted text. Nothing is stored or executed."""
        reason = self._rejection()
        if reason:
            self._json(HTTPStatus.FORBIDDEN, {"error": reason})
            return
        if urlsplit(self.path).path != "/api/inspect":
            self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return
        # A JSON content type cannot be sent cross-origin without a preflight.
        if self.headers.get_content_type() != "application/json":
            self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "send application/json"})
            return
        length = self.headers.get("Content-Length", "")
        if not (length.isascii() and length.isdigit() and len(length) <= 7):
            self._json(HTTPStatus.LENGTH_REQUIRED, {"error": "Content-Length required"})
            return
        if int(length) > MAX_BODY:
            # Read and discard it first: replying mid-upload resets the connection on macOS.
            remaining = int(length)
            while remaining and (chunk := self.rfile.read(min(remaining, 65536))):
                remaining -= len(chunk)
            self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "text is too large"})
            return
        try:
            raw = self.rfile.read(int(length))
            try:
                data = json.loads(raw)
            except (ValueError, RecursionError) as exc:
                raise CronError("the body is not valid JSON") from exc
            self._json(HTTPStatus.OK, self.server.api.inspect(data))
        except (CronError, OverflowError) as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})


def serve(host: str, port: int, file: str | None, tz: str) -> None:
    """Run the dashboard until interrupted."""
    with CronServer(host, port, file, tz) as server:
        print(f"cronheron dashboard: {server.url}  (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")
