"""Tests for Keychain retrieval (spec 002, task 1).

The `security` command is mocked: no real Keychain is touched, and the fake
key below is not a real credential. These tests run on any OS.
"""

import subprocess

import pytest

from lazaret import secrets
from lazaret.log import SessionLog
from lazaret.secrets import ACCOUNT, SERVICE, KeychainError, get_openrouter_key

FAKE_KEY = "sk-or-v1-fake-test-key"


def fake_security(monkeypatch, returncode, stdout="", stderr=""):
    """Replace subprocess.run inside secrets.py and capture the command."""
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, returncode,
                                           stdout=stdout, stderr=stderr)

    monkeypatch.setattr(secrets.subprocess, "run", fake_run)
    return calls


def test_key_is_returned_on_success(monkeypatch):
    calls = fake_security(monkeypatch, 0, stdout=FAKE_KEY + "\n")
    assert get_openrouter_key() == FAKE_KEY

    command, kwargs = calls[0]
    assert command == ["/usr/bin/security", "find-generic-password",
                       "-s", SERVICE, "-a", ACCOUNT, "-w"]
    # The key is captured in memory, not inherited by a child process or
    # echoed to a terminal: stdin is closed and output is captured.
    assert kwargs["stdin"] == subprocess.DEVNULL
    assert kwargs["capture_output"] is True


def test_missing_item_gives_setup_instructions_without_the_key(monkeypatch):
    fake_security(monkeypatch, 44,
                  stderr="security: SecKeychainSearchCopyNext: The specified "
                         "item could not be found in the keychain.\n")
    with pytest.raises(KeychainError) as error:
        get_openrouter_key()
    message = str(error.value)
    assert "security add-generic-password" in message
    assert SERVICE in message
    assert FAKE_KEY not in message


def test_denied_access_is_reported_without_the_key(monkeypatch):
    fake_security(monkeypatch, 51,
                  stderr="security: SecKeychainItemCopyContent: User canceled "
                         "the operation.\n")
    with pytest.raises(KeychainError) as error:
        get_openrouter_key()
    message = str(error.value)
    assert "denied" in message.lower()
    assert FAKE_KEY not in message


def test_headless_denial_is_reported_without_the_key(monkeypatch):
    fake_security(monkeypatch, 36,
                  stderr="security: User interaction is not allowed.\n")
    with pytest.raises(KeychainError) as error:
        get_openrouter_key()
    assert FAKE_KEY not in str(error.value)


def test_empty_keychain_item_is_an_error(monkeypatch):
    fake_security(monkeypatch, 0, stdout="\n")
    with pytest.raises(KeychainError):
        get_openrouter_key()


def test_missing_security_command_is_a_clear_error(monkeypatch):
    def fake_run(command, **kwargs):
        raise FileNotFoundError(command[0])

    monkeypatch.setattr(secrets.subprocess, "run", fake_run)
    with pytest.raises(KeychainError, match="Mac mini"):
        get_openrouter_key()


def test_lookup_timeout_is_a_clear_error(monkeypatch):
    def fake_run(command, **kwargs):
        raise subprocess.TimeoutExpired(command, kwargs.get("timeout"))

    monkeypatch.setattr(secrets.subprocess, "run", fake_run)
    with pytest.raises(KeychainError, match="timed out"):
        get_openrouter_key()


def test_no_error_message_echoes_command_output(monkeypatch):
    # Whatever `security` prints, it must not end up in an exception: output
    # could contain secret material on an unexpected code path.
    fake_security(monkeypatch, 1, stdout=FAKE_KEY,
                  stderr=f"unexpected failure involving {FAKE_KEY}")
    with pytest.raises(KeychainError) as error:
        get_openrouter_key()
    assert FAKE_KEY not in str(error.value)


def test_session_log_never_contains_the_key(monkeypatch, tmp_path):
    # The key exists in this process, yet no event data may carry it into
    # the log file, even if key-like variables sit in the environment.
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    monkeypatch.setenv("LAZARET_OPENROUTER_KEY", FAKE_KEY)
    fake_security(monkeypatch, 0, stdout=FAKE_KEY + "\n")
    key = get_openrouter_key()

    log = SessionLog.create(directory=tmp_path)
    for event, data in [
        ("user_message", {"content": "run ls"}),
        ("model_response", {"content": "", "tool_calls": ["shell"]}),
        ("tool_request", {"name": "shell", "arguments": '{"command": "ls"}'}),
        ("tool_result", {"tool_call_id": "call_1",
                         "content": '{"stdout": "file.txt"'}),
        ("limit_hit", {"limit": "max_steps", "steps": 30}),
    ]:
        log.record(event, data)

    written = log.path.read_text()
    assert key not in written
    assert FAKE_KEY not in written
