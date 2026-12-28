"""Tests for non-secret configuration (spec 002, task 1)."""

import pytest

from lazaret.config import (DEFAULT_COMMAND_TIMEOUT, DEFAULT_MAX_RESULT_CHARS,
                            DEFAULT_MAX_STEPS, DEFAULT_MODEL, ConfigError,
                            load_config)


def test_defaults_when_environment_is_empty():
    config = load_config(env={})
    assert config.model == DEFAULT_MODEL
    assert config.max_steps == DEFAULT_MAX_STEPS == 30
    assert config.command_timeout == DEFAULT_COMMAND_TIMEOUT == 120
    assert config.max_result_chars == DEFAULT_MAX_RESULT_CHARS == 20_000


def test_model_from_environment():
    config = load_config(env={"LAZARET_MODEL": "anthropic/claude-sonnet-4"})
    assert config.model == "anthropic/claude-sonnet-4"


def test_limits_from_environment():
    config = load_config(env={
        "LAZARET_MAX_STEPS": "10",
        "LAZARET_COMMAND_TIMEOUT": "60",
        "LAZARET_MAX_RESULT_CHARS": "5000",
    })
    assert config.max_steps == 10
    assert config.command_timeout == 60
    assert config.max_result_chars == 5000


def test_empty_model_is_rejected():
    with pytest.raises(ConfigError, match="LAZARET_MODEL"):
        load_config(env={"LAZARET_MODEL": "   "})


@pytest.mark.parametrize("name", ["LAZARET_MAX_STEPS", "LAZARET_COMMAND_TIMEOUT",
                                  "LAZARET_MAX_RESULT_CHARS"])
def test_non_integer_limit_is_rejected(name):
    with pytest.raises(ConfigError, match=name):
        load_config(env={name: "abc"})


@pytest.mark.parametrize("name", ["LAZARET_MAX_STEPS", "LAZARET_COMMAND_TIMEOUT",
                                  "LAZARET_MAX_RESULT_CHARS"])
def test_non_positive_limit_is_rejected(name):
    with pytest.raises(ConfigError, match=name):
        load_config(env={name: "0"})
    with pytest.raises(ConfigError, match=name):
        load_config(env={name: "-3"})


def test_key_material_never_enters_the_config():
    # Even if a key is lying around in the environment, the config must not
    # pick it up: the key comes from the Keychain only (see secrets.py).
    env = {
        "LAZARET_OPENROUTER_KEY": "sk-or-v1-secret",
        "OPENROUTER_API_KEY": "sk-or-v1-secret",
    }
    config = load_config(env=env)
    assert "sk-or-v1-secret" not in repr(config)
    assert not hasattr(config, "api_key")
    assert not hasattr(config, "key")
