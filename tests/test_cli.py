"""
Integration tests for CLI commands.
"""

import tempfile
import pytest
import subprocess
import os
from unittest.mock import patch, Mock
from io import StringIO

from ghsw.cli import GitHubSwitcherCLI, CLIError
from ghsw.config import ConfigManager, GitHubAccount
from ghsw.git_utils import GitUtils, GitError


class TestGitHubSwitcherCLI:
    """Tests for GitHubSwitcherCLI class."""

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
    def cli(self, config_manager):
        """Create a CLI instance with test config manager."""
        return GitHubSwitcherCLI(config_manager=config_manager)

    @pytest.fixture
    def sample_accounts(self, config_manager):
        """Create sample accounts for testing."""
        accounts = [
            GitHubAccount(
                name="personal",
                email="personal@example.com",
                github_username="personaluser"
            ),
            GitHubAccount(
                name="work",
                email="work@company.com",
                github_username="workuser",
                ssh_key_path="/path/to/work/key",
                ssh_host="github.com-work"
            )
        ]

        for account in accounts:
            config_manager.add_account(account)

        return accounts

    def test_format_account_table_empty(self, cli):
        """Test formatting empty account list."""
        result = cli.format_account_table([])
        assert result == "No GitHub accounts configured."

    def test_format_account_table_with_accounts(self, cli):
        """Test formatting account table with accounts."""
        accounts = [
            GitHubAccount(
                name="personal",
                email="personal@example.com",
                github_username="personaluser"
            ),
            GitHubAccount(
                name="work",
                email="work@company.com",
                github_username="workuser"
            )
        ]

        result = cli.format_account_table(accounts)

        assert "NAME" in result
        assert "EMAIL" in result
        assert "GITHUB USERNAME" in result
        assert "CURRENT" in result
        assert "personal" in result
        assert "work" in result
        assert "personal@example.com" in result
        assert "work@company.com" in result

    def test_format_account_table_with_current(self, cli):
        """Test formatting account table with current user indicated."""
        accounts = [
            GitHubAccount(
                name="personal",
                email="personal@example.com",
                github_username="personaluser"
            )
        ]

        result = cli.format_account_table(
            accounts,
            current_email="personal@example.com"
        )

        assert "✓" in result

    def test_cmd_list_empty(self, cli, capsys):
        """Test list command with no accounts."""
        result = cli.cmd_list(Mock())

        assert result == 0
        captured = capsys.readouterr()
        assert "No GitHub accounts configured." in captured.out

    def test_cmd_list_with_accounts(self, cli, sample_accounts, capsys):
        """Test list command with accounts."""
        result = cli.cmd_list(Mock())

        assert result == 0
        captured = capsys.readouterr()
        assert "personal" in captured.out
        assert "work" in captured.out
        assert "personal@example.com" in captured.out

    @patch.object(GitUtils, 'is_git_repository')
    @patch.object(GitUtils, 'get_current_user_info')
    def test_cmd_list_with_current_user(self, mock_get_user, mock_is_repo,
                                       cli, sample_accounts, capsys):
        """Test list command showing current user."""
        mock_is_repo.return_value = True
        mock_get_user.return_value = ("personal", "personal@example.com")

        result = cli.cmd_list(Mock())

        assert result == 0
        captured = capsys.readouterr()
        assert "✓" in captured.out

    def test_cmd_add_success(self, cli, capsys):
        """Test successful add command."""
        args = Mock()
        args.name = "test"
        args.email = "test@example.com"
        args.github_username = "testuser"

        result = cli.cmd_add(args)

        assert result == 0
        captured = capsys.readouterr()
        assert "✓ Added GitHub account 'test'" in captured.out
        assert "test@example.com" in captured.out

        # Verify account was actually added
        accounts = cli.config_manager.list_accounts()
        assert len(accounts) == 1
        assert accounts[0].name == "test"

    def test_cmd_add_with_default_username(self, cli, capsys):
        """Test add command with default GitHub username."""
        args = Mock()
        args.name = "test"
        args.email = "test@example.com"
        args.github_username = None

        result = cli.cmd_add(args)

        assert result == 0

        # Should use email username as GitHub username
        accounts = cli.config_manager.list_accounts()
        assert accounts[0].github_username == "test"

    def test_cmd_add_empty_name(self, cli, capsys):
        """Test add command with empty name."""
        args = Mock()
        args.name = ""
        args.email = "test@example.com"
        args.github_username = "testuser"

        result = cli.cmd_add(args)

        assert result == 1
        captured = capsys.readouterr()
        assert "Account name cannot be empty" in captured.err

    def test_cmd_add_empty_email(self, cli, capsys):
        """Test add command with empty email."""
        args = Mock()
        args.name = "test"
        args.email = ""
        args.github_username = "testuser"

        result = cli.cmd_add(args)

        assert result == 1
        captured = capsys.readouterr()
        assert "Email cannot be empty" in captured.err

    def test_cmd_add_duplicate_account(self, cli, sample_accounts, capsys):
        """Test add command with duplicate account name."""
        args = Mock()
        args.name = "personal"  # Already exists
        args.email = "different@example.com"
        args.github_username = "different"

        result = cli.cmd_add(args)

        assert result == 1
        captured = capsys.readouterr()
        assert "Account 'personal' already exists" in captured.err

    def test_cmd_add_invalid_email(self, cli, capsys):
        """Test add command with invalid email."""
        args = Mock()
        args.name = "test"
        args.email = "not-an-email"
        args.github_username = "testuser"

        result = cli.cmd_add(args)

        assert result == 1
        captured = capsys.readouterr()
        assert "Invalid email format" in captured.err

    @patch.object(GitUtils, 'is_git_repository')
    def test_cmd_current_not_git_repo(self, mock_is_repo, cli, capsys):
        """Test current command when not in git repository."""
        mock_is_repo.return_value = False

        result = cli.cmd_current(Mock())

        assert result == 1
        captured = capsys.readouterr()
        assert "Not in a git repository" in captured.err

    @patch.object(GitUtils, 'is_git_repository')
    @patch.object(GitUtils, 'get_current_user_info')
    def test_cmd_current_no_config(self, mock_get_user, mock_is_repo, cli, capsys):
        """Test current command with no git configuration."""
        mock_is_repo.return_value = True
        mock_get_user.return_value = (None, None)

        result = cli.cmd_current(Mock())

        assert result == 0
        captured = capsys.readouterr()
        assert "No git user configured" in captured.out

    @patch.object(GitUtils, 'is_git_repository')
    @patch.object(GitUtils, 'get_current_user_info')
    def test_cmd_current_with_config(self, mock_get_user, mock_is_repo, cli, capsys):
        """Test current command with git configuration."""
        mock_is_repo.return_value = True
        mock_get_user.return_value = ("Test User", "test@example.com")

        result = cli.cmd_current(Mock())

        assert result == 0
        captured = capsys.readouterr()
        assert "Current git configuration:" in captured.out
        assert "user.name: Test User" in captured.out
        assert "user.email: test@example.com" in captured.out

    @patch.object(GitUtils, 'is_git_repository')
    @patch.object(GitUtils, 'get_current_user_info')
    def test_cmd_current_with_matching_account(self, mock_get_user, mock_is_repo,
                                             cli, sample_accounts, capsys):
        """Test current command with matching configured account."""
        mock_is_repo.return_value = True
        mock_get_user.return_value = ("personal", "personal@example.com")

        result = cli.cmd_current(Mock())

        assert result == 0
        captured = capsys.readouterr()
        assert "✓ Matches configured account: personal" in captured.out

    @patch.object(GitUtils, 'is_git_repository')
    @patch.object(GitUtils, 'get_current_user_info')
    def test_cmd_current_no_matching_account(self, mock_get_user, mock_is_repo,
                                           cli, sample_accounts, capsys):
        """Test current command with no matching configured account."""
        mock_is_repo.return_value = True
        mock_get_user.return_value = ("Unknown User", "unknown@example.com")

        result = cli.cmd_current(Mock())

        assert result == 0
        captured = capsys.readouterr()
        assert "⚠ No matching configured account found" in captured.out
        assert "ghsw add" in captured.out

    @patch.object(GitUtils, 'get_current_user_info')
    def test_cmd_current_git_error(self, mock_get_user, cli, capsys):
        """Test current command with git error."""
        mock_get_user.side_effect = GitError("Git error occurred")

        result = cli.cmd_current(Mock())

        assert result == 1
        captured = capsys.readouterr()
        assert "Git error: Git error occurred" in captured.err

    def test_create_parser(self, cli):
        """Test argument parser creation."""
        parser = cli.create_parser()

        # Test that parser has expected subcommands
        assert parser.prog == "ghsw"

        # Test parsing valid commands
        args = parser.parse_args(["list"])
        assert args.command == "list"

        args = parser.parse_args(["add", "test", "test@example.com"])
        assert args.command == "add"
        assert args.name == "test"
        assert args.email == "test@example.com"

        args = parser.parse_args(["current"])
        assert args.command == "current"

    def test_run_no_command(self, cli, capsys):
        """Test running CLI with no command shows help."""
        result = cli.run([])

        assert result == 0
        captured = capsys.readouterr()
        assert "usage:" in captured.out

    def test_run_list_command(self, cli):
        """Test running list command through main interface."""
        result = cli.run(["list"])
        assert result == 0

    def test_run_add_command(self, cli):
        """Test running add command through main interface."""
        result = cli.run(["add", "test", "test@example.com"])
        assert result == 0

    def test_run_current_command_not_git_repo(self, cli):
        """Test running current command when not in git repository."""
        with patch.object(GitUtils, 'is_git_repository', return_value=False):
            result = cli.run(["current"])
            assert result == 1

    def test_run_invalid_command(self, cli, capsys):
        """Test running with invalid command."""
        with pytest.raises(SystemExit):
            cli.run(["invalid"])

    def test_version_argument(self, cli, capsys):
        """Test --version argument."""
        with pytest.raises(SystemExit) as excinfo:
            cli.run(["--version"])

        assert excinfo.value.code == 0
        captured = capsys.readouterr()
        assert "ghsw 0.1.0" in captured.out


