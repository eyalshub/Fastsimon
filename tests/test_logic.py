import pytest

from models.constants import (
    KIND_COMMAND,
    KIND_META,
    KIND_VALUE_COUNT,
    KIND_VARIABLE,
    META_STATE_KEY,
    MSG_NO_COMMANDS,
    MSG_NONE,
    STATUS_ACTIVE,
    STATUS_UNDONE,
)
from services import history_service, kv_store


@pytest.fixture
def fake_datastore(monkeypatch):
    """
    In-memory fake datastore shared across service modules.
    """
    store = {
        KIND_VARIABLE: {},
        KIND_VALUE_COUNT: {},
        KIND_COMMAND: {},
        KIND_META: {},
    }

    def fake_get_entity(kind, entity_id):
        entity = store[kind].get(entity_id)
        return dict(entity) if entity is not None else None

    def fake_put_entity(kind, entity_id, data):
        entity = dict(data)
        store[kind][entity_id] = entity
        return dict(entity)

    def fake_delete_entity(kind, entity_id):
        store[kind].pop(entity_id, None)

    def fake_query_entities(kind, filters=None):
        entities = [dict(entity) for entity in store[kind].values()]

        if filters:
            filtered = []
            for entity in entities:
                matched = True
                for field_name, operator, value in filters:
                    if operator != "=":
                        raise ValueError(f"Unsupported operator in fake datastore: {operator}")
                    if entity.get(field_name) != value:
                        matched = False
                        break
                if matched:
                    filtered.append(entity)
            return filtered

        return entities

    # Patch kv_store low-level datastore functions
    monkeypatch.setattr(kv_store, "get_entity", fake_get_entity)
    monkeypatch.setattr(kv_store, "put_entity", fake_put_entity)
    monkeypatch.setattr(kv_store, "delete_entity", fake_delete_entity)

    # Patch history_service low-level datastore functions
    monkeypatch.setattr(history_service, "get_entity", fake_get_entity)
    monkeypatch.setattr(history_service, "put_entity", fake_put_entity)
    monkeypatch.setattr(history_service, "delete_entity", fake_delete_entity)
    monkeypatch.setattr(history_service, "query_entities", fake_query_entities)

    return store


def test_kv_store_set_get_and_numequalto(fake_datastore):
    assert kv_store.get_variable("a") is None
    assert kv_store.get_variable_or_none_text("a") == MSG_NONE

    result = kv_store.set_variable("a", "10")

    assert result == "a = 10"
    assert kv_store.get_variable("a") == "10"
    assert kv_store.get_variable_or_none_text("a") == "10"
    assert kv_store.num_equal_to("10") == 1


def test_kv_store_reassign_updates_value_counts(fake_datastore):
    kv_store.set_variable("a", "10")
    kv_store.set_variable("b", "10")

    assert kv_store.num_equal_to("10") == 2

    kv_store.set_variable("b", "30")

    assert kv_store.get_variable("b") == "30"
    assert kv_store.num_equal_to("10") == 1
    assert kv_store.num_equal_to("30") == 1


def test_kv_store_unset_removes_variable_and_count(fake_datastore):
    kv_store.set_variable("x", "13")
    assert kv_store.num_equal_to("13") == 1

    result = kv_store.unset_variable("x")

    assert result == "x = None"
    assert kv_store.get_variable("x") is None
    assert kv_store.get_variable_or_none_text("x") == MSG_NONE
    assert kv_store.num_equal_to("13") == 0


def test_history_execute_set_and_undo(fake_datastore):
    result = history_service.execute_set("a", "10")
    assert result == "a = 10"
    assert kv_store.get_variable("a") == "10"

    undo_result = history_service.undo()

    assert undo_result == "a = None"
    assert kv_store.get_variable("a") is None

    commands = history_service.get_history(limit=10)
    assert len(commands) == 1
    assert commands[0]["name"] == "a"
    assert commands[0]["old_value"] is None
    assert commands[0]["new_value"] == "10"
    assert commands[0]["status"] == STATUS_UNDONE


def test_history_multiple_undo_and_redo_order(fake_datastore):
    history_service.execute_set("a", "10")
    history_service.execute_set("a", "40")

    assert kv_store.get_variable("a") == "40"

    undo_1 = history_service.undo()
    undo_2 = history_service.undo()
    undo_3 = history_service.undo()

    assert undo_1 == "a = 10"
    assert undo_2 == "a = None"
    assert undo_3 == MSG_NO_COMMANDS
    assert kv_store.get_variable("a") is None

    redo_1 = history_service.redo()
    redo_2 = history_service.redo()
    redo_3 = history_service.redo()

    assert redo_1 == "a = 10"
    assert redo_2 == "a = 40"
    assert redo_3 == MSG_NO_COMMANDS
    assert kv_store.get_variable("a") == "40"


def test_history_redo_is_cleared_after_new_command(fake_datastore):
    history_service.execute_set("a", "10")
    history_service.execute_set("a", "20")

    assert kv_store.get_variable("a") == "20"

    undo_result = history_service.undo()
    assert undo_result == "a = 10"
    assert kv_store.get_variable("a") == "10"

    history_service.execute_set("b", "30")

    redo_result = history_service.redo()
    assert redo_result == MSG_NO_COMMANDS
    assert kv_store.get_variable("a") == "10"
    assert kv_store.get_variable("b") == "30"


def test_execute_unset_on_missing_variable_does_not_create_command(fake_datastore):
    result = history_service.execute_unset("missing")

    assert result == "missing = None"
    assert history_service.get_history(limit=10) == []


def test_meta_state_is_created_and_incremented(fake_datastore):
    state_before = fake_datastore[KIND_META].get(META_STATE_KEY)
    assert state_before is None

    history_service.execute_set("a", "10")
    history_service.execute_set("b", "20")

    state_after = fake_datastore[KIND_META][META_STATE_KEY]
    assert state_after["next_command_id"] == 3

    commands = fake_datastore[KIND_COMMAND]
    assert 1 in commands
    assert 2 in commands
    assert commands[1]["status"] == STATUS_ACTIVE
    assert commands[2]["status"] == STATUS_ACTIVE