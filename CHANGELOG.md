# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `architekta description show PATH` prints the description of a repository, the first line of prose of its README, and exits with 1 when the README holds none. A Stelion workspace runs it as a job to fill its registry, so the registry and GitHub show one description.
- The module `architekta.findings` holds the rule and finding models shared by the checks, and writes their findings log in the profile of Elenchos or as text lines. The writer of `elenchos-profile` builds the log in the canonical form of the profile, and refuses a finding whose rule its check does not declare.
- The extras `layout` and `components` install `elenchos-profile`, whose writer builds the findings log of each check.
- `architekta layout check` checks a repository against a layout of format `architekta:layout@1`, which its consumer declares. The command needs the extra `layout`. Architekta ships the layout `project` and the schema `layout.v1.schema.json`. The check is ported from `stelion layout check`, and keeps its rules, options and exit statuses.
- `architekta components check` checks the submodules, the copied components and the nested Git worktrees of a repository against a policy of format `architekta:component-policy@1`. The registry of each kind to which the policy gives the key `registry` takes the format `architekta:components@1`. The command needs the extra `components`. Architekta ships the schemas of both formats and the base schema of the registry.
- The schema registry `specs/schema-registry.yml` exports the formats `architekta:layout@1`, `architekta:component-policy@1` and `architekta:components@1` through Kleisis.
- The configuration of Kleisis declares Anagraphe as a dependency at v0.23.1, read for its registry alone: Anagraphe owns the keyword `x-path`, which marks the path fields of the schemas of components.

### Fixed

- The description of a repository skips an image badge `![...]`, as it skipped a linked badge. Before, when a README opened on such a badge, the badge became its description.
- `-v`/`--version` prints the version without a command. The option was not eager, so the command line stopped with "Missing command" and status 2.

### Changed

- `path/retired` reads the mentions of a file through `anagraphe-read`, and reports each mention that may name a retired path. `stelion layout check` searched the text of the file for the prefix instead. A mention counts by every path that the mention may name. Therefore `schemas/a.yml` written in a file of `utils/` names the retired `utils/schemas/`. Written at the root, `fold/old/a.md` no longer names the retired `old/`. The rule needs `anagraphe-read` 0.20.0 or later.
- Setuptools 77.0.3 or later builds Architekta: setuptools 76.1 refuses the SPDX string of `project.license`, and 77.0.3 accepts it. The environment file installs a release that builds it.
- **Breaking**: `architekta rename` edits the named places of the project name only, and lists every other mention of the old name without replacing it. The stages `self-refs` and `cross-refs`, which replaced the old name by text in every tracked file, are removed. The pointers and the identifiers held by records and configurations, such as logical targets and the keys of a resolution context, are renamed by `anagraphe repository rename`, a separate command that may run before or after the rename of Architekta.
- `architekta rename` gains three stages:
  - `package` renames the distribution name, the entry points, the package folder and the import statements of the renamed project;
  - `dependents` rewrites the dependency entries and the import statements of the affected projects;
  - `mentions` lists the free-text mentions of the old name, its folder, its remote, its distribution, its package and its aliases.
- `architekta rename` reads the GitHub repository from the `origin` remote of the renamed folder, where it formerly assumed the old name; the stage `git-remote` is skipped when the remote already bears the new name, and `--skip git-remote` skips it on request.
- `architekta rename` moves a folder checked out as a submodule with `git mv` in its superproject, and edits only the `url` of a `.gitmodules` entry naming the old remote.
- `architekta rename` refuses only uncommitted changes of the paths that it changes, and commits those paths by name, once per repository. An uncommitted change elsewhere, such as an edit by `anagraphe repository rename`, stays out of its commits.
- `architekta rename --alias` names a former name whose mentions are listed; it no longer replaces that name.

- The options of the command line follow the names shared by the tools of the workspace:
  - `architekta rename --path` becomes `--root`;
  - `architekta rename --workspace` becomes `--workspace-file`;
  - `architekta env install-editable --path` becomes `--package-dir`.

- `architekta rename` and `architekta env install-editable` take their project from `-r`/`--root`, else from the environment variable `ARCHITEKTA_ROOT`, else from the current folder.
- `architekta rename` is a plain command: its options may follow the two names, and an unknown trailing token is a usage error (status 2), where the command group printed its help and exited with status 0 without renaming anything.
- `architekta rename` asks for a confirmation on a terminal; `--yes` answers it, and without a terminal and without `--yes` the command stops with status 2. `--dry-run` asks nothing.
- `architekta env install-editable` reads `--package-dir` from the current folder, stops with status 2 (formerly 3) on an existing `.pth` file that differs, and leaves an identical one in place without `--force`.
- `architekta github sync-descriptions` exits with status 2 (formerly 1) when it finds no project.
- The subpackages `architekta.layout` and `architekta.components` are created empty, each with an extra of the same name. A test enforces three import boundaries:
  - neither subpackage imports the command groups `rename`, `env` and `github`;
  - only `layout` imports `anagraphe-read`;
  - `components` imports from `layout` only its declaration model.

### Removed

- The dependencies `grayskull`, `requests`, `packaging` and `rich`, which no module of the package imports.

- **Breaking**: the module `architekta.rename.patterns`, which replaced the old name by text; the model `SubmoduleRef`; the surfaces `self-refs` and `cross-refs`.

- The former names `rename --path`, `rename --workspace` and `env install-editable --path`, and the module `architekta.renamed_options` that resolved them. The former names are rejected.
