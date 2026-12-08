"""Errors raised by the database layer and the repositories."""


class ConfigurationError(ValueError):
    """An environment variable is missing or invalid. Its message never shows the value."""


class InvalidIntervalError(ValueError):
    """The start of an interval is not before its end."""


class NonexistentLocalTimeError(ValueError):
    """A workshop-local time skipped by the March clock change."""


class AmbiguousLocalTimeError(ValueError):
    """A workshop-local time that happens twice because of the October clock change."""


class ActiveMechanicError(RuntimeError):
    """There is not exactly one active mechanic to book with."""
