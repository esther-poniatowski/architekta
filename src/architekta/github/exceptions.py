"""Exception hierarchy for GitHub operations."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from architekta.infrastructure import CommandResult


class GitHubError(Exception):
    """Base of the errors that stop the synchronization of one target of a project.

    Parameters
    ----------
    message : str
        Description of the failure.
    diagnostics : CommandResult, optional
        Result of the command that failed, when the error comes from a command.
    """

    def __init__(self, message: str, *, diagnostics: "CommandResult | None" = None):
        super().__init__(message)
        self.diagnostics = diagnostics


class RemoteNotFound(GitHubError):
    """Raised when the remote `origin` of a project is absent or is not a GitHub URL."""


class DescriptionNotFound(GitHubError):
    """Raised when a README or a `pyproject.toml` holds no description."""


class GhCliError(GitHubError):
    """Raised when a command of the GitHub command line `gh` fails."""


class MetadataParseError(GitHubError):
    """Raised when a `pyproject.toml` cannot be read, parsed or written."""
