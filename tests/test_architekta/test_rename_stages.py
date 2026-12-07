"""
test_architekta.test_rename_stages
==================================

Tests of each stage of ``architekta rename`` on a scratch workspace of two repositories.

The workspace is a composing repository, ``lab``, citing the renamed repository ``old-tool``,
which it holds as a submodule at ``projects/old-tool``. ``lab`` depends on the distribution
``old-tool`` in ``pyproject.toml`` and ``environment.yml``, imports its package ``old_tool``, lists
its folder in a VS Code workspace, and cites it in a record by a logical target, a pointer that
the rename leaves to the tool owning it. The commands ``gh`` and ``conda`` are recorded instead of
being run; every Git command runs.

See Also
--------
architekta.rename.stages, architekta.rename.places
    Tested modules.
"""

import subprocess
from pathlib import Path

import pytest

from architekta.infrastructure import CommandResult, GithubSlug, parse_github_remote
from architekta.rename.pipeline import run_rename_pipeline
from architekta.rename.places import (
    PlaceEditError,
    Renaming,
    edit_imports,
    edit_pyproject,
    rewrite_folder_path,
    rewrite_github_url,
    rewrite_requirement,
)

OLD_REMOTE = "git@github.com:owner/old-tool.git"
NEW_REMOTE = "git@github.com:owner/new-tool.git"
PIN = "git+https://github.com/owner/old-tool.git@0123abc"

#: The renamed repository.
RENAMED = {
    "pyproject.toml": (
        '[project]\nname = "old-tool"\ndependencies = ["pyyaml"]\n\n'
        '[project.optional-dependencies]\ntest = ["old-tool[yaml]", "pytest"]\n\n'
        '[project.scripts]\nold-tool = "old_tool.cli:main"\n'
    ),
    "environment.yml": "name: old-tool\ndependencies:\n  - python=3.12\n",
    "src/old_tool/__init__.py": "from old_tool.core import value  # old_tool exports value\n",
    "src/old_tool/core.py": "value = 1\n",
    "src/old_tool/cli.py": "from . import core\n\n\ndef main():\n    return core.value\n",
    "tests/test_core.py": (
        "import old_tool.core as c\nfrom old_tool import core\n\n"
        'TARGET = "old_tool.core.value"\n'
    ),
    "README.md": "# old-tool\n",
    "old-tool.code-workspace": '{"folders": [{"path": "."}]}\n',
    "anagraphe.yml": "repository: {id: old-tool}\n",
}
#: The composing repository, which cites the renamed one.
CITER = {
    "pyproject.toml": (
        '[project]\nname = "lab"\ndependencies = ["old-tool>=0.1,<1", "requests"]\n\n'
        f'[project.optional-dependencies]\ndev = ["old-tool @ {PIN}"]\n'
    ),
    "environment.yml": (
        "name: lab\ndependencies:\n  - python=3.12\n  - old-tool>=0.1\n  - pip\n  - pip:\n"
        f"      - old-tool @ {PIN}  # pinned\n      - -e ./projects/old-tool\n"
    ),
    "scripts/run.py": 'import old_tool\nfrom old_tool.core import value\n\nprint("old_tool")\n',
    "projects/dev.code-workspace": (
        '{\n  "folders": [\n    {"name": "old-tool", "path": "old-tool"},\n'
        '    {"path": ".."}\n  ]\n}\n'
    ),
    "records/cite.yml": "id: cite\nprofile: {repository: old-tool, id: ada}\n",
    "notes.md": "The project old-tool computes the values.\n",
}


# --- Workspace ------------------------------------------------------------------------------------


