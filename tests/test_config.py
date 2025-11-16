"""
Unit tests for configuration management.
"""

import json
import os
import stat
import tempfile
import threading
import time
import pytest
from pathlib import Path
from unittest.mock import patch, mock_open

from ghsw.config import GitHubAccount, ConfigManager, SECURE_FILE_MODE, SECURE_DIR_MODE


class TestGitHubAccount:
    """Tests for GitHubAccount dataclass."""

    def test_valid_account_creation(self):
        """Test creating a valid GitHub account."""
        account = GitHubAccount(
            name="personal",
            email="test@example.com",
            github_username="testuser"
        )
        assert account.name == "personal"
        assert account.email == "test@example.com"
        assert account.github_username == "testuser"
        assert account.ssh_key_path is None
        assert account.ssh_host is None

    def test_account_with_optional_fields(self):
        """Test creating account with optional fields."""
        account = GitHubAccount(
            name="work",
            email="work@company.com",
            github_username="workuser",
            ssh_key_path="/path/to/key",
            ssh_host="github.com-work"
        )
        assert account.ssh_key_path == "/path/to/key"
        assert account.ssh_host == "github.com-work"

    def test_empty_name_validation(self):
        """Test that empty name raises ValueError."""
        with pytest.raises(ValueError, match="Account name cannot be empty"):
            GitHubAccount(
                name="",
                email="test@example.com",
                github_username="testuser"
            )

    def test_whitespace_name_validation(self):
        """Test that whitespace-only name raises ValueError."""
        with pytest.raises(ValueError, match="Account name cannot be empty"):
            GitHubAccount(
                name="   ",
                email="test@example.com",
                github_username="testuser"
            )

    def test_empty_email_validation(self):
        """Test that empty email raises ValueError."""
        with pytest.raises(ValueError, match="Email cannot be empty"):
            GitHubAccount(
                name="test",
                email="",
                github_username="testuser"
            )

    def test_invalid_email_validation(self):
        """Test that invalid email format raises ValueError."""
        with pytest.raises(ValueError, match="Invalid email format"):
            GitHubAccount(
                name="test",
                email="notanemail",
                github_username="testuser"
            )

    def test_empty_github_username_validation(self):
        """Test that empty GitHub username raises ValueError."""
        with pytest.raises(ValueError, match="GitHub username cannot be empty"):
            GitHubAccount(
                name="test",
                email="test@example.com",
                github_username=""
            )


