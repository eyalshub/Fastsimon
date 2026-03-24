"""
Cleanup service for removing all database state from Datastore.

Used by the /end endpoint to erase:
- variables
- value counts
- command history
- metadata state
"""

from datastore_client import delete_all_entities
from models.constants import (
    KIND_COMMAND,
    KIND_META,
    KIND_VALUE_COUNT,
    KIND_VARIABLE,
    MSG_CLEANED,
)


def clean_all_data() -> str:
    """
    Delete all application data from Datastore.

    Returns:
        str: Standard cleanup success message.
    """
    delete_all_entities(KIND_VARIABLE)
    delete_all_entities(KIND_VALUE_COUNT)
    delete_all_entities(KIND_COMMAND)
    delete_all_entities(KIND_META)

    return MSG_CLEANED