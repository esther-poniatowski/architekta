"""Check the components of one repository against a component policy.

A component is code that a repository holds but does not author: a submodule, with its section of
``.gitmodules``, its gitlink and its checkout, or a copy, with its entry in a registry of format
``architekta:components@1``. A policy of format ``architekta:component-policy@1`` assigns the rules
to the kinds of folder of a layout, which the check reads through the declaration model of
``architekta.layout``. The check also reports the nested Git worktrees that no submodule declares.

A module belongs here when it reads the policy, a registry or the Git state of a repository for this
check, applies its rules, or runs its command.
"""
