"""CLI commands for the check of a layout.

The repository checked by ``layout check`` is resolved from ``--root``, then from the environment
variable ``ARCHITEKTA_ROOT``, then from the current folder. The check needs the extra ``layout``;
this module imports the check inside the command, so that the other commands of Architekta run
without the extra.
"""

import json
from pathlib import Path, PurePosixPath
from typing import Optional

import typer

from ..findings import Finding

app = typer.Typer(
    name="layout", no_args_is_help=True, help="Check a repository against its layout."
)

EXIT_ERROR = 2
"""Exit status of `layout check` when the check cannot run."""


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
    configuration of Anagraphe, or a folder of the report that does not hold the root.
    """
    if output_format not in ("text", "sarif"):
        typer.echo(
            f"architekta: --format takes text or sarif, not {output_format}", err=True
        )
        raise typer.Exit(EXIT_ERROR)
    try:
        findings, stopped = _run_check(layout, root, anagraphe_config, report_from)
        # pylint: disable-next=import-outside-toplevel
        from .report import sarif_log, text_lines
    except ImportError as error:
        typer.echo(
            f"architekta: layout needs the extra architekta[layout]: {error}", err=True
        )
        raise typer.Exit(EXIT_ERROR) from error
    if output_format == "sarif":
        report = (
            json.dumps(sarif_log(findings, stopped), indent=2, ensure_ascii=False)
            + "\n"
        )
    else:
        report = (
            "\n".join([f"architekta: {stopped}"] if stopped else text_lines(findings))
            + "\n"
        )
    if output is None:
        typer.echo(report, nl=False)
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(report, encoding="utf-8")
    if stopped is not None:
        raise typer.Exit(EXIT_ERROR)
    raise typer.Exit(1 if findings else 0)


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
    from .rules import check_layout, relocate

    # pylint: enable=import-outside-toplevel
    try:
        root = root.resolve()
        base = report_from.resolve() if report_from else root
        if not root.is_relative_to(base):
            raise ValueError(
                f"--report-from {report_from} does not hold the root {root}"
            )
        findings = relocate(
            check_layout(
                load_layout(layout),
                root,
                AnagrapheReader(
                    root, anagraphe_config.resolve() if anagraphe_config else None
                ),
            ),
            PurePosixPath(root.relative_to(base).as_posix()),
        )
    except (LayoutError, ValueError) as error:
        return [], str(error)
    return findings, None
