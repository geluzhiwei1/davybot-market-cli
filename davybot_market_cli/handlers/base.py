"""Base protocol handler class and result types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class HandlerResult:
    """Result from a protocol handler installation.

    Attributes:
        success: Whether installation succeeded
        install_path: Path where resource was installed
        message: Human-readable status message
        resource_type: Type of resource (skill, agent, plugin, etc.)
    """

    success: bool
    install_path: Path
    message: str
    resource_type: str

    def __str__(self) -> str:
        """String representation for display."""
        if self.success:
            return f"✓ {self.message} → {self.install_path}"
        return f"✗ {self.message}"


class ProtocolHandler(ABC):
    """Abstract base class for protocol handlers.

    Each protocol handler knows how to install a resource from a specific
    source (e.g., HTTP URL, Git repository, local filesystem).
    """

    @abstractmethod
    def can_handle(self, protocol: str, source: str) -> bool:
        """Check if this handler can process the given protocol/source.

        Args:
            protocol: Protocol name (e.g., 'http', 'git', 'local')
            source: Source string (URL, path, etc.)

        Returns:
            True if this handler can process the source
        """
        pass

    @abstractmethod
    def install(
        self,
        resource_type: str,
        protocol: str,
        source: str,
        output_dir: Path,
        **kwargs,
    ) -> HandlerResult:
        """Install a resource from the specified source.

        Args:
            resource_type: Type of resource (skill, agent, plugin, etc.)
            protocol: Protocol name
            source: Source string (URL, path, etc.)
            output_dir: Directory where resource should be installed
            **kwargs: Additional protocol-specific options

        Returns:
            HandlerResult with installation status

        Raises:
            ValueError: If source is invalid
            RuntimeError: If installation fails
        """
        pass

    def _validate_output_dir(self, output_dir: Path) -> Path:
        """Validate and create output directory if needed.

        Args:
            output_dir: Path to output directory

        Returns:
            Validated output directory path

        Raises:
            ValueError: If path exists but is not a directory
        """
        output_dir = Path(output_dir).expanduser().resolve()
        if output_dir.exists() and not output_dir.is_dir():
            raise ValueError(f"Output path exists but is not a directory: {output_dir}")
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir
