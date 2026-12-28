"""Terminal chat: type a message, see the model's reply, /quit to exit.

This is the walking skeleton of the harness. The agent loop, tools, limits
and the session log arrive with the next tasks; here a message goes straight
to the model and the reply comes straight back.
"""

import asyncio
import sys

from .config import ConfigError, load_config
from .model import Model
from .secrets import KeychainError, get_openrouter_key

USER_PROMPT = "you> "
ASSISTANT_PROMPT = "lazaret> "
QUIT_COMMANDS = ("/quit", "/exit")


async def _chat(model):
    messages = []
    print("Type a message and press Enter. Type /quit to exit.")
    while True:
        try:
            line = await asyncio.to_thread(input, USER_PROMPT)
        except EOFError:
            print()
            return
        text = line.strip()
        if not text:
            continue
        if text in QUIT_COMMANDS:
            return
        messages.append({"role": "user", "content": text})
        try:
            message = await model.chat(messages)
        except Exception as error:
            messages.pop()  # keep the history consistent after a failure
            print(f"lazaret: the model request failed: {error}",
                  file=sys.stderr)
            continue
        reply = message.content or ""
        messages.append({"role": "assistant", "content": reply})
        print(f"{ASSISTANT_PROMPT}{reply}")


def main():
    try:
        config = load_config()
        key = get_openrouter_key()
    except (ConfigError, KeychainError) as error:
        print(f"lazaret: {error}", file=sys.stderr)
        return 1
    model = Model(api_key=key, model=config.model)
    try:
        asyncio.run(_chat(model))
    except KeyboardInterrupt:
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