def _git(root: Path, *args: str) -> str:
    """Run a Git command in a repository, and return its output; fail the test when Git fails."""
    return subprocess.run(
        ["git", "-c", "protocol.file.allow=always", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


@pytest.fixture(autouse=True)
def git_environment(tmp_path_factory, monkeypatch):
    """Isolate Git from the configuration of the machine, and fix the dates of the commits."""
    config = tmp_path_factory.mktemp("gitconfig") / "config"
    config.write_text("[init]\n\tdefaultBranch = main\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.org")
        monkeypatch.setenv(f"GIT_{role}_DATE", "2026-01-01T00:00:00 +0000")


@pytest.fixture
def recorded(monkeypatch):
    """Record the commands ``gh`` and ``conda`` instead of running them."""
    calls: list[tuple[str, ...]] = []
    from architekta.rename import models

    real = models.run_command

    def fake(args, *, cwd=None):
        if args[0] in ("gh", "conda"):
            calls.append(tuple(args))
            return CommandResult(args=tuple(args), returncode=0, stdout="", stderr="")
        return real(args, cwd=cwd)

    monkeypatch.setattr(models, "run_command", fake)
    return calls


def _workspace(base: Path) -> Path:
    """Create the composing repository ``lab`` holding ``old-tool`` as a submodule."""
    source = base / "sources" / "old-tool"
    source.mkdir(parents=True)
    _git(source, "init", "-q")
    _write(source, RENAMED)
    _git(source, "add", "-A")
    _git(source, "commit", "-q", "-m", "state")

    lab = base / "lab"
    lab.mkdir()
    _git(lab, "init", "-q")
    _write(lab, CITER)
    _git(lab, "submodule", "add", "-q", str(source), "projects/old-tool")
    _git(lab, "config", "-f", ".gitmodules", "submodule.projects/old-tool.url", OLD_REMOTE)
    _git(lab, "submodule", "sync", "-q")
    _git(lab / "projects" / "old-tool", "remote", "set-url", "origin", OLD_REMOTE)
    _git(lab, "add", "-A")
    _git(lab, "commit", "-q", "-m", "state")
    return lab


def _rename(lab: Path, *, dry_run: bool = False, **options):
    project = lab / "projects" / "old-tool"
    return run_rename_pipeline(
        "old-tool",
        "new-tool",
        project_path=project,
        affected_paths=(lab,),
        github_slug=parse_github_remote(project),
        conda_env="old-tool",
        workspace="old-tool.code-workspace",
        dry_run=dry_run,
        **options,
    )


def _snapshot(root: Path) -> dict[str, bytes]:
    """Return the bytes of every file below a root, outside the Git folders and files."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not any(part == ".git" for part in path.relative_to(root).parts)
    }


@pytest.fixture
def lab(tmp_path, recorded):
    return _workspace(tmp_path)


@pytest.fixture
def renamed(lab):
    """The workspace once the rename is applied, with the report of the pipeline."""
    report = _rename(lab)
    assert report.succeeded, [s.error for s in report.stages]
    return lab, lab / "projects" / "new-tool", report


# --- Stage validate -------------------------------------------------------------------------------


def test_validate_refuses_a_missing_folder_and_an_existing_target(lab):
    (lab / "projects" / "new-tool").mkdir()
    report = _rename(lab, dry_run=True)
    error = report.find_stage("validate").error
    assert "Target path already exists" in error
    assert len(report.stages) == 1


def test_validate_refuses_the_renamed_project_as_affected_project(lab):
    project = lab / "projects" / "old-tool"
    report = run_rename_pipeline(
        "old-tool",
        "new-tool",
        project_path=project,
        affected_paths=(project,),
        github_slug=parse_github_remote(project),
        dry_run=True,
    )
    assert "is the renamed project" in report.find_stage("validate").error


def test_validate_refuses_uncommitted_changes_of_a_changed_path(lab):
    before = _snapshot(lab)
    (lab / "pyproject.toml").write_text(CITER["pyproject.toml"] + "# local\n")
    report = _rename(lab)
    error = report.find_stage("validate").error
    assert "Uncommitted changes" in error and "pyproject.toml" in error
    assert (lab / "projects" / "old-tool").is_dir()
    assert _snapshot(lab) == {**before, "pyproject.toml": (lab / "pyproject.toml").read_bytes()}


# --- Stage filesystem -----------------------------------------------------------------------------


def test_filesystem_moves_a_submodule_folder_in_its_superproject(renamed):
    lab, project, _ = renamed
    assert not (lab / "projects" / "old-tool").exists()
    assert "path = projects/new-tool" in (lab / ".gitmodules").read_text()
    assert _git(project, "status", "--porcelain") == ""
    assert _git(lab, "ls-files", "--stage", "projects/new-tool").startswith("160000")


def test_filesystem_renames_a_plain_folder(tmp_path, recorded):
    project = tmp_path / "old-tool"
    project.mkdir()
    _git(project, "init", "-q")
    _write(project, {"README.md": "# old-tool\n"})
    _git(project, "add", "-A")
    _git(project, "commit", "-q", "-m", "state")
    _git(project, "remote", "add", "origin", OLD_REMOTE)
    report = run_rename_pipeline(
        "old-tool",
        "new-tool",
        project_path=project,
        github_slug=parse_github_remote(project),
    )
    assert report.succeeded
    assert (tmp_path / "new-tool" / "README.md").read_text() == "# old-tool\n"
    assert not project.exists()


# --- Stage git-remote -----------------------------------------------------------------------------


def test_git_remote_renames_the_remote_of_the_folder(renamed, recorded):
    _, project, _ = renamed
    assert ("gh", "api", "-X", "PATCH", "repos/owner/old-tool", "-f", "name=new-tool") in recorded
    assert _git(project, "remote", "get-url", "origin") == NEW_REMOTE


def test_git_remote_reads_the_repository_from_the_folder_not_from_the_old_name(lab):
    project = lab / "projects" / "old-tool"
    report = run_rename_pipeline(
        "old-tool",
        "new-tool",
        project_path=project,
        github_slug=GithubSlug("owner", "legacy-tool"),
        dry_run=True,
    )
    patch = report.find_stage("git-remote").commands[0]
    assert "repos/owner/legacy-tool" in patch.args


def test_git_remote_is_skipped_when_the_remote_already_names_the_new_name(lab):
    project = lab / "projects" / "old-tool"
    report = run_rename_pipeline(
        "old-tool",
        "new-tool",
        project_path=project,
        github_slug=GithubSlug("owner", "new-tool"),
        dry_run=True,
    )
    assert report.find_stage("git-remote").skipped


# --- Stage workspaces -----------------------------------------------------------------------------


def test_workspaces_rewrite_the_folder_paths_and_rename_the_workspace_file(renamed):
    lab, project, _ = renamed
    text = (lab / "projects" / "dev.code-workspace").read_text()
    assert '{"name": "old-tool", "path": "new-tool"}' in text
    assert '{"path": ".."}' in text
    assert (project / "new-tool.code-workspace").read_text() == RENAMED["old-tool.code-workspace"]
    assert not (project / "old-tool.code-workspace").exists()


# --- Stage conda ----------------------------------------------------------------------------------


def test_conda_renames_the_environment_and_its_name(renamed, recorded):
    _, project, _ = renamed
    assert ("conda", "rename", "-n", "old-tool", "new-tool", "--yes") in recorded
    assert (project / "environment.yml").read_text() == RENAMED["environment.yml"].replace(
        "name: old-tool", "name: new-tool"
    )


# --- Stage package --------------------------------------------------------------------------------


def test_package_renames_the_distribution_the_entry_points_and_the_folder(renamed):
    _, project, _ = renamed
    assert (project / "pyproject.toml").read_text() == (
        '[project]\nname = "new-tool"\ndependencies = ["pyyaml"]\n\n'
        '[project.optional-dependencies]\ntest = ["new-tool[yaml]", "pytest"]\n\n'
        '[project.scripts]\nold-tool = "new_tool.cli:main"\n'
    )
    assert not (project / "src" / "old_tool").exists()
    assert (project / "src" / "new_tool" / "core.py").read_text() == "value = 1\n"


def test_package_renames_the_imports_only(renamed):
    _, project, _ = renamed
    assert (project / "src" / "new_tool" / "__init__.py").read_text() == (
        "from new_tool.core import value  # old_tool exports value\n"
    )
    assert (project / "src" / "new_tool" / "cli.py").read_text() == RENAMED["src/old_tool/cli.py"]
    assert (project / "tests" / "test_core.py").read_text() == (
        "import new_tool.core as c\nfrom new_tool import core\n\n"
        'TARGET = "old_tool.core.value"\n'
    )


# --- Stage dependents -----------------------------------------------------------------------------


def test_dependents_rewrite_the_dependency_entries(renamed):
    lab, _, _ = renamed
    new_pin = PIN.replace("old-tool.git", "new-tool.git")
    assert (lab / "pyproject.toml").read_text() == (
        '[project]\nname = "lab"\ndependencies = ["new-tool>=0.1,<1", "requests"]\n\n'
        f'[project.optional-dependencies]\ndev = ["new-tool @ {new_pin}"]\n'
    )
    assert (lab / "environment.yml").read_text() == (
        "name: lab\ndependencies:\n  - python=3.12\n  - new-tool>=0.1\n  - pip\n  - pip:\n"
        f"      - new-tool @ {new_pin}  # pinned\n      - -e ./projects/new-tool\n"
    )


def test_dependents_rewrite_the_imports_only(renamed):
    lab, _, _ = renamed
    assert (lab / "scripts" / "run.py").read_text() == (
        'import new_tool\nfrom new_tool.core import value\n\nprint("old_tool")\n'
    )


def test_no_stage_edits_a_pointer_or_an_identifier(renamed):
    lab, project, _ = renamed
    assert (lab / "records" / "cite.yml").read_text() == CITER["records/cite.yml"]
    assert (project / "anagraphe.yml").read_text() == RENAMED["anagraphe.yml"]


# --- Stage submodules -----------------------------------------------------------------------------


def test_submodules_rewrite_the_url_and_keep_the_moved_path(renamed):
    lab, project, _ = renamed
    gitmodules = (lab / ".gitmodules").read_text()
    assert f"url = {NEW_REMOTE}" in gitmodules
    assert "path = projects/new-tool" in gitmodules
    assert _git(lab, "config", "--get", "submodule.projects/old-tool.url") == NEW_REMOTE


# --- Stage mentions -------------------------------------------------------------------------------


def test_mentions_list_the_other_occurrences_without_replacing_them(lab):
    report = _rename(lab, dry_run=True)
    project = lab / "projects" / "old-tool"
    listed = {(m.path, m.line_number) for m in report.find_stage("mentions").mentions}
    assert (project / "README.md", 1) in listed
    assert (project / "anagraphe.yml", 1) in listed
    assert (project / "tests" / "test_core.py", 4) in listed
    assert (lab / "records" / "cite.yml", 2) in listed
    assert (lab / "scripts" / "run.py", 4) in listed
    assert (lab / "projects" / "dev.code-workspace", 3) in listed
    # The edited lines are not mentions, the path moved by git mv included.
    assert (lab / ".gitmodules", 2) not in listed
    assert (lab / ".gitmodules", 1) in listed  # the name of the submodule is kept
    assert (lab / "scripts" / "run.py", 1) not in listed
    assert (project / "pyproject.toml", 2) not in listed
    assert (project / "pyproject.toml", 9) in listed  # the name of the command is kept


def test_a_dry_run_changes_nothing(lab, recorded):
    before = _snapshot(lab)
    report = _rename(lab, dry_run=True)
    assert report.succeeded
    assert _snapshot(lab) == before
    assert recorded == []


# --- Stage commit ---------------------------------------------------------------------------------


def test_commit_records_the_edits_once_per_repository(renamed):
    lab, project, _ = renamed
    message = "chore: rename old-tool to new-tool"
    assert _git(project, "log", "-1", "--format=%s") == message
    assert _git(lab, "log", "-1", "--format=%s") == message
    assert _git(project, "rev-list", "--count", "HEAD") == "2"
    assert _git(lab, "rev-list", "--count", "HEAD") == "2"
    assert _git(project, "status", "--porcelain") == ""
    assert _git(lab, "status", "--porcelain") == ""
    # The superproject records the commit of the renamed submodule.
    gitlink = _git(lab, "ls-tree", "HEAD", "projects/new-tool").split()[2]
    assert gitlink == _git(project, "rev-parse", "HEAD")


def _edit_pointers(lab: Path, folder: str) -> None:
    """Edit, without committing, the pointer files that another command owns."""
    project = lab / "projects" / folder
    (project / "anagraphe.yml").write_text("repository: {id: new-tool, retired: [old-tool]}\n")
    cite = lab / "records" / "cite.yml"
    cite.write_text(cite.read_text().replace("old-tool", "new-tool"))


def test_uncommitted_edits_of_another_command_give_the_same_result_in_either_order(
    tmp_path, recorded
):
    first = _workspace(tmp_path / "first")
    _edit_pointers(first, "old-tool")
    assert _rename(first).succeeded

    second = _workspace(tmp_path / "second")
    assert _rename(second).succeeded
    _edit_pointers(second, "new-tool")

    assert _snapshot(first) == _snapshot(second)
    for repo in ("", "projects/new-tool"):
        assert _git(first / repo, "rev-parse", "HEAD") == _git(second / repo, "rev-parse", "HEAD")
        assert _git(first / repo, "status", "--porcelain") == _git(
            second / repo, "status", "--porcelain"
        )
    # The edits of the other command stay out of the commits of the rename.
    assert "anagraphe.yml" in _git(first / "projects" / "new-tool", "status", "--porcelain")
    assert "records/cite.yml" in _git(first, "status", "--porcelain")


# --- Named places ---------------------------------------------------------------------------------


OLD = GithubSlug("owner", "old-tool")
NEW = GithubSlug("owner", "new-tool")
RENAMING = Renaming(
    old_distribution="old-tool", new_distribution="new-tool", old_remote=OLD, new_remote=NEW
)


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        ("old-tool", "new-tool"),
        ("Old_Tool>=1,<2; python_version>'3.10'", "new-tool>=1,<2; python_version>'3.10'"),
        ("old-tool[yaml]<1", "new-tool[yaml]<1"),
        (
            f"old-tool @ {PIN}#subdirectory=py",
            f"new-tool @ {PIN.replace('old-', 'new-')}" "#subdirectory=py",
        ),
        (f"old-tool-read @ {PIN}", f"old-tool-read @ {PIN.replace('old-', 'new-')}"),
        ("old-tools>=1", None),
        ("requests", None),
    ],
)
def test_rewrite_requirement(entry, expected):
    assert rewrite_requirement(entry, RENAMING) == expected


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("git@github.com:owner/old-tool.git", "git@github.com:owner/new-tool.git"),
        ("https://github.com/Owner/Old-Tool", "https://github.com/Owner/new-tool"),
        ("https://github.com/other/old-tool.git", None),
        ("https://github.com/owner/old-tools.git", None),
    ],
)
def test_rewrite_github_url(url, expected):
    assert rewrite_github_url(url, OLD, NEW) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("old-tool", "new-tool"),
        ("../projects/old-tool/docs", "../projects/new-tool/docs"),
        ("/w/projects/old-tool", "/w/projects/new-tool"),
        (".", None),
        ("other/old-tool", None),
    ],
)
def test_rewrite_folder_path(value, expected):
    base = Path("/w/projects")
    if value.startswith("../"):
        base = Path("/w/lab")
    assert rewrite_folder_path(value, base, Path("/w/projects/old-tool"), "new-tool") == expected


def test_edit_pyproject_refuses_a_literal_standing_at_another_place():
    text = '[project]\nname = "x"\ndependencies = ["old-tool"]\n\n[tool.x]\nkeep = ["old-tool"]\n'
    with pytest.raises(PlaceEditError):
        edit_pyproject(text, RENAMING)


def test_edit_imports_leaves_relative_imports_strings_and_comments():
    source = (
        "from . import old_tool\nimport old_toolkit\nimport os, old_tool.core\n"
        "x = 'old_tool'  # old_tool\nfrom old_tool.a import (\n    b,\n)\n"
    )
    assert edit_imports(source, "old_tool", "new_tool") == (
        "from . import old_tool\nimport old_toolkit\nimport os, new_tool.core\n"
        "x = 'old_tool'  # old_tool\nfrom new_tool.a import (\n    b,\n)\n"
    )
