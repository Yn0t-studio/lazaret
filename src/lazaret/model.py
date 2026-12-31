"""Thin async wrapper around the OpenAI-compatible API on OpenRouter.

The api_key lives only in this process on the Mac. It is sent to OpenRouter
as a request header and never appears in messages, tool results, or logs.
"""

from openai import AsyncOpenAI

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class Model:
    """A chat model on OpenRouter."""

    def __init__(self, api_key, model):
        self._model = model
        self._client = AsyncOpenAI(api_key=api_key,
                                   base_url=OPENROUTER_BASE_URL)

    async def chat(self, messages, tools=None):
        """Return the assistant message for the conversation so far.

        messages: list of {"role": ..., "content": ...} dicts.
        tools: optional list of tool definitions in OpenAI function-calling
        format. The returned message may then carry tool_calls.
        """
        request = {"model": self._model, "messages": messages}
        if tools:
            request["tools"] = tools
        response = await self._client.chat.completions.create(**request)
        return response.choices[0].message
