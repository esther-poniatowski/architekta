"""
The findings of a check of Architekta and their report.

A module of a check, such as ``architekta.layout`` or ``architekta.components``, declares its own
catalogue of rules and produces findings; this module holds the models that both share and writes
their report: a findings log in the profile of Elenchos, or text lines. It knows no rule.
When a repository composes the checked one, the paths of the findings are stated from its root.

Each finding is located at a file or a folder of the repository, relative to its root, with the
line and the column of its offending text when it has one. The discriminator is the offending
content, so that two findings of one rule at one file keep distinct identities. The writer of
``elenchos_profile`` builds the log in the canonical form of the profile; the module imports it
when it writes a log, since the extras of the checks install it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import PurePosixPath
from typing import Any, Sequence

from . import __version__

TOOL = "architekta"
"""Driver name of the log."""


@dataclass(frozen=True)
class Rule:
    """
    A rule of a check: its identifier and its description.

    Attributes
    ----------
    identifier : str
        The identifier, of the form ``<group>/<name>``, unique within the catalogue of a check.
    description : str
        One sentence that states the violation.
    """

    identifier: str
    description: str


@dataclass(frozen=True)
class Finding:
    """
    One violation of a rule.

    Attributes
    ----------
    rule : Rule
        The rule broken.
    path : str
        The file, or the folder ending with ``/``, relative to the root of the repository.
    discriminator : str
        The offending content, which tells apart two findings of one rule at one path.
    message : str
        The explanation.
    position : tuple[int, int] | None
        The line and the column of the offending text, None for a whole file or folder.
    """

    rule: Rule
    path: str
    discriminator: str
    message: str
    position: tuple[int, int] | None = None


def relocate(findings: Sequence[Finding], prefix: PurePosixPath) -> list[Finding]:
    """
    State the paths of findings from a folder that holds the checked repository.

    Parameters
    ----------
    findings : Sequence[Finding]
        The findings, each located from the root of the checked repository.
    prefix : PurePosixPath
        The path of that root from the folder.

    Examples
    --------
    >>> rule = Rule("tree/oversized", "A tracked file exceeds the size limit.")
    >>> found = Finding(rule, "data/", "data", "large")
    >>> relocate([found], PurePosixPath("projects/one"))[0].path
    'projects/one/data/'
    >>> relocate([found], PurePosixPath("."))[0].path
    'data/'
    """
    if prefix == PurePosixPath("."):
        return list(findings)
    return [
        replace(finding, path=f"{prefix.as_posix()}/{finding.path}")
        for finding in findings
    ]


def sarif_log(
    rules: Sequence[Rule], findings: Sequence[Finding], stopped: str | None = None
) -> dict[str, Any]:
    """
    Write the findings log of one run of a check, in the canonical form of the profile.

    Parameters
    ----------
    rules : Sequence[Rule]
        The catalogue of the check, listed in the log whether or not a rule fires.
    findings : Sequence[Finding]
        The findings of the run.
    stopped : str, optional
        Why the check could not run; the log then holds a failed run without results.

    Returns
    -------
    dict[str, Any]
        A SARIF 2.1.0 log with one run, which ``elenchos_profile.log_text`` writes as its
        canonical text.

    Raises
    ------
    ValueError
        If a finding names a rule absent from the catalogue, or two rules share an identifier.
    """
    # pylint: disable-next=import-outside-toplevel
    import elenchos_profile as profile

    tool = profile.Tool(
        name=TOOL,
        version=__version__,
        rules=[
            profile.Rule(rule.identifier, rule.description, "error") for rule in rules
        ],
    )
    if stopped is not None:
        return profile.build_log(tool, [], profile.Incomplete([stopped], begun=False))
    return profile.build_log(
        tool,
        [
            profile.Finding(
                rule_id=finding.rule.identifier,
                message=finding.message,
                resource=f"path:{finding.path}",
                region=(
                    None
                    if finding.position is None
                    else profile.Region(*finding.position)
                ),
                discriminator=finding.discriminator,
            )
            for finding in findings
        ],
    )


def text_lines(findings: Sequence[Finding]) -> list[str]:
    """
    Write one line per finding, then the count of findings.

    Examples
    --------
    >>> rule = Rule("tree/tracked", "Git tracks a path that the layout keeps untracked.")
    >>> text_lines([Finding(rule, "data/a.csv", "data/a.csv", "tracked", (3, 1))])
    ['data/a.csv:3:1: tree/tracked: tracked', '1 findings']
    """
    lines = []
    for finding in findings:
        place = (
            f":{finding.position[0]}:{finding.position[1]}" if finding.position else ""
        )
        lines.append(
            f"{finding.path}{place}: {finding.rule.identifier}: {finding.message}"
        )
    lines.append(f"{len(findings)} findings")
    return lines
