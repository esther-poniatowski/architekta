"""Rename pipeline stage planners and the stage executor.

Each ``plan_*`` function is a pure planner: it accepts a ``RenameContext`` and
the accumulated ``PipelineReport`` from prior stages, inspects and reads the
filesystem, and returns a ``StagePlan`` describing what would be done.  No
write I/O is performed inside any planner.

``execute_stage_plan`` is the single execution entry point: it applies the
ordered steps from a ``StagePlan`` to the filesystem and runs any shell
commands.

Each stage edits named places only: the folder, the GitHub remote, the VS Code workspaces, the
conda environment, the distribution name, the package folder, the imports, the dependency entries
of the affected projects and the submodule URLs. No stage edits a pointer or an identifier held by
a record or a configuration: the tool owning that format rewrites them by its own command, and the
stage ``mentions`` lists every occurrence of the old name that no stage edits.

There are 10 stages in total. Ordering constraints (load-bearing):

- Filesystem (stage 2) before all others; every later step runs in the renamed folder.
- Submodules (stage 8) after the filesystem: a moved submodule changes ``.gitmodules`` first.
- Mentions (stage 9) after every editing stage, so that it skips the edited lines.
- Commit (stage 10) last; all mutations must be complete.
"""

from collections.abc import Callable, Iterable
from dataclasses import replace
from functools import partial
from pathlib import Path

from architekta.infrastructure import (
    GitError,
    is_text_file,
    is_tracked,
    list_tracked_files,
    repository_root,
    run_command,
    superproject,
)
from architekta.rename.context import RenameContext, package_folder
from architekta.rename.models import (
    CommandOutcome,
    CommitPath,
    ExecutionStep,
    FileEdit,
    FileProcessingResult,
    Mention,
    PathRename,
    PendingWrite,
    PipelineReport,
    ShellCommand,
    StagePlan,
    StageReport,
    STAGE_COMMIT,
    STAGE_CONDA,
    STAGE_DEPENDENTS,
    STAGE_FILESYSTEM,
    STAGE_GIT_REMOTE,
    STAGE_MENTIONS,
    STAGE_PACKAGE,
    STAGE_SUBMODULES,
    STAGE_VALIDATE,
    STAGE_WORKSPACES,
)
from architekta.rename.places import (
    PlaceEditError,
    Renaming,
    edit_environment,
    edit_imports,
    edit_pyproject,
    edit_workspace_paths,
    find_mentions,
    mention_pattern,
    rewrite_github_url,
    submodule_urls,
)

#: File names of the conda environment files whose dependency entries the rename edits.
ENVIRONMENT_FILES = ("environment.yml", "environment.yaml")
#: Suffixes of the Python sources whose import statements the rename edits.
PYTHON_SUFFIXES = (".py", ".pyi")


# ── Stage 1: Validate ─────────────────────────────────────────────────────────


# Each planner has the signature of `StageDescriptor.fn`, which hands it the reports of the earlier
# stages. A planner that needs none of them suppresses `unused-argument` on that parameter.


def plan_validate(
    ctx: RenameContext,
    accumulated: PipelineReport,  # pylint: disable=unused-argument  # see `StageDescriptor.fn`
) -> StagePlan:
    """Check the preconditions of the paths before any stage is planned.

    Returns a StagePlan with an error if any precondition fails.
    The pipeline aborts planning of further stages when an error is present.
    Validate never produces execution steps. The pipeline checks the paths that the stages
    change for uncommitted changes once every stage is planned (:func:`find_dirty_targets`).
    """
    errors: list[str] = []

    if not ctx.old_project_path.is_dir():
        errors.append(f"Source directory not found: {ctx.old_project_path}")
    if ctx.new_project_path.exists():
        errors.append(f"Target path already exists: {ctx.new_project_path}")

    for ap in ctx.affected_projects:
        if not ap.path.is_dir():
            errors.append(f"Affected project {ap.name!r} not found: {ap.path}")
        elif ap.path == ctx.old_project_path:
            errors.append(f"Affected project {ap.name!r} is the renamed project: {ap.path}")

    report = StageReport(
        stage_id=1,
        name=STAGE_VALIDATE,
        error="\n".join(errors) if errors else None,
    )
    return StagePlan(report=report, steps=())


