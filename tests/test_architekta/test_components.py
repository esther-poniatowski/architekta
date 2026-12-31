"""Tests of the check of components on repositories where each rule is broken once.

The fixture repository holds a clean submodule of an intact kind, a copied component with its
registry, its patch and its shipped data, and a submodule of a free kind. Each test plants one
violation and compares the findings with the rule that the violation breaks.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from architekta.cli import app
from architekta.components.contracts import ComponentsError
from architekta.infrastructure import REPOSITORY_VARIABLES, clean_environment
from architekta.components.policy import load_policy
from architekta.components.rules import RULES, check_components
from architekta.findings import Finding, sarif_log

WORLD = b'{"world": "fixture"}\n'

LAYOUT: dict[str, Any] = {
    "_schema": "architekta:layout@1",
    "exclude": ["fixtures/**"],
    "folders": [
        {"id": "code-component", "match": "vendor/*", "exclude": ["vendor/patches"]},
        {"id": "tool-copy", "match": "tools/*"},
        {"id": "project", "match": "projects/*"},
        {"id": "misc", "match": "misc/*"},
    ],
}

POLICY: dict[str, Any] = {
    "_schema": "architekta:component-policy@1",
    "layout": "layout.yml",
    "kinds": {
        "code-component": {
            "checkout": "intact",
            # A limit of 1048 bytes: the shipped file of the fixture stays below it.
            "registry": {"file": "METADATA.yml", "shipped_data_mib": 0.001},
        },
        "tool-copy": {"checkout": "intact"},
        "project": {"checkout": "free"},
    },
    "worktree_exemptions": [".agent-work", "artifacts/**/deploy"],
}


def git(root: Path, *args: str) -> str:
    """Run Git in a folder of the fixture and return its output."""
    completed = subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    )
    return completed.stdout.strip()


def repository(root: Path) -> Path:
    """Create a repository with one commit."""
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "--quiet")
    git(root, "config", "user.email", "tests@example.org")
    git(root, "config", "user.name", "Component tests")
    (root / "README.md").write_text("# Fixture\n", encoding="utf-8")
    git(root, "add", "README.md")
    git(root, "commit", "--quiet", "-m", "Initialize the fixture")
    return root


def submodule(root: Path, relative: str, name: str | None = None) -> Path:
    """Create a repository at a path of the root, declare it, and record its gitlink."""
    checkout = repository(root / relative)
    with (root / ".gitmodules").open("a", encoding="utf-8") as stream:
        stream.write(
            f'[submodule "{name or relative}"]\n\tpath = {relative}\n\turl = ../x.git\n'
        )
    commit = git(checkout, "rev-parse", "HEAD")
    git(root, "update-index", "--add", "--cacheinfo", f"160000,{commit},{relative}")
    return checkout


def gitlink(root: Path, relative: str) -> Path:
    """Create a repository at a path of the root and record its gitlink, without a section."""
    checkout = repository(root / relative)
    commit = git(checkout, "rev-parse", "HEAD")
    git(root, "update-index", "--add", "--cacheinfo", f"160000,{commit},{relative}")
    return checkout


def write(path: Path, data: Any) -> Path:
    """Write a YAML file, creating its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def entry(name: str, mode: str, **fields: Any) -> dict[str, Any]:
    """Return a registry entry with the required fields."""
    return {
        "name": name,
        "owner": "Someone Else",
        "licence": "MIT",
        "upstream": "https://example.org/x",
        "mode": mode,
        "received": "2026-11-08",
        **fields,
    }


def registry(root: Path, entries: list[dict[str, Any]]) -> Path:
    """Write the registry of the components of `vendor/`."""
    return write(
        root / "vendor/METADATA.yml",
        {"_schema": "architekta:components@1", "components": entries},
    )


