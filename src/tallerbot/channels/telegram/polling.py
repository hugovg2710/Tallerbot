"""Long polling: the bot in local development, without a public URL.

Run with: uv run --env-file .env python -m tallerbot.channels.telegram.polling
It needs the database (deduplication) and stops with Ctrl+C.
"""

import asyncio
import logging
import sys
from collections.abc import Awaitable, Callable
from functools import partial

from tallerbot.channels.telegram.client import TelegramClient, TelegramError, create_http_client, quiet_http_logs
from tallerbot.channels.telegram.dispatch import dispatch
from tallerbot.channels.telegram.gateway import TelegramGateway
from tallerbot.channels.telegram.models import TgUpdate
from tallerbot.config import TELEGRAM_BOT_TOKEN, load_settings, telegram_token
from tallerbot.db.errors import ConfigurationError
from tallerbot.db.session import create_engine, create_session_factory
from tallerbot.services.echo import echo
from tallerbot.services.inbound import EventNotRegisteredError, failure_report

logger = logging.getLogger(__name__)

RETRY_DELAY_SECONDS = 5.0

Process = Callable[[TgUpdate], Awaitable[object]]
Sleep = Callable[[float], Awaitable[None]]


class PollingStoppedError(RuntimeError):
    """Polling cannot go on, and retrying would not fix it. The message says why."""


async def ensure_no_webhook(client: TelegramClient) -> None:
    """Stop if the bot has a webhook: Telegram refuses getUpdates then. It is never deleted here."""
    try:
        url = await client.get_webhook_url()
    except TelegramError as error:
        if _is_permanent(error):
            raise PollingStoppedError(_permanent_reason(error)) from None
        raise
    if url:
        raise PollingStoppedError("el bot tiene un webhook configurado y Telegram no entrega updates por sondeo mientras exista; no se borra desde aquí, porque dejaría sin servicio al bot desplegado")


async def poll_once(client: TelegramClient, process: Process, offset: int | None, *, sleep: Sleep = asyncio.sleep) -> int | None:
    """Ask for one batch of updates, process them in order and return the next offset.

    A temporary error waits RETRY_DELAY_SECONDS and returns the same offset; a
    permanent one raises PollingStoppedError.
    """
    try:
        updates = await client.get_updates(offset)
    except TelegramError as error:
        if _is_permanent(error):
            raise PollingStoppedError(_permanent_reason(error)) from None
        logger.warning("no se pudieron pedir los updates, se reintenta en %.0f s: %s", RETRY_DELAY_SECONDS, error)
        await sleep(RETRY_DELAY_SECONDS)
        return offset

    for update in updates:
        try:
            await process(update)
        except EventNotRegisteredError as error:
            # Not processed: the offset stays here so Telegram delivers it again.
            logger.error("update %s sin registrar, se reintenta en %.0f s: %s", update.update_id, RETRY_DELAY_SECONDS, error)
            await sleep(RETRY_DELAY_SECONDS)
            return update.update_id
        except Exception as error:
            logger.error("update %s fallido: %s", update.update_id, failure_report(error))
        offset = update.update_id + 1
    return offset


async def run_polling(client: TelegramClient, process: Process, *, sleep: Sleep = asyncio.sleep) -> None:
    """Poll until stopped (Ctrl+C) or until a permanent error."""
    await ensure_no_webhook(client)
    logger.info("sondeo en marcha; Ctrl+C para parar")
    offset: int | None = None
    while True:
        offset = await poll_once(client, process, offset, sleep=sleep)


def _is_permanent(error: TelegramError) -> bool:
    """A 4xx other than 429 (too many requests): retrying would get the same answer."""
    return error.error_code is not None and 400 <= error.error_code < 500 and error.error_code != 429


def _permanent_reason(error: TelegramError) -> str:
    if error.error_code == 401:
        return f"Telegram rechaza el token: revisa la variable de entorno {TELEGRAM_BOT_TOKEN}"
    if error.error_code == 409:
        return "conflicto: hay otro sondeo en marcha con este bot o un webhook configurado"
    return f"Telegram rechaza la petición: {error}"


async def _main() -> None:
    """Load the settings, open the database and the HTTP client, and poll."""
    settings = load_settings()
    token = telegram_token(settings)
    # The entry point creates the engine and sessions, like the API lifespan; queries stay in repositories/.
    engine = create_engine(settings.database)
    try:
        async with create_http_client() as http:
            client = TelegramClient(http, token)
            process = partial(dispatch, sessions=create_session_factory(engine), handler=echo, channel=TelegramGateway(client))
            await run_polling(client, process)
    finally:
        await engine.dispose()


def main() -> None:
    """Entry point of ``python -m tallerbot.channels.telegram.polling``."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    quiet_http_logs()
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        logger.info("sondeo detenido")
    except (ConfigurationError, PollingStoppedError, TelegramError) as error:
        # Exit code 1 and the reason on stderr; none of these messages carries a secret.
        sys.exit(f"tallerbot: {error}")


if __name__ == "__main__":
    main()