def find_dirty_targets(reports: Iterable[StageReport]) -> list[str]:
    """Return the uncommitted changes of the paths that the stages change and commit.

    A stage commits its paths by name, so an uncommitted change elsewhere in a repository, such
    as an edit by another command, stays out of the commit and is not reported. An untracked file
    and a submodule holding uncommitted changes are not reported either, since a commit by path
    records neither.
    """
    by_repo: dict[Path, set[str]] = {}
    for report in reports:
        for commit_path in report.commit_paths:
            by_repo.setdefault(commit_path.repository, set()).add(commit_path.path)
    dirty: list[str] = []
    for repo, paths in sorted(by_repo.items()):
        if not repo.is_dir():
            continue
        result = run_command(
            [
                "git",
                "-C",
                str(repo),
                "status",
                "--porcelain",
                "--ignore-submodules=dirty",
                "--",
                *sorted(paths),
            ]
        )
        if not result.ok:
            detail = result.stderr or "git status failed"
            dirty.append(f"{repo}: {detail}")
            continue
        dirty.extend(
            f"{repo}: {line}" for line in result.stdout.splitlines() if not line.startswith("??")
        )
    return dirty


# ── Stage 2: Filesystem ───────────────────────────────────────────────────────


def plan_filesystem(
    ctx: RenameContext,
    accumulated: PipelineReport,  # pylint: disable=unused-argument  # see `StageDescriptor.fn`
) -> StagePlan:
    """Plan renaming the local project directory.

    A folder checked out as a submodule is moved by ``git mv`` in its superproject, which also
    updates the ``path`` of ``.gitmodules`` and the working tree recorded by Git.
    """
    if ctx.superproject is None:
        rename = PathRename(old=ctx.old_project_path, new=ctx.new_project_path)
        report = StageReport(stage_id=2, name=STAGE_FILESYSTEM, path_renames=(rename,))
        return StagePlan(report=report, steps=(rename,))

    host = ctx.superproject
    rel_old = ctx.old_project_path.relative_to(host).as_posix()
    rel_new = ctx.new_project_path.relative_to(host).as_posix()
    move = ShellCommand(
        description=f"Move the submodule folder in {host.name}",
        args=("git", "mv", rel_old, rel_new),
        cwd=host,
    )
    gitmodules = host / ".gitmodules"
    file_edits: list[FileEdit] = []
    if gitmodules.is_file():
        # Reported for display and for the stage mentions; ``git mv`` applies the edit.
        for number, line in enumerate(gitmodules.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip().replace(" ", "") == f"path={rel_old}":
                file_edits.append(
                    FileEdit(gitmodules, number, line, line.replace(rel_old, rel_new))
                )
    report = StageReport(
        stage_id=2,
        name=STAGE_FILESYSTEM,
        commands=(move,),
        file_edits=tuple(file_edits),
        commit_paths=(
            CommitPath(host, ".gitmodules"),
            CommitPath(host, rel_old),
            CommitPath(host, rel_new),
        ),
    )
    return StagePlan(report=report, steps=(move,))


# ── Stage 3: Git remote ───────────────────────────────────────────────────────


def plan_git_remote(
    ctx: RenameContext,
    accumulated: PipelineReport,  # pylint: disable=unused-argument  # see `StageDescriptor.fn`
) -> StagePlan:
    """Plan renaming the GitHub repository and updating the local remote URL.

    The GitHub repository is the one of the ``origin`` remote of the folder. When it already
    bears the new name, the stage is skipped.
    """
    if ctx.old_github.repo.lower() == ctx.new_github.repo.lower():
        report = StageReport(
            stage_id=3,
            name=STAGE_GIT_REMOTE,
            skipped=True,
            skip_reason=f"the remote already names {ctx.new_github}",
        )
        return StagePlan(report=report, steps=())
    patch_cmd = ShellCommand(
        description="Rename GitHub repository",
        args=(
            "gh",
            "api",
            "-X",
            "PATCH",
            f"repos/{ctx.old_github}",
            "-f",
            f"name={ctx.new_name}",
        ),
    )
    new_url = ctx.new_github.ssh_url
    # cwd is new_project_path: this command runs after stage_filesystem renames
    # the directory, so the repo is at new_project_path at execution time.
    set_url_cmd = ShellCommand(
        description="Update local remote URL",
        args=("git", "remote", "set-url", "origin", new_url),
        cwd=ctx.new_project_path,
    )
    report = StageReport(
        stage_id=3,
        name=STAGE_GIT_REMOTE,
        commands=(patch_cmd, set_url_cmd),
    )
    return StagePlan(report=report, steps=(patch_cmd, set_url_cmd))


# ── Stage 4: Workspaces ───────────────────────────────────────────────────────


def plan_workspaces(
    ctx: RenameContext,
    accumulated: PipelineReport,  # pylint: disable=unused-argument  # see `StageDescriptor.fn`
) -> StagePlan:
    """Plan renaming the VS Code workspace file and the folder paths of every workspace file.

    The folder entries whose ``path`` names the renamed folder are rewritten in every
    ``.code-workspace`` file under the workspace root. Any other mention of the old name in a
    workspace file is left to the stage ``mentions``.
    """
    renamed: dict[Path, Path] = {}
    moves: list[ExecutionStep] = []
    writes: list[ExecutionStep] = []
    path_renames: list[PathRename] = []
    commands: list[ShellCommand] = []
    file_edits: list[FileEdit] = []
    commit_paths: list[CommitPath] = []
    warnings: list[str] = []

    if ctx.old_workspace and ctx.new_workspace:
        candidates = [
            ctx.workspace_root / ctx.old_workspace,
            ctx.old_project_path / ctx.old_workspace,
        ]
        for ws_path in candidates:
            if not ws_path.is_file() or ws_path in renamed:
                continue
            exec_old = _exec_path(ctx, ws_path)
            exec_new = exec_old.with_name(ctx.new_workspace)
            renamed[ws_path] = exec_new
            repo = repository_root(ws_path)
            if repo is not None and is_tracked(ws_path):
                exec_repo = _exec_path(ctx, repo)
                rel_old = exec_old.relative_to(exec_repo).as_posix()
                rel_new = exec_new.relative_to(exec_repo).as_posix()
                move = ShellCommand(
                    description=f"Rename {ws_path.name}",
                    args=("git", "mv", rel_old, rel_new),
                    cwd=exec_repo,
                )
                commands.append(move)
                moves.append(move)
                commit_paths.extend([CommitPath(repo, rel_old), CommitPath(repo, rel_new)])
            else:
                rename = PathRename(old=exec_old, new=exec_new)
                path_renames.append(rename)
                moves.append(rename)

    for ws_file in sorted(ctx.workspace_root.rglob("*.code-workspace")):
        if not ws_file.is_file():
            continue
        write_path = renamed.get(ws_file, _exec_path(ctx, ws_file))
        fpr = _process_file(
            ws_file,
            write_path,
            partial(
                edit_workspace_paths,
                base=ws_file.parent,
                old_path=ctx.old_project_path,
                new_folder=ctx.new_name,
            ),
        )
        if fpr.error:
            warnings.append(fpr.error)
        elif fpr.pending_write is not None:
            file_edits.extend(fpr.edits)
            writes.append(fpr.pending_write)
            repo = repository_root(ws_file)
            if repo is not None and (ws_file in renamed or is_tracked(ws_file)):
                commit_paths.append(_commit_path(ctx, repo, write_path))

    report = StageReport(
        stage_id=4,
        name=STAGE_WORKSPACES,
        path_renames=tuple(path_renames),
        commands=tuple(commands),
        file_edits=tuple(file_edits),
        warnings=warnings,
        commit_paths=tuple(commit_paths),
    )
    return StagePlan(report=report, steps=tuple(moves + writes))


# ── Stage 5: Conda environment ────────────────────────────────────────────────


def plan_conda(
    ctx: RenameContext,
    accumulated: PipelineReport,  # pylint: disable=unused-argument  # see `StageDescriptor.fn`
) -> StagePlan:
    """Plan renaming the conda environment and the ``name`` of its environment file."""
    if not ctx.old_conda_env or not ctx.new_conda_env:
        report = StageReport(
            stage_id=5,
            name=STAGE_CONDA,
            skipped=True,
            skip_reason="no conda_env declared for this project",
        )
        return StagePlan(report=report, steps=())

    steps: list[ExecutionStep] = []
    file_edits: list[FileEdit] = []
    commit_paths: list[CommitPath] = []
    warnings: list[str] = []
    old_env, new_env = ctx.old_conda_env, ctx.new_conda_env
    for name in ENVIRONMENT_FILES:
        env_file = ctx.old_project_path / name
        if not env_file.is_file():
            continue
        write_path = _exec_path(ctx, env_file)
        fpr = _process_file(
            env_file,
            write_path,
            partial(
                edit_environment,
                base=env_file.parent,
                renaming=Renaming(old_env=old_env, new_env=new_env),
            ),
        )
        if fpr.error:
            warnings.append(fpr.error)
        elif fpr.pending_write is not None:
            file_edits.extend(fpr.edits)
            steps.append(fpr.pending_write)
            commit_paths.append(_commit_path(ctx, ctx.old_project_path, write_path))

    rename_cmd = ShellCommand(
        description="Rename conda environment",
        args=("conda", "rename", "-n", old_env, new_env, "--yes"),
    )
    steps.append(rename_cmd)
    report = StageReport(
        stage_id=5,
        name=STAGE_CONDA,
        commands=(rename_cmd,),
        file_edits=tuple(file_edits),
        warnings=warnings,
        commit_paths=tuple(commit_paths),
    )
    return StagePlan(report=report, steps=tuple(steps))


# ── Stage 6: Package ──────────────────────────────────────────────────────────


def plan_package(
    ctx: RenameContext,
    accumulated: PipelineReport,  # pylint: disable=unused-argument  # see `StageDescriptor.fn`
) -> StagePlan:
    """Plan renaming the distribution, the package folder and the imports of the project.

    The places are the ``[project].name`` and the entry points of ``pyproject.toml``, the folder
    of the import package, and the absolute import statements of the tracked Python sources. The
    stage is skipped when the distribution name of the project is not the old name.
    """
    old, new = ctx.old, ctx.new
    if old.distribution is None or new.distribution is None:
        report = StageReport(
            stage_id=6,
            name=STAGE_PACKAGE,
            skipped=True,
            skip_reason="no distribution of the project bears the old name",
        )
        return StagePlan(report=report, steps=())

    moves: list[ExecutionStep] = []
    writes: list[ExecutionStep] = []
    commands: list[ShellCommand] = []
    file_edits: list[FileEdit] = []
    commit_paths: list[CommitPath] = []
    warnings: list[str] = []
    root = ctx.old_project_path

    pyproject = root / "pyproject.toml"
    fpr = _process_file(
        pyproject,
        _exec_path(ctx, pyproject),
        partial(edit_pyproject, renaming=ctx.renaming, rename_distribution=True),
    )
    if fpr.error:
        warnings.append(fpr.error)
    elif fpr.pending_write is not None:
        file_edits.extend(fpr.edits)
        writes.append(fpr.pending_write)
        commit_paths.append(_commit_path(ctx, root, fpr.pending_write.path))

    if old.package is not None and new.package is not None:
        folder = package_folder(root, old.package)
        if folder is not None:
            rel_old = folder.relative_to(root).as_posix()
            rel_new = folder.with_name(new.package).relative_to(root).as_posix()
            move = ShellCommand(
                description="Rename the package folder",
                args=("git", "mv", rel_old, rel_new),
                cwd=ctx.new_project_path,
            )
            commands.append(move)
            moves.append(move)
            commit_paths.extend([CommitPath(root, rel_old), CommitPath(root, rel_new)])
        edits, steps, paths, errors = _plan_imports(ctx, root)
        file_edits.extend(edits)
        writes.extend(steps)
        commit_paths.extend(paths)
        warnings.extend(errors)

    report = StageReport(
        stage_id=6,
        name=STAGE_PACKAGE,
        commands=tuple(commands),
        file_edits=tuple(file_edits),
        warnings=warnings,
        commit_paths=tuple(commit_paths),
    )
    return StagePlan(report=report, steps=tuple(moves + writes))


# ── Stage 7: Dependents ───────────────────────────────────────────────────────


def plan_dependents(
    ctx: RenameContext,
    accumulated: PipelineReport,  # pylint: disable=unused-argument  # see `StageDescriptor.fn`
) -> StagePlan:
    """Plan rewriting the dependency entries and the imports of the affected projects.

    A dependency entry names the renamed project by its distribution name, by the URL of its
    GitHub remote, or by a local path through its folder. The entries of every tracked
    ``pyproject.toml`` and conda environment file are rewritten, and the import statements of the
    tracked Python sources when the package is renamed.
    """
    if not ctx.affected_projects:
        report = StageReport(
            stage_id=7,
            name=STAGE_DEPENDENTS,
            skipped=True,
            skip_reason="no affected project given",
        )
        return StagePlan(report=report, steps=())

    old, new = ctx.old, ctx.new
    # The environment name of an affected project is its own, never the renamed one.
    renaming = replace(ctx.renaming, old_env=None, new_env=None)
    steps: list[ExecutionStep] = []
    file_edits: list[FileEdit] = []
    commit_paths: list[CommitPath] = []
    errors: list[str] = []
    warnings: list[str] = []

    for ap in ctx.affected_projects:
        try:
            tracked = list_tracked_files(ap.path)
        except GitError as exc:
            errors.append(str(exc))
            continue
        for file_path in tracked:
            if not file_path.is_file():
                continue
            if file_path.name == "pyproject.toml":
                fpr = _process_file(
                    file_path,
                    _exec_path(ctx, file_path),
                    partial(edit_pyproject, renaming=renaming),
                )
            elif file_path.name in ENVIRONMENT_FILES:
                fpr = _process_file(
                    file_path,
                    _exec_path(ctx, file_path),
                    partial(edit_environment, base=file_path.parent, renaming=renaming),
                )
            else:
                continue
            if fpr.error:
                warnings.append(fpr.error)
            elif fpr.pending_write is not None:
                file_edits.extend(fpr.edits)
                steps.append(fpr.pending_write)
                commit_paths.append(_commit_path(ctx, ap.path, fpr.pending_write.path))
        if old.package is not None and new.package is not None:
            edits, writes, paths, failures = _plan_imports(ctx, ap.path)
            file_edits.extend(edits)
            steps.extend(writes)
            commit_paths.extend(paths)
            warnings.extend(failures)

    report = StageReport(
        stage_id=7,
        name=STAGE_DEPENDENTS,
        file_edits=tuple(file_edits),
        error="\n".join(errors) if errors else None,
        warnings=warnings,
        commit_paths=tuple(commit_paths),
    )
    return StagePlan(report=report, steps=tuple(steps))


# ── Stage 8: Submodules ───────────────────────────────────────────────────────


def plan_submodules(
    ctx: RenameContext,
    accumulated: PipelineReport,  # pylint: disable=unused-argument  # see `StageDescriptor.fn`
) -> StagePlan:
    """Plan rewriting the submodule URLs that name the GitHub remote of the project.

    The hosts are the affected projects and the superproject of the renamed folder. Each URL is
    set by ``git config``, which edits the current ``.gitmodules``, so that the ``path`` already
    changed by the stage ``filesystem`` is kept; ``git submodule sync`` then copies the URLs.
    """
    hosts: list[Path] = [ap.path for ap in ctx.affected_projects]
    if ctx.superproject is not None and ctx.superproject not in hosts:
        hosts.append(ctx.superproject)

    steps: list[ShellCommand] = []
    file_edits: list[FileEdit] = []
    commit_paths: list[CommitPath] = []
    warnings: list[str] = []

    for host in hosts:
        gitmodules = host / ".gitmodules"
        if not gitmodules.is_file():
            continue
        try:
            text = gitmodules.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            warnings.append(f"Cannot read {gitmodules}: {exc}")
            continue
        lines = text.splitlines()
        exec_host = _exec_path(ctx, host)
        changed = False
        for name, url in submodule_urls(text):
            new_url = rewrite_github_url(url, ctx.old_github, ctx.new_github)
            if new_url is None:
                continue
            changed = True
            for number, line in enumerate(lines, start=1):
                if line.strip().startswith("url") and line.rstrip().endswith(url):
                    file_edits.append(
                        FileEdit(gitmodules, number, line, line.replace(url, new_url))
                    )
            steps.append(
                ShellCommand(
                    description=f"Set the URL of the submodule {name} in {host.name}",
                    args=("git", "config", "-f", ".gitmodules", f"submodule.{name}.url", new_url),
                    cwd=exec_host,
                )
            )
        if changed:
            steps.append(
                ShellCommand(
                    description=f"Sync submodules in {host.name}",
                    args=("git", "submodule", "sync"),
                    cwd=exec_host,
                )
            )
            commit_paths.append(CommitPath(host, ".gitmodules"))

    if not steps:
        report = StageReport(
            stage_id=8,
            name=STAGE_SUBMODULES,
            skipped=True,
            skip_reason="no submodule URL names the remote of the project",
            warnings=warnings,
        )
        return StagePlan(report=report, steps=())

    report = StageReport(
        stage_id=8,
        name=STAGE_SUBMODULES,
        file_edits=tuple(file_edits),
        commands=tuple(steps),
        warnings=warnings,
        commit_paths=tuple(commit_paths),
    )
    return StagePlan(report=report, steps=tuple(steps))


# ── Stage 9: Mentions ─────────────────────────────────────────────────────────


def plan_mentions(ctx: RenameContext, accumulated: PipelineReport) -> StagePlan:
    """List the free-text mentions of the old name, which the rename leaves unchanged.

    A mention is a line of a tracked text file of the renamed project or of an affected project
    that holds the old name, its folder, its remote, its distribution, its package or an alias,
    once the earlier stages have edited it. Prose, comments, strings naming a module, URLs outside
    dependency entries and the pointers held by records all appear here, for the researcher or
    the tool owning them.
    """
    names = [
        ctx.old_name,
        ctx.old_project_path.name,
        ctx.old_github.repo,
        ctx.old.distribution or "",
        ctx.old.package or "",
        *ctx.aliases,
    ]
    pattern = mention_pattern(names)
    edited = {
        (e.path, e.line_number): e.new_line
        for stage in accumulated.stages
        for e in stage.file_edits
    }
    mentions: list[Mention] = []
    warnings: list[str] = []
    if pattern is not None:
        for repo in [ctx.old_project_path, *(ap.path for ap in ctx.affected_projects)]:
            try:
                tracked = list_tracked_files(repo)
            except GitError as exc:
                warnings.append(str(exc))
                continue
            for file_path in tracked:
                if not file_path.is_file() or not is_text_file(file_path):
                    continue
                text = file_path.read_text(encoding="utf-8")
                for number, line in find_mentions(text, pattern):
                    after = edited.get((file_path, number), line)
                    if pattern.search(after):
                        mentions.append(Mention(file_path, number, after))
    files = len({m.path for m in mentions})
    report = StageReport(
        stage_id=9,
        name=STAGE_MENTIONS,
        mentions=tuple(mentions),
        warnings=warnings,
        description=f"{len(mentions)} mention(s) in {files} file(s) left unchanged",
    )
    return StagePlan(report=report, steps=())


# ── Stage 10: Commit ──────────────────────────────────────────────────────────


def plan_commit(ctx: RenameContext, accumulated: PipelineReport) -> StagePlan:
    """Plan one commit per repository, of the paths that the stages change, and only those.

    Each commit names its paths, so an uncommitted change elsewhere in the repository stays out
    of it. A repository holding a committed submodule also records the new commit of that
    submodule, when it is the renamed project, an affected project, the superproject of the
    renamed folder, or a committed repository. Nested repositories commit first.
    """
    commit_message = f"chore: rename {ctx.old_name} to {ctx.new_name}"
    by_repo: dict[Path, list[str]] = {}
    for stage in accumulated.stages:
        for commit_path in stage.commit_paths:
            paths = by_repo.setdefault(commit_path.repository, [])
            if commit_path.path not in paths:
                paths.append(commit_path.path)

    scope = {ctx.old_project_path, *(ap.path for ap in ctx.affected_projects)}
    if ctx.superproject is not None:
        scope.add(ctx.superproject)
    for repo in list(by_repo):
        host = ctx.superproject if repo == ctx.old_project_path else superproject(repo)
        if host is None or (host not in by_repo and host not in scope):
            continue
        gitlink = _exec_path(ctx, repo).relative_to(_exec_path(ctx, host)).as_posix()
        paths = by_repo.setdefault(host, [])
        if gitlink not in paths:
            paths.append(gitlink)

    steps: list[ShellCommand] = []
    for repo in sorted(by_repo, key=lambda r: (-len(r.parts), str(r))):
        exec_repo = _exec_path(ctx, repo)
        steps.append(
            ShellCommand(
                description=f"Commit in {exec_repo.name}",
                args=("git", "commit", "-m", commit_message, "--", *by_repo[repo]),
                cwd=exec_repo,
                checked=False,
            )
        )
        if ctx.push:
            steps.append(
                ShellCommand(
                    description=f"Push {exec_repo.name}",
                    args=("git", "push"),
                    cwd=exec_repo,
                    checked=True,
                )
            )

    report = StageReport(
        stage_id=10,
        name=STAGE_COMMIT,
        commands=tuple(steps),
    )
    return StagePlan(report=report, steps=tuple(steps))


# ── Executor ──────────────────────────────────────────────────────────────────


def execute_stage_plan(plan: StagePlan) -> list[CommandOutcome]:
    """Apply all execution steps in a stage plan in their declared order.

    This is the single execution entry point for all stages.  Called by the
    pipeline orchestrator once per stage (only in non-dry-run mode).

    Returns a list of ``CommandOutcome`` objects for any ``ShellCommand``
    steps (including unchecked commands that failed).
    """
    outcomes: list[CommandOutcome] = []
    for step in plan.steps:
        if isinstance(step, (PendingWrite, PathRename)):
            step.execute()
        elif isinstance(step, ShellCommand):
            result = step.execute()
            outcomes.append(
                CommandOutcome(
                    args=result.args,
                    returncode=result.returncode,
                    ok=result.ok,
                    error=result.stderr or result.stdout or "",
                )
            )
        else:
            raise TypeError(f"Unknown execution step type: {type(step).__name__}")
    return outcomes


# ── Private helpers ───────────────────────────────────────────────────────────


def _remap_to_new(path: Path, old_base: Path, new_base: Path) -> Path:
    """Return ``path`` remapped from ``old_base`` to ``new_base`` if it lives
    under ``old_base``; otherwise return ``path`` unchanged."""
    if path.is_relative_to(old_base):
        return new_base / path.relative_to(old_base)
    return path


def _exec_path(ctx: RenameContext, path: Path) -> Path:
    """Return the place of a path once the folder and the package folder are renamed."""
    moved = _remap_to_new(path, ctx.old_project_path, ctx.new_project_path)
    if ctx.old.package is None or ctx.new.package is None:
        return moved
    folder = package_folder(ctx.old_project_path, ctx.old.package)
    if folder is None:
        return moved
    exec_folder = _remap_to_new(folder, ctx.old_project_path, ctx.new_project_path)
    return _remap_to_new(moved, exec_folder, exec_folder.with_name(ctx.new.package))


def _commit_path(ctx: RenameContext, repo: Path, write_path: Path) -> CommitPath:
    """Return the commit path of a file written at ``write_path`` in a repository."""
    return CommitPath(repo, write_path.relative_to(_exec_path(ctx, repo)).as_posix())


def _plan_imports(
    ctx: RenameContext, repo: Path
) -> tuple[list[FileEdit], list[PendingWrite], list[CommitPath], list[str]]:
    """Plan renaming the package in the import statements of the tracked sources of a repository."""
    edits: list[FileEdit] = []
    writes: list[PendingWrite] = []
    commit_paths: list[CommitPath] = []
    warnings: list[str] = []
    old_package, new_package = ctx.old.package, ctx.new.package
    if old_package is None or new_package is None:
        return edits, writes, commit_paths, warnings
    try:
        tracked = list_tracked_files(repo)
    except GitError as exc:
        return edits, writes, commit_paths, [str(exc)]
    for file_path in tracked:
        if file_path.suffix not in PYTHON_SUFFIXES or not file_path.is_file():
            continue
        fpr = _process_file(
            file_path,
            _exec_path(ctx, file_path),
            lambda text: edit_imports(text, old_package, new_package),
        )
        if fpr.error:
            warnings.append(fpr.error)
        elif fpr.pending_write is not None:
            edits.extend(fpr.edits)
            writes.append(fpr.pending_write)
            commit_paths.append(_commit_path(ctx, repo, fpr.pending_write.path))
    return edits, writes, commit_paths, warnings


def _process_file(
    read_path: Path, write_path: Path, edit: Callable[[str], str | None]
) -> FileProcessingResult:
    """Read a file, apply a located edit, return line-level edits and a PendingWrite.

    ``edit`` takes the text of the file and returns its new text, or ``None`` when no named place
    changes. The edits are reported at ``read_path``, the place of the file before the rename, and
    the content is written at ``write_path``, its place after the rename.

    Returns a ``FileProcessingResult`` with an error message on read failure or on an edit that
    cannot be applied in place, or empty edits when no named place changes.
    """
    try:
        content = read_path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return FileProcessingResult(
            edits=[], pending_write=None, error=f"Cannot read {read_path}: {exc}"
        )
    try:
        new_content = edit(content)
    except PlaceEditError as exc:
        return FileProcessingResult(
            edits=[], pending_write=None, error=f"Left unchanged {read_path}: {exc}"
        )
    if new_content is None or new_content == content:
        return FileProcessingResult(edits=[], pending_write=None, error=None)

    old_lines = content.splitlines()
    new_lines = new_content.splitlines()
    edits = [
        FileEdit(path=read_path, line_number=number, old_line=old, new_line=new)
        for number, (old, new) in enumerate(zip(old_lines, new_lines), start=1)
        if old != new
    ]
    return FileProcessingResult(
        edits=edits,
        pending_write=PendingWrite(path=write_path, content=new_content),
        error=None,
    )
