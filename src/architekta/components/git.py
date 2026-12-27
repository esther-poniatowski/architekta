"""
Reading of the Git state of a repository for the check of components.

A command run in another repository than the one of a Git hook, such as the checkout of a
submodule or a checked root whose ``.git`` is a file, drops the variables of the hook, which
``architekta.infrastructure.clean_environment`` names.

The submodules are read from the ``.gitmodules`` of the worktree with ``git config --file``
without ``--includes``: Git itself ignores an ``include`` in that file.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path, PurePosixPath
from typing import Callable

from ..infrastructure import clean_environment

GITLINK_MODE = "160000"
"""Mode of a gitlink in the index."""


class GitError(Exception):
    """A Git command that fails on a repository of the check."""


def run_git(root: Path, *args: str, nested: bool = False) -> str:
    """
    Run Git at a folder and return its standard output.

    The command drops the variables of a hook when `nested` is True or when the ``.git`` of the
    folder is a file, as in the checkout of a submodule.

    Raises
    ------
    GitError
        If Git exits with a non-zero status.
    """
    completed = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        check=False,
        env=clean_environment() if nested or (root / ".git").is_file() else None,
    )
    if completed.returncode:
        detail = completed.stderr.decode("utf-8", "replace").strip()
        raise GitError(f"git {' '.join(args)} at {root}: {detail or 'no diagnostic'}")
    return completed.stdout.decode("utf-8", "surrogateescape")


def index_entries(root: Path) -> tuple[list[PurePosixPath], dict[PurePosixPath, str]]:
    """
    Return the tracked files of a repository and the commit of each of its gitlinks.

    A folder without ``.git`` holds no gitlink, and each of its files counts as tracked.

    Raises
    ------
    GitError
        If Git cannot list the index.
    """
    if not (root / ".git").exists():
        names = sorted(
            PurePosixPath(path.relative_to(root).as_posix())
            for path in root.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(root).parts
        )
        return names, {}
    files: set[PurePosixPath] = set()
    links: dict[PurePosixPath, str] = {}
    for record in run_git(root, "ls-files", "--stage", "-z").split("\0"):
        if not record:
            continue
        metadata, name = record.split("\t", 1)
        mode, object_id, _stage = metadata.split()
        if mode == GITLINK_MODE:
            links[PurePosixPath(name)] = object_id
        else:
            files.add(PurePosixPath(name))
    return sorted(files), links


def submodule_sections(root: Path) -> dict[str, dict[str, str]]:
    """
    Return the variables of each section ``submodule`` of the ``.gitmodules`` of the worktree.

    The name of a section lies between the first and the last dot of a key, so that a name may hold
    a dot. A variable given twice keeps its last value, as Git reads it.

    Raises
    ------
    GitError
        If Git refuses the file.
    """
    source = root / ".gitmodules"
    if not source.is_file():
        return {}
    listing = run_git(root, "config", "--file", str(source), "--list", "-z")
    sections: dict[str, dict[str, str]] = {}
    for record in listing.split("\0"):
        key, _, value = record.partition("\n")
        first, last = key.find("."), key.rfind(".")
        if not key.startswith("submodule.") or first == last:
            continue
        sections.setdefault(key[first + 1 : last], {})[key[last + 1 :]] = value
    return sections


def head(checkout: Path) -> str:
    """Return the commit checked out in the worktree of a submodule."""
    return run_git(checkout, "rev-parse", "HEAD", nested=True).strip()


def changes(checkout: Path) -> int:
    """Return the number of tracked, staged and untracked changes in the worktree of a submodule."""
    status = run_git(
        checkout,
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
        "--ignore-submodules=none",
        nested=True,
    )
    return sum(1 for line in status.splitlines() if line)


def is_worktree(folder: Path) -> bool:
    """Return whether a folder is the top level of a Git worktree."""
    completed = subprocess.run(
        ["git", "-C", str(folder), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
        env=clean_environment(),
    )
    if completed.returncode:
        return False
    return Path(completed.stdout.strip()).resolve() == folder.resolve()


def worktrees_below(
    root: Path, pruned: Callable[[PurePosixPath], bool]
) -> list[PurePosixPath]:
    """
    Return the Git worktrees nested below a root, outside the pruned folders.

    The walk enters no pruned folder and no worktree that it finds, so that the folders below them
    are not reported.

    Parameters
    ----------
    root : Path
        The root of the repository.
    pruned : Callable[[PurePosixPath], bool]
        Whether a folder, relative to the root, is left out of the walk.
    """
    found: list[PurePosixPath] = []
    for current, folders, names in os.walk(root):
        relative = PurePosixPath(Path(current).relative_to(root).as_posix())
        if relative != PurePosixPath(".") and (".git" in folders or ".git" in names):
            if is_worktree(Path(current)):
                found.append(relative)
                folders[:] = []
                continue
        folders[:] = sorted(
            name for name in folders if name != ".git" and not pruned(relative / name)
        )
    return sorted(found)
