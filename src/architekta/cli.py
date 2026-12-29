"""Command-line interface for the ``architekta`` package.

Defines commands available via ``python -m architekta`` or ``architekta`` if
installed as a script. Top-level commands:

- ``info`` — Display diagnostic information.

Subcommand groups are mounted on the root application from sibling packages:
``env`` (environment management), ``github`` (repository management), ``description`` (the
description of a repository, from its README), ``layout`` (the check
of a repository against its layout) and ``components`` (the check of its submodules, copied
components and nested worktrees). The command
``rename`` (cross-surface project rename pipeline) is a plain command, so that its options
may follow its positional names.
"""

import typer
from . import info, __version__
from .components.commands import app as components_app
from .description.commands import app as description_app
from .env.commands import app as env_app
from .github.commands import app as github_app
from .layout.commands import app as layout_app
from .rename.commands import rename

# --- Main application instance --------------------------------------------------------------------

app = typer.Typer(add_completion=False, no_args_is_help=True)


# --- Global Commands ------------------------------------------------------------------------------


@app.command("info")
def cli_info() -> None:
    """Display version and platform diagnostics."""
    typer.echo(info())


def _print_version(value: bool) -> None:
    """Print the package version and exit, before any command is required."""
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main_callback(
    # Typer reads the option from the signature, and the eager callback handles its value.
    version: bool = typer.Option(  # pylint: disable=unused-argument
        False,
        "--version",
        "-v",
        callback=_print_version,
        is_eager=True,
        help="Show the package version and exit.",
    )
) -> None:
    """Root command for the package command-line interface."""


# --- Commands for Environment Management ----------------------------------------------------------

app.add_typer(env_app, name="env")

# --- Commands for GitHub Repository Management ----------------------------------------------------

app.add_typer(github_app, name="github")

# --- Commands for the Description of a Repository ------------------------------------------------

app.add_typer(description_app, name="description")

# --- Commands for the Layout of a Repository ------------------------------------------------------

app.add_typer(layout_app, name="layout")

# --- Commands for the Components of a Repository -------------------------------------------------

app.add_typer(components_app, name="components")

# --- Cross-surface Project Rename -----------------------------------------------------------------

app.command(
    "rename",
    help=(
        "Rename a project in its folder, remote, workspaces, environment, package and dependents, "
        "and list the other mentions of its name."
    ),
)(rename)
