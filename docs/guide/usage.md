# Usage

## Invocation

Architekta registers two entry points: `architekta` and the short alias `arkt`. Both invoke the same CLI application.

```sh
architekta [COMMAND] [OPTIONS]
arkt [COMMAND] [OPTIONS]
```

The package can also run as a Python module:

```sh
python -m architekta [COMMAND] [OPTIONS]
```

## Global Options

`--version` / `-v` prints the installed version and exits:

```sh
architekta --version
```

`info` prints version, platform, and Python diagnostics:

```sh
architekta info
```

## Commands

### Installing Packages in Editable Mode

`env install-editable` creates `.pth` files in the active conda environment's `site-packages` directory, adding package source directories to the Python import path without building wheels or source distributions.

Install all packages found under `src/`:

```sh
architekta env install-editable --all
```

Install a single package by name (resolved relative to `src/`):

```sh
architekta env install-editable my_package
```

Install the packages of another project, named by `--root` or by the environment variable `ARCHITEKTA_ROOT`:

```sh
architekta env install-editable --all --root ~/projects/my-project
```

Install from an arbitrary directory, read from the current folder:

```sh
architekta env install-editable --package-dir ./libs/my_package
```

Preview the paths that would be written without modifying the environment:

```sh
architekta env install-editable --all --dry-run
```

Target a conda environment other than the currently active one:

```sh
architekta env install-editable --all --env myenv
```

Overwrite an existing `.pth` file (skipped by default):

```sh
architekta env install-editable my_package --force
```

Include the `tests/` directory alongside the package in the `.pth` file:

```sh
architekta env install-editable my_package --include-tests
```

### Showing the Description of a Repository

`description show` prints the description of a repository: the first line of prose of its `README.md`. Every surface that shows the description takes it from this rule, such as the GitHub page, the field `description` of `pyproject.toml`, and the registry of a Stelion workspace through a job.

```sh
architekta description show ./project-a
```

### Synchronizing GitHub Descriptions

`github sync-descriptions` takes the description of each project from the rule of `description show`, and propagates the description to two targets: the GitHub repository description and the `description` field in `pyproject.toml`.

Synchronize all sibling project directories:

```sh
architekta github sync-descriptions
```

Preview changes without applying them:

```sh
architekta github sync-descriptions --dry-run
```

Synchronize specific project directories:

```sh
architekta github sync-descriptions ./project-a ./project-b
```

### Renaming a Project

`rename` changes the named places of a project name: the folder, the GitHub remote, the VS Code workspaces, the conda environment, the distribution name, the package folder, the imports, the dependency entries of the affected projects and the submodule URLs. All stages plan before executing, and `--dry-run` previews the full plan without applying any mutation.

Every other occurrence of the old name is a free-text mention, such as a title in a README, a comment or a string naming a module. The command lists each mention with its file and its line, and replaces none of them.

The pointers and the identifiers held by records and configurations, such as logical targets and the keys of a resolution context, are renamed by `anagraphe repository rename`. That command of Anagraphe and `architekta rename` are independent: each names the renamed repository by its folder, so either runs first. Architekta commits its own edits, one commit per repository, and leaves the uncommitted edits of the other command out of its commits.

Preview a rename:

```sh
architekta rename old-name new-name --dry-run
```

Execute the rename from a specific project directory:

```sh
architekta rename old-name new-name --root /path/to/project
```

A rename changes the files of the project, so the command asks for a confirmation on a terminal. `--yes` answers it, for example in a script; without a terminal and without `--yes`, the command stops with status 2:

```sh
architekta rename old-name new-name --yes
```

Rewrite the dependency entries, the imports and the submodule URLs of the projects that depend on the renamed project:

```sh
architekta rename old-name new-name \
  --affected-path ../sibling-a \
  --affected-path ../sibling-b
```

List the mentions of a former name alongside those of the current one:

```sh
architekta rename old-name new-name --alias former-name
```

Override the auto-detected GitHub owner:

```sh
architekta rename old-name new-name --github-owner my-org
```

Specify the conda environment name (when different from the project name):

```sh
architekta rename old-name new-name --conda-env old-name-dev
```

Rename the VS Code workspace file along with the project:

```sh
architekta rename old-name new-name --workspace-file old-name.code-workspace
```

Skip the conda environment rename stage:

```sh
architekta rename old-name new-name --skip conda
```

Skip the rename of the GitHub repository, for example when the remote is renamed by another means:

```sh
architekta rename old-name new-name --skip git-remote
```

Rename without creating commits:

```sh
architekta rename old-name new-name --no-commit
```

Rename, commit, and push in one invocation:

```sh
architekta rename old-name new-name --push
```

Print each folder rename and each file modification during execution:

```sh
architekta rename old-name new-name --verbose
```

## Application Programming Interface

The same operations can be called as library functions.

```python
from architekta import info

print(info())
# architekta 0.0.0 | Platform: Darwin Python 3.12.8
```

Plan an editable install without writing to disk:

```python
from pathlib import Path

from architekta.env.operations import EditableInstallRequest, plan_editable_install
from architekta.env.utils import get_site_packages

request = EditableInstallRequest(
    workspace_root=Path.cwd(),
    site_packages=get_site_packages(),
    package_names=("my_package",),
    use_all=False,
    custom_path=None,
    include_tests=False,
    force=False,
)
result = plan_editable_install(request)

for plan in result.plans:
    print(plan.pth_file, plan.lines)
```

## Next Steps

- [CLI Reference](cli-reference.md) -- Full option and exit code documentation.
- [Configuration](configuration.md) -- Environment variables and tool configuration.
