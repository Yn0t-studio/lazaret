"""Tool definitions in OpenAI function-calling format, with validation.

Only the shell tool exists so far; the file tools arrive with spec 003.
"""

import json

SHELL_TOOL = {
    "type": "function",
    "function": {
        "name": "shell",
        "description": ("Run a shell command inside the sandbox. Files "
                        "persist between calls; cd and environment variables "
                        "do not."),
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to run.",
                },
            },
            "required": ["command"],
        },
    },
}

TOOLS = [SHELL_TOOL]


class ToolError(Exception):
    """A model tool request is invalid."""


def validate(name, raw_arguments):
    """Validate one tool request and return its arguments as a dict.

    Raises ToolError for an unknown tool, malformed JSON, or a missing or
    empty command, so the sandbox is never called with invalid arguments.
    """
    if name != "shell":
        raise ToolError(f"unknown tool {name!r}; only 'shell' exists")
    try:
        arguments = json.loads(raw_arguments)
    except (TypeError, json.JSONDecodeError):
        raise ToolError("tool arguments are not valid JSON") from None
    if not isinstance(arguments, dict):
        raise ToolError("tool arguments must be a JSON object")
    command = arguments.get("command")
    if not isinstance(command, str) or not command.strip():
        raise ToolError("shell requires a non-empty 'command' string")
    return {"command": command}
