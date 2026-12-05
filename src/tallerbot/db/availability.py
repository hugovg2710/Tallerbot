"""Tell apart "the database is not available" from our own mistakes."""

import re
import socket
from enum import StrEnum

from sqlalchemy import exc


class DatabaseFailure(StrEnum):
    """Why the database is not available. The values are safe to show to anyone."""

    UNREACHABLE = "database unreachable"
    AUTHENTICATION = "authentication failed"
    NOT_FOUND = "database not found"
    TIMEOUT = "database timeout"
    UNAVAILABLE = "database unavailable"


# psycopg gives no reliable error code when connecting fails, so the message is read.
# An unknown message ends as UNAVAILABLE: less precise, never less safe.
_MESSAGES = (
    (DatabaseFailure.AUTHENTICATION, re.compile(r'password authentication failed|no password supplied|role ".*" does not exist')),
    (DatabaseFailure.NOT_FOUND, re.compile(r'database ".*" does not exist')),
    (DatabaseFailure.TIMEOUT, re.compile(r"timeout expired|timed out")),
    (DatabaseFailure.UNREACHABLE, re.compile(r"connection refused|failed to resolve host|could not translate host name|name or service not known|no route to host|network is unreachable")),
)


def classify_failure(error: BaseException) -> DatabaseFailure | None:
    """The category of an availability failure, or None if the error is something else.

    A badly written query or a misused session return None: they are our bugs.
    """
    if isinstance(error, (TimeoutError, exc.TimeoutError)):
        return DatabaseFailure.TIMEOUT
    if isinstance(error, exc.DBAPIError):
        if not (isinstance(error, (exc.OperationalError, exc.InterfaceError)) or error.connection_invalidated):
            return None
    elif not isinstance(error, (ConnectionError, socket.gaierror)):
        return None
    message = original_message(error).lower()
    return next((failure for failure, pattern in _MESSAGES if pattern.search(message)), DatabaseFailure.UNAVAILABLE)


def original_message(error: BaseException) -> str:
    """The text of the driver's own error, without the SQL and the links SQLAlchemy adds."""
    original = error.orig if isinstance(error, exc.DBAPIError) else error
    return str(original).strip() or type(original).__name__
