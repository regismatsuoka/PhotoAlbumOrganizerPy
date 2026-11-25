class AlbumError(Exception):
    """Base class for explicit application and domain failures."""


class ValidationError(AlbumError):
    """Input cannot produce a valid filename or operation."""


class ConflictError(AlbumError):
    """A planned or current destination conflicts with another document."""


class PermissionError(AlbumError):
    """The selected provider denied an operation."""


class TransientStorageError(AlbumError):
    """A retryable storage operation failed."""


class UnsupportedOperationError(AlbumError):
    """The active provider does not support the requested capability."""
