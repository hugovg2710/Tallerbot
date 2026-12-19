"""Helpers of the Telegram tests: example updates, a fake Bot API and a fake channel. No network."""

import json
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from pydantic import SecretStr

from tallerbot.channels.telegram.client import TelegramClient
from tallerbot.channels.telegram.models import TgUpdate
from tallerbot.services.channel import Keyboard

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "telegram"
# Fake, and not shaped like a real token (digits, colon, 35 characters), so secret scanners ignore it.
FAKE_TOKEN = "test-bot-token-not-real"
FAKE_SECRET = "test_webhook_secret-not-real"


def update_json(name: str) -> dict[str, Any]:
    """An example update, as Telegram sends it."""
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def load_update(name: str, **changes: Any) -> TgUpdate:
    """An example update, validated; ``changes`` replace top-level fields of the JSON."""
    return TgUpdate.model_validate(update_json(name) | changes)


def text_update(update_id: int, text: str = "hola", chat_id: int = 111111111, message_id: int = 5) -> dict[str, Any]:
    """A private text message as raw JSON, with the given ids."""
    data = update_json("private_text")
    data["update_id"] = update_id
    data["message"] |= {"text": text, "message_id": message_id, "chat": {"id": chat_id, "type": "private"}}
    return data


def ok(result: Any) -> httpx.Response:
    """A successful Bot API answer."""
    return httpx.Response(200, json={"ok": True, "result": result})


def failure(status: int, description: str) -> httpx.Response:
    """A failed Bot API answer, as Telegram sends it."""
    return httpx.Response(status, json={"ok": False, "error_code": status, "description": description})


class StopPollingError(Exception):
    """Raised by the fake when its script runs out, to end a polling loop in a test."""


@dataclass
class Call:
    """A request the fake received."""

    method: str
    payload: dict[str, Any]
    url: str
    timeout: dict[str, float | None]


@dataclass
class FakeTelegram:
    """A Bot API behind httpx.MockTransport.

    ``script[method]`` holds the answers for that method, in order: an
    httpx.Response or an exception to raise. Without a script, sensible defaults;
    getUpdates raises StopPollingError when its script runs out.
    """

    calls: list[Call] = field(default_factory=list)
    script: dict[str, deque[httpx.Response | Exception]] = field(default_factory=dict)
    webhook_url: str = ""
    _next_message_id: int = 1000

    def answer(self, method: str, *answers: httpx.Response | Exception) -> None:
        """Queue answers for a method."""
        self.script.setdefault(method, deque()).extend(answers)

    def handle(self, request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        payload = json.loads(request.content) if request.content else {}
        self.calls.append(Call(method, payload, str(request.url), request.extensions.get("timeout", {})))
        queued = self.script.get(method)
        if queued:
            answer = queued.popleft()
            if isinstance(answer, Exception):
                raise answer
            return answer
        return self._default(method)

    def _default(self, method: str) -> httpx.Response:
        if method == "getUpdates":
            raise StopPollingError
        if method == "getWebhookInfo":
            return ok({"url": self.webhook_url, "has_custom_certificate": False, "pending_update_count": 0})
        if method == "sendMessage":
            self._next_message_id += 1
            return ok({"message_id": self._next_message_id, "date": 1765000000, "chat": {"id": 111111111, "type": "private"}})
        return ok(True)

    def http(self) -> httpx.AsyncClient:
        """An HTTP client whose requests reach this fake."""
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handle))

    def client(self, http: httpx.AsyncClient) -> TelegramClient:
        return TelegramClient(http, SecretStr(FAKE_TOKEN))

    def methods(self) -> list[str]:
        return [call.method for call in self.calls]

    def sent(self) -> list[Call]:
        return [call for call in self.calls if call.method == "sendMessage"]


@dataclass
class FakeChannel:
    """A ChannelGateway that records what it is asked to do."""

    actions: list[tuple[Any, ...]] = field(default_factory=list)

    async def send(self, chat_id: str, text: str, buttons: Keyboard = ()) -> str:
        self.actions.append(("send", chat_id, text, tuple(tuple((b.label, b.data) for b in row) for row in buttons)))
        return str(len(self.actions))

    async def ack_button(self, press_id: str) -> None:
        self.actions.append(("ack", press_id))

    async def clear_buttons(self, chat_id: str, message_id: str) -> None:
        self.actions.append(("clear", chat_id, message_id))
