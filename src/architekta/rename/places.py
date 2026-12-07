"""Located edits of the named places of a project name, and the scan of its free-text mentions.

A named place is a value whose meaning a tool reads: the distribution name in ``pyproject.toml``,
the package of an import statement, a dependency entry, the folder path of a VS Code workspace, the
URL of a submodule, the name of a conda environment file. Each function of this module reads the
text of one file and returns the new text with only the planned values changed, or ``None`` when no
value changes. A structured file is parsed again after the edit and compared with the planned
values, so an edit that changes any other value is refused with :class:`PlaceEditError`.

Every other occurrence of the project name is a free-text mention: :func:`find_mentions` lists it,
and no function of this module replaces it.
"""

from __future__ import annotations

import ast
import copy
import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from architekta.infrastructure import GithubSlug


class PlaceEditError(ValueError):
    """Raised when a planned edit of a named place cannot be applied in place."""


# ── Names ─────────────────────────────────────────────────────────────────────


def normalize_distribution(name: str) -> str:
    """Return the normalized form of a distribution name (PEP 503)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def package_name(name: str) -> str:
    """Return the import name derived from a project or distribution name."""
    return re.sub(r"[-.]+", "_", name)


# ── Remote URLs and folder paths ──────────────────────────────────────────────


_GITHUB_REPO_RE = re.compile(
    r"github\.com[:/](?P<owner>[^/\s:@]+)/(?P<repo>[^/\s@#?]+?)(?:\.git)?(?=$|[/@#?\s])"
)


def rewrite_github_url(url: str, old: GithubSlug, new: GithubSlug) -> str | None:
    """Return the URL with the repository of ``old`` replaced by the one of ``new``.

    The owner and the form of the URL (SSH or HTTPS, ``.git`` suffix, commit, subdirectory) are
    kept. GitHub compares owners and repositories without case.

    Returns
    -------
    str | None
        The rewritten URL, or ``None`` when the URL does not name ``old``.
    """
    match = _GITHUB_REPO_RE.search(url)
    if match is None:
        return None
    if match["owner"].lower() != old.owner.lower() or match["repo"].lower() != old.repo.lower():
        return None
    if old.repo == new.repo:
        return None
    return url[: match.start("repo")] + new.repo + url[match.end("repo") :]


def rewrite_folder_path(value: str, base: Path, old_path: Path, new_name: str) -> str | None:
    """Return a path value with the segment naming the renamed folder replaced.

    The value is read relative to ``base`` unless it is absolute. The segment that reaches
    ``old_path`` is replaced by ``new_name``; every other segment, and the separators, are kept.

    Returns
    -------
    str | None
        The rewritten value, or ``None`` when no segment of the value names the renamed folder.
    """
    segments = value.split("/")
    current = Path("/") if value.startswith("/") else base
    for index, segment in enumerate(segments):
        if segment in ("", "."):
            continue
        if segment == "..":
            current = current.parent
            continue
        current = current / segment
        if current == old_path and segment == old_path.name:
            segments[index] = new_name
            return "/".join(segments)
    return None


# ── Renaming ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Renaming:
    """The old and new values of each named place, ``None`` where the place does not change.

    ``old_path`` is the folder of the project before the rename, and ``new_folder`` its new name.
    """

    old_distribution: str | None = None
    new_distribution: str | None = None
    old_remote: GithubSlug | None = None
    new_remote: GithubSlug | None = None
    old_package: str | None = None
    new_package: str | None = None
    old_env: str | None = None
    new_env: str | None = None
    old_path: Path | None = None
    new_folder: str | None = None

    def new_distribution_for(self, name: str) -> str | None:
        """Return the new distribution name when ``name`` is the old one, else ``None``."""
        if self.old_distribution is None or self.new_distribution is None:
            return None
        if normalize_distribution(name) != normalize_distribution(self.old_distribution):
            return None
        return self.new_distribution


#: A planned value: its key path in the parsed document, its old value and its new value.
Planned = tuple[tuple[str | int, ...], str, str]


# ── Requirements ──────────────────────────────────────────────────────────────


_REQUIREMENT_NAME_RE = re.compile(r"^(?P<name>[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)")


def rewrite_requirement(entry: str, renaming: Renaming) -> str | None:
    """Return a dependency entry rewritten to name the renamed project.

    The leading name changes when it is the old distribution name, and a GitHub URL of the entry
    changes when it names the old remote. The version specifiers, the extras, the markers, the
    commit and the subdirectory are kept.

    Returns
    -------
    str | None
        The rewritten entry, or ``None`` when the entry does not name the renamed project.
    """
    text = entry
    match = _REQUIREMENT_NAME_RE.match(text)
    new_name = renaming.new_distribution_for(match["name"]) if match is not None else None
    if match is not None and new_name is not None:
        text = new_name + text[match.end() :]
    if renaming.old_remote is not None and renaming.new_remote is not None:
        url = rewrite_github_url(text, renaming.old_remote, renaming.new_remote)
        if url is not None:
            text = url
    return text if text != entry else None


# ── TOML ──────────────────────────────────────────────────────────────────────


#: Tables of ``pyproject.toml`` whose values are lists of dependency entries.
_DEPENDENCY_TABLES: tuple[tuple[str, ...], ...] = (
    ("project", "optional-dependencies"),
    ("dependency-groups",),
)
#: Tables of ``pyproject.toml`` whose values are entry points, ``module:attribute``.
_ENTRY_POINT_TABLES: tuple[tuple[str, ...], ...] = (
    ("project", "scripts"),
    ("project", "gui-scripts"),
)


def _get(data: dict[str, Any], keys: tuple[str, ...]) -> Any:
    """Return the value at a key path of a parsed document, or ``None`` when it is absent."""
    current: Any = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def _set(data: Any, path: tuple[str | int, ...], value: str) -> None:
    """Set the value at a key path of a parsed document."""
    current = data
    for key in path[:-1]:
        current = current[key]
    current[path[-1]] = value


def _requirement_values(data: dict[str, Any], renaming: Renaming) -> list[Planned]:
    """List the planned dependency entries of a parsed ``pyproject.toml``."""
    planned: list[Planned] = []
    lists: list[tuple[tuple[str | int, ...], Any]] = [
        (("project", "dependencies"), _get(data, ("project", "dependencies"))),
        (("build-system", "requires"), _get(data, ("build-system", "requires"))),
    ]
    for table in _DEPENDENCY_TABLES:
        groups = _get(data, table)
        if isinstance(groups, dict):
            lists.extend(((*table, group), values) for group, values in groups.items())
    for path, values in lists:
        if not isinstance(values, list):
            continue
        for index, entry in enumerate(values):
            new = rewrite_requirement(entry, renaming) if isinstance(entry, str) else None
            if new is not None:
                planned.append(((*path, index), entry, new))
    return planned


def _entry_point_values(data: dict[str, Any], renaming: Renaming) -> list[Planned]:
    """List the planned entry points of a parsed ``pyproject.toml``."""
    old_package, new_package = renaming.old_package, renaming.new_package
    if old_package is None or new_package is None:
        return []
    tables = list(_ENTRY_POINT_TABLES)
    groups = _get(data, ("project", "entry-points"))
    if isinstance(groups, dict):
        tables.extend(("project", "entry-points", group) for group in groups)
    planned: list[Planned] = []
    for table in tables:
        points = _get(data, table)
        if not isinstance(points, dict):
            continue
        for key, value in points.items():
            if isinstance(value, str) and _names_module(value, old_package):
                planned.append(((*table, key), value, new_package + value[len(old_package) :]))
    return planned


def _names_module(value: str, package: str) -> bool:
    """Return whether a dotted module path, possibly followed by ``:attribute``, is in a package."""
    return value == package or value.startswith((package + ".", package + ":"))


def _replace_literals(text: str, replacements: dict[str, str]) -> str:
    """Replace each old value written as a quoted TOML literal by its new value."""
    for old, new in replacements.items():
        for quote in ('"', "'"):
            text = text.replace(f"{quote}{old}{quote}", f"{quote}{new}{quote}")
    return text


def edit_pyproject(
    text: str, renaming: Renaming, *, rename_distribution: bool = False
) -> str | None:
    """Edit the named places of a ``pyproject.toml``.

    The places are the distribution name ``[project].name`` (with ``rename_distribution``), the
    dependency entries of ``[project].dependencies``, ``[project.optional-dependencies]``,
    ``[dependency-groups]`` and ``[build-system].requires``, and the module of each entry point.
    Each value is replaced as a quoted literal, and the document is parsed again.

    Raises
    ------
    PlaceEditError
        If the document cannot be parsed, or if the edited document differs from the planned values
        anywhere else, for example because the same literal also stands at another place.
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise PlaceEditError(f"cannot parse TOML: {exc}") from exc
    planned: list[Planned] = []
    name = _get(data, ("project", "name"))
    new_name = renaming.new_distribution_for(name) if isinstance(name, str) else None
    if rename_distribution and isinstance(name, str) and new_name is not None:
        planned.append((("project", "name"), name, new_name))
    planned.extend(_requirement_values(data, renaming))
    planned.extend(_entry_point_values(data, renaming))
    if not planned:
        return None
    edited = _replace_literals(text, {old: new for _path, old, new in planned})
    try:
        reparsed = tomllib.loads(edited)
    except tomllib.TOMLDecodeError as exc:
        raise PlaceEditError(f"the edited TOML cannot be parsed: {exc}") from exc
    _check_planned(data, reparsed, planned)
    return edited


