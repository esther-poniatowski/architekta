"""Shared infrastructure utilities."""

from dataclasses import dataclass
from pathlib import Path
import os
import re
import subprocess


# A Git hook exports variables that bind Git to the repository of the hook, sometimes as paths
# relative to its root. A command run in another repository, such as the checkout of a submodule,
# drops them; otherwise it would read the repository of the hook.
REPOSITORY_VARIABLES = (
    "GIT_DIR",
    "GIT_INDEX_FILE",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
)
"""Variables that bind Git to one repository, which a command in another repository drops."""


def clean_environment() -> dict[str, str]:
    """Return the environment without the variables that bind Git to one repository."""
    return {
        name: value
        for name, value in os.environ.items()
        if name not in REPOSITORY_VARIABLES
    }


class GitError(Exception):
    """Raised when a git operation fails at the infrastructure layer."""


@dataclass(frozen=True)
class CommandResult:
    """Structured subprocess result for infrastructure callers."""

    args: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        """Whether the command exited with status 0."""
        return self.returncode == 0


def run_command(args: list[str], *, cwd: Path | None = None) -> CommandResult:
    """Run a subprocess command and preserve full diagnostics for the caller.

    A failure of the command raises no error: the caller reads the status in the result.
    """
    result = subprocess.run(
        args, capture_output=True, text=True, cwd=str(cwd) if cwd else None, check=False
    )
    return CommandResult(
        args=tuple(args),
        returncode=result.returncode,
        stdout=result.stdout.strip(),
        stderr=result.stderr.strip(),
    )


def list_tracked_files(repo_path: Path) -> list[Path]:
    """Return all files tracked by git in a repository, excluding ignored files.

    Raises
    ------
    GitError
        If the git command fails (e.g., not a git repo, git unavailable, bad path).
        Callers that want to tolerate unavailable repos must catch this explicitly.
    """
    result = run_command(
        ["git", "-C", str(repo_path), "ls-files", "--cached", "--exclude-standard"]
    )
    if not result.ok:
        detail = result.stderr or result.stdout or "git ls-files failed"
        raise GitError(
            f"Cannot list tracked files in {repo_path}: {detail} " f"(exit {result.returncode})"
        )
    return [repo_path / f for f in result.stdout.splitlines() if f.strip()]


def repository_root(path: Path) -> Path | None:
    """Return the nearest folder, from ``path`` upwards, holding a ``.git`` folder or file.

    The path need not exist, so that a planner can locate the repository of a path that a later
    step creates. A submodule holds a ``.git`` file, and is its own repository.
    """
    current = path
    while True:
        if (current / ".git").exists():
            return current
        if current == current.parent:
            return None
        current = current.parent


def superproject(repo_path: Path) -> Path | None:
    """Return the root of the repository holding ``repo_path`` as a submodule, or ``None``."""
    result = run_command(
        ["git", "-C", str(repo_path), "rev-parse", "--show-superproject-working-tree"]
    )
    if not result.ok or not result.stdout:
        return None
    return Path(result.stdout).resolve()


def is_tracked(path: Path) -> bool:
    """Return whether Git tracks a file in its repository."""
    result = run_command(
        ["git", "-C", str(path.parent), "ls-files", "--error-unmatch", "--", path.name]
    )
    return result.ok


def is_text_file(path: Path) -> bool:
    """Return True if the file can be decoded as UTF-8 text."""
    try:
        path.read_bytes().decode("utf-8")
        return True
    except (UnicodeDecodeError, OSError):
        return False


# ── GitHub slug ───────────────────────────────────────────────────────────────


_GITHUB_URL_RE = re.compile(r"github\.com[:/](.+?)/(.+?)(?:\.git)?$")


@dataclass(frozen=True)
class GithubSlug:
    """A validated GitHub owner/repo identifier."""

    owner: str
    repo: str

    def __str__(self) -> str:
        return f"{self.owner}/{self.repo}"

    @classmethod
    def from_url(cls, url: str) -> "GithubSlug | None":
        """Extract owner/repo from a GitHub URL, or return ``None``."""
        match = _GITHUB_URL_RE.search(url)
        if not match:
            return None
        return cls(owner=match.group(1), repo=match.group(2))

    @property
    def ssh_url(self) -> str:
        """Return the SSH clone URL for this repository."""
        return f"git@github.com:{self}.git"


def parse_github_remote(repo_path: Path) -> "GithubSlug | None":
    """Read the origin remote URL and extract the GitHub owner/repo slug.

    Returns ``None`` if the remote cannot be read or is not a GitHub URL.
    """
    result = run_command(
        ["git", "-C", str(repo_path), "remote", "get-url", "origin"],
    )
    if not result.ok:
        return None
    return GithubSlug.from_url(result.stdout.strip())
