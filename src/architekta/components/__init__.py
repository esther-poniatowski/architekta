"""Check the components of one repository against their declaration.

A module belongs here when it checks a component that a repository holds but does not author:
a submodule, with its declaration, its recorded commit and its checkout, or a vendored copy,
with its entry. The folder kinds come from the declaration model of ``architekta.layout``.
"""