def _check_planned(data: Any, reparsed: Any, planned: list[Planned]) -> None:
    """Refuse an edited document that differs from the planned values anywhere else."""
    expected = copy.deepcopy(data)
    for path, _old, new in planned:
        _set(expected, path, new)
    if reparsed != expected:
        raise PlaceEditError("a planned value also stands at a place that the rename does not edit")


# ── YAML (conda environment files) ────────────────────────────────────────────


_CONDA_SPEC_RE = re.compile(r"^(?P<name>[A-Za-z0-9_.-]+)(?P<rest>(?:[\s=<>!~].*)?)$")


def _environment_values(data: dict[str, Any], base: Path, renaming: Renaming) -> list[Planned]:
    """List the planned values of a parsed conda environment file."""
    planned: list[Planned] = []
    old_env, new_env = renaming.old_env, renaming.new_env
    if old_env is not None and new_env is not None and data.get("name") == old_env:
        planned.append((("name",), old_env, new_env))
    dependencies = data.get("dependencies")
    if not isinstance(dependencies, list):
        return planned
    for index, entry in enumerate(dependencies):
        if isinstance(entry, str):
            match = _CONDA_SPEC_RE.match(entry)
            new_name = renaming.new_distribution_for(match["name"]) if match is not None else None
            if match is not None and new_name is not None:
                planned.append((("dependencies", index), entry, new_name + match["rest"]))
        elif isinstance(entry, dict) and isinstance(entry.get("pip"), list):
            for pip_index, pip_entry in enumerate(entry["pip"]):
                new = _rewrite_pip_entry(pip_entry, base, renaming)
                if new is not None:
                    planned.append((("dependencies", index, "pip", pip_index), pip_entry, new))
    return planned


