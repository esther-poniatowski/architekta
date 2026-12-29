# CLI Reference

## Command: `env install-editable`

**Description**: Install package(s) in "editable mode" in the active conda environment. The installed package can be imported directly from its source directory, so that changes to the source code take effect immediately without reinstalling.

Technically, the command creates a `.pth` file in the `site-packages` directory of the active conda environment, containing the path to the package directory. The `.pth` file is named `<package>.pth`. A `.pth` file of the same name may come from another installer, so the command does not overwrite an existing `.pth` file whose content differs from the planned one: it stops with status 2 and names the file, unless `--force` is passed. An existing file with the planned content is left as it is, so the command can run again. If the `--include-tests` option is specified (see below), the `.pth` file will also include the path to the test directory.

Unlike `pip install -e .`, the `.pth` approach does not require building the package as a wheel or source distribution.

**Inputs**:

- Positional argument(s): Package name(s) to install, from the `src/` folder of the project root, in the standard `src` layout. If neither `--package-dir` nor `--all` is specified, at least one package name must be provided as a positional argument.

- `-r`, `--root PATH` (optional): Project folder whose `src/` holds the packages. Defaults to the folder named by the environment variable `ARCHITEKTA_ROOT`, else to the current folder. Architekta has no configuration file, so the command does not search the ancestors of the current folder.

- `--all` (optional, default=False): Install all packages located in the `src/` directory in editable mode.

- `--package-dir PATH` (optional): Path to the package directory, if not in the standard layout, read from the current folder like every path given on the command line. If specified, the command operates in single-package mode and ignores other positional arguments or `--all`.

- `--include-tests` (optional, default=False): Include the test directory in the editable installation of the package.

- `--env ENV` (optional): Specify the conda environment to install into. Defaults to the currently active environment.

- `--force` (optional, default=False): Overwrite an existing `.pth` file whose content differs. Without this flag, the command stops with status 2 and names the file.

- `--dry-run` (optional, default=False): Preview the paths that would be added without modifying the environment.

**Outputs**:

- Exit codes:

| Code | Condition                                                          |
| ---- | ------------------------------------------------------------------ |
| 0    | Success                                                            |
| 2    | Usage or environment error (invalid package path, missing or base conda env, or an existing `.pth` file that differs, without `--force`) |

- Diagnostic messages indicating success or failure of the installation. All diagnostic messages are written to stderr.

**Side Effects**: Creates, or overwrites when `--force` is passed, a `.pth` file in the `site-packages` directory of the active conda environment. This modification is persistent and will affect Python import resolution until the `.pth` file is removed.

**Dependencies**:

- Assumes an active Conda environment and write permissions to its `site-packages`.

**Use cases**:

- Initial development of a package, allowing updates without reinstalling.
- Maintaining inter-package dependencies in monorepo structures during development.
- Testing or documentation environments where source availability is required without packaging.

## Command: `description show`

**Description**: Print the description of a repository: the first line of prose of its `README.md`. The rule skips these lines:

- blank lines and HTML comments;
- headings: lines that start with `#`;
- badges: lines that start with `[![` or `![`;
- horizontal rules, `---`.

**Inputs**:

- Positional argument (optional, default=`.`): Folder of the repository.

**Outputs**:

- The description on the standard output.
- Exit codes:

| Code | Condition |
| ---- | --------- |
| 0 | The description is printed |
| 1 | The README is absent or holds no line of prose |
| 2 | The path names no folder |

## Command: `github sync-descriptions`

**Description**: Synchronize each project's first descriptive sentence from `README.md` into two targets: the GitHub repository description ("About" field) and the `description` field in `pyproject.toml`. Iterates over sibling project directories, extracts the first line of prose from each README, and updates both targets when they differ.

