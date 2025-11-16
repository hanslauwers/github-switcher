"""
Command Line Interface for GitHub Switcher.

This module provides the main CLI entry point and command handlers.
"""

import argparse
import sys
from typing import Optional, List

from .config import ConfigManager, GitHubAccount
from .git_utils import GitUtils, GitError


class CLIError(Exception):
    """Exception raised for CLI-related errors."""
    pass


class GitHubSwitcherCLI:
    """Main CLI class for GitHub Switcher."""

    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """Initialize the CLI.

        Args:
            config_manager: Configuration manager instance
        """
        self.config_manager = config_manager or ConfigManager()

    def format_account_table(self, accounts: List[GitHubAccount],
                           current_name: Optional[str] = None,
                           current_email: Optional[str] = None) -> str:
        """Format accounts as a table.

        Args:
            accounts: List of accounts to format
            current_name: Current git user.name (if any)
            current_email: Current git user.email (if any)

        Returns:
            Formatted table string
        """
        if not accounts:
            return "No GitHub accounts configured."

        # Calculate column widths
        name_width = max(len("NAME"), max(len(account.name) for account in accounts))
        email_width = max(len("EMAIL"), max(len(account.email) for account in accounts))
        username_width = max(len("GITHUB USERNAME"),
                           max(len(account.github_username) for account in accounts))

        # Header
        header = f"{'NAME':<{name_width}} │ {'EMAIL':<{email_width}} │ {'GITHUB USERNAME':<{username_width}} │ CURRENT"
        separator = "─" * len(header)

        lines = [header, separator]

        # Account rows
        for account in accounts:
            is_current = (current_name == account.name or
                         current_email == account.email)
            current_marker = "✓" if is_current else ""

            row = (f"{account.name:<{name_width}} │ "
                   f"{account.email:<{email_width}} │ "
                   f"{account.github_username:<{username_width}} │ "
                   f"{current_marker}")
            lines.append(row)

        return "\n".join(lines)

    def cmd_list(self, args) -> int:
        """Handle 'list' command.

        Args:
            args: Parsed command arguments

        Returns:
            Exit code (0 for success)
        """
        try:
            accounts = self.config_manager.list_accounts()

            # Try to get current git user info
            current_name = None
            current_email = None

            try:
                if GitUtils.is_git_repository():
                    current_name, current_email = GitUtils.get_current_user_info()
            except GitError:
                # Ignore errors when not in a git repository
                pass

            table = self.format_account_table(accounts, current_name, current_email)
            print(table)

            return 0

        except Exception as e:
            print(f"Error listing accounts: {e}", file=sys.stderr)
            return 1

    def cmd_add(self, args) -> int:
        """Handle 'add' command.

        Args:
            args: Parsed command arguments

        Returns:
            Exit code (0 for success)
        """
        try:
            # Validate input
            if not args.name or not args.name.strip():
                print("Error: Account name cannot be empty", file=sys.stderr)
                return 1

            if not args.email or not args.email.strip():
                print("Error: Email cannot be empty", file=sys.stderr)
                return 1

            # Use email username as GitHub username if not provided
            github_username = args.github_username
            if not github_username:
                github_username = args.email.split('@')[0]

            # Create account
            account = GitHubAccount(
                name=args.name.strip(),
                email=args.email.strip(),
                github_username=github_username.strip()
            )

            # Add to configuration
            self.config_manager.add_account(account)

            print(f"✓ Added GitHub account '{account.name}'")
            print(f"  Name: {account.name}")
            print(f"  Email: {account.email}")
            print(f"  GitHub Username: {account.github_username}")

            return 0

        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"Error adding account: {e}", file=sys.stderr)
            return 1

    def cmd_current(self, args) -> int:
        """Handle 'current' command.

        Args:
            args: Parsed command arguments

        Returns:
            Exit code (0 for success)
        """
        try:
            if not GitUtils.is_git_repository():
                print("Not in a git repository", file=sys.stderr)
                return 1

            current_name, current_email = GitUtils.get_current_user_info()

            if not current_name and not current_email:
                print("No git user configured for this repository")
                return 0

            print("Current git configuration:")
            if current_name:
                print(f"  user.name: {current_name}")
            if current_email:
                print(f"  user.email: {current_email}")

            # Try to match with configured accounts
            accounts = self.config_manager.list_accounts()
            matching_account = None

            for account in accounts:
                if current_email == account.email:
                    matching_account = account
                    break
                elif current_name == account.name:
                    matching_account = account
                    break

            if matching_account:
                print(f"\n✓ Matches configured account: {matching_account.name}")
            else:
                print("\n⚠ No matching configured account found")
                print("Run 'ghsw add' to add this configuration as a new account")

            return 0

        except GitError as e:
            print(f"Git error: {e}", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1

    def create_parser(self) -> argparse.ArgumentParser:
        """Create and configure the argument parser.

        Returns:
            Configured ArgumentParser
        """
        parser = argparse.ArgumentParser(
            prog="ghsw",
            description="GitHub Switcher - Manage multiple GitHub accounts",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""Examples:
  ghsw list                              List all configured accounts
  ghsw add personal me@example.com       Add a new account
  ghsw add work me@company.com workuser  Add account with custom GitHub username
  ghsw current                           Show current git configuration
"""
        )

        parser.add_argument(
            "--version",
            action="version",
            version="%(prog)s 0.1.0"
        )

        # Subcommands
        subparsers = parser.add_subparsers(
            dest="command",
            title="commands",
            description="Available commands"
        )

        # List command
        parser_list = subparsers.add_parser(
            "list",
            help="List all configured GitHub accounts",
            description="Display a table of all configured GitHub accounts"
        )
        parser_list.set_defaults(func=self.cmd_list)

        # Add command
        parser_add = subparsers.add_parser(
            "add",
            help="Add a new GitHub account",
            description="Add a new GitHub account to the configuration"
        )
        parser_add.add_argument(
            "name",
            help="Account name (e.g., 'personal', 'work')"
        )
        parser_add.add_argument(
            "email",
            help="Email address for this account"
        )
        parser_add.add_argument(
            "github_username",
            nargs="?",
            help="GitHub username (defaults to email username)"
        )
        parser_add.set_defaults(func=self.cmd_add)

        # Current command
        parser_current = subparsers.add_parser(
            "current",
            help="Show current git configuration",
            description="Display the current git user configuration and match with accounts"
        )
        parser_current.set_defaults(func=self.cmd_current)

        return parser

    def run(self, args: Optional[List[str]] = None) -> int:
        """Run the CLI with given arguments.

        Args:
            args: Command line arguments (defaults to sys.argv)

        Returns:
            Exit code (0 for success, non-zero for error)
        """
        parser = self.create_parser()
        parsed_args = parser.parse_args(args)

        # If no command specified, show help
        if not parsed_args.command:
            parser.print_help()
            return 0

        # Run the appropriate command handler
        try:
            return parsed_args.func(parsed_args)
        except Exception as e:
            print(f"Unexpected error: {e}", file=sys.stderr)
            return 1


def main() -> int:
    """Main entry point for the CLI."""
    cli = GitHubSwitcherCLI()
    return cli.run()


if __name__ == "__main__":
    sys.exit(main())