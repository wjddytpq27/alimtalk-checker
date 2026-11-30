"""알림톡 검수 — 로컬 MVP 서버.

표준 라이브러리만 쓴다. 실행: python3 app.py [--port 8787]  (docs/ 를 그대로 서빙)
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from checker.engine import check, normalize_template_type
from checker.lexicon import BUTTON_TYPES, CHECK_META, LIMITS, TEMPLATE_TYPES
from checker.samples import public_samples

ROOT = Path(__file__).resolve().parent

WEB = ROOT / "docs"
MAX_BODY = 64 * 1024

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")


class Handler(BaseHTTPRequestHandler):
    server_version = "alimtalk-checker/0.1"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 요청 로그는 조용히 둔다.
        pass

    # ------------------------------------------------------------------ util
    def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self'; "
            "script-src 'self'; font-src 'self'; connect-src 'self' https://*.workers.dev; base-uri 'none'; form-action 'none'",
        )
        if extra:
            for key, value in extra.items():
                self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", {"Cache-Control": "no-store"})

    def _error(self, status: int, message: str):
        self._json(status, {"ok": False, "error": message})

    # ------------------------------------------------------------------- GET
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            self._json(200, {"ok": True})
            return
        if path == "/api/meta":
            self._json(
                200,
                {
                    "ok": True,
                    "checks": CHECK_META,
                    "limits": LIMITS,
                    "button_types": BUTTON_TYPES,
                    "template_types": TEMPLATE_TYPES,
                    "template_limits": {"extra_chars": 500, "channel_notice_chars": 80},
                    "disclaimer": "카카오 심사 결과를 보장하지 않습니다. 반려 가능성을 줄이는 사전 점검입니다.",
                },
            )
            return
        if path == "/api/samples":
            self._json(200, {"ok": True, "samples": public_samples()})
            return
        if path in ("/", "/index.html"):
            self._serve_file(WEB / "index.html")
            return
        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            self._serve_file(WEB / rel)
            return
        if path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
            return
        if path.startswith("/api/"):
            self._error(404, "not_found")
            return
        rel = path.lstrip("/")
        if rel:
            self._serve_file(WEB / rel)
            return
        self._error(404, "not_found")

    def do_HEAD(self):
        self.do_GET()

    def _serve_file(self, target: Path):
        try:
            resolved = target.resolve()
            if WEB.resolve() not in resolved.parents and resolved != WEB.resolve():
                self._error(403, "forbidden")
                return
            if not resolved.is_file():
                self._error(404, "not_found")
                return
            data = resolved.read_bytes()
        except OSError:
            self._error(404, "not_found")
            return
        ctype = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        cache = "public, max-age=3600" if resolved.suffix in (".css", ".js", ".woff2") else "no-cache"
        self._send(200, data, ctype, {"Cache-Control": cache})

    # ------------------------------------------------------------------ POST
    def do_POST(self):
        path = urlparse(self.path).path
        if path != "/api/check":
            self._error(404, "not_found")
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._error(400, "invalid_length")
            return
        if length <= 0:
            self._error(400, "empty_body")
            return
        if length > MAX_BODY:
            self._error(413, "payload_too_large")
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._error(400, "invalid_json")
            return
        if not isinstance(payload, dict):
            self._error(400, "invalid_payload")
            return
        body = payload.get("body", "")
        if not isinstance(body, str):
            self._error(400, "invalid_body")
            return
        if len(body) > 20_000:
            self._error(413, "body_too_long")
            return
        buttons = payload.get("buttons", [])
        if not isinstance(buttons, list):
            self._error(400, "invalid_buttons")
            return
        template_type = payload.get("template_type", "BA")
        if not isinstance(template_type, str):
            self._error(400, "invalid_template_type")
            return
        extra = payload.get("extra", "")
        if not isinstance(extra, str):
            self._error(400, "invalid_extra")
            return
        if len(extra) > 5_000:
            self._error(413, "extra_too_long")
            return
        result = check(body, buttons, normalize_template_type(template_type), extra)
        self._json(200, {"ok": True, **result})


def main() -> int:
    parser = argparse.ArgumentParser(description="알림톡 검수 로컬 서버")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8787")))
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    host = "127.0.0.1" if args.host in ("0.0.0.0", "") else args.host
    print(f"알림톡 검수 — http://{host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
