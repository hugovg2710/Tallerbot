from datetime import timedelta
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator


# TODO(human) 3.1: InboundMessage(channel, chat_id, external_id, text, sender_name | None,
#   received_at: AwareDatetime). channel/chat_id/external_id: str libres, sin espacios
#   alrededor y no vacíos. text: strip y luego 1..2000 caracteres ("   " se rechaza;
#   " " + "a"*2000 + " " es válido). No debe saber nada de Telegram.
# TODO(human) 3.2: ButtonPress(channel, chat_id, external_id, data, received_at) con las
#   mismas reglas; data: strip y luego 1..64 caracteres (límite pendiente de /clarificar).


class TimeSlot(BaseModel):
    """Intervalo semiabierto [start, end) con zona horaria."""

    model_config = ConfigDict(frozen=True)

    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def _check_order(self) -> Self:
        # rechazar end <= start con un mensaje claro
        if self.end <= self.start:
            raise ValueError("End debe ser posterior a Start")
        return self

    @property
    def duration(self) -> timedelta:
        return self.end - self.start

    def overlaps(self, other: "TimeSlot") -> bool:
        # [a, b) y [c, d) se solapan si cada uno empieza antes de que acabe el otro.
        return self.start < other.end and other.start < self.end
