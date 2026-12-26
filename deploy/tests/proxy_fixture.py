"""Synthetic upstream with strict fixture auth, streaming, and native WebSocket.

Used only for disposable transport verification, never as an application
gateway, production auth service or upstream implementation.
"""

from __future__ import annotations

import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import socket
import struct
import threading
import time
from urllib.parse import urlsplit


WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
ROLE = os.environ.get("PROXY_FIXTURE_ROLE", "backend")
PORT = int(os.environ.get("PROXY_FIXTURE_PORT", "9000"))
DROP_COUNTS: dict[str, int] = {}
DROP_LOCK = threading.Lock()


def count_drop(key: str) -> int:
    with DROP_LOCK:
        DROP_COUNTS[key] = DROP_COUNTS.get(key, 0) + 1
        return DROP_COUNTS[key]


def exact(socket, size: int) -> bytes:
    received = bytearray()
    while len(received) < size:
        chunk = socket.recv(size - len(received))
        if not chunk:
            raise ConnectionError("client disconnected")
        received.extend(chunk)
    return bytes(received)


class Fixture(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format_string: str, *args: object) -> None:
        # No request cookies, tokens or learner content in diagnostic logs.
        pass

    def do_GET(self) -> None:
        pathname = urlsplit(self.path).path
        if pathname in ("/gateway/auth/verify", "/gateway/auth/openmaic/assertion", "/gateway/auth/native/tutor", "/gateway/auth/native/classroom"):
            if self.headers.get("X-Gateway-Internal-Secret") != "synthetic-proxy-only-internal-secret":
                self.send_response(403)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            authorized = self.headers.get("Cookie", "") == "proxy_probe=allowed"
            continuous = '/native/' in pathname
            if continuous and self.headers.get('X-Forwarded-Uri', '').endswith('/api/drop-auth-read'):
                if count_drop(pathname.rsplit('/', 1)[-1] + ':auth') <= 2:
                    self.close_connection = True
                    self.connection.shutdown(socket.SHUT_RDWR)
                    return
            if continuous:
                uri = self.headers.get('X-Forwarded-Uri', '')
                method = self.headers.get('X-Forwarded-Method', '')
                expected = '/native/tutor/' if pathname.endswith('/tutor') else '/api/'
                invalid = not uri.startswith(expected) or method not in {'GET', 'HEAD', 'POST'} or '..' in uri or '%' in uri
                origin = self.headers.get('Origin')
                invalid = invalid or (origin and origin != 'http://shell.localhost') or (method == 'POST' and origin != 'http://shell.localhost')
                if invalid:
                    body=json.dumps({'uri':uri,'method':method,'origin':origin,'expected':expected}).encode(); self.send_response(403); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body); return
            self.send_response(204 if authorized else 401)
            if authorized and continuous:
                self.send_header('Authorization', 'Bearer synthetic-native-tutor' if pathname.endswith('/tutor') else 'Bearer synthetic-owner-assertion')
                if pathname.endswith('/tutor'): self.send_header('Cookie', 'dt_token=synthetic-native-tutor')
            if authorized and pathname.endswith("/assertion"):
                self.send_header("Authorization", "Bearer synthetic-owner-assertion")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if pathname in {"/stream", "/api/stream"}:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for event in (b"data: first\n\n", b"data: second\n\n"):
                self.wfile.write(f"{len(event):X}\r\n".encode("ascii") + event + b"\r\n")
                self.wfile.flush()
                time.sleep(0.85)
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
            return

        if pathname == '/api/file':
            payload = bytes(range(256)) * 8
            if self.headers.get('Range') == 'bytes=1-3':
                self.send_response(206); payload = payload[1:4]
                self.send_header('Content-Range', 'bytes 1-3/2048')
            else:
                self.send_response(200)
            self.send_header('Content-Type', 'application/octet-stream')
            self.send_header('Content-Disposition', 'attachment; filename="probe.bin"')
            self.send_header('Content-Length', str(len(payload))); self.end_headers(); self.wfile.write(payload); return

        if pathname == "/ws":
            if ROLE != "backend":
                self.send_error(426, "The frontend cannot accept the API WebSocket")
                return
            if (self.headers.get("Upgrade", "").lower() != "websocket"
                    or "upgrade" not in self.headers.get("Connection", "").lower()):
                self.send_error(400, "WebSocket upgrade required")
                return
            key = self.headers.get("Sec-WebSocket-Key", "")
            if not key:
                self.send_error(400, "Missing WebSocket key")
                return
            accept = base64.b64encode(
                hashlib.sha1((key + WS_GUID).encode("ascii")).digest()
            ).decode("ascii")
            self.send_response(101, "Switching Protocols")
            self.send_header("Connection", "Upgrade")
            self.send_header("Upgrade", "websocket")
            self.send_header("Sec-WebSocket-Accept", accept)
            self.end_headers()
            self.wfile.flush()

            # One RFC 6455 client-to-server masked text frame, then echo it.
            head = exact(self.connection, 2)
            length = head[1] & 0x7F
            if length == 126:
                length = struct.unpack("!H", exact(self.connection, 2))[0]
            elif length == 127:
                length = struct.unpack("!Q", exact(self.connection, 8))[0]
            if not (head[1] & 0x80) or length > 1024:
                raise ValueError("expected a bounded masked client frame")
            mask = exact(self.connection, 4)
            payload = exact(self.connection, length)
            decoded = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
            if head[0] & 0x0F != 1:
                raise ValueError("expected text frame")
            self.connection.sendall(bytes((0x81, len(decoded))) + decoded)
            self.close_connection = True
            return

        if pathname in {'/api/drop-read', '/api/drop-always'}:
            kind = 'tutor' if self.headers.get('Authorization') == 'Bearer synthetic-native-tutor' else 'classroom'
            count = count_drop(kind + ':' + pathname.rsplit('/', 1)[-1])
            if count <= 2 or pathname == '/api/drop-always':
                self.close_connection = True
                self.connection.shutdown(socket.SHUT_RDWR)
                return
        reply = json.dumps({
            "path": self.path,
            "role": ROLE,
            "forwarded_host": self.headers.get("X-Forwarded-Host", ""),
            "host": self.headers.get("Host", ""),
            "upgrade": self.headers.get("Upgrade", ""),
            "authorization": self.headers.get("Authorization", ""),
            "internal_secret_seen": bool(self.headers.get("X-Gateway-Internal-Secret")),
            "trusted_proxy_secret_seen": self.headers.get("X-Gateway-Internal-Secret") == "synthetic-proxy-only-internal-secret",
            "cookie_seen": bool(self.headers.get("Cookie")),
            "native_cookie_only": self.headers.get("Cookie") == "dt_token=synthetic-native-tutor",
            "drop_counts": DROP_COUNTS if pathname == '/api/drop-counts' else {},
        }).encode("utf8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        if urlsplit(self.path).path.rstrip("/") in {"/api/generate/tts", "/api/transcription", "/api/other"}:
            if body in (b"400", b"413", b"429", b"500", b"502"):
                reply = b'{"error":"synthetic-provider-detail"}'
                self.send_response(int(body))
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)
                return
        if urlsplit(self.path).path == '/api/drop-write':
            kind = 'tutor' if self.headers.get('Authorization') == 'Bearer synthetic-native-tutor' else 'classroom'
            count_drop(kind + ':write')
            self.close_connection = True
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        reply = json.dumps({'path': self.path, 'bodyLength': len(body), 'bodySha256': hashlib.sha256(body).hexdigest(), 'contentType': self.headers.get('Content-Type'), 'cookie_seen': bool(self.headers.get('Cookie')), 'native_cookie_only': self.headers.get('Cookie') == 'dt_token=synthetic-native-tutor', 'authorization': self.headers.get('Authorization'), 'internal_secret_seen': bool(self.headers.get('X-Gateway-Internal-Secret'))}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(reply))); self.end_headers(); self.wfile.write(reply)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Fixture).serve_forever()
