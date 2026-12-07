# Design: Cross-Surface Project Rename Pipeline

**Status**: Proposed; Architekta implements the stages of the pipeline that
[Rename Pipeline](#rename-pipeline) describes. The stages `self-refs` and `cross-refs`, which replaced the
old name by text in every tracked file, were replaced on 2026-12-07 by the stages `package`,
`dependents` and `mentions`: Architekta edits the named places of a project name only, and
`anagraphe repository rename` renames the pointers and the identifiers held by records and
configurations. Architekta implements no registry of this note.

---

## Problem Statement

A project in this ecosystem exists simultaneously across multiple surfaces that each encode
the project's name:

| Surface | Where the name appears | Example |
|---------|------------------------|---------|
| **Filesystem** | Local directory name | `work/research/geonexus/` |
| **Git** | Remote URL | `git@github.com:esther-poniatowski/geonexus.git` |
| **GitHub** | Repository name and description | `esther-poniatowski/geonexus` |
| **VS Code** | Workspace file name and folder entries | `geonexus.code-workspace`, `dev-repos.code-workspace` |
| **Obsidian** | Vault name (derived from directory name) | — |
| **Conda** | Environment name | `name: geonexus` in `environment.yml` |
| **Self-references** | Mentions within the project's own files | README, CLAUDE.md, docs, settings, comments |
| **Cross-references** | Mentions in other projects | `dependencies.yml`, `.gitmodules`, `environment.yml` pip paths, `pyproject.toml` optional deps, agent instructions |

Renaming a project requires propagating the new name consistently to every surface. The
March 2026 rename of `RS-ctx-dep-net` to `geonexus` required 30+ file edits across
8 repositories, a conda environment rename, submodule URL updates, and coordinated
commits and pushes. The operation was manual, error-prone, and took a full interactive
session.

### Root causes

1. **No machine-readable project registry.** Project identity (name, path, dependencies,
   integration mechanisms) is scattered across human-readable Markdown files
   (`dev/projects.md`, `dev/dependencies.md`, `dev/names.md`).
   These cannot be consumed by a rename pipeline.

2. **No canonical identity model.** There is no single declaration of "this project is
   called X, lives at Y, has conda env Z, and appears in these workspaces." Each surface
   encodes the name independently, with no shared schema.

3. **No propagation tool.** The ecosystem has tools for _within-project_ operations
   (ktisma for LaTeX builds, eutaxis for governance, architekta for environment and
   GitHub metadata) but no tool for _cross-project identity propagation_.

### Questions to address

1. What structured registry is needed to make project identity machine-readable?
2. What pipeline stages must a rename operation execute, and in what order?
3. What safety mechanisms prevent partial or inconsistent renames?

---

## Project Identity Model

Each project in the ecosystem has an **identity record** — the minimal set of fields that
a rename operation must inspect and potentially update.

```yaml
# Proposed schema for a single project identity record.
name: geonexus
path: work/research/geonexus          # Relative to a common root
github: esther-poniatowski/geonexus   # GitHub owner/repo
conda_env: geonexus                   # Conda environment name (null if none)
workspace: geonexus.code-workspace    # VS Code workspace file (null if none)
obsidian_vault: true                  # Whether the directory is an Obsidian vault
aliases:                              # Former names (for auditing stale references)
  - RS-ctx-dep-net
  - rs-ctx-dep-net
```

### Dependency edges

Each project may depend on or be depended upon by other projects. Each edge has an
**integration mechanism** that determines which files encode the dependency:

| Mechanism | Files that encode the project name |
|-----------|------------------------------------|
| `editable-pip` | `environment.yml` (pip `-e /path`), `pyproject.toml` (optional deps) |
| `git-submodule` | `.gitmodules` (URL + path), `vendor/` directory |
| `conda-channel` | `environment.yml` (package name) |

```yaml
# Proposed schema for a dependency edge.
dependent: geonexus
dependency: morpha
mechanism: editable-pip
```

---

## Registry Design

> **Note (2026).** The machine-readable project registry described below was intentionally
> **not** implemented in architekta. Cross-project ecosystem concerns (project topology,
> dependency edges, derived artifact generation) belong to stelion and scholia, which own
> workspace management and reference material, respectively. The rename pipeline in
> architekta therefore accepts project identity and affected projects via CLI flags
> (``--root``, ``--affected-path``, ``--alias``, ``--github-owner``, ``--conda-env``,
> ``--workspace-file``) rather than reading a registry. The sections that follow remain as
> historical design context; the implemented pipeline is described under
> **Rename Pipeline** with 9 stages (no registry stage).

### Requirements

1. **Single source of truth.** One file declares all project identities and dependency
   edges. Per-project Markdown files become derived artifacts, generated from the
   registry rather than maintained by hand.

2. **Machine-readable.** TOML or YAML, parseable without custom logic.

3. **Auditable.** The registry records former names (`aliases`) so that a post-rename
   audit can grep for stale references across the entire workspace tree.

4. **Extensible.** New surfaces (e.g., Docker image tags, CI workflow references) can be
   added as optional fields without breaking existing records.

### Proposed location and format

```
projects/dev/registry.toml
```

TOML is chosen over YAML for consistency with `pyproject.toml` and `.ktisma.toml`,
which are already established in the ecosystem.

### Proposed schema

```toml
# projects/dev/registry.toml

[meta]
root = "/Users/eresther/Documents/work"   # Common root for resolving relative paths

# ──────────────────────────────────────────────────────────────────────
# Project identity records
# ──────────────────────────────────────────────────────────────────────

[projects.geonexus]
path = "research/geonexus"
github = "esther-poniatowski/geonexus"
conda_env = "geonexus"
workspace = "geonexus.code-workspace"
obsidian_vault = true
aliases = ["RS-ctx-dep-net", "rs-ctx-dep-net"]

[projects.morpha]
path = "projects/morpha"
github = "esther-poniatowski/morpha"
aliases = []

[projects.meandra]
path = "projects/meandra"
github = "esther-poniatowski/meandra"
aliases = []

[projects.tessara]
path = "projects/tessara"
github = "esther-poniatowski/tessara"
aliases = []

[projects.eikon]
path = "projects/eikon"
github = "esther-poniatowski/eikon"
aliases = []

[projects.scholia]
path = "projects/scholia"
github = "esther-poniatowski/scholia"
aliases = []

[projects.ktisma]
path = "projects/ktisma"
github = "esther-poniatowski/ktisma"
aliases = []

[projects.eutaxis]
path = "projects/eutaxis"
github = "esther-poniatowski/eutaxis"
aliases = []

[projects.architekta]
path = "projects/architekta"
github = "esther-poniatowski/architekta"
conda_env = "architekta-env"
aliases = []

# ... (remaining projects: khimera, loretex, janux, keystone, glossa, stelion, dev, techne)

# ──────────────────────────────────────────────────────────────────────
# Dependency edges
# ──────────────────────────────────────────────────────────────────────

[[dependencies]]
dependent = "geonexus"
dependency = "morpha"
mechanism = "editable-pip"

[[dependencies]]
dependent = "geonexus"
dependency = "tessara"
mechanism = "editable-pip"

[[dependencies]]
dependent = "geonexus"
dependency = "meandra"
mechanism = "editable-pip"

[[dependencies]]
dependent = "geonexus"
dependency = "eikon"
mechanism = "editable-pip"

[[dependencies]]
dependent = "geonexus"
dependency = "scholia"
mechanism = "git-submodule"

[[dependencies]]
dependent = "geonexus"
dependency = "ktisma"
mechanism = "git-submodule"

[[dependencies]]
dependent = "geonexus"
dependency = "eutaxis"
mechanism = "git-submodule"

[[dependencies]]
dependent = "techne"
dependency = "scholia"
mechanism = "git-submodule"

# ... (remaining edges)
```

### Derived artifacts

The following files currently maintained by hand become _generated_ from the registry:

| Current file | Scope | Generated by |
|---|---|---|
| `dev/dependencies.md` | Ecosystem-wide dependency tables and paths | `architekta registry render --dependencies` |
| `dev/projects.md` | Project inventory | `architekta registry render --projects` |
| `dev/dependencies.yml` (by-dependency view) | Single-project dependent list | `stelion workspace sync` (auto-detected from `extra_scan_dirs`) |

This eliminates the consistency burden: after a rename, regenerating these files
from the updated registry produces correct output everywhere.

---

## Rename Pipeline

### Overview

The pipeline consists of ten ordered stages. Each stage edits the named places of the project
name, and only those; the stage `mentions` lists every other occurrence of the old name.

```
validate -> filesystem -> git-remote -> workspaces -> conda
         -> package -> dependents -> submodules -> mentions -> commit
```

The pipeline names the renamed project by its folder: its GitHub repository is read from the
`origin` remote of the folder, and its distribution from the `pyproject.toml` of the folder. The
pipeline reads no value that `anagraphe repository rename` changes, such as the identifier of the
repository, so the two commands run in either order.

### Stage details

#### Stage 1 — Validate

**Purpose.** Ensure the rename can succeed before any mutation occurs.

**Checks:**
- The old name exists in the registry.
- The new name does not collide with any existing project name or alias.
- The target filesystem path does not already exist.
- The target GitHub repository name is available (`gh api`).
- The target conda environment name is not already in use (`conda env list`).
- All dependent and dependency projects are reachable on the filesystem.
- The paths that the stages change hold no uncommitted change. An uncommitted change elsewhere, such
  as an edit by another command, is kept and stays out of the commits.

**Output.** A `RenamePlan` object listing every file, path, and surface that will be
modified. This plan is the input to all subsequent stages and to the `--dry-run` report.

#### Stage 2 — Filesystem

**Purpose.** Rename the local directory.

**Actions:**
- `mv <root>/<old_path> <root>/<new_path>`
- For a folder checked out as a submodule: `git mv <old_path> <new_path>` in its superproject,
  which also updates the `path` of `.gitmodules`.

**Constraints:**
- Must run before stages 3–8, which need the directory to exist at its new path.
- If the project is an Obsidian vault, the vault name is derived from the directory name
  and updates automatically.

#### Stage 3 — Git remote

**Purpose.** Rename the GitHub repository.

**Actions:**
- `gh api -X PATCH repos/<owner>/<old_name> -f name=<new_name>`
- Update the local git remote URL: `git remote set-url origin <new_url>`

**Constraints:**
- Requires the `gh` CLI to be authenticated with `repo` scope.
- Must run after Stage 2 (needs to `cd` into the renamed directory).

#### Stage 4 — Workspaces

**Purpose.** Update VS Code workspace files that reference the project.

**Actions:**
- Rename the project's own `.code-workspace` file given by `--workspace-file`.
- In every `.code-workspace` file under the parent folder of the project, rewrite the
  `folders[].path` entries that name the renamed folder. A `folders[].name` entry is a mention.

#### Stage 5 — Conda environment

**Purpose.** Rename the conda environment.

**Actions:**
- `conda rename -n <old_env> <new_env> --yes`
- Verify that editable pip installs survived the rename.

**Constraints:**
- Only runs if the project's identity record declares a `conda_env`.
- Must run after Stage 2 (the `environment.yml` at the new path must be accessible).

#### Stage 6 — Package

**Purpose.** Rename the distribution and the import package of the project.

**Actions:**
- In `pyproject.toml`, rewrite `[project].name` and the module of each entry point.
- `git mv src/<old_package> src/<new_package>`.
- Rewrite the absolute import statements of the tracked Python sources.

**Constraints:**
- Runs only when the distribution name is the old name or an alias.
- Each value is edited in place, and the file is parsed again; a value that also stands at another
  place leaves the file unchanged, with a warning.

#### Stage 7 — Dependents

**Purpose.** Rewrite the dependency entries and the imports of the affected projects.

**Actions:**
- In each tracked `pyproject.toml` and conda environment file of an affected project, rewrite the
  entries that name the renamed project by its distribution name, by the URL of its GitHub remote,
  or by a local path through its folder.
- Rewrite the absolute import statements of the tracked Python sources.

#### Stage 8 — Submodules

**Purpose.** Rewrite the submodule URLs that name the old remote.

**Actions:**
- In each affected project and in the superproject of the renamed folder,
  `git config -f .gitmodules submodule.<name>.url <new_url>`.
- `git submodule sync`

#### Stage 9 — Mentions

**Purpose.** List the free-text mentions of the old name, which no stage replaces.

**Actions:**
- In each tracked text file of the project and of the affected projects, list each line holding
  the old name, its folder, its remote, its distribution, its package or an alias, once the earlier
  stages have edited it.

**Constraints:**
- The pointers and the identifiers held by records and configurations appear among the mentions.
  `anagraphe repository rename` renames them, before or after this pipeline.

#### Stage 10 — Commit

**Purpose.** Create one commit per changed repository.

**Actions:**
- In each repository, commit the paths changed by the stages, by name:

  ```text
  chore: rename <old_name> to <new_name>
  ```

- A repository holding a changed submodule also records the new commit of that submodule.
- Optionally push all affected repositories (with `--push` flag).

**Constraints:**
- Nested repositories commit first.
- Do not push by default — require explicit opt-in.

---

## CLI Interface

### Primary command

```sh
architekta rename <old_name> <new_name> [OPTIONS]
```

### Options

| Flag | Description |
|------|-------------|
| `-r`, `--root <path>` | Path to the project directory (default: `ARCHITEKTA_ROOT`, else the current directory). |
| `--affected-path <path>` | Path to a project whose dependency entries, imports and submodules may name the renamed project. Repeatable. |
| `--alias <name>` | Former project name whose mentions are also listed. Repeatable. |
| `--github-owner <name>` | GitHub owner (auto-detected from git remote). |
| `--conda-env <name>` | Current conda environment name. |
| `--workspace-file <file>` | VS Code workspace filename. |
| `--dry-run` | Show the full `RenamePlan` without executing any mutations. |
| `--yes` | Answer the confirmation; required without a terminal, unless `--dry-run` is given. |
| `--push` | Push commits in all affected repositories after Stage 10. |
| `--skip <stage>` | Skip a specific stage (e.g., `--skip conda` if the project has no conda env). |
| `--no-commit` | Execute all stages but skip the final commit stage. |
| `--verbose` | Print each file modification as it occurs. |

### Auxiliary commands

Registry-related auxiliary commands (validate, render, audit) are **not** part of
architekta. Those responsibilities belong to stelion (workspace management) and
scholia (reference material). Post-rename auditing of stale references across the
ecosystem is performed via those tools.

---

## Safety Mechanisms

### Dry-run

`--dry-run` executes Stage 1 (Validate) in full and produces a human-readable report of
every planned mutation:

```
Rename: RS-ctx-dep-net → geonexus

Filesystem:
  mv  work/research/RS-ctx-dep-net → work/research/geonexus

GitHub:
  PATCH repos/esther-poniatowski/RS-ctx-dep-net → geonexus

Conda:
  rename env rs-ctx-dep → geonexus

Dependents (4 occurrences in 3 files):
  projects/morpha/pyproject.toml:12    'rs-ctx-dep-net<1' → 'geonexus<1'
  ...

Mentions (23 occurrences in 11 files, left unchanged):
  .claude/CLAUDE.md:13   'rs-ctx-dep'
  ...

Commits (one per changed repository):
  geonexus, morpha, ...
```

### Pre-mutation validation

Stage 1 must pass entirely before any mutation begins. If any check fails, the pipeline
aborts with a diagnostic message. No partial state is created.

### Uncommitted changes

The paths that the stages change must hold no uncommitted change before the pipeline writes any
file. The check ensures that the commits of Stage 10 contain only the edits of the rename. An
uncommitted change elsewhere, such as an edit by `anagraphe repository rename`, is kept.

### Staged file tracking

Each stage reports the paths that it changes. Stage 10 commits exactly these paths, by name, so
that no other change of the repository is committed.

### Post-rename audit

Post-rename auditing for stale references is performed externally via stelion and
scholia. Architekta's rename pipeline reports all file edits it made through the
`PipelineReport`, which callers can inspect to verify completeness. Any residual
matches (e.g., in binary files, git history, or external systems) are flagged by
the external audit tooling.

---

## Implementation Considerations

### Module structure

```text
src/architekta/
├── rename/
│   ├── __init__.py
│   ├── commands.py          # CLI entry point (typer)
│   ├── context.py           # RenameContext and build_rename_context
│   ├── models.py            # Value objects, stage/pipeline reports, stage constants
│   ├── pipeline.py          # Stage registry and orchestrator
│   ├── plan.py              # Backward-compatibility re-exports
│   ├── render.py            # Dry-run rendering
│   ├── stages.py            # Stage planners and executor
│   └── places.py            # Located edits of the named places, and the scan of mentions
└── ...
```

Cross-project identity concerns (project registry, dependency topology, derived
artifact generation) are **not** implemented here. Those belong to stelion
(workspace management) and scholia (reference material). Architekta's rename
command accepts project identity via CLI flags instead of reading a registry.

### Dependencies on existing architekta modules

- **`github/`**: The `gh` CLI wrapper for repository renaming (Stage 3) and description
  sync extend the existing `github` module.
- **`env/`**: The conda rename logic (Stage 5) extends the existing environment management
  module.

### External tool requirements

| Tool | Stage | Purpose |
|------|-------|---------|
| `gh` | 3 (Git remote) | GitHub API for repository rename |
| `conda` | 5 (Conda env) | Environment rename |
| `git` | 8 (Submodules), 10 (Commit) | Submodule sync, staging, committing, pushing |

### Ordering constraints

The topological order of stages is load-bearing:

- **Filesystem (2) before everything else**: All subsequent stages `cd` into or reference
  the new path.
- **Filesystem (2) before Submodules (8)**: `git mv` changes the `path` of `.gitmodules`
  first, and the URL is then set in the current file.
- **Mentions (9) after every editing stage**: the edited lines are read in their new form.
- **Commit (10) last**: every stage edits its files before the commit. Nested repositories
  commit before the repository that records their commit.

### Named places

Each named place is edited where its format locates it, never by replacing text across a file:
a quoted TOML value, a YAML list item, an import statement located by the Python parser, a
`path` value of a workspace file, a `.gitmodules` URL set by `git config`. A structured file is
parsed again after the edit, and an edit that changes another value leaves the file unchanged.

---

## Relationship to Existing Registries

### Migration path

The current human-maintained files in `dev/` contain the same information the registry
needs, but in Markdown. The migration path:

1. **Create `registry.toml`** by extracting data from `dev/projects.md`,
   `dev/dependencies.md`, and `dev/names.md`.
2. **Validate** the registry against the actual filesystem and GitHub state.
3. **Regenerate** `dependencies.yml` and `projects.yml`
   from the registry, diff against the originals, and verify equivalence.
4. **Switch maintenance** to the registry as the source of truth. The Markdown files
   become generated artifacts.

### Relationship to eutaxis

Eutaxis manages _within-project governance_ (agent instructions, note templates, audit
protocols). The registry manages _cross-project identity and topology_. These are
complementary: eutaxis consumes project identity from the registry to generate
project-specific governance files.

---

## See Also

- [ADR 2: CLI Commands](../adr/2-cli-commands.md) — architekta command structure, where
  `rename` and `registry` commands integrate
- `dev/dependencies.md` — current human-maintained dependency graph (to be generated)
- `dev/projects.md` — current human-maintained project inventory (to be generated)
- `dev/integration-policy.md` — governance for integration mechanisms (informs the
  `mechanism` field in dependency edges)
