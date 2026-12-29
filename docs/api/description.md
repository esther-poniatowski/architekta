<a id="description"></a>

# Description

The description of a repository, derived from its README, and its command.

<a id="module-architekta.description.rule"></a>

<a id="rule"></a>

## Rule

The rule that derives the description of a repository from its README.

<a id="architekta.description.rule.NoDescriptionError"></a>

### *exception* architekta.description.rule.NoDescriptionError

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

Raised when a repository has no README, or its README holds no line of prose.

<a id="architekta.description.rule.readme_description"></a>

### architekta.description.rule.readme_description(project_dir)

Return the first line of prose of the README of a repository.

Blank lines, HTML comments, headings (`#`), badges (`[![` and `![`) and rules (`---`)
are skipped, so the description is the first line written for a reader.

* **Parameters:**
  **project_dir** (*Path*) – Folder of the repository.
* **Returns:**
  The first line of prose, without its surrounding spaces.
* **Return type:**
  [str](https://docs.python.org/3/builtins/stdtypes.html#str)
* **Raises:**
  [**NoDescriptionError**](#architekta.description.rule.NoDescriptionError) – If `README.md` is absent or holds no line of prose.

### Examples

```pycon
>>> import tempfile
>>> folder = Path(tempfile.mkdtemp())
>>> _ = (folder / "README.md").write_text(
...     "# Tool\n\n![Maintenance](badge.svg)\n[![CI](ci.svg)](ci)\n\nRuns checks.\n"
... )
>>> readme_description(folder)
'Runs checks.'
```

<a id="module-architekta.description.commands"></a>

<a id="commands"></a>

## Commands

CLI commands for the description of a repository.

<a id="architekta.description.commands.EXIT_NONE"></a>

### architekta.description.commands.EXIT_NONE *= 1*

Exit status when the repository has no description.

<a id="architekta.description.commands.EXIT_ERROR"></a>

### architekta.description.commands.EXIT_ERROR *= 2*

Exit status when the path names no folder.

<a id="architekta.description.commands.show"></a>

### architekta.description.commands.show(path=<typer.models.ArgumentInfo object>)

Print the description of a repository, the first line of prose of its README.

The exit status is 0 when the description is printed, 1 when the README is absent or holds no
line of prose, and 2 when the path names no folder.
