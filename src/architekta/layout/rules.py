"""
The rules of a layout, checked on one repository.

The rules read the tracked files of the repository, and read the metadata, the references, the
mentions and the exemptions of its files through a `Reader`. The reader of a repository is
`architekta.layout.anagraphe.AnagrapheReader`, which reads them through the read package of
Anagraphe, since Anagraphe owns the metadata sources, the link syntaxes and the exemptions. The
exemptions apply only to the rules that judge the metadata or the links of a file: `kind/role`,
`role/area`, `role/name` and `link/direction`. The key `exclude` of a layout exempts a file from
every rule.

Functions
---------
check_layout(layout, root, reader) -> list[Finding]
    Check every rule of a layout on the repository at `root`.

Classes
-------
Reader
    The port through which the rules read the metadata, references, mentions and exemptions.
"""

import importlib.resources
import re
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any, Iterator, Mapping, Protocol, Sequence

from ..findings import Finding, Rule
from ..infrastructure import clean_environment
from .declaration import (
    FileKind,
    FolderKind,
    Layout,
    LayoutError,
    glob_regex,
    matching_kinds,
    within,
)

MISSING_KIND = Rule(
    "folder/missing-kind", "A folder lacks a kind of file that its kind requires."
)
KIND_PLACEMENT = Rule(
    "kind/placement", "A file of a kind sits in a folder whose kind may not hold it."
)
KIND_ROLE = Rule("kind/role", "A file of a kind declares another role than its kind.")
KIND_SECTIONS = Rule(
    "kind/sections", "The level-2 headings of a file do not follow its skeleton."
)
ROLE_AREA = Rule("role/area", "A file declares a role that its area does not admit.")
ROLE_NAME = Rule(
    "role/name",
    "A file declares a role that its name does not admit, or a role reserved for another name.",
)
LINK_DIRECTION = Rule(
    "link/direction", "A file links into an area that its area may not link into."
)
RETIRED_PATH = Rule(
    "path/retired", "A retired path exists, or is named outside its records."
)
UNKNOWN_ROOT_ENTRY = Rule(
    "tree/unknown-root-entry", "A root entry is absent from the layout."
)
MISSING_ROOT_ENTRY = Rule(
    "tree/missing-root-entry", "A root entry that the layout requires is absent."
)
MISPLACED = Rule(
    "tree/misplaced", "A file of given suffixes lies outside the paths admitted for it."
)
TRACKED = Rule("tree/tracked", "Git tracks a path that the layout keeps untracked.")
OVERSIZED = Rule(
    "tree/oversized", "A tracked file exceeds the size limit of the layout."
)

RULES = (
    MISSING_KIND,
    KIND_PLACEMENT,
    KIND_ROLE,
    KIND_SECTIONS,
    ROLE_AREA,
    ROLE_NAME,
    LINK_DIRECTION,
    RETIRED_PATH,
    UNKNOWN_ROOT_ENTRY,
    MISSING_ROOT_ENTRY,
    MISPLACED,
    TRACKED,
    OVERSIZED,
)
"""Every rule of a layout, in the order of the specification."""

_HEADING = re.compile(r"^## (.+?)\s*$")
_FENCE = re.compile(r"^(```|~~~)")


def _under(path: str, prefix: str) -> bool:
    """Whether a repository path is the retired prefix, or lies below it.

    Examples
    --------
    >>> [_under(path, "old/") for path in ("old", "old/a.md", "older/a.md", "a/old/b.md")]
    [True, True, False, False]
    """
    stem = prefix.rstrip("/")
    return path == stem or path.startswith(stem + "/")


class Reader(Protocol):
    """The port through which the rules read what the owner of addressing reads."""

    def metadata(self, path: str) -> Mapping[str, Any]:
        """Return the metadata of a file, empty when it holds none."""

    def references(self, path: str) -> Sequence[Any]:
        """Return the pointers of a file, each with `named`, `raw`, `line` and `column`."""

    def mentions(self, path: str) -> Sequence[Any]:
        """Return the paths written in a file, each with `readings`, `raw`, `line` and `column`.

        The readings of a mention are the repository paths that it may name.
        """

    def exempt(self, path: str) -> bool:
        """Whether the shared exclusions of the repository leave a path out."""

    def index_type(self, path: str) -> str:
        """Return the type of the index at a path, as the configuration of Anagraphe resolves it."""

    def role_key(self) -> str | None:
        """Return the metadata key that names the role of a file, None when the field is removed."""


