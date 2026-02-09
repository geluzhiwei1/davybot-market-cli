"""Local filesystem protocol handler."""

import shutil
import zipfile
from pathlib import Path
from typing import Optional

from .base import ProtocolHandler, HandlerResult


class LocalPathHandler(ProtocolHandler):
    """Handler for local filesystem paths.

    Supports:
    - Direct directories: /path/to/skill
    - Zip files: /path/to/skill.zip
    - Relative paths: ./my-skill
    """

    def can_handle(self, protocol: str, source: str) -> bool:
        """Check if source is a local filesystem path."""
        return protocol == "local" or (
            not protocol.startswith(("http", "https", "file", "git"))
            and Path(source).exists()
        )

    def install(
        self,
        resource_type: str,
        protocol: str,
        source: str,
        output_dir: Path,
        **kwargs,
    ) -> HandlerResult:
        """Install from local filesystem.

        Args:
            resource_type: Type of resource
            protocol: Protocol name (should be 'local')
            source: Local filesystem path
            output_dir: Target installation directory
            **kwargs: Additional options (unused)

        Returns:
            HandlerResult with installation status
        """
        try:
            source_path = Path(source).expanduser().resolve()
            output_dir = self._validate_output_dir(output_dir)

            if not source_path.exists():
                return HandlerResult(
                    success=False,
                    install_path=output_dir,
                    message=f"Source path does not exist: {source_path}",
                    resource_type=resource_type,
                )

            # Determine install path
            if source_path.is_dir():
                install_path = output_dir / source_path.name
                self._copy_directory(source_path, install_path)
                return HandlerResult(
                    success=True,
                    install_path=install_path,
                    message=f"Copied directory from {source_path.name}",
                    resource_type=resource_type,
                )
            elif source_path.is_file() and source_path.suffix == ".zip":
                install_path = self._extract_zip(source_path, output_dir)
                return HandlerResult(
                    success=True,
                    install_path=install_path,
                    message=f"Extracted zip file {source_path.name}",
                    resource_type=resource_type,
                )
            else:
                return HandlerResult(
                    success=False,
                    install_path=output_dir,
                    message=f"Unsupported file type: {source_path}",
                    resource_type=resource_type,
                )

        except Exception as e:
            return HandlerResult(
                success=False,
                install_path=output_dir,
                message=f"Failed to install from local path: {e}",
                resource_type=resource_type,
            )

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
            # If zip contains a single root directory, return that
            names = zip_ref.namelist()
            if names:
                root_dir = names[0].split("/")[0]
                root_path = output_dir / root_dir
                if root_path.is_dir():
                    return root_path

            return output_dir
        except Exception as e:
            raise RuntimeError(f"Failed to extract zip: {e}")
