"""Install command for CLI."""

import click
import httpx
import zipfile
from pathlib import Path
from ..utils import get_api_client, parse_resource_uri, parse_extended_resource_uri
from ..handlers import get_handler, HANDLER_REGISTRY


@click.command()
@click.argument("resource_uri")
@click.option(
    "--format", "-f", type=click.Choice(["zip", "python"]), default="zip", help="Download format (marketplace only)"
)
@click.option("--output", "-o", type=click.Path(), default=".", help="Output directory")
@click.option("--dev", is_flag=True, help="Install in development mode")
@click.option("--branch", "-b", type=str, default=None, help="Git branch or tag (git protocol only)")
@click.option("--timeout", type=int, default=300, help="Download timeout in seconds (HTTP only)")
def install(resource_uri: str, format: str, output: str, dev: bool, branch: str, timeout: int) -> None:
    """Install a resource from the market or external sources.

    RESOURCE_URI can be:

    \b
    Marketplace resources:
    - skill://web-scraper or agent://data-analyst
    - Resource ID: abc123-def456

    \b
    External protocols (new!):
    - Local path: skill@/path/to/skill
    - HTTP/HTTPS: skill@http://server/skill.zip
    - Git repo: plugin@git@github.com:user/repo.git/path
    - File protocol: agent@file://server/share/agent

    Examples:

        # Install from marketplace
        davy-market install skill://web-scraper

        # Install from local path
        davy-market install skill@/home/user/my-skill --output ./skills

        # Install from HTTP URL
        davy-market install agent@http://example.com/agent.zip --output ./agents

        # Install from Git repository
        davy-market install plugin@git@github.com:user/repo.git/plugin_dir

        # Install from Git with specific branch
        davy-market install skill@git@github.com:user/repo.git --branch main
    """
    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Try extended URI parser first (new protocols)
    try:
        parsed = parse_extended_resource_uri(resource_uri)

        # If it's a protocol-based resource, use protocol handler
        if not parsed.is_marketplace and parsed.protocol:
            click.echo(f"Installing {parsed.resource_type} from {parsed.protocol} source...")
            click.echo(f"Source: {parsed.source}")

            try:
                handler = get_handler(parsed.protocol)

                # Protocol-specific options
                handler_kwargs = {}
                if parsed.protocol in ("http", "https"):
                    handler_kwargs["timeout"] = timeout
                elif parsed.protocol == "git":
                    if branch:
                        handler_kwargs["branch"] = branch

                result = handler.install(
                    resource_type=parsed.resource_type,
                    protocol=parsed.protocol,
                    source=parsed.source,
                    output_dir=output_dir,
                    **handler_kwargs,
                )

                if result.success:
                    click.echo(
                        click.style(f"✓ {result.message}", fg="green", bold=True)
                    )
                    click.echo(
                        click.style(f"Installed to: {result.install_path}", fg="green")
                    )
                    return
                else:
                    click.echo(
                        click.style(f"✗ Installation failed: {result.message}", fg="red"),
                        err=True,
                    )
                    raise click.Abort()

            except ValueError as e:
                click.echo(click.style(f"✗ Unsupported protocol: {e}", fg="red"), err=True)
                click.echo(
                    f"Supported protocols: {', '.join(HANDLER_REGISTRY.keys())}"
                )
                raise click.Abort()
            except Exception as e:
                click.echo(
                    click.style(f"✗ Installation error: {e}", fg="red"),
                    err=True,
                )
                raise click.Abort()

    except Exception as e:
        # If extended parsing fails, fall back to legacy format
        click.echo(f"Note: {e}")
        click.echo("Falling back to marketplace format...")

    # Legacy marketplace format (backward compatibility)
    resource_type, resource_id = parse_resource_uri(resource_uri)

    if resource_type is None:
        # Try to find by name
        click.echo(f"Searching for resource: {resource_id}...")
        with get_api_client() as client:
            try:
                search_result = client.search(resource_id, limit=1)
                results = search_result.get("results", [])
                if results:
                    resource = results[0]
                    resource_type = resource["type"]
                    resource_id = resource["id"]
                    click.echo(f"Found: {resource['name']} ({resource_type})")
                else:
                    click.echo(
                        click.style(f"Resource '{resource_id}' not found.", fg="red"), err=True
                    )
                    raise click.Abort()
            except httpx.HTTPError as e:
                click.echo(click.style(f"Error searching: {e}", fg="red"), err=True)
                raise click.Abort()

    with get_api_client() as client:
        try:
            click.echo(f"Downloading {resource_type}...")
            downloaded_path = client.download_resource(
                resource_type, resource_id, format=format, output_dir=output_dir
            )

            click.echo(click.style(f"Downloaded to: {downloaded_path}", fg="green", bold=True))

            # Extract if zip
            if format == "zip" and downloaded_path.suffix == ".zip":
                click.echo("Extracting...")
                with zipfile.ZipFile(downloaded_path, "r") as zip_ref:
                    zip_ref.extractall(output_dir)
                    extracted_files = zip_ref.namelist()
                click.echo(click.style(f"Extracted {len(extracted_files)} files.", fg="green"))

                # Optionally remove zip file
                # downloaded_path.unlink()

            click.echo(click.style("Installation complete!", fg="green", bold=True))

        except httpx.HTTPError as e:
            click.echo(click.style(f"Error downloading: {e}", fg="red"), err=True)
            raise click.Abort()
        except Exception as e:
            click.echo(click.style(f"Error: {e}", fg="red"), err=True)
            raise click.Abort()
