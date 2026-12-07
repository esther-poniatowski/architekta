"""Domain models for the rename pipeline: value objects, reports, and type aliases."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Union

from architekta.infrastructure import CommandResult, GithubSlug, run_command


# ── Stage name constants ──────────────────────────────────────────────────────

STAGE_VALIDATE = "validate"
STAGE_FILESYSTEM = "filesystem"
STAGE_GIT_REMOTE = "git-remote"
STAGE_WORKSPACES = "workspaces"
STAGE_CONDA = "conda"
STAGE_PACKAGE = "package"
STAGE_DEPENDENTS = "dependents"
STAGE_SUBMODULES = "submodules"
STAGE_MENTIONS = "mentions"
STAGE_COMMIT = "commit"


# ── Surfaces ──────────────────────────────────────────────────────────────────


class Surface(str, Enum):
    """A named place of a project name that the rename edits.

    Each stage edits one or more surfaces. The pointers and the identifiers that records and
    configurations hold are no surface of the rename: the tool owning their format rewrites them by
    its own command, and the rename lists their occurrences among the free-text mentions.
    """

    FILESYSTEM = "filesystem"
    GITHUB = "github"
    VSCODE_WORKSPACE = "vscode"
    CONDA = "conda"
    PACKAGE = "package"
    DEPENDENCIES = "dependencies"
    SUBMODULES = "submodules"
    GIT = "git"


# ── Project identity ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ProjectIdentity:
    """The identifying attributes of a project across all surfaces.

    The renamed project is named by its folder: its remote and its distribution are read from the
    folder, never from a value that a record or a configuration holds. The identity exists in two
    instances within a ``RenameContext``: one for the state before the rename (``old``) and one for
    the state after it (``new``).

    ``distribution`` is the ``[project].name`` of ``pyproject.toml``, and ``package`` the folder of
    the import package; each is ``None`` when the project declares none, or when the rename leaves
    it unchanged.
    """

    name: str
    path: Path
    github: GithubSlug
    conda_env: str | None = None
    workspace: str | None = None
    distribution: str | None = None
    package: str | None = None


# ── Immutable change records ──────────────────────────────────────────────────


@dataclass(frozen=True)
class FileEdit:
    """A single changed line of a named place, at the path of the file before the rename."""

    path: Path
    line_number: int
    old_line: str
    new_line: str


@dataclass(frozen=True)
class Mention:
    """A line holding a free-text mention of the old name, which the rename leaves unchanged."""

    path: Path
    line_number: int
    line: str


@dataclass(frozen=True)
class CommitPath:
    """A path that a stage changes, to be committed in its repository.

    ``repository`` is the root of the repository before the rename, and ``path`` the pathspec
    relative to that root after the rename. A move contributes both its former and its new path.
    """

    repository: Path
    path: str


@dataclass(frozen=True)
class PathRename:
    """A filesystem path rename (directory or file)."""

    old: Path
    new: Path

    def execute(self) -> None:
        """Apply the rename to the filesystem."""
        self.old.rename(self.new)


@dataclass(frozen=True)
class ShellCommand:
    """A subprocess command run (or planned) by a pipeline stage.

    When ``checked`` is True the executor raises on non-zero exit; when False
    the command is run best-effort (e.g. ``git commit`` which exits non-zero
    when there is nothing to commit).
    """

    description: str
    args: tuple[str, ...]
    cwd: Path | None = None
    checked: bool = True

    def execute(self) -> CommandResult:
        """Run the command and return the result.

        Raises
        ------
        RuntimeError
            If the command is ``checked`` and exits with a non-zero code.
        """
        result = run_command(list(self.args), cwd=self.cwd)
        if self.checked and not result.ok:
            detail = result.stderr or result.stdout or "command failed"
            raise RuntimeError(
                f"Stage command failed: {self.description}\n"
                f"  args: {self.args}\n"
                f"  exit: {result.returncode}\n"
                f"  detail: {detail}"
            )
        return result


@dataclass(frozen=True)
class PendingWrite:
    """Full file content to write during the execution phase."""

    path: Path
    content: str

    def execute(self) -> None:
        """Write the content to the target path."""
        self.path.write_text(self.content, encoding="utf-8")


# ExecutionStep is the union of all actions the executor can apply.
ExecutionStep = Union[PendingWrite, PathRename, ShellCommand]


# ── Outcome and result types ──────────────────────────────────────────────────


@dataclass(frozen=True)
class CommandOutcome:
    """Structured outcome of a shell command execution."""

    args: tuple[str, ...]
    returncode: int
    ok: bool
    error: str


@dataclass(frozen=True)
class FileProcessingResult:
    """Result of reading a file, editing its named places, and preparing a write."""

    edits: list[FileEdit]
    pending_write: PendingWrite | None
    error: str | None


# ── Stage and pipeline reports ────────────────────────────────────────────────


@dataclass(frozen=True)
class StageReport:
    """Output of one pipeline stage (actual or planned in dry-run mode)."""

    stage_id: int
    name: str
    path_renames: tuple[PathRename, ...] = ()
    file_edits: tuple[FileEdit, ...] = ()
    commands: tuple[ShellCommand, ...] = ()
    skipped: bool = False
    skip_reason: str = ""
    error: str | None = None
    description: str = ""
    warnings: list[str] = field(default_factory=list)
    mentions: tuple[Mention, ...] = ()
    commit_paths: tuple[CommitPath, ...] = ()

    @property
    def succeeded(self) -> bool:
        """Return whether the stage reports no error."""
        return self.error is None


@dataclass(frozen=True)
class StagePlan:
    """Planner output: a public StageReport plus an ordered execution sequence.

    ``report`` is the display model (used for dry-run output and logging).
    ``steps`` is the ordered list of I/O actions to apply during execution.
    The two are kept separate so that planning is always side-effect-free and
    execution is driven entirely from the ``steps`` sequence without re-reading
    any files.
    """

    report: StageReport
    steps: tuple[ExecutionStep, ...]


@dataclass(frozen=True)
class PipelineReport:
    """Aggregate result of a complete rename pipeline run."""

    old_name: str
    new_name: str
    dry_run: bool
    stages: tuple[StageReport, ...]

    @property
    def succeeded(self) -> bool:
        """Return whether every stage reports no error."""
        return all(s.succeeded for s in self.stages)

    def find_stage(self, name: str) -> StageReport | None:
        """Return the StageReport for the given stage name, or None."""
        for stage in self.stages:
            if stage.name == name:
                return stage
        return None


# ── Cross-project references ──────────────────────────────────────────────────


@dataclass(frozen=True)
class AffectedProject:
    """A project whose dependency entries, imports or submodules may name the renamed project."""

    name: str
    path: Path
