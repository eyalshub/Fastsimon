"""
Key-value store service layer.

This module contains the business logic for:
- setting variables
- getting variables
- unsetting variables
- counting how many variables equal a given value

It also maintains a reverse index of value counts in Datastore so that
NUMEQUALTO can be handled efficiently.
"""

from __future__ import annotations

from typing import Optional

from datastore_client import delete_entity, get_entity, put_entity
from models.constants import (
    KIND_VALUE_COUNT,
    KIND_VARIABLE,
    MSG_NONE,
)


def get_variable(name: str) -> Optional[str]:
    """
    Return the current value of a variable.

    Args:
        name: Variable name.

    Returns:
        Optional[str]: The variable value if it exists, otherwise None.
    """
    entity = get_entity(KIND_VARIABLE, name)
    if not entity:
        return None
    return entity.get("value")


def get_variable_or_none_text(name: str) -> str:
    """
    Return the variable value as text, or 'None' if it does not exist.

    Args:
        name: Variable name.

    Returns:
        str: Stored value or 'None'.
    """
    value = get_variable(name)
    return value if value is not None else MSG_NONE


def set_variable(name: str, value: str) -> str:
    """
    Set a variable to a new value and update reverse counts.

    Args:
        name: Variable name.
        value: New variable value.

    Returns:
        str: Browser-friendly response text.
    """
    apply_value(name, value)
    return format_assignment_response(name)


def unset_variable(name: str) -> str:
    """
    Unset a variable and update reverse counts.

    If the variable does not exist, the operation is still handled gracefully.

    Args:
        name: Variable name.

    Returns:
        str: Browser-friendly response text.
    """
    apply_value(name, None)
    return format_assignment_response(name)


def num_equal_to(value: str) -> int:
    """
    Return the number of variables currently set to the given value.

    Args:
        value: Target value.

    Returns:
        int: Number of variables equal to the given value.
    """
    entity = get_entity(KIND_VALUE_COUNT, value)
    if not entity:
        return 0
    return int(entity.get("count", 0))


def apply_value(name: str, target_value: Optional[str]) -> None:
    """
    Apply a value transition to a variable.

    This is the core state mutation helper used by normal commands and by
    undo/redo. It updates:
    - the variable entity
    - the reverse value-count index

    Behavior:
    - if target_value is None -> the variable is removed
    - otherwise -> the variable is set to target_value

    Args:
        name: Variable name.
        target_value: Target value to apply, or None to unset.
    """
    current_value = get_variable(name)

    # No effective change needed
    if current_value == target_value:
        return

    # Decrease count for old value if present
    if current_value is not None:
        _decrement_value_count(current_value)

    # Apply new state
    if target_value is None:
        delete_entity(KIND_VARIABLE, name)
    else:
        put_entity(KIND_VARIABLE, name, {"value": target_value})
        _increment_value_count(target_value)


def format_assignment_response(name: str) -> str:
    """
    Format the standard response for SET / UNSET / UNDO / REDO.

    Args:
        name: Variable name.

    Returns:
        str: Response in the form 'name = value' or 'name = None'.
    """
    value = get_variable(name)
    rendered_value = value if value is not None else MSG_NONE
    return f"{name} = {rendered_value}"


def _increment_value_count(value: str) -> None:
    """
    Increase the count of a value in the reverse value-count index.

    Args:
        value: Value whose count should be incremented.
    """
    entity = get_entity(KIND_VALUE_COUNT, value)
    current_count = int(entity.get("count", 0)) if entity else 0
    put_entity(KIND_VALUE_COUNT, value, {"count": current_count + 1})


def _decrement_value_count(value: str) -> None:
    """
    Decrease the count of a value in the reverse value-count index.

    If the count drops to zero, the entity is removed.

    Args:
        value: Value whose count should be decremented.
    """
    entity = get_entity(KIND_VALUE_COUNT, value)
    if not entity:
        return

    current_count = int(entity.get("count", 0))
    new_count = current_count - 1

    if new_count <= 0:
        delete_entity(KIND_VALUE_COUNT, value)
    else:
        put_entity(KIND_VALUE_COUNT, value, {"count": new_count})