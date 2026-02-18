"""Info command for CLI."""

import click
import httpx
from ..utils import get_api_client, parse_resource_uri
from ..exceptions import NotFoundError, ValidationError, APIError, DavybotMarketError


@click.command()
@click.argument("resource_uri")
@click.option(
    "--output", "-o", type=click.Choice(["table", "json"]), default="table", help="Output format"
)
def info(resource_uri: str, output: str) -> None:
    """Show detailed information about a resource.

    RESOURCE_URI must be a full resource ID:
    - skill://github.com/user/repo/skill-name
    - agent://davybot.com/team-name/agent-name
    - mcp://server/mcp-server-name
    - knowledge://org/knowledge-base-name

    Examples:

        davy-market info skill://github.com/anthropics/skills/skills/webapp-testing

        davy-market info agent://davybot.com/patent-team --output json
    """
    # Parse resource URI
    resource_type, resource_id = parse_resource_uri(resource_uri)

    if resource_type is None:
        # Require full resource URI format
        click.echo(
            click.style(
                f"Invalid resource URI format: '{resource_uri}'\n\n"
                f"Please use one of the following formats:\n"
                f"  - skill://<resource-id>\n"
                f"  - agent://<resource-id>\n"
                f"  - mcp://<resource-id>\n"
                f"  - knowledge://<resource-id>\n\n"
                f"Example: skill://github.com/user/repo/skill-name",
                fg="red",
            ),
            err=True,
        )
        raise click.Abort()

    with get_api_client() as client:
        try:
            resource = client.get_resource(resource_type, resource_id)

            if output == "json":
                import json

                click.echo(json.dumps(resource, indent=2))
            else:
                # Display formatted info
                click.echo(click.style(resource["name"], fg="cyan", bold=True))
                click.echo(f"{'=' * 60}")
                click.echo(f"Type:        {resource['type']}")
                click.echo(f"Version:     {resource['version']}")
                click.echo(f"Author:      {resource.get('author', 'Unknown')}")
                click.echo(f"Rating:      {resource['rating']:.1f}/5.0")
                click.echo(f"Downloads:   {resource['downloads']}")
                click.echo()

                if resource.get("description"):
                    click.echo(click.style("Description:", bold=True))
                    click.echo(resource["description"])
                    click.echo()

                if resource.get("tags"):
                    click.echo(click.style("Tags:", bold=True))
                    click.echo(", ".join(resource["tags"]))
                    click.echo()

                if resource.get("extra_metadata"):
                    click.echo(click.style("Metadata:", bold=True))
                    import json as json_mod

                    click.echo(json_mod.dumps(resource["extra_metadata"], indent=2))
                    click.echo()

                click.echo(click.style("Installation:", bold=True))
                click.echo(f"  davy-market install {resource_type}://{resource['name']}")
                click.echo("  # or by ID:")
                click.echo(f"  davy-market install {resource_id}")
                click.echo()

        except NotFoundError:
            click.echo(click.style("Error: Resource not found", fg="red"), err=True)
            raise click.Abort()
        except ValidationError as e:
            click.echo(click.style(f"Error: Invalid request - {e}", fg="red"), err=True)
            raise click.Abort()
        except APIError as e:
            click.echo(click.style(f"Error: API error - {e}", fg="red"), err=True)
            raise click.Abort()
        except (DavybotMarketError, httpx.HTTPError) as e:
            click.echo(click.style(f"Error fetching resource: {e}", fg="red"), err=True)
            raise click.Abort()