def fixture(tmp_path: Path, policy: dict[str, Any] | None = None) -> tuple[Path, Path]:
    """
    Create the clean fixture: its policy, its layout and its repository.

    Returns
    -------
    tuple[Path, Path]
        The policy file and the root of the repository.
    """
    write(tmp_path / "config/layout.yml", LAYOUT)
    policy_file = write(tmp_path / "config/policy.yml", policy or POLICY)
    root = repository(tmp_path / "repo")
    (root / "vendor/lib").mkdir(parents=True)
    (root / "vendor/lib/code.py").write_text("\n", encoding="utf-8")
    (root / "vendor/lib/world.json").write_bytes(WORLD)
    (root / "vendor/patches/lib").mkdir(parents=True)
    (root / "vendor/patches/lib/fix.patch").write_text("\n", encoding="utf-8")
    shipped = {
        "path": "world.json",
        "sha256": hashlib.sha256(WORLD).hexdigest(),
        "bytes": len(WORLD),
    }
    submodule(root, "vendor/sub")
    registry(
        root,
        [
            entry(
                "lib", "copy", patches=["patches/lib/fix.patch"], shipped_data=[shipped]
            ),
            entry("sub", "submodule"),
        ],
    )
    submodule(root, "tools/tool")
    submodule(root, "projects/study")
    git(root, "add", "--all")
    git(root, "commit", "--quiet", "-m", "Hold the components")
    return policy_file, root


def found(policy: Path, root: Path) -> list[tuple[str, str]]:
    """Return the rule and the path of each finding."""
    return [
        (finding.rule.identifier, finding.path)
        for finding in check_components(load_policy(policy), root)
    ]


def test_the_clean_fixture_passes(tmp_path: Path) -> None:
    """The fixture breaks no rule."""
    assert found(*fixture(tmp_path)) == []


# --- Declarations of .gitmodules -----------------------------------------------------------------


def test_a_gitlink_without_section_is_undeclared(tmp_path: Path) -> None:
    """A gitlink that no section declares is reported at its folder."""
    policy, root = fixture(tmp_path)
    gitlink(root, "tools/other")
    assert found(policy, root) == [("submodule/undeclared", "tools/other/")]


def test_a_section_without_path_is_reported_by_its_name(tmp_path: Path) -> None:
    """A section without path is reported at .gitmodules, with the quoted name unquoted."""
    policy, root = fixture(tmp_path)
    with (root / ".gitmodules").open("a", encoding="utf-8") as stream:
        stream.write('[submodule "a.b c"]\n\turl = ../x.git\n')
    findings = check_components(load_policy(policy), root)
    assert [
        (item.rule.identifier, item.path, item.discriminator) for item in findings
    ] == [("submodule/no-path", ".gitmodules", "a.b c")]


def test_two_sections_of_one_path_are_reported(tmp_path: Path) -> None:
    """The second section that declares a path is reported, and the first is checked."""
    policy, root = fixture(tmp_path)
    with (root / ".gitmodules").open("a", encoding="utf-8") as stream:
        stream.write('[submodule "twin"]\n\tpath = tools/tool\n\turl = ../x.git\n')
    assert found(policy, root) == [("submodule/duplicate-path", "tools/tool/")]


def test_a_section_without_gitlink_is_reported(tmp_path: Path) -> None:
    """A section whose path holds no gitlink is reported."""
    policy, root = fixture(tmp_path)
    with (root / ".gitmodules").open("a", encoding="utf-8") as stream:
        stream.write('[submodule "ghost"]\n\tpath = tools/ghost\n\turl = ../x.git\n')
    assert found(policy, root) == [("submodule/no-gitlink", "tools/ghost/")]


def test_a_section_only_in_an_include_is_not_declared(tmp_path: Path) -> None:
    """Git ignores an include in .gitmodules, so a section held by the included file declares
    nothing."""
    policy, root = fixture(tmp_path)
    extra = root / "extra.gitmodules"
    extra.write_text('[submodule "hidden"]\n\tpath = tools/hidden\n', encoding="utf-8")
    with (root / ".gitmodules").open("a", encoding="utf-8") as stream:
        stream.write("[include]\n\tpath = extra.gitmodules\n")
    gitlink(root, "tools/hidden")
    assert found(policy, root) == [("submodule/undeclared", "tools/hidden/")]


