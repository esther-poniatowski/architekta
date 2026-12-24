"""
The report of a check of a layout: its findings log, or text lines.

The log lists the catalogue `RULES` of a layout, so that a reader of the log learns every rule that
the check applied, including those without findings. The writing itself belongs to
`architekta.findings`, which the checks of Architekta share.
"""

from typing import Any, Sequence

from ..findings import Finding, text_lines
from ..findings import sarif_log as _write_log
from .rules import RULES

__all__ = ["sarif_log", "text_lines"]


def sarif_log(
    findings: Sequence[Finding], stopped: str | None = None
) -> dict[str, Any]:
    """
    Write the findings log of a check of a layout.

    Parameters
    ----------
    findings : Sequence[Finding]
        The findings of the check.
    stopped : str, optional
        Why the check could not run; the log then holds a failed run without results.
    """
    return _write_log(RULES, findings, stopped)