def tracked_files(root: Path) -> list[PurePosixPath]:
    """Return the files that Git tracks below the root, or every file of a folder without Git.

    A root whose ``.git`` is a file, such as a submodule, is listed without the variables of a Git
    hook, which would bind Git to the repository of the hook.
    """
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        capture_output=True,
        check=False,
        env=clean_environment() if (root / ".git").is_file() else None,
    )
    if not completed.returncode and (root / ".git").exists():
        names = [name for name in completed.stdout.decode("utf-8").split("\0") if name]
    else:
        names = [
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(root).parts
        ]
    return sorted(PurePosixPath(name) for name in names)


def headings(text: str) -> list[str]:
    """
    Return the level-2 headings of a Markdown text, outside fenced code.

    Examples
    --------
    >>> headings("## A\\n```\\n## Not one\\n```\\n## B\\n")
    ['A', 'B']
    """
    found, fenced = [], False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and (match := _HEADING.match(line)):
            found.append(match.group(1))
    return found


def follows(sections: Sequence[str], skeleton: Sequence[str]) -> bool:
    """
    Whether headings form a subsequence of the headings of a skeleton, in order.

    Examples
    --------
    >>> follows(["A", "C"], ["A", "B", "C"])
    True
    >>> follows(["B", "A"], ["A", "B"])
    False
    """
    position = 0
    for section in sections:
        try:
            position = list(skeleton).index(section, position) + 1
        except ValueError:
            return False
    return True


