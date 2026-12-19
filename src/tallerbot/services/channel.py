"""What the core needs from a messaging channel. Adapters (channels/) implement it.

It lives here, not in channels/, so the core does not depend on the adapters.
"""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from tallerbot.domain.models import ButtonPress, InboundMessage


@dataclass(frozen=True)
class Button:
    """An inline button: the text the customer sees and the data that comes back when pressed."""

    label: str
    data: str


# Rows of buttons, top to bottom.
Keyboard = Sequence[Sequence[Button]]


class ChannelGateway(Protocol):
    """Send messages and handle buttons in a channel."""

    async def send(self, chat_id: str, text: str, buttons: Keyboard = ()) -> str:
        """Send a text, with optional buttons, and return the id of the message sent."""
        ...

    async def ack_button(self, press_id: str) -> None:
        """Tell the channel a press was handled, so the button stops loading."""
        ...

    async def clear_buttons(self, chat_id: str, message_id: str) -> None:
        """Remove the buttons of a message already sent."""
        ...


Event = InboundMessage | ButtonPress
# What processes an inbound event: today the echo, later the booking flow.
Handler = Callable[[Event, ChannelGateway], Awaitable[None]]
