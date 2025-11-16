"""
Configuration management for GitHub Switcher.

This module handles reading, writing, and validating the configuration file
that stores GitHub account information.
"""

import json
import os
import pathlib
import shutil
import tempfile
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

# Secure file permissions: owner read/write only
SECURE_FILE_MODE = 0o600  # rw-------
SECURE_DIR_MODE = 0o700   # rwx------


@dataclass
class GitHubAccount:
    """Represents a GitHub account configuration."""

    name: str
    email: str
    github_username: str
    ssh_key_path: Optional[str] = None
    ssh_host: Optional[str] = None

    def __post_init__(self):
        """Validate account data after initialization."""
        if not self.name.strip():
            raise ValueError("Account name cannot be empty")
        if not self.email.strip():
            raise ValueError("Email cannot be empty")
        if not self.github_username.strip():
            raise ValueError("GitHub username cannot be empty")
        if '@' not in self.email:
            raise ValueError("Invalid email format")


class ConfigManager:
    """Manages the GitHub Switcher configuration file."""

    DEFAULT_CONFIG_DIR = os.path.expanduser("~/.config/ghsw")
    DEFAULT_CONFIG_FILE = "config.json"

    def __init__(self, config_dir: Optional[str] = None):
        """Initialize configuration manager.

        Args:
            config_dir: Override default configuration directory
        """
        self.config_dir = pathlib.Path(config_dir or self.DEFAULT_CONFIG_DIR)
        self.config_file = self.config_dir / self.DEFAULT_CONFIG_FILE
        self._accounts: Dict[str, GitHubAccount] = {}

    def _ensure_config_dir(self) -> None:
        """Ensure configuration directory exists with secure permissions."""
        self.config_dir.mkdir(parents=True, exist_ok=True)
        # Set secure permissions on config directory
        self.config_dir.chmod(SECURE_DIR_MODE)

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file.

        Returns:
            Configuration dictionary

        Raises:
            FileNotFoundError: If config file doesn't exist
            json.JSONDecodeError: If config file is invalid JSON
        """
        if not self.config_file.exists():
            return {"accounts": {}}

        try:
            with open(self.config_file, 'r') as f:
                data = json.load(f)

            # Validate config structure
            if not isinstance(data, dict):
                raise ValueError("Config file must contain a JSON object")
            if "accounts" not in data:
                data["accounts"] = {}

            return data
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in config file: {e}")

    def _save_config(self, data: Dict[str, Any]) -> None:
        """Save configuration to file atomically with secure permissions.

        Args:
            data: Configuration data to save
        """
        self._ensure_config_dir()

        # Create backup atomically if config exists
        if self.config_file.exists():
            backup_file = self.config_file.with_suffix('.json.backup')
            try:
                # Use atomic copy to avoid TOCTOU race condition
                shutil.copy2(self.config_file, backup_file)
                # Set secure permissions on backup
                backup_file.chmod(SECURE_FILE_MODE)
            except (IOError, OSError) as e:
                # Log but don't fail on backup error
                print(f"Warning: Failed to create backup: {e}")

        # Write to temporary file first, then atomic rename
        fd, temp_path = tempfile.mkstemp(
            dir=self.config_dir,
            prefix='.config.json.tmp',
            text=True
        )

        try:
            # Set secure permissions immediately on temp file
            os.chmod(temp_path, SECURE_FILE_MODE)

            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=2, sort_keys=True)

            # Atomic rename (POSIX systems only, but acceptable for this use case)
            os.replace(temp_path, self.config_file)

            # Ensure final config file has secure permissions
            self.config_file.chmod(SECURE_FILE_MODE)

        except Exception:
            # Clean up temp file if write failed
            try:
                os.unlink(temp_path)
            except OSError:
                pass
            raise

    def load_accounts(self) -> Dict[str, GitHubAccount]:
        """Load all accounts from configuration.

        Returns:
            Dictionary mapping account names to GitHubAccount objects
        """
        try:
            config_data = self._load_config()
            accounts = {}

            for name, account_data in config_data.get("accounts", {}).items():
                try:
                    account = GitHubAccount(**account_data)
                    accounts[name] = account
                except (TypeError, ValueError) as e:
                    print(f"Warning: Skipping invalid account '{name}': {e}")

            self._accounts = accounts
            return accounts

        except Exception as e:
            print(f"Error loading configuration: {e}")
            return {}

    def save_accounts(self, accounts: Dict[str, GitHubAccount]) -> None:
        """Save accounts to configuration file.

        Args:
            accounts: Dictionary of accounts to save
        """
        config_data = {
            "accounts": {
                name: asdict(account) for name, account in accounts.items()
            }
        }
        self._save_config(config_data)
        self._accounts = accounts.copy()

    def add_account(self, account: GitHubAccount) -> None:
        """Add a new account to the configuration.

        Args:
            account: The GitHub account to add

        Raises:
            ValueError: If account with same name already exists
        """
        accounts = self.load_accounts()

        if account.name in accounts:
            raise ValueError(f"Account '{account.name}' already exists")

        accounts[account.name] = account
        self.save_accounts(accounts)

    def remove_account(self, name: str) -> bool:
        """Remove an account from the configuration.

        Args:
            name: Name of the account to remove

        Returns:
            True if account was removed, False if it didn't exist
        """
        accounts = self.load_accounts()

        if name not in accounts:
            return False

        del accounts[name]
        self.save_accounts(accounts)
        return True

    def get_account(self, name: str) -> Optional[GitHubAccount]:
        """Get a specific account by name.

        Args:
            name: Name of the account to retrieve

        Returns:
            GitHubAccount object or None if not found
        """
        accounts = self.load_accounts()
        return accounts.get(name)

    def list_accounts(self) -> List[GitHubAccount]:
        """Get list of all configured accounts.

        Returns:
            List of all GitHubAccount objects
        """
        accounts = self.load_accounts()
        return list(accounts.values())

    @property
    def config_file_path(self) -> str:
        """Get the path to the configuration file."""
        return str(self.config_file)