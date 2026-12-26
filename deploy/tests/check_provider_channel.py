"""Offline native channel turn using only the disposable Partner and local bus."""
import asyncio
import os

from deeptutor.partners.bus.events import InboundMessage
from deeptutor.partners.bus.queue import MessageBus
from deeptutor.services.partners.manager import get_partner_manager
from deeptutor.services.partners.runtime import PartnerRunner


async def run():
    assert os.getenv("CAMUS_DISPOSABLE_CHANNEL") == "provider-lifecycle"
    partner = "lifecycle-companion"
    manager = get_partner_manager()
    config = manager.load_config(partner)
    assert config and config.llm_selection and config.backup_llm_selection
    assert config.channels["telegram"]["enabled"] is False
    assert config.channels["telegram"]["token"] == "123456:synthetic-local-channel-token"
    bus = MessageBus()
    events = []

    async def activity(message, event):
        events.append(event["type"])

    runner = PartnerRunner(partner, config, bus, on_channel_activity=activity)
    # No ChannelManager or connected listener. Delivery ends at the outbound queue.
    for index, label in enumerate(("alternate", "primary")):
        message = InboundMessage(channel="telegram", sender_id="synthetic", chat_id="group",
                                 content="CAMUS_PROVIDER_TURN check " + str(index),
                                 metadata={"is_group": True, "message_thread_id": 37})
        await asyncio.wait_for(runner._handle_inbound(message), timeout=45)
        replies = []
        while (item := bus.try_consume_outbound()) is not None:
            replies.append(item)
        assert replies and replies[-1].content == "Selected " + label
        assert replies[-1].channel == message.channel and replies[-1].chat_id == message.chat_id
        assert replies[-1].metadata["message_thread_id"] == 37
        assert events[-1] == "done"
        # Change only this runner's in-memory selection, leaving disk untouched.
        config.llm_selection, config.backup_llm_selection = config.backup_llm_selection, config.llm_selection
    assert manager.load_config(partner).llm_selection == config.llm_selection
    print("PASS native channel ingress, two model selections and same-thread local delivery without listeners")


if __name__ == "__main__":
    asyncio.run(run())
