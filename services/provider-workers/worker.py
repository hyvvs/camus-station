"""A private process per Partner or graph operation. No ports or shared queues."""
import asyncio
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
LIMIT = 32 * 1024 * 1024


def enabled(profile):
    return profile in {"matrix", "light", "graph"} and (ROOT / profile / "camus-profile.json").is_file()


def frame(item):
    raw = json.dumps(item, allow_nan=False, separators=(",", ":")).encode() + b"\n"
    if len(raw) > LIMIT:
        raise ValueError("Provider message exceeds the private pipe limit")
    return raw


class WorkerError(RuntimeError):
    def __init__(self, kind, details=None):
        super().__init__("The optional provider could not complete this operation.")
        self.kind = kind
        self.details = details


class Worker:
    """Bounded JSON over anonymous pipes. Inputs never enter command lines or logs."""

    def __init__(self, profile, on_event=None):
        self.profile = profile
        self.on_event = on_event
        self.process = None
        self.receiver = None
        self.pending = {}
        self.sequence = 0

    async def open(self):
        if not enabled(self.profile):
            raise WorkerError("unavailable")
        env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "SSL_CERT_FILE",
               "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "TZ") if k in os.environ}
        env.update(PIP_NO_INDEX="1", HF_HUB_OFFLINE="1", LITELLM_LOCAL_MODEL_COST_MAP="True",
                   TIKTOKEN_CACHE_DIR=str(ROOT / self.profile), RAYON_NUM_THREADS="2")
        self.process = await asyncio.create_subprocess_exec(
            sys.executable, "-I", "-B", str(ROOT / "worker.py"), self.profile,
            env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, limit=LIMIT,
        )
        self.receiver = asyncio.create_task(self._receive())
        return self

    async def _receive(self):
        try:
            while line := await self.process.stdout.readline():
                packet = json.loads(line)
                if "event" in packet:
                    if self.on_event:
                        await self.on_event(packet)
                    continue
                reply = self.pending.get(packet["id"])
                if reply and not reply.done():
                    if "error" in packet:
                        reply.set_exception(WorkerError(packet["error"], packet.get("details")))
                    else:
                        reply.set_result(packet["result"])
        finally:
            for reply in self.pending.values():
                if not reply.done():
                    reply.set_exception(WorkerError("closed"))
            self.process.stdin.close()

    async def request(self, method, **args):
        if not self.receiver or self.receiver.done():
            raise WorkerError("closed")
        self.sequence += 1
        key = self.sequence
        data = frame({"id": key, "method": method, "args": args})
        reply = self.pending[key] = asyncio.get_running_loop().create_future()
        try:
            self.process.stdin.write(data)
            await self.process.stdin.drain()
            return await reply
        finally:
            self.pending.pop(key, None)
            if not reply.cancelled() and reply.done():
                reply.exception()

    async def close(self, grace=4):
        if self.process is None:
            return
        self.process.stdin.close()
        try:
            await asyncio.wait_for(self.process.wait(), grace)
        except asyncio.TimeoutError:
            pass
        finally:
            if self.process.returncode is None:
                self.process.kill()
                await self.process.wait()
            self.receiver.cancel()
            await asyncio.gather(self.receiver, return_exceptions=True)
            self.process = None

    async def __aenter__(self):
        return await self.open()

    async def __aexit__(self, *exc):
        if exc[0] is asyncio.CancelledError and self.process.returncode is None:
            self.process.terminate()
        await self.close()


async def _serve(profile, output):
    def send(data):
        output.write(frame(data))
        output.flush()

    if profile == "matrix":
        from matrix_bridge import Session
    else:
        from graph_bridge import Session
    session = Session(profile, send)
    if profile != "matrix":
        import signal
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    reader = asyncio.StreamReader(limit=LIMIT)
    transport, _ = await asyncio.get_running_loop().connect_read_pipe(
        lambda: asyncio.StreamReaderProtocol(reader), sys.stdin.buffer)
    try:
        while line := await reader.readline():
            item = json.loads(line)
            try:
                result = await session.call(item["method"], item["args"])
                send({"id": item["id"], "result": result})
            except Exception as exc:
                send({"id": item["id"], "error": type(exc).__name__, "details": session.failure(exc)})
    finally:
        transport.close()
        await session.close()


if __name__ == "__main__":
    # Keep SDK chatter outside the protocol even when it writes to fd 1.
    output = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    profile = sys.argv[1]
    if not enabled(profile):
        raise SystemExit(2)
    sys.path[:0] = [str(ROOT / profile), str(ROOT), "/app"]
    asyncio.run(_serve(profile, output))
