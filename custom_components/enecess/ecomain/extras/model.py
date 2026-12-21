"""Normalize derived sensor definitions and track their measurement dependencies."""

from __future__ import annotations

import re
from typing import Any

from ..const import (
    CONST_EXTRA_ENTITIES,
    CONST_EXTRA_ENTITY_NAME,
    CONST_EXTRA_ENTITY_OPERATION,
    CONST_EXTRA_ENTITY_SOURCE,
    CONST_EXTRA_ENTITY_SOURCE_KIND,
    CONST_EXTRA_ENTITY_SOURCES,
    CONST_EXTRA_OPERATION_ABSOLUTE,
    CONST_EXTRA_OPERATION_AVERAGE,
    CONST_EXTRA_OPERATION_INVERT,
    CONST_EXTRA_OPERATION_SUM,
)
from ..selection import build_entry_specs

EXTRA_TRANSFORM_OPERATIONS = [
    CONST_EXTRA_OPERATION_INVERT,
    CONST_EXTRA_OPERATION_ABSOLUTE,
]
EXTRA_AGGREGATE_OPERATIONS = [CONST_EXTRA_OPERATION_SUM, CONST_EXTRA_OPERATION_AVERAGE]
EXTRA_SOURCE_KINDS = ["power", "energy"]


def get_entry_extra_entities(
    entry_options: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return configured extra entities from options."""
    entry_options = entry_options or {}
    extras = entry_options.get(CONST_EXTRA_ENTITIES, [])
    return (
        [extra for extra in extras if isinstance(extra, dict)]
        if isinstance(extras, list)
        else []
    )


def selection_removes_extra_sources(
    entry_data: dict[str, Any], current: dict[str, Any], proposed: dict[str, Any]
) -> bool:
    """Detect removal of configured sources even during a firmware downgrade."""
    old_keys = {
        spec.key
        for spec in build_entry_specs(entry_data, current, include_unsupported=True)
    }
    new_keys = {
        spec.key
        for spec in build_entry_specs(entry_data, proposed, include_unsupported=True)
    }
    removed = old_keys - new_keys
    return any(
        removed.intersection(extra.get("sources") or [])
        for extra in current.get(CONST_EXTRA_ENTITIES, [])
    )


def make_extra_key(
    operation: str, sources: list[str], existing: list[dict[str, Any]]
) -> str:
    """Create a stable extra-entity key."""
    raw = f"extra_{operation}_{'_'.join(sources)}"
    key = re.sub(r"[^a-zA-Z0-9_]+", "_", raw).strip("_").lower()
    used = {str(item.get("key")) for item in existing}
    if key not in used:
        return key

    base = key
    idx = 2
    while f"{base}_{idx}" in used:
        idx += 1
    return f"{base}_{idx}"


def normalize_extra_entity(
    user_input: dict[str, Any], existing: list[dict[str, Any]]
) -> dict[str, Any]:
    """Normalize form input into persisted extra-entity config."""
    operation = user_input[CONST_EXTRA_ENTITY_OPERATION]
    sources = user_input.get(CONST_EXTRA_ENTITY_SOURCES) or []
    source = user_input.get(CONST_EXTRA_ENTITY_SOURCE)
    if source:
        sources = [source]
    sources = [str(item) for item in sources]

    return {
        "key": make_extra_key(operation, sources, existing),
        "name": str(user_input[CONST_EXTRA_ENTITY_NAME]).strip(),
        "operation": operation,
        "source_kind": user_input.get(CONST_EXTRA_ENTITY_SOURCE_KIND),
        "sources": sources,
    }
