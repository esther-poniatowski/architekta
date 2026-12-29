"""Tests of the description of a repository: its rule, its command and its use by the sync."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from architekta.cli import app
from architekta.description.rule import NoDescriptionError, readme_description
from architekta.github.operations import sync_descriptions

runner = CliRunner()


def _readme(folder: Path, text: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "README.md").write_text(text, encoding="utf-8")
    return folder


@pytest.mark.parametrize(
    "text",
    [
        "# Tool\n\nRuns checks.\n",
        "# Tool\n\n[![CI](ci.svg)](ci)\n![Maintenance](badge.svg)\n---\n\nRuns checks.\n",
        "<!--\nA comment\n-->\n# Tool\nRuns checks.\n",
        "  Runs checks.  \nSecond line.\n",
    ],
)
def test_the_description_is_the_first_line_of_prose(text: str, tmp_path: Path) -> None:
    assert readme_description(_readme(tmp_path / "tool", text)) == "Runs checks."


@pytest.mark.parametrize("text", [None, "# Tool\n\n![badge](b.svg)\n---\n"])
def test_a_readme_without_prose_has_no_description(text: str | None, tmp_path: Path) -> None:
    folder = tmp_path / "tool"
    folder.mkdir()
    if text is not None:
        (folder / "README.md").write_text(text, encoding="utf-8")

    with pytest.raises(NoDescriptionError):
        readme_description(folder)


def test_show_prints_the_description(tmp_path: Path) -> None:
    folder = _readme(tmp_path / "tool", "# Tool\n\nRuns checks.\n")

    result = runner.invoke(app, ["description", "show", str(folder)])

    assert result.exit_code == 0
    assert result.stdout == "Runs checks.\n"


def test_show_exits_with_1_without_description(tmp_path: Path) -> None:
    folder = _readme(tmp_path / "tool", "# Tool\n")

    assert runner.invoke(app, ["description", "show", str(folder)]).exit_code == 1


def test_show_exits_with_2_without_folder(tmp_path: Path) -> None:
    assert runner.invoke(app, ["description", "show", str(tmp_path / "absent")]).exit_code == 2


def test_the_sync_aligns_the_targets_on_the_same_rule(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = _readme(tmp_path / "tool", "# Tool\n\n![Maintenance](badge.svg)\n\nRuns checks.\n")
    monkeypatch.setattr(
        "architekta.github.operations._read_github_description", lambda _: "Old description"
    )
    monkeypatch.setattr(
        "architekta.github.operations.get_pyproject_description", lambda _: None
    )

    result = sync_descriptions([folder], dry_run=True)

    shown = runner.invoke(app, ["description", "show", str(folder)]).stdout.strip()
    github = next(target for target in result.targets if target.target == "github")
    assert github.desired == shown == "Runs checks."
