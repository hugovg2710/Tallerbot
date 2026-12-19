"""The parts of the Telegram Bot API objects that TallerBot reads.

Every model ignores the fields it does not declare: Telegram adds fields
often, and a new one must not break the bot.
"""

from pydantic import BaseModel, ConfigDict, Field


class TgModel(BaseModel):
    """Base of the Bot API models.

    populate_by_name: ``from`` is a Python keyword, so the field is ``from_``
    with the alias ``from``; tests can still build it as ``from_``.
    """

    model_config = ConfigDict(extra="ignore", frozen=True, populate_by_name=True)


class TgUser(TgModel):
    """Who sent a message or pressed a button."""

    id: int
    is_bot: bool = False
    first_name: str
    username: str | None = None


class TgChat(TgModel):
    """The chat a message belongs to. ``type`` is private, group, supergroup or channel."""

    id: int
    type: str


class TgMessage(TgModel):
    """A message. ``text`` is missing in photos, stickers, voice notes..."""

    message_id: int
    date: int
    chat: TgChat
    from_: TgUser | None = Field(default=None, alias="from")
    text: str | None = None


class TgCallbackQuery(TgModel):
    """A press on an inline button.

    ``message`` is missing for buttons of inline-mode messages, and ``data``
    for game buttons.
    """

    id: str
    from_: TgUser = Field(alias="from")
    message: TgMessage | None = None
    data: str | None = None


class TgUpdate(TgModel):
    """One update. At most one of the optional fields is present; the rest of types are not modelled."""

    update_id: int
    message: TgMessage | None = None
    edited_message: TgMessage | None = None
    callback_query: TgCallbackQuery | None = None
