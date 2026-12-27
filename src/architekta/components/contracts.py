"""
Validation of a file of the check of components against its packaged contract.

Architekta ships the contracts under ``architekta/schemas/``: the policy of a class of repositories,
``architekta:component-policy@1``, and the registry of components, ``architekta:components@1``,
whose bound contract composes a base schema by its ``$id``. The validation resolves that reference
among the packaged schemas, without a network access.
"""

from __future__ import annotations

import json
from functools import cache
from importlib.resources import files
from typing import Any

import yaml
from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
from referencing import Registry, Resource

POLICY_CONTRACT = "component-policy.v1.schema.yaml"
"""File of the contract of a component policy."""

REGISTRY_CONTRACT = "components.v1.schema.yaml"
"""File of the bound contract of a registry of components."""

_PACKAGED = (POLICY_CONTRACT, REGISTRY_CONTRACT, "components.v1.base.schema.yaml")


class ComponentsError(Exception):
    """A policy, a layout, a registry or a `.gitmodules` that stops the check of components."""


@cache
def _schema(name: str) -> dict[str, Any]:
    """Return one packaged schema, read once."""
    schema: dict[str, Any] = yaml.safe_load(
        files("architekta").joinpath(f"schemas/{name}").read_text("utf-8")
    )
    return schema


@cache
def _resources() -> Registry[Any]:
    """Return the packaged schemas, each under its `$id`."""
    return Registry().with_resources(
        (_schema(name)["$id"], Resource.from_contents(_schema(name)))
        for name in _PACKAGED
    )


def plain(data: object) -> object:
    """
    Return YAML data with its dates written as strings, as JSON Schema reads them.

    Examples
    --------
    >>> import datetime
    >>> plain({"received": datetime.date(2026, 11, 8)})
    {'received': '2026-11-08'}
    """
    return json.loads(json.dumps(data, default=str))


def schema_errors(data: object, contract: str) -> list[str]:
    """
    Return the violations of a packaged contract by some YAML data.

    Parameters
    ----------
    data : object
        The parsed content of the file.
    contract : str
        The file of the contract under ``architekta/schemas/``.

    Returns
    -------
    list[str]
        One message per violation, as ``/<path>: <message>``, in the order of the paths, the
        errors on unevaluated properties last.
    """
    # Without a format checker, jsonschema treats `format` as an annotation, and accepts any date.
    validator = Draft202012Validator(
        _schema(contract),
        registry=_resources(),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    # A failed branch of `allOf` drops its annotations, so `unevaluatedProperties` then also
    # reports the properties of that branch: such an error follows the errors that cause it.
    errors = sorted(
        validator.iter_errors(plain(data)),
        key=lambda error: (
            error.validator == "unevaluatedProperties",
            [str(step) for step in error.absolute_path],
        ),
    )
    return [
        f"/{'/'.join(str(step) for step in error.absolute_path)}: {error.message}"
        for error in errors
    ]
