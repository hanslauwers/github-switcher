"""
Unit tests for git utilities.
"""

import subprocess
import tempfile
import os
import pytest
from unittest.mock import patch, Mock

from ghsw.git_utils import GitUtils, GitError, _validate_path


class TestPathValidation:
    """Tests for path validation security measures."""

    def test_validate_path_with_valid_path(self):
        """Test that valid paths are accepted."""
        valid_path = "/tmp"
        result = _validate_path(valid_path)
        assert result.startswith("/")  # Should be absolute
        assert os.path.isabs(result)

    def test_validate_path_empty_returns_cwd(self):
        """Test that empty path returns current working directory."""
        result = _validate_path("")
        assert result == os.getcwd()

    def test_validate_path_null_bytes_rejected(self):
        """Test that paths with null bytes are rejected."""
        with pytest.raises(GitError, match="null bytes"):
            _validate_path("/tmp/test\x00/malicious")

    def test_validate_path_with_traversal_normalized(self):
        """Test that path traversal attempts are normalized."""
        # This test verifies the path is normalized, not necessarily rejected
        # Since Path.resolve() handles traversal by normalizing the path
        malicious_path = "/tmp/../tmp/test"
        result = _validate_path(malicious_path)
        # Should be normalized to an absolute path
        assert result == "/tmp/test"

    def test_validate_path_invalid_characters(self):
        """Test handling of various edge cases."""
        # Test very long path
        long_path = "/tmp/" + "a" * 1000
        result = _validate_path(long_path)
        assert os.path.isabs(result)

    def test_is_git_repository_with_malicious_path(self):
        """Test that malicious paths are validated before use."""
        with pytest.raises(GitError, match="null bytes"):
            GitUtils.is_git_repository(path="/tmp/test\x00/malicious")

    def test_get_git_config_with_malicious_path(self):
        """Test that malicious paths are validated in get_git_config."""
        with pytest.raises(GitError, match="null bytes"):
            GitUtils.get_git_config("user.email", path="/tmp/test\x00/malicious")

    def test_get_remote_url_with_malicious_path(self):
        """Test that malicious paths are validated in get_remote_url."""
        with pytest.raises(GitError, match="null bytes"):
            GitUtils.get_remote_url("origin", path="/tmp/test\x00/malicious")

    def test_get_repository_root_with_malicious_path(self):
        """Test that malicious paths are validated in get_repository_root."""
        with pytest.raises(GitError, match="null bytes"):
            GitUtils.get_repository_root(path="/tmp/test\x00/malicious")


