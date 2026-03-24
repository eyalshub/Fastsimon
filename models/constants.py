"""
Application-wide constants for Datastore kinds, metadata keys,
operation types, and common response messages.
"""

# Datastore kinds
KIND_VARIABLE = "Variable"
KIND_VALUE_COUNT = "ValueCount"
KIND_COMMAND = "Command"
KIND_META = "Meta"

# Fixed entity keys
META_STATE_KEY = "global_state"

# Operation types
OP_SET = "SET"
OP_UNSET = "UNSET"

# Command statuses
STATUS_ACTIVE = "ACTIVE"
STATUS_UNDONE = "UNDONE"

# Common response messages
MSG_NONE = "None"
MSG_NO_COMMANDS = "NO COMMANDS"
MSG_CLEANED = "CLEANED"

# Optional feature: history endpoint
DEFAULT_HISTORY_LIMIT = 10
MAX_HISTORY_LIMIT = 100

# HTTP parameter names
PARAM_NAME = "name"
PARAM_VALUE = "value"
PARAM_LIMIT = "limit"