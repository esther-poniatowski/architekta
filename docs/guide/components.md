# Repository components

The command `architekta components check` checks the components of one repository against a component policy: its submodules, the code copied from other repositories, and the Git worktrees nested in it. The policy names the layout of the repository and gives rules to some of its kinds of folder.

This guide assumes two subjects:

- the [layout format](layout.md): a layout assigns a kind to each folder by globs, by the key `when` and by the key `exclude`;
- Git submodules, and the file `.gitmodules` that declares them.

## Scope of the check

A *component* is code that a repository holds without authoring it. The repository holds each component in one of two modes:

- a *submodule*: a section of `.gitmodules` declares its path, the index records its commit as a gitlink, and its checkout is a repository of its own;
- a *copy*: the repository tracks the files of the component as its own files.

The check tests four properties of the repository:

- a section of `.gitmodules` declares each submodule, the index records its gitlink, and the policy gives its kind the key `checkout`;
- each initialized submodule of an `intact` kind has its checkout at its gitlink, without change;
- the registry of each kind records every component of the kind, with its patches and its shipped data;
- every Git worktree nested in the repository lies at a declared path, at a gitlink or in an exempt folder.

The [policy](#policy) gives each kind its key `checkout` and its registry, and names the exempt folders. The rules on submodules read each declared path of `.gitmodules`, with or without its gitlink and its checkout.

The layout assigns each folder its first matching kind, as in the layout check. Unlike the layout check, this check does not evaluate the key `when`. A kind with the key `when` never matches a submodule, since a gitlink holds no tracked file. For the rules, the components of a kind with a registry are its folders of tracked files and its gitlinks. The paths listed under the key `exclude` of the layout hold no component. The key `exclude` of a kind removes a folder from that kind alone. A submodule at an excluded path is still checked by the rules on submodules.

## Policy

A policy is a YAML file of format `architekta:component-policy@1`, published as the [schema of the policy](../../src/architekta/schemas/component-policy.v1.schema.yaml). The [schema registry](../../specs/schema-registry.yml) exports this contract through Kleisis. Besides its key `_schema`, a policy may hold each of the keys below:

| Key | Declares |
| --- | --- |
| `extends` | the policy that this policy completes, by a path relative to this file |
| `layout` | the layout whose kinds the policy names, by a path relative to this file; the policy or a policy that it extends must name one |
| `kinds` | the rules of each kind that holds components, keyed by the identifier of the kind in the layout |
| `worktree_exemptions` | the globs of the exempt folders, in the glob dialect of the layout: the search for undeclared worktrees enters no exempt folder |

The rules of a kind take at least one of two keys:

| Key | Declares |
| --- | --- |
| `checkout` | whether the kind admits submodules: `intact` requires each initialized checkout to equal its gitlink and to hold no change; `free` admits any checkout; a kind that omits the key excludes every submodule |
| `registry` | two required keys: `file`, the file name of the registry of the kind; `shipped_data_mib`, the positive size limit in mebibytes of each data file shipped with a copy |

A kind with a registry must match the subfolders of one folder named without wildcard, by a glob such as `vendor/*`. The registry lies in that folder. Each kind named by the policy must appear in its layout.

The policy below admits intact submodules and copies under `vendor/`, and extends the shared policy `components-common.yml`:

```yaml
_schema: architekta:component-policy@1
extends: components-common.yml
layout: project-layout.yml
kinds:
  code-component:
    checkout: intact
    registry: {file: METADATA.yml, shipped_data_mib: 10}
```

The shared policy exempts the folders that hold scratch clones and deployment worktrees:

```yaml
_schema: architekta:component-policy@1
worktree_exemptions: [.agent-work, 'artifacts/**/deploy']
```

A policy merges over the policy named by its key `extends`, by the rules of the layout format:

- two mappings merge key by key;
- two lists of names merge into their union;
- a scalar of the extending policy replaces the scalar of the base.

The schema and the merge constrain each policy of a chain:

- each file satisfies the schema alone, before the merge, so each file holds its own key `_schema`;
- the merge removes no key, so an extending policy cannot remove a kind, a rule or an exempt folder of its base;
- each kind named by a shared policy must appear in the layout of every repository that extends the shared policy.

As a result, each repository of a workspace may name its own layout and kinds, while one shared policy exempts the same folders in all of them.

## Registry

A registry is a YAML file of format `architekta:components@1`. Its key `components` lists one entry per component of the kind. The [bound contract](../../src/architekta/schemas/components.v1.schema.yaml) fixes the key `_schema` and composes the [base schema](../../src/architekta/schemas/components.v1.base.schema.yaml). To narrow a field, such as `licence`, a consumer composes the base schema in a contract of its own. The check itself validates each registry against the bound contract.

An entry holds these fields:

| Field | Holds |
| --- | --- |
| `name` | the folder of the component, in the folder of the registry, in lower-case letters and digits separated by `-`, `_` or `.`; required |
| `owner` | the authors or the organization that own the code; required |
| `licence` | an SPDX identifier, `none` when the copy holds no licence, or `undetermined`; required |
| `upstream` | the URL of the upstream repository, or null when none is known; required |
| `version` | the released version, or null |
| `commit` | the upstream commit of a copy, in 7 to 40 lower-case hexadecimal digits, or null when it cannot be identified |
| `base` | `exact` when the version or commit is the base of the copy, `nearest` when the base cannot be identified and the version or commit names the nearest public version, `undetermined` when no public version is known; `exact` by default |
| `mode` | `submodule` or `copy`; required |
| `received` | the date on which the repository received the component, written as year, month and day, such as `2026-11-08`; required |
| `patches` | the patch files of the local changes, by paths relative to the folder of the registry |
| `nested` | the copies of other components nested in the component, each with the required fields `path` and `component` and the field `differs` |
| `shipped_data` | the data files that the author ships with a copy, each with its path in the component, its SHA-256 digest and its size in bytes |
| `redundant_copies` | the former copies of the component that the repository deleted, each with its path and the commit that it equalled |

An entry of mode `submodule` omits `commit` and `shipped_data`. The gitlink already records the commit of a submodule, and the history of the repository holds none of its files. The contract validates every field, and the rules read four of them: `name`, `mode`, `patches` and `shipped_data`.

The registry below records one copy with a patch and a shipped data file, and one submodule:

```yaml
_schema: architekta:components@1
components:
  - name: solver
    owner: Example Lab
    licence: MIT
    upstream: https://example.org/solver
    commit: 1a2b3c4
    mode: copy
    received: 2026-11-08
    patches: [patches/solver/local-path.patch]
    shipped_data:
      - {path: data/grid.json, sha256: 0f4c2a6b9d1e3f5a7c8b0d2e4f6a8c0b1d3e5f7a9c1b3d5e7f9a1c3b5d7e9f1a, bytes: 2048}
  - {name: mesh, owner: Example Lab, licence: BSD-3-Clause, upstream: https://example.org/mesh, mode: submodule, received: 2026-11-08}
```

The patch files of this registry lie in `vendor/patches/`. The glob `vendor/*` also matches this folder, so the kind `code-component` of the layout holds `exclude: [vendor/patches]`.

## Rules

Every finding has the level `error`. Its resource is the path of a file, or of a folder ending with `/`. The path starts at the root of the repository, or at the folder of `--report-from`.

| Identifier | Case |
| --- | --- |
| `submodule/undeclared` | the index records a gitlink that no section of `.gitmodules` declares |
| `submodule/no-path` | a section of `.gitmodules` declares no path; the finding lies at `.gitmodules` and names the section |
| `submodule/duplicate-path` | a second section of `.gitmodules` declares the path of an earlier section |
| `submodule/no-gitlink` | a section of `.gitmodules` declares a path at which the index records no gitlink |
| `submodule/kind` | the first kind without the key `when` that matches the path of a submodule is absent, or receives no `checkout` from the policy |
| `submodule/checkout` | the checkout of a submodule of an `intact` kind is at another commit than its gitlink |
| `submodule/dirty` | the checkout of a submodule of an `intact` kind holds a tracked, staged or untracked change |
| `component/unregistered` | a component of a kind has no entry in the registry of the kind |
| `component/missing` | the name of an entry matches none of the components of the kind, its folders of tracked files and its gitlinks; the finding lies at the registry and names the entry |
| `component/mode` | an entry of mode `submodule` lies at a folder without gitlink, or an entry of mode `copy` at a gitlink |
| `component/patch` | a patch file that an entry names is absent |
| `component/shipped-data` | a data file shipped with a component is absent, differs from its recorded size or digest, or exceeds the limit of its kind |
| `worktree/undeclared` | a Git worktree nested in the repository lies outside the declared paths, the gitlinks and the exempt folders |

The two rules on the checkout skip a submodule that lacks a checkout or a gitlink. An entry under `component/missing` still yields its findings under `component/patch` and `component/shipped-data`. The rule `submodule/dirty` also counts a change in a submodule nested in the checkout, even under a setting `ignore` of that nested submodule. When the registry of a kind is absent, the check reports each component of the kind under `component/unregistered`.

The search for nested worktrees skips declared submodules, gitlinks, exempt folders and the worktrees already found. The search tests each folder that holds an entry `.git`. A tested folder counts as a worktree only when Git reads it as the top level of a worktree.

## Command

The commands below show three uses of the check:

```sh
# Check the repository at the current folder.
architekta components check --policy specs/components.yml
# Write the findings to a log in the format SARIF.
architekta components check --policy specs/components.yml --format sarif --output build/components.sarif
# Check a member repository from the root of the composing repository.
architekta components check --policy specs/project-components.yml --root projects/a-project --report-from .
```

The option `--policy` (`-p`) names the policy. The root is the folder named by `--root` (`-r`), else by the environment variable `ARCHITEKTA_ROOT`, else the current folder. The paths of `--policy`, `--root` and `--report-from` are read from the current folder, not from the root. The option `--format` takes `text`, the default, or `sarif`. The format `text` writes one line `<path>: <rule>: <message>` per finding, then the count of findings. The format `sarif` writes a findings log in the profile of the gate Elenchos. The option `--output` (`-o`) names a file for the report, and the command creates the folders of that file. Without the option, the command writes the report to standard output. The option `--report-from` names a folder that holds the root. The report states each path from that folder, as the [layout check](layout.md) does.

The exit status takes three values:

- 0: the check reports no finding;
- 1: the check reports at least one finding;
- 2: the check stops without a result.

The check stops if:

- the option `--format` names a format other than `text` and `sarif`;
- the extra `components` is not installed;
- a policy or a registry cannot be read or breaks its schema;
- the layout cannot be loaded;
- the chain of policies loops, or names no layout;
- the policy names a kind absent from its layout, or gives a registry to a kind whose glob does not match the subfolders of one folder named without wildcard;
- a registry names one component twice;
- Git cannot list the index, refuses `.gitmodules`, or cannot read the checkout of a submodule;
- a folder of tracked files, outside the key `exclude` of the layout, first matches a kind with the key `when`, and the policy names that kind or a later matching kind;
- the root is not a folder;
- the folder of `--report-from` does not hold the root.

A stopped check writes its cause in the report: the line `architekta: <cause>` in the format `text`, or a failed run in the format `sarif`. The command writes the cause of two stops to standard error, without a report: an unknown format and a missing extra. The command needs `jsonschema`, installed by the extra `components`: `pip install "architekta[components]"`.

## Git state and hooks

The check handles six variables that bind Git to one repository. A Git hook may export any of them:

- `GIT_DIR`, `GIT_INDEX_FILE` and `GIT_WORK_TREE`;
- `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY` and `GIT_ALTERNATE_OBJECT_DIRECTORIES`.

The check drops these variables from every Git command in the checkout of a submodule. The search for worktrees also drops them when it tests a folder. The check also drops them at a root whose `.git` is a file, such as a submodule checked by a hook of the composing repository. The check keeps the variables at a root whose `.git` is a folder. A hook of that repository prepares an index, and a check run by the hook must read that index.

The check reads `.gitmodules` from the worktree with `git config --file`, without following an `include`. Git also ignores `include` when it reads `.gitmodules` for its submodules. As a result, a section held only by an included file declares no submodule, and the check reports its gitlink under `submodule/undeclared`.

The check counts every file as tracked at a root that lacks `.git`. Such a root holds no gitlink. As a result, the check reports under `submodule/no-gitlink` each section of `.gitmodules` that declares a new path.
