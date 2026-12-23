# Checks

Scripts that check whether the tools Lazaret depends on work on your machine. They are not part of Lazaret itself, and they don't test its code.

## `check_sandbox.py`

Checks whether OpenShell can be Lazaret's sandbox on a Mac with Apple Silicon. It answers the six questions in section 7 of the [design document](../docs/design.md). Run it on a new machine, and again before changing the OpenShell version.

It works in a temporary folder and creates one temporary sandbox, which it deletes at the end. It never touches your own files, and no AI model is involved.

### 1. Install the tools

- [Docker Desktop](https://www.docker.com/products/docker-desktop/), with Docker Engine 28 or later, running
- [Homebrew](https://brew.sh), which the OpenShell installer uses
- Git and Python 3.9 or later

In Docker Desktop's settings, turn on **Enable host networking** and apply the change. OpenShell needs it in its default configuration.

Then install OpenShell **0.1.12**. Do not use a newer version on a Mac for now: since 0.1.13, OpenShell's releases [no longer include the Docker driver](https://github.com/ai-openshell/openshell/pull/6463), the program its gateway uses to control Docker. Without it, the gateway stops at startup with "no compute driver configured". [Issue #2](https://github.com/Yn0t-studio/lazaret/issues/2) tracks this.

Download the installer first, so you can read it before running it:

```shell
curl -LsSf -o openshell-install.sh https://raw.githubusercontent.com/ai-openshell/openshell/v0.1.12/install.sh
less openshell-install.sh
OPENSHELL_VERSION=v0.1.12 sh openshell-install.sh
```

This also starts the OpenShell gateway, a background service that manages the sandboxes. Check that it responds:

```shell
openshell status
```

### 2. Run the check

Keep your usual apps open, so the memory result is realistic. From the root of the repository:

```shell
python3 checks/check_sandbox.py
```

The first run downloads container images and can take several minutes.

### 3. Read the result

Each check prints `PASS` or `FAIL` with details. "Inconclusive" counts as a failure: the check could not be carried out. The design document says what to do for each failure.

If creating the sandbox fails, look at the gateway:

```shell
brew services list
ls "$(brew --prefix)/var/log/openshell"
```

### Uninstall OpenShell

```shell
brew services stop nvidia/openshell/openshell
brew uninstall nvidia/openshell/openshell
```

This keeps the gateway's data. The [OpenShell installation page](https://docs.nvidia.com/openshell/about/installation) explains how to remove it too.
