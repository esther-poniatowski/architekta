"""
The rules of the check of components, applied to one repository.

The check reads the kinds of folder of the layout that the policy names. A submodule belongs to
the first kind whose glob matches its path; a kind with a condition ``when`` never matches a
gitlink, which holds no tracked file. The components of a kind with a registry are the folders
of tracked files and the gitlinks that belong to the kind, outside the exclusions of the layout.

Constants
---------
RULES
    The catalogue of the check, in the order of its findings.

Functions
---------
check_components(policy, root) -> list[Finding]
    Check every rule of a policy on the repository at `root`.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
from typing import Iterator, Mapping

from ..findings import Finding, Rule
from ..layout.declaration import FolderKind, matching_kinds, within
from .contracts import ComponentsError
from .git import (
    GitError,
    changes,
    head,
    index_entries,
    submodule_sections,
    worktrees_below,
)
from .policy import INTACT, Policy, RegistryRule
from .registry import Entry, load_registry

UNDECLARED = Rule(
    "submodule/undeclared",
    "The index records a gitlink that no section of .gitmodules declares.",
)
NO_PATH = Rule("submodule/no-path", "A section of .gitmodules declares no path.")
DUPLICATE_PATH = Rule(
    "submodule/duplicate-path", "Several sections of .gitmodules declare one path."
)
NO_GITLINK = Rule(
    "submodule/no-gitlink",
    "A section of .gitmodules declares a path at which the index records no gitlink.",
)
KIND = Rule(
    "submodule/kind", "A submodule lies in no kind of folder that admits submodules."
)
CHECKOUT = Rule(
    "submodule/checkout",
    "The checkout of an intact submodule differs from its gitlink.",
)
DIRTY = Rule(
    "submodule/dirty",
    "The checkout of an intact submodule holds a tracked, staged or untracked change.",
)
UNREGISTERED = Rule(
    "component/unregistered", "A component has no entry in its registry."
)
MISSING = Rule("component/missing", "An entry of a registry has no component folder.")
MODE = Rule(
    "component/mode",
    "The mode of an entry contradicts the presence of a gitlink at its component.",
)
PATCH = Rule(
    "component/patch", "A patch file named by an entry of a registry is absent."
)
SHIPPED_DATA = Rule(
    "component/shipped-data",
    "A data file shipped with a component is absent, altered or larger than its limit.",
)
WORKTREE = Rule(
    "worktree/undeclared",
    "A nested Git worktree is neither a declared submodule nor in an exempt folder.",
)

RULES = (
    UNDECLARED,
    NO_PATH,
    DUPLICATE_PATH,
    NO_GITLINK,
    KIND,
    CHECKOUT,
    DIRTY,
    UNREGISTERED,
    MISSING,
    MODE,
    PATCH,
    SHIPPED_DATA,
    WORKTREE,
)
"""The catalogue of the check of components."""

GITMODULES = ".gitmodules"


def _folder(path: PurePosixPath) -> str:
    """
    Return the location of a folder, closing on ``/``.

    Examples
    --------
    >>> _folder(PurePosixPath("vendor/a"))
    'vendor/a/'
    """
    return f"{path.as_posix()}/"


def _changed(count: int) -> str:
    """
    Return a count of changed paths in words.

    Examples
    --------
    >>> _changed(1), _changed(3)
    ('1 changed path', '3 changed paths')
    """
    return f"{count} changed path{'' if count == 1 else 's'}"


class _Check:  # pylint: disable=too-few-public-methods
    """One run of the rules on one repository, which reads its index and its .gitmodules once."""

    def __init__(self, policy: Policy, root: Path) -> None:
        self.policy = policy
        self.root = root
        self.files, self.gitlinks = index_entries(root)
        self.sections = submodule_sections(root)
        self.declared: dict[PurePosixPath, str] = {}

    def run(self) -> list[Finding]:
        """Return every finding, rule by rule in the order of `RULES`, then by path."""
        found = [
            *self._declarations(),
            *self._submodules(),
            *self._components(),
            *self._worktrees(),
        ]
        order = {rule.identifier: index for index, rule in enumerate(RULES)}
        return sorted(
            found,
            key=lambda item: (
                order[item.rule.identifier],
                item.path,
                item.discriminator,
            ),
        )

    # --- Kinds of folder -------------------------------------------------------------------------

    def _kind_at(self, folder: PurePosixPath, gitlink: bool) -> FolderKind | None:
        """
        Return the kind of the layout that a folder belongs to, the first matching kind winning.

        A kind with a condition `when` does not match a gitlink. On a folder of tracked files, the
        check cannot read the condition, so it stops when a kind of the policy might follow.
        """
        matching = matching_kinds(folder, self.policy.layout.folders)
        for position, kind in enumerate(matching):
            if kind.when is None:
                return kind
            if gitlink:
                continue
            governed = [
                later.identifier
                for later in matching[position:]
                if later.identifier in self.policy.kinds
            ]
            if governed:
                raise ComponentsError(
                    f"the folder {_folder(folder)} matches the kind {kind.identifier}, whose"
                    f" condition `when` the check of components does not read, and the kind"
                    f" {governed[0]} of the policy"
                )
            return None
        return None

    # --- Declarations of .gitmodules -------------------------------------------------------------

    def _declarations(self) -> Iterator[Finding]:
        """Report the sections without path, the duplicate paths, and the unmatched gitlinks."""
        for name, variables in self.sections.items():
            if "path" not in variables:
                yield Finding(
                    NO_PATH, GITMODULES, name, f"the section {name} declares no path"
                )
                continue
            path = PurePosixPath(variables["path"])
            if path in self.declared:
                yield Finding(
                    DUPLICATE_PATH,
                    _folder(path),
                    name,
                    f"the section {name} declares the path of the section {self.declared[path]}",
                )
                continue
            self.declared[path] = name
        for path in sorted(set(self.gitlinks) - set(self.declared)):
            yield Finding(
                UNDECLARED,
                _folder(path),
                path.as_posix(),
                "the index records a gitlink that no section of .gitmodules declares",
            )
        for path, name in sorted(self.declared.items()):
            if path not in self.gitlinks:
                yield Finding(
                    NO_GITLINK,
                    _folder(path),
                    name,
                    f"the section {name} declares a path at which the index records no gitlink",
                )

    # --- Submodules ------------------------------------------------------------------------------

    def _submodules(self) -> Iterator[Finding]:
        """Report the submodules outside an admitting kind, and the intact ones that changed."""
        for path, name in sorted(self.declared.items()):
            kind = self._kind_at(path, gitlink=True)
            rules = self.policy.kinds.get(kind.identifier) if kind else None
            if kind is None or rules is None or rules.checkout is None:
                reason = (
                    "no kind of folder of the layout matches the path"
                    if kind is None
                    else f"the kind {kind.identifier} admits no submodule"
                )
                yield Finding(KIND, _folder(path), name, reason)
                continue
            checkout = self.root / path
            gitlink = self.gitlinks.get(path)
            if (
                rules.checkout != INTACT
                or gitlink is None
                or not (checkout / ".git").exists()
            ):
                continue
            yield from self._intact(path, name, gitlink)

    def _intact(
        self, path: PurePosixPath, name: str, gitlink: str
    ) -> Iterator[Finding]:
        """Report an initialized submodule of an intact kind that moved or changed."""
        checkout = self.root / path
        try:
            current, count = head(checkout), changes(checkout)
        except GitError as error:
            raise ComponentsError(str(error)) from error
        if current != gitlink:
            yield Finding(
                CHECKOUT,
                _folder(path),
                name,
                f"the checkout is at {current[:12]}, the gitlink at {gitlink[:12]}",
            )
        if count:
            yield Finding(
                DIRTY, _folder(path), name, f"{_changed(count)} in the checkout"
            )

    # --- Components and their registries ---------------------------------------------------------

    def _members(self) -> dict[str, dict[str, bool]]:
        """Map each kind with a registry to its components, each with whether it is a gitlink."""
        tracked = {
            parent
            for path in self.files
            if not within(path, self.policy.layout.exclude)
            for parent in path.parents
            if parent != PurePosixPath(".")
        }
        links = {
            path
            for path in self.gitlinks
            if not within(path, self.policy.layout.exclude)
        }
        members: dict[str, dict[str, bool]] = {
            identifier: {}
            for identifier, rules in self.policy.kinds.items()
            if rules.registry is not None
        }
        for folder in sorted(tracked | links):
            kind = self._kind_at(folder, gitlink=folder in links)
            if kind is not None and kind.identifier in members:
                members[kind.identifier][folder.name] = folder in links
        return members

    def _components(self) -> Iterator[Finding]:
        """Compare the components of each kind with a registry against their registry."""
        for identifier, held in self._members().items():
            registry = self.policy.kinds[identifier].registry
            if registry is not None:
                yield from self._registered(registry, held)

    def _registered(
        self, registry: RegistryRule, held: Mapping[str, bool]
    ) -> Iterator[Finding]:
        """Report the findings of one registry against the components of its kind."""
        source = self.root / registry.path
        entries = load_registry(source) if source.is_file() else {}
        absent = "" if source.is_file() else ", which is absent"
        for name in sorted(set(held) - set(entries)):
            yield Finding(
                UNREGISTERED,
                _folder(registry.folder / name),
                name,
                f"no entry in the registry {registry.path}{absent}",
            )
        for name, entry in sorted(entries.items()):
            if name not in held:
                yield Finding(
                    MISSING,
                    registry.path.as_posix(),
                    name,
                    f"the entry {name} has no folder {_folder(registry.folder / name)}",
                )
            elif (entry.mode == "submodule") != held[name]:
                found = "no gitlink" if held[name] is False else "a gitlink"
                yield Finding(
                    MODE,
                    _folder(registry.folder / name),
                    name,
                    f"the entry names the mode {entry.mode}, and the index records {found} there",
                )
            yield from self._patches(registry, entry)
            yield from self._shipped(registry, entry)

    def _patches(self, registry: RegistryRule, entry: Entry) -> Iterator[Finding]:
        """Report the patch files of an entry that are absent."""
        for patch in entry.patches:
            location = PurePosixPath(os.path.normpath(registry.folder / patch))
            if not (self.root / location).is_file():
                yield Finding(
                    PATCH,
                    location.as_posix(),
                    entry.name,
                    f"named by the entry {entry.name}",
                )

    def _shipped(self, registry: RegistryRule, entry: Entry) -> Iterator[Finding]:
        """Report the shipped data files of an entry that are absent, altered or too large."""
        for item in entry.shipped_data:
            location = registry.folder / entry.name / item.path
            source = self.root / location
            if not source.is_file():
                problem = "absent"
            elif source.stat().st_size > registry.shipped_data_bytes:
                problem = "larger than the limit of shipped data"
            elif (
                source.stat().st_size != item.size
                or hashlib.sha256(source.read_bytes()).hexdigest() != item.sha256
            ):
                problem = "differs from its size or digest in the registry"
            else:
                continue
            yield Finding(SHIPPED_DATA, location.as_posix(), entry.name, problem)

    # --- Nested worktrees ------------------------------------------------------------------------

    def _worktrees(self) -> Iterator[Finding]:
        """Report the nested worktrees that no section declares, outside the exempt folders."""
        skipped = set(self.declared) | set(self.gitlinks)
        exempt = self.policy.worktree_exemptions
        for path in worktrees_below(
            self.root, lambda folder: folder in skipped or within(folder, exempt)
        ):
            yield Finding(
                WORKTREE,
                _folder(path),
                path.as_posix(),
                "a Git worktree that no section of .gitmodules declares, outside the exempt"
                " folders",
            )


def check_components(policy: Policy, root: Path) -> list[Finding]:
    """
    Check every rule of a policy on the repository at `root`.

    Parameters
    ----------
    policy : Policy
        The checked policy.
    root : Path
        The root of the repository.

    Returns
    -------
    list[Finding]
        The findings, rule by rule in the order of `RULES`, then by path.

    Raises
    ------
    ComponentsError
        If Git cannot read the index, the .gitmodules or the checkout of a submodule, a registry
        cannot be read or breaks its contract, or a kind with a condition `when` precedes a kind of
        the policy on a folder of tracked files.
    """
    try:
        return _Check(policy, root).run()
    except GitError as error:
        raise ComponentsError(str(error)) from error
