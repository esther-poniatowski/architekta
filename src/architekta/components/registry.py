"""
Reading of a registry of components, the format ``architekta:components@1``.

A registry records one entry per component of a folder: how the repository holds the component,
as a submodule or as a copy, the patch files of its local changes, and the data files shipped
by its author. The check reads only these fields; the others inform a reader of the registry.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .contracts import REGISTRY_CONTRACT, ComponentsError, schema_errors


@dataclass(frozen=True)
class ShippedFile:
    """A data file shipped with a copied component: its path in the component, digest and size."""

    path: str
    sha256: str
    size: int


@dataclass(frozen=True)
class Entry:
    """
    The entry of one component in its registry.

    Attributes
    ----------
    name : str
        The folder of the component, in the folder of the registry.
    mode : str
        ``submodule`` or ``copy``.
    patches : tuple[str, ...]
        The patch files, by paths relative to the folder of the registry.
    shipped_data : tuple[ShippedFile, ...]
        The data files that the author ships with a copy.
    """

    name: str
    mode: str
    patches: tuple[str, ...] = ()
    shipped_data: tuple[ShippedFile, ...] = ()


def load_registry(path: Path) -> dict[str, Entry]:
    """
    Read a registry and check it against its contract.

    Parameters
    ----------
    path : Path
        The YAML file of the registry.

    Returns
    -------
    dict[str, Entry]
        The entries by name, in the order of the file.

    Raises
    ------
    ComponentsError
        If the file cannot be read, breaks the contract, or holds two entries of one name.
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ComponentsError(
            f"{path}: the registry cannot be read: {error}"
        ) from error
    errors = schema_errors(data, REGISTRY_CONTRACT)
    if errors:
        raise ComponentsError(f"{path}: {errors[0]}")
    entries: dict[str, Entry] = {}
    for item in data["components"]:
        if item["name"] in entries:
            raise ComponentsError(
                f"{path}: two entries name the component {item['name']}"
            )
        entries[item["name"]] = Entry(
            item["name"],
            item["mode"],
            tuple(item.get("patches", ())),
            tuple(
                ShippedFile(shipped["path"], shipped["sha256"], shipped["bytes"])
                for shipped in item.get("shipped_data", ())
            ),
        )
    return entries
