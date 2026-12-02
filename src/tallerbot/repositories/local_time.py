"""Interpretation of the times the repositories receive."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from tallerbot.db.errors import AmbiguousLocalTimeError, NonexistentLocalTimeError

WORKSHOP_ZONE = ZoneInfo("Europe/Madrid")


def to_instant(value: datetime) -> datetime:
    """Return an aware datetime. Without a zone, it is workshop-local time.

    On the two nights the clocks change, a local time can be skipped or happen
    twice. Both cases are rejected instead of guessing.
    """
    if value.utcoffset() is not None:
        return value
    first, second = (value.replace(tzinfo=WORKSHOP_ZONE, fold=fold) for fold in (0, 1))
    if first.utcoffset() == second.utcoffset():
        return first
    # A skipped time does not survive the round trip through UTC; a repeated one does.
    if first.astimezone(UTC).astimezone(WORKSHOP_ZONE).replace(tzinfo=None) != value:
        raise NonexistentLocalTimeError(f"la hora {value} no existe en el taller por el cambio de hora")
    raise AmbiguousLocalTimeError(f"la hora {value} ocurre dos veces en el taller por el cambio de hora")
