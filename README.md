<img src="assets/mark.svg" width="64" height="64" alt="">

# Agent Control

**Git worktrees for coding agents**

Run Codex and Claude Code in separate Git worktrees. See which sessions touched the same files, reopen interrupted work and create local branches for human review.

**Local preview · 0.1.0** · macOS · Python 3.11+ · Git 2.31+ · standard library only

This independent CLI shares a name with [agentcontrol/agent-control](https://github.com/agentcontrol/agent-control). This preview uses the local installer below and has no published package.

## Try it in a minute

From this directory, run `python3 demo.py`. It creates a temporary repository, changes the same path in two isolated sessions and checks that the source checkout is untouched. Pass a new filename, for example `python3 demo.py preview.html`, to keep a dashboard snapshot. No agent login or model calls are involved.

Run `python3 -m unittest discover -s tests -v` for the integration tests. They use local stand-ins for both clients. The test suite has been exercised on macOS with Python 3.13 and 3.15.

## Start a session

Use the full path to this checkout's executable or the installed copy. The following example uses the installed copy.

```sh
python3 install.py install
AC="$HOME/.local/share/agent-control/bin/agent-control"
"$AC" start --repo /path/to/project --client codex --launch
"$AC" list
"$AC" dashboard
```

Start from a trusted Git repository with at least one commit. The new worktree begins at HEAD. Existing uncommitted edits, ignored files and local dependencies stay in the original checkout. Omit `--launch` to prepare a worktree without starting a client. The command prints a JSON object containing the ID and worktree path before launch.

The launcher uses `codex` or `claude` on PATH and the client's existing login. It passes no approval overrides or initial prompt. Client calls may consume your plan or incur costs. Agent Control does not install client software, edit shell startup files, configure hooks or start background services.

## Work across sessions

| Command | Effect |
| --- | --- |
| `list` / `status ID` | Inspect session state, changed file counts, overlaps and dependencies |
| `suggest` | Recommend an available session, preferring changes, interruption and recency |
| `resume ID --client claude` | Open the same worktree with Claude Code. The conversation stays with the original client |
| `start --repo PATH --after ID` | Prepare a snapshot now and block launch and finish until ID finishes. Repeat the flag for more dependencies |
| `pause` / `unpause` | Block or allow new worktrees, launches, branch creation and cleanup in this state directory |
| `dashboard` | Write a static HTML snapshot and print its local path. Run again to refresh |

A dependency orders work. It never imports another branch. Pause leaves running processes alone. Changes remain on disk after the client exits. A released lock paired with a running record indicates an interruption. If setup fails, inspect the session directory and `git worktree list` before retrying.

## Finish safely

1. Review the worktree, run your project's checks, and commit the intended changes there. Inspect **all** new commits for secrets and unrelated files.
2. Run `"$AC" finish ID`. This requires a clean checkout, an ancestor relationship to the starting commit, a passing `git diff --check`, and no detected dependency or path conflicts. It records the exact tip as `agent-control/ID` if there are new commits. The original checkout stays in place.
3. Review the local branch before merging or publishing it yourself. No automatic test approval, merge or push occurs.
4. Optional `"$AC" cleanup ID` removes the finished detached worktree using Git's normal safety checks. Local or ignored files and branch changes block cleanup. Finish and cleanup also stop when Git index flags can hide edits, including in sparse checkouts. History and the output branch remain.

Conflicts are conservative path overlaps with the source or another unfinished session in the same Git repository and state directory. Comparisons normalize case and Unicode. They cannot detect semantic conflicts, unsaved editor buffers or other clones. A warning on resume lets you resolve overlap. Finish blocks until it is resolved. Two sessions with overlapping commits may require manually reverting one side or integrating the changes in a separate checkout.

## Storage, audit and removal

By default, private state lives under `~/.local/state/agent-control`. Set `AGENT_CONTROL_HOME` to an absolute path outside your repositories to separate stores. The directory must be owned by you with mode 0700. Keep it in place while worktrees are registered.

Session lifecycle events are recorded locally. For optional tool events, configure a client to send one JSON object on standard input to the absolute executable path with argument `hook`. Launched clients inherit `AGENT_CONTROL_SESSION` and `AGENT_CONTROL_HOME`. Supported events are `PreToolUse`, `PostToolUse` and `PostToolUseFailure` in the `hook_event_name` field. The adapter accepts up to 1 MiB of input per event. It records the event and a truncated SHA-256 digest of `tool_use_id` or `call_id` when present. It does not act as a permission gate. Missing events can occur. See [security boundaries](SECURITY.md).

Use `python3 install.py update` or `python3 install.py uninstall`. All three installer commands support `--bin DIRECTORY`. Remove any client hook configuration you added before uninstalling. The installer retains worktrees, branches and state. It checks a stored SHA-256 digest before updating or removing a copy. If your copy is locally modified or predates the digest, preserve it and install into a new directory. If another tool uses the same command name, keep using the absolute path.

## Project status

This is a standalone preview. The scope is local session coordination and lifecycle auditing. The license text is [Apache-2.0](LICENSE). Before a public release, confirm the project name, licensing and a private security contact.
