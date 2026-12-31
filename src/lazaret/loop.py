"""The agent loop: sends messages to the model, dispatches tool requests.

Step limits (next task), result truncation and the session log plug in here.
The loop only ever touches the sandbox through its run() method, so all
commands stay inside the sandbox.
"""

import json

from .tools import TOOLS, ToolError, validate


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
        """
        while True:
            message = await self._model.chat(messages, TOOLS)
            messages.append(message.model_dump(exclude_none=True))
            if not message.tool_calls:
                return message
            for call in message.tool_calls:
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": self._dispatch(call),
                })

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
        return json.dumps(result)
