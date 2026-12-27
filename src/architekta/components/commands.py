"""CLI commands for the check of the components of a repository.

The repository checked by ``components check`` is resolved from ``--root``, then from the
environment variable ``ARCHITEKTA_ROOT``, then from the current folder. The check needs the extra
``components``; this module imports the check inside the command, so that the other commands of
Architekta run without the extra.
"""

# The procedure of a check command lies in architekta.check_report; the lines that this module
# shares with architekta.layout.commands are the parallel signatures of the two commands.
# pylint: disable=duplicate-code

from pathlib import Path
from typing import Optional

import typer

from ..check_report import EXIT_ERROR, check_format, finish, locate_root
from ..findings import Finding, relocate

app = typer.Typer(
    name="components",
    no_args_is_help=True,
    help="Check the submodules, the copied components and the nested worktrees of a repository.",
)


@app.command("check")
def check(
    policy: Path = typer.Option(
        ..., "--policy", "-p", help="The component policy to check against."
    ),
    root: Path = typer.Option(
        Path("."),
        "--root",
        "-r",
        envvar="ARCHITEKTA_ROOT",
        help="The root of the repository (default: ARCHITEKTA_ROOT, else the current folder).",
    ),
    output_format: str = typer.Option(
        "text", "--format", help="Report format: `text`, or `sarif` for a findings log."
    ),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="File of the report; standard output by default."
    ),
    report_from: Optional[Path] = typer.Option(
        None,
        "--report-from",
        help="Folder holding the root, such as the repository that composes it as a submodule;"
        " the report states its paths from this folder. The root by default.",
    ),
) -> None:
    """
    Check the repository at the root against a policy of format `architekta:component-policy@1`.

    The exit status is 0 when no finding is reported, 1 when one is, and 2 when the check cannot
    run: a missing extra `components`, an unreadable or invalid policy, layout or registry, a
    `.gitmodules` that Git refuses, a root that is not a folder, or a folder of the report that
    does not hold the root.
    """
    check_format(output_format)
    try:
        findings, stopped = _run_check(policy, root, report_from)
        # pylint: disable-next=import-outside-toplevel
        from .rules import RULES
    except ImportError as error:
        typer.echo(
            f"architekta: components needs the extra architekta[components]: {error}",
            err=True,
        )
        raise typer.Exit(EXIT_ERROR) from error
    finish(RULES, findings, stopped, output_format, output)


def _run_check(
    policy: Path, root: Path, report_from: Optional[Path]
) -> tuple[list[Finding], str | None]:
    """
    Run the check and state its findings from the folder of the report.

    Returns
    -------
    tuple[list[Finding], str | None]
        The findings, and the reason why the check stopped, or ``None`` when it ran.

    Raises
    ------
    ImportError
        When the extra ``components`` is not installed.
    """
    # pylint: disable=import-outside-toplevel
    from .contracts import ComponentsError
    from .policy import load_policy
    from .rules import check_components

    # pylint: enable=import-outside-toplevel
    try:
        root, prefix = locate_root(root, report_from)
        # Git lists no file in a missing folder, so its check would pass with no finding.
        if not root.is_dir():
            raise ValueError(f"the root {root} is not a folder")
        findings = relocate(
            check_components(load_policy(policy), root),
            prefix,
        )
    except (ComponentsError, ValueError) as error:
        return [], str(error)
    return findings, None