class TestGitUtils:
    """Tests for GitUtils class."""

    def test_is_git_repository_with_mock_success(self):
        """Test is_git_repository with successful git command."""
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "true\n"

        with patch('subprocess.run', return_value=mock_result):
            assert GitUtils.is_git_repository() is True

    def test_is_git_repository_with_mock_failure(self):
        """Test is_git_repository with failed git command."""
        mock_result = Mock()
        mock_result.returncode = 1
        mock_result.stdout = ""

        with patch('subprocess.run', return_value=mock_result):
            assert GitUtils.is_git_repository() is False

    def test_is_git_repository_with_exception(self):
        """Test is_git_repository handles exceptions gracefully."""
        with patch('subprocess.run', side_effect=FileNotFoundError("git not found")):
            assert GitUtils.is_git_repository() is False

    def test_is_git_repository_with_timeout(self):
        """Test is_git_repository handles timeout gracefully."""
        with patch('subprocess.run', side_effect=subprocess.TimeoutExpired("git", 2)):
            assert GitUtils.is_git_repository() is False

    def test_get_git_config_success_local(self):
        """Test get_git_config with successful local config retrieval."""
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "test@example.com\n"

        with patch('subprocess.run', return_value=mock_result) as mock_run:
            result = GitUtils.get_git_config("user.email", local=True)

            assert result == "test@example.com"
            mock_run.assert_called_once()
            args = mock_run.call_args[0][0]
            assert args == ["git", "config", "--local", "user.email"]

    def test_get_git_config_success_global(self):
        """Test get_git_config with successful global config retrieval."""
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "test@example.com\n"

        with patch('subprocess.run', return_value=mock_result) as mock_run:
            result = GitUtils.get_git_config("user.email", local=False)

            assert result == "test@example.com"
            mock_run.assert_called_once()
            args = mock_run.call_args[0][0]
            assert args == ["git", "config", "--global", "user.email"]

    def test_get_git_config_not_found(self):
        """Test get_git_config when key is not found."""
        mock_result = Mock()
        mock_result.returncode = 1
        mock_result.stdout = ""

        with patch('subprocess.run', return_value=mock_result):
            result = GitUtils.get_git_config("user.nonexistent")
            assert result is None

    def test_get_git_config_error(self):
        """Test get_git_config with git command error."""
        mock_result = Mock()
        mock_result.returncode = 2
        mock_result.stderr = "fatal: bad config line"

        with patch('subprocess.run', return_value=mock_result):
            with pytest.raises(GitError, match="Git config command failed"):
                GitUtils.get_git_config("user.email")

    def test_get_git_config_timeout(self):
        """Test get_git_config handles timeout."""
        with patch('subprocess.run', side_effect=subprocess.TimeoutExpired("git", 2)):
            with pytest.raises(GitError, match="Git command timed out"):
                GitUtils.get_git_config("user.email")

    def test_get_git_config_file_not_found(self):
        """Test get_git_config when git command not found."""
        with patch('subprocess.run', side_effect=FileNotFoundError("git not found")):
            with pytest.raises(GitError, match="Git command not found"):
                GitUtils.get_git_config("user.email")

    def test_get_current_user_info_success(self):
        """Test get_current_user_info with successful retrieval."""
        # Mock is_git_repository to return True
        with patch.object(GitUtils, 'is_git_repository', return_value=True):
            # Mock get_git_config calls
            with patch.object(GitUtils, 'get_git_config') as mock_get_config:
                mock_get_config.side_effect = ["John Doe", "john@example.com"]

                name, email = GitUtils.get_current_user_info()

                assert name == "John Doe"
                assert email == "john@example.com"
                assert mock_get_config.call_count == 2

    def test_get_current_user_info_not_git_repo(self):
        """Test get_current_user_info when not in git repository."""
        with patch.object(GitUtils, 'is_git_repository', return_value=False):
            with pytest.raises(GitError, match="Not in a git repository"):
                GitUtils.get_current_user_info()

    def test_get_current_user_info_fallback_to_global(self):
        """Test get_current_user_info falls back to global config."""
        with patch.object(GitUtils, 'is_git_repository', return_value=True):
            with patch.object(GitUtils, 'get_git_config') as mock_get_config:
                # Local config fails, global succeeds
                mock_get_config.side_effect = [
                    GitError("Local config failed"),  # First call (local)
                    "Global User",                      # Second call (global name)
                    "global@example.com"               # Third call (global email)
                ]

                name, email = GitUtils.get_current_user_info()

                assert name == "Global User"
                assert email == "global@example.com"

    def test_get_current_user_info_no_config(self):
        """Test get_current_user_info when no config found."""
        with patch.object(GitUtils, 'is_git_repository', return_value=True):
            with patch.object(GitUtils, 'get_git_config', side_effect=GitError("No config")):
                name, email = GitUtils.get_current_user_info()

                assert name is None
                assert email is None

    def test_get_remote_url_success(self):
        """Test get_remote_url with successful retrieval."""
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "git@github.com:user/repo.git\n"

        with patch.object(GitUtils, 'is_git_repository', return_value=True):
            with patch('subprocess.run', return_value=mock_result) as mock_run:
                result = GitUtils.get_remote_url("origin")

                assert result == "git@github.com:user/repo.git"
                mock_run.assert_called_once()
                args = mock_run.call_args[0][0]
                assert args == ["git", "remote", "get-url", "origin"]

    def test_get_remote_url_not_found(self):
        """Test get_remote_url when remote not found."""
        mock_result = Mock()
        mock_result.returncode = 1

        with patch.object(GitUtils, 'is_git_repository', return_value=True):
            with patch('subprocess.run', return_value=mock_result):
                result = GitUtils.get_remote_url("nonexistent")
                assert result is None

    def test_get_remote_url_not_git_repo(self):
        """Test get_remote_url when not in git repository."""
        with patch.object(GitUtils, 'is_git_repository', return_value=False):
            with pytest.raises(GitError, match="Not in a git repository"):
                GitUtils.get_remote_url()

    def test_get_repository_root_success(self):
        """Test get_repository_root with successful retrieval."""
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "/home/user/repo\n"

        with patch('subprocess.run', return_value=mock_result):
            result = GitUtils.get_repository_root()
            assert result == "/home/user/repo"

    def test_get_repository_root_failure(self):
        """Test get_repository_root when not in git repository."""
        mock_result = Mock()
        mock_result.returncode = 1

        with patch('subprocess.run', return_value=mock_result):
            result = GitUtils.get_repository_root()
            assert result is None

    def test_get_repository_root_exception(self):
        """Test get_repository_root handles exceptions."""
        with patch('subprocess.run', side_effect=FileNotFoundError("git not found")):
            result = GitUtils.get_repository_root()
            assert result is None

    def test_path_changes_and_restoration(self):
        """Test that path changes are properly restored."""
        original_cwd = os.getcwd()

        with patch('subprocess.run') as mock_run:
            with patch('os.chdir') as mock_chdir:
                mock_run.return_value.returncode = 0
                mock_run.return_value.stdout = "test\n"

                GitUtils.get_git_config("user.email", path="/tmp")

                # Should change to the specified path and then back
                calls = mock_chdir.call_args_list
                assert len(calls) == 2
                assert calls[0][0][0] == "/tmp"
                assert calls[1][0][0] == original_cwd