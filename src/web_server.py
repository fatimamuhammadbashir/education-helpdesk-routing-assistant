"""Local JSON API and static host for the Triage Desk browser app.

The deterministic parser, classifier, routing, review, override and storage
modules are reused unchanged. This module adds a small standard-library HTTP
server, optional static hosting for the built React app, local-only CORS and
the safety headers expected by a browser client.
"""

from __future__ import annotations

import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__
from .errors import (
    AppError,
    OverrideError,
    ParseError,
    ReviewError,
    StorageError,
    ValidationError,
)
from .pipeline import route_summary
from .service import APP_NAME, SERVICE_NAME, HelpdeskService, ticket_summary
from .ticket_parser import TICKET_ID_RE

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATIC_DIR = PROJECT_ROOT / "frontend" / "dist"
DEFAULT_CORS_ORIGINS = (
    "http://localhost:5176",
    "http://127.0.0.1:5176",
)
MAX_BODY_BYTES = 256 * 1024

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

STATIC_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "base-uri 'none'; "
    "form-action 'none'; "
    "frame-ancestors 'none'"
)


class HttpError(Exception):
    def __init__(self, status: int, error_type: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.error_type = error_type
        self.message = message


def _as_int(value: str, name: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number.") from None


def _limit(params: dict, default: int, minimum: int, maximum: int) -> int:
    if "limit" not in params:
        return default
    value = _as_int(params["limit"][0], "limit")
    if value < minimum or value > maximum:
        raise ValueError(f"limit must be between {minimum} and {maximum}.")
    return value


def _valid_ticket_id(ticket_id: str) -> bool:
    return bool(TICKET_ID_RE.fullmatch(ticket_id.strip().upper()))


def _app_error_status(exc: AppError) -> int:
    if isinstance(exc, StorageError):
        if "not found" in exc.message.casefold():
            return 404
        return 400
    if isinstance(exc, ReviewError):
        return 409
    if isinstance(exc, (ValidationError, ParseError, OverrideError)):
        return 400
    return 400


class HelpdeskHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        address,
        service: HelpdeskService,
        *,
        static_dir: str | Path | None = None,
        cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS,
    ) -> None:
        super().__init__(address, WebHandler)
        self.service = service
        self.static_dir = Path(static_dir) if static_dir else DEFAULT_STATIC_DIR
        self.cors_origins = set(cors_origins)


class WebHandler(BaseHTTPRequestHandler):
    server_version = f"TriageDesk/{__version__}"

    @property
    def app_server(self) -> HelpdeskHTTPServer:
        return self.server  # type: ignore[return-value]

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        return

    def do_OPTIONS(self) -> None:  # noqa: N802 - stdlib naming
        self.send_response(204)
        self._cors_headers()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        params = parse_qs(parsed.query, keep_blank_values=True)
        try:
            if path == "/api" or path.startswith("/api/"):
                api_path = path[4:].rstrip("/") or "/"
                self._handle_api_get(api_path, params)
                return
            self._serve_static(path)
        except HttpError as exc:
            self._error(exc.status, exc.error_type, exc.message)
        except AppError as exc:
            self._send_json(_app_error_status(exc), exc.to_dict())
        except ValueError as exc:
            self._error(400, "invalid_request", str(exc))
        except Exception as exc:  # pragma: no cover - defensive boundary
            print(f"Unexpected server error: {exc}", file=sys.stderr)
            self._error(500, "internal_error", "Unexpected server error.")

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            if not (path == "/api" or path.startswith("/api/")):
                self._error(404, "not_found", "Unknown API endpoint.")
                return
            api_path = path[4:].rstrip("/") or "/"
            self._handle_api_post(api_path)
        except HttpError as exc:
            self._error(exc.status, exc.error_type, exc.message)
        except AppError as exc:
            self._send_json(_app_error_status(exc), exc.to_dict())
        except ValueError as exc:
            self._error(400, "invalid_request", str(exc))
        except Exception as exc:  # pragma: no cover - defensive boundary
            print(f"Unexpected server error: {exc}", file=sys.stderr)
            self._error(500, "internal_error", "Unexpected server error.")

    def do_PUT(self) -> None:  # noqa: N802 - stdlib naming
        self._method_not_allowed()

    def do_PATCH(self) -> None:  # noqa: N802 - stdlib naming
        self._method_not_allowed()

    def do_DELETE(self) -> None:  # noqa: N802 - stdlib naming
        self._method_not_allowed()

    def _handle_api_get(self, path: str, params: dict) -> None:
        service = self.app_server.service

        if path == "/health":
            self._send_json(200, service.health())
            return

        if path == "/meta":
            self._send_json(200, service.meta())
            return

        if path == "/categories":
            catalog = service.category_catalog()
            self._send_json(
                200,
                {
                    "version": catalog["version"],
                    "count": len(catalog["categories"]),
                    "fallback": catalog["fallback"],
                    "categories": catalog["categories"],
                },
            )
            return

        if path == "/tickets":
            limit = _limit(params, default=50, minimum=1, maximum=200)
            records, total = service.list_tickets(limit)
            self._send_json(
                200,
                {
                    "count": len(records),
                    "total": total,
                    "limit": limit,
                    "tickets": [ticket_summary(record) for record in records],
                },
            )
            return

        if path.startswith("/tickets/"):
            ticket_id = path[len("/tickets/") :].strip("/")
            if not ticket_id or not _valid_ticket_id(ticket_id):
                self._error(404, "not_found", "Ticket not found.")
                return
            try:
                record = service.get_ticket(ticket_id)
            except StorageError:
                self._error(404, "not_found", "Ticket not found.")
                return
            self._send_json(200, record)
            return

        if path == "/queue":
            records = service.queue()
            self._send_json(
                200,
                {
                    "count": len(records),
                    "tickets": [ticket_summary(record) for record in records],
                },
            )
            return

        if path == "/events":
            limit = _limit(params, default=20, minimum=1, maximum=100)
            events = service.events(limit)
            self._send_json(
                200,
                {"count": len(events), "events": events},
            )
            return

        self._error(404, "not_found", "Unknown API endpoint.")

    def _handle_api_post(self, path: str) -> None:
        service = self.app_server.service

        if path == "/tickets":
            payload = self._read_json(allow_list=True)
            records = service.create_tickets(payload)
            self._send_json(
                201,
                {
                    "count": len(records),
                    "summary": route_summary(records),
                    "tickets": records,
                },
            )
            return

        if path.startswith("/tickets/") and path.endswith("/review"):
            ticket_id = path[len("/tickets/") : -len("/review")].strip("/")
            self._require_ticket_id(ticket_id)
            payload = self._expect_object(self._read_json())
            category_id = payload.get("category_id", payload.get("category"))
            if not isinstance(category_id, str) or not category_id.strip():
                raise HttpError(
                    400, "invalid_request", "category_id is required."
                )
            reviewer = payload.get("reviewer")
            note = payload.get("note", "")
            if not isinstance(reviewer, str):
                raise HttpError(400, "invalid_request", "reviewer must be a string.")
            if not isinstance(note, str):
                raise HttpError(400, "invalid_request", "note must be a string.")
            record = service.review(
                ticket_id,
                category_id=category_id,
                reviewer=reviewer,
                note=note,
            )
            self._send_json(200, record)
            return

        if path.startswith("/tickets/") and path.endswith("/override"):
            ticket_id = path[len("/tickets/") : -len("/override")].strip("/")
            self._require_ticket_id(ticket_id)
            payload = self._expect_object(self._read_json())
            category_id = payload.get("category_id", payload.get("category"))
            if not isinstance(category_id, str) or not category_id.strip():
                raise HttpError(
                    400, "invalid_request", "category_id is required."
                )
            reviewer = payload.get("reviewer")
            reason = payload.get("reason")
            if not isinstance(reviewer, str):
                raise HttpError(400, "invalid_request", "reviewer must be a string.")
            if not isinstance(reason, str):
                raise HttpError(400, "invalid_request", "reason must be a string.")
            record = service.override(
                ticket_id,
                category_id=category_id,
                reviewer=reviewer,
                reason=reason,
            )
            self._send_json(200, record)
            return

        self._error(404, "not_found", "Unknown API endpoint.")

    def _require_ticket_id(self, ticket_id: str) -> None:
        if not ticket_id or not _valid_ticket_id(ticket_id):
            raise HttpError(404, "not_found", "Ticket not found.")

    def _expect_object(self, payload: object) -> dict:
        if not isinstance(payload, dict):
            raise HttpError(400, "invalid_request", "Request body must be a JSON object.")
        return payload

    def _read_json(self, *, allow_list: bool = False) -> object:
        content_type = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if content_type != "application/json":
            raise HttpError(
                415,
                "unsupported_media_type",
                "Content-Type must be application/json.",
            )
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise HttpError(411, "length_required", "Content-Length is required.")
        try:
            length = int(raw_length)
        except ValueError:
            raise HttpError(400, "invalid_request", "Invalid Content-Length.") from None
        if length < 1:
            raise HttpError(400, "invalid_request", "Request body must not be empty.")
        if length > MAX_BODY_BYTES:
            raise HttpError(413, "payload_too_large", "Request body is too large.")
        body = self.rfile.read(length)
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            raise HttpError(400, "invalid_request", "Request body must be UTF-8.") from None
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            raise HttpError(400, "invalid_request", "Request body is not valid JSON.") from None
        if isinstance(payload, list):
            if not allow_list:
                raise HttpError(
                    400, "invalid_request", "Request body must be a JSON object."
                )
            return payload
        if not isinstance(payload, dict):
            raise HttpError(
                400,
                "invalid_request",
                "Request body must be a JSON object or list of tickets.",
            )
        return payload

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: int, error_type: str, message: str) -> None:
        self._send_json(status, {"error": {"type": error_type, "message": message}})

    def _method_not_allowed(self) -> None:
        body = json.dumps(
            {
                "error": {
                    "type": "method_not_allowed",
                    "message": "This API supports GET, POST and OPTIONS.",
                }
            },
            indent=2,
        ).encode("utf-8")
        self.send_response(405)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Allow", "GET, POST, OPTIONS")
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _cors_headers(self) -> None:
        origin = self.headers.get("Origin")
        if origin and origin in self.app_server.cors_origins:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def _serve_static(self, path: str) -> None:
        static_dir = self.app_server.static_dir
        index = static_dir / "index.html"
        if not index.exists():
            self._error(
                404,
                "frontend_not_built",
                (
                    "Frontend build not found. Run 'npm install' and "
                    "'npm run build' inside frontend/, or use 'npm run dev'."
                ),
            )
            return

        relative = path.lstrip("/")
        candidate = (static_dir / relative).resolve() if relative else index.resolve()
        try:
            candidate.relative_to(static_dir.resolve())
        except ValueError:
            candidate = index.resolve()

        if candidate.is_file():
            self._send_file(candidate)
            return
        if Path(relative).suffix:
            self._error(404, "not_found", "Static file not found.")
            return
        self._send_file(index.resolve())

    def _send_file(self, path: Path) -> None:
        try:
            body = path.read_bytes()
        except OSError as exc:
            self._error(500, "static_error", str(exc))
            return
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {
            "application/javascript",
            "application/json",
            "image/svg+xml",
        }:
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        if content_type.startswith("text/html"):
            self.send_header("Content-Security-Policy", STATIC_CSP)
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)


def create_web_server(
    service: HelpdeskService,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    static_dir: str | Path | None = None,
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS,
) -> HelpdeskHTTPServer:
    return HelpdeskHTTPServer(
        (host, port),
        service,
        static_dir=static_dir,
        cors_origins=cors_origins,
    )


def run_web_server(
    service: HelpdeskService,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    static_dir: str | Path | None = None,
) -> int:
    server = create_web_server(
        service,
        host=host,
        port=port,
        static_dir=static_dir,
    )
    actual_host, actual_port = server.server_address[:2]
    print(f"{APP_NAME} browser app: http://{actual_host}:{actual_port}")
    print(f"Frontend build: {server.static_dir}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()
    return 0


__all__ = [
    "create_web_server",
    "run_web_server",
    "HelpdeskHTTPServer",
    "DEFAULT_STATIC_DIR",
]
