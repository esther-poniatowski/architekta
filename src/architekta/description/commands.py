"""CLI commands for the description of a repository."""

from __future__ import annotations

from pathlib import Path

import typer

from .rule import NoDescriptionError, readme_description

app = typer.Typer(
    name="description",
    no_args_is_help=True,
    help="Derive the description of a repository from its README.",
)

EXIT_NONE = 1
"""Exit status when the repository has no description."""
EXIT_ERROR = 2
"""Exit status when the path names no folder."""


@app.command("show")
def show(
    path: Path = typer.Argument(
        Path("."), help="Folder of the repository; the current one by default."
    ),
) -> None:
    """
    Print the description of a repository, the first line of prose of its README.

    The exit status is 0 when the description is printed, 1 when the README is absent or holds no
    line of prose, and 2 when the path names no folder.
    """
    if not path.is_dir():
        typer.echo(f"Error: {path} is not a folder.", err=True)
        raise typer.Exit(EXIT_ERROR)
    try:
        typer.echo(readme_description(path))
    except NoDescriptionError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(EXIT_NONE) from exc