class TestCLIIntegration:
    """Integration tests for CLI behavior."""

    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary directory for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    def test_full_workflow(self, temp_config_dir):
        """Test complete workflow: add accounts, list them, check current."""
        # Create CLI with temporary config
        config_manager = ConfigManager(config_dir=temp_config_dir)
        cli = GitHubSwitcherCLI(config_manager=config_manager)

        # Add first account
        result = cli.run(["add", "personal", "me@example.com", "myusername"])
        assert result == 0

        # Add second account
        result = cli.run(["add", "work", "me@company.com"])
        assert result == 0

        # List accounts
        result = cli.run(["list"])
        assert result == 0

        # Try to add duplicate (should fail)
        result = cli.run(["add", "personal", "different@example.com"])
        assert result == 1

        # Verify accounts exist in config
        accounts = config_manager.list_accounts()
        assert len(accounts) == 2

        account_names = {account.name for account in accounts}
        assert account_names == {"personal", "work"}

    def test_error_handling(self, temp_config_dir):
        """Test various error conditions."""
        config_manager = ConfigManager(config_dir=temp_config_dir)
        cli = GitHubSwitcherCLI(config_manager=config_manager)

        # Test invalid email
        result = cli.run(["add", "test", "invalid-email"])
        assert result == 1

        # Test empty name
        result = cli.run(["add", "", "test@example.com"])
        assert result == 1

        # Test empty email
        result = cli.run(["add", "test", ""])
        assert result == 1