def test_a_malformed_gitmodules_stops_the_check(tmp_path: Path) -> None:
    """A .gitmodules that Git refuses stops the check."""
    policy, root = fixture(tmp_path)
    (root / ".gitmodules").write_text("[submodule\n", encoding="utf-8")
    with pytest.raises(ComponentsError, match="config"):
        check_components(load_policy(policy), root)


# --- Submodules ----------------------------------------------------------------------------------


def test_a_submodule_outside_an_admitting_kind_is_reported(tmp_path: Path) -> None:
    """A submodule of a kind absent from the policy, or of no kind, is reported."""
    policy, root = fixture(tmp_path)
    submodule(root, "misc/one")
    submodule(root, "elsewhere/two")
    findings = check_components(load_policy(policy), root)
    assert [(item.path, item.message) for item in findings] == [
        ("elsewhere/two/", "no kind of folder of the layout matches the path"),
        ("misc/one/", "the kind misc admits no submodule"),
    ]


def test_a_copy_kind_admits_no_submodule(tmp_path: Path) -> None:
    """A kind of the policy without `checkout` admits no submodule."""
    policy = {**POLICY, "kinds": {**POLICY["kinds"], "tool-copy": {}}}
    with pytest.raises(ComponentsError, match="tool-copy"):
        # The contract requires at least one key in the rules of a kind.
        load_policy(fixture(tmp_path, policy)[0])
    copies = {
        **POLICY,
        "kinds": {
            **POLICY["kinds"],
            "tool-copy": {"registry": {"file": "R.yml", "shipped_data_mib": 1}},
        },
    }
    policy_file = write(tmp_path / "config/copies.yml", copies)
    root = tmp_path / "repo"
    assert ("submodule/kind", "tools/tool/") in found(policy_file, root)


def test_an_intact_submodule_at_another_commit_is_reported(tmp_path: Path) -> None:
    """The checkout of an intact submodule must equal its gitlink."""
    policy, root = fixture(tmp_path)
    tool = root / "tools/tool"
    (tool / "new.txt").write_text("new\n", encoding="utf-8")
    git(tool, "add", "new.txt")
    git(tool, "commit", "--quiet", "-m", "Advance the tool")
    assert found(policy, root) == [("submodule/checkout", "tools/tool/")]


@pytest.mark.parametrize("change", ["edited", "staged", "untracked"])
def test_an_intact_submodule_with_a_change_is_reported(
    tmp_path: Path, change: str
) -> None:
    """A tracked, staged or untracked change in an intact submodule is reported."""
    policy, root = fixture(tmp_path)
    component = root / "vendor/sub"
    if change == "edited":
        (component / "README.md").write_text("changed\n", encoding="utf-8")
    else:
        (component / "new.txt").write_text("new\n", encoding="utf-8")
        if change == "staged":
            git(component, "add", "new.txt")
    findings = check_components(load_policy(policy), root)
    assert [(item.rule.identifier, item.path, item.message) for item in findings] == [
        ("submodule/dirty", "vendor/sub/", "1 changed path in the checkout")
    ]


def test_a_nested_change_cannot_be_ignored(tmp_path: Path) -> None:
    """A change in a submodule of a submodule counts, whatever its `ignore` setting."""
    policy, root = fixture(tmp_path)
    tool = root / "tools/tool"
    nested = submodule(tool, "vendor/nested")
    git(tool, "config", "-f", ".gitmodules", "submodule.vendor/nested.ignore", "all")
    git(tool, "add", ".gitmodules")
    git(tool, "commit", "--quiet", "-m", "Declare the nested dependency")
    git(
        root,
        "update-index",
        "--cacheinfo",
        f"160000,{git(tool, 'rev-parse', 'HEAD')},tools/tool",
    )
    (nested / "untracked.txt").write_text("change\n", encoding="utf-8")
    assert found(policy, root) == [("submodule/dirty", "tools/tool/")]


