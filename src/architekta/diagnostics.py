"""Structured diagnostic output for CLI commands."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import typer


class DiagnosticLevel(Enum):
    """Outcome that a diagnostic line reports, whose value is the tag printed before the line.

    `WARN` and `ERROR` lines go to the standard error, the others to the standard output.
    """

    OK = "OK"
    SKIP = "SKIP"
    WARN = "WARN"
    ERROR = "ERR"
    DRY = "DRY"
    SET = "SET"


@dataclass(frozen=True)
class DiagnosticEntry:
    """One diagnostic line: its level, the object that it concerns, and its message.

    An empty `context` stands for a message that concerns the whole command.
    """

    level: DiagnosticLevel
    context: str
    message: str


def emit(entry: DiagnosticEntry) -> None:
    """Print a diagnostic line, on the standard error for a warning or an error.

    Parameters
    ----------
    entry : DiagnosticEntry
        Line to print, as ``[TAG] context: message``, without ``context:`` when it is empty.
    """
    tag = f"[{entry.level.value}]"
    prefix = f"{tag:<7} {entry.context}: " if entry.context else f"{tag:<7} "
    is_error = entry.level in (DiagnosticLevel.ERROR, DiagnosticLevel.WARN)
    typer.echo(f"{prefix}{entry.message}", err=is_error)
