"""Utility functions for CLI."""

import os
from typing import Tuple, Optional
from dataclasses import dataclass
from .client import DavybotMarketClient


@dataclass
class ParsedResourceURI:
    """Parsed resource URI components.

    Attributes:
        resource_type: Type of resource (skill, agent, plugin, etc.)
        protocol: Protocol name (http, git, local, file, None for marketplace)
        source: Source string (URL, path, or resource name)
        is_marketplace: Whether this is a marketplace resource (not a protocol)
    """

    resource_type: str
    protocol: Optional[str]
    source: str
    is_marketplace: bool


def get_api_client() -> DavybotMarketClient:
    """Get configured API client.

    Returns:
        Configured DavybotMarketClient instance
    """
    base_url = os.environ.get("DAVYBOT_API_URL", "http://localhost:8000/api/v1")
    return DavybotMarketClient(base_url=base_url)


def parse_resource_uri(uri: str) -> Tuple[Optional[str], str]:
    """Parse a resource URI.

    Supported formats:
    - type://name (e.g., skill://web-scraper)
    - type:name (e.g., skill:web-scraper)
    - id (e.g., abc123-def456)

    Args:
        uri: Resource URI

    Returns:
        Tuple of (resource_type, resource_id_or_name)
    """
    if "://" in uri:
        # Format: type://name
        resource_type, resource_id = uri.split("://", 1)
        return resource_type, resource_id
    elif ":" in uri and len(uri.split(":")[0]) in ["skill", "agent", "mcp", "knowledge"]:
        # Format: type:name
        resource_type, resource_id = uri.split(":", 1)
        return resource_type, resource_id
    else:
        # Assume it's an ID or name without type
        return None, uri


def format_resource(resource: dict) -> str:
    """Format a resource for display.

    Args:
        resource: Resource dictionary

    Returns:
        Formatted string
    """
    lines = [
        f"Name: {resource['name']}",
        f"Type: {resource['type']}",
        f"Version: {resource['version']}",
    ]

    if resource.get("description"):
        lines.append(f"Description: {resource['description'][:100]}...")

    lines.append(f"Rating: {resource['rating']:.1f} | Downloads: {resource['downloads']}")

    if resource.get("tags"):
        lines.append(f"Tags: {', '.join(resource['tags'][:5])}")

    return "\n".join(lines)


def parse_extended_resource_uri(uri: str) -> ParsedResourceURI:
    """Parse an extended resource URI with protocol support.

    Supported formats:
    - type@source (e.g., skill@/path/to/skill, skill@http://server/skill.zip)
    - type@url where url contains @ (e.g., skill@git@github.com:user/repo.git)
    - type://name (legacy marketplace format, e.g., skill://web-scraper)
    - type:name (legacy marketplace format, e.g., skill:web-scraper)
    - id (legacy marketplace ID, e.g., abc123-def456)

    Args:
        uri: Resource URI string

    Returns:
        ParsedResourceURI with components

    Raises:
        ValueError: If URI format is invalid
    """
    from pathlib import Path

    # Format: type@protocol:source (explicit protocol)
    # But need to handle git URLs specially: type@git@host:path
    if uri.count("@") >= 2:
        # Multiple @ signs, likely git URL: type@git@host:path
        parts = uri.split("@", 2)  # Split into max 3 parts
        if len(parts) == 3:
            resource_type, protocol_part, source = parts
            # protocol_part might be empty or contain protocol
            # Reconstruct the git URL
            git_url = f"{protocol_part}@{source}"
            protocol = _infer_protocol(git_url)
            return ParsedResourceURI(
                resource_type=resource_type,
                protocol=protocol,
                source=git_url,
                is_marketplace=False,
            )

    # Format: type@source with protocol:source split
    if "@" in uri:
        resource_type, remaining = uri.split("@", 1)

        # Check if remaining part has protocol:source format
        # But exclude git@ URLs which are handled above
        if ":" in remaining and not remaining.startswith("git@") and not remaining.startswith(("http://", "https://", "file://")):
            protocol, source = remaining.split(":", 1)
            return ParsedResourceURI(
                resource_type=resource_type,
                protocol=protocol,
                source=source,
                is_marketplace=False,
            )
        else:
            # No explicit protocol, infer from source
            source = remaining
            protocol = _infer_protocol(source)
            return ParsedResourceURI(
                resource_type=resource_type,
                protocol=protocol,
                source=source,
                is_marketplace=False,
            )

    # Legacy marketplace formats
    elif "://" in uri:
        # Format: type://name
        resource_type, resource_id = uri.split("://", 1)
        return ParsedResourceURI(
            resource_type=resource_type,
            protocol=None,
            source=resource_id,
            is_marketplace=True,
        )
    elif ":" in uri:
        # Format: type:name - check if first part is a known resource type
        first_part = uri.split(":", 1)[0]
        if first_part in ["skill", "agent", "mcp", "knowledge", "plugin"]:
            # Format: type:name
            resource_type, resource_id = uri.split(":", 1)
            return ParsedResourceURI(
                resource_type=resource_type,
                protocol=None,
                source=resource_id,
                is_marketplace=True,
            )

    # Assume it's an ID or name without type - marketplace resource
    return ParsedResourceURI(
        resource_type="unknown",
        protocol=None,
        source=uri,
        is_marketplace=True,
    )


def _infer_protocol(source: str) -> str:
    """Infer protocol from source string.

    Args:
        source: Source string (URL, path, etc.)

    Returns:
        Protocol name
    """
    from pathlib import Path

    # HTTP/HTTPS URLs
    if source.startswith(("http://", "https://")):
        return "http" if source.startswith("http://") else "https"

    # Git URLs
    if source.startswith("git@") or source.startswith("git://"):
        return "git"

    # file:// protocol
    if source.startswith("file://"):
        return "file"

    # Check if it's a local file path
    try:
        if Path(source).exists():
            return "local"
    except:
        pass

    # Default to local if no other protocol detected
    return "local"
