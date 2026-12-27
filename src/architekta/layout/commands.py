"""CLI commands for the check of a layout.

The repository checked by ``layout check`` is resolved from ``--root``, then from the environment
variable ``ARCHITEKTA_ROOT``, then from the current folder. The check needs the extra ``layout``;
this module imports the check inside the command, so that the other commands of Architekta run
without the extra.
"""

from pathlib import Path
from typing import Optional

import typer

from ..check_report import EXIT_ERROR, check_format, finish, locate_root
from ..findings import Finding, relocate

app = typer.Typer(
    name="layout", no_args_is_help=True, help="Check a repository against its layout."
)


@app.command("check")
# Typer reads each option of the command from one parameter of the function.
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def check(
    layout: Path = typer.Option(
        ..., "--layout", "-l", help="The layout to check against."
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
    anagraphe_config: Optional[Path] = typer.Option(
        None,
        "--anagraphe-config",
        envvar="ARCHITEKTA_ANAGRAPHE_CONFIG",
        help="Configuration of Anagraphe at another place of the root, such as"
        " settings/anagraphe.yml; by default, anagraphe.yml at the root, in .config/"
        " or in config/.",
    ),
    report_from: Optional[Path] = typer.Option(
        None,
        "--report-from",
        help="Folder holding the root, such as the repository that composes it as a submodule;"
        " the report states its paths from this folder. The root by default.",
    ),
) -> None:
    """
    Check the repository at the root against a layout of format `architekta:layout@1`.

    The exit status is 0 when no finding is reported, 1 when one is, and 2 when the check cannot
    run: a missing extra `layout`, an unreadable or invalid layout, a missing or invalid
    configuration of Anagraphe, a root that is not a folder, or a folder of the report that does
    not hold the root.
    """
    check_format(output_format)
    try:
        findings, stopped = _run_check(layout, root, anagraphe_config, report_from)
        # pylint: disable-next=import-outside-toplevel
        from .rules import RULES
    except ImportError as error:
        typer.echo(
            f"architekta: layout needs the extra architekta[layout]: {error}", err=True
        )
        raise typer.Exit(EXIT_ERROR) from error
    finish(RULES, findings, stopped, output_format, output)


def _run_check(
    layout: Path,
    root: Path,
    anagraphe_config: Optional[Path],
    report_from: Optional[Path],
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
        When the extra ``layout`` is not installed.
    """
    # pylint: disable=import-outside-toplevel
    from .anagraphe import AnagrapheReader
    from .declaration import LayoutError, load_layout
    from .rules import check_layout

    # pylint: enable=import-outside-toplevel
    try:
        root, prefix = locate_root(root, report_from)
        findings = relocate(
            check_layout(
                load_layout(layout),
                root,
                AnagrapheReader(
                    root, anagraphe_config.resolve() if anagraphe_config else None
                ),
            ),
            prefix,
        )
    except (LayoutError, ValueError) as error:
        return [], str(error)
    return findings, None
