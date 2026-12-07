<a id="rename"></a>

# Rename

Cross-surface project rename pipeline.

<a id="module-architekta.rename.commands"></a>

<a id="commands"></a>

## Commands

CLI command for cross-surface project renaming.

The root of the project is resolved from `--root`, then from the environment variable
`ARCHITEKTA_ROOT`, then from the current folder. Architekta has no configuration file, so the
command does not search the ancestors of the current folder.

A rename changes the files of the researcher, so the command asks for a confirmation on a terminal.
`--yes` answers it; without a terminal and without `--yes`, the command stops with status 2.
`--dry-run` needs no confirmation, since it changes nothing.

The command edits the named places of the project name only: the folder, the GitHub remote, the
VS Code workspaces, the conda environment, the distribution name, the package folder, the imports,
the dependency entries of the affected projects and the submodule URLs. It lists every other
mention of the old name without replacing it. The pointers and the identifiers held by records and
configurations belong to the tool owning their format, which renames them by its own command.

<a id="architekta.rename.commands.rename"></a>

### architekta.rename.commands.rename(old_name=<typer.models.ArgumentInfo object>, new_name=<typer.models.ArgumentInfo object>, root=<typer.models.OptionInfo object>, affected_path=<typer.models.OptionInfo object>, alias=<typer.models.OptionInfo object>, github_owner=<typer.models.OptionInfo object>, conda_env=<typer.models.OptionInfo object>, workspace_file=<typer.models.OptionInfo object>, dry_run=<typer.models.OptionInfo object>, yes=<typer.models.OptionInfo object>, push=<typer.models.OptionInfo object>, skip=<typer.models.OptionInfo object>, no_commit=<typer.models.OptionInfo object>, verbose=<typer.models.OptionInfo object>)

Rename a project in its folder, remote, workspaces, environment, package and dependents.

<a id="module-architekta.rename.models"></a>

<a id="models"></a>

## Models

Domain models for the rename pipeline: value objects, reports, and type aliases.

<a id="architekta.rename.models.Surface"></a>

### *class* architekta.rename.models.Surface(value, names=<not given>, \*values, module=None, qualname=None, type=None, start=1, boundary=None)

