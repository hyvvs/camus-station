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
        async def receive(packet):
            if self.worker is not worker:
                return
            if packet["event"] == "sync":
                # Never forward a homeserver response, account ID or token to the UI.
                if packet["state"] == "rejected":
                    self._running = False
                    self.set_setup_state("action_required", message=(
                        "Matrix sign-in failed. Check the homeserver and access token, then restart the channel."
                    ))
                    # EOF lets the worker close the native client outside its sync callback.
                    worker.process.stdin.close()
                elif packet["state"] == "ready":
                    self.set_setup_state("running")
                elif packet["state"] == "retrying":
                    self.set_setup_state("connecting", message="Retrying Matrix sync.")
                return
            await self._inbound(packet)

        worker = self.worker = Worker(self.name, receive)
        self._running = False
        # The manager otherwise assumes a started listener has already synced.
        self.set_setup_state("connecting")

        def disconnected(task):
            if self.worker is worker and self._running:
                self._running = False
                self.set_setup_state("error", message="Matrix disconnected. Restart the channel.")

        try:
            await worker.open()
            result = await asyncio.wait_for(worker.request(
                "start", config=self.config.model_dump(mode="json"), partner=self.partner_id,
                restrict=self.restrict, workspace=self.workspace, progress=self.send_progress,
                hints=self.send_tool_hints, transcription=self.transcription_api_key,
            ), 45)
            if result == "encryption_store":
                self.set_setup_state("action_required", message=(
                    "Matrix encryption needs a device ID and a writable device store. Check both and restart the channel."
                ))
                await self.stop()
                return
            if result == "encryption_unavailable":
                self.set_setup_state("action_required", message=(
                    "This Matrix channel requires encryption support. Install a compatible worker before connecting."
                ))
                await self.stop()
                return
            if self.worker is worker and self.setup_state.get("status") != "action_required":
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
        self.sync_state = None
        self.closing = asyncio.Event()

    async def _sync_status(self, response):
        from nio import SyncError

        state = "ready"
        if isinstance(response, SyncError):
            denied = response.status_code in {"M_UNKNOWN_TOKEN", "M_FORBIDDEN", "M_UNAUTHORIZED"}
            state = "rejected" if denied or getattr(response, "soft_logout", False) else "retrying"
        if self.sync_state != state:
            self.sync_state = state
            self.emit({"event": "sync", "state": state})
        if state == "rejected":
            # Never keep submitting rejected credentials while waiting for a restart.
            await self.closing.wait()

    async def publish_inbound(self, message):
        data = asdict(message)
        data["timestamp"] = message.timestamp.isoformat()
        self.emit({"event": "inbound", "data": data})

    async def call(self, method, args):
        from deeptutor.partners.channels.base import constructing_for
        from deeptutor.partners.channels.matrix import MatrixChannel as Native
        if method == "start" and self.channel is None:
            from nio import SyncError, SyncResponse
            from nio.crypto import ENCRYPTION_ENABLED
            from deeptutor.partners.channels.matrix import MATRIX_E2EE_AVAILABLE

            if args["config"].get("e2ee_enabled") and not (ENCRYPTION_ENABLED and MATRIX_E2EE_AVAILABLE):
                return "encryption_unavailable"
            encrypted = args["config"].get("e2ee_enabled")
            if encrypted and not args["config"].get("device_id", "").strip():
                return "encryption_store"
            with constructing_for(args["partner"]):
                self.channel = Native(args["config"], self, restrict_to_workspace=args["restrict"],
                                      workspace=args["workspace"])
            self.channel.send_progress = args["progress"]
            self.channel.send_tool_hints = args["hints"]
            self.channel.transcription_api_key = args["transcription"]
            await self.channel.start()
            # Native start schedules its first sync even when load_store fails.
            # Cancel before yielding to the event loop in that case.
            if encrypted and self.channel.client.olm is None:
                self.channel._sync_task.cancel()
                await self.channel.stop()
                self.channel = None
                return "encryption_store"
            self.channel.client.add_response_callback(self._sync_status, (SyncError, SyncResponse))
        elif method == "send" and self.channel:
            await self.channel.send(OutboundMessage(**args["message"]))
        else:
            raise ValueError("Invalid channel operation")

    def failure(self, exc):
        return None

    async def close(self):
        self.closing.set()
        if self.channel:
            await self.channel.stop()
