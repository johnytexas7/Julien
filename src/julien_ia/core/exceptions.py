"""Domain exceptions for Julien.IA."""


class JulienIAError(Exception):
    """Base exception for all expected Julien.IA errors."""


class UnsupportedFileTypeError(JulienIAError):
    """Raised when a file extension is not supported."""


class IngestionError(JulienIAError):
    """Raised when an input cannot be prepared for extraction."""


class ExtractionError(JulienIAError):
    """Raised when document extraction fails."""


class MissingApiKeyError(JulienIAError):
    """Raised when an external AI provider needs an API key."""


class AIProviderError(JulienIAError):
    """Raised when the AI provider response is unusable."""


class ExportError(JulienIAError):
    """Raised when an export cannot be written."""


class PipelineCancelledError(JulienIAError):
    """Raised when a local analysis is cancelled by the user."""
