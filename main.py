"""
Main Flask application for the Google App Engine database task.

Supported endpoints:
- /get
- /set
- /unset
- /numequalto
- /undo
- /redo
- /end

Optional feature:
- /history
"""

from __future__ import annotations

from flask import Flask, Response, request

from models.constants import (
    DEFAULT_HISTORY_LIMIT,
    MAX_HISTORY_LIMIT,
    MSG_NO_COMMANDS,
    PARAM_LIMIT,
    PARAM_NAME,
    PARAM_VALUE,
)
from services.cleanup_service import clean_all_data
from services.history_service import execute_set, execute_unset, get_history, redo, undo
from services.kv_store import get_variable_or_none_text, num_equal_to

app = Flask(__name__)


def text_response(body: str, status_code: int = 200) -> Response:
    """
    Return a plain-text HTTP response.

    Args:
        body: Response body text.
        status_code: HTTP status code.

    Returns:
        Response: Flask plain-text response.
    """
    return Response(body, status=status_code, mimetype="text/plain")


def get_required_query_param(param_name: str) -> str | None:
    """
    Read a required query parameter from the request.

    Args:
        param_name: Parameter name.

    Returns:
        str | None: Parameter value if present and non-empty, otherwise None.
    """
    value = request.args.get(param_name)
    if value is None or value == "":
        return None
    return value


@app.route("/")
def index() -> Response:
    """
    Health/info endpoint for quick verification.
    """
    return text_response(
        "Simple GAE DB is running.\n"
        "Available endpoints: /get, /set, /unset, /numequalto, /undo, /redo, /end, /history"
    )


@app.route("/get")
def handle_get() -> Response:
    """
    GET /get?name={variable_name}
    Return the variable value or 'None' if not set.
    """
    name = get_required_query_param(PARAM_NAME)
    if name is None:
        return text_response("Missing required parameter: name", 400)

    result = get_variable_or_none_text(name)
    return text_response(result)


@app.route("/set")
def handle_set() -> Response:
    """
    GET /set?name={variable_name}&value={variable_value}
    Set the variable and print 'name = value'.
    """
    name = get_required_query_param(PARAM_NAME)
    if name is None:
        return text_response("Missing required parameter: name", 400)

    value = get_required_query_param(PARAM_VALUE)
    if value is None:
        return text_response("Missing required parameter: value", 400)

    result = execute_set(name, value)
    return text_response(result)


@app.route("/unset")
def handle_unset() -> Response:
    """
    GET /unset?name={variable_name}
    Unset the variable and print 'name = None'.
    """
    name = get_required_query_param(PARAM_NAME)
    if name is None:
        return text_response("Missing required parameter: name", 400)

    result = execute_unset(name)
    return text_response(result)


@app.route("/numequalto")
def handle_numequalto() -> Response:
    """
    GET /numequalto?value={variable_value}
    Return the number of variables currently equal to the given value.
    """
    value = get_required_query_param(PARAM_VALUE)
    if value is None:
        return text_response("Missing required parameter: value", 400)

    result = num_equal_to(value)
    return text_response(str(result))


@app.route("/undo")
def handle_undo() -> Response:
    """
    GET /undo
    Undo the most recent SET/UNSET command.
    """
    result = undo()
    if result == MSG_NO_COMMANDS:
        return text_response(result)
    return text_response(result)


@app.route("/redo")
def handle_redo() -> Response:
    """
    GET /redo
    Redo the most recent undone SET/UNSET command in original execution order.
    """
    result = redo()
    if result == MSG_NO_COMMANDS:
        return text_response(result)
    return text_response(result)


@app.route("/end")
def handle_end() -> Response:
    """
    GET /end
    Delete all application data from Datastore and return 'CLEANED'.
    """
    result = clean_all_data()
    return text_response(result)


@app.route("/history")
def handle_history() -> Response:
    """
    Optional feature:
    GET /history?limit={n}

    Return recent command history in plain text.
    """
    raw_limit = request.args.get(PARAM_LIMIT, str(DEFAULT_HISTORY_LIMIT))

    try:
        limit = int(raw_limit)
    except ValueError:
        return text_response("Invalid parameter: limit must be an integer", 400)

    if limit <= 0:
        return text_response("Invalid parameter: limit must be greater than 0", 400)

    limit = min(limit, MAX_HISTORY_LIMIT)
    history_items = get_history(limit=limit)

    if not history_items:
        return text_response("NO HISTORY")

    lines = []
    for item in history_items:
        lines.append(
            f"{item['command_id']}. "
            f"{item['op_type']} "
            f"{item['name']}: "
            f"{item['old_value']} -> {item['new_value']} "
            f"[{item['status']}]"
        )

    return text_response("\n".join(lines))


@app.errorhandler(404)
def not_found(_: Exception) -> Response:
    """
    Return a plain-text 404 response.
    """
    return text_response("Not Found", 404)


@app.errorhandler(500)
def internal_error(_: Exception) -> Response:
    """
    Return a plain-text 500 response.
    """
    return text_response("Internal Server Error", 500)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)