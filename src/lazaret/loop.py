"""The agent loop: sends messages to the model, dispatches tool requests.

The session log plugs in here. The loop only ever touches the sandbox
through its run() method, so all commands stay inside the sandbox.
"""

import json

from .tools import TOOLS, ToolError, validate

TRUNCATION_MARKER = "\n... [truncated]"


class StepLimitReached(Exception):
    """The task reached the configured step limit and was stopped."""


class Loop:
    def __init__(self, model, sandbox, config):
        self._model = model
        self._sandbox = sandbox
        self._config = config

    async def run(self, messages):
        """Run the conversation until the model answers without a tool request.

        `messages` is a list of message dicts, appended in place with the
        assistant messages and tool results. Returns the final assistant
        message.

        One step is one model call plus the tool requests it makes. When a
        step completes at config.max_steps, the loop stops by raising
        StepLimitReached instead of starting the next step.
        """
        steps = 0
        while True:
            message = await self._model.chat(messages, TOOLS)
            steps += 1
            messages.append(message.model_dump(exclude_none=True))
            if not message.tool_calls:
                return message
            for call in message.tool_calls:
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": self._dispatch(call),
                })
            if steps >= self._config.max_steps:
                raise StepLimitReached(
                    f"the task reached the {self._config.max_steps}-step "
                    "limit and was stopped")

    def _dispatch(self, call):
        """Run one tool request and return the result as JSON text.

        Invalid requests are rejected with an error result instead of
        reaching the sandbox, so the model can correct itself.
        """
        try:
            arguments = validate(call.function.name, call.function.arguments)
        except ToolError as error:
            return json.dumps({"error": str(error)})
        result = self._sandbox.run(arguments["command"],
                                   self._config.command_timeout)
        return self._shorten(json.dumps(result))

    def _shorten(self, content):
        """Keep a tool result within config.max_result_chars characters."""
        limit = self._config.max_result_chars
        if len(content) <= limit:
            return content
        return content[:limit - len(TRUNCATION_MARKER)] + TRUNCATION_MARKER
