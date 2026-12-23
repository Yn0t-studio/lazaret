# Lazaret: design

- **Status:** approved for v1, checking the sandbox (build step 1)
- **Updated:** 2026-12-23
- **Owner:** Yn0t-studio

## 1. Goal

A small AI coworker that runs on a Mac mini and works on files in one shared folder. Security comes first: the agent acts only inside a sandbox, and nothing changes in the real folder until the user accepts it.

**Terms used here**

- **Harness:** the program around the model. It sends messages, runs the tools the model asks for, and enforces the rules.
- **Sandbox:** an isolated environment with limited access to files, network and system resources.
- **Prompt injection:** instructions hidden in a file or web page that try to take over the agent.

### Not in v1

- Email, calendar and Telegram
- Long-term memory beyond a notes file
- Sub-agents and MCP servers
- Local models as the default
- Security benchmarks

## 2. Architecture

The harness stays outside the sandbox. The model never touches the Mac directly: it can only ask the harness to run a tool, and every tool runs in the sandbox.

```mermaid
flowchart TB
    user["User (terminal)"]

    subgraph mac["Mac mini: trusted side"]
        harness["Harness: agent loop, limits, review"]
        folder[("Shared folder: originals")]
        staging[("Staging area: returned files")]
        secrets["Config and OpenRouter key"]
        log[("Session log")]
    end

    subgraph box["OpenShell sandbox: untrusted side"]
        tools["Tools: shell, read, write, edit"]
        copy[("Working copy")]
    end

    policy{"OpenShell network policy"}
    model["Model on OpenRouter"]
    web["Allowed websites"]

    user <-->|"task, plan, review"| harness
    secrets --> harness
    harness --> log
    harness <-->|"messages, tool requests"| model
    folder -->|"1. copy in"| copy
    harness -->|"2. run tool"| tools
    tools <--> copy
    copy -->|"3. copy out"| staging
    staging -->|"4. show changes"| harness
    harness -->|"5. apply if accepted"| folder
    tools --> policy
    policy -->|"allowed"| web
```

## 3. How a task runs

```mermaid
sequenceDiagram
    actor F as User
    participant H as Harness
    participant M as Model
    participant S as Sandbox

    F->>H: Describe the task
    H->>S: Copy the shared folder in
    H->>M: Task, NOTES.md and tool list
    opt Larger task
        M-->>H: Short plan
        H-->>F: Show plan
        F->>H: Approve or correct
    end
    loop Until finished or a limit is reached
        M-->>H: Tool request
        H->>S: Run the tool with a timeout
        S-->>H: Output and exit code
        H->>M: Result, shortened if too long
    end
    M-->>H: Final answer
    H->>S: Copy the files out to staging
    H-->>F: Show added, changed and deleted files
    alt Accepted
        F->>H: Accept
        H->>H: Apply the changes to the shared folder
    else Rejected
        F->>H: Reject
        H->>H: Discard the staged files
    end
```

The sandbox lasts for one session and is then deleted. After each review, its working copy is reset to match the shared folder.

## 4. Decisions

| Topic | Decision | Reason |
|---|---|---|
| Harness location | On the Mac, outside the sandbox | Commands can't change the rules, key or log |
| Sandbox | OpenShell with its Docker driver | Adds network rules to container isolation; easier to debug than the VM driver |
| Fallback | Plain Docker behind the same interface | The project doesn't depend on OpenShell |
| Files | Copy in, copy out | A live mount can bypass OpenShell's file rules [1] |
| Approval | One review at the end of each task | Fewer prompts, so each gets real attention |
| Network | Closed, except for listed sites | Limits where data can be sent |
| Shell | A fresh shell for each command | Timeouts are simpler; files persist, but `cd` and variables don't |
| Model | OpenRouter first, Ollama through the same API | 16 GB limits the size of local models |
| Language | Python | Simple to read and change |
| OpenShell access | The `openshell` command, not the Python SDK | Covers commands, timeouts, exit codes and file transfer with no extra dependency [2] |

## 5. Components

