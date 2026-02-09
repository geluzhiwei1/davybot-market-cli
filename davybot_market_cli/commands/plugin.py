"""Plugin command for CLI."""

import json
import click
from pathlib import Path


@click.group()
def plugin() -> None:
    """Plugin management commands."""
    pass


@plugin.command("list")
@click.option("--workspace", "-w", type=click.Path(exists=True, path_type=Path), required=True, help="Workspace directory")
@click.option("--type", "-t", type=click.Choice(["all", "skill", "agent", "plugin"]), default="all", help="Filter by resource type")
@click.option("--output", "-o", type=click.Choice(["json", "table"]), default="json", help="Output format")
def list_plugins(workspace: Path, type: str, output: str) -> None:
    """List installed resources in workspace.

    Examples:

        davy-market plugin list --workspace ./my-workspace

        davy-market plugin list --workspace ./my-workspace --type plugin

        davy-market plugin list --workspace ./my-workspace --output table
    """
    # Define resource directories
    resource_dirs = {
        "skill": workspace / ".dawei" / "skills",
        "agent": workspace / ".dawei" / "agents",
        "plugin": workspace / ".dawei" / "plugins",
    }

    resources = {
        "skills": [],
        "agents": [],
        "plugins": [],
    }

    # Scan each directory
    for resource_type, resource_dir in resource_dirs.items():
        if not resource_dir.exists() or not resource_dir.is_dir():
            continue

        for resource_path in resource_dir.iterdir():
            if not resource_path.is_dir():
                continue

            try:
                # Try to read metadata file
                metadata_file = resource_path / "metadata.json"
                metadata: dict[str, any] = {}

                if metadata_file.exists():
                    with open(metadata_file, encoding="utf-8") as f:
                        metadata = json.load(f)

                # Build resource info
                resource_info = {
                    "name": metadata.get("name") or resource_path.name,
                    "type": resource_type,
                    "version": metadata.get("version", "unknown"),
                    "description": metadata.get("description", ""),
                    "author": metadata.get("author", ""),
                    "install_path": str(resource_path),
                    "enabled": metadata.get("enabled", True),
                    "installed_at": metadata.get("installed_at", ""),
                    "metadata": metadata,
                }

                # Add to appropriate list
                if resource_type == "skill":
                    resources["skills"].append(resource_info)
                elif resource_type == "agent":
                    resources["agents"].append(resource_info)
                elif resource_type == "plugin":
                    resources["plugins"].append(resource_info)

            except json.JSONDecodeError as e:
                # Invalid metadata, add minimal entry
                resource_info = {
                    "name": resource_path.name,
                    "type": resource_type,
                    "version": "unknown",
                    "description": "Failed to parse metadata",
                    "author": "",
                    "install_path": str(resource_path),
                    "enabled": False,
                    "installed_at": "",
                    "metadata": {"error": str(e)},
                }

                if resource_type == "plugin":
                    resources["plugins"].append(resource_info)
            except Exception:
                # Skip problematic entries
                continue

    # Filter by type if requested
    if type == "skill":
        filtered_resources = {"skills": resources["skills"]}
    elif type == "agent":
        filtered_resources = {"agents": resources["agents"]}
    elif type == "plugin":
        filtered_resources = {"plugins": resources["plugins"]}
    else:
        filtered_resources = resources

    # Output results
    if output == "json":
        # Return all plugins in format expected by CliWrapper
        result = {
            "success": True,
            "plugins": filtered_resources.get("plugins", []),
            "total": len(filtered_resources.get("plugins", [])),
        }
        click.echo(json.dumps(result, indent=2))
    else:
        # Table output
        plugins_list = filtered_resources.get("plugins", [])
        if not plugins_list:
            click.echo("No plugins found.")
            return

        click.echo(f"Found {len(plugins_list)} plugin(s):\n")
        for i, plugin in enumerate(plugins_list, 1):
            click.echo(f"{i}. {plugin['name']}")
            click.echo(f"   Version: {plugin['version']}")
            click.echo(f"   Description: {plugin['description']}")
            click.echo(f"   Path: {plugin['install_path']}")
            click.echo()
