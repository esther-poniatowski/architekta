"""Test the findings log and the text lines shared by the checks of Architekta."""

from __future__ import annotations

import pytest

from architekta.findings import Finding, Rule, sarif_log, text_lines

TRACKED = Rule("tree/tracked", "Git tracks a path that the layout keeps untracked.")
MISSING = Rule(
    "folder/missing-kind", "A folder lacks a kind of file that its kind requires."
)
CATALOGUE = (TRACKED, MISSING)


def _planted() -> list[Finding]:
    """Return one finding at a file with a position and one at a folder without it."""
    return [
        Finding(
            TRACKED, "data/raw table#1.csv", "data/raw table#1.csv", "tracked", (4, 2)
        ),
        Finding(
            MISSING, "artifacts/poster/", "design-brief", "no file of kind design-brief"
        ),
    ]


def test_log_lists_the_catalogue_and_locates_each_finding() -> None:
    """Each finding keeps its rule, its encoded path, its region and its discriminator."""
    run = sarif_log(CATALOGUE, _planted())["runs"][0]
    assert [rule["id"] for rule in run["tool"]["driver"]["rules"]] == [
        "tree/tracked",
        "folder/missing-kind",
    ]
    first, second = run["results"]
    physical = first["locations"][0]["physicalLocation"]
    assert physical["artifactLocation"]["uri"] == "data/raw%20table%231.csv"
    assert physical["region"] == {"startLine": 4, "startColumn": 2}
    assert first["locations"][0]["logicalLocations"] == [
        {"name": "path:data/raw table%231.csv"}
    ]
    assert "region" not in second["locations"][0]["physicalLocation"]
    assert second["partialFingerprints"] == {"discriminator/v1": "design-brief"}


def test_stopped_run_holds_no_results() -> None:
    """A check that cannot run writes a failed invocation and no results."""
    run = sarif_log(CATALOGUE, [], "the layout cannot be read")["runs"][0]
    assert "results" not in run
    assert run["invocations"][0]["executionSuccessful"] is False


@pytest.mark.parametrize(
    ("rules", "message"),
    [
        ((MISSING,), "absent from the catalogue: tree/tracked"),
        ((TRACKED, TRACKED, MISSING), "share an identifier"),
    ],
)
def test_inconsistent_catalogue_is_refused(
    rules: tuple[Rule, ...], message: str
) -> None:
    """A finding of an unlisted rule, or a duplicated rule, raises instead of writing a log."""
    with pytest.raises(ValueError, match=message):
        sarif_log(rules, _planted())


def test_log_conforms_to_the_findings_profile() -> None:
    """The log of a planted finding, and the log of a stopped run, satisfy the profile.

    Elenchos is a test dependency: its absence fails this test rather than skipping it.
    """
    from elenchos import profile  # pylint: disable=import-outside-toplevel

    assert not profile.violations(sarif_log(CATALOGUE, _planted()))
    assert not profile.violations(sarif_log(CATALOGUE, [], "the layout cannot be read"))


def test_text_lines_end_with_the_count() -> None:
    """A finding without position prints its path alone, before the count."""
    assert text_lines(_planted()) == [
        "data/raw table#1.csv:4:2: tree/tracked: tracked",
        "artifacts/poster/: folder/missing-kind: no file of kind design-brief",
        "2 findings",
    ]
