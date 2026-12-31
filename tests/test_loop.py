"""Tests for the agent loop (spec 002, task 4), with a fake model and sandbox.

The fake model plays a scripted sequence of assistant messages; the fake
sandbox records the commands it receives. No network or OpenShell needed.
"""

import asyncio
import json

import pytest
from openai.types.chat import ChatCompletionMessage, ChatCompletionMessageToolCall
from openai.types.chat.chat_completion_message_tool_call import Function

from lazaret.config import Config
from lazaret.loop import Loop
from lazaret.sandbox import Result
from lazaret.tools import TOOLS


def assistant_text(text):
    return ChatCompletionMessage(role="assistant", content=text)


def assistant_tool_call(call_id, name, arguments):
    return ChatCompletionMessage(
        role="assistant", content=None,
        tool_calls=[ChatCompletionMessageToolCall(
            id=call_id, type="function",
            function=Function(name=name, arguments=arguments))])


class FakeModel:
    def __init__(self, script):
        self._script = list(script)
        self.requests = []

    async def chat(self, messages, tools=None):
        self.requests.append({"messages": list(messages), "tools": tools})
        return self._script.pop(0)


class FakeSandbox:
    def __init__(self, result=None):
        self.result = result or Result(stdout="", stderr="",
                                       exit_code=0, timed_out=False)
        self.calls = []

    def run(self, command, timeout):
        self.calls.append((command, timeout))
        return self.result


def run_loop(model, sandbox, messages, config=None):
    loop = Loop(model, sandbox, config or Config())
    return asyncio.run(loop.run(messages))


def tool_messages(request):
    return [m for m in request["messages"] if m["role"] == "tool"]


def test_final_answer_without_tool_requests():
    model = FakeModel([assistant_text("hello")])
    sandbox = FakeSandbox()
    messages = [{"role": "user", "content": "hi"}]

    message = run_loop(model, sandbox, messages)

    assert message.content == "hello"
    assert sandbox.calls == []
    assert model.requests[0]["tools"] == TOOLS
    assert messages[-1] == {"role": "assistant", "content": "hello"}


def test_shell_request_executes_in_the_sandbox_and_returns_the_result():
    model = FakeModel([
        assistant_tool_call("call_1", "shell", '{"command": "ls"}'),
        assistant_text("done"),
    ])
    sandbox = FakeSandbox(Result(stdout="file.txt\n", stderr="",
                                 exit_code=0, timed_out=False))
    messages = [{"role": "user", "content": "list files"}]

    message = run_loop(model, sandbox, messages)

    assert message.content == "done"
    assert sandbox.calls == [("ls", 120)]  # the configured command timeout

    tools = tool_messages(model.requests[1])
    assert len(tools) == 1
    assert tools[0]["tool_call_id"] == "call_1"
    assert json.loads(tools[0]["content"]) == {
        "stdout": "file.txt\n", "stderr": "", "exit_code": 0,
        "timed_out": False,
    }


def test_timeout_state_returns_to_the_model():
    model = FakeModel([
        assistant_tool_call("call_1", "shell", '{"command": "sleep 4242"}'),
        assistant_text("the command timed out"),
    ])
    sandbox = FakeSandbox(Result(stdout="", stderr="", exit_code=124,
                                 timed_out=True))

    run_loop(model, FakeSandbox(sandbox.result), [])

    content = json.loads(tool_messages(model.requests[1])[0]["content"])
    assert content["timed_out"] is True
    assert content["exit_code"] == 124


def test_several_tool_requests_in_one_message_all_execute():
    model = FakeModel([
        ChatCompletionMessage(role="assistant", content=None, tool_calls=[
            ChatCompletionMessageToolCall(
                id="call_1", type="function",
                function=Function(name="shell", arguments='{"command": "a"}')),
            ChatCompletionMessageToolCall(
                id="call_2", type="function",
                function=Function(name="shell", arguments='{"command": "b"}')),
        ]),
        assistant_text("done"),
    ])
    sandbox = FakeSandbox()

    run_loop(model, sandbox, [])

    assert sandbox.calls == [("a", 120), ("b", 120)]
    tools = tool_messages(model.requests[1])
    assert [t["tool_call_id"] for t in tools] == ["call_1", "call_2"]


@pytest.mark.parametrize("name,arguments", [
    ("shell", "not json"),
    ("shell", '["list", "not", "an", "object"]'),
    ("shell", '{}'),
    ("shell", '{"command": ""}'),
    ("shell", '{"command": 42}'),
    ("read_file", '{"command": "ls"}'),
])
def test_invalid_tool_requests_are_rejected_without_touching_the_sandbox(
        name, arguments):
    model = FakeModel([
        assistant_tool_call("call_1", name, arguments),
        assistant_text("sorry, that did not work"),
    ])
    sandbox = FakeSandbox()

    message = run_loop(model, sandbox, [])

    assert message.content == "sorry, that did not work"
    assert sandbox.calls == []
    content = json.loads(tool_messages(model.requests[1])[0]["content"])
    assert "error" in content
