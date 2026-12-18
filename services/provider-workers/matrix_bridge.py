"""Route the original Matrix channel through the native Partner manager."""
import asyncio
from dataclasses import asdict
from datetime import datetime
from typing import Literal

from pydantic import Field

from deeptutor.partners.bus.events import InboundMessage, OutboundMessage
from deeptutor.partners.channels.base import BaseChannel
from deeptutor.partners.config.schema import DeliveryOverrides
from worker import Worker, WorkerError


# Keep the API schema available without importing matrix-nio into the API.
# The build check compares the entire schema with the installed channel.
class MatrixConfig(DeliveryOverrides):
    """Matrix (Element) channel configuration."""
    enabled: bool = False
    homeserver: str = "https://matrix.org"
    access_token: str = ""
    user_id: str = ""
    device_id: str = ""
    e2ee_enabled: bool = False
    sync_stop_grace_seconds: int = 2
    max_media_bytes: int = 20 * 1024 * 1024
    allow_from: list[str] = Field(default_factory=list)
    group_policy: Literal["open", "mention", "allowlist"] = "open"
    group_allow_from: list[str] = Field(default_factory=list)
    allow_room_mentions: bool = False


class MatrixChannel(BaseChannel):
    name = "matrix"
    display_name = "Matrix"

    @classmethod
    def default_config(cls):
        return MatrixConfig().model_dump(by_alias=True)

    def __init__(self, config, bus, *, restrict_to_workspace=False, workspace=None):
        super().__init__(MatrixConfig.model_validate(config), bus)
        self.workspace = str(workspace) if workspace else None
        self.restrict = restrict_to_workspace
        self.worker = None

    async def _inbound(self, packet):
        data = packet["data"]
        if packet["event"] != "inbound" or data["channel"] != self.name or data.get("actor") is not None:
            raise WorkerError("invalid_inbound")
        data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        await self.bus.publish_inbound(InboundMessage(**data))

    async def start(self):
        if self.worker:
            if self.is_running:
                return
            await self.stop()
        worker = self.worker = Worker(self.name, self._inbound)
        self._running = False

        def disconnected(task):
            if self.worker is worker and self._running:
                self._running = False
                self.set_setup_state("error", message="Matrix disconnected. Restart the channel.")

        try:
            await worker.open()
            await asyncio.wait_for(worker.request(
                "start", config=self.config.model_dump(mode="json"), partner=self.partner_id,
                restrict=self.restrict, workspace=self.workspace, progress=self.send_progress,
                hints=self.send_tool_hints, transcription=self.transcription_api_key,
            ), 45)
            self._running = True
            worker.receiver.add_done_callback(disconnected)
        except BaseException:
            await self.stop()
            raise

    async def send(self, msg):
        if not self.is_running or not self.worker:
            raise WorkerError("closed")
        await self.worker.request("send", message=asdict(msg))

    async def stop(self):
        self._running = False
        worker, self.worker = self.worker, None
        if worker:
            await worker.close(max(4, self.config.sync_stop_grace_seconds + 2))


def install():
    from deeptutor.partners.channels import registry
    native = registry.load_channel_class

    def load(module_name):
        try:
            return native(module_name)
        except ImportError:
            if module_name != "matrix":
                raise
            return MatrixChannel

    registry.load_channel_class = load


class Session:
    def __init__(self, profile, emit):
        self.emit = emit
        self.channel = None

    async def publish_inbound(self, message):
        data = asdict(message)
        data["timestamp"] = message.timestamp.isoformat()
        self.emit({"event": "inbound", "data": data})

    async def call(self, method, args):
        from deeptutor.partners.channels.base import constructing_for
        from deeptutor.partners.channels.matrix import MatrixChannel as Native
        if method == "start" and self.channel is None:
            with constructing_for(args["partner"]):
                self.channel = Native(args["config"], self, restrict_to_workspace=args["restrict"],
                                      workspace=args["workspace"])
            self.channel.send_progress = args["progress"]
            self.channel.send_tool_hints = args["hints"]
            self.channel.transcription_api_key = args["transcription"]
            await self.channel.start()
        elif method == "send" and self.channel:
            await self.channel.send(OutboundMessage(**args["message"]))
        else:
            raise ValueError("Invalid channel operation")

    def failure(self, exc):
        return None

    async def close(self):
        if self.channel:
            await self.channel.stop()
