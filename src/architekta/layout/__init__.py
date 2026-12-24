"""Check a repository tree against a declared layout.

A module belongs here when it reads or applies a layout: the declaration of the folder kinds and
file kinds of a repository, the rules that compare a tree with it, and the report of their
findings. The declaration model in ``architekta.layout.declaration`` is the only part that other
subpackages may import; the reader of repository metadata stays inside this subpackage.
"""
