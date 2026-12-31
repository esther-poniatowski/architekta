"""
The report of a check command of Architekta: its format, its destination and its exit status.

The commands ``layout check`` and ``components check`` share one contract: the paths of the
findings are stated from the root or from a folder that holds it, the report is text
lines or a findings log, written to standard output or to a file, and the exit status is 0 without
finding, 1 with a finding, and 2 when the check could not run.
"""

from pathlib import Path, PurePosixPath
from typing import NoReturn, Optional, Sequence

import typer

from .findings import Finding, Rule, sarif_log, text_lines

FORMATS = ("text", "sarif")
"""The formats of a report."""

EXIT_ERROR = 2
"""Exit status of a check that cannot run."""


def check_format(output_format: str) -> None:
    """Stop the command with status 2 when the format of the report is unknown."""
    if output_format not in FORMATS:
        typer.echo(
            f"architekta: --format takes text or sarif, not {output_format}", err=True
        )
        raise typer.Exit(EXIT_ERROR)


def finish(
    rules: Sequence[Rule],
    findings: Sequence[Finding],
    stopped: str | None,
    output_format: str,
    output: Optional[Path],
) -> NoReturn:
    """
    Write the report of a check and exit with its status.

    Parameters
    ----------
    rules : Sequence[Rule]
        The catalogue of the check, which the findings log lists.
    findings : Sequence[Finding]
        The findings of the check.
    stopped : str | None
        Why the check could not run, or None when it ran.
    output_format : str
        ``text`` or ``sarif``.
    output : Path, optional
        The file of the report; standard output when None.
    """
    if output_format == "sarif":
        # The extras of the checks install elenchos-profile, as `findings.sarif_log` states.
        # pylint: disable-next=import-outside-toplevel
        from elenchos_profile import log_text

        report = log_text(sarif_log(rules, findings, stopped))
    else:
        report = (
            "\n".join([f"architekta: {stopped}"] if stopped else text_lines(findings))
            + "\n"
        )
    if output is None:
        typer.echo(report, nl=False)
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(report.encode("utf-8"))
    if stopped is not None:
        raise typer.Exit(EXIT_ERROR)
    raise typer.Exit(1 if findings else 0)


def locate_root(root: Path, report_from: Optional[Path]) -> tuple[Path, PurePosixPath]:
    """
    Resolve the checked root, and its path from the folder from which the report states paths.

    Parameters
    ----------
    root : Path
        The root of the checked repository.
    report_from : Path, optional
        The folder that holds the root, such as a repository that composes it; the root when None.

    Returns
    -------
    tuple[Path, PurePosixPath]
        The resolved root, and its path from the folder of the report.

    Raises
    ------
    ValueError
        If the root is not a folder, or if the folder of the report does not hold the root.
    """
    root = root.resolve()
    # A missing root holds no file: a check of its Git files passes with no finding, and a check
    # of its folder files fails on the first read.
    if not root.is_dir():
        raise ValueError(f"the root {root} is not a folder")
    base = report_from.resolve() if report_from else root
    if not root.is_relative_to(base):
        raise ValueError(f"--report-from {report_from} does not hold the root {root}")
    return root, PurePosixPath(root.relative_to(base).as_posix())
