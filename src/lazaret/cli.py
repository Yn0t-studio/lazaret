"""Terminal chat: type a message, see the model's reply, /quit to exit.

The harness runs on the Mac: the OpenRouter key stays in this process, the
model's shell requests run inside the OpenShell sandbox, and every step is
recorded in a session log under ~/.lazaret/logs.
"""

import asyncio
import sys

from .config import ConfigError, load_config
from .log import SessionLog
from .loop import Loop, StepLimitReached
from .model import Model
from .sandbox import OpenShellSandbox, SandboxError
from .secrets import KeychainError, get_openrouter_key

USER_PROMPT = "you> "
ASSISTANT_PROMPT = "lazaret> "
QUIT_COMMANDS = ("/quit", "/exit")


async def _chat(loop):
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
        mark = len(messages)
        try:
            message = await loop.run(messages)
        except StepLimitReached as error:
            print(f"lazaret: {error}", file=sys.stderr)
            continue
        except Exception as error:
            del messages[mark - 1:]  # roll back the failed exchange
            print(f"lazaret: the request failed: {error}", file=sys.stderr)
            continue
        print(f"{ASSISTANT_PROMPT}{message.content or ''}")


def main():
    try:
        config = load_config()
        key = get_openrouter_key()
    except (ConfigError, KeychainError) as error:
        print(f"lazaret: {error}", file=sys.stderr)
        return 1
    model = Model(api_key=key, model=config.model)
    sandbox = OpenShellSandbox()
    try:
        sandbox.start()
    except SandboxError as error:
        print(f"lazaret: {error}", file=sys.stderr)
        return 1
    log = SessionLog.create()
    print(f"Session log: {log.path}")
    try:
        asyncio.run(_chat(Loop(model, sandbox, config, log)))
    except KeyboardInterrupt:
        print()
    finally:
        try:
            sandbox.stop()
        except SandboxError as error:
            print(f"lazaret: {error}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
