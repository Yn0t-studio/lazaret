"""Tests for the agent loop (spec 002, task 4), with a fake model and sandbox.

The fake model plays a scripted sequence of assistant messages; the fake
sandbox records the commands it receives. No network or OpenShell needed.
"""

import asyncio
import json

import pytest
from openai.types.chat import ChatCompletionMessage, ChatCompletionMessageToolCall
from openai.types.chat.chat_completion_message_tool_call import Function

from lazaret.config import Config, load_config
from lazaret.loop import Loop, StepLimitReached, TRUNCATION_MARKER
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


class EndlessToolModel:
    """Always requests another shell command, so only a limit stops the loop."""

    def __init__(self):
        self.requests = []

    async def chat(self, messages, tools=None):
        self.requests.append({"messages": list(messages), "tools": tools})
        return assistant_tool_call(f"call_{len(self.requests)}", "shell",
                                   '{"command": "true"}')


def test_loop_stops_at_30_steps_by_default():
    model = EndlessToolModel()
    sandbox = FakeSandbox()
    with pytest.raises(StepLimitReached):
        run_loop(model, sandbox, [])
    assert len(model.requests) == 30
    assert len(sandbox.calls) == 30


def test_loop_honors_the_configured_step_limit():
    model = EndlessToolModel()
    with pytest.raises(StepLimitReached):
        run_loop(model, FakeSandbox(), [], config=Config(max_steps=3))
    assert len(model.requests) == 3


def test_loop_honors_LAZARET_MAX_STEPS():
    model = EndlessToolModel()
    config = load_config(env={"LAZARET_MAX_STEPS": "2"})
    with pytest.raises(StepLimitReached):
        run_loop(model, FakeSandbox(), [], config=config)
    assert len(model.requests) == 2


def test_loop_returns_normally_when_the_model_answers_within_the_limit():
    model = FakeModel([
        assistant_tool_call("call_1", "shell", '{"command": "true"}'),
        assistant_text("done"),
    ])
    message = run_loop(model, FakeSandbox(), [], config=Config(max_steps=2))
    assert message.content == "done"


def result_with_stdout(size):
    return Result(stdout="x" * size, stderr="", exit_code=0, timed_out=False)


def run_one_tool_result(result, config=None):
    """Run a single shell request, return the tool content the model saw."""
    model = FakeModel([
        assistant_tool_call("call_1", "shell", '{"command": "big"}'),
        assistant_text("done"),
    ])
    run_loop(model, FakeSandbox(result), [], config=config)
    return tool_messages(model.requests[1])[0]["content"]


def test_result_at_the_default_limit_is_not_shortened():
    overhead = len(json.dumps(result_with_stdout(0)))
    content = run_one_tool_result(result_with_stdout(20_000 - overhead))
    assert len(content) == 20_000
    assert json.loads(content)["stdout"] == "x" * (20_000 - overhead)


def test_result_over_the_default_limit_is_shortened():
    content = run_one_tool_result(result_with_stdout(21_000))
    assert len(content) == 20_000
    assert content.endswith(TRUNCATION_MARKER)


def test_result_limit_honors_LAZARET_MAX_RESULT_CHARS():
    config = load_config(env={"LAZARET_MAX_RESULT_CHARS": "100"})
    content = run_one_tool_result(result_with_stdout(1_000), config=config)
    assert len(content) == 100
    assert content.endswith(TRUNCATION_MARKER)
