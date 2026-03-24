"""
Datastore client and low-level helper functions.

This module centralizes all direct interactions with Google Cloud Datastore
so the service layer can stay clean and focused on business logic.
"""

from typing import Any, Dict, List, Optional

from google.cloud import datastore


def get_client() -> datastore.Client:
    """
    Create and return a Datastore client.

    Returns:
        datastore.Client: An initialized Datastore client.
    """
    return datastore.Client()


def make_key(kind: str, entity_id: str | int) -> datastore.Key:
    """
    Build a Datastore key for the given kind and entity ID.

    Args:
        kind: Datastore kind name.
        entity_id: Entity identifier (string or integer).

    Returns:
        datastore.Key: A Datastore key object.
    """
    client = get_client()
    return client.key(kind, entity_id)


def get_entity(kind: str, entity_id: str | int) -> Optional[datastore.Entity]:
    """
    Fetch a single entity by kind and ID.

    Args:
        kind: Datastore kind name.
        entity_id: Entity identifier.

    Returns:
        Optional[datastore.Entity]: The entity if found, otherwise None.
    """
    client = get_client()
    key = client.key(kind, entity_id)
    return client.get(key)


def put_entity(kind: str, entity_id: str | int, data: Dict[str, Any]) -> datastore.Entity:
    """
    Create or update an entity in Datastore.

    Args:
        kind: Datastore kind name.
        entity_id: Entity identifier.
        data: Dictionary of fields to store.

    Returns:
        datastore.Entity: The saved entity.
    """
    client = get_client()
    key = client.key(kind, entity_id)
    entity = datastore.Entity(key=key)
    entity.update(data)
    client.put(entity)
    return entity


def delete_entity(kind: str, entity_id: str | int) -> None:
    """
    Delete a single entity by kind and ID.

    Args:
        kind: Datastore kind name.
        entity_id: Entity identifier.
    """
    client = get_client()
    key = client.key(kind, entity_id)
    client.delete(key)


def query_entities(kind: str, filters: Optional[List[tuple[str, str, Any]]] = None) -> List[datastore.Entity]:
    """
    Query entities by kind, optionally applying filters.

    Args:
        kind: Datastore kind name.
        filters: Optional list of filters in the form:
                 [(field_name, operator, value), ...]

    Returns:
        List[datastore.Entity]: Matching entities.
    """
    client = get_client()
    query = client.query(kind=kind)

    if filters:
        for field_name, operator, value in filters:
            query.add_filter(field_name, operator, value)

    return list(query.fetch())


def delete_all_entities(kind: str) -> int:
    """
    Delete all entities of a given kind.

    Args:
        kind: Datastore kind name.

    Returns:
        int: Number of deleted entities.
    """
    client = get_client()
    query = client.query(kind=kind)
    entities = list(query.fetch())

    if not entities:
        return 0

    keys = [entity.key for entity in entities]
    client.delete_multi(keys)
    return len(keys)