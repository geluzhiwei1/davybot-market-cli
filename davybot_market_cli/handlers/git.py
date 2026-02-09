"""Git protocol handler."""

import shutil
import tempfile
from pathlib import Path
from typing import Optional

from .base import ProtocolHandler, HandlerResult


def _ensure_gitpython():
    """Ensure GitPython is installed."""
    try:
        from git import Repo, GitCommandError
        return Repo, GitCommandError
    except ImportError:
        raise ImportError(
            "GitPython is required for git protocol support. "
            "Install it with: pip install gitpython"
        )


class GitHandler(ProtocolHandler):
    """Handler for Git repositories.

    Supports:
    - git@github.com:user/repo.git
    - git@github.com:user/repo.git/subdir
    - https://github.com/user/repo.git
    - https://github.com/user/repo.git/subdir
    """

    def can_handle(self, protocol: str, source: str) -> bool:
        """Check if source is a git repository."""
        return protocol == "git" or source.startswith(
            ("git@", "git://", "https://github.com/", "http://github.com/")
        )

    def install(
        self,
        resource_type: str,
        protocol: str,
        source: str,
        output_dir: Path,
        **kwargs,
    ) -> HandlerResult:
        """Install from Git repository.

        Args:
            resource_type: Type of resource
            protocol: Protocol name (should be 'git')
            source: Git repository URL with optional subdirectory
            output_dir: Target installation directory
            **kwargs: Additional options:
                - branch: Branch or tag to checkout (default: main/master)
                - depth: Git clone depth (default: 1 for shallow clone)

        Returns:
            HandlerResult with installation status
        """
        # Lazy import of GitPython
        Repo, GitCommandError = _ensure_gitpython()

        temp_dir = None
        try:
            output_dir = self._validate_output_dir(output_dir)

            # Parse git source
            repo_url, subdirectory = self._parse_git_source(source)

            # Determine branch
            branch = kwargs.get("branch", None)
            depth = kwargs.get("depth", 1)

            # Clone to temporary directory
            temp_dir = Path(tempfile.mkdtemp(prefix="davy-market-git-"))
            self._clone_repository(repo_url, temp_dir, branch, depth, Repo, GitCommandError)

            # Determine source and destination paths
            if subdirectory:
                source_path = temp_dir / subdirectory
                if not source_path.exists():
                    return HandlerResult(
                        success=False,
                        install_path=output_dir,
                        message=f"Subdirectory not found in repository: {subdirectory}",
                        resource_type=resource_type,
                    )
                install_name = Path(subdirectory).name
            else:
                source_path = temp_dir
                # Extract repo name from URL
                repo_name = Path(repo_url).stem
                if repo_name.endswith(".git"):
                    repo_name = repo_name[:-4]
                install_name = repo_name

            install_path = output_dir / install_name

            # Copy to install location
            if source_path.is_dir():
                shutil.copytree(source_path, install_path)
            else:
                shutil.copy2(source_path, install_path)

            return HandlerResult(
                success=True,
                install_path=install_path,
                message=f"Cloned from {repo_url}" + (f" ({subdirectory})" if subdirectory else ""),
                resource_type=resource_type,
            )

        except GitCommandError as e:
            return HandlerResult(
                success=False,
                install_path=output_dir,
                message=f"Git command failed: {e.stderr.strip() if e.stderr else str(e)}",
                resource_type=resource_type,
            )
        except Exception as e:
            return HandlerResult(
                success=False,
                install_path=output_dir,
                message=f"Failed to clone repository: {e}",
                resource_type=resource_type,
            )
        finally:
            # Clean up temporary directory
            if temp_dir and temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    def _parse_git_source(self, source: str) -> tuple[str, Optional[str]]:
        """Parse git source URL and optional subdirectory.

        Examples:
            git@github.com:user/repo.git -> (git@github.com:user/repo.git, None)
            git@github.com:user/repo.git/subdir -> (git@github.com:user/repo.git, subdir)
            https://github.com/user/repo.git/path -> (https://github.com/user/repo.git, path)

        Args:
            source: Git source string

        Returns:
            Tuple of (repo_url, subdirectory)

        Raises:
            ValueError: If source format is invalid
        """
        # Remove 'git@' prefix if present (it's part of the URL, not protocol)
        if source.startswith("git@") or source.startswith(("https://", "http://", "git://")):
            # Check if there's a subdirectory path
            if ".git/" in source:
                repo_url, subdir = source.split(".git/", 1)
                repo_url += ".git"
                return repo_url, subdir
            elif ".git" in source:
                # No subdirectory
                return source, None
            else:
                # Repository URL without .git suffix
                if "/" in source and source.count("/") >= 2:
                    # Check for subdirectory after repo name
                    parts = source.rstrip("/").split("/")
                    if len(parts) > 3:  # More than protocol/repo/name
                        # Find where repo name ends
                        for i, part in enumerate(parts):
                            if i >= 2 and part and not part.startswith(("http", "git")):
                                repo_url = "/".join(parts[: i + 1])
                                subdir = "/".join(parts[i + 1 :]) if i + 1 < len(parts) else None
                                return repo_url, subdir
                return source, None
        else:
            raise ValueError(f"Invalid git source format: {source}")

    def _clone_repository(
        self, repo_url: str, dest_dir: Path, branch: Optional[str], depth: int, Repo, GitCommandError
    ) -> None:
        """Clone git repository.

        Args:
            repo_url: Git repository URL
            dest_dir: Destination directory
            branch: Branch or tag to checkout (None for default)
            depth: Clone depth (1 for shallow clone, None for full)
            Repo: GitPython Repo class
            GitCommandError: GitPython GitCommandError class

        Raises:
            GitCommandError: If clone fails
            RuntimeError: If clone fails for other reasons
        """
        try:
            clone_args = {"depth": depth} if depth and depth > 0 else {}
            if branch:
                clone_args["branch"] = branch

            Repo.clone_from(repo_url, dest_dir, **clone_args)
        except GitCommandError as e:
            raise e
        except Exception as e:
            raise RuntimeError(f"Failed to clone repository: {e}")