class TestConfigManager:
    """Tests for ConfigManager class."""

    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary directory for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def config_manager(self, temp_config_dir):
        """Create a ConfigManager with temporary directory."""
        return ConfigManager(config_dir=temp_config_dir)

    @pytest.fixture
    def sample_account(self):
        """Create a sample GitHub account for testing."""
        return GitHubAccount(
            name="personal",
            email="test@example.com",
            github_username="testuser",
            ssh_key_path="/home/user/.ssh/id_rsa",
            ssh_host="github.com-personal"
        )

    def test_init_with_default_config_dir(self):
        """Test initialization with default config directory."""
        manager = ConfigManager()
        expected_dir = Path.home() / ".config" / "ghsw"
        assert manager.config_dir == expected_dir

    def test_init_with_custom_config_dir(self, temp_config_dir):
        """Test initialization with custom config directory."""
        manager = ConfigManager(config_dir=temp_config_dir)
        assert str(manager.config_dir) == temp_config_dir

    def test_config_file_path_property(self, config_manager):
        """Test config_file_path property returns correct path."""
        expected_path = os.path.join(str(config_manager.config_dir), "config.json")
        assert config_manager.config_file_path == expected_path

    def test_ensure_config_dir_creates_directory(self, config_manager):
        """Test that _ensure_config_dir creates directory if it doesn't exist."""
        # Remove the directory if it exists
        if config_manager.config_dir.exists():
            config_manager.config_dir.rmdir()

        config_manager._ensure_config_dir()
        assert config_manager.config_dir.exists()
        assert config_manager.config_dir.is_dir()

    def test_load_config_nonexistent_file(self, config_manager):
        """Test loading config when file doesn't exist."""
        config = config_manager._load_config()
        assert config == {"accounts": {}}

    def test_load_config_existing_file(self, config_manager):
        """Test loading config from existing file."""
        # Create config file with test data
        config_data = {
            "accounts": {
                "personal": {
                    "name": "personal",
                    "email": "test@example.com",
                    "github_username": "testuser",
                    "ssh_key_path": None,
                    "ssh_host": None
                }
            }
        }

        config_manager._ensure_config_dir()
        with open(config_manager.config_file, 'w') as f:
            json.dump(config_data, f)

        loaded_config = config_manager._load_config()
        assert loaded_config == config_data

    def test_load_config_invalid_json(self, config_manager):
        """Test loading config with invalid JSON."""
        config_manager._ensure_config_dir()
        with open(config_manager.config_file, 'w') as f:
            f.write("invalid json content")

        with pytest.raises(ValueError, match="Invalid JSON in config file"):
            config_manager._load_config()

    def test_load_config_missing_accounts_key(self, config_manager):
        """Test loading config without accounts key adds empty accounts."""
        config_data = {"other_key": "value"}

        config_manager._ensure_config_dir()
        with open(config_manager.config_file, 'w') as f:
            json.dump(config_data, f)

        loaded_config = config_manager._load_config()
        assert "accounts" in loaded_config
        assert loaded_config["accounts"] == {}

    def test_save_config_creates_backup(self, config_manager):
        """Test that saving config creates backup of existing file."""
        original_data = {"test": "data"}
        new_data = {"accounts": {}}

        # Create original config
        config_manager._ensure_config_dir()
        with open(config_manager.config_file, 'w') as f:
            json.dump(original_data, f)

        # Save new config
        config_manager._save_config(new_data)

        # Check backup was created
        backup_file = config_manager.config_file.with_suffix('.json.backup')
        assert backup_file.exists()

        with open(backup_file, 'r') as f:
            backup_data = json.load(f)
        assert backup_data == original_data

    def test_load_accounts_empty_config(self, config_manager):
        """Test loading accounts from empty config."""
        accounts = config_manager.load_accounts()
        assert accounts == {}

    def test_load_accounts_with_data(self, config_manager, sample_account):
        """Test loading accounts from config with data."""
        # Save account first
        config_manager.add_account(sample_account)

        # Load accounts
        accounts = config_manager.load_accounts()

        assert len(accounts) == 1
        assert "personal" in accounts
        loaded_account = accounts["personal"]
        assert loaded_account.name == sample_account.name
        assert loaded_account.email == sample_account.email
        assert loaded_account.github_username == sample_account.github_username

    def test_add_account(self, config_manager, sample_account):
        """Test adding a new account."""
        config_manager.add_account(sample_account)

        # Verify account was saved
        accounts = config_manager.load_accounts()
        assert sample_account.name in accounts
        assert accounts[sample_account.name].email == sample_account.email

    def test_add_duplicate_account_raises_error(self, config_manager, sample_account):
        """Test that adding duplicate account raises ValueError."""
        config_manager.add_account(sample_account)

        with pytest.raises(ValueError, match="Account 'personal' already exists"):
            config_manager.add_account(sample_account)

    def test_remove_existing_account(self, config_manager, sample_account):
        """Test removing an existing account."""
        config_manager.add_account(sample_account)

        result = config_manager.remove_account("personal")
        assert result is True

        accounts = config_manager.load_accounts()
        assert "personal" not in accounts

    def test_remove_nonexistent_account(self, config_manager):
        """Test removing non-existent account returns False."""
        result = config_manager.remove_account("nonexistent")
        assert result is False

    def test_get_existing_account(self, config_manager, sample_account):
        """Test getting an existing account."""
        config_manager.add_account(sample_account)

        retrieved_account = config_manager.get_account("personal")
        assert retrieved_account is not None
        assert retrieved_account.name == sample_account.name

    def test_get_nonexistent_account(self, config_manager):
        """Test getting non-existent account returns None."""
        account = config_manager.get_account("nonexistent")
        assert account is None

    def test_list_accounts_empty(self, config_manager):
        """Test listing accounts when none exist."""
        accounts = config_manager.list_accounts()
        assert accounts == []

    def test_list_accounts_with_data(self, config_manager, sample_account):
        """Test listing accounts with data."""
        # Add multiple accounts
        account2 = GitHubAccount(
            name="work",
            email="work@company.com",
            github_username="workuser"
        )

        config_manager.add_account(sample_account)
        config_manager.add_account(account2)

        accounts = config_manager.list_accounts()
        assert len(accounts) == 2

        names = {account.name for account in accounts}
        assert names == {"personal", "work"}

    def test_load_accounts_with_invalid_account_data(self, config_manager):
        """Test loading accounts with invalid account data skips bad entries."""
        config_data = {
            "accounts": {
                "valid": {
                    "name": "valid",
                    "email": "valid@example.com",
                    "github_username": "validuser",
                    "ssh_key_path": None,
                    "ssh_host": None
                },
                "invalid": {
                    "name": "invalid",
                    "email": "not-an-email",  # Invalid email
                    "github_username": "invaliduser",
                    "ssh_key_path": None,
                    "ssh_host": None
                }
            }
        }

        config_manager._ensure_config_dir()
        with open(config_manager.config_file, 'w') as f:
            json.dump(config_data, f)

        # Capture print output to verify warning
        with patch('builtins.print') as mock_print:
            accounts = config_manager.load_accounts()

        # Should only load valid account
        assert len(accounts) == 1
        assert "valid" in accounts
        assert "invalid" not in accounts

        # Should print warning about invalid account
        mock_print.assert_called()
        warning_call = [call for call in mock_print.call_args_list
                       if "invalid account" in str(call)]
        assert len(warning_call) > 0

    def test_config_file_has_secure_permissions(self, config_manager, sample_account):
        """Test that config file has secure permissions (0o600)."""
        config_manager.add_account(sample_account)

        # Check file permissions
        stat_info = os.stat(config_manager.config_file)
        mode = stat_info.st_mode & 0o777
        assert mode == SECURE_FILE_MODE, f"Config file has insecure permissions: {oct(mode)}"

    def test_config_dir_has_secure_permissions(self, config_manager):
        """Test that config directory has secure permissions (0o700)."""
        config_manager._ensure_config_dir()

        stat_info = os.stat(config_manager.config_dir)
        mode = stat_info.st_mode & 0o777
        assert mode == SECURE_DIR_MODE, f"Config directory has insecure permissions: {oct(mode)}"

    def test_backup_has_secure_permissions(self, config_manager, sample_account):
        """Test that backup file has secure permissions."""
        # Add account to create initial config
        config_manager.add_account(sample_account)

        # Modify to trigger backup creation
        sample_account.email = "new@example.com"
        config_manager.save_accounts({sample_account.name: sample_account})

        backup_file = config_manager.config_file.with_suffix('.json.backup')
        if backup_file.exists():
            stat_info = os.stat(backup_file)
            mode = stat_info.st_mode & 0o777
            assert mode == SECURE_FILE_MODE, f"Backup file has insecure permissions: {oct(mode)}"

    def test_save_config_is_atomic(self, config_manager, sample_account):
        """Test that config save is atomic (no partial writes visible)."""
        config_manager.add_account(sample_account)

        # This test verifies that concurrent reads never see partial writes
        # by attempting to read while writing occurs
        errors = []

        def reader():
            for _ in range(50):
                try:
                    config_manager.load_accounts()
                except (json.JSONDecodeError, ValueError) as e:
                    errors.append(e)
                time.sleep(0.001)  # Small delay to increase chance of catching race

        # Start reader thread
        reader_thread = threading.Thread(target=reader)
        reader_thread.start()

        # Perform multiple saves
        for i in range(25):
            account = GitHubAccount(
                name=f"account{i}",
                email=f"test{i}@example.com",
                github_username=f"user{i}"
            )
            config_manager.save_accounts({account.name: account})
            time.sleep(0.001)  # Small delay to allow race conditions

        reader_thread.join()

        # Should never see corrupted JSON due to atomic writes
        assert len(errors) == 0, f"Found {len(errors)} race condition errors: {errors}"