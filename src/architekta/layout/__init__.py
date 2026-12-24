"""Check a repository tree against a declared layout.

A layout, of format ``architekta:layout@1``, declares the areas of a repository, its kinds of
folder and of file, the roles admitted in each area, the link directions forbidden between areas,
its retired paths and the rules of its tree. Architekta imposes no layout; it ships default layouts
that a layout may extend by name.

A module belongs here when it reads or applies a layout: the declaration of the folder kinds and
file kinds of a repository, the rules that compare a tree with it, and the report of their
findings. The declaration model in ``architekta.layout.declaration`` is the only part that other
subpackages may import; the reader of repository metadata, ``architekta.layout.anagraphe``, stays
inside this subpackage and is imported by its command alone.

The package exports nothing, so that importing ``architekta.layout.commands`` loads no dependency
of the extra ``layout``, and importing the declaration model loads ``jsonschema`` alone; callers
import from the submodules.
"""
