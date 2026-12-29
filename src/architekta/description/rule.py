"""The rule that derives the description of a repository from its README."""

from __future__ import annotations

from pathlib import Path


class NoDescriptionError(Exception):
    """Raised when a repository has no README, or its README holds no line of prose."""


def readme_description(project_dir: Path) -> str:
    """Return the first line of prose of the README of a repository.

    Blank lines, HTML comments, headings (``#``), badges (``[![`` and ``![``) and rules (``---``)
    are skipped, so the description is the first line written for a reader.

    Parameters
    ----------
    project_dir : Path
        Folder of the repository.

    Returns
    -------
    str
        The first line of prose, without its surrounding spaces.

    Raises
    ------
    NoDescriptionError
        If ``README.md`` is absent or holds no line of prose.

    Examples
    --------
    >>> import tempfile
    >>> folder = Path(tempfile.mkdtemp())
    >>> _ = (folder / "README.md").write_text(
    ...     "# Tool\\n\\n![Maintenance](badge.svg)\\n[![CI](ci.svg)](ci)\\n\\nRuns checks.\\n"
    ... )
    >>> readme_description(folder)
    'Runs checks.'
    """
    readme = project_dir / "README.md"
    if not readme.is_file():
        raise NoDescriptionError(f"No README.md in {project_dir}")
    in_comment = False
    for line in readme.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if "<!--" in stripped:
            in_comment = True
        if in_comment:
            if "-->" in stripped:
                in_comment = False
            continue
        if not stripped or stripped == "---" or stripped.startswith(("#", "[![", "![")):
            continue
        return stripped
    raise NoDescriptionError(f"No line of prose in {readme}")