# One instance runs every rule once, on the facts of the repository that the rules share.
# pylint: disable-next=too-many-instance-attributes,too-few-public-methods
class _Check:
    """The rules of one layout, checked on the files of one repository."""

    def __init__(self, layout: Layout, root: Path, reader: Reader) -> None:
        self.layout = layout
        self.root = root
        self.reader = reader
        self.role_key = self._role_key()
        self.held = frozenset(tracked_files(root))
        self.tracked = sorted(
            path for path in self.held if not within(path, layout.exclude)
        )
        self.annotated = {
            path for path in self.tracked if not reader.exempt(path.as_posix())
        }
        self.folders = self._classify()
        self._mentioned: dict[str, Sequence[Any]] = {}

    def run(self) -> list[Finding]:
        """Return the findings of every rule, in the order of the rules."""
        return [
            *self._kinds(),
            *self._roles(),
            *self._links(),
            *self._retired(),
            *self._root_entries(),
            *self._tree(),
        ]

    def _role_key(self) -> str:
        """Return the key of the role of a file, which a layout stating roles needs."""
        key = self.reader.role_key()
        layout = self.layout
        stated = (
            layout.roles_everywhere
            or layout.roles_by_area
            or layout.roles_by_name
            or any(kind.role is not None for kind in layout.kinds)
        )
        if key is None and stated:
            raise LayoutError(
                f"{layout.path}: the layout states roles, and the configuration of Anagraphe"
                " removes the field role"
            )
        return key or ""

    # --- Kinds of folder and of file -------------------------------------------------------------

    def _classify(self) -> dict[PurePosixPath, str]:
        """Map each folder of a declared kind to its kind, the first matching kind winning.

        The condition of a kind reads the metadata of an exempt file as well. Otherwise, the folder
        would hold no kind, and each of its files would count as misplaced.
        """
        candidates = sorted(
            {parent for path in self.tracked for parent in path.parents}
        )
        kinds: dict[PurePosixPath, str] = {}
        for folder in candidates:
            if folder == PurePosixPath("."):
                continue
            for kind in matching_kinds(folder, self.layout.folders):
                if self._meets(folder, kind):
                    kinds[folder] = kind.identifier
                    break
        return kinds

    def _meets(self, folder: PurePosixPath, kind: FolderKind) -> bool:
        """Whether a folder meets the condition of a kind, on a file that the folder holds."""
        if kind.when is None:
            return True
        path = folder / kind.when["file"]
        if path not in self.held:
            return False
        if "index_type" in kind.when:
            return self.reader.index_type(path.as_posix()) == str(
                kind.when["index_type"]
            )
        data = self.reader.metadata(path.as_posix())
        return bool(data.get(kind.when["key"]) == kind.when["equals"])

    def _kind_of(self, path: PurePosixPath) -> FileKind | None:
        """Return the kind of a file: the first kind whose pattern and scope match it."""
        for kind in self.layout.kinds:
            if (
                kind.name.match(path.name)
                and (not kind.within or within(path, kind.within))
                and not within(path, kind.exceptions)
            ):
                return kind
        return None

    def _kinds(self) -> Iterator[Finding]:
        """Report the placement, role and sections of each file of a kind, then missing kinds."""
        held: dict[PurePosixPath, set[str]] = {folder: set() for folder in self.folders}
        for path in self.tracked:
            kind = self._kind_of(path)
            if kind is None:
                continue
            folder_kind = self.folders.get(path.parent)
            shown = folder_kind or "no kind"
            if kind.admitted and folder_kind not in kind.admitted:
                yield Finding(
                    KIND_PLACEMENT,
                    path.as_posix(),
                    kind.identifier,
                    f"a file of kind {kind.identifier} sits in a folder of kind {shown}",
                )
                continue
            held.setdefault(path.parent, set()).add(kind.identifier)
            yield from self._kind_content(path, kind)
        yield from self._missing(held)

    def _kind_content(self, path: PurePosixPath, kind: FileKind) -> Iterator[Finding]:
        """Report the role and the sections of a file of a kind, in an admitted folder."""
        if kind.role is not None and path in self.annotated:
            role = self.reader.metadata(path.as_posix()).get(self.role_key)
            if role != kind.role:
                yield Finding(
                    KIND_ROLE,
                    path.as_posix(),
                    kind.identifier,
                    f"kind {kind.identifier} declares role {kind.role}, the file declares {role}",
                )
        if kind.skeleton is not None:
            sections = headings(self._text(path))
            skeleton = headings(self._skeleton(kind.skeleton))
            if not follows(sections, skeleton):
                yield Finding(
                    KIND_SECTIONS,
                    path.as_posix(),
                    kind.identifier,
                    f"the headings {sections} do not follow the skeleton {skeleton}",
                )

    def _missing(self, held: Mapping[PurePosixPath, set[str]]) -> Iterator[Finding]:
        """Report each kind that a folder requires, held neither by it nor by each phase."""
        for spec in self.layout.folders:
            for folder, folder_kind in self.folders.items():
                if folder_kind != spec.identifier:
                    continue
                phases = [
                    sub
                    for sub, sub_kind in self.folders.items()
                    if spec.phases is not None
                    and sub_kind == spec.phases
                    and sub.parent == folder
                ]
                for required in spec.requires:
                    met = required in held[folder] or (
                        bool(phases)
                        and all(required in held[phase] for phase in phases)
                    )
                    if not met:
                        yield Finding(
                            MISSING_KIND,
                            f"{folder.as_posix()}/",
                            required,
                            f"no file of kind {required}, in the folder or in each of its phases",
                        )

    def _skeleton(self, reference: Path | str) -> str:
        """Read a skeleton: a file, or a resource of an installed package."""
        try:
            if isinstance(reference, Path):
                return reference.read_text(encoding="utf-8")
            package, _, resource = reference.partition(":")
            return (
                importlib.resources.files(package).joinpath(resource).read_text("utf-8")
            )
        except (ImportError, OSError, UnicodeDecodeError) as error:
            raise LayoutError(
                f"{self.layout.path}: the skeleton {reference} cannot be read: {error}"
            ) from error

    def _text(self, path: PurePosixPath) -> str:
        """Read the text of a file of the repository, empty when it cannot be read."""
        try:
            return (self.root / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return ""

    # --- Roles and links between areas -----------------------------------------------------------

    def _admits(self, area: str | None, role: str) -> bool:
        """Whether an area admits a role, as the section roles of the layout states."""
        layout = self.layout
        listed = role in layout.roles_everywhere or any(
            role in roles for roles in layout.roles_by_area.values()
        )
        if not listed or role in layout.roles_everywhere:
            return True
        if area is None:
            return False
        return area in layout.open_areas or role in layout.roles_by_area.get(
            area, frozenset()
        )

    def _name_breach(self, name: str, role: str) -> str | None:
        """Return why a file of a name may not declare a role, None when it may."""
        by_name = self.layout.roles_by_name
        own = by_name.get(name)
        if own is not None and own.admitted is not None and role not in own.admitted:
            return f"role {role} is not admitted in a file named {name}"
        holders = [other for other, roles in by_name.items() if role in roles.reserved]
        if holders and name not in holders:
            names = " or ".join(holders)
            return f"role {role} is reserved for a file named {names}"
        return None

    def _roles(self) -> Iterator[Finding]:
        """Report each file whose role its area or its name does not admit."""
        layout = self.layout
        if not (
            layout.roles_everywhere or layout.roles_by_area or layout.roles_by_name
        ):
            return
        for path in sorted(self.annotated):
            role = self.reader.metadata(path.as_posix()).get(self.role_key)
            if not isinstance(role, str):
                continue
            area = layout.area_of(path)
            if not self._admits(area, role):
                yield Finding(
                    ROLE_AREA,
                    path.as_posix(),
                    role,
                    (
                        f"role {role} is not admitted in the area {area}"
                        if area is not None
                        else f"role {role} is not admitted outside every area"
                    ),
                )
            breach = self._name_breach(path.name, role)
            if breach is not None:
                yield Finding(ROLE_NAME, path.as_posix(), role, breach)

    def _links(self) -> Iterator[Finding]:
        """Report each link from an area into an area that it may not link into."""
        rules = {rule.source: rule for rule in self.layout.forbidden}
        if not rules:
            return
        for path in sorted(self.annotated):
            rule = rules.get(self.layout.area_of(path) or "")
            if rule is None:
                continue
            for pointer in self.reader.references(path.as_posix()):
                # The place that a link names decides its direction, whether or not a file exists
                # there; a broken link is reported by Anagraphe as broken besides.
                if pointer.named is None:
                    continue
                target_area = self.layout.area_of(PurePosixPath(pointer.named))
                if target_area in rule.targets:
                    yield Finding(
                        LINK_DIRECTION,
                        path.as_posix(),
                        pointer.raw,
                        f"links into {target_area}, which {rule.source} may not link into "
                        f"(rule {rule.identifier})",
                        (pointer.line, pointer.column),
                    )
            if self.layout.retired:
                # Anagraphe keeps the parse of the few texts read last, so the mentions of the
                # file, which the retired paths read later, are read while its parse is kept.
                self._mentions(path.as_posix())

    # --- Retired paths ---------------------------------------------------------------------------

    def _retired(self) -> Iterator[Finding]:
        """Report each retired path that exists, and each mention of one outside its records."""
        own = self._own_path()
        for retired in self.layout.retired:
            if (self.root / retired.prefix.rstrip("/")).exists():
                yield Finding(
                    RETIRED_PATH,
                    retired.prefix,
                    retired.prefix,
                    "the retired path exists",
                )
            for path in self.tracked:
                name = path.as_posix()
                if name in retired.retained_in or name == own:
                    continue
                for mention in self._mentions(name):
                    if any(
                        _under(reading, retired.prefix) for reading in mention.readings
                    ):
                        yield Finding(
                            RETIRED_PATH,
                            name,
                            retired.prefix,
                            f"names {mention.raw}, under the retired {retired.prefix}",
                            (mention.line, mention.column),
                        )

    def _mentions(self, name: str) -> Sequence[Any]:
        """Return the mentions of a file, read once for every retired path."""
        if name not in self._mentioned:
            self._mentioned[name] = self.reader.mentions(name)
        return self._mentioned[name]

    def _own_path(self) -> str | None:
        """Return the path of the layout below the root, None when the layout lies outside."""
        try:
            return self.layout.path.relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return None

    # --- Tree ------------------------------------------------------------------------------------

    def _root_entries(self) -> Iterator[Finding]:
        """Report the required root entries that are absent, and the undeclared ones."""
        if not self.layout.root:
            return
        names = sorted({path.parts[0] for path in self.tracked})
        for entry in self.layout.root:
            pattern = glob_regex(entry.name)
            if entry.required and not any(pattern.fullmatch(name) for name in names):
                yield Finding(
                    MISSING_ROOT_ENTRY,
                    entry.name,
                    entry.name,
                    "required by the layout, and absent or untracked",
                )
        for name in names:
            if not any(
                glob_regex(entry.name).fullmatch(name) for entry in self.layout.root
            ):
                folder = (self.root / name).is_dir()
                yield Finding(
                    UNKNOWN_ROOT_ENTRY,
                    f"{name}/" if folder else name,
                    name,
                    "not a root entry of the layout",
                )

    def _tree(self) -> Iterator[Finding]:
        """Report the misplaced, wrongly tracked and oversized tracked files."""
        for path in self.tracked:
            name = path.as_posix()
            placement = next(
                (item for item in self.layout.placements if item.misplaced(path)), None
            )
            if placement is not None:
                yield Finding(
                    MISPLACED,
                    name,
                    placement.identifier,
                    f"a file of {placement.identifier} outside the paths admitted for it",
                )
            if within(path, self.layout.untracked):
                yield Finding(
                    TRACKED,
                    name,
                    name,
                    "tracked, although the layout keeps it untracked",
                )
            limit = self.layout.max_file_bytes
            source = self.root / path
            if (
                limit is not None
                and source.is_file()
                and not source.is_symlink()
                and source.stat().st_size > limit
            ):
                yield Finding(
                    OVERSIZED, name, name, "larger than the size limit of the layout"
                )


def check_layout(layout: Layout, root: Path, reader: Reader) -> list[Finding]:
    """
    Check every rule of a layout on the repository at `root`.

    Parameters
    ----------
    layout : Layout
        The checked layout.
    root : Path
        The root of the repository.
    reader : Reader
        The reader of the metadata, references and exemptions of the files of the repository.

    Returns
    -------
    list[Finding]
        The findings, rule by rule in the order of `RULES`, then file by file.

    Raises
    ------
    LayoutError
        If the layout states roles, and the configuration of Anagraphe removes the field `role`, or
        if a skeleton cannot be read.
    """
    return _Check(layout, root, reader).run()
