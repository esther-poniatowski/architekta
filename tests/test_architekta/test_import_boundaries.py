"""Enforce the import boundaries of the check subpackages.

The subpackages ``architekta.layout`` and ``architekta.components`` install through their own
extras, so neither may depend on the command groups ``rename``, ``env`` and ``github``. The reader
of repository metadata, ``anagraphe_read``, is a dependency of the extra ``layout`` alone. The
subpackage ``components`` reads folder kinds through the declaration model of ``layout`` and
through no other module of it.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"

CHECK_PACKAGES = ("architekta.layout", "architekta.components")
COMMAND_PACKAGES = ("architekta.rename", "architekta.env", "architekta.github")
METADATA_READER = "anagraphe_read"
LAYOUT_PACKAGE = "architekta.layout"
LAYOUT_MODEL = "architekta.layout.declaration"


def _within(name: str, package: str) -> bool:
    """Return whether the dotted name is the package or one of its members.

    >>> _within("architekta.layout.rules", "architekta.layout")
    True
    >>> _within("architekta.layouts", "architekta.layout")
    False
    """
    return name == package or name.startswith(package + ".")


def _module_name(path: Path, root: Path) -> tuple[str, str]:
    """Return the dotted name of a source file and the package that holds it."""
    parts = list(path.relative_to(root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
        return ".".join(parts), ".".join(parts)
    return ".".join(parts), ".".join(parts[:-1])


def _imports(path: Path, root: Path) -> list[tuple[int, str, tuple[str, ...]]]:
    """Return each import of a file as its line, its resolved module and its imported names.

    An ``import`` statement yields an empty tuple of names. A relative ``from`` statement is
    resolved against the package that holds the file.
    """
    _, package = _module_name(path, root)
    found: list[tuple[int, str, tuple[str, ...]]] = []
    for node in ast.walk(
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    ):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name, ()) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[: len(package.split(".")) - node.level + 1]
                module = ".".join([*base, *([node.module] if node.module else [])])
            else:
                module = node.module or ""
            found.append(
                (node.lineno, module, tuple(alias.name for alias in node.names))
            )
    return found


def boundary_violations(root: Path) -> list[str]:
    """Return one message per import that crosses a boundary of the check subpackages."""
    violations: list[str] = []
    for path in sorted(root.rglob("*.py")):
        module, _ = _module_name(path, root)
        location = path.relative_to(root).as_posix()
        for line, imported, names in _imports(path, root):
            targets = [imported, *(f"{imported}.{name}" for name in names)]
            if any(_within(module, package) for package in CHECK_PACKAGES):
                for target in targets:
                    if any(_within(target, package) for package in COMMAND_PACKAGES):
                        violations.append(
                            f"{location}:{line}: imports the command group {target}"
                        )
                        break
            if not _within(module, LAYOUT_PACKAGE) and any(
                _within(target, METADATA_READER) for target in targets
            ):
                violations.append(
                    f"{location}:{line}: imports {METADATA_READER} outside layout"
                )
            if _within(module, "architekta.components") and _within(
                imported, LAYOUT_PACKAGE
            ):
                admitted = (
                    _within(imported, LAYOUT_MODEL)
                    if imported != LAYOUT_PACKAGE
                    else bool(names) and all(name == "declaration" for name in names)
                )
                if not admitted:
                    violations.append(
                        f"{location}:{line}: imports {imported} beyond the declaration model"
                    )
    return violations


def test_package_respects_boundaries() -> None:
    """The installed source of Architekta crosses no boundary."""
    assert not boundary_violations(SOURCE_ROOT)


@pytest.fixture(name="planted_root")
def fixture_planted_root(tmp_path: Path) -> Path:
    """Lay out an empty copy of the package tree in which a test plants one file."""
    for package in ("architekta", *CHECK_PACKAGES, *COMMAND_PACKAGES):
        folder = tmp_path.joinpath(*package.split("."))
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "__init__.py").write_text(
            '"""Planted package."""\n', encoding="utf-8"
        )
    (tmp_path / "architekta/layout/declaration.py").write_text("", encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize(
    ("module", "statement", "message"),
    [
        (
            "layout/rules.py",
            "from architekta.rename import plan",
            "command group architekta.rename",
        ),
        (
            "layout/rules.py",
            "from ..env import operations",
            "command group architekta.env",
        ),
        (
            "components/check.py",
            "import architekta.github.utils",
            "command group architekta.github",
        ),
        (
            "components/check.py",
            "from .. import rename",
            "command group architekta.rename",
        ),
        (
            "components/check.py",
            "import anagraphe_read",
            "anagraphe_read outside layout",
        ),
        (
            "cli.py",
            "from anagraphe_read import open_repository",
            "anagraphe_read outside layout",
        ),
        (
            "components/check.py",
            "from ..layout import rules",
            "beyond the declaration model",
        ),
        (
            "components/check.py",
            "from architekta.layout.rules import RULES",
            "beyond the declaration model",
        ),
        (
            "components/check.py",
            "import architekta.layout",
            "beyond the declaration model",
        ),
    ],
)
def test_planted_import_is_reported(
    planted_root: Path, module: str, statement: str, message: str
) -> None:
    """Each forbidden import, absolute or relative, yields one violation at its line."""
    path = planted_root / "architekta" / module
    path.write_text(f'"""Planted module."""\n{statement}\n', encoding="utf-8")
    violations = boundary_violations(planted_root)
    assert len(violations) == 1, violations
    assert violations[0].startswith(f"architekta/{module}:2: ")
    assert message in violations[0]


@pytest.mark.parametrize(
    ("module", "statement"),
    [
        ("components/check.py", "from ..layout.declaration import Layout"),
        ("components/check.py", "from architekta.layout import declaration"),
        ("components/check.py", "import architekta.layout.declaration"),
        ("layout/reader.py", "from anagraphe_read import open_repository"),
        ("rename/plan.py", "from architekta.env import operations"),
    ],
)
def test_admitted_import_is_not_reported(
    planted_root: Path, module: str, statement: str
) -> None:
    """The declaration model, the metadata reader inside layout and imports elsewhere pass."""
    path = planted_root / "architekta" / module
    path.write_text(f'"""Planted module."""\n{statement}\n', encoding="utf-8")
    assert not boundary_violations(planted_root)
