"""One original Manim render/probe per disposable, secret-free container boot.

No app mounts, credentials, Docker socket, shell endpoint or request-selected
execution backend. Progress is streamed; every terminal path exits PID 1's
child so Docker reaps all descendants and resets bounded tmpfs before reuse.
"""
import asyncio
import base64
import contextlib
import json
import os
from pathlib import Path, PurePosixPath
import secrets
import sys
import time

from containment import restrict_process
from manim_materials import material_path

MAX_BODY = 48 * 1024 * 1024
MAX_ASSETS = 32 * 1024 * 1024
MAX_OUTPUT = 128 * 1024 * 1024
BOOT = secrets.token_hex(24)
STARTED = time.monotonic()
CLAIMED = False
MIN_LIFETIME = 10.1  # Docker restart policy monitoring starts after ten seconds.


def materialize(assets, root):
    if not isinstance(assets, list) or len(assets) > 1024:
        raise ValueError("Too many render materials")
    total = 0
    seen = set()
    for asset in assets:
        path = material_path(asset["path"])
        if path.as_posix() in seen:
            raise ValueError("Duplicate render material")
        seen.add(path.as_posix())
        data = base64.b64decode(asset["data"], validate=True)
        total += len(data)
        if total > MAX_ASSETS:
            raise ValueError("Render materials exceed the worker limit")
        target = root.joinpath(*path.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


async def event(writer, value):
    writer.write(json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode() + b"\n")
    await writer.drain()


async def execute(request, writer):
    from deeptutor.agents.math_animator.renderer import ManimRenderService
    from deeptutor.agents.math_animator.layout_probe import geometry_review
    root = Path("/job/workspace")
    root.mkdir(parents=True)
    materialize(request.get("assets", []), root)
    os.chdir(root)
    os.environ["DEEPTUTOR_WORKSPACE_ROOT"] = str(root)
    code = request["code"]
    if not isinstance(code, str) or len(code.encode()) > 1024 * 1024:
        raise ValueError("Generated source exceeds the worker limit")
    if request["operation"] == "probe":
        result = await geometry_review(code)
        await event(writer, {"type": "result", "value": result.model_dump() if result else None})
        return
    if request["operation"] != "render":
        raise ValueError("Unknown render operation")
    async def progress(message, raw):
        await event(writer, {"type": "progress", "message": message, "raw": raw})
    renderer = ManimRenderService(request["turn_id"], progress,
                                  output_dir=root/(".camus-render-"+BOOT), workspace_root=root)
    result = await renderer.render(code=code, output_mode=request["output_mode"], quality=request["quality"])
    # Source, metadata and original copied artifacts are returned; transient
    # frame/TeX caches stay disposable. Never follow generated symlinks.
    total = 0
    for folder in (renderer.source_dir, renderer.artifacts_dir, renderer.meta_dir):
        for path in folder.rglob("*"):
            if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
                raise ValueError("Generated output contains a symbolic link")
            if not path.is_file():
                continue
            size = path.stat().st_size
            total += size
            if total > MAX_OUTPUT:
                raise ValueError("Generated output exceeds the worker limit")
            relative = path.relative_to(renderer.base_dir).as_posix()
            await event(writer, {"type": "file", "path": relative, "size": size})
            with path.open("rb") as handle:
                while data := handle.read(64 * 1024):
                    await event(writer, {"type": "chunk", "data": base64.b64encode(data).decode()})
            await event(writer, {"type": "end-file"})
    await event(writer, {"type": "result", "value": result.model_dump()})


async def response(writer, status, value):
    data = json.dumps(value).encode()
    writer.write(f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\nConnection: close\r\n\r\n".encode() + data)
    await writer.drain()


async def handle(reader, writer):
    global CLAIMED
    claimed = False
    try:
        header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        if len(header) > 8192:
            raise ValueError("Oversized header")
        lines = header.decode("ascii").split("\r\n")
        method, path, version = lines[0].split(" ")
        if method == "GET" and path == "/health":
            await response(writer, "200 OK", {"boot": BOOT, "ready": not CLAIMED and time.monotonic()-STARTED >= MIN_LIFETIME})
            return
        if method != "POST" or path != "/job" or CLAIMED or time.monotonic()-STARTED < MIN_LIFETIME:
            await response(writer, "409 Conflict", {"error": "Worker is restarting or busy"})
            return
        headers = {}
        for line in lines[1:]:
            if line:
                key, value = line.split(":", 1)
                key = key.strip().lower()
                if key in headers:
                    raise ValueError("Duplicate HTTP header")
                headers[key] = value.strip()
        size = int(headers.get("content-length", "0"))
        if "transfer-encoding" in headers or not 0 < size <= MAX_BODY:
            raise ValueError("Invalid request length")
        request = json.loads(await asyncio.wait_for(reader.readexactly(size), 60))
        if request.get("boot") != BOOT:
            await response(writer, "409 Conflict", {"error": "Stale worker generation"})
            return
        CLAIMED = claimed = True
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nConnection: close\r\n\r\n")
        await writer.drain()
        task = asyncio.create_task(execute(request, writer))
        disconnected = asyncio.create_task(reader.read(1))
        try:
            done, _ = await asyncio.wait((task, disconnected), timeout=1800, return_when=asyncio.FIRST_COMPLETED)
            if task in done:
                await task
            elif disconnected not in done:
                await event(writer, {"type": "error", "message": "Contained render exceeded its time limit"})
        except Exception as exc:
            # Delivered only on the private job connection; never Docker logs.
            with contextlib.suppress(Exception):
                await event(writer, {"type": "error", "message": str(exc)[:16000]})
        finally:
            task.cancel()
            disconnected.cancel()
    except (ValueError, KeyError, UnicodeError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, TimeoutError):
        if not claimed:
            with contextlib.suppress(Exception):
                await response(writer, "400 Bad Request", {"error": "Invalid render request"})
    finally:
        writer.close()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(writer.wait_closed(), 2)
        if claimed:
            os._exit(0)


async def main():
    # Keep only public runtime variables. No app/container environment is a
    # valid way to inject model credentials into this service.
    allowed = {"PATH", "LANG", "LC_ALL", "PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "PYTHONUNBUFFERED", "PYTHONIOENCODING"}
    clean = {key: value for key, value in os.environ.items() if key in allowed}
    clean.update(HOME="/job/home", XDG_CACHE_HOME="/job/cache", MPLCONFIGDIR="/job/matplotlib",
                 PYTHONUTF8="1", TMPDIR="/tmp", TMP="/tmp", TEMP="/tmp", MPLBACKEND="Agg")
    os.environ.clear()
    os.environ.update(clean)
    for path in ("/job/home", "/job/cache", "/job/matplotlib"):
        Path(path).mkdir(parents=True, exist_ok=True)
    server = await asyncio.start_server(handle, "0.0.0.0", 8086, limit=8192)
    restrict_process()
    # Native imports/process output are private job output, never daemon logs.
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    os.dup2(null, 2)
    os.close(null)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
