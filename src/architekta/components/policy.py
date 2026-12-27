"""
Reading of a component policy, the format ``architekta:component-policy@1``.

A policy governs a class of repositories. It names the layout whose kinds of folder it refines,
and states for each kind that holds components whether the kind admits submodules, whether their
checkouts must stay intact, and where the registry of its components lies. A policy may complete
another policy, which it names under ``extends``; the two merge as layouts do.

Functions
---------
load_policy(path) -> Policy
    Read a policy, merge the policies that it extends, and load its layout.

Classes
-------
Policy, KindPolicy, RegistryRule
    The checked content of a policy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Mapping

import yaml

from ..layout.declaration import Layout, LayoutError, load_layout, merge
from .contracts import POLICY_CONTRACT, ComponentsError, schema_errors

POLICY_FORMAT = "architekta:component-policy@1"
"""Contract identifier of a component policy."""

MEBIBYTE = 1024 * 1024

INTACT = "intact"
"""Checkout rule of a kind whose submodules equal their gitlinks and hold no change."""


@dataclass(frozen=True)
class RegistryRule:
    """
    The registry of the components of a kind.

    Attributes
    ----------
    folder : PurePosixPath
        The folder that holds the folders of the kind and the registry, from the root.
    file : str
        The name of the registry in that folder.
    shipped_data_bytes : int
        The largest size of a data file shipped with a component.
    """

    folder: PurePosixPath
    file: str
    shipped_data_bytes: int

    @property
    def path(self) -> PurePosixPath:
        """The registry, from the root of the repository."""
        return self.folder / self.file


@dataclass(frozen=True)
class KindPolicy:
    """
    The rules of the policy on one kind of folder of the layout.

    Attributes
    ----------
    identifier : str
        The kind of folder.
    checkout : str | None
        ``intact`` or ``free`` when the kind admits submodules, None when it admits none.
    registry : RegistryRule | None
        The registry of the components of the kind, None when the kind has none.
    """

    identifier: str
    checkout: str | None = None
    registry: RegistryRule | None = None


@dataclass(frozen=True)
class Policy:
    """A checked policy, merged with the policies that it extends, and its loaded layout."""

    path: Path
    layout: Layout
    kinds: Mapping[str, KindPolicy] = field(default_factory=dict)
    worktree_exemptions: tuple[str, ...] = ()


def _read(path: Path) -> dict[str, Any]:
    """Read one policy file, check it against the contract, and resolve the paths that it names."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ComponentsError(f"{path}: the policy cannot be read: {error}") from error
    errors = schema_errors(raw, POLICY_CONTRACT)
    if errors:
        raise ComponentsError(f"{path}: {errors[0]}")
    data: dict[str, Any] = dict(raw)
    # Each file of a chain names its paths from its own folder, so they resolve before the merge.
    for key in ("layout", "extends"):
        if key in data:
            data[key] = str((path.parent / data[key]).resolve())
    return data


def _resolved(path: Path, seen: tuple[Path, ...] = ()) -> dict[str, Any]:
    """Read a policy and the chain of policies that it extends, merged from the base."""
    if path in seen:
        raise ComponentsError(f"{path}: the policy extends itself through {seen[-1]}")
    data = _read(path)
    parent = data.pop("extends", None)
    if parent is None:
        return data
    return merge(_resolved(Path(parent), (*seen, path)), data)


def _registry(identifier: str, match: str, entry: Mapping[str, Any]) -> RegistryRule:
    """Return the registry of a kind, whose glob must name the folders of one literal folder."""
    folder = match.strip("/").removesuffix("/*")
    if folder == match.strip("/") or not folder or "*" in folder or "?" in folder:
        raise ComponentsError(
            f"the kind {identifier} has a registry, so its glob must name the folders of one"
            f" folder, such as vendor/*, not {match}"
        )
    return RegistryRule(
        PurePosixPath(folder),
        entry["file"],
        int(entry["shipped_data_mib"] * MEBIBYTE),
    )


def load_policy(path: Path) -> Policy:
    """
    Read a policy, merge the policies that it extends, and load its layout.

    Parameters
    ----------
    path : Path
        The YAML file of the policy.

    Returns
    -------
    Policy
        The merged and checked policy.

    Raises
    ------
    ComponentsError
        If a file of the chain cannot be read or breaks the contract, the chain loops, the merged
        policy names no layout, the layout cannot be loaded, a kind of the policy is absent from
        the layout, or a kind with a registry has a glob other than ``<folder>/*``.
    """
    path = path.resolve()
    data = _resolved(path)
    if "layout" not in data:
        raise ComponentsError(
            f"{path}: the policy and the policies that it extends name no layout"
        )
    try:
        layout = load_layout(Path(data["layout"]), skeletons=False)
    except LayoutError as error:
        raise ComponentsError(
            f"{path}: the layout cannot be loaded: {error}"
        ) from error
    folders = {kind.identifier: kind for kind in layout.folders}
    kinds: dict[str, KindPolicy] = {}
    for identifier, entry in data.get("kinds", {}).items():
        if identifier not in folders:
            raise ComponentsError(
                f"{path}: the kind {identifier} is absent from the layout {data['layout']}"
            )
        try:
            registry = (
                _registry(identifier, folders[identifier].match, entry["registry"])
                if "registry" in entry
                else None
            )
        except ComponentsError as error:
            raise ComponentsError(f"{path}: {error}") from error
        kinds[identifier] = KindPolicy(identifier, entry.get("checkout"), registry)
    return Policy(path, layout, kinds, tuple(data.get("worktree_exemptions", ())))
