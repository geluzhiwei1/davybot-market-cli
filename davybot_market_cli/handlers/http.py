"""HTTP/HTTPS protocol handler."""

import httpx
import zipfile
from pathlib import Path
from urllib.parse import urlparse

from .base import ProtocolHandler, HandlerResult


class HttpHandler(ProtocolHandler):
    """Handler for HTTP/HTTPS URLs.

    Supports downloading zip files from HTTP/HTTPS URLs.
    Example: http://example.com/skill.zip
    """

    def can_handle(self, protocol: str, source: str) -> bool:
        """Check if source is an HTTP/HTTPS URL."""
        return protocol in ("http", "https") or source.startswith(("http://", "https://"))

    def install(
        self,
        resource_type: str,
        protocol: str,
        source: str,
        output_dir: Path,
        **kwargs,
    ) -> HandlerResult:
        """Install from HTTP/HTTPS URL.

        Args:
            resource_type: Type of resource
            protocol: Protocol name (http or https)
            source: HTTP/HTTPS URL
            output_dir: Target installation directory
            **kwargs: Additional options:
                - timeout: Download timeout in seconds (default: 300)
                - verify_ssl: Whether to verify SSL certs (default: True)

        Returns:
            HandlerResult with installation status
        """
        try:
            output_dir = self._validate_output_dir(output_dir)

            # Parse URL to get filename
            parsed_url = urlparse(source)
            filename = Path(parsed_url.path).name or f"{resource_type}.zip"

            # Download file
            timeout = kwargs.get("timeout", 300)
            verify_ssl = kwargs.get("verify_ssl", True)

            download_path = output_dir / filename
            self._download_file(source, download_path, timeout, verify_ssl)

            # Extract if zip
            if download_path.suffix == ".zip":
                install_path = self._extract_zip(download_path, output_dir)
                # Clean up zip file
                download_path.unlink()
                return HandlerResult(
                    success=True,
                    install_path=install_path,
                    message=f"Downloaded and extracted from {parsed_url.netloc}",
                    resource_type=resource_type,
                )
            else:
                return HandlerResult(
                    success=True,
                    install_path=download_path,
                    message=f"Downloaded from {parsed_url.netloc}",
                    resource_type=resource_type,
                )

        except httpx.TimeoutException:
            return HandlerResult(
                success=False,
                install_path=output_dir,
                message=f"Download timeout: {source}",
                resource_type=resource_type,
            )
        except httpx.HTTPStatusError as e:
            return HandlerResult(
                success=False,
                install_path=output_dir,
                message=f"HTTP error {e.response.status_code}: {source}",
                resource_type=resource_type,
            )
        except Exception as e:
            return HandlerResult(
                success=False,
                install_path=output_dir,
                message=f"Failed to download: {e}",
                resource_type=resource_type,
            )

    def _download_file(
        self, url: str, dest_path: Path, timeout: int, verify_ssl: bool
    ) -> None:
        """Download file from URL.

        Args:
            url: URL to download from
            dest_path: Destination file path
            timeout: Timeout in seconds
            verify_ssl: Whether to verify SSL certificates

        Raises:
            httpx.HTTPStatusError: If HTTP error occurs
            httpx.TimeoutException: If download times out
            RuntimeError: If download fails
        """
        try:
            with httpx.Client(verify=verify_ssl, timeout=timeout) as client:
                response = client.get(url, follow_redirects=True)
                response.raise_for_status()
                dest_path.write_bytes(response.content)
        except Exception as e:
            raise RuntimeError(f"Download failed: {e}")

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
