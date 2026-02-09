"""Protocol handlers for davy-market install command.

This module provides a pluggable protocol handler system for installing
resources from various sources (local, HTTP, Git, etc.).
"""

from .base import ProtocolHandler, HandlerResult
from .local import LocalPathHandler
from .http import HttpHandler
from .file_protocol import FileProtocolHandler
from .git import GitHandler

# Registry of available protocol handlers
HANDLER_REGISTRY: dict[str, type[ProtocolHandler]] = {
    "local": LocalPathHandler,
    "http": HttpHandler,
    "https": HttpHandler,
    "file": FileProtocolHandler,
    "git": GitHandler,
}


def get_handler(protocol: str) -> ProtocolHandler:
    """Get a protocol handler instance for the given protocol.

    Args:
        protocol: Protocol name (e.g., 'http', 'git', 'local')

    Returns:
        ProtocolHandler instance

    Raises:
        ValueError: If protocol is not supported
    """
    handler_class = HANDLER_REGISTRY.get(protocol)
    if not handler_class:
        raise ValueError(
            f"Unsupported protocol: '{protocol}'. "
            f"Supported protocols: {', '.join(HANDLER_REGISTRY.keys())}"
        )
    return handler_class()


__all__ = [
    "ProtocolHandler",
    "HandlerResult",
    "LocalPathHandler",
    "HttpHandler",
    "FileProtocolHandler",
    "GitHandler",
    "get_handler",
    "HANDLER_REGISTRY",
]
