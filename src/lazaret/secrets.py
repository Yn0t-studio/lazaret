"""Retrieve the OpenRouter key from macOS Keychain.

The key is captured in this process's memory on the Mac. It is never written
to configuration or logs, never accepted from an environment variable, and
never passed to the sandbox. Error messages never contain secret material.
"""

import subprocess

SERVICE = "com.lazaret.openrouter"
ACCOUNT = "default"


class KeychainError(Exception):
    """The OpenRouter key could not be retrieved from the Keychain."""


def get_openrouter_key():
    """Return the OpenRouter key stored in macOS Keychain.

    Raises KeychainError with an actionable message when the item is missing,
    access is denied, or Keychain is unavailable. The key itself never
    appears in an exception message.
    """
    command = ["/usr/bin/security", "find-generic-password",
               "-s", SERVICE, "-a", ACCOUNT, "-w"]
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True,
                                errors="replace", timeout=30)
    except FileNotFoundError:
        raise KeychainError(
            "macOS Keychain is not available (/usr/bin/security not found). "
            "Lazaret must run on the Mac mini.") from None
    except subprocess.TimeoutExpired:
        raise KeychainError(
            "The Keychain lookup timed out. Unlock the login keychain and "
            "try again.") from None

    if result.returncode == 0:
        key = result.stdout.strip()
        if key:
            return key
        raise KeychainError(
            f"The Keychain item {SERVICE!r} is empty. Re-add it with:\n"
            f"  security add-generic-password -s {SERVICE} -a {ACCOUNT} -w")

    # With -w the secret goes to stdout only; stderr holds status messages.
    # Classify the failure without echoing any command output.
    stderr = result.stderr.lower()
    if "could not be found" in stderr:
        raise KeychainError(
            f"No OpenRouter key found in the Keychain. Add it once with:\n"
            f"  security add-generic-password -s {SERVICE} -a {ACCOUNT} -w\n"
            "It prompts for the key without echoing it.")
    raise KeychainError(
        f"macOS denied access to the Keychain item {SERVICE!r}. Approve the "
        "prompt when it appears (or choose Always Allow), then try again. "
        "If no prompt appears, unlock the login keychain.")