def test_a_free_submodule_may_change(tmp_path: Path) -> None:
    """The checkout of a submodule of a free kind is not checked."""
    policy, root = fixture(tmp_path)
    (root / "projects/study/README.md").write_text("changed\n", encoding="utf-8")
    assert found(policy, root) == []


def test_an_uninitialized_submodule_is_skipped(tmp_path: Path) -> None:
    """A submodule without checkout is neither compared nor inspected."""
    policy, root = fixture(tmp_path)
    tool = root / "tools/tool"
    (tool / "README.md").write_text("changed\n", encoding="utf-8")
    subprocess.run(["rm", "-rf", str(tool / ".git")], check=True)
    assert found(policy, root) == []


def test_submodules_ignore_the_variables_of_a_hook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A hook binds Git to the repository of the hook, which the Git of a submodule must not read.

    With the variables kept, ``git rev-parse HEAD`` in a submodule would read the commit of the
    root, and every intact submodule would be reported at another commit.
    """
    policy, root = fixture(tmp_path)
    monkeypatch.setenv("GIT_DIR", str(root / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(root / ".git/index"))
    monkeypatch.setenv("GIT_WORK_TREE", str(root))
    (root / "vendor/sub/README.md").write_text("changed\n", encoding="utf-8")
    assert found(policy, root) == [("submodule/dirty", "vendor/sub/")]
    assert not set(REPOSITORY_VARIABLES) & set(clean_environment())


# --- Components and their registries -------------------------------------------------------------


def test_a_component_without_entry_is_unregistered(tmp_path: Path) -> None:
    """A folder of the kind without entry is reported; the folder of patches is no component."""
    policy, root = fixture(tmp_path)
    (root / "vendor/other").mkdir()
    (root / "vendor/other/code.py").write_text("\n", encoding="utf-8")
    git(root, "add", "vendor/other")
    assert found(policy, root) == [("component/unregistered", "vendor/other/")]


def test_an_absent_registry_leaves_each_component_unregistered(tmp_path: Path) -> None:
    """Without registry, each component of the kind is reported."""
    policy, root = fixture(tmp_path)
    (root / "vendor/METADATA.yml").unlink()
    findings = check_components(load_policy(policy), root)
    assert [(item.rule.identifier, item.path) for item in findings] == [
        ("component/unregistered", "vendor/lib/"),
        ("component/unregistered", "vendor/sub/"),
    ]
    assert "absent" in findings[0].message


def test_an_excluded_component_is_not_checked(tmp_path: Path) -> None:
    """The exclusions of the layout remove a folder from the components of a kind."""
    policy = write(
        tmp_path / "config/excluding.yml",
        {**POLICY, "layout": "excluding-layout.yml"},
    )
    fixture(tmp_path)
    write(
        tmp_path / "config/excluding-layout.yml",
        {**LAYOUT, "exclude": ["vendor/other/**"]},
    )
    root = tmp_path / "repo"
    (root / "vendor/other").mkdir()
    (root / "vendor/other/code.py").write_text("\n", encoding="utf-8")
    git(root, "add", "vendor/other")
    assert found(policy, root) == []


def test_an_entry_without_folder_is_missing(tmp_path: Path) -> None:
    """An entry without its folder is reported at the registry."""
    policy, root = fixture(tmp_path)
    data = yaml.safe_load((root / "vendor/METADATA.yml").read_text(encoding="utf-8"))
    registry(root, [*data["components"], entry("gone", "copy")])
    assert found(policy, root) == [("component/missing", "vendor/METADATA.yml")]


def test_a_mode_contradicting_the_index_is_reported(tmp_path: Path) -> None:
    """A copy held as a gitlink, or a submodule held as files, contradicts its entry."""
    policy, root = fixture(tmp_path)
    data = yaml.safe_load((root / "vendor/METADATA.yml").read_text(encoding="utf-8"))
    swapped = [
        {**item, "mode": "submodule" if item["mode"] == "copy" else "copy"}
        for item in data["components"]
    ]
    for item in swapped:
        item.pop("shipped_data", None)
    registry(root, swapped)
    assert found(policy, root) == [
        ("component/mode", "vendor/lib/"),
        ("component/mode", "vendor/sub/"),
    ]


def test_an_absent_patch_is_reported(tmp_path: Path) -> None:
    """A patch is named from the folder of the registry, and an absent one is reported."""
    policy, root = fixture(tmp_path)
    (root / "vendor/patches/lib/fix.patch").unlink()
    assert found(policy, root) == [("component/patch", "vendor/patches/lib/fix.patch")]


def test_shipped_data_absent_altered_or_too_large_is_reported(tmp_path: Path) -> None:
    """Each shipped data file must be present, unaltered, and within the limit."""
    policy, root = fixture(tmp_path)
    large = b"x" * 2000
    data = yaml.safe_load((root / "vendor/METADATA.yml").read_text(encoding="utf-8"))
    lib = data["components"][0]
    lib["shipped_data"] += [
        {"path": "absent.json", "sha256": "a" * 64, "bytes": 3},
        {
            "path": "large.json",
            "sha256": hashlib.sha256(large).hexdigest(),
            "bytes": 2000,
        },
    ]
    registry(root, data["components"])
    (root / "vendor/lib/large.json").write_bytes(large)
    (root / "vendor/lib/world.json").write_bytes(WORLD + b" ")
    findings = check_components(load_policy(policy), root)
    assert sorted((item.path, item.message) for item in findings) == [
        ("vendor/lib/absent.json", "absent"),
        ("vendor/lib/large.json", "larger than the limit of shipped data"),
        ("vendor/lib/world.json", "differs from its size or digest in the registry"),
    ]


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (lambda data: data["components"][0].pop("licence"), "licence"),
        (lambda data: data.pop("_schema"), "_schema"),
        (lambda data: data["components"][1].update(commit="abcdef1"), "/components/1"),
        (
            lambda data: data["components"].append(dict(data["components"][0])),
            "two entries",
        ),
        (
            lambda data: data["components"][0].update(received="yesterday"),
            "/components/0/received",
        ),
    ],
    ids=["no-licence", "unbound", "submodule-commit", "duplicate", "received-date"],
)
def test_an_invalid_registry_stops_the_check(
    tmp_path: Path, edit: Any, message: str
) -> None:
    """A registry that breaks its contract, or names one component twice, stops the check."""
    policy, root = fixture(tmp_path)
    data = yaml.safe_load((root / "vendor/METADATA.yml").read_text(encoding="utf-8"))
    edit(data)
    write(root / "vendor/METADATA.yml", data)
    with pytest.raises(ComponentsError, match=message):
        check_components(load_policy(policy), root)


# --- Nested worktrees ----------------------------------------------------------------------------


def test_an_undeclared_worktree_is_reported(tmp_path: Path) -> None:
    """A nested worktree that no section declares is reported, and its content is not walked."""
    policy, root = fixture(tmp_path)
    repository(root / "notes/scratch")
    repository(root / "notes/scratch/inner")
    assert found(policy, root) == [("worktree/undeclared", "notes/scratch/")]


def test_exempt_folders_may_hold_worktrees(tmp_path: Path) -> None:
    """The exemptions are globs anchored at the root."""
    policy, root = fixture(tmp_path)
    repository(root / ".agent-work/candidate")
    deployment = repository(root / "artifacts/poster/a/deploy")
    (deployment / "derived.txt").write_text("output\n", encoding="utf-8")
    repository(root / "x/artifacts/a/deploy")
    assert found(policy, root) == [("worktree/undeclared", "x/artifacts/a/deploy/")]


def test_a_false_git_marker_is_no_worktree(tmp_path: Path) -> None:
    """A file named .git that Git does not read marks no worktree."""
    policy, root = fixture(tmp_path)
    (root / "archive/fixture").mkdir(parents=True)
    (root / "archive/fixture/.git").write_text("not Git metadata\n", encoding="utf-8")
    assert found(policy, root) == []


def test_worktrees_inside_a_submodule_are_not_walked(tmp_path: Path) -> None:
    """The content of a declared submodule belongs to another repository."""
    policy, root = fixture(tmp_path)
    repository(root / "projects/study/vendor/tool")
    repository(root / "vendor/sub/nested")
    findings = found(policy, root)
    assert ("worktree/undeclared", "projects/study/vendor/tool/") not in findings
    assert not any(rule == "worktree/undeclared" for rule, _ in findings)


# --- A folder without Git ------------------------------------------------------------------------


def test_a_folder_without_git_holds_no_gitlink(tmp_path: Path) -> None:
    """Without .git, each file counts as tracked and each section lacks its gitlink."""
    write(tmp_path / "config/layout.yml", LAYOUT)
    policy = write(tmp_path / "config/policy.yml", POLICY)
    root = tmp_path / "plain"
    (root / "vendor/lib").mkdir(parents=True)
    (root / "vendor/lib/code.py").write_text("\n", encoding="utf-8")
    (root / ".gitmodules").write_text(
        '[submodule "tool"]\n\tpath = tools/tool\n', encoding="utf-8"
    )
    assert found(policy, root) == [
        ("submodule/no-gitlink", "tools/tool/"),
        ("component/unregistered", "vendor/lib/"),
    ]


# --- The policy ----------------------------------------------------------------------------------


def test_a_policy_completes_the_policy_that_it_extends(tmp_path: Path) -> None:
    """A policy merges over its parent: mappings by key, lists united, paths from each file."""
    write(tmp_path / "shared/layout.yml", LAYOUT)
    write(
        tmp_path / "shared/common.yml",
        {
            "_schema": "architekta:component-policy@1",
            "layout": "layout.yml",
            "worktree_exemptions": [".agent-tmp"],
        },
    )
    child = write(
        tmp_path / "policies/child.yml",
        {
            "_schema": "architekta:component-policy@1",
            "extends": "../shared/common.yml",
            "kinds": {"tool-copy": {"checkout": "free"}},
            "worktree_exemptions": [".agent-work"],
        },
    )
    policy = load_policy(child)
    assert policy.layout.path == (tmp_path / "shared/layout.yml").resolve()
    assert policy.worktree_exemptions == (".agent-tmp", ".agent-work")
    assert policy.kinds["tool-copy"].checkout == "free"


def edited(change: dict[str, Any]) -> dict[str, Any]:
    """Return the policy of the fixture with some keys replaced."""
    return {**POLICY, **change}


@pytest.mark.parametrize(
    ("policy", "message"),
    [
        (
            edited({"kinds": {"absent-kind": {"checkout": "free"}}}),
            "absent from the layout",
        ),
        (
            edited({"kinds": {"misc": {"registry": {"file": "R.yml"}}}}),
            "shipped_data_mib",
        ),
        (edited({"extends": "policy.yml"}), "extends itself"),
        (edited({"layout": "absent.yml"}), "the layout cannot be loaded"),
        (edited({"unknown": 1}), "unknown"),
        ({"_schema": "architekta:component-policy@1"}, "name no layout"),
    ],
    ids=[
        "absent-kind",
        "registry-limit",
        "loop",
        "absent-layout",
        "unknown-key",
        "no-layout",
    ],
)
def test_an_invalid_policy_is_refused(
    tmp_path: Path, policy: dict[str, Any], message: str
) -> None:
    """A policy that breaks its contract, or names what it lacks, stops the check."""
    write(tmp_path / "config/layout.yml", LAYOUT)
    with pytest.raises(ComponentsError, match=message):
        load_policy(write(tmp_path / "config/policy.yml", policy))


def test_a_registry_needs_the_folders_of_one_folder(tmp_path: Path) -> None:
    """The glob of a kind with a registry must name the folders of one literal folder."""
    layout = {**LAYOUT, "folders": [{"id": "deep", "match": "vendor/**"}]}
    write(tmp_path / "config/layout.yml", layout)
    policy = edited(
        {"kinds": {"deep": {"registry": {"file": "R.yml", "shipped_data_mib": 1}}}}
    )
    with pytest.raises(ComponentsError, match="vendor/\\*\\*"):
        load_policy(write(tmp_path / "config/policy.yml", policy))


def test_a_condition_before_a_kind_of_the_policy_stops_the_check(
    tmp_path: Path,
) -> None:
    """The check does not read a condition `when`, so a folder of tracked files that it might
    classify stops the check; a gitlink is never of a kind with a condition."""
    layout = {
        **LAYOUT,
        "folders": [
            {
                "id": "note-folder",
                "match": "tools/*",
                "when": {"file": "index.md", "key": "kind", "equals": "note"},
            },
            *LAYOUT["folders"],
        ],
    }
    policy, root = fixture(tmp_path)
    write(tmp_path / "config/layout.yml", layout)
    assert found(policy, root) == []
    (root / "tools/notes").mkdir()
    (root / "tools/notes/index.md").write_text("# Notes\n", encoding="utf-8")
    git(root, "add", "tools/notes")
    with pytest.raises(ComponentsError, match="note-folder"):
        check_components(load_policy(policy), root)


# --- The command and its report ------------------------------------------------------------------


def run_check(*options: str) -> Any:
    """Invoke `architekta components check` with a findings log on standard output."""
    return CliRunner().invoke(
        app, ["components", "check", "--format", "sarif", *options]
    )


def test_the_command_reports_from_the_holder(tmp_path: Path) -> None:
    """The exit status is 1 on a finding, and the paths are stated from the holding folder."""
    policy, root = fixture(tmp_path)
    (root / "vendor/sub/new.txt").write_text("new\n", encoding="utf-8")
    result = run_check(
        "--policy", str(policy), "--root", str(root), "--report-from", str(tmp_path)
    )
    assert result.exit_code == 1, result.output
    results = json.loads(result.output)["runs"][0]["results"]
    assert [
        item["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
        for item in results
    ] == ["repo/vendor/sub/"]


def test_the_command_passes_on_the_clean_fixture(tmp_path: Path) -> None:
    """The exit status is 0 without finding."""
    policy, root = fixture(tmp_path)
    result = CliRunner().invoke(
        app, ["components", "check", "--policy", str(policy), "--root", str(root)]
    )
    assert result.exit_code == 0, result.output
    assert result.output == "0 findings\n"


def test_a_stopped_check_exits_with_status_2(tmp_path: Path) -> None:
    """An invalid registry stops the check, and the log holds a failed run."""
    policy, root = fixture(tmp_path)
    (root / "vendor/METADATA.yml").write_text("components: 1\n", encoding="utf-8")
    result = run_check("--policy", str(policy), "--root", str(root))
    assert result.exit_code == 2, result.output
    run = json.loads(result.output)["runs"][0]
    assert run["invocations"][0]["executionSuccessful"] is False


def test_a_missing_root_stops_the_check(tmp_path: Path) -> None:
    """A root that is not a folder stops the check, instead of passing with no finding."""
    policy, _ = fixture(tmp_path)
    result = run_check("--policy", str(policy), "--root", str(tmp_path / "absent"))
    assert result.exit_code == 2, result.output
    run = json.loads(result.output)["runs"][0]
    assert (
        "is not a folder"
        in run["invocations"][0]["toolExecutionNotifications"][0]["message"]["text"]
    )


def test_the_log_conforms_to_the_findings_profile(tmp_path: Path) -> None:
    """The log of findings, and the log of a stopped check, conform to the profile of Elenchos."""
    profile = importlib.import_module("elenchos_profile")
    policy, root = fixture(tmp_path)
    gitlink(root, "tools/other")
    findings: list[Finding] = check_components(load_policy(policy), root)
    assert findings
    assert profile.violations(sarif_log(RULES, findings)) == []
    assert profile.violations(sarif_log(RULES, [], "the policy cannot be read")) == []


def test_the_catalogue_holds_thirteen_rules() -> None:
    """The catalogue lists each rule once, in the groups of the design."""
    identifiers = [rule.identifier for rule in RULES]
    assert len(set(identifiers)) == 13
    assert {identifier.split("/")[0] for identifier in identifiers} == {
        "submodule",
        "component",
        "worktree",
    }