def _rewrite_pip_entry(entry: Any, base: Path, renaming: Renaming) -> str | None:
    """Rewrite a pip entry: a requirement, or a local path with or without ``-e``."""
    if not isinstance(entry, str):
        return None
    editable = re.match(r"^(-e\s+|--editable[=\s]+)", entry)
    prefix = editable.group(0) if editable else ""
    rest = entry[len(prefix) :]
    if prefix or rest.startswith((".", "/")):
        if renaming.old_path is None or renaming.new_folder is None:
            return None
        rewritten = rewrite_folder_path(rest, base, renaming.old_path, renaming.new_folder)
        return prefix + rewritten if rewritten is not None else None
    return rewrite_requirement(entry, renaming)


def edit_environment(text: str, base: Path, renaming: Renaming) -> str | None:
    """Edit the named places of a conda environment file.

    The places are the environment name ``name`` (given ``old_env``), and the entries of
    ``dependencies`` and of its ``pip`` list that name the renamed project: by its distribution
    name, by its GitHub remote, or by a local path through its folder, read relative to ``base``.
    Each value is replaced on its own line, and the document is parsed again.

    Raises
    ------
    PlaceEditError
        If the document cannot be parsed, if a value does not stand alone on its line, or if the
        edited document differs from the planned values anywhere else.
    """
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise PlaceEditError(f"cannot parse YAML: {exc}") from exc
    if not isinstance(data, dict):
        return None
    planned = _environment_values(data, base, renaming)
    if not planned:
        return None
    lines = text.splitlines(keepends=True)
    for path, old, new in planned:
        lead = r"name:\s*" if path == ("name",) else r"\s*-\s+"
        pattern = re.compile(rf"^({lead})(['\"]?){re.escape(old)}\2(\s*(?:#.*)?)$")
        matches = [(i, pattern.match(line.rstrip("\r\n"))) for i, line in enumerate(lines)]
        hits = [(i, match) for i, match in matches if match is not None]
        if len(hits) != 1:
            raise PlaceEditError(f"the value {old!r} does not stand on exactly one line")
        index, match = hits[0]
        ending = lines[index][len(lines[index].rstrip("\r\n")) :]
        lines[index] = f"{match[1]}{match[2]}{new}{match[2]}{match[3]}{ending}"
    edited = "".join(lines)
    _check_planned(data, yaml.safe_load(edited), planned)
    return edited