Bases: [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Enum`](https://docs.python.org/3/library/enum.html#enum.Enum)

A named place of a project name that the rename edits.

Each stage edits one or more surfaces. The pointers and the identifiers that records and
configurations hold are no surface of the rename: the tool owning their format rewrites them by
its own command, and the rename lists their occurrences among the free-text mentions.

<a id="architekta.rename.models.Surface.FILESYSTEM"></a>

#### FILESYSTEM *= 'filesystem'*

<a id="architekta.rename.models.Surface.GITHUB"></a>

#### GITHUB *= 'github'*

<a id="architekta.rename.models.Surface.VSCODE_WORKSPACE"></a>

#### VSCODE_WORKSPACE *= 'vscode'*

<a id="architekta.rename.models.Surface.CONDA"></a>

#### CONDA *= 'conda'*

<a id="architekta.rename.models.Surface.PACKAGE"></a>

#### PACKAGE *= 'package'*

<a id="architekta.rename.models.Surface.DEPENDENCIES"></a>

#### DEPENDENCIES *= 'dependencies'*

<a id="architekta.rename.models.Surface.SUBMODULES"></a>

#### SUBMODULES *= 'submodules'*

<a id="architekta.rename.models.Surface.GIT"></a>

#### GIT *= 'git'*

<a id="architekta.rename.models.ProjectIdentity"></a>

### *class* architekta.rename.models.ProjectIdentity(name, path, github, conda_env=None, workspace=None, distribution=None, package=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The identifying attributes of a project across all surfaces.

The renamed project is named by its folder: its remote and its distribution are read from the
folder, never from a value that a record or a configuration holds. The identity exists in two
instances within a `RenameContext`: one for the state before the rename (`old`) and one for
the state after it (`new`).

`distribution` is the `[project].name` of `pyproject.toml`, and `package` the folder of
the import package; each is `None` when the project declares none, or when the rename leaves
it unchanged.

<a id="architekta.rename.models.ProjectIdentity.name"></a>

#### name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.ProjectIdentity.path"></a>

#### path *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="architekta.rename.models.ProjectIdentity.github"></a>

#### github *: [GithubSlug](top-level.md#architekta.infrastructure.GithubSlug)*

<a id="architekta.rename.models.ProjectIdentity.conda_env"></a>

#### conda_env *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.models.ProjectIdentity.workspace"></a>

#### workspace *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.models.ProjectIdentity.distribution"></a>

#### distribution *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.models.ProjectIdentity.package"></a>

#### package *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.models.FileEdit"></a>

### *class* architekta.rename.models.FileEdit(path, line_number, old_line, new_line)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A single changed line of a named place, at the path of the file before the rename.

<a id="architekta.rename.models.FileEdit.path"></a>

#### path *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="architekta.rename.models.FileEdit.line_number"></a>

#### line_number *: [int](https://docs.python.org/3/builtins/functions.html#int)*

<a id="architekta.rename.models.FileEdit.old_line"></a>

#### old_line *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.FileEdit.new_line"></a>

#### new_line *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.Mention"></a>

### *class* architekta.rename.models.Mention(path, line_number, line)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A line holding a free-text mention of the old name, which the rename leaves unchanged.

<a id="architekta.rename.models.Mention.path"></a>

#### path *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="architekta.rename.models.Mention.line_number"></a>

#### line_number *: [int](https://docs.python.org/3/builtins/functions.html#int)*

<a id="architekta.rename.models.Mention.line"></a>

#### line *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.CommitPath"></a>

### *class* architekta.rename.models.CommitPath(repository, path)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A path that a stage changes, to be committed in its repository.

`repository` is the root of the repository before the rename, and `path` the pathspec
relative to that root after the rename. A move contributes both its former and its new path.

<a id="architekta.rename.models.CommitPath.repository"></a>

#### repository *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="architekta.rename.models.CommitPath.path"></a>

#### path *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.PathRename"></a>

### *class* architekta.rename.models.PathRename(old, new)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A filesystem path rename (directory or file).

<a id="architekta.rename.models.PathRename.old"></a>

#### old *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="architekta.rename.models.PathRename.new"></a>

#### new *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="architekta.rename.models.PathRename.execute"></a>

#### execute()

Apply the rename to the filesystem.

<a id="architekta.rename.models.ShellCommand"></a>

### *class* architekta.rename.models.ShellCommand(description, args, cwd=None, checked=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A subprocess command run (or planned) by a pipeline stage.

When `checked` is True the executor raises on non-zero exit; when False
the command is run best-effort (e.g. `git commit` which exits non-zero
when there is nothing to commit).

<a id="architekta.rename.models.ShellCommand.description"></a>

#### description *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.ShellCommand.args"></a>

#### args *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]*

<a id="architekta.rename.models.ShellCommand.cwd"></a>

#### cwd *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.models.ShellCommand.checked"></a>

#### checked *: [bool](https://docs.python.org/3/builtins/functions.html#bool)* *= True*

<a id="architekta.rename.models.ShellCommand.execute"></a>

#### execute()

Run the command and return the result.

* **Raises:**
  [**RuntimeError**](https://docs.python.org/3/builtins/exceptions.html#RuntimeError) – If the command is `checked` and exits with a non-zero code.

<a id="architekta.rename.models.PendingWrite"></a>

### *class* architekta.rename.models.PendingWrite(path, content)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Full file content to write during the execution phase.

<a id="architekta.rename.models.PendingWrite.path"></a>

#### path *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="architekta.rename.models.PendingWrite.content"></a>

#### content *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.PendingWrite.execute"></a>

#### execute()

Write the content to the target path.

<a id="architekta.rename.models.CommandOutcome"></a>

### *class* architekta.rename.models.CommandOutcome(args, returncode, ok, error)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Structured outcome of a shell command execution.

<a id="architekta.rename.models.CommandOutcome.args"></a>

#### args *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]*

<a id="architekta.rename.models.CommandOutcome.returncode"></a>

#### returncode *: [int](https://docs.python.org/3/builtins/functions.html#int)*

<a id="architekta.rename.models.CommandOutcome.ok"></a>

#### ok *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

<a id="architekta.rename.models.CommandOutcome.error"></a>

#### error *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.FileProcessingResult"></a>

### *class* architekta.rename.models.FileProcessingResult(edits, pending_write, error)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Result of reading a file, editing its named places, and preparing a write.

<a id="architekta.rename.models.FileProcessingResult.edits"></a>

#### edits *: [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[FileEdit](#architekta.rename.models.FileEdit)]*

<a id="architekta.rename.models.FileProcessingResult.pending_write"></a>

#### pending_write *: [PendingWrite](#architekta.rename.models.PendingWrite) | [None](https://docs.python.org/3/builtins/constants.html#None)*

<a id="architekta.rename.models.FileProcessingResult.error"></a>

#### error *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)*

<a id="architekta.rename.models.StageReport"></a>

### *class* architekta.rename.models.StageReport(stage_id, name, path_renames=(), file_edits=(), commands=(), skipped=False, skip_reason='', error=None, description='', warnings=<factory>, mentions=(), commit_paths=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Output of one pipeline stage (actual or planned in dry-run mode).

<a id="architekta.rename.models.StageReport.stage_id"></a>

#### stage_id *: [int](https://docs.python.org/3/builtins/functions.html#int)*

<a id="architekta.rename.models.StageReport.name"></a>

#### name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.StageReport.path_renames"></a>

#### path_renames *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[PathRename](#architekta.rename.models.PathRename), ...]* *= ()*

<a id="architekta.rename.models.StageReport.file_edits"></a>

#### file_edits *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[FileEdit](#architekta.rename.models.FileEdit), ...]* *= ()*

<a id="architekta.rename.models.StageReport.commands"></a>

#### commands *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[ShellCommand](#architekta.rename.models.ShellCommand), ...]* *= ()*

<a id="architekta.rename.models.StageReport.skipped"></a>

#### skipped *: [bool](https://docs.python.org/3/builtins/functions.html#bool)* *= False*

<a id="architekta.rename.models.StageReport.skip_reason"></a>

#### skip_reason *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)* *= ''*

<a id="architekta.rename.models.StageReport.error"></a>

#### error *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.models.StageReport.description"></a>

#### description *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)* *= ''*

<a id="architekta.rename.models.StageReport.warnings"></a>

#### warnings *: [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

<a id="architekta.rename.models.StageReport.mentions"></a>

#### mentions *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Mention](#architekta.rename.models.Mention), ...]* *= ()*

<a id="architekta.rename.models.StageReport.commit_paths"></a>

#### commit_paths *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[CommitPath](#architekta.rename.models.CommitPath), ...]* *= ()*

<a id="architekta.rename.models.StageReport.succeeded"></a>

#### *property* succeeded *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Return whether the stage reports no error.

<a id="architekta.rename.models.StagePlan"></a>

### *class* architekta.rename.models.StagePlan(report, steps)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Planner output: a public StageReport plus an ordered execution sequence.

`report` is the display model (used for dry-run output and logging).
`steps` is the ordered list of I/O actions to apply during execution.
The two are kept separate so that planning is always side-effect-free and
execution is driven entirely from the `steps` sequence without re-reading
any files.

<a id="architekta.rename.models.StagePlan.report"></a>

#### report *: [StageReport](#architekta.rename.models.StageReport)*

<a id="architekta.rename.models.StagePlan.steps"></a>

#### steps *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[PendingWrite](#architekta.rename.models.PendingWrite) | [PathRename](#architekta.rename.models.PathRename) | [ShellCommand](#architekta.rename.models.ShellCommand), ...]*

<a id="architekta.rename.models.PipelineReport"></a>

### *class* architekta.rename.models.PipelineReport(old_name, new_name, dry_run, stages)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Aggregate result of a complete rename pipeline run.

<a id="architekta.rename.models.PipelineReport.old_name"></a>

#### old_name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.PipelineReport.new_name"></a>

#### new_name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.PipelineReport.dry_run"></a>

#### dry_run *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

<a id="architekta.rename.models.PipelineReport.stages"></a>

#### stages *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[StageReport](#architekta.rename.models.StageReport), ...]*

<a id="architekta.rename.models.PipelineReport.succeeded"></a>

#### *property* succeeded *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

Return whether every stage reports no error.

<a id="architekta.rename.models.PipelineReport.find_stage"></a>

#### find_stage(name)

Return the StageReport for the given stage name, or None.

<a id="architekta.rename.models.AffectedProject"></a>

### *class* architekta.rename.models.AffectedProject(name, path)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A project whose dependency entries, imports or submodules may name the renamed project.

<a id="architekta.rename.models.AffectedProject.name"></a>

#### name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.models.AffectedProject.path"></a>

#### path *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="module-architekta.rename.places"></a>

<a id="places"></a>

## Places

Located edits of the named places of a project name, and the scan of its free-text mentions.

A named place is a value whose meaning a tool reads: the distribution name in `pyproject.toml`,
the package of an import statement, a dependency entry, the folder path of a VS Code workspace, the
URL of a submodule, the name of a conda environment file. Each function of this module reads the
text of one file and returns the new text with only the planned values changed, or `None` when no
value changes. A structured file is parsed again after the edit and compared with the planned
values, so an edit that changes any other value is refused with [`PlaceEditError`](#architekta.rename.places.PlaceEditError).

Every other occurrence of the project name is a free-text mention: [`find_mentions()`](#architekta.rename.places.find_mentions) lists it,
and no function of this module replaces it.

<a id="architekta.rename.places.PlaceEditError"></a>

### *exception* architekta.rename.places.PlaceEditError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

Raised when a planned edit of a named place cannot be applied in place.

<a id="architekta.rename.places.normalize_distribution"></a>

### architekta.rename.places.normalize_distribution(name)

Return the normalized form of a distribution name (PEP 503).

<a id="architekta.rename.places.package_name"></a>

### architekta.rename.places.package_name(name)

Return the import name derived from a project or distribution name.

<a id="architekta.rename.places.rewrite_github_url"></a>

### architekta.rename.places.rewrite_github_url(url, old, new)

Return the URL with the repository of `old` replaced by the one of `new`.

The owner and the form of the URL (SSH or HTTPS, `.git` suffix, commit, subdirectory) are
kept. GitHub compares owners and repositories without case.

* **Returns:**
  The rewritten URL, or `None` when the URL does not name `old`.
* **Return type:**
  [str](https://docs.python.org/3/builtins/stdtypes.html#str) | None

<a id="architekta.rename.places.rewrite_folder_path"></a>

### architekta.rename.places.rewrite_folder_path(value, base, old_path, new_name)

Return a path value with the segment naming the renamed folder replaced.

The value is read relative to `base` unless it is absolute. The segment that reaches
`old_path` is replaced by `new_name`; every other segment, and the separators, are kept.

* **Returns:**
  The rewritten value, or `None` when no segment of the value names the renamed folder.
* **Return type:**
  [str](https://docs.python.org/3/builtins/stdtypes.html#str) | None

<a id="architekta.rename.places.Renaming"></a>

### *class* architekta.rename.places.Renaming(old_distribution=None, new_distribution=None, old_remote=None, new_remote=None, old_package=None, new_package=None, old_env=None, new_env=None, old_path=None, new_folder=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The old and new values of each named place, `None` where the place does not change.

`old_path` is the folder of the project before the rename, and `new_folder` its new name.

<a id="architekta.rename.places.Renaming.old_distribution"></a>

#### old_distribution *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.new_distribution"></a>

#### new_distribution *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.old_remote"></a>

#### old_remote *: [GithubSlug](top-level.md#architekta.infrastructure.GithubSlug) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.new_remote"></a>

#### new_remote *: [GithubSlug](top-level.md#architekta.infrastructure.GithubSlug) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.old_package"></a>

#### old_package *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.new_package"></a>

#### new_package *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.old_env"></a>

#### old_env *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.new_env"></a>

#### new_env *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.old_path"></a>

#### old_path *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.new_folder"></a>

#### new_folder *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)* *= None*

<a id="architekta.rename.places.Renaming.new_distribution_for"></a>

#### new_distribution_for(name)

Return the new distribution name when `name` is the old one, else `None`.

<a id="architekta.rename.places.Planned"></a>

### architekta.rename.places.Planned

its key path in the parsed document, its old value and its new value.

* **Type:**
  A planned value

alias of [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`int`](https://docs.python.org/3/builtins/functions.html#int), …], [`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

<a id="architekta.rename.places.rewrite_requirement"></a>

### architekta.rename.places.rewrite_requirement(entry, renaming)

Return a dependency entry rewritten to name the renamed project.

The leading name changes when it is the old distribution name, and a GitHub URL of the entry
changes when it names the old remote. The version specifiers, the extras, the markers, the
commit and the subdirectory are kept.

* **Returns:**
  The rewritten entry, or `None` when the entry does not name the renamed project.
* **Return type:**
  [str](https://docs.python.org/3/builtins/stdtypes.html#str) | None

<a id="architekta.rename.places.edit_pyproject"></a>

### architekta.rename.places.edit_pyproject(text, renaming, \*, rename_distribution=False)

Edit the named places of a `pyproject.toml`.

The places are the distribution name `[project].name` (with `rename_distribution`), the
dependency entries of `[project].dependencies`, `[project.optional-dependencies]`,
`[dependency-groups]` and `[build-system].requires`, and the module of each entry point.
Each value is replaced as a quoted literal, and the document is parsed again.

* **Raises:**
  [**PlaceEditError**](#architekta.rename.places.PlaceEditError) – If the document cannot be parsed, or if the edited document differs from the planned values
      anywhere else, for example because the same literal also stands at another place.

<a id="architekta.rename.places.edit_environment"></a>

### architekta.rename.places.edit_environment(text, base, renaming)

Edit the named places of a conda environment file.

The places are the environment name `name` (given `old_env`), and the entries of
`dependencies` and of its `pip` list that name the renamed project: by its distribution
name, by its GitHub remote, or by a local path through its folder, read relative to `base`.
Each value is replaced on its own line, and the document is parsed again.

* **Raises:**
  [**PlaceEditError**](#architekta.rename.places.PlaceEditError) – If the document cannot be parsed, if a value does not stand alone on its line, or if the
      edited document differs from the planned values anywhere else.

<a id="architekta.rename.places.edit_imports"></a>

### architekta.rename.places.edit_imports(source, old_package, new_package)

Rename the package in the absolute import statements of a Python source.

The statements `import old`, `import old.sub as x` and `from old.sub import y` name the
package; a relative import, a string naming a module and a comment do not, and are left to the
scan of mentions.

* **Raises:**
  [**PlaceEditError**](#architekta.rename.places.PlaceEditError) – If the source cannot be parsed, or if a statement does not start where the parser locates
      it (for example a `from` clause split by a backslash).

<a id="architekta.rename.places.edit_workspace_paths"></a>

### architekta.rename.places.edit_workspace_paths(text, base, old_path, new_folder)

Rewrite the `path` values of a VS Code workspace file that name the renamed folder.

A value is read relative to `base`, the folder of the workspace file. A value that reaches
the renamed folder through no segment named after it, such as `"."` inside the folder itself,
is kept.

<a id="architekta.rename.places.submodule_urls"></a>

### architekta.rename.places.submodule_urls(text)

Return the (submodule name, URL) pairs of a `.gitmodules` text.

<a id="architekta.rename.places.mention_pattern"></a>

### architekta.rename.places.mention_pattern(names)

Return the pattern of the free-text mentions of a set of names, without case.

A name matches when no letter or digit touches it, so that `abc` matches `abc-lab` and
`abc_lab` but not `abcd`.

<a id="architekta.rename.places.find_mentions"></a>

### architekta.rename.places.find_mentions(text, pattern)

Return the (line number, line) pairs of a text that hold a mention.

<a id="module-architekta.rename.context"></a>

<a id="context"></a>

## Context

Rename context: immutable state assembled before pipeline execution.

<a id="architekta.rename.context.RenameContext"></a>

### *class* architekta.rename.context.RenameContext(old, new, aliases, affected_projects, superproject, workspace_root, skip_stages, push)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

All computed state required by rename pipeline stages.

Built once before any stage runs.  Frozen so that stages cannot mutate
shared state.  Because planning and execution are separated, this context
always reflects the pre-rename state; stages derive execution paths
(e.g. `new.path`) from the stored fields.

The project’s identity is captured by two `ProjectIdentity`
instances — `old` (pre-rename) and `new` (post-rename) — separating
the domain concept “what the project is” from the pipeline configuration
“how to rename it”.

`superproject` is the root of the repository that holds the renamed folder as a submodule,
or `None`. `aliases` are former names whose free-text mentions the rename also lists.

<a id="architekta.rename.context.RenameContext.old"></a>

#### old *: [ProjectIdentity](#architekta.rename.models.ProjectIdentity)*

<a id="architekta.rename.context.RenameContext.new"></a>

#### new *: [ProjectIdentity](#architekta.rename.models.ProjectIdentity)*

<a id="architekta.rename.context.RenameContext.aliases"></a>

#### aliases *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]*

<a id="architekta.rename.context.RenameContext.affected_projects"></a>

#### affected_projects *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[AffectedProject](#architekta.rename.models.AffectedProject), ...]*

<a id="architekta.rename.context.RenameContext.superproject"></a>

#### superproject *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path) | [None](https://docs.python.org/3/builtins/constants.html#None)*

<a id="architekta.rename.context.RenameContext.workspace_root"></a>

#### workspace_root *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

<a id="architekta.rename.context.RenameContext.skip_stages"></a>

#### skip_stages *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

<a id="architekta.rename.context.RenameContext.push"></a>

#### push *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

<a id="architekta.rename.context.RenameContext.renaming"></a>

#### *property* renaming *: [Renaming](#architekta.rename.places.Renaming)*

Return the old and new values of the named places that the rename edits.

<a id="architekta.rename.context.RenameContext.old_name"></a>

#### *property* old_name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

Return the old project name.

<a id="architekta.rename.context.RenameContext.new_name"></a>

#### *property* new_name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

Return the new project name.

<a id="architekta.rename.context.RenameContext.old_project_path"></a>

#### *property* old_project_path *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

Return the folder of the project before the rename.

<a id="architekta.rename.context.RenameContext.new_project_path"></a>

#### *property* new_project_path *: [Path](https://docs.python.org/3/library/pathlib.html#pathlib.Path)*

Return the folder of the project after the rename.

<a id="architekta.rename.context.RenameContext.old_github"></a>

#### *property* old_github *: [GithubSlug](top-level.md#architekta.infrastructure.GithubSlug)*

Return the GitHub repository before the rename.

<a id="architekta.rename.context.RenameContext.new_github"></a>

#### *property* new_github *: [GithubSlug](top-level.md#architekta.infrastructure.GithubSlug)*

Return the GitHub repository after the rename.

<a id="architekta.rename.context.RenameContext.old_conda_env"></a>

#### *property* old_conda_env *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)*

Return the conda environment before the rename.

<a id="architekta.rename.context.RenameContext.new_conda_env"></a>

#### *property* new_conda_env *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)*

Return the conda environment after the rename.

<a id="architekta.rename.context.RenameContext.old_workspace"></a>

#### *property* old_workspace *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)*

Return the VS Code workspace file name before the rename.

<a id="architekta.rename.context.RenameContext.new_workspace"></a>

#### *property* new_workspace *: [str](https://docs.python.org/3/builtins/stdtypes.html#str) | [None](https://docs.python.org/3/builtins/constants.html#None)*

Return the VS Code workspace file name after the rename.

<a id="architekta.rename.context.read_distribution"></a>

### architekta.rename.context.read_distribution(project_path)

Return the `[project].name` of the `pyproject.toml` of a folder, or `None`.

<a id="architekta.rename.context.package_folder"></a>

### architekta.rename.context.package_folder(project_path, package)

Return the folder of an import package, under `src/` or at the root, or `None`.

<a id="architekta.rename.context.build_rename_context"></a>

### architekta.rename.context.build_rename_context(old_name, new_name, project_path, \*, affected_paths=(), aliases=(), github_slug=None, conda_env=None, workspace=None, skip_stages=frozenset({}), push=False)

Build a frozen rename context from explicit parameters.

The renamed project is named by its folder. Its GitHub repository is the one of its `origin`
remote, and its distribution is the `[project].name` of its `pyproject.toml`. The
distribution and the package change only when the distribution name is the old name or one of
the aliases; otherwise both are kept, and their mentions are listed.

* **Parameters:**
  * **project_path** ([*Path*](https://docs.python.org/3/library/pathlib.html#pathlib.Path)) – Absolute path to the project directory being renamed.
  * **affected_paths** ([*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple) *[*[*Path*](https://docs.python.org/3/library/pathlib.html#pathlib.Path) *,*  *...* *]*) – Paths to other projects whose dependency entries, imports and submodules may name the
    renamed project.
  * **aliases** ([*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple) *[*[*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *,*  *...* *]*) – Former project names whose free-text mentions are also listed.
  * **github_slug** ([*GithubSlug*](top-level.md#architekta.infrastructure.GithubSlug) *|* *None*) – GitHub owner/repo slug read from the remote of the folder. The context builder raises
    when it is `None`; the caller resolves it via `parse_github_remote` at the CLI layer.
  * **conda_env** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *|* *None*) – Current conda environment name, if distinct from the project name.
  * **workspace** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *|* *None*) – VS Code workspace filename (e.g. `"myproject.code-workspace"`).

<a id="module-architekta.rename.plan"></a>

<a id="plan"></a>

## Plan

Domain models for the rename pipeline.

This module re-exports from the decomposed submodules for backward compatibility.

<a id="module-architekta.rename.stages"></a>

<a id="stages"></a>

## Stages

Rename pipeline stage planners and the stage executor.

Each `plan_*` function is a pure planner: it accepts a `RenameContext` and
the accumulated `PipelineReport` from prior stages, inspects and reads the
filesystem, and returns a `StagePlan` describing what would be done.  No
write I/O is performed inside any planner.

`execute_stage_plan` is the single execution entry point: it applies the
ordered steps from a `StagePlan` to the filesystem and runs any shell
commands.

Each stage edits named places only: the folder, the GitHub remote, the VS Code workspaces, the
conda environment, the distribution name, the package folder, the imports, the dependency entries
of the affected projects and the submodule URLs. No stage edits a pointer or an identifier held by
a record or a configuration: the tool owning that format rewrites them by its own command, and the
stage `mentions` lists every occurrence of the old name that no stage edits.

There are 10 stages in total. Ordering constraints (load-bearing):

- Filesystem (stage 2) before all others; every later step runs in the renamed folder.
- Submodules (stage 8) after the filesystem: a moved submodule changes `.gitmodules` first.
- Mentions (stage 9) after every editing stage, so that it skips the edited lines.
- Commit (stage 10) last; all mutations must be complete.

<a id="architekta.rename.stages.ENVIRONMENT_FILES"></a>

### architekta.rename.stages.ENVIRONMENT_FILES *= ('environment.yml', 'environment.yaml')*

File names of the conda environment files whose dependency entries the rename edits.

<a id="architekta.rename.stages.PYTHON_SUFFIXES"></a>

### architekta.rename.stages.PYTHON_SUFFIXES *= ('.py', '.pyi')*

Suffixes of the Python sources whose import statements the rename edits.

<a id="architekta.rename.stages.plan_validate"></a>

### architekta.rename.stages.plan_validate(ctx, accumulated)

Check the preconditions of the paths before any stage is planned.

Returns a StagePlan with an error if any precondition fails.
The pipeline aborts planning of further stages when an error is present.
Validate never produces execution steps. The pipeline checks the paths that the stages
change for uncommitted changes once every stage is planned ([`find_dirty_targets()`](#architekta.rename.stages.find_dirty_targets)).

<a id="architekta.rename.stages.find_dirty_targets"></a>

### architekta.rename.stages.find_dirty_targets(reports)

Return the uncommitted changes of the paths that the stages change and commit.

A stage commits its paths by name, so an uncommitted change elsewhere in a repository, such
as an edit by another command, stays out of the commit and is not reported. An untracked file
and a submodule holding uncommitted changes are not reported either, since a commit by path
records neither.

<a id="architekta.rename.stages.plan_filesystem"></a>

### architekta.rename.stages.plan_filesystem(ctx, accumulated)

Plan renaming the local project directory.

A folder checked out as a submodule is moved by `git mv` in its superproject, which also
updates the `path` of `.gitmodules` and the working tree recorded by Git.

<a id="architekta.rename.stages.plan_git_remote"></a>

### architekta.rename.stages.plan_git_remote(ctx, accumulated)

Plan renaming the GitHub repository and updating the local remote URL.

The GitHub repository is the one of the `origin` remote of the folder. When it already
bears the new name, the stage is skipped.

<a id="architekta.rename.stages.plan_workspaces"></a>

### architekta.rename.stages.plan_workspaces(ctx, accumulated)

Plan renaming the VS Code workspace file and the folder paths of every workspace file.

The folder entries whose `path` names the renamed folder are rewritten in every
`.code-workspace` file under the workspace root. Any other mention of the old name in a
workspace file is left to the stage `mentions`.

<a id="architekta.rename.stages.plan_conda"></a>

### architekta.rename.stages.plan_conda(ctx, accumulated)

Plan renaming the conda environment and the `name` of its environment file.

<a id="architekta.rename.stages.plan_package"></a>

### architekta.rename.stages.plan_package(ctx, accumulated)

Plan renaming the distribution, the package folder and the imports of the project.

The places are the `[project].name` and the entry points of `pyproject.toml`, the folder
of the import package, and the absolute import statements of the tracked Python sources. The
stage is skipped when the distribution name of the project is not the old name.

<a id="architekta.rename.stages.plan_dependents"></a>

### architekta.rename.stages.plan_dependents(ctx, accumulated)

Plan rewriting the dependency entries and the imports of the affected projects.

A dependency entry names the renamed project by its distribution name, by the URL of its
GitHub remote, or by a local path through its folder. The entries of every tracked
`pyproject.toml` and conda environment file are rewritten, and the import statements of the
tracked Python sources when the package is renamed.

<a id="architekta.rename.stages.plan_submodules"></a>

### architekta.rename.stages.plan_submodules(ctx, accumulated)

Plan rewriting the submodule URLs that name the GitHub remote of the project.

The hosts are the affected projects and the superproject of the renamed folder. Each URL is
set by `git config`, which edits the current `.gitmodules`, so that the `path` already
changed by the stage `filesystem` is kept; `git submodule sync` then copies the URLs.

<a id="architekta.rename.stages.plan_mentions"></a>

### architekta.rename.stages.plan_mentions(ctx, accumulated)

List the free-text mentions of the old name, which the rename leaves unchanged.

A mention is a line of a tracked text file of the renamed project or of an affected project
that holds the old name, its folder, its remote, its distribution, its package or an alias,
once the earlier stages have edited it. Prose, comments, strings naming a module, URLs outside
dependency entries and the pointers held by records all appear here, for the researcher or
the tool owning them.

<a id="architekta.rename.stages.plan_commit"></a>

### architekta.rename.stages.plan_commit(ctx, accumulated)

Plan one commit per repository, of the paths that the stages change, and only those.

Each commit names its paths, so an uncommitted change elsewhere in the repository stays out
of it. A repository holding a committed submodule also records the new commit of that
submodule, when it is the renamed project, an affected project, the superproject of the
renamed folder, or a committed repository. Nested repositories commit first.

<a id="architekta.rename.stages.execute_stage_plan"></a>

### architekta.rename.stages.execute_stage_plan(plan)

Apply all execution steps in a stage plan in their declared order.

This is the single execution entry point for all stages.  Called by the
pipeline orchestrator once per stage (only in non-dry-run mode).

Returns a list of `CommandOutcome` objects for any `ShellCommand`
steps (including unchecked commands that failed).

<a id="module-architekta.rename.pipeline"></a>

<a id="pipeline"></a>

## Pipeline

Rename pipeline orchestration: stage registration, planning, and execution.

<a id="architekta.rename.pipeline.RenameError"></a>

### *exception* architekta.rename.pipeline.RenameError

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

Raised when the rename pipeline cannot proceed.

<a id="architekta.rename.pipeline.StageDescriptor"></a>

### *class* architekta.rename.pipeline.StageDescriptor(stage_id, name, skippable, fn, depends_on=(), surfaces=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Metadata and planning function for one pipeline stage.

<a id="architekta.rename.pipeline.StageDescriptor.stage_id"></a>

#### stage_id *: [int](https://docs.python.org/3/builtins/functions.html#int)*

<a id="architekta.rename.pipeline.StageDescriptor.name"></a>

#### name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

<a id="architekta.rename.pipeline.StageDescriptor.skippable"></a>

#### skippable *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

<a id="architekta.rename.pipeline.StageDescriptor.fn"></a>

#### fn *: [Callable](https://docs.python.org/3/library/typing.html#typing.Callable)[[[RenameContext](#architekta.rename.context.RenameContext), [PipelineReport](#architekta.rename.models.PipelineReport)], [StagePlan](#architekta.rename.models.StagePlan)]*

<a id="architekta.rename.pipeline.StageDescriptor.depends_on"></a>

#### depends_on *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]* *= ()*

<a id="architekta.rename.pipeline.StageDescriptor.surfaces"></a>

#### surfaces *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Surface](#architekta.rename.models.Surface), ...]* *= ()*

<a id="architekta.rename.pipeline.run_rename_pipeline"></a>

### architekta.rename.pipeline.run_rename_pipeline(old_name, new_name, \*, project_path, affected_paths=(), aliases=(), github_slug=None, conda_env=None, workspace=None, dry_run=False, push=False, skip_stages=None, no_commit=False, verbose=False)

Execute the full cross-surface project rename pipeline.

* **Parameters:**
  * **old_name** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – Current and target project names.
  * **new_name** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – Current and target project names.
  * **project_path** ([*Path*](https://docs.python.org/3/library/pathlib.html#pathlib.Path)) – Path to the project directory being renamed.
  * **affected_paths** ([*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple) *[*[*Path*](https://docs.python.org/3/library/pathlib.html#pathlib.Path) *,*  *...* *]*) – Paths to other projects whose dependency entries, imports and
    submodules may name the renamed project.
  * **aliases** ([*tuple*](https://docs.python.org/3/builtins/stdtypes.html#tuple) *[*[*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *,*  *...* *]*) – Former project names whose free-text mentions are also listed.
  * **github_slug** ([*GithubSlug*](top-level.md#architekta.infrastructure.GithubSlug) *|* *None*) – Pre-resolved GitHub owner/repo slug.  If `None`, the context builder
    will raise an error.  Resolve at the CLI layer via
    `parse_github_remote`.
  * **conda_env** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *|* *None*) – Current conda environment name, if distinct from the project name.
  * **workspace** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *|* *None*) – VS Code workspace filename (e.g. `"myproject.code-workspace"`).
  * **dry_run** ([*bool*](https://docs.python.org/3/builtins/functions.html#bool)) – If True, plan all stages but apply none.
  * **push** ([*bool*](https://docs.python.org/3/builtins/functions.html#bool)) – If True, push commits in all affected repositories after commit stage.
  * **skip_stages** ([*set*](https://docs.python.org/3/builtins/stdtypes.html#set) *[*[*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *]*  *|* *None*) – Set of stage names to skip (must be skippable stages:
    `git-remote`, `conda`, `commit`).
  * **no_commit** ([*bool*](https://docs.python.org/3/builtins/functions.html#bool)) – Convenience shorthand that adds `"commit"` to skip_stages.
  * **verbose** ([*bool*](https://docs.python.org/3/builtins/functions.html#bool)) – Passed through to the caller for display; does not affect execution.
* **Returns:**
  Aggregate result of all stages. Check `report.succeeded` to
  determine whether any stage failed.
* **Return type:**
  [PipelineReport](#architekta.rename.models.PipelineReport)
* **Raises:**
  [**RenameError**](#architekta.rename.pipeline.RenameError) – If project parameters are invalid.

### Notes

Once every stage is planned, the paths that the stages change and commit must hold no
uncommitted change; otherwise the validate stage reports them, and nothing is executed. A
change elsewhere in a repository, such as an edit by another command, is kept and left out of
the commits.

<a id="module-architekta.rename.render"></a>

<a id="rendering"></a>

## Rendering

Dry-run rendering for pipeline reports.

<a id="architekta.rename.render.render_dry_run"></a>

### architekta.rename.render.render_dry_run(report)

Format a pipeline report as a human-readable dry-run preview.
