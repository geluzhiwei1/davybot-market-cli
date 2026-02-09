"""File:// protocol handler."""

import shutil
import zipfile
from pathlib import Path
from typing import Optional
from urllib.parse import unquote, urlparse

from .base import ProtocolHandler, HandlerResult


class FileProtocolHandler(ProtocolHandler):
    """Handler for file:// protocol URIs.

    Supports:
    - Local files: file:///path/to/skill
    - Network files (SMB/NFS): file://server/share/skill
    - Local and network directories
    - Zip files via file:// protocol
    """

    def can_handle(self, protocol: str, source: str) -> bool:
        """Check if source uses file:// protocol."""
        return protocol == "file" or source.startswith("file://")

    def install(
        self,
        resource_type: str,
        protocol: str,
        source: str,
        output_dir: Path,
        **kwargs,
    ) -> HandlerResult:
        """Install from file:// URI.

        Args:
            resource_type: Type of resource
            protocol: Protocol name (should be 'file')
            source: file:// URI
            output_dir: Target installation directory
            **kwargs: Additional options (unused)

        Returns:
            HandlerResult with installation status
        """
        try:
            output_dir = self._validate_output_dir(output_dir)

            # Parse file:// URI
            source_path = self._parse_file_uri(source)

            if not source_path.exists():
                return HandlerResult(
                    success=False,
                    install_path=output_dir,
                    message=f"Source does not exist: {source_path}",
                    resource_type=resource_type,
                )

            # Handle based on source type
            if source_path.is_dir():
                install_path = output_dir / source_path.name
                self._copy_directory(source_path, install_path)
                return HandlerResult(
                    success=True,
                    install_path=install_path,
                    message=f"Copied from {source}",
                    resource_type=resource_type,
                )
            elif source_path.is_file() and source_path.suffix == ".zip":
                install_path = self._extract_zip(source_path, output_dir)
                return HandlerResult(
                    success=True,
                    install_path=install_path,
                    message=f"Extracted from {source}",
                    resource_type=resource_type,
                )
            elif source_path.is_file():
                # Copy single file
                dest_path = output_dir / source_path.name
                shutil.copy2(source_path, dest_path)
                return HandlerResult(
                    success=True,
                    install_path=dest_path,
                    message=f"Copied file from {source}",
                    resource_type=resource_type,
                )
            else:
                return HandlerResult(
                    success=False,
                    install_path=output_dir,
                    message=f"Unsupported source type: {source}",
                    resource_type=resource_type,
                )

        except Exception as e:
            return HandlerResult(
                success=False,
                install_path=output_dir,
                message=f"Failed to install from file:// URI: {e}",
                resource_type=resource_type,
            )

    def _parse_file_uri(self, uri: str) -> Path:
        """Parse file:// URI to filesystem path.

        Handles:
        - file:///absolute/path (3 slashes for absolute paths)
        - file://server/share/path (2 slashes for network paths)
        - URL-encoded characters

        Args:
            uri: file:// URI

        Returns:
            Path object

        Raises:
            ValueError: If URI is invalid
        """
        try:
            parsed = urlparse(uri)

            # Handle file:///absolute/path (Unix)
            # Handle file:///C:/path (Windows)
            if parsed.netview == "" and parsed.path:
                # Local file path
                path_str = unquote(parsed.path)
                return Path(path_str).expanduser().resolve()

            # Handle file://server/share/path (network path)
            elif parsed.netview:
                # Network path (UNC or similar)
                # Reconstruct as //server/share/path
                path_str = f"//{parsed.netview}{unquote(parsed.path)}"
                return Path(path_str)

            else:
                raise ValueError(f"Invalid file:// URI: {uri}")

        except Exception as e:
            raise ValueError(f"Failed to parse file:// URI: {e}")

    def _copy_directory(self, src: Path, dst: Path) -> None:
        """Copy directory recursively.

        Args:
            src: Source directory
            dst: Destination directory

        Raises:
            RuntimeError: If copy fails
        """
        try:
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
        except Exception as e:
            raise RuntimeError(f"Failed to copy directory: {e}")

    def _extract_zip(self, zip_path: Path, output_dir: Path) -> Path:
        """Extract zip file to output directory.

        Args:
            zip_path: Path to zip file
            output_dir: Target directory

        Returns:
            Path to extracted directory

        Raises:
            RuntimeError: If extraction fails
        """
        try:
            with zipfile.ZipFile(zip_path, "r") as zip_ref:
                zip_ref.extractall(output_dir)

            # Return the directory where files were extracted
            names = zip_ref.namelist()
            if names:
                root_dir = names[0].split("/")[0]
                root_path = output_dir / root_dir
                if root_path.is_dir():
                    return root_path

            return output_dir
        except Exception as e:
            raise RuntimeError(f"Failed to extract zip: {e}")
