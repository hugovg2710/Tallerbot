"""Provisional handler: answers every message with an echo and two buttons.

The booking flow replaces it. It only knows domain types and the channel interface.
"""

from tallerbot.domain.models import InboundMessage
from tallerbot.services.channel import Button, ChannelGateway, Event

ECHO_BUTTONS = ((Button("Opción 1", "echo:1"), Button("Opción 2", "echo:2")),)
_LABELS = {button.data: button.label for row in ECHO_BUTTONS for button in row}


async def echo(event: Event, channel: ChannelGateway) -> None:
    """Echo a text with two buttons; on a press, say which button it was and remove the buttons."""
    if isinstance(event, InboundMessage):
        await channel.send(event.chat_id, f"Recibido: {event.text}", ECHO_BUTTONS)
        return
    # Always answer the press, even an unknown one, so the button does not keep loading.
    await channel.ack_button(event.external_id)
    label = _LABELS.get(event.data)
    if label is None:
        return
    await channel.clear_buttons(event.chat_id, event.message_id)
    await channel.send(event.chat_id, f"Has pulsado: {label}")
