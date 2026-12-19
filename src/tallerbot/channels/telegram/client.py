"""A small Telegram Bot API client on httpx.

The token goes in the URL of every call (``/bot<token>/<method>``), so the
URL must never reach a log or an error: errors are rebuilt without it and the
httpx loggers, which print the URL, are raised to WARNING.
"""

import logging
from typing import Any

import httpx
from pydantic import SecretStr, TypeAdapter, ValidationError

from tallerbot.channels.telegram.models import TgUpdate

API_URL = "https://api.telegram.org"
CALL_TIMEOUT_SECONDS = 10.0
# Telegram holds getUpdates open up to LONG_POLL_SECONDS; the client must wait longer than that.
LONG_POLL_SECONDS = 30
LONG_POLL_TIMEOUT_SECONDS = 40.0

_UPDATES = TypeAdapter(list[TgUpdate])


class TelegramError(Exception):
    """A Telegram call failed. The message never contains the token.

    ``error_code`` is Telegram's (the HTTP status), or None for network errors,
    timeouts and answers that are not from the Bot API.
    """

    def __init__(self, method: str, description: str, error_code: int | None = None) -> None:
        super().__init__(f"{method}: {description}" if error_code is None else f"{method}: {error_code} {description}")
        self.method = method
        self.description = description
        self.error_code = error_code


def quiet_http_logs() -> None:
    """Stop httpx and httpcore from logging every request: their INFO line has the URL, token included."""
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)


def create_http_client() -> httpx.AsyncClient:
    """The HTTP client for Telegram: one per process, reused by every call."""
    return httpx.AsyncClient(timeout=CALL_TIMEOUT_SECONDS)


class TelegramClient:
    """Calls Bot API methods. Every answer is checked: ``ok`` must be true."""

    def __init__(self, http: httpx.AsyncClient, token: SecretStr, *, base_url: str = API_URL) -> None:
        self._http = http
        self._token = token
        self._base_url = base_url

    def __repr__(self) -> str:
        return "TelegramClient(token=**********)"

    async def call(self, method: str, payload: dict[str, Any] | None = None, *, timeout: float = CALL_TIMEOUT_SECONDS) -> Any:
        """Call a method and return its ``result``; raise TelegramError if it fails."""
        url = f"{self._base_url}/bot{self._token.get_secret_value()}/{method}"
        try:
            response = await self._http.post(url, json=payload or {}, timeout=timeout)
        except httpx.TimeoutException:
            error = TelegramError(method, "tiempo de espera agotado")
        except httpx.HTTPError as http_error:
            # Only the type: the text of an httpx error may carry the URL, and with it the token.
            error = TelegramError(method, f"error de red ({type(http_error).__name__})")
        else:
            return _result(method, response)
        # Raised outside the except block so the httpx error, which has the URL, is not chained.
        raise error

    async def get_updates(self, offset: int | None) -> list[TgUpdate]:
        """Wait up to LONG_POLL_SECONDS for updates from ``offset`` on."""
        payload: dict[str, Any] = {"timeout": LONG_POLL_SECONDS}
        if offset is not None:
            payload["offset"] = offset
        result = await self.call("getUpdates", payload, timeout=LONG_POLL_TIMEOUT_SECONDS)
        try:
            return _UPDATES.validate_python(result)
        except ValidationError:
            pass
        raise TelegramError("getUpdates", "respuesta con updates no válidos")

    async def get_webhook_url(self) -> str:
        """The webhook URL configured for the bot, or an empty string if there is none."""
        result = await self.call("getWebhookInfo")
        url = result.get("url") if isinstance(result, dict) else None
        if not isinstance(url, str):
            raise TelegramError("getWebhookInfo", "respuesta no válida")
        return url


def _result(method: str, response: httpx.Response) -> Any:
    """The ``result`` of a Bot API answer, or TelegramError with Telegram's reason."""
    try:
        body = response.json()
    except ValueError:
        body = None
    if not isinstance(body, dict) or not isinstance(body.get("ok"), bool):
        raise TelegramError(method, "respuesta que no es de la Bot API", response.status_code if response.is_error else None)
    if not body["ok"]:
        description = body.get("description")
        code = body.get("error_code")
        raise TelegramError(method, description if isinstance(description, str) else "error sin descripción", code if isinstance(code, int) else response.status_code)
    return body.get("result")
