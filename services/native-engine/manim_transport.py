"""Private streaming transport to the one-job native render worker.

Only a boot nonce and operation/material data are sent. Never ambient HTTP
proxy settings, app tokens, provider configuration, cookies or headers.
"""
import asyncio
import base64
import json
from pathlib import PurePosixPath

import httpx


class ContainedRenderError(RuntimeError):
    pass


def output_path(value):
    if not isinstance(value, str) or "\\" in value or "\x00" in value:
        raise ContainedRenderError("Invalid worker output path")
    path = PurePosixPath(value)
    if (path.is_absolute() or len(path.parts) < 2 or
            path.parts[0] not in {"source", "artifacts", "meta"} or
            any(p.startswith(".") for p in path.parts)):
        raise ContainedRenderError("Worker output escapes the native render directories")
    return path.as_posix()


class RenderTransport:
    def __init__(self, endpoint):
        self.endpoint = endpoint.rstrip("/")
        self.lock = asyncio.Lock()
        self.last_boot = None

    async def ready(self, client, previous=None):
        async with asyncio.timeout(90):
            while True:
                try:
                    response = await client.get(self.endpoint + "/health")
                    if response.status_code == 200:
                        value = response.json()
                        if (value.get("ready") is True and isinstance(value.get("boot"), str)
                                and len(value["boot"]) == 48 and value["boot"] != previous):
                            return value["boot"]
                except (httpx.TransportError, ValueError):
                    pass
                await asyncio.sleep(.2)

    async def run(self, request, progress=None):
        async with self.lock:
            async with httpx.AsyncClient(trust_env=False, follow_redirects=False,
                                         timeout=httpx.Timeout(1810, connect=5)) as client:
                boot = await self.ready(client, self.last_boot)
                terminal = False
                files = {}
                current = None
                size = received = 0
                try:
                    async with client.stream("POST", self.endpoint + "/job", json={**request, "boot": boot}) as response:
                        if response.status_code != 200:
                            raise ContainedRenderError("Contained renderer is busy or restarting; retry this operation")
                        async for line in response.aiter_lines():
                            if len(line) > 100000:
                                raise ContainedRenderError("Oversized worker event")
                            item = json.loads(line)
                            kind = item.get("type")
                            if kind == "progress":
                                if progress:
                                    await progress(str(item["message"])[:16000], bool(item["raw"]))
                            elif kind == "file":
                                if current is not None or len(files) >= 1024:
                                    raise ContainedRenderError("Invalid worker file sequence")
                                current = output_path(item["path"])
                                size = item["size"]
                                if current in files or type(size) is not int or not 0 <= size <= 128*1024*1024:
                                    raise ContainedRenderError("Invalid worker file size or duplicate path")
                                files[current] = bytearray()
                            elif kind == "chunk":
                                if current is None:
                                    raise ContainedRenderError("Unexpected worker file chunk")
                                data = base64.b64decode(item["data"], validate=True)
                                received += len(data)
                                files[current].extend(data)
                                if received > 128*1024*1024 or len(files[current]) > size:
                                    raise ContainedRenderError("Contained output exceeded its limit")
                            elif kind == "end-file":
                                if current is None or len(files[current]) != size:
                                    raise ContainedRenderError("Incomplete worker file")
                                current = None
                            elif kind == "error":
                                raise ContainedRenderError(str(item["message"])[:16000])
                            elif kind == "result":
                                if current is not None:
                                    raise ContainedRenderError("Incomplete worker output")
                                terminal = True
                                result = item["value"]
                                break
                            else:
                                raise ContainedRenderError("Unknown worker event")
                    if not terminal:
                        raise ContainedRenderError("Contained renderer stopped before producing a result")
                    return result, files
                except (httpx.HTTPError, ValueError, KeyError) as exc:
                    raise ContainedRenderError("Contained renderer connection failed; retry the operation") from exc
                finally:
                    # No retry of a submitted scene: it might already have run.
                    # Cancellation closes the only job connection. A later call
                    # must observe a fresh container boot before submitting.
                    self.last_boot = boot
