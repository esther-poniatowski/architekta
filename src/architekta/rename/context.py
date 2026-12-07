"""Rename context: immutable state assembled before pipeline execution."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from architekta.infrastructure import GithubSlug, superproject
from architekta.rename.models import AffectedProject, ProjectIdentity
from architekta.rename.places import Renaming, normalize_distribution, package_name


@dataclass(frozen=True)
class RenameContext:
    """All computed state required by rename pipeline stages.

    Built once before any stage runs.  Frozen so that stages cannot mutate
    shared state.  Because planning and execution are separated, this context
    always reflects the pre-rename state; stages derive execution paths
    (e.g. ``new.path``) from the stored fields.

    The project's identity is captured by two :class:`ProjectIdentity`
    instances — ``old`` (pre-rename) and ``new`` (post-rename) — separating
    the domain concept "what the project is" from the pipeline configuration
    "how to rename it".

    ``superproject`` is the root of the repository that holds the renamed folder as a submodule,
    or ``None``. ``aliases`` are former names whose free-text mentions the rename also lists.
    """

    old: ProjectIdentity
    new: ProjectIdentity
    aliases: tuple[str, ...]
    affected_projects: tuple[AffectedProject, ...]
    superproject: Path | None
    workspace_root: Path
    skip_stages: frozenset[str]
    push: bool

    # ── Backward-compatible aliases ──────────────────────────────────────────
    # These properties preserve the previous flat field access used by
    # existing callers. New code should prefer ``ctx.old.name`` etc.

    @property
    def renaming(self) -> Renaming:
        """Return the old and new values of the named places that the rename edits."""
        return Renaming(
            old_distribution=self.old.distribution,
            new_distribution=self.new.distribution,
            old_remote=self.old.github,
            new_remote=self.new.github,
            old_package=self.old.package,
            new_package=self.new.package,
            old_env=self.old.conda_env,
            new_env=self.new.conda_env,
            old_path=self.old.path,
            new_folder=self.new.name,
        )

    @property
    def old_name(self) -> str:
        """Return the old project name."""
        return self.old.name

    @property
    def new_name(self) -> str:
        """Return the new project name."""
        return self.new.name

    @property
    def old_project_path(self) -> Path:
        """Return the folder of the project before the rename."""
        return self.old.path

    @property
    def new_project_path(self) -> Path:
        """Return the folder of the project after the rename."""
        return self.new.path

    @property
    def old_github(self) -> GithubSlug:
        """Return the GitHub repository before the rename."""
        return self.old.github

    @property
    def new_github(self) -> GithubSlug:
        """Return the GitHub repository after the rename."""
        return self.new.github

    @property
    def old_conda_env(self) -> str | None:
        """Return the conda environment before the rename."""
        return self.old.conda_env

    @property
    def new_conda_env(self) -> str | None:
        """Return the conda environment after the rename."""
        return self.new.conda_env

    @property
    def old_workspace(self) -> str | None:
        """Return the VS Code workspace file name before the rename."""
        return self.old.workspace

    @property
    def new_workspace(self) -> str | None:
        """Return the VS Code workspace file name after the rename."""
        return self.new.workspace


def read_distribution(project_path: Path) -> str | None:
    """Return the ``[project].name`` of the ``pyproject.toml`` of a folder, or ``None``."""
    pyproject = project_path / "pyproject.toml"
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    name = data.get("project", {}).get("name")
    return name if isinstance(name, str) else None


def package_folder(project_path: Path, package: str) -> Path | None:
    """Return the folder of an import package, under ``src/`` or at the root, or ``None``."""
    for candidate in (project_path / "src" / package, project_path / package):
        if (candidate / "__init__.py").is_file():
            return candidate
    return None


def build_rename_context(
    old_name: str,
    new_name: str,
    project_path: Path,
    *,
    affected_paths: tuple[Path, ...] = (),
    aliases: tuple[str, ...] = (),
    github_slug: GithubSlug | None = None,
    conda_env: str | None = None,
    workspace: str | None = None,
    skip_stages: frozenset[str] = frozenset(),
    push: bool = False,
) -> RenameContext:
    """Build a frozen rename context from explicit parameters.

    The renamed project is named by its folder. Its GitHub repository is the one of its ``origin``
    remote, and its distribution is the ``[project].name`` of its ``pyproject.toml``. The
    distribution and the package change only when the distribution name is the old name or one of
    the aliases; otherwise both are kept, and their mentions are listed.

    Parameters
    ----------
    project_path:
        Absolute path to the project directory being renamed.
    affected_paths:
        Paths to other projects whose dependency entries, imports and submodules may name the
        renamed project.
    aliases:
        Former project names whose free-text mentions are also listed.
    github_slug:
        GitHub owner/repo slug read from the remote of the folder. The context builder raises
        when it is ``None``; the caller resolves it via ``parse_github_remote`` at the CLI layer.
    conda_env:
        Current conda environment name, if distinct from the project name.
    workspace:
        VS Code workspace filename (e.g. ``"myproject.code-workspace"``).
    """
    old_project_path = project_path.resolve()
    new_project_path = old_project_path.parent / new_name

    if github_slug is None:
        raise ValueError(
            "Cannot determine GitHub identity. "
            "Pass --github-owner explicitly or ensure the git remote is set."
        )

    old_github = github_slug
    new_github = GithubSlug(owner=github_slug.owner, repo=new_name)

    new_conda_env = conda_env.replace(old_name, new_name) if conda_env else None
    new_workspace = workspace.replace(old_name, new_name) if workspace else None

    distribution = read_distribution(old_project_path)
    old_names = {normalize_distribution(name) for name in (old_name, *aliases)}
    renames_distribution = (
        distribution is not None and normalize_distribution(distribution) in old_names
    )
    old_package = package_name(distribution) if distribution and renames_distribution else None
    if old_package is not None and package_folder(old_project_path, old_package) is None:
        old_package = None

    old_identity = ProjectIdentity(
        name=old_name,
        path=old_project_path,
        github=old_github,
        conda_env=conda_env,
        workspace=workspace,
        distribution=distribution if renames_distribution else None,
        package=old_package,
    )
    new_identity = ProjectIdentity(
        name=new_name,
        path=new_project_path,
        github=new_github,
        conda_env=new_conda_env,
        workspace=new_workspace,
        distribution=new_name if renames_distribution else None,
        package=package_name(new_name) if old_package is not None else None,
    )

    affected_projects = tuple(
        AffectedProject(name=p.name, path=p.resolve()) for p in sorted(affected_paths)
    )

    return RenameContext(
        old=old_identity,
        new=new_identity,
        aliases=tuple(aliases),
        affected_projects=affected_projects,
        superproject=superproject(old_project_path),
        workspace_root=old_project_path.parent,
        skip_stages=skip_stages,
        push=push,
    )
