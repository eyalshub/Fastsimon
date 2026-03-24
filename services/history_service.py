"""
History service for SET / UNSET commands.

This module manages:
- command logging
- undo
- redo
- redo invalidation after new commands

Command model:
Each command stores:
- command_id
- op_type
- name
- old_value
- new_value
- status

Statuses:
- ACTIVE
- UNDONE
"""

from __future__ import annotations

from typing import Optional

from datastore_client import delete_entity, get_entity, put_entity, query_entities
from models.constants import (
    KIND_COMMAND,
    KIND_META,
    META_STATE_KEY,
    MSG_NO_COMMANDS,
    OP_SET,
    OP_UNSET,
    STATUS_ACTIVE,
    STATUS_UNDONE,
)
from services.kv_store import apply_value, format_assignment_response


def execute_set(name: str, value: str) -> str:
    """
    Execute a SET command, record it in history, and clear redo state.

    Args:
        name: Variable name.
        value: New variable value.

    Returns:
        str: Browser-friendly response text.
    """
    old_value = _get_current_variable_value(name)
    new_value = value

    if old_value == new_value:
        # Still return the current assignment response gracefully.
        return format_assignment_response(name)

    _clear_redo_commands()
    apply_value(name, new_value)
    _append_command(OP_SET, name, old_value, new_value)

    return format_assignment_response(name)


def execute_unset(name: str) -> str:
    """
    Execute an UNSET command, record it in history if a real change occurred,
    and clear redo state.

    Args:
        name: Variable name.

    Returns:
        str: Browser-friendly response text.
    """
    old_value = _get_current_variable_value(name)
    new_value = None

    if old_value is None:
        return format_assignment_response(name)

    _clear_redo_commands()
    apply_value(name, new_value)
    _append_command(OP_UNSET, name, old_value, new_value)

    return format_assignment_response(name)


def undo() -> str:
    """
    Undo the most recent ACTIVE command.

    Returns:
        str: Browser-friendly response text if successful,
             or 'NO COMMANDS' if nothing can be undone.
    """
    command = _get_last_active_command()
    if not command:
        return MSG_NO_COMMANDS

    name = command["name"]
    old_value = command.get("old_value")

    apply_value(name, old_value)
    command["status"] = STATUS_UNDONE
    _save_existing_command(command)

    return format_assignment_response(name)


def redo() -> str:
    """
    Redo the earliest command in the current undone suffix.

    Returns:
        str: Browser-friendly response text if successful,
             or 'NO COMMANDS' if nothing can be redone.
    """
    command = _get_next_redo_command()
    if not command:
        return MSG_NO_COMMANDS

    name = command["name"]
    new_value = command.get("new_value")

    apply_value(name, new_value)
    command["status"] = STATUS_ACTIVE
    _save_existing_command(command)

    return format_assignment_response(name)


def get_history(limit: int = 10) -> list[dict]:
    """
    Optional feature: return recent command history.

    Args:
        limit: Maximum number of commands to return.

    Returns:
        list[dict]: Recent commands ordered from newest to oldest.
    """
    commands = query_entities(KIND_COMMAND)
    commands_sorted = sorted(
        commands,
        key=lambda entity: int(entity["command_id"]),
        reverse=True,
    )

    result = []
    for command in commands_sorted[:limit]:
        result.append(
            {
                "command_id": command["command_id"],
                "op_type": command["op_type"],
                "name": command["name"],
                "old_value": command.get("old_value"),
                "new_value": command.get("new_value"),
                "status": command["status"],
            }
        )
    return result


def _append_command(
    op_type: str,
    name: str,
    old_value: Optional[str],
    new_value: Optional[str],
) -> None:
    """
    Append a new command to the command log.

    Args:
        op_type: Operation type (SET / UNSET).
        name: Variable name.
        old_value: Previous value.
        new_value: New value.
    """
    state = _get_or_create_meta_state()
    command_id = int(state["next_command_id"])

    put_entity(
        KIND_COMMAND,
        command_id,
        {
            "command_id": command_id,
            "op_type": op_type,
            "name": name,
            "old_value": old_value,
            "new_value": new_value,
            "status": STATUS_ACTIVE,
        },
    )

    state["next_command_id"] = command_id + 1
    _save_meta_state(state)


def _get_or_create_meta_state():
    """
    Fetch the global meta state entity, creating it if needed.

    Returns:
        datastore.Entity: Meta state entity.
    """
    state = get_entity(KIND_META, META_STATE_KEY)
    if state:
        return state

    state = put_entity(
        KIND_META,
        META_STATE_KEY,
        {
            "next_command_id": 1,
        },
    )
    return state


def _save_meta_state(state) -> None:
    """
    Save the global meta state entity.

    Args:
        state: Meta state entity.
    """
    put_entity(
        KIND_META,
        META_STATE_KEY,
        {
            "next_command_id": int(state["next_command_id"]),
        },
    )


def _save_existing_command(command) -> None:
    """
    Persist an existing command entity after status modification.

    Args:
        command: Command entity.
    """
    command_id = int(command["command_id"])
    put_entity(
        KIND_COMMAND,
        command_id,
        {
            "command_id": command_id,
            "op_type": command["op_type"],
            "name": command["name"],
            "old_value": command.get("old_value"),
            "new_value": command.get("new_value"),
            "status": command["status"],
        },
    )


def _get_last_active_command():
    """
    Return the most recent ACTIVE command.

    Returns:
        Optional[datastore.Entity]: The latest active command, or None.
    """
    commands = query_entities(KIND_COMMAND)
    active_commands = [cmd for cmd in commands if cmd["status"] == STATUS_ACTIVE]

    if not active_commands:
        return None

    return max(active_commands, key=lambda cmd: int(cmd["command_id"]))


def _get_next_redo_command():
    """
    Return the next command that should be redone.

    Redo must happen in original execution order across consecutive REDO calls.
    That means among UNDONE commands we choose the smallest command_id.

    Returns:
        Optional[datastore.Entity]: The next redo command, or None.
    """
    commands = query_entities(KIND_COMMAND)
    undone_commands = [cmd for cmd in commands if cmd["status"] == STATUS_UNDONE]

    if not undone_commands:
        return None

    return min(undone_commands, key=lambda cmd: int(cmd["command_id"]))


def _clear_redo_commands() -> None:
    """
    Clear redo availability after a new SET/UNSET command.

    Per requirements, if a new command is issued after UNDO,
    REDO should do nothing for previously undone commands.

    Implementation choice:
    remove all UNDONE commands entirely from the command log.
    """
    commands = query_entities(KIND_COMMAND)
    undone_commands = [cmd for cmd in commands if cmd["status"] == STATUS_UNDONE]

    for command in undone_commands:
        delete_entity(KIND_COMMAND, int(command["command_id"]))


def _get_current_variable_value(name: str) -> Optional[str]:
    """
    Read the current value of a variable from the kv store.

    Args:
        name: Variable name.

    Returns:
        Optional[str]: Current value or None.
    """
    from services.kv_store import get_variable

    return get_variable(name)