# ── Python imports ────────────────────────────────────────────────────────────


def _char_column(line: str, byte_column: int) -> int:
    """Convert the UTF-8 byte offset of the parser into a character offset."""
    return len(line.encode("utf-8")[:byte_column].decode("utf-8", errors="ignore"))


def edit_imports(source: str, old_package: str, new_package: str) -> str | None:
    """Rename the package in the absolute import statements of a Python source.

    The statements ``import old``, ``import old.sub as x`` and ``from old.sub import y`` name the
    package; a relative import, a string naming a module and a comment do not, and are left to the
    scan of mentions.

    Raises
    ------
    PlaceEditError
        If the source cannot be parsed, or if a statement does not start where the parser locates
        it (for example a ``from`` clause split by a backslash).
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as exc:
        raise PlaceEditError(f"cannot parse Python: {exc}") from exc
    lines = source.splitlines(keepends=True)
    starts: set[tuple[int, int]] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _names_module(alias.name, old_package):
                    line = lines[alias.lineno - 1]
                    starts.add((alias.lineno - 1, _char_column(line, alias.col_offset)))
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module is not None:
            if not _names_module(node.module, old_package):
                continue
            line = lines[node.lineno - 1]
            clause = re.compile(r"from\s+").match(line, _char_column(line, node.col_offset))
            if clause is None:
                raise PlaceEditError(f"cannot locate the module of line {node.lineno}")
            starts.add((node.lineno - 1, clause.end()))
    if not starts:
        return None
    for index, column in sorted(starts, reverse=True):
        line = lines[index]
        if line[column : column + len(old_package)] != old_package:
            raise PlaceEditError(f"cannot locate the package on line {index + 1}")
        lines[index] = line[:column] + new_package + line[column + len(old_package) :]
    edited = "".join(lines)
    try:
        ast.parse(edited)
    except SyntaxError as exc:
        raise PlaceEditError(f"the edited source cannot be parsed: {exc}") from exc
    return edited


# ── VS Code workspaces and Git submodules ─────────────────────────────────────


_WORKSPACE_PATH_RE = re.compile(r'("path"\s*:\s*")(?P<value>[^"\\]*)(")')


def edit_workspace_paths(text: str, base: Path, old_path: Path, new_folder: str) -> str | None:
    """Rewrite the ``path`` values of a VS Code workspace file that name the renamed folder.

    A value is read relative to ``base``, the folder of the workspace file. A value that reaches
    the renamed folder through no segment named after it, such as ``"."`` inside the folder itself,
    is kept.
    """

    def replace(match: re.Match[str]) -> str:
        new = rewrite_folder_path(match["value"], base, old_path, new_folder)
        return match[0] if new is None else f"{match[1]}{new}{match[3]}"

    edited = _WORKSPACE_PATH_RE.sub(replace, text)
    return edited if edited != text else None


def submodule_urls(text: str) -> list[tuple[str, str]]:
    """Return the (submodule name, URL) pairs of a ``.gitmodules`` text."""
    pairs: list[tuple[str, str]] = []
    name: str | None = None
    for line in text.splitlines():
        section = re.match(r'^\s*\[submodule\s+"(?P<name>[^"]+)"\]', line)
        if section is not None:
            name = section["name"]
            continue
        url = re.match(r"^\s*url\s*=\s*(?P<url>\S+)\s*$", line)
        if url is not None and name is not None:
            pairs.append((name, url["url"]))
    return pairs


# ── Free-text mentions ────────────────────────────────────────────────────────


def mention_pattern(names: Iterable[str]) -> re.Pattern[str] | None:
    """Return the pattern of the free-text mentions of a set of names, without case.

    A name matches when no letter or digit touches it, so that ``abc`` matches ``abc-lab`` and
    ``abc_lab`` but not ``abcd``.
    """
    unique = sorted({name for name in names if name}, key=len, reverse=True)
    if not unique:
        return None
    body = "|".join(re.escape(name) for name in unique)
    return re.compile(rf"(?<![A-Za-z0-9])(?:{body})(?![A-Za-z0-9])", re.IGNORECASE)


def find_mentions(text: str, pattern: re.Pattern[str]) -> list[tuple[int, str]]:
    """Return the (line number, line) pairs of a text that hold a mention."""
    return [
        (number, line)
        for number, line in enumerate(text.splitlines(), start=1)
        if pattern.search(line)
    ]
