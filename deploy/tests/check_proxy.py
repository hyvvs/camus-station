"""Stdlib-only, real HTTP/SSE/WebSocket probes against the disposable Caddy.

No upstream service, identity session, container storage or persistent data
is used. Does NOT prove production authentication or complete SSO.
"""

from __future__ import annotations

import base64
import hashlib
from http.client import HTTPConnection
import json
import os
import socket
import struct
import time


PORT = 18080
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
AUTH = {"Cookie": "proxy_probe=allowed"}


def request(host: str, path: str, *, authorized: bool = False, headers=None):
    conn = HTTPConnection("127.0.0.1", PORT, timeout=5)
    conn.request("GET", path, headers={"Host": host, **(AUTH if authorized else {}), **(headers or {})})
    result = conn.getresponse()
    status, body = result.status, result.read()
    conn.close()
    return status, body


def check_http():
    status, _ = request("unknown.localhost", "/")
    assert status == 404, ("unknown host", status)
    for host in ("shell.localhost", "tutor.localhost", "classroom.localhost"):
        status, _ = request(host, "/gateway/auth/openmaic/assertion", authorized=True)
        assert status == 404, ("assertion edge blockade", host, status)
        status, _ = request(host, "/gateway/auth/verify", authorized=True)
        assert status == 404, ("verify edge blockade", host, status)
        status, body = request(
            host, "/gateway/health", headers={
                "X-Gateway-Internal-Secret": "untrusted-client-attempt",
            }
        )
        assert (
            status == 200
            and json.loads(body)["path"] == "/gateway/health"
            and json.loads(body)["trusted_proxy_secret_seen"]
        ), (
            "unstripped gateway route and trusted proxy credential", host, status, body
        )
    status, body = request("shell.localhost", "/")
    assert status == 200 and json.loads(body)["path"] == "/", ("shell", status, body)
    for host in ("tutor.localhost", "classroom.localhost"):
        status, _ = request(host, "/")
        assert status == 401, ("fail-closed protected page", host, status)
        status, body = request(
            host, "/?source=proxy", authorized=True,
            headers={"Authorization": "Bearer client-forged-owner"}
        )
        assert (
            status == 200
            and json.loads(body)["path"] == "/?source=proxy"
            and not json.loads(body)["internal_secret_seen"]
        ), (
            "authorized upstream", host, status, body
        )
        if host == "tutor.localhost":
            assert json.loads(body)["role"] == "frontend", body
            assert json.loads(body)["authorization"] == "Bearer client-forged-owner", body
        else:
            assert json.loads(body)["authorization"] == "Bearer synthetic-owner-assertion", body
    status, body = request("tutor.localhost", "/health/ready", authorized=True)
    assert status == 200 and json.loads(body)["path"] == "/health/ready" and json.loads(body)["role"] == "backend", (
        "direct tutor backend health", status, body
    )
    print("PASS HTTP: host isolation, /gateway paths, private endpoints 404, internal secret stripped, auth denied/verified, classroom JWT copied")


def check_stream(host: str, path: str = "/stream"):
    conn = HTTPConnection("127.0.0.1", PORT, timeout=5)
    conn.request("GET", path, headers={"Host": host, **AUTH})
    response = conn.getresponse()
    assert response.status == 200, (host, response.status)
    assert response.getheader("Content-Type") == "text/event-stream"
    start = time.monotonic()
    first = response.read(len(b"data: first\n\n"))
    first_at = time.monotonic() - start
    second = response.read(len(b"data: second\n\n"))
    second_at = time.monotonic() - start
    assert response.read() == b""
    conn.close()
    assert first == b"data: first\n\n" and second == b"data: second\n\n", (first, second)
    assert first_at < 0.65, ("stream buffered first event", host, first_at)
    assert second_at - first_at >= 0.5, ("stream did not arrive progressively", host, first_at, second_at)
    print(f"PASS SSE {host}: first={first_at:.3f}s, second={second_at:.3f}s")


def exact(sock: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise AssertionError("websocket closed before response")
        data += part
    return bytes(data)


def check_websocket(*, authorized: bool, host: str = "tutor.localhost", path: str = "/ws"):
    with socket.create_connection(("127.0.0.1", PORT), timeout=5) as conn:
        conn.settimeout(5)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        lines = [
            f"GET {path} HTTP/1.1",
            f"Host: {host}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
        ]
        if authorized:
            lines.append("Cookie: proxy_probe=allowed")
        conn.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))
        response = bytearray()
        while b"\r\n\r\n" not in response:
            response.extend(conn.recv(4096))
        status_line = response.split(b"\r\n", 1)[0]
        if not authorized:
            assert b"401" in status_line, status_line
            print("PASS WS: unauthenticated upgrade denied by gateway")
            return
        assert b"101" in status_line, status_line
        expected = base64.b64encode(
            hashlib.sha1((key + WS_GUID).encode("ascii")).digest()
        ).decode("ascii")
        assert f"Sec-WebSocket-Accept: {expected}".lower().encode() in response.lower(), response
        payload, mask = b"echo", b"\x12\x34\x56\x78"
        framed = bytes((0x81, 0x80 | len(payload))) + mask + bytes(
            byte ^ mask[index % 4] for index, byte in enumerate(payload)
        )
        conn.sendall(framed)
        # In the successful case the 101 header is normally the only buffered
        # payload; accept early frame bytes as well for a fast proxy.
        remainder = bytes(response.split(b"\r\n\r\n", 1)[1])
        if remainder:
            assert remainder.startswith(b"\x81\x04echo"), remainder
        else:
            assert exact(conn, 2) == b"\x81\x04"
            assert exact(conn, 4) == payload
        print("PASS WS: 101 upgrade + masked text frame echo through Caddy")


if __name__ == "__main__":
    check_http()
    check_stream("tutor.localhost")
    check_stream("classroom.localhost")
    check_websocket(authorized=False)
    check_websocket(authorized=True)