| Component | Responsibility |
|---|---|
| `cli` | Terminal chat, plan approval and change review |
| `loop` | Sends messages, handles tool requests and enforces limits |
| `model` | Client for the OpenAI-compatible API used by OpenRouter and Ollama |
| `tools` | Defines the four tools and checks their arguments |
| `sandbox` | Common interface, with OpenShell and Docker versions |
| `review` | Compares staged files with the originals and applies accepted changes |
| `log` | Records each step in a file outside the shared folder |

### Sandbox interface

This is what allows OpenShell to be replaced without touching the rest:

```python
class Sandbox(Protocol):
    def start(self) -> None: ...
    def upload(self, source: Path) -> None: ...
    def run(self, command: str, timeout: int) -> Result: ...
    def download(self, destination: Path) -> None: ...
    def stop(self) -> None: ...

# Result: stdout, stderr, exit_code, timed_out
```

### Tools

| Tool | Purpose |
|---|---|
| `shell` | Run a command |
| `read_file` | Read all or part of a file |
| `write_file` | Create or replace a file |
| `edit_file` | Replace one exact passage in a file |

### Continuity between sessions

The agent keeps a `NOTES.md` file in the shared folder with decisions, progress and next steps. It goes through the same review as any other file.

## 6. Security rules

1. **All tools run in the sandbox.** The harness has no tool that acts on the Mac.
2. **Only the shared folder is copied in.** The rest of the Mac is never exposed.
3. **Keys stay on the Mac.** The OpenRouter key never enters the sandbox.
4. **Nothing is applied without review.** Deletions are listed separately.
5. **Returned files are untrusted.** Before applying them, the harness rejects symbolic links and any path outside the shared folder.
6. **Newer edits are protected.** If an original changed during the task, the harness reports a conflict instead of overwriting it.
7. **Every task has limits.** Starting values: 30 steps, 120 seconds per command and 20,000 characters per tool result.

### Remaining risks

- **OpenRouter sees what the agent reads.** Sensitive files should stay out of the shared folder.
- **An allowed website can still receive data.** The list should stay short.
- **Containers share a kernel.** A kernel flaw could let code escape into Docker's Linux VM. OpenShell's VM driver is a later option.
- **Accepted files can be harmful.** A script the agent wrote deserves a read before it is run on the Mac.
- **The agent can be misled.** Prompt injection can still produce wrong content, which the review has to catch.

## 7. To verify before building

A throwaway script on the Mac mini, [`spikes/check_sandbox.py`](../spikes/README.md), answers these questions without an AI model:

| Question | If it fails |
|---|---|
| Does a command return its output, errors and exit code? | Try the OpenShell Python SDK |
| Can a command that hangs be stopped? | Restart the sandbox after a timeout |
| Do files survive the trip in and out? | Transfer a single archive |
| Are files listed in `.gitignore` copied too? | Turn off that filter, or tell the user what was skipped |
| Is an unlisted website blocked? | Do not use OpenShell |
| Is there enough memory left on 16 GB? | Lower the limits or use plain Docker |

The OpenShell documentation describes exit codes, a timeout option, and file upload and download for its command-line tool [2]. The script checks that they work in practice.

## 8. Build order

1. **Test script:** answer the questions in section 7 and choose OpenShell or Docker.
2. **Minimal loop:** terminal chat, OpenRouter, the `shell` tool, limits and log.
3. **Safe file handling:** copy in, copy out and review.
4. **Coworking:** file tools, plans and `NOTES.md`.
5. **Daily use:** adjust the allowed sites and limits based on real tasks.

Until step 3 is finished, the agent is used only with test files.

**V1 is done when** the agent can complete a real task in the shared folder, show its changes, and leave the originals untouched after a rejection.

## 9. Open questions

| Question | Proposed default |
|---|---|
| Which task comes first? | Turn a folder of documents into one structured summary |
| Which websites are allowed? | None at first |
| Can changes be accepted file by file? | Whole task only in v1 |
| Which OpenRouter model? | Compare two or three on the first task |

## Sources

1. [OpenShell sandbox runtimes](https://docs.nvidia.com/openshell/how-it-works/sandboxes/runtimes)
2. [OpenShell: manage sandboxes](https://docs.nvidia.com/openshell/how-it-works/sandboxes/overview)
