"""Non-secret configuration, from environment variables or defaults.

The OpenRouter key is deliberately not part of this module: it comes from
macOS Keychain through secrets.py and is never read from the environment,
a file, or this Config object.
"""

import os
from dataclasses import dataclass

DEFAULT_MODEL = "openai/gpt-4o-mini"
DEFAULT_MAX_STEPS = 30
DEFAULT_COMMAND_TIMEOUT = 120
DEFAULT_MAX_RESULT_CHARS = 20_000


class ConfigError(Exception):
    """The configuration is invalid."""


@dataclass(frozen=True)
class Config:
    """Everything the harness needs that is not a secret."""

    model: str = DEFAULT_MODEL
    max_steps: int = DEFAULT_MAX_STEPS
    command_timeout: int = DEFAULT_COMMAND_TIMEOUT
    max_result_chars: int = DEFAULT_MAX_RESULT_CHARS


def _positive_int(env, name, default):
    raw = env.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from None
    if value <= 0:
        raise ConfigError(f"{name} must be positive, got {value}")
    return value


def load_config(env=None):
    """Build a Config from a mapping (default: os.environ)."""
    env = os.environ if env is None else env
    model = env.get("LAZARET_MODEL", DEFAULT_MODEL).strip()
    if not model:
        raise ConfigError("LAZARET_MODEL must not be empty")
    return Config(
        model=model,
        max_steps=_positive_int(env, "LAZARET_MAX_STEPS", DEFAULT_MAX_STEPS),
        command_timeout=_positive_int(env, "LAZARET_COMMAND_TIMEOUT",
                                      DEFAULT_COMMAND_TIMEOUT),
        max_result_chars=_positive_int(env, "LAZARET_MAX_RESULT_CHARS",
                                       DEFAULT_MAX_RESULT_CHARS),
    )
