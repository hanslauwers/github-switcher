"""
Git utilities for GitHub Switcher.

This module provides safe, read-only git operations for detecting current
configuration and repository information.
"""

import os
import subprocess
from typing import Optional, Tuple
from pathlib import Path

# Security: Short timeout to prevent DoS attacks
GIT_COMMAND_TIMEOUT = 2  # seconds


class GitError(Exception):
    """Exception raised for Git-related errors."""
    pass


def _validate_path(path: str) -> str:
    """Validate and normalize a file system path.

    Args:
        path: Path to validate

    Returns:
        Absolute, normalized path

    Raises:
        GitError: If path is invalid or contains traversal attempts
    """
    if not path:
        return os.getcwd()

    # Check for null bytes (common injection technique)
    if '\x00' in path:
        raise GitError("Path contains null bytes")

    # Resolve to absolute path and normalize
    try:
        resolved_path = Path(path).resolve(strict=False)
    except (ValueError, RuntimeError) as e:
        raise GitError(f"Invalid path: {e}")

    # Convert back to string
    normalized = str(resolved_path)

    # Basic sanity check - path should be absolute
    if not os.path.isabs(normalized):
        raise GitError(f"Path must be absolute: {path}")

    return normalized


class GitUtils:
    """Utility class for safe Git operations."""

    @staticmethod
    def is_git_repository(path: Optional[str] = None) -> bool:
        """Check if the given path (or current directory) is a git repository.

        Args:
            path: Path to check, defaults to current directory

        Returns:
            True if it's a git repository, False otherwise
        """
        original_cwd = None
        try:
            if path:
                validated_path = _validate_path(path)
                original_cwd = os.getcwd()
                os.chdir(validated_path)

            result = subprocess.run(
                ["git", "rev-parse", "--is-inside-work-tree"],
                capture_output=True,
                text=True,
                timeout=GIT_COMMAND_TIMEOUT
            )
            return result.returncode == 0 and result.stdout.strip() == "true"

        except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError):
            return False
        finally:
            if original_cwd:
                os.chdir(original_cwd)

    @staticmethod
    def get_git_config(key: str, local: bool = True, path: Optional[str] = None) -> Optional[str]:
        """Get a git configuration value.

        Args:
            key: The git config key to retrieve
            local: If True, get local repository config; if False, get global config
            path: Path to the git repository, defaults to current directory

        Returns:
            Configuration value or None if not found

        Raises:
            GitError: If git command fails
        """
        original_cwd = None
        try:
            if path:
                validated_path = _validate_path(path)
                original_cwd = os.getcwd()
                os.chdir(validated_path)

            cmd = ["git", "config"]
            if local:
                cmd.append("--local")
            else:
                cmd.append("--global")
            cmd.append(key)

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=GIT_COMMAND_TIMEOUT
            )

            if result.returncode == 0:
                return result.stdout.strip()
            elif result.returncode == 1:
                # Key not found
                return None
            else:
                raise GitError(f"Git config command failed: {result.stderr}")

        except subprocess.TimeoutExpired:
            raise GitError("Git command timed out")
        except FileNotFoundError:
            raise GitError("Git command not found")
        finally:
            if original_cwd:
                os.chdir(original_cwd)

    @staticmethod
    def get_current_user_info(path: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
        """Get current git user name and email for the repository.

        Args:
            path: Path to the git repository, defaults to current directory

        Returns:
            Tuple of (user.name, user.email) or (None, None) if not configured

        Raises:
            GitError: If not in a git repository or git command fails
        """
        if not GitUtils.is_git_repository(path):
            raise GitError("Not in a git repository")

        try:
            name = GitUtils.get_git_config("user.name", local=True, path=path)
            email = GitUtils.get_git_config("user.email", local=True, path=path)
            return name, email
        except GitError:
            # If local config fails, try global config
            try:
                name = GitUtils.get_git_config("user.name", local=False, path=path)
                email = GitUtils.get_git_config("user.email", local=False, path=path)
                return name, email
            except GitError:
                return None, None

    @staticmethod
    def get_remote_url(remote_name: str = "origin", path: Optional[str] = None) -> Optional[str]:
        """Get the URL of a git remote.

        Args:
            remote_name: Name of the remote (default: "origin")
            path: Path to the git repository, defaults to current directory

        Returns:
            Remote URL or None if not found

        Raises:
            GitError: If not in a git repository or git command fails
        """
        if not GitUtils.is_git_repository(path):
            raise GitError("Not in a git repository")

        original_cwd = None
        try:
            if path:
                validated_path = _validate_path(path)
                original_cwd = os.getcwd()
                os.chdir(validated_path)

            result = subprocess.run(
                ["git", "remote", "get-url", remote_name],
                capture_output=True,
                text=True,
                timeout=GIT_COMMAND_TIMEOUT
            )

            if result.returncode == 0:
                return result.stdout.strip()
            else:
                return None

        except subprocess.TimeoutExpired:
            raise GitError("Git command timed out")
        except FileNotFoundError:
            raise GitError("Git command not found")
        finally:
            if original_cwd:
                os.chdir(original_cwd)

    @staticmethod
    def get_repository_root(path: Optional[str] = None) -> Optional[str]:
        """Get the root directory of the git repository.

        Args:
            path: Path within the repository, defaults to current directory

        Returns:
            Path to repository root or None if not in a git repository
        """
        original_cwd = None
        try:
            if path:
                validated_path = _validate_path(path)
                original_cwd = os.getcwd()
                os.chdir(validated_path)

            result = subprocess.run(
                ["git", "rev-parse", "--show-toplevel"],
                capture_output=True,
                text=True,
                timeout=GIT_COMMAND_TIMEOUT
            )

            if result.returncode == 0:
                return result.stdout.strip()
            else:
                return None

        except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError):
            return None
        finally:
            if original_cwd:
                os.chdir(original_cwd)