The description of each project comes from the rule of [`description show`](#command-description-show).

Each target is synchronized independently. A missing `pyproject.toml` or absent `description` field causes the pyproject target to be skipped for that project without affecting the GitHub target.

**Inputs**:

- Positional argument(s) (optional): Path(s) to project directories to synchronize. If omitted, the command discovers all sibling directories of the current working directory that contain both a `README.md` and a `.git` directory. The command takes no `--root`: it acts on several projects, and each path is read from the current folder.

- `--dry-run` (optional, default=False): Preview the changes that would be made without updating any GitHub repository descriptions.

**Outputs**:

- Exit codes:

| Code | Condition                                        |
| ---- | ------------------------------------------------ |
| 0    | All descriptions synchronized successfully       |
| 1    | One or more projects failed (skipped or errored) |
| 2    | No project directory found                       |

- Diagnostic messages for each project and target, written to stderr. Each line includes the project name and the target (`[github]` or `[pyproject]`):

| Prefix  | Meaning                                                  |
| ------- | -------------------------------------------------------- |
| `[OK]`  | Target description already matches the README            |
| `[SET]` | Target description updated to match the README           |
| `[DRY]` | Dry-run preview of the change                            |
| `[SKIP]`| Target skipped (no remote, no pyproject.toml, or error)  |
| `[ERR]` | Update failed (GitHub API error or file write error)     |

**Side Effects**:

- Updates the "description" field of the GitHub repository via `gh repo edit`. The change is immediately visible on the repository's GitHub page.
- Rewrites the `description = "..."` line in `pyproject.toml` in place, preserving all other file content.

**Dependencies**:

- Requires the GitHub CLI (`gh`) to be installed and authenticated (`gh auth login`).
- Each project directory must have a git remote named `origin` pointing to a GitHub repository.

## Command: `rename`

**Description**: Rename a project in its named places -- folder, GitHub repository, VS Code workspaces, conda environment, distribution name, package folder, imports, dependency entries of the affected projects and submodule URLs -- and list every other mention of the old name without replacing it. Each stage plans before executing. `--dry-run` previews the full plan without applying any mutation.

The pointers and the identifiers held by records and configurations are renamed by `anagraphe repository rename`, a separate command. Both commands name the renamed repository by its folder, so either runs first.

**Pipeline stages** (executed in order):

| #   | Stage      | Action                                                                     |
| --- | ---------- | -------------------------------------------------------------------------- |
| 1   | validate   | Check that the folder exists, that the target does not, and that the paths changed by the stages hold no uncommitted change |
| 2   | filesystem | Rename the folder; a submodule folder is moved by `git mv` in its superproject |
| 3   | git-remote | Rename the GitHub repository of the `origin` remote and update the remote (skippable) |
| 4   | workspaces | Rename the workspace file, and rewrite the folder paths of `.code-workspace` files |
| 5   | conda      | Rename the conda environment and the `name` of its environment file (skippable) |
| 6   | package    | Rename the distribution name, the entry points, the package folder and the imports of the project |
| 7   | dependents | Rewrite the dependency entries and the imports of the affected projects    |
| 8   | submodules | Rewrite the `.gitmodules` URLs naming the old remote, and sync them        |
| 9   | mentions   | List every other mention of the old name, without replacing it            |
| 10  | commit     | Commit the changed paths by name, once per repository, and optionally push (skippable) |

**Inputs**:

- `OLD_NAME` (positional, required): Current project name.

- `NEW_NAME` (positional, required): Target project name.

- `-r`, `--root PATH` (optional): Path to the project directory. Defaults to the folder named by the environment variable `ARCHITEKTA_ROOT`, else to the current folder. Architekta has no configuration file, so the command does not search the ancestors of the current folder.

- `--affected-path PATH` (optional, repeatable): Path to a project that depends on the renamed project. The pipeline rewrites its dependency entries in `pyproject.toml` and in conda environment files, its imports and its submodule URLs, and lists its other mentions. Repeat the flag for multiple projects: `--affected-path ../a --affected-path ../b`.

- `--alias NAME` (optional, repeatable): Former project name whose mentions are listed alongside those of the current one. When the distribution name is an alias, it is renamed. Repeat for multiple aliases: `--alias old-alias-1 --alias old-alias-2`.

- `--github-owner OWNER` (optional): GitHub owner/organization. Auto-detected from the `origin` git remote when omitted, together with the repository. Pass explicitly when the remote is unavailable or points to a fork.

- `--conda-env NAME` (optional): Current conda environment name. Required only when the environment name differs from the project name. The pipeline derives the new environment name by replacing the old project name within the value.

- `--workspace-file FILENAME` (optional): VS Code workspace filename (e.g. `myproject.code-workspace`). The pipeline renames the file and updates references inside all `.code-workspace` files under the workspace root.

- `--dry-run` (optional, default=False): Plan all stages and print the full change report, the mentions included, without applying any mutation.

- `--yes` (optional, default=False): Answer yes to the confirmation. A rename changes the files of the researcher, so the command asks for a confirmation on a terminal; without a terminal and without `--yes`, it stops with status 2. `--dry-run` needs no confirmation.

- `--push` (optional, default=False): Push commits in all affected repositories after the commit stage.

Options may be written before, between or after the two names. An unknown option or an extra argument is a usage error.

- `--skip STAGE` (optional, repeatable): Skip a named stage. Only skippable stages (`git-remote`, `conda`, `commit`) can be skipped: `--skip conda --skip commit`.

- `--no-commit` (optional, default=False): Shorthand for `--skip commit`. Execute all stages except the final commit.

- `--verbose` (optional, default=False): Print each file modification and path rename as the pipeline executes. The mentions are printed with or without this option.

**Outputs**:

- Exit codes:

| Code | Condition                                                    |
| ---- | ------------------------------------------------------------ |
| 0    | All stages completed successfully                            |
| 1    | Pipeline error or validation failure, or confirmation declined |
| 2    | Usage error, or no terminal and no `--yes`                   |

- Per-stage diagnostic messages written to stderr:

| Prefix  | Meaning                                 |
| ------- | --------------------------------------- |
| `[OK]`  | Stage completed with a change summary   |
| `[SKIP]`| Stage skipped (by user or precondition) |
| `[ERR]` | Stage failed                            |

**Side Effects**:

- Renames the project directory on the filesystem.
- Renames the GitHub repository via `gh api`.
- Renames the conda environment via `conda rename`.
- Edits the named places in the tracked files of the project and of the affected projects, and no other text.
- Creates one git commit per changed repository, of the changed paths only (unless `--no-commit` or `--skip commit`). A repository holding a changed submodule records its new commit.
- Pushes commits (when `--push` is passed).

**Dependencies**:

- Requires the GitHub CLI (`gh`) for stage 3 (git-remote).
- Requires `conda` for stage 5 (conda).
- The paths that the stages change must hold no uncommitted change. Other uncommitted changes are kept, and stay out of the commits.

## Command: `layout check`

**Description**: Check a repository against the layout of its consumer. The [layout guide](layout.md) states the format of the layout, the rules, the options and the exit statuses.

**Dependencies**:

- Requires the extra `layout`: `pip install "architekta[layout]"`.

## Command: `components check`

**Description**: Check the submodules, the copied components and the nested Git worktrees of a repository against a component policy. The [components guide](components.md) states the formats of the policy and of the registry, the rules, the options and the exit statuses.

**Dependencies**:

- Requires the extra `components`: `pip install "architekta[components]"`.
