"""Tests for the agent loop (spec 002, task 4), with a fake model and sandbox.

The fake model plays a scripted sequence of assistant messages; the fake
sandbox records the commands it receives. No network or OpenShell needed.
"""

import asyncio
import json
from datetime import datetime

import pytest
from openai.types.chat import ChatCompletionMessage, ChatCompletionMessageToolCall
from openai.types.chat.chat_completion_message_tool_call import Function

from lazaret.config import Config, load_config
from lazaret.log import SessionLog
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


def read_log(log):
    return [json.loads(line) for line in log.path.read_text().splitlines()]


def test_every_step_is_logged_with_timestamp_event_and_data(tmp_path):
    log = SessionLog.create(directory=tmp_path)
    model = FakeModel([
        assistant_tool_call("call_1", "shell", '{"command": "ls"}'),
        assistant_text("done"),
    ])
    sandbox = FakeSandbox(Result(stdout="file.txt\n", stderr="",
                                 exit_code=0, timed_out=False))
    loop = Loop(model, sandbox, Config(), log)
    asyncio.run(loop.run([{"role": "user", "content": "list files"}]))

    lines = read_log(log)
    assert [line["event"] for line in lines] == [
        "user_message", "model_response", "tool_request", "tool_result",
        "model_response",
    ]
    for line in lines:
        assert set(line) == {"timestamp", "event", "data"}
        datetime.fromisoformat(line["timestamp"])
    assert lines[0]["data"] == {"content": "list files"}
    assert lines[1]["data"] == {"content": "", "tool_calls": ["shell"]}
    assert lines[2]["data"] == {"name": "shell",
                                "arguments": '{"command": "ls"}'}
    assert lines[3]["data"]["tool_call_id"] == "call_1"
    assert json.loads(lines[3]["data"]["content"])["stdout"] == "file.txt\n"
    assert lines[4]["data"] == {"content": "done", "tool_calls": []}


def test_limit_hit_is_logged(tmp_path):
    log = SessionLog.create(directory=tmp_path)
    loop = Loop(EndlessToolModel(), FakeSandbox(), Config(max_steps=2), log)
    with pytest.raises(StepLimitReached):
        asyncio.run(loop.run([]))
    lines = read_log(log)
    assert lines[-1]["event"] == "limit_hit"
    assert lines[-1]["data"] == {"limit": "max_steps", "steps": 2}


def test_run_without_a_user_message_logs_no_user_message(tmp_path):
    log = SessionLog.create(directory=tmp_path)
    loop = Loop(FakeModel([assistant_text("hi")]), FakeSandbox(), Config(), log)
    asyncio.run(loop.run([]))
    assert [line["event"] for line in read_log(log)] == ["model_response"]


def test_default_log_lands_under_home(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    log = SessionLog.create()
    assert log.path.parent == tmp_path / ".lazaret" / "logs"
    log.record("user_message", {"content": "hi"})
    assert log.path.exists()
